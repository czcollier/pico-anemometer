# Pico Anemometer — Project History & Architecture Decisions

Chronological evolution of the project (git history, the early 199-turn Gemini prototyping transcript, and subsequent hardware/platform work) together with the key Architecture Decision Records (ADRs).

---

## 1. Chronological Evolution

### Phase 1 — Simulation, Frequency Counting & Dual-Core Firmware
*Git: `4876116`–`1e4be83`, `5b2c0ae`, `56540a2`–`fc65bde` | Transcript: Turns 1–16, 59–77, 148–155*

- Ported a C++ `SinewaveGenerator` (`sinewave_generator.py`) and built a hysteresis-based `FrequencyCounter` (`frequency_counter.py`) plus fixed-size `array('f')` `MovingAverage` (`moving_average.py`) to compute smoothed anemometer frequency.
- Split firmware execution across both cores of the Raspberry Pi Pico 2 W using `_thread`: Core 1 runs the continuous 20 ms sampling loop (`sensor_loop`) while Core 0 handles Wi-Fi, NTP, JWT signing, and HTTPS calls (`main_loop`) so blocking network/TLS operations do not drop pulses.
- Added `local_dev/` hardware mocks (`machine.py`, `network.py`, `boot.py`) to test firmware logic on Linux (`1e4be83`).
- Diagnosed longevity stalls and heap churn (`56540a2`, `24e8b15`, `fc65bde`): added `@micropython.native` annotations, `const()` declarations, compact timestamp formatting (`timestamp.py`), and preallocated/reused dictionaries (`FB_MESSAGE`, `JWT_PAYLOAD`, `AUTH_HEADERS`) to minimize MicroPython heap allocations.

### Phase 2 — Anemometer Front-End Hardware (ADC/BJT → LM358 Comparator)
*Git: `11c51bf` | Transcript: Turns 17–58, 82–99*

- The passive magnet/coil cup anemometer generates a low-voltage AC sine wave proportional to rotational speed with no external power input.
- Early direct-ADC and BJT transistor prototypes suffered from 60 Hz household EMI that masked low wind speeds (1–5 mph) on the raw ADC signal.
- Switched to an **LM358** dual op-amp configured as a voltage comparator with a resistive reference threshold (~0.30 V via `100kΩ` / `10kΩ` divider) and `10kΩ` pull-up (`11c51bf`), converting weak anemometer pulses into a clean 0–3.3 V digital signal on **GP15** (`Pin 20`) with a 5 s timeout so rotations `< 1 Hz` still register cleanly.

### Phase 3 — Custom `fastrsa` MicroPython C Module & JWT Auth
*Git: `26e3aaa`, `8d5657b`, `8e72253`, `d4f76b4` | Transcript: Turns 64–70, 100–154*

- Pure-Python RSA signing (`micropython_rsa`) for Google Service Account RS256 JWTs was slow on the Pico and blocked Firebase updates during periodic token refreshes (`26e3aaa`).
- Replaced it with a custom MicroPython C user module (`fastrsa`) wrapping MicroPython's bundled **mbedTLS** (`mbedtls_rsa_rsassa_pkcs1_v15_sign`), compiled for **`RPI_PICO2_W`** (rather than `RPI_PICO_W`) with both `micropython.cmake` and `micropython.mk` (and lowercase `static`), verified on both Unix and `rp2` ports (`8e72253`).
- Added `scripts/mbedtls_key_extractor.py` to export `RSA_{N,E,D,P,Q}_HEX` CRT parameters from a GCP service account JSON file, and moved the OAuth2 bearer token from a URL parameter into HTTP `Authorization` headers (`d4f76b4`).

### Phase 4 — Vintage Analog Dial & Shared Codebase
*Git: `a7ded34`–`876c7e8` | Transcript: Turns 78–81, 156–176*

- Investigation of the original vintage analog wind-speed meter revealed internal series/parallel capacitors causing the needle to react only to changing AC signals.
- Bypassed the capacitors electrically (leaving the original vintage capacitors physically mounted inside the meter for historical preservation) and drove the meter coil via **GP12** at 1 kHz PWM through an NPN transistor driver. Calibration sweeps (`dial_test.py`) showed the meter reaches full-scale deflection around duty `1800–3000 / 65535` without an added series resistor.
- Extracted `firebase.py` from `sensor.py`, added experimental `pubsub.py` (`a7ded34`), introduced `dial.py` (`a750e66`), and unified both nodes into one repository dispatched from `main.py`.

### Phase 5 — Programmatic KiCad 8 PCBs, Stepper Support & 3D Enclosure
*Transcript: Turns 177–199 (EasyEDA transition) → KiCad 8 & enclosure migration*

- Early breadboard-to-PCB work in EasyEDA (documented up through Turn 199 of the early Gemini transcript, where four schematic wiring errors were flagged) established the nested physical packaging strategy: soldering low-profile components (`< 4 mm`) flat underneath a socketed Pico 2 W (`~8.5 mm` female headers).
- Replaced manual EasyEDA schematic drafting with a deterministic Python KiCad 8 generator ([generate_kicad.py](../hardware/scripts/generate_kicad.py)) producing two `48.0 × 68.0 mm`, 100% THT, JLCPCB-ready boards:
  - **Sensor Node (`sensor-node` v1.1):** `LM358` comparator + `GP15`, unused op-amp ch2 tied safely as unity follower, `1N5817` external 5 V protection diode (`J2`), and a 5 mm addressable RGB LED (`LED1`) on **GP28** outside the Pico footprint.
  - **Dial Node (`dial-node` v1.2):** `PN2222A` + `1N4148` flyback + optional `R2` current-limit resistor on **GP12** (`J1`), `LED1` on **GP28**, `D1`/`J2`, plus an optional 4-pin header (`J3`: **GP21, GP20, GP19, GP18**) for an `X27.168` / `VID29-05` gauge stepper paired with the non-blocking `X27Stepper` driver in `dial.py`.
- Added [generate_enclosure.py](../hardware/scripts/generate_enclosure.py) using `manifold3d` + `trimesh` to export watertight Dial Node STLs ([dial-enclosure-base.stl](../hardware/enclosure/dial-enclosure-base.stl) and [dial-enclosure-lid.stl](../hardware/enclosure/dial-enclosure-lid.stl)) with M3 standoffs, USB/wire cutouts, and an aligned 5.4 mm LED viewing hole.

### Phase 6 — `pico-wifi-ota` Platform Integration & Modern Tooling
*Platform & tooling modernization*

- Integrated sibling repository `../pico-wifi-ota` via `pyproject.toml` (`uv` editable dev dependency) and [justfile](../justfile) (`just build` / `just deploy` / `just repl` / `just clean`), staging compiled `.mpy` modules into `lib/pico_wifi_ota/` and `boot.py` without duplicating library source in git.
- Upgraded `main.py`, `sensor.py`, and `dial.py` to replace hardcoded `MODE` and blocking `czc_wifi.py` with:
  - On-device `settings.json` boot configuration (`mode`: `"sensor"`, `"dial"`, `"dial_stepper"` + LED/button/dial parameters).
  - `WifiManager` multi-network STA + non-blocking captive portal AP (`192.168.4.1`).
  - `FirestoreOTA` (`deviceFirmware/{device_token}`) + `boot.py` rollback guard (`confirm_boot()`).
  - Multi-state `StatusLED` (onboard + `GP28` RGB LED) and optional `HoldButton`.

### Phase 7 — v2.0 Hardware Revision (LM393, APA106-F5, Clamp Protection & RF Keepout)
*PCB & enclosure correctness audit and v2.0 redesign*

- Audited v1.x KiCad artifacts against datasheets, `kicad-cli` ERC/DRC, and the `pcb-design-jlcpcb` workflow, uncovering six fabrication/reliability gaps (`LM358` `-0.3 V` input limit & `~0.7 V` `V_OL` under `10 kΩ` pull-up, `PL9823`/`APA106` pinout conflict + `3.3 V` under-voltage + `2.00 mm` pitch, unprotected `X27.168` GPIO lines on `J3`, missing RF antenna keepout, `0.8 mm` drill on `1N5817` DO-41, and enclosure Z-height clipping).
- Upgraded [generate_kicad.py](../hardware/scripts/generate_kicad.py) to **v2.0** (`80.0 × 62.0 mm`, zero-via full-access wing layout, `71.0 × 53.0 mm` M3 pattern, T-shaped `F.Cu`/`B.Cu` RF Antenna Keepout, `100 µF` bulk cap on `VSYS`, `1.1 mm` DO-41 drill, exact schematic↔PCB parity, built-in geometric self-check, and per-board PCBJam zips):
  - **Sensor Node v2.0:** Replaced `LM358` with socketed **`LM393`** open-collector comparator + `330 kΩ` hysteresis (`~50 mV`) + `4.7 kΩ` / `22 kΩ` / `BAT85` / `1N4148` bipolar input protection.
  - **Dial Node v2.0:** Added **8× `BAT85`** Schottky clamp diodes on `J3` (`GP21–GP18`) to `+3V3` and `GND`.
  - **Both Nodes:** Standardized on **`APA106-F5`** (`1:DIN, 2:VDD, 3:GND, 4:DOUT(flat)`) in a staggered `1.27 mm` footprint, powered from `VSYS` through a `1N4148` diode drop (`~4.15 V` `LED_VDD`).
- Updated [generate_enclosure.py](../hardware/scripts/generate_enclosure.py) (`94.4 × 80.4 × 35.2 mm`, `33.0 mm` base height, West `J1` + East `J2`/`J3` cutouts, solid South antenna wall, `(65.5, 37.0)` LED window) and regenerated watertight STLs.

### Phase 8 — v2.1 3-Board Split, Coarse Coil Trim, Setup Button Header & Compact `62 × 62 mm` Square Layout
*Hardware modularization for gifted vintage dials & field Wi-Fi setup*

- Split the combined `dial-node` v2.0 PCB into two single-purpose, form-factor-identical boards (`80.0 × 62.0 mm` initially, trimmed to `70.0 × 62.0 mm`, then compacted to **`62.0 × 62.0 mm`** square with a **`53.0 × 53.0 mm`** M3 pattern across all three boards) so builds only populate the hardware actually needed while sharing one compact enclosure (`76.4 × 80.4 × 35.2 mm`, `LED1` window at `(54.0, 13.0)`, unified West `J1`/`J3` slot + single East `J2` slot):
  - **Moving-Coil Dial (`dial-coil` v2.1):** Dedicated `GP12` PWM moving-coil driver (`Q1`/`R1`/`D2`/`J1`) enhanced with `R2` (`100 Ω` floor resistor) + `RV1` (`50 kΩ` Bourns `3296W` failsafe rheostat, CW = more deflection) so arbitrary vintage eBay meters (`50 µA – 30+ mA`) can be coarse-matched to full scale in hardware before software PWM curve calibration.
  - **Stepper Dial (`dial-stepper` v2.1):** Clean `X27.168`/`VID29-05` stepper board with `J3` + 8× `BAT85` clamp diodes (`D2–D9`) packed into a 4-column `P7.62mm` vertical stack in the previously empty left wing (`8` vias: 4 coil-bus clamp vias + 4 under-Pico `STEP_B1`/`STEP_B2` crossover vias).
- Stacked the common right-wing power/LED block into a single top-to-bottom column (`C_BULK`, `J2`, `D1`, `D_LED`, `R_LED`, `C_LED`, `LED1`) to eliminate wasted lower-right copper area, added a common 2-pin `SETUP_BTN` header (`J4`: `GP14` + `GND`) across all three v2.1 boards (`sensor-node`, `dial-coil`, `dial-stepper`) for optional panel momentary pushbuttons (`HoldButton`), standardized `LED1` pads to `0.9 mm` drill (`roundrect` Pad 1) + `>= 0.15 mm` silkscreen strokes, and removed the superseded combined `dial-node/` directory.

---

## 2. Architecture Decision Records (ADRs)

| ID | Decision | Rationale / Why | Trade-offs / Consequences |
| :--- | :--- | :--- | :--- |
| **ADR-1** | **Dual-core `_thread` split on Sensor Node** (`sensor_loop` Core 1, `main_loop` Core 0) | Blocking NTP, TLS, and HTTPS calls on Core 0 previously dropped anemometer pulses. | Requires `_thread.allocate_lock()` synchronization (`data_lock`) and clean thread exit flags. |
| **ADR-2** | **Protected `LM393` comparator front-end on `GP15`** (upgraded from `LM358`) | 60 Hz EMI overwhelmed raw ADC/BJT attempts; `LM393` open-collector output gives crisp `V_OL < 0.15 V` vs RP2350 `0.8 V` `V_IL`, while `4.7 kΩ` + `BAT85`/`1N4148` clamps protect against bipolar AC swings `< -0.3 V` and `330 kΩ` adds `~45 mV` hysteresis. | Clean 0–3.3 V pulses down to `< 1 Hz`; switching threshold (~0.30 V) and hysteresis (~45 mV) set in hardware. |
| **ADR-3** | **Custom `fastrsa` mbedTLS C user module** for RS256 JWT signing | Pure-Python RSA was far too slow and stalled updates during hourly OAuth2 token refreshes. | Fast native signing via MicroPython's bundled mbedTLS; requires a custom `RPI_PICO2_W` MicroPython UF2 and CRT key parameters (`RSA_{N,E,D,P,Q}_HEX`). |
| **ADR-4** | **Bypass vintage meter capacitors; split `dial-coil` (with `RV1` trim) & `dial-stepper` on a common `62 × 62 mm` footprint** | Internal vintage capacitors blocked DC/PWM deflection; separating `dial-coil` and `dial-stepper` eliminates 8–10 unpopulated DNP components per build, while `R2` (`100 Ω`) + `RV1` (`50 kΩ`) safely protects and coarse-scales diverse vintage coils before software calibration. | Three dedicated boards (`sensor-node`, `dial-coil`, `dial-stepper`) fit one enclosure; `settings.json` still selects `"dial"` vs `"dial_stepper"`. |
| **ADR-5** | **Programmatic KiCad 8 (v2.1 compact `62 × 62 mm` full-access wing layout) + Manifold3D generation** | Manual EasyEDA drafting accumulated wiring errors; single-column right-wing power/LED stacking and left-wing `dial-stepper` placement (`J3` + 4-column `P7.62mm` `BAT85` stack) maximize density while accommodating a DIP-8 socket, `3296W` trimpot, `J4` button header, upright `100 µF` bulk cap, `APA106-F5`, and an unobstructed Pico RF Keepout with 0 ERC/DRC/parity errors. | Never hand-edit `hardware/kicad/` files or `BOM.md`; modify `hardware/scripts/generate_*.py` and regenerate (including per-board `sensor-node.zip`, `dial-coil.zip`, and `dial-stepper.zip`). |
| **ADR-6** | **Share `../pico-wifi-ota` as `.mpy` binaries via `uv` + `just`** | Avoids copy-pasting Wi-Fi portal, OTA rollback, and status LED code across multiple Pico projects while keeping firmware binaries compact. | Requires sibling `../pico-wifi-ota` checkout on the host for `just build`/`just deploy`; OTA itself only updates `main.py` (multi-file changes require USB deploy). |
| **ADR-7** | **Unified firmware codebase dispatched by on-device `settings.json`** | Eliminates divergent branches or manual `MODE` edits before flashing sensor vs. dial hardware. | Each Pico stores its own `settings.json` + `wifi.json` + `secrets.py` alongside identical `.py`/`.mpy` code. |

---

## 3. Open Next Steps

- Upload `hardware/sensor-node.zip`, `hardware/dial-coil.zip`, and `hardware/dial-stepper.zip` to PCBJam (press `B` to refill `B.Cu`, export Gerbers with Protel extensions unchecked + Excellon drills — or export directly via local `kicad-cli`), order v2.1 boards from JLCPCB, and test-fit the 3D-printed enclosure.
- When ready for firmware/UI work: add captive-portal / hosted-UI settings (`scale_factor`, `max_duty_cycle` / curve calibration, data-source selection between local sensor RTDB vs external weather stream) leveraging `J4` (`GP14` `HoldButton`) and `../spyder-fbv-bt` patterns.
- Address minor firmware debt documented in [architecture.md](./architecture.md#6-known-quirks-limitations--technical-debt) when convenient (`jwt_auth.py` `None` return guard, `firebase.send_to_firebase` error propagation, `pubsub.py` payload key if Pub/Sub is enabled, and updating `local_dev/` mocks).
