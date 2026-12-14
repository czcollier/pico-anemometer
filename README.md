# Pico Anemometer

A **Raspberry Pi Pico 2 W** (MicroPython) two-node wind-speed telemetry and analog display system:

- **Sensor Node (`mode: "sensor"`):** Conditions the passive AC sine wave from a magnet/coil cup anemometer through an **LM393** open-collector comparator into `GP15`, measures pulse frequency on Core 1, smooths readings with an 8 s moving average, and publishes to **Firebase Realtime Database** via Google Service Account **RS256 JWT** auth (`fastrsa`).
- **Dial Node (`mode: "dial"` or `"dial_stepper"`):** Polls Firebase RTDB and drives either the original vintage moving-coil analog meter via `GP12` 1 kHz PWM (`PN2222A` + `1N4148` flyback) or an `X27.168` / `VID29-05` gauge stepper (`GP21, GP20, GP19, GP18`).
- **Shared Wi-Fi, OTA & Status UI (Sensor & Dial):** Both nodes use [`pico-wifi-ota`](https://github.com/czcollier/pico-wifi-ota) (sibling checkout [`../pico-wifi-ota`](../pico-wifi-ota)) for multi-network Wi-Fi + captive portal (`192.168.4.1`), Firestore OTA updates (`deviceFirmware/{device_token}`) with `boot.py` rollback protection, and an addressable 5 mm RGB status LED (`GP28`).

---

## Quick Start

### 1. Prerequisites
- [`uv`](https://docs.astral.sh/uv/) and [`just`](https://github.com/casey/just) installed on the host.
- Sibling checkout at [`../pico-wifi-ota`](../pico-wifi-ota) (referenced as an editable dev dependency in [pyproject.toml](pyproject.toml)).
- Target **Raspberry Pi Pico 2 W** boards flashed with the custom MicroPython UF2 compiled for `RPI_PICO2_W` containing the **[`fastrsa`](https://github.com/czcollier/micropython-fastrsa)** C user module ([`../micropython-fastrsa`](../micropython-fastrsa)).

### 2. Configure On-Device Files (Gitignored)
1. **Wi-Fi & OTA config:** Copy [wifi.example.json](wifi.example.json) to `wifi.json` and fill in your Wi-Fi credentials, `firebase_project_id`, and `device_token` (or configure via the `192.168.4.1` captive portal).
2. **Node mode & hardware settings:** Copy [settings.example.json](settings.example.json) to `settings.json` and set `"mode"` to `"sensor"`, `"dial"`, or `"dial_stepper"` (adjust `dial.*` scaling or stepper limits as needed).
3. **Firebase RTDB & GCP credentials (`secrets.py`):** Create `secrets.py` with `FIREBASE_DB_NAME`, `FIREBASE_DATA_PATH`, `SENSOR_ID`, `GCP_CLIENT_EMAIL`, `GCP_TOKEN_URI`, `GCP_SCOPE`, and `RSA_{N,E,D,P,Q}_HEX` extracted from your GCP service account key:
   ```bash
   uv run --with pycryptodome python scripts/mbedtls_key_extractor.py /path/to/service-account.json
   ```

### 3. Build, Deploy & Monitor
```bash
just build    # Compile ../pico-wifi-ota (.py -> .mpy) into lib/ and stage boot.py
just deploy   # Build + copy runtime files, lib/, wifi.json, settings.json to Pico 2 W & reset
just repl     # Open live serial REPL (Ctrl+] to exit)
just clean    # Remove staged lib/ and boot.py
```

---

## Shared Libraries & Custom Firmware

### Wi-Fi, Captive Portal, OTA & Status UI (`pico-wifi-ota`)

Both the **Sensor Node** (`mode: "sensor"`) and **Dial Nodes** (`mode: "dial"`, `"dial_stepper"`) share [`pico-wifi-ota`](https://github.com/czcollier/pico-wifi-ota) ([`../pico-wifi-ota`](../pico-wifi-ota)) as their common platform layer. [main.py](main.py) initializes its components once at boot and passes them into `sensor.main_loop()` or `dial.main_loop()` (each of which also includes standalone defaults if invoked directly):

- **Wi-Fi & Captive Portal (`WifiManager`):** Manages up to 8 saved networks in `wifi.json`, automatically disables CYW43439 power-save mode (`pm=0xA11140`) on connect, auto-reconnects on drops, and falls back to a non-blocking open setup AP at `http://192.168.4.1` (`"PicoAnem-Sensor-Setup"` or `"PicoAnem-Dial-Setup"`, or `ap_ssid` from `settings.json`).
- **Crash-Safe Firestore OTA (`FirestoreOTA`, `confirm_boot()`, `boot.py`):** Polls Cloud Firestore `deviceFirmware/{device_token}`, verifies version monotonicity, UTF-8 SHA-256 hex digest, and `compile()` syntax, swaps `main.py` with a `main.bak.py` backup and `ota_pending` / `ota_tried` rollback markers, and reboots. Note that `FirestoreOTA` replaces `main.py` only; updates to `sensor.py`, `dial.py`, `firebase.py`, or `lib/pico_wifi_ota/*.mpy` require `just deploy` over USB.
- **Status UI (`StatusLED`, `HoldButton`):** Drives the onboard LED + 5 mm `APA106-F5` RGB LED (`GP28`) with priority-ordered states (OTA, portal, connecting, cloud error, offline, heartbeat), plus an optional active-LOW 2000 ms hold button (`setup_btn_pin` on `J4`/`GP14` across all v2.1 boards) to trigger the setup portal at boot or runtime.

**Configuration boundary (`wifi.json` vs. `settings.json` / `secrets.py`):**
- **`wifi.json`** ([wifi.example.json](wifi.example.json)) is owned by `pico-wifi-ota` and editable through the `192.168.4.1` captive portal (`networks`, `firebase_project_id`, `device_token`, `ota_poll_interval_ms`; extra app keys are preserved).
- **`settings.json`** ([settings.example.json](settings.example.json)) and **`secrets.py`** are owned by `pico-anemometer` and deployed over USB via `just deploy` — they are not exposed in the `pico-wifi-ota` portal (`settings.json` sets node `mode`, `ap_ssid`, LED/button pins, and dial calibration; `secrets.py` holds Firebase RTDB telemetry and GCP RS256 credentials).

**Build & ABI notes:** `just build` runs `uv run pico-wifi-ota stage .`, compiling `../pico-wifi-ota/pico_wifi_ota/*.py` with `mpy-cross -O2` into gitignored `lib/pico_wifi_ota/*.mpy` plus plain-Python `boot.py`. Keep the `mpy-cross` version in `.venv` compatible with the MicroPython firmware flashed on your Pico 2 W boards, or importing `.mpy` modules will fail with `ValueError: incompatible .mpy file`.

**`pico-wifi-ota` Resources:**
- [GitHub Repository (`czcollier/pico-wifi-ota`)](https://github.com/czcollier/pico-wifi-ota)
- [Library README & API Reference](../pico-wifi-ota/README.md)
- [Agent Guide & Hardware/OTA Invariants (`../pico-wifi-ota/AGENTS.md`)](../pico-wifi-ota/AGENTS.md)
- [Example Consumer (`examples/main.py`)](../pico-wifi-ota/examples/main.py) & [Example Config (`examples/wifi.example.json`)](../pico-wifi-ota/examples/wifi.example.json)
- [Companion Firestore Rules (`firestore.rules.snippet`)](../pico-wifi-ota/firebase/firestore.rules.snippet) & [Angular Uploader (`firmware-ota.service.ts`)](../pico-wifi-ota/firebase/firmware-ota.service.ts)

### Native RS256 JWT Signing (`fastrsa` / `micropython-fastrsa`)

Both the **Sensor Node** and **Dial Nodes** authenticate to **Firebase Realtime Database** using Google Service Account RS256 JWTs (`firebase.py` -> `jwt_auth.py`). Because pure-Python RSA signing stalls MicroPython networking during OAuth2 token refreshes, `jwt_auth.py` imports **`fastrsa`** — a custom C user module from [`micropython-fastrsa`](https://github.com/czcollier/micropython-fastrsa) ([`../micropython-fastrsa`](../micropython-fastrsa)) that wraps MicroPython's bundled **mbedTLS** (`mbedtls_md` SHA-256 + `mbedtls_rsa_rsassa_pkcs1_v15_sign`).

- **Module API:** `fastrsa.sign(message, n, e, d, p, q) -> bytes` accepts 6 buffer-protocol objects (the `header.payload` signing input and big-endian CRT key byte strings unpacked from `secrets.RSA_{N,E,D,P,Q}_HEX`).
- **Key extraction:** Generate the CRT hex constants for `secrets.py` from a GCP service account JSON file using:
  ```bash
  uv run --with pycryptodome python scripts/mbedtls_key_extractor.py /path/to/service-account.json
  ```
- **Rebuilding the custom `RPI_PICO2_W` UF2:** Stock MicroPython UF2s do not include `fastrsa` and will raise `ImportError`. Build a custom UF2 from the sibling MicroPython tree (`../micropython`, branch `fastrsa`) with `BOARD=RPI_PICO2_W` (RP2350, not `RPI_PICO_W`):
  ```bash
  cd ../micropython/ports/rp2
  make BOARD=RPI_PICO2_W submodules   # first build only
  make BOARD=RPI_PICO2_W USER_C_MODULES=../../../micropython-fastrsa/modules/fastrsa/micropython.cmake
  ```
  The resulting UF2 is written to `../micropython/ports/rp2/build-RPI_PICO2_W/firmware.uf2`.

**`fastrsa` Resources:**
- [GitHub Repository (`czcollier/micropython-fastrsa`)](https://github.com/czcollier/micropython-fastrsa)
- [C Implementation (`fastrsa.c`)](../micropython-fastrsa/modules/fastrsa/fastrsa.c)
- [CMake User Module Hook (`micropython.cmake` — RP2)](../micropython-fastrsa/modules/fastrsa/micropython.cmake) & [Make Hook (`micropython.mk` — Unix)](../micropython-fastrsa/modules/fastrsa/micropython.mk)
- [`micropython-fastrsa` README](../micropython-fastrsa/README.md) & [Local MicroPython RP2 Port (`../micropython/ports/rp2`)](../micropython/ports/rp2)
- [MicroPython C User Modules Documentation](https://docs.micropython.org/en/latest/develop/cmodules.html)

---

## Hardware & Enclosure Generation

All KiCad 8 files, BOM, and enclosure STLs are generated deterministically from Python scripts:

```bash
# Regenerate hardware/kicad/{sensor-node,dial-coil,dial-stepper}/, hardware/kicad/BOM.md,
# and hardware/pico-anemometer-kicad8.zip
python3 hardware/scripts/generate_kicad.py

# Regenerate watertight Dial Node enclosure STLs under hardware/enclosure/
uv run --with manifold3d --with trimesh python -I hardware/scripts/generate_enclosure.py
```

---

## Documentation

- **[AGENTS.md](AGENTS.md)** — Auto-loaded concise project context, repo map, commands, and invariants for AI agents.
- **[docs/architecture.md](docs/architecture.md)** — Complete firmware, cloud, GPIO, PCB, enclosure, and config blueprint.
- **[docs/history-and-decisions.md](docs/history-and-decisions.md)** — Chronological project history and Architecture Decision Records (ADRs).
- **[hardware/kicad/BOM.md](hardware/kicad/BOM.md)** — Hardware BOM, RGB Status LED legend, nested assembly order, and JLCPCB instructions.
- **`pico-wifi-ota` Docs:** [Local README](../pico-wifi-ota/README.md) · [Agent Guide (`AGENTS.md`)](../pico-wifi-ota/AGENTS.md) · [GitHub](https://github.com/czcollier/pico-wifi-ota)
- **`micropython-fastrsa` Docs:** [Local README](../micropython-fastrsa/README.md) · [C Source (`fastrsa.c`)](../micropython-fastrsa/modules/fastrsa/fastrsa.c) · [GitHub](https://github.com/czcollier/micropython-fastrsa)
