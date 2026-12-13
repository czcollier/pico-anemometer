import time
import machine
import math
from frequency_counter import FrequencyCounter
from moving_average import MovingAverage
import _thread
from micropython import const
from timestamp import get_current_timestamp
import pubsub
import firebase
from pico_wifi_ota import FirestoreOTA, StatusLED, WifiManager

# --- Configuration ---
# sensor
READING_TOLERANCE: float = const(0.05)
SENSOR_DEBUG_MODE: bool = False

SENSOR_PIN: int = const(15)
SAMPLING_INTERVAL: int = const(20)
SMOOTHING_WINDOW_LEN_MS: int = const(8000)
FREQUENCY_COUNTER_TIMEOUT: int = const(5000)
SMOOTHING_WINDOW_SIZE: int = const(
    int(SMOOTHING_WINDOW_LEN_MS / SAMPLING_INTERVAL))

# data upload
REPORTING_INTERVAL_MS: int = const(8000)
MAIN_LOOP_SLEEP_MS: int = const(20)
TIMESTAMP_FORMAT: str = const("%d-%02d-%02d %02d:%02d:%02d")
USE_PUBSUB: bool = False

# auth
AUTH_TOKEN_EXPIRY_MS: int = const(1000 * 3600)
AUTH_REFRESH_INTERVAL_MS: int = const(int(AUTH_TOKEN_EXPIRY_MS * 0.9))
NTP_RETRIES: int = const(20)
NTP_FAILURE_LENIENT: bool = False
JWT_RETRIES: int = const(20)
CLOCK_USES_LOCAL_TIME: bool = True

# Global data shared between cores
sensor_loop_may_proceed: bool = True
latest_smoothed_frequency: float = 0.0
# lock for latest_smoothed_frequency
data_lock = _thread.allocate_lock()


# The sensor reading loop
# This function will run continuously on the sensor core
def sensor_loop() -> None:
    global latest_smoothed_frequency
    global sensor_loop_may_proceed

    # sensor initialization (specific to sensor loop core)
    sensor_pin = machine.Pin(SENSOR_PIN, machine.Pin.IN)

    frequency_counter = FrequencyCounter(
        high_threshold=0.5,
        low_threshold=0.4,
        timeout_ms=FREQUENCY_COUNTER_TIMEOUT)

    smoother = MovingAverage(SMOOTHING_WINDOW_SIZE)

    try:
        print("sensor core: Starting sensor reading loop.")
        while sensor_loop_may_proceed:
            current_tick: int = time.ticks_ms()
            sensor_value: int = sensor_pin.value()
            frequency_counter.update(current_tick, sensor_value)
            current_frequency: float = frequency_counter.get_frequency()
            smoother.add_value(current_frequency)

            # --- safely update the shared variable ---
            with data_lock:
                latest_smoothed_frequency = smoother.get_average()
            time.sleep_ms(SAMPLING_INTERVAL)
    except Exception as e:
        raise e
    finally:
        print("sensor thread exiting")
        _thread.exit()


def main_loop(wifi_mgr=None, ota_updater=None, led=None, setup_btn=None) -> None:
    global sensor_loop_may_proceed
    sensor_loop_may_proceed = True
    try:
        if led is None:
            led = StatusLED(onboard=True)
        if wifi_mgr is None:
            wifi_mgr = WifiManager("wifi.json", ap_ssid="PicoAnem-Sensor-Setup")
            wifi_mgr.start()
        if ota_updater is None:
            ota_updater = FirestoreOTA.from_wifi_config(wifi_mgr.config)

        # --- Start the sensor loop on the second core ---
        _thread.start_new_thread(sensor_loop, ())

        jwt_auth_headers = None
        cloud_error = False
        start_ms = time.ticks_ms()
        last_auth_refresh_time = start_ms
        last_report_time = start_ms - REPORTING_INTERVAL_MS
        last_reading = 0.0
        print("main core: starting main network loop")

        # --- main loop for main core ---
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
                        ntp_failure_lenient=NTP_FAILURE_LENIENT
                    )
                    if jwt_auth_headers is None:
                        cloud_error = True
                        print("main core: JWT authentication failed; will retry")
                        time.sleep_ms(MAIN_LOOP_SLEEP_MS)
                        continue
                    cloud_error = False
                    last_auth_refresh_time = curr_ms
                    auth_ttl = int(AUTH_REFRESH_INTERVAL_MS / 1000)

                # safely read shared state
                with data_lock:
                    current_reading = round(abs(latest_smoothed_frequency), 2)

                print("reading: ", current_reading, " auth ttl: ", auth_ttl)

                # don't send values very similar to the last reading
                if not math.isclose(current_reading, last_reading, abs_tol=READING_TOLERANCE):
                    timestamp = get_current_timestamp()
                    try:
                        firebase.send_to_firebase(
                            current_reading,
                            timestamp,
                            jwt_auth_headers)  # type: ignore
                        if USE_PUBSUB:
                            pubsub.publish(
                                current_reading,
                                timestamp,
                                jwt_auth_headers)
                        cloud_error = False
                        last_reading = current_reading
                    except Exception as e:
                        cloud_error = True
                        print("main core: failed to send data: ", e)

            time.sleep_ms(MAIN_LOOP_SLEEP_MS)

    except Exception as e:
        print("error occurred in main loop: ", e)
    finally:
        print("turning off sensor loop")
        sensor_loop_may_proceed = False
