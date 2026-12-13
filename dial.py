import firebase
import time
from micropython import const
import machine
import math
from pico_wifi_ota import FirestoreOTA, StatusLED, WifiManager

# --- Moving-coil PWM Dial Configuration ---
OUTPUT_PIN: int = const(12)
PWM_FREQUENCY: int = const(1000)
# hardware max is 65535. Original dial maxes out around 1800-3000 without a series resistor
MAX_DUTY_CYCLE: int = const(1800)

# --- X27.168 / VID29-05 Stepper Dial Configuration (J3: GP21, GP20, GP19, GP18) ---
STEPPER_PINS = (21, 20, 19, 18)
# 315 deg total physical range = 945 steps (3 steps/deg). 270 deg dial = 810 steps.
STEPPER_MAX_STEPS: int = const(810)
STEPPER_HOME_STEPS: int = const(960)
STEPPER_STEP_DELAY_MS: int = const(4)

REPORTING_INTERVAL_MS: int = const(5000)
MAIN_LOOP_SLEEP_MS: int = const(10)
READING_TOLERANCE: float = const(0.05)
SCALE_FACTOR: float = const(2.5)
MAX_WS: int = const(100)

# auth
AUTH_TOKEN_EXPIRY_MS: int = const(1000 * 3600)
AUTH_REFRESH_INTERVAL_MS: int = const(int(AUTH_TOKEN_EXPIRY_MS * 0.9))


class X27Stepper:
    """Non-blocking Switec X27.168 / VID29-05 6-state gauge stepper driver (0.33 deg/step)."""

    # Standard 6-state partial-step sequence for (A1, A2, B1, B2)
    _SEQ = (
        (1, 0, 0, 1),
        (1, 0, 0, 0),
        (1, 1, 1, 0),
        (0, 1, 1, 0),
        (0, 1, 1, 1),
        (0, 0, 0, 1),
    )

    def __init__(self, pins=STEPPER_PINS, max_steps=STEPPER_MAX_STEPS):
        self._pins = [machine.Pin(p, machine.Pin.OUT) for p in pins]
        self._max_steps = int(max_steps)
        self._pos = 0
        self._target = 0
        self._state = 0
        self._last_step_ms = time.ticks_ms()
        self.release()

    def _apply(self):
        pat = self._SEQ[self._state]
        for pin, val in zip(self._pins, pat):
            pin.value(val)

    def release(self):
        """De-energize coils (180:1 gear train holds needle position cleanly)."""
        for pin in self._pins:
            pin.value(0)

    def _step(self, direction):
        self._state = (self._state + direction) % 6
        self._apply()
        self._pos += direction

    def home(self):
        """Gently sweep counter-clockwise against internal mechanical zero-stop."""
        print("dial stepper: homing to zero stop...")
        for _ in range(STEPPER_HOME_STEPS):
            self._state = (self._state - 1) % 6
            self._apply()
            time.sleep_ms(3)
        self._pos = 0
        self._target = 0
        self.release()

    def set_target(self, step_pos):
        self._target = max(0, min(self._max_steps, int(step_pos)))

    def update(self, now):
        """Advance smoothly toward target; call on every main loop tick."""
        if self._pos == self._target:
            self.release()
            return
        if time.ticks_diff(now, self._last_step_ms) >= STEPPER_STEP_DELAY_MS:
            direction = 1 if self._target > self._pos else -1
            self._step(direction)
            self._last_step_ms = now


def main_loop(
    wifi_mgr=None,
    ota_updater=None,
    led=None,
    setup_btn=None,
    use_stepper=False,
    dial_cfg=None,
) -> None:
    cfg = dial_cfg or {}
    scale_factor = float(cfg.get("scale_factor", SCALE_FACTOR))
    max_ws = float(cfg.get("max_ws", MAX_WS))
    max_duty_cycle = int(cfg.get("max_duty_cycle", MAX_DUTY_CYCLE))
    stepper_pins = tuple(cfg.get("stepper_pins", STEPPER_PINS))
    if cfg.get("stepper_reverse", False):
        stepper_pins = tuple(reversed(stepper_pins))
    stepper_max_steps = int(cfg.get("stepper_max_steps", STEPPER_MAX_STEPS))
    stepper_zero_offset = int(cfg.get("stepper_zero_offset", 0))

    pwm_out = None
    stepper = None
    if use_stepper:
        stepper = X27Stepper(stepper_pins, stepper_max_steps + stepper_zero_offset)
        stepper.home()
        if stepper_zero_offset > 0:
            stepper.set_target(stepper_zero_offset)
    else:
        pwm_pin = machine.Pin(OUTPUT_PIN)
        pwm_out = machine.PWM(pwm_pin)
        pwm_out.freq(PWM_FREQUENCY)
        pwm_out.duty_u16(0)

    try:
        if led is None:
            led = StatusLED(onboard=True)
        if wifi_mgr is None:
            wifi_mgr = WifiManager("wifi.json", ap_ssid="PicoAnem-Dial-Setup")
            wifi_mgr.start()
        if ota_updater is None:
            ota_updater = FirestoreOTA.from_wifi_config(wifi_mgr.config)

        jwt_auth_headers = None
        cloud_error = False
        start_ms = time.ticks_ms()
        last_auth_refresh_time = start_ms
        last_report_time = start_ms - REPORTING_INTERVAL_MS
        last_reading = -1.0
        print("main core: starting dial network loop (stepper=" + str(use_stepper) + ")")

        while True:
            curr_ms = time.ticks_ms()

            if setup_btn is not None and setup_btn.poll(curr_ms) and not wifi_mgr.portal_active:
                print("main core: launching Wi-Fi setup portal...")
                wifi_mgr.start_portal()

            wifi_mgr.poll(curr_ms)
            led.update(
                curr_ms,
                wifi_connecting=wifi_mgr.is_connecting,
                portal_active=wifi_mgr.portal_active,
                offline=(wifi_mgr.state == "offline"),
                cloud_error=cloud_error,
            )
            ota_updater.poll(curr_ms, wifi_mgr.wlan, on_update=lambda: led.set_ota(True))

            if stepper is not None:
                stepper.update(curr_ms)

            if (
                wifi_mgr.is_connected
                and time.ticks_diff(curr_ms, last_report_time) >= REPORTING_INTERVAL_MS
            ):
                last_report_time = curr_ms

                auth_ttl = int(
                    (AUTH_REFRESH_INTERVAL_MS - time.ticks_diff(curr_ms, last_auth_refresh_time))
                    / 1000
                )
                if jwt_auth_headers is None or auth_ttl <= 0:
                    jwt_auth_headers = firebase.google_jwt_authenticate(
                        ntp_failure_lenient=False
                    )
                    if jwt_auth_headers is None:
                        cloud_error = True
                        print("main core: JWT authentication failed; will retry")
                        time.sleep_ms(MAIN_LOOP_SLEEP_MS)
                        continue
                    cloud_error = False
                    last_auth_refresh_time = curr_ms
                    auth_ttl = int(AUTH_REFRESH_INTERVAL_MS / 1000)

                try:
                    fb_response = firebase.get_from_firebase(jwt_auth_headers)
                    if fb_response is None:
                        cloud_error = True
                        print("main core: no response from firebase")
                        time.sleep_ms(MAIN_LOOP_SLEEP_MS)
                        continue

                    response_data = fb_response.get("wind_speed")
                    if response_data is None or not isinstance(response_data, (int, float)):
                        cloud_error = True
                        print("main core: invalid wind_speed value:", response_data)
                        time.sleep_ms(MAIN_LOOP_SLEEP_MS)
                        continue

                    cloud_error = False
                    current_reading = float(response_data) * scale_factor
                    print("reading: ", current_reading, " auth ttl: ", auth_ttl)

                    if not math.isclose(current_reading, last_reading, abs_tol=READING_TOLERANCE):
                        clamped = max(0.0, min(max_ws, current_reading))
                        if stepper is not None:
                            target_step = stepper_zero_offset + int(
                                (clamped / max_ws) * stepper_max_steps
                            )
                            print("setting stepper target: ", target_step)
                            stepper.set_target(target_step)
                        elif pwm_out is not None:
                            duty_cycle_value = int((clamped / max_ws) * max_duty_cycle)
                            print("setting duty cycle: ", duty_cycle_value)
                            pwm_out.duty_u16(duty_cycle_value)
                        last_reading = current_reading
                except Exception as e:
                    cloud_error = True
                    print("main core: error polling Firebase:", e)

            time.sleep_ms(MAIN_LOOP_SLEEP_MS)
    except Exception as e:
        print("error occurred in main loop: ", e)
    finally:
        if pwm_out is not None:
            pwm_out.duty_u16(0)
            pwm_out.deinit()
            print("exiting. PWM pin has been turned off.")
        if stepper is not None:
            stepper.release()
            print("exiting. Stepper coils released.")


if __name__ == "__main__":
    main_loop()
