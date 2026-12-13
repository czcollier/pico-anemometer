# Pico Anemometer — Hardware BOM & Fabrication Guide

Both boards are **48.0 mm × 68.0 mm**, 2-layer **1.6 mm FR-4** PCBs with **100% Through-Hole (THT)** components for easy hand-soldering, designed to JLCPCB's standard 2-layer rules (minimum trace 0.30 mm, clearance 0.20 mm, solid bottom GND plane, 4× M3 mounting holes).

## 1. Sensor Node (`sensor-node/`)

Reads the passive magnet/coil cup anemometer via an **LM358** voltage comparator (~0.30 V threshold) and outputs a clean 0–3.3 V digital pulse train to **GP15 (Pico Pin 20)**, with a 5 mm addressable RGB status LED on **GP28 (Pico Pin 34)** mounted outside the Pico footprint for clear visibility through a clear enclosure lid.

| Ref | Component | Value / Spec | Footprint | Qty | Notes |
| --- | --- | --- | --- | --- | --- |
| `U1` | Raspberry Pi Pico 2 W + 2× 1×20 Female Headers | 2.54 mm pitch | Socketed (17.78 mm row spacing) | 1 | Solder female headers first; plug Pico in last |
| `U2` | LM358 Dual Op-Amp | DIP-8 | `DIP-8_W7.62mm` | 1 | Solder flat directly to PCB (nests under Pico) |
| `R1` | Axial Resistor (1/4W or 1/8W) | `100kΩ` | `P10.16mm` horizontal | 1 | Top of ~0.30 V threshold divider |
| `R2` | Axial Resistor (1/4W or 1/8W) | `10kΩ` | `P10.16mm` horizontal | 1 | Bottom of ~0.30 V threshold divider |
| `R3` | Axial Resistor (1/4W or 1/8W) | `10kΩ` | `P10.16mm` horizontal | 1 | Pull-up on LM358 `OUT1` / `GP15` |
| `R4` | Axial Resistor (1/4W or 1/8W) | `330Ω` | `P10.16mm` vertical | 1 | Series data resistor for `LED1` (`GP28`) |
| `C1, C2` | Ceramic Disc Capacitor | `100nF` (0.1 µF) | `P5.00mm` | 2 | Decoupling caps (`C1` LM358, `C2` `LED1`) |
| `LED1` | 5 mm Addressable RGB LED | `PL9823-F5` / `APA106-F5` / Adafruit #1938 | 4-pin inline `P2.00mm` | 1 | `1:DIN, 2:VDD(+3V3), 3:GND, 4:DOUT(flat)` — check datasheet before soldering |
| `D1` | Schottky Diode (Optional) | `1N5817` | `DO-41_P10.16mm` | 1 | Protects USB when using external 5V on `J2` |
| `J1` | 2-Pin Screw Terminal | 5.08 mm (KF301-2P) | `TerminalBlock_2P_P5.08mm` | 1 | Anemometer input (`SIG`, `GND`) |
| `J2` | 2-Pin Screw Terminal (Optional) | 5.08 mm (KF301-2P) | `TerminalBlock_2P_P5.08mm` | 1 | External 5V power (`+5V`, `GND`) |

## 2. Dial Node (`dial-node/`)

Drives the vintage analog wind-speed meter coil directly via **GP12 (Pico Pin 16)** at 1 kHz PWM through a **PN2222A** NPN transistor with flyback protection, plus the same 5 mm addressable RGB status LED on **GP28 (Pico Pin 34)**.

| Ref | Component | Value / Spec | Footprint | Qty | Notes |
| --- | --- | --- | --- | --- | --- |
| `U1` | Raspberry Pi Pico 2 W + 2× 1×20 Female Headers | 2.54 mm pitch | Socketed (17.78 mm row spacing) | 1 | Solder female headers first; plug Pico in last |
| `Q1` | PN2222A NPN Transistor | TO-92 (`1:E, 2:B, 3:C`) | `TO-92_Inline` | 1 | Flat side toward bottom edge; nests under Pico |
| `R1` | Axial Resistor (1/4W or 1/8W) | `1kΩ` | `P10.16mm` horizontal | 1 | Base current-limiting resistor from `GP12` |
| `R2` | Axial Resistor / Jumper | `0Ω` (or `1k–10kΩ`) | `P10.16mm` horizontal | 1 | Use 0 Ω/wire for current `0–1800` PWM scaling, or resistor to expand PWM range |
| `R3` | Axial Resistor (1/4W or 1/8W) | `330Ω` | `P10.16mm` vertical | 1 | Series data resistor for `LED1` (`GP28`) |
| `C1` | Ceramic Disc Capacitor | `100nF` (0.1 µF) | `P5.00mm` | 1 | Decoupling cap for `LED1` |
| `LED1` | 5 mm Addressable RGB LED | `PL9823-F5` / `APA106-F5` / Adafruit #1938 | 4-pin inline `P2.00mm` | 1 | `1:DIN, 2:VDD(+3V3), 3:GND, 4:DOUT(flat)` — check datasheet before soldering |
| `D2` | Fast Switching Diode | `1N4148` | `DO-35_P10.16mm` | 1 | Flyback diode across meter coil |
| `D1` | Schottky Diode (Optional) | `1N5817` | `DO-41_P10.16mm` | 1 | Protects USB when using external 5V on `J2` |
| `J1` | 2-Pin Screw Terminal | 5.08 mm (KF301-2P) | `TerminalBlock_2P_P5.08mm` | 1 | Moving-coil analog dial (`D+`, `D-`) — optional if using `J3` stepper |
| `J2` | 2-Pin Screw Terminal (Optional) | 5.08 mm (KF301-2P) | `TerminalBlock_2P_P5.08mm` | 1 | External 5V power (`+5V`, `GND`) |
| `J3` | 4-Pin Male Header (Optional) | 2.54 mm 1×4 | `PinHeader_1x04_P2.54mm_Vertical` | 1 | `X27.168` / `VID29-05` gauge stepper (`1:GP21/A1, 2:GP20/A2, 3:GP19/B1, 4:GP18/B2`) |

## 3. RGB Status LED Legend (`LED1` + Onboard LED)

| State | Color | Pattern |
| --- | --- | --- |
| **Booting** | Cool White / Blue | Slow flash (`400 ms`, 3×) |
| **Connecting / Reconnecting Wi-Fi** | Blue | Fast flash (`200 ms`) |
| **Captive Portal Active** (`192.168.4.1`) | Purple / Magenta | Fast flash (`200 ms`) |
| **Normal Operation (Healthy)** | Green | Brief `60 ms` heartbeat every `5 s` |
| **Wi-Fi Offline (Waiting to Retry)** | Yellow / Amber | Slow flash (`800 ms`) |
| **Cloud / Auth Error** | Red | Flash (`300 ms`) |
| **OTA Update in Progress** | Cyan | Solid ON |

## 4. Assembly Order (Nested Z-Axis Clearance)
1. **Solder low-profile components first** (resistors, diodes, capacitors, `U2` or `Q1`) flush against the PCB surface (< 4 mm height).
2. **Solder the two 1×20 female header sockets** for `U1` (~8.5 mm height, leaving a ~4.5 mm air gap above the nested components).
3. **Solder `LED1`** on the right edge (verify `DIN / VDD / GND / DOUT` pin order against your exact LED's datasheet!) and the **5.08 mm screw terminals** (`J1`, `J2`) at the bottom edge.
4. **Plug in the Raspberry Pi Pico 2 W** (USB port aligned with the `USB` silkscreen mark at the top edge). Optionally place a strip of Kapton/electrical tape on the underside of the Pico as extra insulation.

## 5. Importing into KiCad 8 / PCBJam & Ordering on JLCPCB
- **KiCad 8:** Unzip `pico-anemometer-kicad8.zip`, open `sensor-node/sensor-node.kicad_pro` or `dial-node/dial-node.kicad_pro`, press **`B`** in PCB Editor to refill the bottom GND copper zone if needed, then export Gerbers + Excellon drill files (`File -> Fabrication Outputs`).
- **PCBJam:** Upload the `.kicad_pcb` / `.kicad_sch` files (or the project folder from the zip) directly, review the 2D/3D layout, and export the JLCPCB fabrication `.zip`.
