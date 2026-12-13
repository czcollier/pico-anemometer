# Pico Anemometer — Hardware BOM & Fabrication Guide (v2.1)

All three boards (**Sensor Node**, **Moving-Coil Dial**, and **Stepper Dial**) share the exact same **80.0 mm × 62.0 mm**, 2-layer **1.6 mm FR-4** PCB form factor with **100% Through-Hole (THT)** components for easy hand-soldering, designed to JLCPCB's standard 2-layer rules (minimum trace 0.35 mm, clearance 0.22 mm, solid bottom GND plane with an explicit **RF Antenna Keepout** under the Pico 2 W antenna, and 4× M3 mounting holes on a 71.0 × 53.0 mm pattern).

All components sit in left/right wings outside the Raspberry Pi Pico 2 W footprint so IC sockets, trimpots, upright capacitors, and probe points remain unobstructed — and every board fits the identical 3D-printed enclosure.

## 1. Sensor Node (`sensor-node/` — v2.1)

Reads the passive magnet/coil cup anemometer via a protected **LM393** open-collector comparator (`~0.30 V` threshold with `~45 mV` hysteresis and bipolar input clamping) and outputs a clean 0–3.3 V digital pulse train to **GP15 (Pico Pin 20)**, with an **APA106-F5** addressable RGB status LED on **GP28 (Pico Pin 34)** and an optional Wi-Fi Setup Hold Button header (`J4`) on **GP14 (Pico Pin 19)**.

| Ref | Component | Value / Spec | Footprint | Qty | Notes |
| --- | --- | --- | --- | --- | --- |
| `U1` | Raspberry Pi Pico 2 W + 2× 1×20 Female Headers | 2.54 mm pitch | Socketed (17.78 mm row spacing) | 1 | Solder female headers without Pico installed; plug Pico in last |
| `U2` | **LM393P / LM393BP / LM393N** Dual Open-Collector Comparator + **8-pin DIP Socket** | DIP-8 (THT only — NOT `LM393D` SOIC-8) | `DIP-8_W7.62mm_Socket` (`0.9 mm` drill) | 1 | Solder DIP socket first; insert LM393 after smoke test |
| `R1` | Axial Resistor (1/4W) | `100kΩ` | `P7.62mm` horizontal | 1 | Top of ~0.30 V threshold divider |
| `R2` | Axial Resistor (1/4W) | `10kΩ` | `P7.62mm` horizontal | 1 | Bottom of ~0.30 V threshold divider |
| `R3` | Axial Resistor (1/4W) | `10kΩ` | `P7.62mm` horizontal | 1 | Open-collector pull-up on LM393 `OUT1` / `GP15` |
| `R4` | Axial Resistor (1/4W) | `330Ω` | `P7.62mm` horizontal | 1 | Series data resistor for `LED1` (`GP28`) |
| `R5` | Axial Resistor (1/4W) | `4.7kΩ` | `P7.62mm` horizontal | 1 | Series current-limiting resistor protecting `IN1+` clamp |
| `R6` | Axial Resistor (1/4W, Optional / safe to DNP) | `22kΩ` | `P7.62mm` horizontal | 1 | Anemometer input pull-down (prevents floating when `J1` unplugged) |
| `R7` | Axial Resistor (1/4W) | `330kΩ` | `P7.62mm` horizontal | 1 | Positive-feedback hysteresis (~45 mV noise immunity) |
| `C1, C2` | Ceramic Disc Capacitor | `100nF` (0.1 µF, 50V) | `P5.00mm` | 2 | Decoupling caps (`C1` LM393, `C2` `LED1`) |
| `C3` | Radial Electrolytic Capacitor | `100µF` (16V+) | `D6.3mm_P2.50mm` | 1 | Bulk decoupling on `VSYS` for Wi-Fi TX bursts (`+` = left pad) |
| `D1` | Schottky Diode (Optional) | `1N5817` | `DO-41_P10.16mm` (`1.1 mm` drill) | 1 | Protects USB when using external 5V on `J2` (DNP if USB-powered) |
| `D2` | Schottky Diode | `BAT85` | `DO-35_P7.62mm` | 1 | Negative half-cycle clamp (`GND → ANEM_CLAMP`) preventing < -0.3 V |
| `D3` | Fast Switching Diode (Optional / safe to DNP) | `1N4148` | `DO-35_P7.62mm` | 1 | Extra positive gust clamp (`ANEM_CLAMP → +3V3`; LM393 inputs are +36 V tolerant) |
| `D4` | Fast Switching Diode | `1N4148` | `DO-35_P7.62mm` | 1 | Drops `VSYS` (~4.75 V) to ~4.15 V `LED_VDD` for `APA106-F5` (`V_IH < 3.3 V`) |
| `LED1` | 5 mm Addressable RGB LED | **`APA106-F5`** (e.g. SparkFun `COM-12877`) | Staggered `1.27 mm` pitch (`0.9 mm` drill) | 1 | Verify pin order **`1:DIN, 2:VDD, 3:GND, 4:DOUT(flat)`** before soldering — do NOT drop in `PL9823-F5` |
| `J1` | 2-Pin Screw Terminal | 5.08 mm (KF301-2P) | `TerminalBlock_2P_P5.08mm` | 1 | Anemometer input (`SIG`, `GND`, opening faces West) |
| `J2` | 2-Pin Screw Terminal (Optional) | 5.08 mm (KF301-2P) | `TerminalBlock_2P_P5.08mm` | 1 | External 5V power (`+5V`, `GND`, opening faces East; DNP if USB-powered) |
| `J4` | 2-Pin Male Header (Optional) | 2.54 mm 1×2 | `PinHeader_1x02_P2.54mm_Vertical` | 1 | Momentary Wi-Fi Setup Hold Button (`1:GP14`, `2:GND`, hold 2 s to open captive portal) |

## 2. Moving-Coil Dial Node (`dial-coil/` — v2.1)

Dedicated analog dial board driving vintage moving-coil wind meters (`50 µA` to `30+ mA`) via **GP12 (Pico Pin 16)** at 1 kHz PWM through a **PN2222A** NPN transistor (`J1`), a **100 Ω** floor resistor (`R2`) + **50 kΩ** multi-turn trimpot (`RV1`) for coarse full-scale hardware matching, `1N4148` coil flyback (`D2`), the **APA106-F5** status LED on **GP28**, and the optional Wi-Fi Setup Hold Button header (`J4`) on **GP14**.

| Ref | Component | Value / Spec | Footprint | Qty | Notes |
| --- | --- | --- | --- | --- | --- |
| `U1` | Raspberry Pi Pico 2 W + 2× 1×20 Female Headers | 2.54 mm pitch | Socketed (17.78 mm row spacing) | 1 | Solder female headers without Pico installed; plug Pico in last |
| `Q1` | **`PN2222A`** (or `2N3904` drop-in) NPN Transistor | TO-92 (`1:E, 2:B, 3:C`) | `TO-92_Inline_Wide` | 1 | Flat side toward South. **Caution:** Do NOT substitute `P2N2222A` (reversed `C-B-E` pinout!) |
| `R1` | Axial Resistor (1/4W) | `1kΩ` | `P7.62mm` horizontal | 1 | Base current-limiting resistor from `GP12` |
| `R2` | Axial Resistor / Jumper | `100Ω` *(or `0Ω` jumper)* | `P10.16mm` horizontal | 1 | Series safety floor resistor for `RV1` (`3.3 V / 100 Ω ≈ 31 mA` max even at full CW stop) |
| `RV1` | Multi-Turn Cermet Trimpot | **`50kΩ`** (Bourns `3296W` vertical) | `Bourns_3296W_Vertical` | 1 | Failsafe rheostat coarse full-scale trim (**CW = higher needle deflection**; jumper Pins 2–3 to bypass if using pure software scaling) |
| `R3` | Axial Resistor (1/4W) | `330Ω` | `P7.62mm` horizontal | 1 | Series data resistor for `LED1` (`GP28`) |
| `C1` | Ceramic Disc Capacitor | `100nF` (0.1 µF, 50V) | `P5.00mm` | 1 | Decoupling cap for `LED1` |
| `C2` | Radial Electrolytic Capacitor | `100µF` (16V+) | `D6.3mm_P2.50mm` | 1 | Bulk decoupling on `VSYS` for Wi-Fi TX bursts (`+` = left pad) |
| `D1` | Schottky Diode (Optional) | `1N5817` | `DO-41_P10.16mm` (`1.1 mm` drill) | 1 | Protects USB when using external 5V on `J2` (DNP if USB-powered) |
| `D2` | Fast Switching Diode | `1N4148` | `DO-35_P7.62mm` | 1 | Flyback diode across analog meter coil (`J1`) |
| `D3` | Fast Switching Diode | `1N4148` | `DO-35_P7.62mm` | 1 | Drops `VSYS` (~4.75 V) to ~4.15 V `LED_VDD` for `APA106-F5` |
| `LED1` | 5 mm Addressable RGB LED | **`APA106-F5`** (e.g. SparkFun `COM-12877`) | Staggered `1.27 mm` pitch (`0.9 mm` drill) | 1 | Verify pin order **`1:DIN, 2:VDD, 3:GND, 4:DOUT(flat)`** before soldering — do NOT drop in `PL9823-F5` |
| `J1` | 2-Pin Screw Terminal | 5.08 mm (KF301-2P) | `TerminalBlock_2P_P5.08mm` | 1 | Moving-coil analog dial (`D+`, `D-`, opening faces West) |
| `J2` | 2-Pin Screw Terminal (Optional) | 5.08 mm (KF301-2P) | `TerminalBlock_2P_P5.08mm` | 1 | External 5V power (`+5V`, `GND`, opening faces East; DNP if USB-powered) |
| `J4` | 2-Pin Male Header (Optional) | 2.54 mm 1×2 | `PinHeader_1x02_P2.54mm_Vertical` | 1 | Momentary Wi-Fi Setup Hold Button (`1:GP14`, `2:GND`, hold 2 s to open captive portal) |

> **Vintage Moving-Coil Calibration Guide (`RV1` + Software):** Before connecting an unknown eBay meter, set `RV1` **fully counter-clockwise (`~50 kΩ`)**, command full-scale test PWM (or `50–100%` duty) from software, and turn `RV1` **clockwise** until the needle reaches roughly `100–110%` of full scale. Then fine-tune `min` / `max` PWM duty cycles and curve points in firmware / web UI with full 16-bit timer resolution and zero risk of slamming delicate `50 µA–1 mA` meter movements.

## 3. Stepper Dial Node (`dial-stepper/` — v2.1)

Dedicated stepper gauge board driving bipolar **X27.168 / VID29-05** instrument steppers (`270° / 315°`) directly from **GP21–GP18 (`J3`)** protected by **8× BAT85** Schottky clamp diodes (`D2–D9`), with the **APA106-F5** status LED on **GP28** and the optional Wi-Fi Setup Hold Button header (`J4`) on **GP14**.

| Ref | Component | Value / Spec | Footprint | Qty | Notes |
| --- | --- | --- | --- | --- | --- |
| `U1` | Raspberry Pi Pico 2 W + 2× 1×20 Female Headers | 2.54 mm pitch | Socketed (17.78 mm row spacing) | 1 | Solder female headers without Pico installed; plug Pico in last |
| `R1` | Axial Resistor (1/4W) | `330Ω` | `P7.62mm` horizontal | 1 | Series data resistor for `LED1` (`GP28`) |
| `C1` | Ceramic Disc Capacitor | `100nF` (0.1 µF, 50V) | `P5.00mm` | 1 | Decoupling cap for `LED1` |
| `C2` | Radial Electrolytic Capacitor | `100µF` (16V+) | `D6.3mm_P2.50mm` | 1 | Bulk decoupling on `VSYS` for Wi-Fi TX bursts (`+` = left pad) |
| `D1` | Schottky Diode (Optional) | `1N5817` | `DO-41_P10.16mm` (`1.1 mm` drill) | 1 | Protects USB when using external 5V on `J2` (DNP if USB-powered) |
| `D2–D9` | Schottky Clamp Diodes | `BAT85` | `DO-35_P10.16mm` | 8 | Inductive kickback clamps to `+3V3` (`D6–D9`) & `GND` (`D2–D5`) on `STEP_A1..B2` |
| `D10` | Fast Switching Diode | `1N4148` | `DO-35_P7.62mm` | 1 | Drops `VSYS` (~4.75 V) to ~4.15 V `LED_VDD` for `APA106-F5` |
| `LED1` | 5 mm Addressable RGB LED | **`APA106-F5`** (e.g. SparkFun `COM-12877`) | Staggered `1.27 mm` pitch (`0.9 mm` drill) | 1 | Verify pin order **`1:DIN, 2:VDD, 3:GND, 4:DOUT(flat)`** before soldering — do NOT drop in `PL9823-F5` |
| `J2` | 2-Pin Screw Terminal (Optional) | 5.08 mm (KF301-2P) | `TerminalBlock_2P_P5.08mm` | 1 | External 5V power (`+5V`, `GND`, opening faces East; DNP if USB-powered) |
| `J3` | 4-Pin Male Header | 2.54 mm 1×4 | `PinHeader_1x04_P2.54mm_Vertical` | 1 | `X27.168` / `VID29-05` stepper (`1:GP21/A1, 2:GP20/A2, 3:GP19/B1, 4:GP18/B2`) |
| `J4` | 2-Pin Male Header (Optional) | 2.54 mm 1×2 | `PinHeader_1x02_P2.54mm_Vertical` | 1 | Momentary Wi-Fi Setup Hold Button (`1:GP14`, `2:GND`, hold 2 s to open captive portal) |

## 4. RGB Status LED Legend (`LED1` + Onboard LED)

| State | Color | Pattern |
| --- | --- | --- |
| **Booting** | Cool White / Blue | Slow flash (`400 ms`, 3×) |
| **Connecting / Reconnecting Wi-Fi** | Blue | Fast flash (`200 ms`) |
| **Captive Portal Active** (`192.168.4.1`) | Purple / Magenta | Fast flash (`200 ms`) |
| **Normal Operation (Healthy)** | Green | Brief `60 ms` heartbeat every `5 s` |
| **Wi-Fi Offline (Waiting to Retry)** | Yellow / Amber | Slow flash (`800 ms`) |
| **Cloud / Auth Error** | Red | Flash (`300 ms`) |
| **OTA Update in Progress** | Cyan | Solid ON |

## 5. Assembly Order (Shortest-to-Tallest)
1. **Axial resistors** (`R1–R7` / `R1–R3` / `R1`) — verify resistance values with a multimeter before soldering.
2. **Diodes** (`D1–D4` / `D1–D3` / `D1–D10`) — align silver/black cathode band with the silkscreen cathode stripe & square pad (`Pin 1`).
3. **DIP-8 IC socket (`U2` on Sensor Node)** — align U-notch to North silkscreen notch. **Do NOT insert `LM393` yet.**
4. **Ceramic capacitors (`100 nF`)** and **`PN2222A` transistor (`Q1` on Moving-Coil Dial)** — orient `Q1` flat side South.
5. **1×20 female headers (`U1`)**, **`J3` stepper header**, and **`J4` setup button header** — solder **without the Pico installed** (tack two diagonal corners first).
6. **`LED1` (`APA106-F5`)** — match the flat edge of the 5 mm lens to the silkscreen flat mark (`DO` / Pin 4) and gently stagger leads into the 1.27 mm staggered pads.
7. **Bourns `3296W` trimpot (`RV1` on Moving-Coil Dial)** and **Electrolytic bulk cap (`100 µF`)** — match `RV1` adjustment-screw circle (`Pin 1`) to silkscreen and cap long `+` lead into square `+` pad (`Pin 1`).
8. **Screw terminals (`J1`, `J2`)** — wire openings face outward (West for `J1`, East for `J2`, aligned with the double-line silkscreen bar).

## 6. Pre-Power-On Multimeter Smoke Test
Perform **before** inserting `LM393` (`U2`) or `Pico 2 W` (`U1`):
1. **Visual check:** Inspect top and bottom solder joints for bridges, cold joints, and unclipped leads.
2. **Resistance check (power OFF):** Verify no dead short between `+5V_EXT` and `GND`, `VSYS` and `GND`, or `+3V3` and `GND`.
3. **Diode & power check:** With `5 V` applied to `J2` (no Pico/LM393 seated), confirm `VSYS ≈ 4.65–4.80 V` and `LED_VDD ≈ 3.95–4.25 V`. Disconnect power.
4. **Final seat:** Seat `LM393` (notch North) and `Pico 2 W` (USB North), then power on and verify boot flash + REPL.

## 7. PCBJam & JLCPCB Fabrication Workflow
- Upload `hardware/sensor-node.zip`, `hardware/dial-coil.zip`, or `hardware/dial-stepper.zip` directly to **[PCBJam](https://app.pcbjam.com/)**.
- Press **`B`** to refill the `B.Cu` ground pour and verify the `ANTENNA KEEPOUT` stays copper-free, then run **Inspect → Design Rules Checker → Run DRC** (0 Errors, 0 Unconnected Items).
- Export Gerbers (**UNCHECK `Use Protel filename extensions`**) + Excellon drill files (`*-PTH.drl`, `*-NPTH.drl`), flatten `gerbers/` to the zip root, and inspect in JLCPCB's Gerber Viewer before ordering (`FR-4`, `2 layers`, `1.6 mm`, `1 oz`, `HASL(with lead)`, `Tented` vias).
