import json
import sensor
import dial
from pico_wifi_ota import (
    FirestoreOTA,
    HoldButton,
    StatusLED,
    WifiManager,
    confirm_boot,
)

SETTINGS_PATH = "settings.json"
SETUP_BTN_HOLD_MS = 2000


def load_settings(path: str = SETTINGS_PATH) -> dict:
    try:
        with open(path, "r") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return data
    except Exception as exc:
        print("settings: using defaults (" + str(exc) + ")")
    return {}


def run() -> None:
    cfg = load_settings()
    mode = str(cfg.get("mode", "sensor")).strip().lower()

    rgb_pin = cfg.get("rgb_led_pin", 28)
    rgb_order = cfg.get("rgb_led_order", "RGB")
    rgb_brightness = cfg.get("rgb_led_brightness", 0.25)
    setup_btn_pin = cfg.get("setup_btn_pin", None)

    led = StatusLED(
        onboard=True,
        rgb_pin=rgb_pin,
        rgb_order=rgb_order,
        brightness=rgb_brightness,
    )
    setup_btn = (
        HoldButton(pin_num=setup_btn_pin, hold_ms=SETUP_BTN_HOLD_MS)
        if setup_btn_pin is not None
        else None
    )
    # Slow boot flash (cool white/blue on RGB + onboard LED)
    led.boot_flash(count=3, period_ms=400)

    default_ap = (
        "PicoAnem-Sensor-Setup" if mode == "sensor" else "PicoAnem-Dial-Setup"
    )
    ap_ssid = cfg.get("ap_ssid") or default_ap
    wifi_mgr = WifiManager("wifi.json", ap_ssid=ap_ssid)
    wifi_mgr.start(force_portal=(setup_btn.is_pressed() if setup_btn else False))

    ota_updater = FirestoreOTA.from_wifi_config(wifi_mgr.config)

    # Disarm boot.py OTA rollback guard once core services initialized cleanly
    confirm_boot()

    if mode in ("dial", "dial_stepper"):
        dial.main_loop(
            wifi_mgr=wifi_mgr,
            ota_updater=ota_updater,
            led=led,
            setup_btn=setup_btn,
            use_stepper=(mode == "dial_stepper"),
            dial_cfg=cfg.get("dial") or {},
        )
    else:
        sensor.main_loop(
            wifi_mgr=wifi_mgr,
            ota_updater=ota_updater,
            led=led,
            setup_btn=setup_btn,
        )


if __name__ == "__main__":
    run()
