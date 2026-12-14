# Pico Anemometer — System Architecture Blueprint

Current-state architectural reference for the Raspberry Pi Pico 2 W anemometer sensor, cloud telemetry pipeline, vintage analog/stepper dial display, OTA platform, and custom PCB/enclosure hardware.

---

## 1. System Overview & Data / Control Flow

```text
DATA PLANE (Telemetry & Display)
================================
  [Passive Cup Anemometer]
     (low-V AC sine wave)
             │  J1 (SIG, GND)
             ▼
  [Sensor Node PCB v2.1 (`sensor-node`)]
     Input clamp (R5/R6/D2/D3) ─► LM393 Comparator (~0.30 V ref, ~45 mV hyst) ──► GP15 (Pin 20)
             │
             ▼
  [Pico 2 W — mode: "sensor"]
     Core 1 (sensor_loop @ 20 ms): FrequencyCounter ─► MovingAverage (8 s / 400 samples)
             │  (_thread lock: latest_smoothed_frequency)
     Core 0 (main_loop @ 8 s): NTP sync + RS256 JWT (fastrsa) ─► PATCH (Δ >= 0.05 Hz)
             │
             ▼
  [Firebase Realtime Database]
     https://<FIREBASE_DB_NAME>.firebaseio.com/<FIREBASE_DATA_PATH>
     { "wind_speed": <Hz>, "timestamp": "YYYY-MM-DD HH:MM:SS", "source": "device_<SENSOR_ID>" }
             │
             ▼  GET every 5 s (RS256 JWT Bearer auth)
  [Pico 2 W — mode: "dial" (`dial-coil` v2.1) | "dial_stepper" (`dial-stepper` v2.1)]
     current_reading = clamp(wind_speed * scale_factor, 0, max_ws)
             ├── mode: "dial" ─────────► GP12 (1 kHz PWM) ─► PN2222A + R2(100Ω)/RV1(50k) + D2 ─► J1 (Analog Meter Coil)
             └── mode: "dial_stepper" ─► GP21,20,19,18 + 8× BAT85 clamps (D2–D9) ─────────────► J3 (X27.168 / VID29-05 Stepper)


CONTROL PLANE (All Three Nodes — via ../pico-wifi-ota)
================================================
  boot.py (OTA rollback guard: ota_pending / ota_tried / main.bak.py -> main.py)
     │
     ▼
  main.py: load_settings("settings.json")
     ├─► StatusLED (onboard LED + 5 mm APA106-F5 RGB LED on GP28, VSYS via 1N4148 drop)
     ├─► HoldButton (optional setup_btn_pin on J4/GP14, 2000 ms hold -> captive portal)
     ├─► WifiManager ("wifi.json" multi-network STA or 192.168.4.1 captive portal)
     ├─► FirestoreOTA (polls Cloud Firestore deviceFirmware/{device_token} for main.py updates)
     └─► confirm_boot() (disarms boot.py rollback guard)
```

---

## 2. Firmware Architecture & Module Inventory

### 2.1 File & Module Map

| File / Directory | Role | Key Symbols / Defaults | Execution Context / Status |
| :--- | :--- | :--- | :--- |
| [main.py](../main.py) | Unified entrypoint & mode dispatcher | `load_settings()`, `run()`, `SETTINGS_PATH` | Core 0 boot; **Active** (`just deploy`) |
| [sensor.py](../sensor.py) | Sensor node sampling + RTDB uploader | `sensor_loop()`, `main_loop()`, `SENSOR_PIN = 15` | Core 1 + Core 0; **Active** |
| [dial.py](../dial.py) | Dial node RTDB poller + PWM/stepper driver | `X27Stepper`, `main_loop()`, `OUTPUT_PIN = 12` | Core 0; **Active** |
| [frequency_counter.py](../frequency_counter.py) | Hysteresis pulse-period frequency meter | `FrequencyCounter`, `@micropython.native` | Core 1 (`sensor.py`); **Active** |
| [moving_average.py](../moving_average.py) | Fixed-size `array('f')` sliding average | `MovingAverage`, `@micropython.native` | Core 1 (`sensor.py`); **Active** |
| [firebase.py](../firebase.py) | JWT auth orchestrator + RTDB REST client | `google_jwt_authenticate()`, `send_to_firebase()`, `get_from_firebase()` | Core 0 (`sensor.py` & `dial.py`); **Active** |
| [jwt_auth.py](../jwt_auth.py) | Google Service Account RS256 OAuth2 client | `get_jwt_auth_headers()`, `fastrsa.sign()` | Core 0 (`firebase.py`); **Active** |
| [ntp.py](../ntp.py) | NTP clock synchronization | `sync_clock_to_ntp()` (`ntptime.settime()`) | Core 0 (`firebase.py`); **Active** |
| [timestamp.py](../timestamp.py) | UTC timestamp formatter | `get_current_timestamp()`, `TIMESTAMP_FORMAT` | Core 0 (`sensor.py`); **Active** |
| [pubsub.py](../pubsub.py) | Google Cloud Pub/Sub REST publisher | `publish()` | Core 0 (`sensor.py`); **Inactive** (`USE_PUBSUB = False`) |
| `boot.py` + `lib/pico_wifi_ota/*.mpy` | OTA boot guard + Wi-Fi/OTA/LED `.mpy` library | `WifiManager`, `FirestoreOTA`, `StatusLED`, `HoldButton`, `confirm_boot` | Staged from `../pico-wifi-ota` via `just build`; **Gitignored / Active** |
| `secrets.py` | On-device GCP & Firebase credentials | `FIREBASE_DB_NAME`, `RSA_*_HEX`, `SENSOR_ID`, etc. | On-device & gitignored; **Active** |
| [czc_wifi.py](../czc_wifi.py) | Original blocking Wi-Fi helper | `connect_wifi()`, `is_wifi_connected()` | **Legacy** (superseded by `WifiManager`; not deployed) |
| [dial_test.py](../dial_test.py) | Standalone PWM calibration sweep | `CALIBRATION_STEPS = 100`, `MAX_DUTY_CYCLE = 23500` | **Tool** (manual calibration; not deployed) |
| [sinewave_generator.py](../sinewave_generator.py) | C++-ported synthetic sine generator | `SinewaveGenerator` | **Tool / Simulation** (used by `local_dev/machine.py`) |
| `local_dev/` | Early Linux mocks (`boot.py`, `machine.py`, `network.py`) | `Pin`, `PWM`, `ADC`, `RTC`, `WLAN` | **Legacy** (pre-`pico-wifi-ota` & pre-`X27Stepper`) |
| `scripts/` | Host key-extraction utilities | `mbedtls_key_extractor.py`, `parse_gcp_key.py`, `rsa_py_key_extractor.py` | Host-only (`mbedtls_key_extractor.py` **Active**; others legacy) |

### 2.2 Boot Sequence & Mode Dispatch (`main.py`)

1. `boot.py` runs before `main.py` to arm/check the OTA rollback guard (`ota_pending` / `ota_tried`; restores `main.bak.py` -> `main.py` if the previous OTA boot did not reach `confirm_boot()`).
2. `main.run()` reads `settings.json` (falling back to `{}` / defaults if missing or invalid).
3. Initializes `StatusLED(onboard=True, rgb_pin=28, rgb_order="RGB", brightness=0.25)` and optional `HoldButton(pin_num=setup_btn_pin, hold_ms=2000)` if `setup_btn_pin` is configured.
4. Plays the boot indicator (`led.boot_flash(count=3, period_ms=400)`).
5. Instantiates `WifiManager("wifi.json", ap_ssid=...)` using `"PicoAnem-Sensor-Setup"` when `mode == "sensor"` or `"PicoAnem-Dial-Setup"` otherwise (unless `ap_ssid` is overridden), and calls `wifi_mgr.start(force_portal=...)`.
6. Instantiates `FirestoreOTA.from_wifi_config(wifi_mgr.config)` and immediately calls `confirm_boot()` to disarm the rollback guard.
7. Dispatches based on `mode`:
   - `"dial"` → `dial.main_loop(..., use_stepper=False, dial_cfg=...)`
   - `"dial_stepper"` → `dial.main_loop(..., use_stepper=True, dial_cfg=...)`
   - `"sensor"` (default) → `sensor.main_loop(...)`

### 2.3 Sensor Node Behavior (`sensor.py`)

- **Core 1 (`sensor_loop`):**
  - Samples digital input `GP15` (`machine.Pin.IN`) every `SAMPLING_INTERVAL = 20 ms`.
  - Feeds `FrequencyCounter(high_threshold=0.5, low_threshold=0.4, timeout_ms=5000)` (`@micropython.native`). Because `GP15` reads `0` or `1`, a rising edge arms after seeing `0` (`< 0.4`) and computes `1000.0 / period_ms` when crossing to `1` (`> 0.5`). Output resets to `0.0` if no edge arrives within `5000 ms`.
  - Pushes each instantaneous frequency sample into `MovingAverage(400)` (`SMOOTHING_WINDOW_LEN_MS = 8000` / `20 ms` = `400` floats in `array('f')`).
  - Updates `latest_smoothed_frequency` guarded by `data_lock = _thread.allocate_lock()`.
- **Core 0 (`main_loop`):**
  - Loops at `MAIN_LOOP_SLEEP_MS = 20 ms` polling `setup_btn`, `wifi_mgr.poll()`, `led.update()`, and `ota_updater.poll()` (setting solid cyan via `led.set_ota(True)` on update).
  - Every `REPORTING_INTERVAL_MS = 8000 ms` (when Wi-Fi is connected):
    - Authenticates or refreshes the GCP OAuth2 Bearer token if `jwt_auth_headers is None` or `auth_ttl <= 0` (`AUTH_TOKEN_EXPIRY_MS = 3600000 ms`, refresh at 90% = `3240 s`).
    - Reads `round(abs(latest_smoothed_frequency), 2)` under `data_lock`.
    - If `not math.isclose(current_reading, last_reading, abs_tol=0.05)`, formats UTC timestamp (`%d-%02d-%02d %02d:%02d:%02d`) and `PATCH`es Firebase RTDB via `firebase.send_to_firebase()`.

### 2.4 Dial Node Behavior (`dial.py`)

- **Core 0 (`main_loop`, single-core):**
  - Loops at `MAIN_LOOP_SLEEP_MS = 10 ms` polling `setup_btn`, `wifi_mgr.poll()`, `led.update()`, `ota_updater.poll()`, and `stepper.update(curr_ms)`.
  - Every `REPORTING_INTERVAL_MS = 5000 ms` (when Wi-Fi is connected):
    - Ensures valid `jwt_auth_headers` (same 90% of 3600 s refresh policy).
    - Calls `firebase.get_from_firebase()`, validates `fb_response.get("wind_speed")` is `int` or `float`, and computes `current_reading = float(response_data) * scale_factor`.
    - When change exceeds `READING_TOLERANCE = 0.05`, clamps `clamped = max(0.0, min(max_ws, current_reading))` and updates the active actuator:
      - **PWM Moving-Coil Mode (`mode: "dial"`):** Drives `GP12` at `PWM_FREQUENCY = 1000 Hz` with `duty_u16 = int((clamped / max_ws) * max_duty_cycle)`. Default `MAX_DUTY_CYCLE = 1800` (out of `65535`) matches the vintage meter's full-scale deflection without an extra series resistor on `R2`.
      - **Stepper Mode (`mode: "dial_stepper"`):** Uses `X27Stepper` on `STEPPER_PINS = (21, 20, 19, 18)` (optionally reversed via `stepper_reverse`). On boot, `home()` sweeps `960` steps counter-clockwise (`3 ms/step`) against the internal mechanical zero-stop, then releases coils (`_target` moves to `stepper_zero_offset` if `> 0`). Target step position is `stepper_zero_offset + int((clamped / max_ws) * stepper_max_steps)`. `X27Stepper.update()` advances one 6-state partial step (~0.33°) every `4 ms` and de-energizes all 4 coils (`release()`) whenever `_pos == _target` (the 180:1 gear train holds needle position without holding current).

### 2.5 Authentication, Cloud Backends & Status LED

- **Authentication (`firebase.py`, `jwt_auth.py`, `ntp.py`, `fastrsa`):**
  - Used identically by both Sensor and Dial nodes (`sensor.py` and `dial.py`).
  - `google_jwt_authenticate()` requires NTP clock sync (`ntp.sync_clock_to_ntp(20)`, `NTP_FAILURE_LENIENT = False`) before signing JWTs (`iat` / `exp`).
  - `jwt_auth.py` constructs an RS256 JWT using preallocated `JWT_PAYLOAD` and `JWT_HEADER`, signs with `fastrsa.sign(signing_input, n_bytes, e_bytes, d_bytes, p_bytes, q_bytes)` (6 buffer-protocol args; mbedTLS SHA-256 + `mbedtls_rsa_rsassa_pkcs1_v15_sign` implemented in [`fastrsa.c`](../../micropython-fastrsa/modules/fastrsa/fastrsa.c) from [`micropython-fastrsa`](https://github.com/czcollier/micropython-fastrsa)), and POSTs an OAuth2 JWT bearer grant to `secrets.GCP_TOKEN_URI`, storing `"Bearer <access_token>"` in preallocated `AUTH_HEADERS`.
- **Two Separate Firebase Services:**
  1. **Firebase Realtime Database (`firebase.py`):** Telemetry store at `https://<FIREBASE_DB_NAME>.firebaseio.com/<FIREBASE_DATA_PATH>`. Reuses preallocated `FB_MESSAGE` (`wind_speed`, `timestamp`, `source`) to avoid heap churn.
  2. **Cloud Firestore (`pico_wifi_ota.FirestoreOTA`):** OTA firmware distribution via [`pico-wifi-ota`](https://github.com/czcollier/pico-wifi-ota) ([`AGENTS.md`](../../pico-wifi-ota/AGENTS.md) · [`README.md`](../../pico-wifi-ota/README.md)) at `https://firestore.googleapis.com/v1/projects/<firebase_project_id>/databases/(default)/documents/deviceFirmware/<device_token>`. Downloads `main.py` code, verifies SHA-256 and `compile()` syntax, writes `ota_pending` + `main.bak.py`, swaps `main.py`, and reboots.
- **RGB Status LED Legend (`StatusLED` on `GP28` + Onboard LED):**
  - **Booting:** Cool White / Blue — slow flash (`400 ms`, 3×)
  - **OTA Update in Progress:** Cyan — solid ON (highest runtime priority)
  - **Captive Portal Active (`192.168.4.1`):** Purple / Magenta — fast flash (`200 ms`)
  - **Connecting / Reconnecting Wi-Fi:** Blue — fast flash (`200 ms`)
  - **Cloud / Auth Error:** Red — flash (`300 ms`)
  - **Wi-Fi Offline (Waiting to Retry):** Yellow / Amber — slow flash (`800 ms`)
  - **Normal Operation (Healthy):** Green — brief `60 ms` heartbeat every `5 s`

---

## 3. Configuration & Secrets Contracts

### 3.1 `settings.json` (Template: [settings.example.json](../settings.example.json))

Owned by `pico-anemometer` and deployed over USB via `just deploy` (not editable through the `pico-wifi-ota` captive portal):

| Key | Default | Description |
| :--- | :--- | :--- |
| `mode` | `"sensor"` | Node role: `"sensor"`, `"dial"`, or `"dial_stepper"` |
| `ap_ssid` | `""` | Custom setup AP SSID (defaults to `PicoAnem-Sensor-Setup` or `PicoAnem-Dial-Setup`) |
| `rgb_led_pin` | `28` | GPIO for addressable 5 mm RGB status LED (`GP28`) |
| `rgb_led_order` | `"RGB"` | Color channel order (`"RGB"` for PL9823/APA106, or `"GRB"`) |
| `rgb_led_brightness` | `0.25` | Brightness scalar clamped to `[0.02, 1.0]` |
| `setup_btn_pin` | `null` | Optional active-LOW GPIO pin for `HoldButton` (2000 ms hold launches setup portal) |
| `dial.scale_factor` | `2.5` | Multiplier applied to Firebase `wind_speed` (Hz → display scale) |
| `dial.max_ws` | `100` | Full-scale upper clamp after `scale_factor` |
| `dial.max_duty_cycle` | `1800` | 16-bit PWM duty cycle at `max_ws` (`mode: "dial"`) |
| `dial.stepper_pins` | `[21, 20, 19, 18]` | 4-wire `(A1, A2, B1, B2)` GPIOs (`mode: "dial_stepper"`) |
| `dial.stepper_max_steps` | `810` | Active needle sweep steps (`810` = 270°; full physical travel 945 steps = 315°) |
| `dial.stepper_zero_offset` | `0` | Steps clockwise from mechanical zero-stop to dial `0` mark |
| `dial.stepper_reverse` | `false` | Reverses `stepper_pins` order if needle sweeps backwards |

### 3.2 `wifi.json` (Template: [wifi.example.json](../wifi.example.json))

Owned by [`pico-wifi-ota`](../../pico-wifi-ota/README.md#configuration-wifijson) and editable via the `192.168.4.1` captive portal on both sensor and dial nodes (as well as optional USB deploy via `just deploy`):

- `networks`: List of `{ "ssid": "...", "password": "..." }` entries (also editable through the captive portal).
- `firebase_project_id`: GCP/Firebase project ID used by `FirestoreOTA`.
- `device_token`: Document ID under `deviceFirmware/{device_token}` (values containing `"PASTE_"` disable OTA polling).
- `ota_poll_interval_ms`: Firestore OTA polling interval (default `15000`).

### 3.3 `secrets.py` (Gitignored — Never Commit or Log)

Owned by `pico-anemometer` and deployed over USB via `just deploy` (not exposed in the `pico-wifi-ota` portal). Required module constants consumed by `firebase.py` and `jwt_auth.py`:
- `FIREBASE_DB_NAME`, `FIREBASE_DATA_PATH`, `SENSOR_ID`
- `GCP_CLIENT_EMAIL`, `GCP_TOKEN_URI`, `GCP_SCOPE`
- `RSA_N_HEX`, `RSA_E_HEX`, `RSA_D_HEX`, `RSA_P_HEX`, `RSA_Q_HEX` (generated from a GCP service account JSON key using `uv run --with pycryptodome python scripts/mbedtls_key_extractor.py <service-account.json>`)

---

## 4. Hardware & Mechanical Architecture

All three PCBs (`sensor-node`, `dial-coil`, `dial-stepper`) are generated programmatically by [generate_kicad.py](../hardware/scripts/generate_kicad.py) (with built-in geometric/connectivity/keepout verification and per-board PCBJam zips [sensor-node.zip](../hardware/sensor-node.zip), [dial-coil.zip](../hardware/dial-coil.zip), and [dial-stepper.zip](../hardware/dial-stepper.zip)) and documented in [hardware/kicad/BOM.md](../hardware/kicad/BOM.md).

### 4.1 Common PCB Spec (v2.1)

- **Dimensions & Stackup:** `62.0 mm × 62.0 mm`, 2-layer `1.6 mm` FR-4, 100% Through-Hole (THT), JLCPCB 2-layer rules (min trace `0.35 mm`, clearance `0.22 mm`, solid bottom GND plane + explicit `B.Cu` GND backbone; `0` vias on `sensor-node` / `dial-coil`, `8` vias on `dial-stepper`: 4 coil-bus clamp vias + 4 under-Pico `STEP_B1`/`STEP_B2` crossover vias). All three boards drop into the same enclosure.
- **Full-Access Layout & RF Keepout:** Components sit in left/right wings outside the socketed Raspberry Pi Pico 2 W (`U1` centered at `(136.0, 131.0)` on PCB / `(36.0, 31.0)` in enclosure frame) so DIP-8 sockets, `3296W` trimpots, upright capacitors (`100 µF` bulk cap + `100 nF` ceramics), and probe points remain unobstructed. Right-wing power/LED parts (`C_BULK`, `J2`, `D1`, `D_LED`, `R_LED`, `C_LED`, `LED1`) stack cleanly in a single top-to-bottom column, while `dial-stepper` moves `J3` + its 8× `BAT85` clamps into its left wing. A dedicated T-shaped **RF Antenna Keepout** (`F.Cu` + `B.Cu` rule area and dashed `ANTENNA KEEPOUT` silkscreen) keeps all copper, traces, and parts clear of the South Pico antenna edge.
- **Mounting & LED:** 4× M3 `3.2 mm` NPTH mounting holes on a `53.0 × 53.0 mm` pattern (`(4.5, 4.5)`, `(57.5, 4.5)`, `(4.5, 57.5)`, `(57.5, 57.5)` in enclosure coordinates). `LED1` (`APA106-F5` staggered `1.27 mm` pitch, `0.9 mm` drill) sits at the bottom of the right wing at `(154.0, 149.0)` on PCB / `(54.0, 13.0)` in enclosure frame. `J4` (2-pin `SETUP_BTN`, `GP14` + `GND`) sits at `(115.0, 154.0)` across all three boards.

### 4.2 GPIO & Circuit Matrix

| Pico Pin / GPIO | Sensor Node v2.1 (`sensor-node`) | Moving-Coil Dial v2.1 (`dial-coil`) | Stepper Dial v2.1 (`dial-stepper`) |
| :--- | :--- | :--- | :--- |
| **Pin 16 / GP12** | Unused (`no_connect`) | `DIAL_PWM`: 1 kHz PWM → `R1` (1kΩ) → `Q1` (PN2222A base, E-B-C); collector sinks `J1` `D-`, `D2` (1N4148) flyback across coil; `+3V3` → `R2` (100Ω) → `RV1` (50kΩ Bourns `3296W` failsafe rheostat, CW = higher deflection) → `J1` `D+` | Unused (`no_connect`) |
| **Pin 19 / GP14** | `J4` 1×2 header (`1:GP14`, `2:GND`): optional momentary Wi-Fi Setup Hold Button (`HoldButton`, `setup_btn_pin: 14`) | `J4` 1×2 header (`1:GP14`, `2:GND`): optional momentary Wi-Fi Setup Hold Button | `J4` 1×2 header (`1:GP14`, `2:GND`): optional momentary Wi-Fi Setup Hold Button |
| **Pins 27,26,25,24 / GP21,20,19,18** | Unused (`no_connect`) | Unused (`no_connect`) | `J3` 1×4 header: `STEP_A1` (`GP21`), `STEP_A2` (`GP20`), `STEP_B1` (`GP19`), `STEP_B2` (`GP18`) for `X27.168` / `VID29-05` stepper, protected by 8× `BAT85` Schottky clamps (`D2–D5` to `GND`, `D6–D9` to `+3V3`) |
| **Pin 20 / GP15** | `SENSOR_OUT`: `U2` (**LM393** open-collector DIP-8 socket) `OUT1` + `R3` (10kΩ pull-up to `+3V3`) + `R7` (330kΩ hysteresis, ~45 mV band). `J1` (`SIG`) → `R6` (22kΩ pull-down) + `R5` (4.7kΩ series) + `D2`/`D3` (`BAT85` to `GND`, `1N4148` to `+3V3`) → `IN1+` (Pin 3); `IN1-` (Pin 2) ← `R1`/`R2` (`100kΩ`/`10kΩ`) ~0.30 V divider; ch2 locked OFF (`Pin 5→GND`, `Pin 6→+3V3`, `Pin 7` NC) | Unused (`no_connect`) | Unused (`no_connect`) |
| **Pin 34 / GP28** | `LED_GPIO` → `R4` (330Ω) → `LED1` (**APA106-F5** `DIN`) powered by `LED_VDD` (`VSYS` via `D4` 1N4148 ~4.15 V drop) + `C2` (100 nF) | `LED_GPIO` → `R3` (330Ω) → `LED1` (**APA106-F5** `DIN`) powered by `LED_VDD` (`VSYS` via `D3` 1N4148 ~4.15 V drop) + `C1` (100 nF) | `LED_GPIO` → `R1` (330Ω) → `LED1` (**APA106-F5** `DIN`) powered by `LED_VDD` (`VSYS` via `D10` 1N4148 ~4.15 V drop) + `C1` (100 nF) |
| **Pin 36 / 3V3_OUT** | `+3V3`: Powers `U2`, `R1`, `R3`, `D3`, `C1` (100 nF) | `+3V3`: Feeds `R2` → `RV1` → `J1` (`DIAL_POS`) | `+3V3`: Feeds `D6–D9` upper stepper clamps |
| **Pin 39 / VSYS** | `D1` (1N5817 Schottky, `1.1 mm` drill) cathode ← optional `J2` (`+5V_EXT`); `C3` (100 µF bulk cap) + `D4` (1N4148 LED supply drop) | `D1` (1N5817 Schottky, `1.1 mm` drill) cathode ← optional `J2` (`+5V_EXT`); `C2` (100 µF bulk cap) + `D3` (1N4148 LED supply drop) | `D1` (1N5817 Schottky, `1.1 mm` drill) cathode ← optional `J2` (`+5V_EXT`); `C2` (100 µF bulk cap) + `D10` (1N4148 LED supply drop) |
| **Pins 3,8,13,18,23,28,33,38** | `GND` (`B.Cu` plane outside RF keepout + `B.Cu` backbone) | `GND` (`B.Cu` plane outside RF keepout + `B.Cu` backbone) | `GND` (`B.Cu` plane outside RF keepout + `B.Cu` backbone) |

### 4.3 3D-Printable Enclosure (`hardware/scripts/generate_enclosure.py`)

- Outputs watertight STLs [dial-enclosure-base.stl](../hardware/enclosure/dial-enclosure-base.stl) and [dial-enclosure-lid.stl](../hardware/enclosure/dial-enclosure-lid.stl) verified via `manifold3d` + `trimesh`.
- **Dimensions:** `76.4 × 80.4 × 35.2 mm` outer (`72.0 × 76.0 mm` inner cavity, `2.2 mm` walls/floor/lid, `33.0 mm` base height clearing both micro-USB overmolds and vertical `J3` DuPont plugs).
- **Features:** 4× `4.0 mm` PCB standoffs (`2.7 mm` M3 pilot holes matching `53.0 × 53.0 mm` PCB pattern), 4× corner lid pillars (countersunk M3), North micro-USB cutout (`14.0 × 10.5 mm` centered at `X = 36.0`), unified West wire exit slot (`18.0 × 16.5 mm` aligned with `J1` on `sensor-node`/`dial-coil` and vertical `J3` DuPonts on `dial-stepper`), single East wire exit slot (`12.0 × 8.0 mm` centered at `Y = 46.5` for `J2`), solid South wall (clear of Pico Wi-Fi antenna), and a `5.4 mm` viewing hole centered directly over `LED1` at `(54.0, 13.0)` (exported in installed orientation).

---

## 5. Build, Development & Deployment Workflow

- **Python / Dependency Tooling ([pyproject.toml](../pyproject.toml)):** Uses `uv` with dev dependencies `pico-wifi-ota` (editable path [`../../pico-wifi-ota`](../../pico-wifi-ota)), `mpremote>=1.23.0`, and `micropython-rp2-stubs>=1.23.0`.
- **Task Runner ([justfile](../justfile)):**
  - `just build`: Runs `uv run pico-wifi-ota stage .` to compile `../../pico-wifi-ota` modules (`mpy-cross -O2`) into `lib/pico_wifi_ota/*.mpy` and stage plain-Python `boot.py` (see [`../../pico-wifi-ota/AGENTS.md`](../../pico-wifi-ota/AGENTS.md) and [`../../pico-wifi-ota/README.md`](../../pico-wifi-ota/README.md); keep `mpy-cross` in `.venv` ABI-compatible with the MicroPython firmware flashed on the Pico 2 W). (Also wired as the default VS Code build task in `.vscode/tasks.json`.)
  - `just deploy`: Builds, copies all existing runtime `.py` files + `lib/` + optional `wifi.json`/`settings.json` to the Pico via `uv run mpremote`, and resets the board.
  - `just repl`: Opens `uv run mpremote repl`.
  - `just clean`: Removes staged `lib/` and `boot.py`.
- **Custom MicroPython Firmware Requirement (`fastrsa`):** Target Pico 2 W boards must run a MicroPython UF2 compiled for `BOARD=RPI_PICO2_W` that includes the custom `fastrsa` C user module ([`../../micropython-fastrsa`](../../micropython-fastrsa) · [`https://github.com/czcollier/micropython-fastrsa`](https://github.com/czcollier/micropython-fastrsa), wrapping mbedTLS RSA PKCS#1 v1.5 signing; see [MicroPython C User Modules docs](https://docs.micropython.org/en/latest/develop/cmodules.html)). Rebuild from [`../../micropython/ports/rp2`](../../micropython/ports/rp2) (branch `fastrsa`) via `make BOARD=RPI_PICO2_W USER_C_MODULES=../../../micropython-fastrsa/modules/fastrsa/micropython.cmake` (producing `build-RPI_PICO2_W/firmware.uf2`).

---

## 6. Known Quirks, Limitations & Technical Debt

1. **`jwt_auth.get_jwt_auth_headers()` `None` formatting:** In [jwt_auth.py](../jwt_auth.py#L137-L140), if `get_jwt_access_token()` returns `None` (e.g., failed OAuth POST or signing error), `AUTH_BEARER_FMT % access_token` returns `"Bearer None"` instead of `None`, masking auth failures until Firebase rejects the request.
2. **`firebase.send_to_firebase()` swallows exceptions:** In [firebase.py](../firebase.py#L46-L65), exceptions during `urequests.patch()` are caught and printed without re-raising, so `sensor.main_loop()`'s `try/except` block never sees send failures and won't trigger `cloud_error = True` (Red LED).
3. **`pubsub.py` inactive & buggy payload key:** `USE_PUBSUB = False` in `sensor.py`. In [pubsub.py](../pubsub.py#L27), `MESSAGE["data"] = encoded_data` mutates the top-level dict instead of `MESSAGE["messages"][0]["data"]` — fix before ever enabling `USE_PUBSUB`.
4. **OTA updates `main.py` only:** `FirestoreOTA` replaces only `main.py`. Updates to `sensor.py`, `dial.py`, `firebase.py`, or `lib/pico_wifi_ota/*.mpy` require `just deploy` over USB.
5. **`local_dev/` mocks are outdated:** [local_dev/boot.py](../local_dev/boot.py) still appends a hardcoded path from an older workspace layout, and `local_dev/machine.py` / `local_dev/network.py` lack mocks for `pico_wifi_ota` (`neopixel`, `socket`/portal AP) and `PWM.deinit()`.
