# Pico Anemometer

A **Raspberry Pi Pico 2 W** (MicroPython) two-node wind-speed telemetry and analog display system:

- **Sensor Node (`mode: "sensor"`):** Conditions the passive AC sine wave from a magnet/coil cup anemometer through an **LM358** voltage comparator into `GP15`, measures pulse frequency on Core 1, smooths readings with an 8 s moving average, and publishes to **Firebase Realtime Database** via Google Service Account **RS256 JWT** auth (`fastrsa`).
- **Dial Node (`mode: "dial"` or `"dial_stepper"`):** Polls Firebase RTDB and drives either the original vintage moving-coil analog meter via `GP12` 1 kHz PWM (`PN2222A` + `1N4148` flyback) or an `X27.168` / `VID29-05` gauge stepper (`GP21, GP20, GP19, GP18`).
- **Shared Wi-Fi, OTA & Status UI:** Uses sibling [`../pico-wifi-ota`](../pico-wifi-ota) for multi-network Wi-Fi + captive portal (`192.168.4.1`), Firestore OTA updates (`deviceFirmware/{device_token}`) with `boot.py` rollback protection, and an addressable 5 mm RGB status LED (`GP28`).

---

## Quick Start

### 1. Prerequisites
- [`uv`](https://docs.astral.sh/uv/) and [`just`](https://github.com/casey/just) installed on the host.
- Sibling checkout at `../pico-wifi-ota` (referenced as an editable dev dependency in [pyproject.toml](pyproject.toml)).
- Target **Raspberry Pi Pico 2 W** boards flashed with the custom MicroPython UF2 compiled for `RPI_PICO2_W` containing the **`fastrsa`** C user module.

### 2. Configure On-Device Files (Gitignored)
1. **Wi-Fi & OTA config:** Copy [wifi.example.json](wifi.example.json) to `wifi.json` and fill in your Wi-Fi credentials, `firebase_project_id`, and `device_token`.
2. **Node mode & hardware settings:** Copy [settings.example.json](settings.example.json) to `settings.json` and set `"mode"` to `"sensor"`, `"dial"`, or `"dial_stepper"` (adjust `dial.*` scaling or stepper limits as needed).
3. **Firebase RTDB & GCP credentials (`secrets.py`):** Create `secrets.py` with `FIREBASE_DB_NAME`, `FIREBASE_DATA_PATH`, `SENSOR_ID`, `GCP_CLIENT_EMAIL`, `GCP_TOKEN_URI`, `GCP_SCOPE`, and `RSA_{N,E,D,P,Q}_HEX` extracted from your GCP service account key:
   ```bash
   uv run python scripts/mbedtls_key_extractor.py /path/to/service-account.json
   ```

### 3. Build, Deploy & Monitor
```bash
just build    # Compile ../pico-wifi-ota (.py -> .mpy) into lib/ and stage boot.py
just deploy   # Build + copy runtime files, lib/, wifi.json, settings.json to Pico 2 W & reset
just repl     # Open live serial REPL (Ctrl+] to exit)
just clean    # Remove staged lib/ and boot.py
```

---

## Hardware & Enclosure Generation

All KiCad 8 files, BOM, and enclosure STLs are generated deterministically from Python scripts:

```bash
# Regenerate hardware/kicad/{sensor-node,dial-node}/, hardware/kicad/BOM.md,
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
