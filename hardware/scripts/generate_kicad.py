#!/usr/bin/env python3
"""
Generate KiCad 8 schematics (.kicad_sch), PCBs (.kicad_pcb), and projects (.kicad_pro)
for the Pico Anemometer v2.1 3-board family:
  - sensor-node  (LM393 anemometer receiver)
  - dial-coil    (moving-coil PWM gauge + coarse RV1 calibration trimpot)
  - dial-stepper (X27.168 / VID29-05 stepper + 8x BAT85 clamp diodes)
plus BOM.md, per-board PCBJam zips, and a combined archive.
"""

import json
import math
import os
import uuid
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KICAD_DIR = os.path.join(ROOT, "kicad")
ZIP_PATH = os.path.join(ROOT, "pico-anemometer-kicad8.zip")
SENSOR_ZIP_PATH = os.path.join(ROOT, "sensor-node.zip")
DIAL_COIL_ZIP_PATH = os.path.join(ROOT, "dial-coil.zip")
DIAL_STEPPER_ZIP_PATH = os.path.join(ROOT, "dial-stepper.zip")

BOARD_X0 = 100.0
BOARD_Y0 = 100.0
BOARD_W = 62.0
BOARD_H = 62.0
PICO_CX = 136.0
PICO_CY = 131.0

# T-shaped RF keepout zone under the Raspberry Pi Pico 2 W PCB antenna (South end)
RF_KEEPOUT_POLY = [
    (128.6, 143.5),
    (143.4, 143.5),
    (143.4, 156.6),
    (147.5, 156.6),
    (147.5, 162.0),
    (124.5, 162.0),
    (124.5, 156.6),
    (128.6, 156.6),
]

MOUNT_HOLE_COORDS = [
    (BOARD_X0 + 4.5, BOARD_Y0 + 4.5),
    (BOARD_X0 + BOARD_W - 4.5, BOARD_Y0 + 4.5),
    (BOARD_X0 + 4.5, BOARD_Y0 + BOARD_H - 4.5),
    (BOARD_X0 + BOARD_W - 4.5, BOARD_Y0 + BOARD_H - 4.5),
]


def uid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"pico-anemometer:{seed}"))


# ---------------------------------------------------------------------------
# Raspberry Pi Pico 2 W Pinout (Pins 1..40, matching official datasheet)
# ---------------------------------------------------------------------------
PICO_PINS = [
    # Left side (top to bottom): 1..20
    (1, "GP0", "bidirectional"),
    (2, "GP1", "bidirectional"),
    (3, "GND", "power_in"),
    (4, "GP2", "bidirectional"),
    (5, "GP3", "bidirectional"),
    (6, "GP4", "bidirectional"),
    (7, "GP5", "bidirectional"),
    (8, "GND", "power_in"),
    (9, "GP6", "bidirectional"),
    (10, "GP7", "bidirectional"),
    (11, "GP8", "bidirectional"),
    (12, "GP9", "bidirectional"),
    (13, "GND", "power_in"),
    (14, "GP10", "bidirectional"),
    (15, "GP11", "bidirectional"),
    (16, "GP12", "bidirectional"),
    (17, "GP13", "bidirectional"),
    (18, "GND", "power_in"),
    (19, "GP14", "bidirectional"),
    (20, "GP15", "bidirectional"),
    # Right side (bottom to top): 21..40
    (21, "GP16", "bidirectional"),
    (22, "GP17", "bidirectional"),
    (23, "GND", "power_in"),
    (24, "GP18", "bidirectional"),
    (25, "GP19", "bidirectional"),
    (26, "GP20", "bidirectional"),
    (27, "GP21", "bidirectional"),
    (28, "GND", "power_in"),
    (29, "GP22", "bidirectional"),
    (30, "RUN", "input"),
    (31, "GP26_ADC0", "bidirectional"),
    (32, "GP27_ADC1", "bidirectional"),
    (33, "GND_AGND", "power_in"),
    (34, "GP28_ADC2", "bidirectional"),
    (35, "ADC_VREF", "passive"),
    (36, "3V3_OUT", "power_out"),
    (37, "3V3_EN", "input"),
    (38, "GND", "power_in"),
    (39, "VSYS", "power_in"),
    (40, "VBUS", "power_out"),
]

PICO_PIN_NAMES = {p[0]: p[1] for p in PICO_PINS}
PICO_GND_PINS = [3, 8, 13, 18, 23, 28, 33, 38]


def pico_pad_pos(pin_num: int, cx: float = 0.0, cy: float = 0.0):
    """Return (x, y) in mm relative to Pico footprint center."""
    if 1 <= pin_num <= 20:
        x = cx - 8.89
        y = (cy - 24.13) + (pin_num - 1) * 2.54
    elif 21 <= pin_num <= 40:
        x = cx + 8.89
        y = (cy + 24.13) - (pin_num - 21) * 2.54
    else:
        raise ValueError(f"Invalid Pico pin: {pin_num}")
    return (round(x, 3), round(y, 3))


def rot_pcb(x: float, y: float, angle_deg: float):
    """KiCad PCB CCW rotation in Y-down coordinates."""
    rad = math.radians(angle_deg)
    c, s = math.cos(rad), math.sin(rad)
    return (x * c + y * s, -x * s + y * c)


# ---------------------------------------------------------------------------
# KiCad 8 Project (.kicad_pro)
# ---------------------------------------------------------------------------
def make_kicad_pro(name: str) -> str:
    pro = {
        "board": {
            "3dviewports": [],
            "design_settings": {
                "defaults": {
                    "board_outline_line_width": 0.15,
                    "copper_line_width": 0.25,
                    "copper_text_italic": False,
                    "copper_text_size_h": 1.5,
                    "copper_text_size_v": 1.5,
                    "copper_text_thickness": 0.3,
                    "copper_text_upright": False,
                    "courtyard_line_width": 0.05,
                    "dimension_precision": 4,
                    "dimension_units": 3,
                    "fab_line_width": 0.1,
                    "fab_text_italic": False,
                    "fab_text_size_h": 1.0,
                    "fab_text_size_v": 1.0,
                    "fab_text_thickness": 0.15,
                    "fab_text_upright": False,
                    "other_line_width": 0.15,
                    "other_text_italic": False,
                    "other_text_size_h": 1.0,
                    "other_text_size_v": 1.0,
                    "other_text_thickness": 0.15,
                    "other_text_upright": False,
                    "pads": {
                        "drill": 0.8,
                        "height": 1.5,
                        "width": 1.5
                    },
                    "silk_line_width": 0.15,
                    "silk_text_italic": False,
                    "silk_text_size_h": 1.0,
                    "silk_text_size_v": 1.0,
                    "silk_text_thickness": 0.15,
                    "silk_text_upright": False,
                    "zones": {
                        "min_clearance": 0.25
                    }
                },
                "rules": {
                    "min_clearance": 0.2,
                    "min_copper_edge_clearance": 0.5,
                    "min_hole_clearance": 0.25,
                    "min_hole_to_hole": 0.25,
                    "min_microvia_diameter": 0.2,
                    "min_microvia_drill": 0.1,
                    "min_silk_clearance": 0.15,
                    "min_through_hole_diameter": 0.3,
                    "min_track_width": 0.2,
                    "min_via_annular_width": 0.15,
                    "min_via_diameter": 0.6
                }
            },
            "layer_presets": [],
            "viewports": []
        },
        "meta": {
            "filename": f"{name}.kicad_pro",
            "version": 1
        },
        "net_settings": {
            "classes": [
                {
                    "bus_width": 12,
                    "clearance": 0.2,
                    "diff_pair_gap": 0.25,
                    "diff_pair_via_gap": 0.25,
                    "diff_pair_width": 0.2,
                    "line_style": 0,
                    "microvia_diameter": 0.3,
                    "microvia_drill": 0.1,
                    "name": "Default",
                    "pcb_color": "rgba(0, 0, 0, 0.000)",
                    "schematic_color": "rgba(0, 0, 0, 0.000)",
                    "track_width": 0.35,
                    "via_diameter": 0.8,
                    "via_drill": 0.4,
                    "wire_width": 6
                }
            ],
            "meta": {"version": 3},
            "net_colors": None,
            "netclass_assignments": None,
            "netclass_patterns": []
        },
        "pcbnew": {
            "last_paths": {
                "gencad": "",
                "idf": "",
                "netlist": "",
                "specctra_dsn": "",
                "step": "",
                "vrml": ""
            },
            "page_layout_descr_file": ""
        },
        "schematic": {
            "drawing": {
                "dashed_lines_dash_length_ratio": 12.0,
                "dashed_lines_gap_length_ratio": 3.0,
                "default_line_thickness": 6.0,
                "default_text_size": 50.0,
                "field_names": [],
                "intersheets_ref_own_page": False,
                "intersheets_ref_prefix": "",
                "intersheets_ref_short": False,
                "intersheets_ref_show": False,
                "intersheets_ref_suffix": "",
                "junction_size_choice": 3,
                "label_size_ratio": 0.375,
                "pin_symbol_size": 25.0,
                "text_offset_ratio": 0.15
            },
            "meta": {"version": 1},
            "page_layout_descr_file": ""
        },
        "sheets": [
            [uid(f"{name}:root_sheet"), "Root"]
        ],
        "text_variables": {}
    }
    return json.dumps(pro, indent=2) + "\n"


# ---------------------------------------------------------------------------
# KiCad 8 Schematic Library Symbol Builders
# ---------------------------------------------------------------------------
def lib_sym_pico() -> str:
    """Self-contained 40-pin Raspberry Pi Pico 2 W schematic symbol."""
    lines = [
        '    (symbol "Custom:RaspberryPi_Pico_2W"',
        '      (in_bom yes)',
        '      (on_board yes)',
        '      (property "Reference" "U" (at 0 30.48 0) (effects (font (size 1.27 1.27))))',
        '      (property "Value" "RaspberryPi_Pico_2W" (at 0 -30.48 0) (effects (font (size 1.27 1.27))))',
        '      (property "Footprint" "Custom:RaspberryPi_Pico_Socketed" (at 0 -33.02 0) (effects (font (size 1.27 1.27)) hide))',
        '      (property "Datasheet" "https://datasheets.raspberrypi.com/picow/pico-2-w-datasheet.pdf" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        '      (symbol "RaspberryPi_Pico_2W_0_1"',
        '        (rectangle (start -15.24 26.67) (end 15.24 -26.67) (stroke (width 0.254) (type default)) (fill (type background)))',
        '      )',
        '      (symbol "RaspberryPi_Pico_2W_1_1"',
    ]
    for pnum, pname, ptype in PICO_PINS:
        if 1 <= pnum <= 20:
            y = round(24.13 - (pnum - 1) * 2.54, 2)
            lines.append(
                f'        (pin {ptype} line (at -17.78 {y} 0) (length 2.54) '
                f'(name "{pname}" (effects (font (size 1.0 1.0)))) '
                f'(number "{pnum}" (effects (font (size 1.0 1.0)))))'
            )
        else:
            y = round(-24.13 + (pnum - 21) * 2.54, 2)
            lines.append(
                f'        (pin {ptype} line (at 17.78 {y} 180) (length 2.54) '
                f'(name "{pname}" (effects (font (size 1.0 1.0)))) '
                f'(number "{pnum}" (effects (font (size 1.0 1.0)))))'
            )
    lines.append('      )')
    lines.append('    )')
    return "\n".join(lines)


def lib_sym_lm393() -> str:
    """Single-unit DIP-8 LM393 dual open-collector comparator symbol."""
    return """    (symbol "Custom:LM393_DIP8"
      (in_bom yes)
      (on_board yes)
      (property "Reference" "U" (at 0 8.89 0) (effects (font (size 1.27 1.27))))
      (property "Value" "LM393" (at 0 -8.89 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "Package_DIP:DIP-8_W7.62mm_Socket" (at 0 -11.43 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "https://www.ti.com/lit/ds/symlink/lm393.pdf" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "LM393_DIP8_0_1"
        (rectangle (start -7.62 6.35) (end 7.62 -6.35) (stroke (width 0.254) (type default)) (fill (type background)))
      )
      (symbol "LM393_DIP8_1_1"
        (pin open_collector line (at -10.16 3.81 0) (length 2.54) (name "OUT1" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))
        (pin input line (at -10.16 1.27 0) (length 2.54) (name "IN1-" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))
        (pin input line (at -10.16 -1.27 0) (length 2.54) (name "IN1+" (effects (font (size 1.0 1.0)))) (number "3" (effects (font (size 1.0 1.0)))))
        (pin power_in line (at -10.16 -3.81 0) (length 2.54) (name "GND" (effects (font (size 1.0 1.0)))) (number "4" (effects (font (size 1.0 1.0)))))
        (pin input line (at 10.16 -3.81 180) (length 2.54) (name "IN2+" (effects (font (size 1.0 1.0)))) (number "5" (effects (font (size 1.0 1.0)))))
        (pin input line (at 10.16 -1.27 180) (length 2.54) (name "IN2-" (effects (font (size 1.0 1.0)))) (number "6" (effects (font (size 1.0 1.0)))))
        (pin open_collector line (at 10.16 1.27 180) (length 2.54) (name "OUT2" (effects (font (size 1.0 1.0)))) (number "7" (effects (font (size 1.0 1.0)))))
        (pin power_in line (at 10.16 3.81 180) (length 2.54) (name "VCC" (effects (font (size 1.0 1.0)))) (number "8" (effects (font (size 1.0 1.0)))))
      )
    )"""


def lib_sym_resistor() -> str:
    return """    (symbol "Device:R"
      (pin_numbers hide)
      (pin_names (offset 0))
      (in_bom yes)
      (on_board yes)
      (property "Reference" "R" (at 2.032 0 90) (effects (font (size 1.27 1.27))))
      (property "Value" "R" (at 0 0 90) (effects (font (size 1.27 1.27))))
      (property "Footprint" "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal" (at -1.778 0 90) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "R_0_1"
        (rectangle (start -1.016 -2.54) (end 1.016 2.54) (stroke (width 0.254) (type default)) (fill (type none)))
      )
      (symbol "R_1_1"
        (pin passive line (at 0 3.81 270) (length 1.27) (name "~" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
        (pin passive line (at 0 -3.81 90) (length 1.27) (name "~" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))
      )
    )"""


def lib_sym_capacitor() -> str:
    return """    (symbol "Device:C"
      (pin_numbers hide)
      (pin_names (offset 0.254))
      (in_bom yes)
      (on_board yes)
      (property "Reference" "C" (at 0.635 2.54 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Value" "C" (at 0.635 -2.54 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Footprint" "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "C_0_1"
        (polyline (pts (xy -2.032 -0.762) (xy 2.032 -0.762)) (stroke (width 0.508) (type default)) (fill (type none)))
        (polyline (pts (xy -2.032 0.762) (xy 2.032 0.762)) (stroke (width 0.508) (type default)) (fill (type none)))
      )
      (symbol "C_1_1"
        (pin passive line (at 0 3.81 270) (length 3.048) (name "~" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
        (pin passive line (at 0 -3.81 90) (length 3.048) (name "~" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))
      )
    )"""


def lib_sym_cap_polarized() -> str:
    """Polarized radial electrolytic capacitor (Pin 1 = +, Pin 2 = -)."""
    return """    (symbol "Device:C_Polarized"
      (pin_numbers hide)
      (pin_names (offset 0.254))
      (in_bom yes)
      (on_board yes)
      (property "Reference" "C" (at 0.635 2.54 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Value" "C_Polarized" (at 0.635 -2.54 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Footprint" "Capacitor_THT:CP_Radial_D6.3mm_P2.50mm" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "C_Polarized_0_1"
        (rectangle (start -2.032 0.762) (end 2.032 0.254) (stroke (width 0) (type default)) (fill (type outline)))
        (polyline (pts (xy -1.778 2.032) (xy -0.762 2.032)) (stroke (width 0.254) (type default)) (fill (type none)))
        (polyline (pts (xy -1.27 1.524) (xy -1.27 2.54)) (stroke (width 0.254) (type default)) (fill (type none)))
        (arc (start -2.032 -1.016) (mid 0 -0.508) (end 2.032 -1.016) (stroke (width 0.508) (type default)) (fill (type none)))
      )
      (symbol "C_Polarized_1_1"
        (pin passive line (at 0 3.81 270) (length 3.048) (name "+" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))
        (pin passive line (at 0 -3.81 90) (length 2.794) (name "-" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))
      )
    )"""


def lib_sym_diode() -> str:
    """Standard Diode (Pin 1 = K cathode, Pin 2 = A anode, standard KiCad convention)."""
    return """    (symbol "Device:D"
      (pin_numbers hide)
      (pin_names (offset 1.016) hide)
      (in_bom yes)
      (on_board yes)
      (property "Reference" "D" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
      (property "Value" "D" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "D_0_1"
        (polyline (pts (xy -1.27 1.27) (xy -1.27 -1.27)) (stroke (width 0.254) (type default)) (fill (type none)))
        (polyline (pts (xy 1.27 0) (xy -1.27 0)) (stroke (width 0) (type default)) (fill (type none)))
        (polyline (pts (xy 1.27 1.27) (xy 1.27 -1.27) (xy -1.27 0) (xy 1.27 1.27)) (stroke (width 0.254) (type default)) (fill (type none)))
      )
      (symbol "D_1_1"
        (pin passive line (at -3.81 0 0) (length 2.54) (name "K" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
        (pin passive line (at 3.81 0 180) (length 2.54) (name "A" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))
      )
    )"""


def lib_sym_pn2222() -> str:
    """PN2222A NPN Transistor (TO-92: 1=E, 2=B, 3=C)."""
    return """    (symbol "Transistor_BJT:PN2222A"
      (in_bom yes)
      (on_board yes)
      (property "Reference" "Q" (at 5.08 1.905 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Value" "PN2222A" (at 5.08 0 0) (effects (font (size 1.27 1.27)) (justify left)))
      (property "Footprint" "Package_TO_SOT_THT:TO-92_Inline_Wide" (at 5.08 -1.905 0) (effects (font (size 1.27 1.27)) (justify left) hide))
      (property "Datasheet" "https://www.onsemi.com/pub/Collateral/PN2222-D.PDF" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "PN2222A_0_1"
        (polyline (pts (xy 0.635 0.635) (xy 2.54 2.54)) (stroke (width 0) (type default)) (fill (type none)))
        (polyline (pts (xy 0.635 -0.635) (xy 2.54 -2.54)) (stroke (width 0) (type default)) (fill (type none)))
        (polyline (pts (xy 0.635 1.905) (xy 0.635 -1.905)) (stroke (width 0.508) (type default)) (fill (type none)))
        (polyline (pts (xy 1.27 -1.778) (xy 1.778 -1.27) (xy 2.286 -2.286) (xy 1.27 -1.778)) (stroke (width 0) (type default)) (fill (type outline)))
        (circle (center 1.27 0) (radius 2.8194) (stroke (width 0.254) (type default)) (fill (type none)))
      )
      (symbol "PN2222A_1_1"
        (pin passive line (at 2.54 -5.08 90) (length 2.54) (name "E" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))
        (pin input line (at -5.08 0 0) (length 5.715) (name "B" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))
        (pin passive line (at 2.54 5.08 270) (length 2.54) (name "C" (effects (font (size 1.0 1.0)))) (number "3" (effects (font (size 1.0 1.0)))))
      )
    )"""


def lib_sym_conn_2p() -> str:
    return """    (symbol "Connector:Screw_Terminal_01x02"
      (in_bom yes)
      (on_board yes)
      (property "Reference" "J" (at 0 5.08 0) (effects (font (size 1.27 1.27))))
      (property "Value" "Screw_Terminal_01x02" (at 0 -5.08 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "TerminalBlock:TerminalBlock_bornier-2_P5.08mm" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "Screw_Terminal_01x02_0_1"
        (rectangle (start -2.54 3.81) (end 2.54 -3.81) (stroke (width 0.254) (type default)) (fill (type background)))
      )
      (symbol "Screw_Terminal_01x02_1_1"
        (pin passive line (at -5.08 1.27 0) (length 2.54) (name "Pin_1" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))
        (pin passive line (at -5.08 -1.27 0) (length 2.54) (name "Pin_2" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))
      )
    )"""


def lib_sym_conn_2p_hdr() -> str:
    """2-pin 2.54 mm vertical pin header symbol (Pin 1 = BTN, Pin 2 = GND)."""
    return """    (symbol "Connector:Conn_01x02_Pin"
      (in_bom yes)
      (on_board yes)
      (property "Reference" "J" (at 0 5.08 0) (effects (font (size 1.27 1.27))))
      (property "Value" "Conn_01x02_Pin" (at 0 -5.08 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "Conn_01x02_Pin_0_1"
        (rectangle (start -2.54 3.81) (end 2.54 -3.81) (stroke (width 0.254) (type default)) (fill (type background)))
      )
      (symbol "Conn_01x02_Pin_1_1"
        (pin passive line (at -5.08 1.27 0) (length 2.54) (name "BTN" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))
        (pin passive line (at -5.08 -1.27 0) (length 2.54) (name "GND" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))
      )
    )"""


def lib_sym_trimpot() -> str:
    """Bourns 3296W multi-turn trimpot symbol (1=CCW, 2=Wiper, 3=CW)."""
    return """    (symbol "Device:R_Potentiometer_Trim"
      (pin_names (offset 1.016) hide)
      (in_bom yes)
      (on_board yes)
      (property "Reference" "RV" (at -4.445 0 90) (effects (font (size 1.27 1.27))))
      (property "Value" "50k" (at -2.54 0 90) (effects (font (size 1.27 1.27))))
      (property "Footprint" "Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "https://www.bourns.com/pdfs/3296.pdf" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "R_Potentiometer_Trim_0_1"
        (rectangle (start 1.016 2.54) (end -1.016 -2.54) (stroke (width 0.254) (type default)) (fill (type none)))
        (polyline (pts (xy 1.524 0.762) (xy 1.524 -0.762)) (stroke (width 0) (type default)) (fill (type none)))
        (polyline (pts (xy 2.54 0) (xy 1.524 0)) (stroke (width 0) (type default)) (fill (type none)))
      )
      (symbol "R_Potentiometer_Trim_1_1"
        (pin passive line (at 0 3.81 270) (length 1.27) (name "1" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))
        (pin passive line (at 3.81 0 180) (length 1.27) (name "2" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))
        (pin passive line (at 0 -3.81 90) (length 1.27) (name "3" (effects (font (size 1.0 1.0)))) (number "3" (effects (font (size 1.0 1.0)))))
      )
    )"""


def lib_sym_conn_4p() -> str:
    return """    (symbol "Connector:Conn_01x04_Pin"
      (in_bom yes)
      (on_board yes)
      (property "Reference" "J" (at 0 7.62 0) (effects (font (size 1.27 1.27))))
      (property "Value" "Conn_01x04_Pin" (at 0 -7.62 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "Conn_01x04_Pin_0_1"
        (rectangle (start -2.54 5.08) (end 2.54 -5.08) (stroke (width 0.254) (type default)) (fill (type background)))
      )
      (symbol "Conn_01x04_Pin_1_1"
        (pin passive line (at -5.08 3.81 0) (length 2.54) (name "A1" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))
        (pin passive line (at -5.08 1.27 0) (length 2.54) (name "A2" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))
        (pin passive line (at -5.08 -1.27 0) (length 2.54) (name "B1" (effects (font (size 1.0 1.0)))) (number "3" (effects (font (size 1.0 1.0)))))
        (pin passive line (at -5.08 -3.81 0) (length 2.54) (name "B2" (effects (font (size 1.0 1.0)))) (number "4" (effects (font (size 1.0 1.0)))))
      )
    )"""


def lib_sym_apa106() -> str:
    """5 mm through-hole addressable RGB LED (APA106-F5, e.g. SparkFun COM-12877: 1:DIN, 2:VDD, 3:GND, 4:DOUT)."""
    return """    (symbol "LED:APA106_F5"
      (in_bom yes)
      (on_board yes)
      (property "Reference" "LED" (at 0 7.62 0) (effects (font (size 1.27 1.27))))
      (property "Value" "APA106-F5" (at 0 -7.62 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "Custom:LED_D5.0mm-4_APA106_Staggered" (at 0 -10.16 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "https://cdn.sparkfun.com/datasheets/Components/LED/COM-12877.pdf" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "APA106_F5_0_1"
        (rectangle (start -5.08 5.08) (end 5.08 -5.08) (stroke (width 0.254) (type default)) (fill (type background)))
      )
      (symbol "APA106_F5_1_1"
        (pin input line (at -7.62 2.54 0) (length 2.54) (name "DIN" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))
        (pin power_in line (at -7.62 0 0) (length 2.54) (name "VDD" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))
        (pin power_in line (at -7.62 -2.54 0) (length 2.54) (name "GND" (effects (font (size 1.0 1.0)))) (number "3" (effects (font (size 1.0 1.0)))))
        (pin output line (at 7.62 2.54 180) (length 2.54) (name "DOUT" (effects (font (size 1.0 1.0)))) (number "4" (effects (font (size 1.0 1.0)))))
      )
    )"""


def lib_sym_mounting_hole() -> str:
    """Mechanical M3 NPTH Mounting Hole symbol for schematic parity."""
    return """    (symbol "Mechanical:MountingHole"
      (in_bom no)
      (on_board yes)
      (property "Reference" "H" (at 0 3.175 0) (effects (font (size 1.27 1.27))))
      (property "Value" "MountingHole" (at 0 -3.175 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "MountingHole:MountingHole_3.2mm_M3" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "MountingHole_0_1"
        (circle (center 0 0) (radius 1.905) (stroke (width 0.254) (type default)) (fill (type none)))
        (circle (center 0 0) (radius 1.27) (stroke (width 0.1524) (type default)) (fill (type none)))
      )
    )"""


def lib_sym_pwr_gnd() -> str:
    return """    (symbol "power:GND"
      (power)
      (pin_names (offset 0))
      (in_bom yes)
      (on_board yes)
      (property "Reference" "#PWR" (at 0 -6.35 0) (effects (font (size 1.27 1.27)) hide))
      (property "Value" "GND" (at 0 -3.81 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "GND_0_1"
        (polyline (pts (xy 0 0) (xy 0 -1.27) (xy 1.27 -1.27) (xy 0 -2.54) (xy -1.27 -1.27) (xy 0 -1.27)) (stroke (width 0) (type default)) (fill (type none)))
      )
      (symbol "GND_1_1"
        (pin power_in line (at 0 0 270) (length 0) hide (name "GND" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
      )
    )"""


def lib_sym_pwr_3v3() -> str:
    return """    (symbol "power:+3V3"
      (power)
      (pin_names (offset 0))
      (in_bom yes)
      (on_board yes)
      (property "Reference" "#PWR" (at 0 -3.81 0) (effects (font (size 1.27 1.27)) hide))
      (property "Value" "+3V3" (at 0 3.556 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "+3V3_0_1"
        (polyline (pts (xy -0.762 1.27) (xy 0 2.54)) (stroke (width 0) (type default)) (fill (type none)))
        (polyline (pts (xy 0 0) (xy 0 2.54)) (stroke (width 0) (type default)) (fill (type none)))
        (polyline (pts (xy 0 2.54) (xy 0.762 1.27)) (stroke (width 0) (type default)) (fill (type none)))
      )
      (symbol "+3V3_1_1"
        (pin power_in line (at 0 0 90) (length 0) hide (name "+3V3" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
      )
    )"""


def lib_sym_pwr_flag() -> str:
    return """    (symbol "power:PWR_FLAG"
      (power)
      (pin_names (offset 0))
      (in_bom yes)
      (on_board yes)
      (property "Reference" "#FLG" (at 0 1.905 0) (effects (font (size 1.27 1.27)) hide))
      (property "Value" "PWR_FLAG" (at 0 3.81 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "PWR_FLAG_0_1"
        (pin power_out line (at 0 0 90) (length 0) (name "pwr" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
      )
      (symbol "PWR_FLAG_0_2"
        (polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 1.905) (xy 0 2.54) (xy 1.016 1.905) (xy 0 1.27)) (stroke (width 0) (type default)) (fill (type none)))
      )
    )"""


# ---------------------------------------------------------------------------
# Schematic Helper Primitives
# ---------------------------------------------------------------------------
class SchBuilder:
    def __init__(self, project_name: str, title: str, lib_symbols: list):
        self.project_name = project_name
        self.title = title
        self.root_uuid = uid(f"{project_name}:root_sheet")
        self.lib_symbols = lib_symbols
        self.items = []
        self.pwr_idx = 1
        self.flg_idx = 1

    def add_symbol(self, lib_id: str, ref: str, val: str, fp: str, x: float, y: float,
                   angle: int = 0, pins: list = None, mirror: str = None,
                   ref_offset=(0, -3.81), val_offset=(0, 3.81), hide_ref=False,
                   in_bom: bool = True, on_board: bool = True):
        suid = uid(f"{self.project_name}:sym:{ref}:{x}:{y}")
        m_str = f" (mirror {mirror})" if mirror else ""
        ref_hide = " hide" if hide_ref else ""
        rx, ry = round(x + ref_offset[0], 2), round(y + ref_offset[1], 2)
        vx, vy = round(x + val_offset[0], 2), round(y + val_offset[1], 2)
        pin_lines = []
        if pins:
            for p in pins:
                pin_lines.append(f'    (pin "{p}" (uuid "{uid(f"{suid}:pin:{p}")}"))')
        bom_str = "yes" if in_bom else "no"
        brd_str = "yes" if on_board else "no"
        block = [
            f'  (symbol (lib_id "{lib_id}") (at {x} {y} {angle}){m_str} (unit 1)',
            f'    (in_bom {bom_str}) (on_board {brd_str}) (dnp no)',
            f'    (uuid "{suid}")',
            f'    (property "Reference" "{ref}" (at {rx} {ry} 0) (effects (font (size 1.27 1.27)){ref_hide}))',
            f'    (property "Value" "{val}" (at {vx} {vy} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Footprint" "{fp}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) hide))',
            f'    (property "Datasheet" "~" (at {x} {y} 0) (effects (font (size 1.27 1.27)) hide))',
            *pin_lines,
            f'    (instances (project "{self.project_name}" (path "/{self.root_uuid}" (reference "{ref}") (unit 1))))',
            f'  )',
        ]
        self.items.append("\n".join(block))

    def add_gnd(self, x: float, y: float):
        ref = f"#PWR{self.pwr_idx:03d}"
        self.pwr_idx += 1
        self.add_symbol("power:GND", ref, "GND", "", x, y, 0, pins=["1"],
                        ref_offset=(0, 6.35), val_offset=(0, 3.81), hide_ref=True)

    def add_3v3(self, x: float, y: float):
        ref = f"#PWR{self.pwr_idx:03d}"
        self.pwr_idx += 1
        self.add_symbol("power:+3V3", ref, "+3V3", "", x, y, 0, pins=["1"],
                        ref_offset=(0, 3.81), val_offset=(0, -3.556), hide_ref=True)

    def add_pwr_flag(self, x: float, y: float):
        ref = f"#FLG{self.flg_idx:03d}"
        self.flg_idx += 1
        self.add_symbol("power:PWR_FLAG", ref, "PWR_FLAG", "", x, y, 0, pins=["1"],
                        ref_offset=(0, -1.905), val_offset=(0, -3.81), hide_ref=True)

    def add_wire(self, x1: float, y1: float, x2: float, y2: float):
        wuid = uid(f"{self.project_name}:wire:{x1}:{y1}:{x2}:{y2}:{len(self.items)}")
        self.items.append(
            f'  (wire (pts (xy {round(x1, 2)} {round(y1, 2)}) (xy {round(x2, 2)} {round(y2, 2)})) '
            f'(stroke (width 0) (type default)) (uuid "{wuid}"))'
        )

    def add_junction(self, x: float, y: float):
        juid = uid(f"{self.project_name}:junc:{x}:{y}:{len(self.items)}")
        self.items.append(
            f'  (junction (at {round(x, 2)} {round(y, 2)}) (diameter 0) (color 0 0 0 0) (uuid "{juid}"))'
        )

    def add_no_connect(self, x: float, y: float):
        nuid = uid(f"{self.project_name}:nc:{x}:{y}")
        self.items.append(
            f'  (no_connect (at {round(x, 2)} {round(y, 2)}) (uuid "{nuid}"))'
        )

    def add_label(self, name: str, x: float, y: float, angle: int = 0):
        luid = uid(f"{self.project_name}:lbl:{name}:{x}:{y}:{len(self.items)}")
        self.items.append(
            f'  (label "{name}" (at {round(x, 2)} {round(y, 2)} {angle}) '
            f'(fields_autoplaced yes) (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid "{luid}"))'
        )

    def add_text(self, text: str, x: float, y: float, size: float = 1.524):
        tuid = uid(f"{self.project_name}:txt:{x}:{y}:{len(self.items)}")
        escaped = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        self.items.append(
            f'  (text "{escaped}" (exclude_from_sim no) (at {round(x, 2)} {round(y, 2)} 0) '
            f'(effects (font (size {size} {size})) (justify left top)) (uuid "{tuid}"))'
        )

    def render(self) -> str:
        libs = "\n".join(self.lib_symbols)
        body = "\n".join(self.items)
        return f"""(kicad_sch
  (version 20231120)
  (generator "eeschema")
  (generator_version "8.0")
  (uuid "{self.root_uuid}")
  (paper "A4")
  (title_block
    (title "{self.title}")
    (date "2026-12-13")
    (rev "2.1")
    (comment 1 "Raspberry Pi Pico 2 W Anemometer Project")
    (comment 2 "Through-Hole (THT) — 62x62mm Full-Access Layout + RF Keepout")
  )
  (lib_symbols
{libs}
  )
{body}
  (sheet_instances
    (path "/" (page "1"))
  )
)
"""


def add_pico_and_mounting_schematic(sch: SchBuilder, used_pico: set):
    """Place U1 (Pico 2 W), GND/3V3/VSYS/LED_GPIO ties, and H1..H4 mounting holes."""
    px, py = 76.2, 101.6
    sch.add_symbol(
        "Custom:RaspberryPi_Pico_2W", "U1", "RaspberryPi_Pico_2W",
        "Custom:RaspberryPi_Pico_Socketed", px, py, 0,
        pins=[str(p[0]) for p in PICO_PINS],
        ref_offset=(0, -29.21), val_offset=(0, 29.21)
    )

    def pico_sch_pin(pnum: int):
        if 1 <= pnum <= 20:
            pin_y = round(24.13 - (pnum - 1) * 2.54, 2)
            return (round(px - 17.78, 2), round(py - pin_y, 2))
        pin_y = round(-24.13 + (pnum - 21) * 2.54, 2)
        return (round(px + 17.78, 2), round(py - pin_y, 2))

    for pnum, _, _ in PICO_PINS:
        x, y = pico_sch_pin(pnum)
        if pnum not in used_pico:
            sch.add_no_connect(x, y)

    # Ground pins on Pico left (3, 8, 13, 18) -> bus at x = px - 22.86
    gnd_bus_l = round(px - 22.86, 2)
    left_gnds = [3, 8, 13, 18]
    left_gnd_ys = [pico_sch_pin(p)[1] for p in left_gnds]
    for p in left_gnds:
        x, y = pico_sch_pin(p)
        sch.add_wire(x, y, gnd_bus_l, y)
    for y in left_gnd_ys[1:]:
        sch.add_junction(gnd_bus_l, y)
    sch.add_wire(gnd_bus_l, left_gnd_ys[0], gnd_bus_l, left_gnd_ys[-1] + 5.08)
    sch.add_gnd(gnd_bus_l, left_gnd_ys[-1] + 5.08)
    sch.add_wire(gnd_bus_l, left_gnd_ys[-1] + 2.54, gnd_bus_l - 5.08, left_gnd_ys[-1] + 2.54)
    sch.add_junction(gnd_bus_l, left_gnd_ys[-1] + 2.54)
    sch.add_pwr_flag(gnd_bus_l - 5.08, left_gnd_ys[-1] + 2.54)

    # Ground pins on Pico right (38, 33, 28, 23) -> bus at x = px + 22.86
    gnd_bus_r = round(px + 22.86, 2)
    right_gnds = [38, 33, 28, 23]
    right_gnd_ys = [pico_sch_pin(p)[1] for p in right_gnds]
    for p in right_gnds:
        x, y = pico_sch_pin(p)
        sch.add_wire(x, y, gnd_bus_r, y)
    for y in right_gnd_ys[1:]:
        sch.add_junction(gnd_bus_r, y)
    sch.add_wire(gnd_bus_r, right_gnd_ys[0], gnd_bus_r, right_gnd_ys[-1] + 5.08)
    sch.add_gnd(gnd_bus_r, right_gnd_ys[-1] + 5.08)

    # Pin 36 (+3V3 OUT)
    x36, y36 = pico_sch_pin(36)
    sch.add_wire(x36, y36, x36 + 10.16, y36)
    sch.add_wire(x36 + 10.16, y36, x36 + 10.16, y36 - 2.54)
    sch.add_3v3(x36 + 10.16, y36 - 2.54)

    # Pin 39 (VSYS)
    x39, y39 = pico_sch_pin(39)
    sch.add_wire(x39, y39, x39 + 12.7, y39)
    sch.add_label("VSYS", x39 + 12.7, y39)

    # Pin 34 (GP28)
    x34, y34 = pico_sch_pin(34)
    sch.add_wire(x34, y34, x34 + 12.7, y34)
    sch.add_label("LED_GPIO", x34 + 12.7, y34)

    # Mechanical M3 mounting holes (H1..H4) for schematic <-> PCB parity
    for idx in range(1, 5):
        hx = round(43.18 + (idx - 1) * 12.70, 2)
        hy = 152.40
        sch.add_symbol(
            "Mechanical:MountingHole", f"H{idx}", "M3",
            "MountingHole:MountingHole_3.2mm_M3", hx, hy, 0,
            pins=None, ref_offset=(0, -3.18), val_offset=(0, 3.18),
            in_bom=False, on_board=True
        )

    return pico_sch_pin


def add_power_and_led_schematic(sch: SchBuilder, c_bulk_ref: str, d_led_ref: str,
                                r_led_ref: str, c_led_ref: str):
    """Common Power Input (J2 + D1 + C_BULK) and APA106-F5 LED (D_LED + C_LED + R_LED + LED1)."""
    # J2 (EXT_5V_PWR) at (154.94, 53.34), angle=180
    j2x, j2y = 154.94, 53.34
    sch.add_symbol(
        "Connector:Screw_Terminal_01x02", "J2", "EXT_5V_PWR",
        "TerminalBlock:TerminalBlock_bornier-2_P5.08mm",
        j2x, j2y, 180, pins=["1", "2"], ref_offset=(0, -6.35), val_offset=(0, 6.35)
    )
    j2p1 = (160.02, 54.61)  # +5V_EXT
    j2p2 = (160.02, 52.07)  # GND
    sch.add_wire(j2p2[0], j2p2[1], 162.56, j2p2[1])
    sch.add_wire(162.56, j2p2[1], 162.56, 46.99)
    sch.add_gnd(162.56, 46.99)

    # D1 (1N5817 Schottky) at (170.18, 54.61), angle=180 -> Pin 2(A) left 166.37, Pin 1(K) right 173.99
    d1x, d1y = 170.18, 54.61
    sch.add_symbol(
        "Device:D", "D1", "1N5817",
        "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal",
        d1x, d1y, 180, pins=["1", "2"], ref_offset=(0, -3.81), val_offset=(0, 3.81)
    )
    sch.add_wire(j2p1[0], d1y, d1x - 3.81, d1y)
    sch.add_label("+5V_EXT", 162.56, d1y)
    sch.add_wire(d1x + 3.81, d1y, 193.04, d1y)
    sch.add_label("VSYS", 176.53, d1y)
    sch.add_wire(180.34, d1y, 180.34, 49.53)
    sch.add_junction(180.34, d1y)
    sch.add_pwr_flag(180.34, 49.53)

    # C_BULK (100uF 16V) at (187.96, 63.50), angle=0 -> Pin 1(+) top 59.69, Pin 2(-) bottom 67.31
    cbx, cby = 187.96, 63.50
    sch.add_symbol(
        "Device:C_Polarized", c_bulk_ref, "100uF",
        "Capacitor_THT:CP_Radial_D6.3mm_P2.50mm",
        cbx, cby, 0, pins=["1", "2"], ref_offset=(3.81, -1.27), val_offset=(3.81, 1.27)
    )
    sch.add_wire(cbx, d1y, cbx, cby - 3.81)
    sch.add_junction(cbx, d1y)
    sch.add_wire(cbx, cby + 3.81, cbx, 69.85)
    sch.add_gnd(cbx, 69.85)

    # D_LED (1N4148 voltage drop VSYS -> LED_VDD) at (196.85, 54.61), angle=180
    # Pin 2(A) left = 193.04 (meets VSYS wire), Pin 1(K) right = 200.66
    dlx, dly = 196.85, 54.61
    sch.add_symbol(
        "Device:D", d_led_ref, "1N4148",
        "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal",
        dlx, dly, 180, pins=["1", "2"], ref_offset=(0, -3.81), val_offset=(0, 3.81)
    )
    sch.add_wire(dlx + 3.81, dly, 229.87, dly)
    sch.add_label("LED_VDD", 203.20, dly)
    # PWR_FLAG on LED_VDD (downstream of passive diode D_LED) so ERC knows LED1 VDD is powered
    sch.add_wire(208.28, dly, 208.28, 49.53)
    sch.add_junction(208.28, dly)
    sch.add_pwr_flag(208.28, 49.53)

    # C_LED (100nF) at (213.36, 63.50), angle=180 -> Pin 2 top (LED_VDD), Pin 1 bottom (GND)
    clx, cly = 213.36, 63.50
    sch.add_symbol(
        "Device:C", c_led_ref, "100nF",
        "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm",
        clx, cly, 180, pins=["1", "2"], ref_offset=(-5.08, -1.27), val_offset=(-5.08, 1.27)
    )
    sch.add_wire(clx, dly, clx, cly - 3.81)
    sch.add_junction(clx, dly)
    sch.add_wire(clx, cly + 3.81, clx, 69.85)
    sch.add_gnd(clx, 69.85)

    # R_LED (330R) at (224.79, 66.04), angle=90 -> Pin 1 left (220.98, 66.04), Pin 2 right (228.60, 66.04)
    rlx, rly = 224.79, 66.04
    sch.add_symbol(
        "Device:R", r_led_ref, "330",
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
        rlx, rly, 90, pins=["1", "2"], ref_offset=(0, -3.81), val_offset=(0, 3.81)
    )
    sch.add_wire(217.17, rly, rlx - 3.81, rly)
    sch.add_label("LED_GPIO", 217.17, rly)
    sch.add_wire(rlx + 3.81, rly, 236.22, rly)
    sch.add_label("LED_DIN", 229.87, rly)

    # LED1 (APA106-F5) at (243.84, 68.58), angle=0
    # Pin 1(DIN)=(236.22, 66.04), Pin 2(VDD)=(236.22, 68.58), Pin 3(GND)=(236.22, 71.12), Pin 4(DOUT)=(251.46, 66.04)
    lx, ly = 243.84, 68.58
    sch.add_symbol(
        "LED:APA106_F5", "LED1", "APA106-F5",
        "Custom:LED_D5.0mm-4_APA106_Staggered",
        lx, ly, 0, pins=["1", "2", "3", "4"],
        ref_offset=(0, -7.62), val_offset=(0, 7.62)
    )
    # VDD -> up at X=232.41 (clear of R_LED) to LED_VDD rail at Y=54.61
    sch.add_wire(229.87, dly, 232.41, dly)
    sch.add_wire(236.22, ly, 232.41, ly)
    sch.add_wire(232.41, ly, 232.41, dly)
    # GND
    sch.add_wire(236.22, ly + 2.54, 232.41, ly + 2.54)
    sch.add_wire(232.41, ly + 2.54, 232.41, 76.20)
    sch.add_gnd(232.41, 76.20)
    # DOUT -> NC
    sch.add_no_connect(251.46, ly - 2.54)


def add_setup_btn_schematic(sch: SchBuilder, pico_sch_pin, j4x: float, j4y: float,
                            stagger_gp14: bool = False):
    """Wire Pico Pin 19 (GP14) -> SETUP_BTN and place 2-pin J4 header (Button -> GND)."""
    x19, y19 = pico_sch_pin(19)
    # Drop cleanly right of Pin 18's GND bus (x=53.34) and below GND label (y~130)
    drop_x = round(x19 - 1.27, 2)
    lbl_y = round(y19 + 16.51, 2) if stagger_gp14 else round(y19 + 11.43, 2)
    lbl_x = round(x19 - 20.32, 2)
    sch.add_wire(x19, y19, drop_x, y19)
    sch.add_wire(drop_x, y19, drop_x, lbl_y)
    sch.add_wire(drop_x, lbl_y, lbl_x, lbl_y)
    sch.add_label("SETUP_BTN", lbl_x, lbl_y)

    sch.add_symbol(
        "Connector:Conn_01x02_Pin", "J4", "SETUP_BTN",
        "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
        j4x, j4y, 0, pins=["1", "2"], ref_offset=(0, -6.35), val_offset=(0, 6.35)
    )
    j4p1 = (round(j4x - 5.08, 2), round(j4y - 1.27, 2))
    j4p2 = (round(j4x - 5.08, 2), round(j4y + 1.27, 2))
    sch.add_wire(j4p1[0], j4p1[1], round(j4p1[0] - 10.16, 2), j4p1[1])
    sch.add_label("SETUP_BTN", round(j4p1[0] - 10.16, 2), j4p1[1])
    sch.add_wire(j4p2[0], j4p2[1], round(j4p2[0] - 5.08, 2), j4p2[1])
    sch.add_wire(round(j4p2[0] - 5.08, 2), j4p2[1], round(j4p2[0] - 5.08, 2), round(j4p2[1] + 5.08, 2))
    sch.add_gnd(round(j4p2[0] - 5.08, 2), round(j4p2[1] + 5.08, 2))


# ---------------------------------------------------------------------------
# Build Sensor Node Schematic (v2.1)
# ---------------------------------------------------------------------------
def build_sensor_schematic() -> str:
    sch = SchBuilder(
        "sensor-node",
        "Pico Anemometer — Sensor Node v2.1 (LM393)",
        [
            lib_sym_pico(),
            lib_sym_lm393(),
            lib_sym_resistor(),
            lib_sym_capacitor(),
            lib_sym_cap_polarized(),
            lib_sym_diode(),
            lib_sym_conn_2p(),
            lib_sym_conn_2p_hdr(),
            lib_sym_apa106(),
            lib_sym_mounting_hole(),
            lib_sym_pwr_gnd(),
            lib_sym_pwr_3v3(),
            lib_sym_pwr_flag(),
        ],
    )

    used_pico = set(PICO_GND_PINS) | {19, 20, 34, 36, 39}
    pico_sch_pin = add_pico_and_mounting_schematic(sch, used_pico)

    # Pico Pin 20 (GP15) -> SENSOR_OUT (route below Pin 18 GND symbol cleanly)
    x20, y20 = pico_sch_pin(20)
    sch.add_wire(x20, y20, round(x20 - 2.54, 2), y20)
    sch.add_wire(round(x20 - 2.54, 2), y20, round(x20 - 2.54, 2), round(y20 + 7.62, 2))
    sch.add_wire(round(x20 - 2.54, 2), round(y20 + 7.62, 2), round(x20 - 20.32, 2), round(y20 + 7.62, 2))
    sch.add_label("SENSOR_OUT", round(x20 - 20.32, 2), round(y20 + 7.62, 2))

    # Power + APA106-F5 LED block + Setup Hold Button (GP14 / J4)
    add_power_and_led_schematic(sch, c_bulk_ref="C3", d_led_ref="D4", r_led_ref="R4", c_led_ref="C2")
    add_setup_btn_schematic(sch, pico_sch_pin, 243.84, 114.30, stagger_gp14=True)

    # --- LM393 Comparator Section ---
    ux, uy = 190.50, 114.30
    sch.add_symbol(
        "Custom:LM393_DIP8", "U2", "LM393",
        "Package_DIP:DIP-8_W7.62mm_Socket",
        ux, uy, 0, pins=[str(i) for i in range(1, 9)],
        ref_offset=(0, -8.89), val_offset=(0, 8.89)
    )
    p1 = (round(ux - 10.16, 2), round(uy - 3.81, 2))  # (180.34, 110.49) OUT1
    p2 = (round(ux - 10.16, 2), round(uy - 1.27, 2))  # (180.34, 113.03) IN1-
    p3 = (round(ux - 10.16, 2), round(uy + 1.27, 2))  # (180.34, 115.57) IN1+
    p4 = (round(ux - 10.16, 2), round(uy + 3.81, 2))  # (180.34, 118.11) GND
    p5 = (round(ux + 10.16, 2), round(uy + 3.81, 2))  # (200.66, 118.11) IN2+
    p6 = (round(ux + 10.16, 2), round(uy + 1.27, 2))  # (200.66, 115.57) IN2-
    p7 = (round(ux + 10.16, 2), round(uy - 1.27, 2))  # (200.66, 113.03) OUT2
    p8 = (round(ux + 10.16, 2), round(uy - 3.81, 2))  # (200.66, 110.49) VCC

    # Unused Comparator Ch2: IN2+ (Pin 5) -> GND, IN2- (Pin 6) -> +3V3, OUT2 (Pin 7) -> NC
    sch.add_wire(p5[0], p5[1], p5[0] + 5.08, p5[1])
    sch.add_wire(p5[0] + 5.08, p5[1], p5[0] + 5.08, p5[1] + 6.35)
    sch.add_gnd(p5[0] + 5.08, p5[1] + 6.35)

    sch.add_wire(p6[0], p6[1], p6[0] + 5.08, p6[1])
    sch.add_wire(p6[0] + 5.08, p6[1], p6[0] + 5.08, p8[1])
    sch.add_junction(p6[0] + 5.08, p8[1])
    sch.add_no_connect(p7[0], p7[1])

    # LM393 Pin 8 (VCC) -> +3V3 and Decoupling Cap C1 (100nF, angle=180: Pin 2=+3V3 top, Pin 1=GND bottom)
    sch.add_wire(p8[0], p8[1], 215.90, p8[1])
    sch.add_wire(205.74, p8[1], 205.74, 105.41)
    sch.add_3v3(205.74, 105.41)

    c1x, c1y = 215.90, 118.11
    sch.add_symbol(
        "Device:C", "C1", "100nF",
        "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm",
        c1x, c1y, 180, pins=["1", "2"], ref_offset=(3.81, -1.27), val_offset=(3.81, 1.27)
    )
    sch.add_wire(c1x, p8[1], c1x, c1y - 3.81)
    sch.add_wire(c1x, c1y + 3.81, c1x, 124.46)
    sch.add_gnd(c1x, 124.46)

    # LM393 Pin 4 (GND)
    sch.add_wire(p4[0], p4[1], p4[0] - 5.08, p4[1])
    sch.add_wire(p4[0] - 5.08, p4[1], p4[0] - 5.08, 124.46)
    sch.add_gnd(p4[0] - 5.08, 124.46)

    # R3 (10k open-collector pull-up, angle=180: Pin 2=+3V3 top, Pin 1=SENSOR_OUT bottom)
    r3x, r3y = 160.02, 99.06
    sch.add_symbol(
        "Device:R", "R3", "10k",
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
        r3x, r3y, 180, pins=["1", "2"], ref_offset=(-3.81, -1.27), val_offset=(-3.81, 1.27)
    )
    sch.add_wire(r3x, r3y - 3.81, r3x, r3y - 6.35)
    sch.add_3v3(r3x, r3y - 6.35)
    sch.add_wire(r3x, r3y + 3.81, r3x, p1[1])
    sch.add_wire(p1[0], p1[1], 154.94, p1[1])
    sch.add_junction(r3x, p1[1])
    sch.add_label("SENSOR_OUT", 154.94, p1[1])

    # R7 (330k positive-feedback hysteresis, angle=90: Pin 1=ANEM_CLAMP left, Pin 2=SENSOR_OUT right)
    r7x, r7y = 173.99, 104.14
    sch.add_symbol(
        "Device:R", "R7", "330k",
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
        r7x, r7y, 90, pins=["1", "2"], ref_offset=(0, -3.81), val_offset=(0, 3.81)
    )
    sch.add_wire(r7x + 3.81, r7y, r7x + 3.81, p1[1])
    sch.add_junction(r7x + 3.81, p1[1])
    sch.add_wire(r7x - 3.81, r7y, r7x - 8.89, r7y)
    sch.add_label("ANEM_CLAMP", r7x - 8.89, r7y)

    # R1 (100k, angle=180: Pin 2=+3V3 top, Pin 1=VREF_0V3 bottom) & R2 (10k, angle=0: Pin 1=VREF_0V3 top, Pin 2=GND bottom)
    div_x = 152.40
    r1y = 102.87
    r2y = 123.19
    sch.add_symbol(
        "Device:R", "R1", "100k",
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
        div_x, r1y, 180, pins=["1", "2"], ref_offset=(-3.81, -1.27), val_offset=(-3.81, 1.27)
    )
    sch.add_symbol(
        "Device:R", "R2", "10k",
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
        div_x, r2y, 0, pins=["1", "2"], ref_offset=(-3.81, -1.27), val_offset=(-3.81, 1.27)
    )
    sch.add_wire(div_x, r1y - 3.81, div_x, r1y - 6.35)
    sch.add_3v3(div_x, r1y - 6.35)
    sch.add_wire(div_x, r1y + 3.81, div_x, r2y - 3.81)
    sch.add_wire(div_x, r2y + 3.81, div_x, r2y + 6.35)
    sch.add_gnd(div_x, r2y + 6.35)
    sch.add_wire(div_x, p2[1], p2[0], p2[1])
    sch.add_junction(div_x, p2[1])
    sch.add_label("VREF_0V3", div_x + 2.54, p2[1])

    # Anemometer Input J1 + R6 (22k pull-down) + R5 (4.7k series) + D2 (BAT85) + D3 (1N4148)
    j1x, j1y = 127.00, 134.62
    sch.add_symbol(
        "Connector:Screw_Terminal_01x02", "J1", "ANEMOMETER",
        "TerminalBlock:TerminalBlock_bornier-2_P5.08mm",
        j1x, j1y, 180, pins=["1", "2"], ref_offset=(0, -6.35), val_offset=(0, 6.35)
    )
    j1p1 = (132.08, 135.89)
    j1p2 = (132.08, 133.35)
    sch.add_wire(j1p2[0], j1p2[1], 134.62, j1p2[1])
    sch.add_wire(134.62, j1p2[1], 134.62, 128.27)
    sch.add_gnd(134.62, 128.27)

    # R6 (22k pull-down, angle=0: Pin 1=ANEM_SIG top, Pin 2=GND bottom)
    r6x, r6y = 137.16, 142.24
    sch.add_symbol(
        "Device:R", "R6", "22k",
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
        r6x, r6y, 0, pins=["1", "2"], ref_offset=(3.81, -1.27), val_offset=(3.81, 1.27)
    )
    sch.add_wire(j1p1[0], j1p1[1], 142.24, j1p1[1])
    sch.add_wire(r6x, j1p1[1], r6x, r6y - 3.81)
    sch.add_junction(r6x, j1p1[1])
    sch.add_label("ANEM_SIG", r6x, j1p1[1])
    sch.add_wire(r6x, r6y + 3.81, r6x, 148.59)
    sch.add_gnd(r6x, 148.59)

    # R5 (4.7k series, angle=90: Pin 1=ANEM_SIG left, Pin 2=ANEM_CLAMP right)
    r5x, r5y = 146.05, 135.89
    sch.add_symbol(
        "Device:R", "R5", "4.7k",
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
        r5x, r5y, 90, pins=["1", "2"], ref_offset=(0, -3.81), val_offset=(0, 3.81)
    )
    sch.add_wire(r5x + 3.81, r5y, 167.64, r5y)
    sch.add_wire(167.64, r5y, 167.64, p3[1])
    sch.add_wire(167.64, p3[1], p3[0], p3[1])
    sch.add_label("ANEM_CLAMP", 168.91, p3[1])

    # D2 (BAT85 lower clamp, angle=270: K top=ANEM_CLAMP, A bottom=GND)
    d2x, d2y = 154.94, 142.24
    sch.add_symbol(
        "Device:D", "D2", "BAT85",
        "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal",
        d2x, d2y, 270, pins=["1", "2"], ref_offset=(-3.81, 0), val_offset=(3.81, 0)
    )
    sch.add_wire(d2x, r5y, d2x, d2y - 3.81)
    sch.add_junction(d2x, r5y)
    sch.add_wire(d2x, d2y + 3.81, d2x, 148.59)
    sch.add_gnd(d2x, 148.59)

    # D3 (1N4148 upper clamp, angle=270: K top=+3V3, A bottom=ANEM_CLAMP)
    d3x, d3y = 162.56, 129.54
    sch.add_symbol(
        "Device:D", "D3", "1N4148",
        "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal",
        d3x, d3y, 270, pins=["1", "2"], ref_offset=(-3.81, 0), val_offset=(3.81, 0)
    )
    sch.add_wire(d3x, d3y - 3.81, d3x, 123.19)
    sch.add_3v3(d3x, 123.19)
    sch.add_wire(d3x, d3y + 3.81, d3x, r5y)
    sch.add_junction(d3x, r5y)

    sch.add_text(
        "SENSOR NODE v2.1 NOTES:\n"
        "- U2 is LM393 (DIP-8 socket) with R3=10k pull-up & R7=330k (~45mV hysteresis).\n"
        "- R5 (4.7k), R6 (22k), D2 (BAT85), D3 (1N4148) protect IN1+ from bipolar AC swings.\n"
        "- LED1 is APA106-F5 (1:DIN,2:VDD,3:GND,4:DOUT) fed via D4 (1N4148) drop (~4.15V).\n"
        "- D1 (1N5817) + C3 (100uF) isolate/decouple ext 5V (J2); J4 (GP14) = optional setup btn.",
        33.0, 165.0, 1.27
    )

    return sch.render()


# ---------------------------------------------------------------------------
# Build Moving-Coil Dial Node Schematic (v2.1)
# ---------------------------------------------------------------------------
def build_dial_coil_schematic() -> str:
    sch = SchBuilder(
        "dial-coil",
        "Pico Anemometer — Moving-Coil Dial v2.1 (PWM + Trim)",
        [
            lib_sym_pico(),
            lib_sym_pn2222(),
            lib_sym_resistor(),
            lib_sym_trimpot(),
            lib_sym_capacitor(),
            lib_sym_cap_polarized(),
            lib_sym_diode(),
            lib_sym_conn_2p(),
            lib_sym_conn_2p_hdr(),
            lib_sym_apa106(),
            lib_sym_mounting_hole(),
            lib_sym_pwr_gnd(),
            lib_sym_pwr_3v3(),
            lib_sym_pwr_flag(),
        ],
    )

    used_pico = set(PICO_GND_PINS) | {16, 19, 34, 36, 39}
    pico_sch_pin = add_pico_and_mounting_schematic(sch, used_pico)

    x16, y16 = pico_sch_pin(16)
    sch.add_wire(x16, y16, x16 - 12.7, y16)
    sch.add_label("DIAL_PWM", x16 - 12.7, y16)

    # Power + APA106-F5 LED block + Setup Hold Button (GP14 / J4)
    add_power_and_led_schematic(sch, c_bulk_ref="C2", d_led_ref="D3", r_led_ref="R3", c_led_ref="C1")
    add_setup_btn_schematic(sch, pico_sch_pin, 243.84, 114.30)

    # --- Analog Dial Driver Section (Q1 PN2222A, R1 1k, R2 100R/0R, RV1 50k trim, D2 1N4148, J1) ---
    qx, qy = 165.10, 124.46
    sch.add_symbol(
        "Transistor_BJT:PN2222A", "Q1", "PN2222A",
        "Package_TO_SOT_THT:TO-92_Inline_Wide",
        qx, qy, 0, pins=["1", "2", "3"],
        ref_offset=(8.89, -1.27), val_offset=(8.89, 1.27)
    )
    qe = (round(qx + 2.54, 2), round(qy + 5.08, 2))
    qb = (round(qx - 5.08, 2), qy)
    qc = (round(qx + 2.54, 2), round(qy - 5.08, 2))

    sch.add_wire(qe[0], qe[1], qe[0], qe[1] + 5.08)
    sch.add_gnd(qe[0], qe[1] + 5.08)

    # R1 (1k, angle=270: Pin 1=Q1_BASE right, Pin 2=DIAL_PWM left)
    r1x, r1y = round(qb[0] - 10.16, 2), qb[1]
    sch.add_symbol(
        "Device:R", "R1", "1k",
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
        r1x, r1y, 270, pins=["1", "2"], ref_offset=(0, -3.81), val_offset=(0, 3.81)
    )
    sch.add_wire(r1x + 3.81, r1y, qb[0], qb[1])
    sch.add_label("Q1_BASE", r1x + 5.08, r1y)
    sch.add_wire(r1x - 3.81, r1y, r1x - 12.7, r1y)
    sch.add_label("DIAL_PWM", r1x - 12.7, r1y)

    # R2 (100R floor resistor, angle=180: Pin 2=+3V3 top, Pin 1=DIAL_R2 bottom)
    r2x, r2y = qc[0], 83.82
    sch.add_symbol(
        "Device:R", "R2", "100R",
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
        r2x, r2y, 180, pins=["1", "2"], ref_offset=(-5.08, -1.27), val_offset=(-5.08, 1.27)
    )
    sch.add_wire(r2x, r2y - 3.81, r2x, r2y - 6.35)
    sch.add_3v3(r2x, r2y - 6.35)

    # RV1 (50k Bourns 3296W failsafe rheostat: Pin 1 & 2 = DIAL_R2, Pin 3 = DIAL_POS)
    rvx, rvy = qc[0], 96.52
    sch.add_symbol(
        "Device:R_Potentiometer_Trim", "RV1", "50k",
        "Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical",
        rvx, rvy, 0, pins=["1", "2", "3"],
        ref_offset=(-5.08, -1.27), val_offset=(-5.08, 1.27)
    )
    sch.add_wire(r2x, r2y + 3.81, rvx, rvy - 3.81)
    sch.add_label("DIAL_R2", rvx + 1.27, 90.17)
    sch.add_wire(rvx + 3.81, rvy, rvx + 6.35, rvy)
    sch.add_wire(rvx + 6.35, rvy, rvx + 6.35, 90.17)
    sch.add_wire(rvx + 6.35, 90.17, rvx, 90.17)
    sch.add_junction(rvx, 90.17)

    # D2 (1N4148 flyback, angle=270: Pin 1 K top = DIAL_POS, Pin 2 A bottom = DIAL_NEG)
    dial_pos_y = 104.14
    d2x, d2y = qc[0], 111.76
    sch.add_symbol(
        "Device:D", "D2", "1N4148",
        "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal",
        d2x, d2y, 270, pins=["1", "2"], ref_offset=(-3.81, 0), val_offset=(3.81, 0)
    )
    sch.add_wire(rvx, rvy + 3.81, d2x, d2y - 3.81)
    sch.add_wire(d2x, d2y + 3.81, qc[0], qc[1])

    j1x, j1y = round(d2x + 22.86, 2), d2y
    sch.add_symbol(
        "Connector:Screw_Terminal_01x02", "J1", "ANALOG_DIAL",
        "TerminalBlock:TerminalBlock_bornier-2_P5.08mm",
        j1x, j1y, 0, pins=["1", "2"], ref_offset=(0, -6.35), val_offset=(0, 6.35)
    )
    j1p1 = (round(j1x - 5.08, 2), round(j1y - 1.27, 2))
    j1p2 = (round(j1x - 5.08, 2), round(j1y + 1.27, 2))

    sch.add_wire(d2x, dial_pos_y, j1p1[0] - 5.08, dial_pos_y)
    sch.add_wire(j1p1[0] - 5.08, dial_pos_y, j1p1[0] - 5.08, j1p1[1])
    sch.add_wire(j1p1[0] - 5.08, j1p1[1], j1p1[0], j1p1[1])
    sch.add_junction(d2x, dial_pos_y)
    sch.add_label("DIAL_POS", d2x + 2.54, dial_pos_y)

    dial_neg_y = round(qc[1] - 2.54, 2)
    sch.add_wire(qc[0], dial_neg_y, j1p2[0] - 5.08, dial_neg_y)
    sch.add_wire(j1p2[0] - 5.08, dial_neg_y, j1p2[0] - 5.08, j1p2[1])
    sch.add_wire(j1p2[0] - 5.08, j1p2[1], j1p2[0], j1p2[1])
    sch.add_junction(qc[0], dial_neg_y)
    sch.add_label("DIAL_NEG", qc[0] + 2.54, dial_neg_y)

    sch.add_text(
        "MOVING-COIL DIAL v2.1 NOTES:\n"
        "- Full-access 62x62mm layout (same footprint as Sensor & Stepper Dial).\n"
        "- Moving-coil driver: GP12 -> R1 (1k) -> Q1 (PN2222A, E-B-C) -> J1 (D+/D-), D2 flyback.\n"
        "- Coarse trim: R2 (100R/0R) + RV1 (50k 3296W failsafe rheostat: CW = more deflection;\n"
        "  covers 50uA-30mA vintage meters before software PWM calibration).\n"
        "- LED1 is APA106-F5 via D3 (1N4148 ~4.15V); J4 (GP14) = optional Wi-Fi setup button.",
        33.0, 165.0, 1.27
    )

    return sch.render()


# ---------------------------------------------------------------------------
# Build Stepper Dial Node Schematic (v2.1)
# ---------------------------------------------------------------------------
def build_dial_stepper_schematic() -> str:
    sch = SchBuilder(
        "dial-stepper",
        "Pico Anemometer — Stepper Dial v2.1 (X27.168)",
        [
            lib_sym_pico(),
            lib_sym_resistor(),
            lib_sym_capacitor(),
            lib_sym_cap_polarized(),
            lib_sym_diode(),
            lib_sym_conn_2p(),
            lib_sym_conn_2p_hdr(),
            lib_sym_conn_4p(),
            lib_sym_apa106(),
            lib_sym_mounting_hole(),
            lib_sym_pwr_gnd(),
            lib_sym_pwr_3v3(),
            lib_sym_pwr_flag(),
        ],
    )

    used_pico = set(PICO_GND_PINS) | {19, 24, 25, 26, 27, 34, 36, 39}
    pico_sch_pin = add_pico_and_mounting_schematic(sch, used_pico)

    for pnum, lbl in [(27, "STEP_A1"), (26, "STEP_A2"), (25, "STEP_B1"), (24, "STEP_B2")]:
        xp, yp = pico_sch_pin(pnum)
        sch.add_wire(xp, yp, xp + 12.7, yp)
        sch.add_label(lbl, xp + 12.7, yp)

    # Power + APA106-F5 LED block + Setup Hold Button (GP14 / J4)
    add_power_and_led_schematic(sch, c_bulk_ref="C2", d_led_ref="D10", r_led_ref="R1", c_led_ref="C1")
    add_setup_btn_schematic(sch, pico_sch_pin, 154.94, 114.30)

    # --- X27.168 Stepper Header (J3) + 8x BAT85 Schottky Clamp Diodes ---
    j3x, j3y = 259.08, 121.92
    sch.add_symbol(
        "Connector:Conn_01x04_Pin", "J3", "X27_STEPPER",
        "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
        j3x, j3y, 0, pins=["1", "2", "3", "4"],
        ref_offset=(0, -7.62), val_offset=(0, 7.62)
    )
    step_labels = ["STEP_A1", "STEP_A2", "STEP_B1", "STEP_B2"]
    for idx, lbl in enumerate(step_labels):
        py_i = round(j3y - 3.81 + idx * 2.54, 2)
        sch.add_wire(j3x - 5.08, py_i, j3x - 15.24, py_i)
        sch.add_label(lbl, j3x - 15.24, py_i)

    # 4 vertical clamp columns (D6..D9 upper to +3V3, D2..D5 lower to GND)
    for idx, lbl in enumerate(step_labels):
        cx = round(208.28 + idx * 10.16, 2)
        uy_d = 109.22
        ly_d = 132.08
        sch.add_symbol(
            "Device:D", f"D{6 + idx}", "BAT85",
            "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal",
            cx, uy_d, 270, pins=["1", "2"], ref_offset=(-3.81, 0), val_offset=(3.81, 0)
        )
        sch.add_symbol(
            "Device:D", f"D{2 + idx}", "BAT85",
            "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal",
            cx, ly_d, 270, pins=["1", "2"], ref_offset=(-3.81, 0), val_offset=(3.81, 0)
        )
        sch.add_wire(cx, uy_d - 3.81, cx, uy_d - 6.35)
        sch.add_3v3(cx, uy_d - 6.35)
        sch.add_wire(cx, uy_d + 3.81, cx, ly_d - 3.81)
        mid_y = round((uy_d + 3.81 + ly_d - 3.81) / 2.0, 2)
        sch.add_wire(cx, mid_y, cx - 5.08, mid_y)
        sch.add_junction(cx, mid_y)
        sch.add_label(lbl, cx - 5.08, mid_y)
        sch.add_wire(cx, ly_d + 3.81, cx, ly_d + 6.35)
        sch.add_gnd(cx, ly_d + 6.35)

    sch.add_text(
        "STEPPER DIAL v2.1 NOTES:\n"
        "- Full-access 62x62mm layout (same footprint as Sensor & Moving-Coil Dial).\n"
        "- Stepper dial (J3): GP21..18 protected by 8x BAT85 Schottky clamps (D2-D9).\n"
        "- LED1 is APA106-F5 (1:DIN,2:VDD,3:GND,4:DOUT) fed via D10 (1N4148) drop (~4.15V).\n"
        "- D1 (1N5817) + C2 (100uF) isolate/decouple ext 5V (J2); J4 (GP14) = optional setup btn.",
        33.0, 165.0, 1.27
    )

    return sch.render()


# ---------------------------------------------------------------------------
# KiCad 8 PCB Footprint & Layout Builders
# ---------------------------------------------------------------------------
class PcbBuilder:
    def __init__(self, project_name: str, title: str, nets: dict,
                 x0=BOARD_X0, y0=BOARD_Y0, w=BOARD_W, h=BOARD_H):
        self.project_name = project_name
        self.title = title
        self.nets = nets  # {net_name: net_id}
        self.x0, self.y0, self.w, self.h = x0, y0, w, h
        self.footprints = []
        self.segments = []
        self.vias = []
        self.zones = []
        self.graphics = []
        # Metadata for built-in geometric self-check
        self._pads = []       # (ref, pnum, wx, wy, r, drill, ptype, net)
        self._courtyards = [] # (ref, x0, y0, x1, y1)
        self._segs = []       # (x1, y1, x2, y2, w, layer, net)
        self._vias_meta = []  # (x, y, r, drill, net)
        self._keepouts = []   # list of polygons

    def net_str(self, net_name: str) -> str:
        if not net_name:
            return '(net 0 "")'
        nid = self.nets[net_name]
        return f'(net {nid} "{net_name}")'

    def _record_pad(self, ref, pnum, cx, cy, angle, lx, ly, size, drill, ptype, net):
        rx, ry = rot_pcb(lx, ly, angle)
        self._pads.append((ref, str(pnum), round(cx + rx, 3), round(cy + ry, 3),
                           size / 2.0, drill, ptype, net))

    def _record_courtyard(self, ref, cx, cy, angle, x0, y0, x1, y1):
        pts = [
            rot_pcb(x0, y0, angle),
            rot_pcb(x1, y0, angle),
            rot_pcb(x1, y1, angle),
            rot_pcb(x0, y1, angle),
        ]
        xs = [cx + p[0] for p in pts]
        ys = [cy + p[1] for p in pts]
        self._courtyards.append((ref, min(xs), min(ys), max(xs), max(ys)))

    def add_board_outline(self):
        x0, y0, x1, y1 = self.x0, self.y0, self.x0 + self.w, self.y0 + self.h
        r = 2.0
        edges = [
            (x0 + r, y0, x1 - r, y0),
            (x1, y0 + r, x1, y1 - r),
            (x1 - r, y1, x0 + r, y1),
            (x0, y1 - r, x0, y0 + r),
        ]
        for i, (ax, ay, bx, by) in enumerate(edges):
            self.graphics.append(
                f'  (gr_line (start {ax} {ay}) (end {bx} {by}) (stroke (width 0.15) (type solid)) '
                f'(layer "Edge.Cuts") (uuid "{uid(f"{self.project_name}:edge:{i}")}"))'
            )
        d = round(r * (1 - math.sqrt(2) / 2), 4)
        arcs = [
            ((x1 - r, y0), (x1 - d, y0 + d), (x1, y0 + r)),
            ((x1, y1 - r), (x1 - d, y1 - d), (x1 - r, y1)),
            ((x0 + r, y1), (x0 + d, y1 - d), (x0, y1 - r)),
            ((x0, y0 + r), (x0 + d, y0 + d), (x0 + r, y0)),
        ]
        for i, (s, m, e) in enumerate(arcs):
            self.graphics.append(
                f'  (gr_arc (start {s[0]} {s[1]}) (mid {m[0]} {m[1]}) (end {e[0]} {e[1]}) '
                f'(stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid(f"{self.project_name}:arc:{i}")}"))'
            )

    def add_silk_text(self, text: str, x: float, y: float, layer="F.SilkS", size=1.0, thickness=0.15):
        tuid = uid(f"{self.project_name}:grtxt:{text}:{x}:{y}:{layer}")
        mirror = " (justify mirror)" if layer == "B.SilkS" else ""
        self.graphics.append(
            f'  (gr_text "{text}" (at {x} {y} 0) (layer "{layer}") (uuid "{tuid}") '
            f'(effects (font (size {size} {size}) (thickness {thickness})){mirror}))'
        )

    def add_mounting_holes(self):
        for idx, (mx, my) in enumerate(MOUNT_HOLE_COORDS, 1):
            fuid = uid(f"{self.project_name}:mh:{idx}")
            self._record_pad(f"H{idx}", "", mx, my, 0, 0, 0, 3.2, 3.2, "np_thru_hole", "")
            self._record_courtyard(f"H{idx}", mx, my, 0, -3.0, -3.0, 3.0, 3.0)
            self.footprints.append(f"""  (footprint "MountingHole:MountingHole_3.2mm_M3"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {mx} {my})
    (attr exclude_from_pos_files exclude_from_bom)
    (property "Reference" "H{idx}" (at 0 -3.2 0) (layer "F.SilkS") (hide yes) (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 1 1) (thickness 0.15))))
    (property "Value" "M3" (at 0 3.2 0) (layer "F.Fab") (hide yes) (uuid "{uid(f'{fuid}:val')}") (effects (font (size 1 1) (thickness 0.15))))
    (fp_circle (center 0 0) (end 2.8 0) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:silk')}"))
    (fp_circle (center 0 0) (end 3.0 0) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crtyd')}"))
    (pad "" np_thru_hole circle (at 0 0) (size 3.2 3.2) (drill 3.2) (layers "*.Cu" "*.Mask") (uuid "{uid(f'{fuid}:pad')}"))
  )""")

    def add_pico_footprint(self, cx: float, cy: float, pin_nets: dict):
        """Socketed Raspberry Pi Pico 2 W (two 1x20 headers)."""
        fuid = uid(f"{self.project_name}:fp:U1")
        pads = []
        for pnum, _, _ in PICO_PINS:
            rx, ry = pico_pad_pos(pnum)
            shape = "rect" if pnum == 1 else "circle"
            net = pin_nets[pnum]
            nstr = self.net_str(net)
            self._record_pad("U1", pnum, cx, cy, 0, rx, ry, 1.7, 1.0, "thru_hole", net)
            pads.append(
                f'    (pad "{pnum}" thru_hole {shape} (at {rx} {ry}) (size 1.7 1.7) (drill 1.0) '
                f'(layers "*.Cu" "*.Mask") {nstr} (uuid "{uid(f"{fuid}:p{pnum}")}"))'
            )
        pads_str = "\n".join(pads)
        self._record_courtyard("U1_L", cx, cy, 0, -10.2, -25.4, -7.58, 25.4)
        self._record_courtyard("U1_R", cx, cy, 0, 7.58, -25.4, 10.2, 25.4)
        self.footprints.append(f"""  (footprint "Custom:RaspberryPi_Pico_Socketed"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy})
    (property "Reference" "U1" (at 0 -27.2 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 1 1) (thickness 0.15))))
    (property "Value" "RaspberryPi_Pico_2W" (at 0 27.2 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 1 1) (thickness 0.15))))
    (fp_rect (start -10.5 -25.5) (end 10.5 25.5) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:outline')}"))
    (fp_rect (start -4.0 -26.2) (end 4.0 -23.2) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:usb')}"))
    (fp_text user "USB" (at 0 -24.7 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:usbtxt')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (fp_rect (start -10.2 -25.4) (end -7.58 25.4) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crtl')}"))
    (fp_rect (start 7.58 -25.4) (end 10.2 25.4) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crtr')}"))
{pads_str}
  )""")

    def add_dip8(self, ref: str, val: str, cx: float, cy: float, pin_nets: dict):
        fuid = uid(f"{self.project_name}:fp:{ref}")
        coords = {
            1: (-3.81, -3.81), 2: (-3.81, -1.27), 3: (-3.81, 1.27), 4: (-3.81, 3.81),
            5: (3.81, 3.81),   6: (3.81, 1.27),   7: (3.81, -1.27), 8: (3.81, -3.81),
        }
        pads = []
        for p, (rx, ry) in coords.items():
            shape = "rect" if p == 1 else "oval"
            net = pin_nets[p]
            nstr = self.net_str(net)
            self._record_pad(ref, p, cx, cy, 0, rx, ry, 1.7, 0.9, "thru_hole", net)
            pads.append(
                f'    (pad "{p}" thru_hole {shape} (at {rx} {ry}) (size 1.7 1.7) (drill 0.9) '
                f'(layers "*.Cu" "*.Mask") {nstr} (uuid "{uid(f"{fuid}:p{p}")}"))'
            )
        pads_str = "\n".join(pads)
        self._record_courtyard(ref, cx, cy, 0, -5.0, -5.2, 5.0, 5.2)
        self.footprints.append(f"""  (footprint "Package_DIP:DIP-8_W7.62mm_Socket"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy})
    (property "Reference" "{ref}" (at 0 0 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 1 1) (thickness 0.15))))
    (property "Value" "{val}" (at 0 5.95 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 1 1) (thickness 0.15))))
    (fp_rect (start -2.6 -4.9) (end 2.6 4.9) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:body')}"))
    (fp_arc (start -0.8 -4.9) (mid 0 -4.1) (end 0.8 -4.9) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(f'{fuid}:notch')}"))
    (fp_rect (start -5.0 -5.2) (end 5.0 5.2) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
{pads_str}
  )""")

    def add_axial(self, lib_fp: str, ref: str, val: str, cx: float, cy: float,
                  p1_net: str, p2_net: str, pitch: float = 7.62,
                  polarized: bool = False, angle: int = 0,
                  drill: float = 0.8, pad_size: float = 1.5,
                  body_len: float = 5.4, body_w: float = 2.2,
                  ref_offset: tuple = None, ref_angle: int = None):
        """Axial THT component (resistor or diode). Pin 1 at -pitch/2, Pin 2 at +pitch/2."""
        fuid = uid(f"{self.project_name}:fp:{ref}")
        hp = round(pitch / 2.0, 3)
        bl = round(body_len / 2.0, 3)
        bw = round(body_w / 2.0, 3)
        p1_shape = "rect" if polarized else "circle"
        cathode_mark = ""
        if polarized:
            kx = round(-bl + 0.8, 3)
            cathode_mark = (
                f'    (fp_line (start {kx} {-bw}) (end {kx} {bw}) '
                f'(stroke (width 0.35) (type solid)) (layer "F.SilkS") (uuid "{uid(f"{fuid}:kmark")}"))'
            )
        if ref_offset is None:
            # Place Reference on North side in world coords regardless of angle=0 or 180
            ref_y = round(bw + 1.05, 2) if angle == 180 else round(-(bw + 1.05), 2)
            ref_offset = (0, ref_y)
        if ref_angle is None:
            ref_angle = angle % 180
        self._record_pad(ref, 1, cx, cy, angle, -hp, 0, pad_size, drill, "thru_hole", p1_net)
        self._record_pad(ref, 2, cx, cy, angle, hp, 0, pad_size, drill, "thru_hole", p2_net)
        self._record_courtyard(ref, cx, cy, angle, -(hp + pad_size / 2.0 + 0.25), -(bw + 0.25),
                               hp + pad_size / 2.0 + 0.25, bw + 0.25)
        self.footprints.append(f"""  (footprint "{lib_fp}"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy} {angle})
    (property "Reference" "{ref}" (at {ref_offset[0]} {ref_offset[1]} {ref_angle}) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (property "Value" "{val}" (at 0 {bw + 1.1} {ref_angle}) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (fp_rect (start {-bl} {-bw}) (end {bl} {bw}) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:body')}"))
{cathode_mark}
    (fp_rect (start {-(hp + pad_size / 2.0 + 0.25)} {-(bw + 0.25)}) (end {hp + pad_size / 2.0 + 0.25} {bw + 0.25}) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
    (pad "1" thru_hole {p1_shape} (at -{hp} 0) (size {pad_size} {pad_size}) (drill {drill}) (layers "*.Cu" "*.Mask") {self.net_str(p1_net)} (uuid "{uid(f'{fuid}:p1')}"))
    (pad "2" thru_hole circle (at {hp} 0) (size {pad_size} {pad_size}) (drill {drill}) (layers "*.Cu" "*.Mask") {self.net_str(p2_net)} (uuid "{uid(f'{fuid}:p2')}"))
  )""")

    def add_cap_disc(self, ref: str, val: str, cx: float, cy: float, p1_net: str, p2_net: str):
        fuid = uid(f"{self.project_name}:fp:{ref}")
        self._record_pad(ref, 1, cx, cy, 0, -2.54, 0, 1.6, 0.8, "thru_hole", p1_net)
        self._record_pad(ref, 2, cx, cy, 0, 2.54, 0, 1.6, 0.8, "thru_hole", p2_net)
        self._record_courtyard(ref, cx, cy, 0, -3.6, -1.6, 3.6, 1.6)
        self.footprints.append(f"""  (footprint "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy})
    (property "Reference" "{ref}" (at 0 -2.1 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (property "Value" "{val}" (at 0 2.1 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (fp_rect (start -1.4 -1.2) (end 1.4 1.2) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:body')}"))
    (fp_rect (start -3.6 -1.6) (end 3.6 1.6) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
    (pad "1" thru_hole circle (at -2.54 0) (size 1.6 1.6) (drill 0.8) (layers "*.Cu" "*.Mask") {self.net_str(p1_net)} (uuid "{uid(f'{fuid}:p1')}"))
    (pad "2" thru_hole circle (at 2.54 0) (size 1.6 1.6) (drill 0.8) (layers "*.Cu" "*.Mask") {self.net_str(p2_net)} (uuid "{uid(f'{fuid}:p2')}"))
  )""")

    def add_cap_electrolytic(self, ref: str, val: str, cx: float, cy: float, pos_net: str, neg_net: str):
        """Radial electrolytic bulk cap (D6.3mm, P2.50mm, Pin 1=+ left, Pin 2=- right)."""
        fuid = uid(f"{self.project_name}:fp:{ref}")
        self._record_pad(ref, 1, cx, cy, 0, -1.25, 0, 1.8, 0.9, "thru_hole", pos_net)
        self._record_pad(ref, 2, cx, cy, 0, 1.25, 0, 1.8, 0.9, "thru_hole", neg_net)
        self._record_courtyard(ref, cx, cy, 0, -3.4, -3.4, 3.4, 3.4)
        self.footprints.append(f"""  (footprint "Capacitor_THT:CP_Radial_D6.3mm_P2.50mm"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy})
    (property "Reference" "{ref}" (at 0 -4.25 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (property "Value" "{val}" (at 0 4.25 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (fp_circle (center 0 0) (end 3.15 0) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:body')}"))
    (fp_text user "+" (at -3.55 -2.4 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:plus')}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (fp_arc (start 2.1 -2.35) (mid 3.15 0) (end 2.1 2.35) (stroke (width 0.45) (type solid)) (layer "F.SilkS") (uuid "{uid(f'{fuid}:negbar')}"))
    (fp_rect (start -3.4 -3.4) (end 3.4 3.4) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
    (pad "1" thru_hole rect (at -1.25 0) (size 1.8 1.8) (drill 0.9) (layers "*.Cu" "*.Mask") {self.net_str(pos_net)} (uuid "{uid(f'{fuid}:p1')}"))
    (pad "2" thru_hole circle (at 1.25 0) (size 1.8 1.8) (drill 0.9) (layers "*.Cu" "*.Mask") {self.net_str(neg_net)} (uuid "{uid(f'{fuid}:p2')}"))
  )""")

    def add_to92(self, ref: str, val: str, cx: float, cy: float, p1_net: str, p2_net: str, p3_net: str):
        """PN2222A TO-92 wide 2.54mm inline (1=E left, 2=B center, 3=C right, flat side South)."""
        fuid = uid(f"{self.project_name}:fp:{ref}")
        self._record_pad(ref, 1, cx, cy, 0, -2.54, 0, 1.5, 0.8, "thru_hole", p1_net)
        self._record_pad(ref, 2, cx, cy, 0, 0, 0, 1.5, 0.8, "thru_hole", p2_net)
        self._record_pad(ref, 3, cx, cy, 0, 2.54, 0, 1.5, 0.8, "thru_hole", p3_net)
        self._record_courtyard(ref, cx, cy, 0, -4.0, -3.0, 4.0, 1.6)
        self.footprints.append(f"""  (footprint "Package_TO_SOT_THT:TO-92_Inline_Wide"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy})
    (property "Reference" "{ref}" (at 0 -3.9 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (property "Value" "{val}" (at 0 2.8 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (fp_line (start -3.8 1.35) (end 3.8 1.35) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(f'{fuid}:flat')}"))
    (fp_arc (start 3.8 1.35) (mid 0 -2.8) (end -3.8 1.35) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(f'{fuid}:arc')}"))
    (fp_rect (start -4.0 -3.0) (end 4.0 1.6) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
    (pad "1" thru_hole rect (at -2.54 0) (size 1.5 1.5) (drill 0.8) (layers "*.Cu" "*.Mask") {self.net_str(p1_net)} (uuid "{uid(f'{fuid}:p1')}"))
    (pad "2" thru_hole circle (at 0 0) (size 1.5 1.5) (drill 0.8) (layers "*.Cu" "*.Mask") {self.net_str(p2_net)} (uuid "{uid(f'{fuid}:p2')}"))
    (pad "3" thru_hole circle (at 2.54 0) (size 1.5 1.5) (drill 0.8) (layers "*.Cu" "*.Mask") {self.net_str(p3_net)} (uuid "{uid(f'{fuid}:p3')}"))
  )""")

    def add_led_apa106(self, ref: str, val: str, cx: float, cy: float,
                       din_net: str, vdd_net: str, gnd_net: str, dout_net: str):
        """5 mm APA106-F5 (e.g. SparkFun COM-12877) addressable RGB LED (staggered 1.27 mm Y pitch):
          Pin 1 = DIN  (-0.80, -1.905) [square]
          Pin 2 = VDD  (+0.80, -0.635)
          Pin 3 = GND  (-0.80, +0.635)
          Pin 4 = DOUT (+0.80, +1.905) [flat side]
        """
        fuid = uid(f"{self.project_name}:fp:{ref}")
        self._record_pad(ref, 1, cx, cy, 0, -0.80, -1.905, 1.55, 0.9, "thru_hole", din_net)
        self._record_pad(ref, 2, cx, cy, 0, 0.80, -0.635, 1.55, 0.9, "thru_hole", vdd_net)
        self._record_pad(ref, 3, cx, cy, 0, -0.80, 0.635, 1.55, 0.9, "thru_hole", gnd_net)
        self._record_pad(ref, 4, cx, cy, 0, 0.80, 1.905, 1.55, 0.9, "thru_hole", dout_net)
        self._record_courtyard(ref, cx, cy, 0, -3.5, -3.5, 3.5, 3.5)
        # Circle r=3.40mm intersected with flat line y=+3.05mm -> x = sqrt(3.40^2 - 3.05^2) = 1.50mm
        self.footprints.append(f"""  (footprint "Custom:LED_D5.0mm-4_APA106_Staggered"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy})
    (property "Reference" "{ref}" (at 0 4.4 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (property "Value" "{val}" (at 0 -4.4 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (fp_arc (start 1.50 3.05) (mid 0 -3.40) (end -1.50 3.05) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(f'{fuid}:dome')}"))
    (fp_line (start -1.50 3.05) (end 1.50 3.05) (stroke (width 0.35) (type solid)) (layer "F.SilkS") (uuid "{uid(f'{fuid}:flat')}"))
    (fp_text user "DI" (at -4.5 -1.9 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ldi')}") (effects (font (size 0.8 0.8) (thickness 0.15))))
    (fp_text user "+V" (at 4.7 -0.65 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:lvdd')}") (effects (font (size 0.8 0.8) (thickness 0.15))))
    (fp_text user "G" (at -4.3 0.65 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:lgnd')}") (effects (font (size 0.8 0.8) (thickness 0.15))))
    (fp_text user "DO" (at 4.7 1.9 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ldo')}") (effects (font (size 0.8 0.8) (thickness 0.15))))
    (fp_rect (start -3.5 -3.5) (end 3.5 3.5) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
    (pad "1" thru_hole roundrect (at -0.80 -1.905) (size 1.55 1.55) (drill 0.9) (layers "*.Cu" "*.Mask") (roundrect_rratio 0.25) {self.net_str(din_net)} (uuid "{uid(f'{fuid}:p1')}"))
    (pad "2" thru_hole circle (at 0.80 -0.635) (size 1.55 1.55) (drill 0.9) (layers "*.Cu" "*.Mask") {self.net_str(vdd_net)} (uuid "{uid(f'{fuid}:p2')}"))
    (pad "3" thru_hole circle (at -0.80 0.635) (size 1.55 1.55) (drill 0.9) (layers "*.Cu" "*.Mask") {self.net_str(gnd_net)} (uuid "{uid(f'{fuid}:p3')}"))
    (pad "4" thru_hole circle (at 0.80 1.905) (size 1.55 1.55) (drill 0.9) (layers "*.Cu" "*.Mask") {self.net_str(dout_net)} (uuid "{uid(f'{fuid}:p4')}"))
  )""")

    def add_header_1x04(self, ref: str, val: str, cx: float, cy: float, nets_4: list,
                        pin_labels: list = None):
        """4-pin 2.54 mm vertical pin header (X27.168 / VID29-05 stepper)."""
        fuid = uid(f"{self.project_name}:fp:{ref}")
        ys = [-3.81, -1.27, 1.27, 3.81]
        pads = []
        labels_str = []
        for idx, (ry, nname) in enumerate(zip(ys, nets_4), 1):
            shape = "rect" if idx == 1 else "circle"
            self._record_pad(ref, idx, cx, cy, 0, 0, ry, 1.7, 1.0, "thru_hole", nname)
            pads.append(
                f'    (pad "{idx}" thru_hole {shape} (at 0 {ry}) (size 1.7 1.7) (drill 1.0) '
                f'(layers "*.Cu" "*.Mask") {self.net_str(nname)} (uuid "{uid(f"{fuid}:p{idx}")}"))'
            )
            if pin_labels:
                labels_str.append(
                    f'    (fp_text user "{pin_labels[idx - 1]}" (at 2.8 {ry} 0) (layer "F.SilkS") '
                    f'(uuid "{uid(f"{fuid}:plbl{idx}")}") (effects (font (size 0.8 0.8) (thickness 0.15))))'
                )
        pads_str = "\n".join(pads)
        lbls_str = ("\n" + "\n".join(labels_str)) if labels_str else ""
        self._record_courtyard(ref, cx, cy, 0, -1.6, -5.3, 1.6, 5.3)
        self.footprints.append(f"""  (footprint "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy})
    (property "Reference" "{ref}" (at 0 -6.4 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (property "Value" "{val}" (at 0 6.4 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (fp_rect (start -1.35 -5.15) (end 1.35 5.15) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:body')}"))
    (fp_rect (start -1.6 -5.3) (end 1.6 5.3) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
{pads_str}{lbls_str}
  )""")

    def add_header_1x02(self, ref: str, val: str, cx: float, cy: float,
                        p1_net: str, p2_net: str, p1_lbl: str = "BTN", p2_lbl: str = "G"):
        """Horizontal 2-pin 2.54 mm vertical pin header (Pad 1 = right +1.27, Pad 2 = left -1.27)."""
        fuid = uid(f"{self.project_name}:fp:{ref}")
        self._record_pad(ref, 1, cx, cy, 0, 1.27, 0, 1.7, 1.0, "thru_hole", p1_net)
        self._record_pad(ref, 2, cx, cy, 0, -1.27, 0, 1.7, 1.0, "thru_hole", p2_net)
        self._record_courtyard(ref, cx, cy, 0, -2.85, -1.60, 2.85, 1.60)
        self.footprints.append(f"""  (footprint "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy})
    (property "Reference" "{ref}" (at -4.2 0 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (property "Value" "{val}" (at 0 2.5 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (fp_rect (start -2.60 -1.35) (end 2.60 1.35) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:body')}"))
    (fp_text user "{p2_lbl}" (at -1.27 -2.30 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:l2')}") (effects (font (size 0.80 0.80) (thickness 0.15))))
    (fp_text user "{p1_lbl}" (at 1.80 -2.30 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:l1')}") (effects (font (size 0.80 0.80) (thickness 0.15))))
    (fp_rect (start -2.85 -1.60) (end 2.85 1.60) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
    (pad "1" thru_hole rect (at 1.27 0) (size 1.7 1.7) (drill 1.0) (layers "*.Cu" "*.Mask") {self.net_str(p1_net)} (uuid "{uid(f'{fuid}:p1')}"))
    (pad "2" thru_hole circle (at -1.27 0) (size 1.7 1.7) (drill 1.0) (layers "*.Cu" "*.Mask") {self.net_str(p2_net)} (uuid "{uid(f'{fuid}:p2')}"))
  )""")

    def add_trimpot_3296w(self, ref: str, val: str, cx: float, cy: float,
                          p1_net: str, p2_net: str, p3_net: str):
        """Bourns 3296W vertical multi-turn trimpot centered on Pad 2 (Wiper):
          Pad 1 = CCW (+2.54, 0) [roundrect, adjustment screw end]
          Pad 2 = Wiper (0, 0)   [circle]
          Pad 3 = CW (-2.54, 0)  [circle]
        """
        fuid = uid(f"{self.project_name}:fp:{ref}")
        self._record_pad(ref, 1, cx, cy, 0, 2.54, 0, 1.6, 0.9, "thru_hole", p1_net)
        self._record_pad(ref, 2, cx, cy, 0, 0, 0, 1.6, 0.9, "thru_hole", p2_net)
        self._record_pad(ref, 3, cx, cy, 0, -2.54, 0, 1.6, 0.9, "thru_hole", p3_net)
        self._record_courtyard(ref, cx, cy, 0, -5.05, -2.70, 5.05, 2.70)
        self.footprints.append(f"""  (footprint "Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy})
    (property "Reference" "{ref}" (at 0 -3.55 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (property "Value" "{val}" (at 0 3.55 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (fp_rect (start -4.875 -2.52) (end 4.875 2.53) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:body')}"))
    (fp_circle (center 3.85 1.45) (end 4.55 1.45) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:screw')}"))
    (fp_rect (start -5.05 -2.70) (end 5.05 2.70) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
    (pad "1" thru_hole roundrect (at 2.54 0) (size 1.6 1.6) (drill 0.9) (layers "*.Cu" "*.Mask") (roundrect_rratio 0.25) {self.net_str(p1_net)} (uuid "{uid(f'{fuid}:p1')}"))
    (pad "2" thru_hole circle (at 0 0) (size 1.6 1.6) (drill 0.9) (layers "*.Cu" "*.Mask") {self.net_str(p2_net)} (uuid "{uid(f'{fuid}:p2')}"))
    (pad "3" thru_hole circle (at -2.54 0) (size 1.6 1.6) (drill 0.9) (layers "*.Cu" "*.Mask") {self.net_str(p3_net)} (uuid "{uid(f'{fuid}:p3')}"))
  )""")

    def add_screw_terminal_2p(self, ref: str, val: str, cx: float, cy: float,
                              p1_net: str, p2_net: str, p1_lbl: str = "+", p2_lbl: str = "-",
                              angle: int = 270, wire_edge: str = "left"):
        """2-pin 5.08mm pitch screw terminal (KF301-2P).
        With angle=270: Pad 1 is TOP (-2.54 -> (0,-2.54)), Pad 2 is BOTTOM (+2.54 -> (0,+2.54)).
        Labels sit outside the plastic housing on the inward PCB side so they remain readable.
        """
        fuid = uid(f"{self.project_name}:fp:{ref}")
        self._record_pad(ref, 1, cx, cy, angle, -2.54, 0, 2.5, 1.3, "thru_hole", p1_net)
        self._record_pad(ref, 2, cx, cy, angle, 2.54, 0, 2.5, 1.3, "thru_hole", p2_net)
        self._record_courtyard(ref, cx, cy, angle, -5.2, -3.9, 5.2, 3.9)
        if wire_edge == "left":
            # World West = local +Y; Inward East = local -Y
            wire_y = 3.25
            lbl_y = -5.55
        else:
            # World East = local -Y; Inward West = local +Y
            wire_y = -3.25
            lbl_y = 5.70
        # Place Reference centered cleanly above (North) of rotated body
        ref_pos = (-6.45, 0)
        self.footprints.append(f"""  (footprint "TerminalBlock:TerminalBlock_bornier-2_P5.08mm"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy} {angle})
    (property "Reference" "{ref}" (at {ref_pos[0]} {ref_pos[1]} 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 0.95 0.95) (thickness 0.15))))
    (property "Value" "{val}" (at 0 0 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (fp_rect (start -5.08 -3.8) (end 5.08 3.8) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:body')}"))
    (fp_line (start -5.08 {wire_y}) (end 5.08 {wire_y}) (stroke (width 0.25) (type solid)) (layer "F.SilkS") (uuid "{uid(f'{fuid}:wireentry')}"))
    (fp_text user "{p1_lbl}" (at -2.54 {lbl_y} 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:l1')}") (effects (font (size 0.8 0.8) (thickness 0.15))))
    (fp_text user "{p2_lbl}" (at 2.54 {lbl_y} 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:l2')}") (effects (font (size 0.8 0.8) (thickness 0.15))))
    (fp_rect (start -5.2 -3.9) (end 5.2 3.9) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
    (pad "1" thru_hole rect (at -2.54 0) (size 2.5 2.5) (drill 1.3) (layers "*.Cu" "*.Mask") {self.net_str(p1_net)} (uuid "{uid(f'{fuid}:p1')}"))
    (pad "2" thru_hole circle (at 2.54 0) (size 2.5 2.5) (drill 1.3) (layers "*.Cu" "*.Mask") {self.net_str(p2_net)} (uuid "{uid(f'{fuid}:p2')}"))
  )""")

    def add_track(self, pts: list, net_name: str, layer: str = "F.Cu", width: float = 0.4):
        nid = self.nets[net_name]
        for i in range(len(pts) - 1):
            (x1, y1), (x2, y2) = pts[i], pts[i + 1]
            if round(x1, 3) == round(x2, 3) and round(y1, 3) == round(y2, 3):
                continue
            self._segs.append((round(x1, 3), round(y1, 3), round(x2, 3), round(y2, 3), width, layer, net_name))
            suid = uid(f"{self.project_name}:seg:{net_name}:{layer}:{len(self.segments)}:{i}")
            self.segments.append(
                f'  (segment (start {round(x1, 3)} {round(y1, 3)}) (end {round(x2, 3)} {round(y2, 3)}) '
                f'(width {width}) (layer "{layer}") (net {nid}) (uuid "{suid}"))'
            )

    def add_via(self, x: float, y: float, net_name: str, size: float = 0.8, drill: float = 0.4):
        nid = self.nets[net_name]
        self._vias_meta.append((round(x, 3), round(y, 3), size / 2.0, drill, net_name))
        vuid = uid(f"{self.project_name}:via:{net_name}:{x}:{y}:{len(self.vias)}")
        self.vias.append(
            f'  (via (at {round(x, 3)} {round(y, 3)}) (size {size}) (drill {drill}) '
            f'(layers "F.Cu" "B.Cu") (net {nid}) (uuid "{vuid}"))'
        )

    def add_rf_keepout(self, poly: list):
        """Add KiCad keepout rule area + non-overlapping silkscreen warning around Pico antenna."""
        self._keepouts.append(poly)
        pts_str = " ".join(f"(xy {x} {y})" for x, y in poly)
        kuid = uid(f"{self.project_name}:keepout:rf")
        self.zones.append(f"""  (zone (net 0) (net_name "") (layers "F.Cu" "B.Cu") (uuid "{kuid}")
    (hatch edge 0.5)
    (connect_pads (clearance 0))
    (min_thickness 0.25)
    (filled_areas_thickness no)
    (keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed) (copperpour not_allowed) (footprints not_allowed))
    (polygon
      (pts
        {pts_str}
      )
    )
  )""")
        # Clean dashed silkscreen border keeping >=0.5mm clearance from U1 silkscreen and Edge.Cuts
        silk_boxes = [
            [(129.0, 143.5), (143.0, 143.5), (143.0, 155.8), (129.0, 155.8)],
            [(125.0, 157.0), (147.0, 157.0), (147.0, 161.3), (125.0, 161.3)],
        ]
        for bidx, box_pts in enumerate(silk_boxes):
            for i in range(len(box_pts)):
                ax, ay = box_pts[i]
                bx, by = box_pts[(i + 1) % len(box_pts)]
                self.graphics.append(
                    f'  (gr_line (start {ax} {ay}) (end {bx} {by}) (stroke (width 0.15) (type dash)) '
                    f'(layer "F.SilkS") (uuid "{uid(f"{self.project_name}:koutline:{bidx}:{i}")}"))'
                )
        self.add_silk_text("ANTENNA", PICO_CX, 158.2, "F.SilkS", 0.85, 0.15)
        self.add_silk_text("KEEPOUT", PICO_CX, 160.0, "F.SilkS", 0.85, 0.15)

    def add_gnd_zone(self, layer: str = "B.Cu"):
        nid = self.nets["GND"]
        x0, y0 = self.x0 + 0.6, self.y0 + 0.6
        x1, y1 = self.x0 + self.w - 0.6, self.y0 + self.h - 0.6
        zuid = uid(f"{self.project_name}:zone:GND:{layer}")
        self.zones.append(f"""  (zone (net {nid}) (net_name "GND") (layer "{layer}") (uuid "{zuid}")
    (hatch edge 0.5)
    (connect_pads (clearance 0.3))
    (min_thickness 0.25)
    (filled_areas_thickness no)
    (fill yes (thermal_gap 0.5) (thermal_bridge_width 0.5))
    (polygon
      (pts
        (xy {x0} {y0}) (xy {x1} {y0}) (xy {x1} {y1}) (xy {x0} {y1})
      )
    )
  )""")

    def verify_geometry(self):
        """Self-check connectivity, clearances, keepout, edge margin, and thermal reliefs."""
        def dist_pt_seg(px, py, x1, y1, x2, y2):
            dx, dy = x2 - x1, y2 - y1
            l2 = dx * dx + dy * dy
            if l2 == 0:
                return math.hypot(px - x1, py - y1)
            t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
            return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))

        def seg_seg_dist(a1, a2, b1, b2):
            def ccw(A, B, C):
                return (C[1] - A[1]) * (B[0] - A[0]) - (B[1] - A[1]) * (C[0] - A[0])
            d1, d2 = ccw(a1, a2, b1), ccw(a1, a2, b2)
            d3, d4 = ccw(b1, b2, a1), ccw(b1, b2, a2)
            if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)):
                return 0.0
            return min(
                dist_pt_seg(a1[0], a1[1], b1[0], b1[1], b2[0], b2[1]),
                dist_pt_seg(a2[0], a2[1], b1[0], b1[1], b2[0], b2[1]),
                dist_pt_seg(b1[0], b1[1], a1[0], a1[1], a2[0], a2[1]),
                dist_pt_seg(b2[0], b2[1], a1[0], a1[1], a2[0], a2[1]),
            )

        def pt_in_poly(x, y, poly):
            inside = False
            j = len(poly) - 1
            for i in range(len(poly)):
                xi, yi = poly[i]
                xj, yj = poly[j]
                if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi):
                    inside = not inside
                j = i
            return inside

        def in_any_keepout(x, y, margin):
            for poly in self._keepouts:
                for dx, dy in ((0, 0), (margin, 0), (-margin, 0), (0, margin), (0, -margin)):
                    if pt_in_poly(x + dx, y + dy, poly):
                        return True
            return False

        errors = []
        # 1. Courtyard overlaps
        for i in range(len(self._courtyards)):
            for j in range(i + 1, len(self._courtyards)):
                r1, ax0, ay0, ax1, ay1 = self._courtyards[i]
                r2, bx0, by0, bx1, by1 = self._courtyards[j]
                if ax0 < bx1 - 1e-4 and ax1 > bx0 + 1e-4 and ay0 < by1 - 1e-4 and ay1 > by0 + 1e-4:
                    errors.append(f"Courtyard overlap: {r1} vs {r2}")

        # 2. Copper edge clearance (>= 0.5 mm)
        for ref, pnum, wx, wy, r, drill, ptype, net in self._pads:
            if ptype == "np_thru_hole":
                continue
            ec = min(wx - r - self.x0, self.x0 + self.w - (wx + r),
                     wy - r - self.y0, self.y0 + self.h - (wy + r))
            if ec < 0.5:
                errors.append(f"Edge clearance < 0.5mm on pad {ref}.{pnum}: {ec:.3f}mm")
        for x1, y1, x2, y2, w, lay, snet in self._segs:
            for px, py in ((x1, y1), (x2, y2)):
                ec = min(px - w / 2 - self.x0, self.x0 + self.w - (px + w / 2),
                         py - w / 2 - self.y0, self.y0 + self.h - (py + w / 2))
                if ec < 0.5:
                    errors.append(f"Edge clearance < 0.5mm on seg {lay} {snet}: {ec:.3f}mm")

        # 3. Pad-pad, pad-seg, seg-seg clearances (>= 0.20 mm)
        for i in range(len(self._pads)):
            a = self._pads[i]
            for j in range(i + 1, len(self._pads)):
                b = self._pads[j]
                if a[0] == b[0]:
                    continue
                clr = math.hypot(a[2] - b[2], a[3] - b[3]) - a[4] - b[4]
                if clr < 0.22:
                    errors.append(f"Pad-pad clearance {clr:.3f}mm: {a[0]}.{a[1]} vs {b[0]}.{b[1]}")

        for ref, pnum, wx, wy, r, drill, ptype, pnet in self._pads:
            for x1, y1, x2, y2, w, lay, snet in self._segs:
                if pnet == snet and pnet != "":
                    continue
                clr = dist_pt_seg(wx, wy, x1, y1, x2, y2) - r - w / 2.0
                if clr < 0.22:
                    errors.append(f"Pad-seg clearance {clr:.3f}mm: {ref}.{pnum}({pnet}) vs {lay} {snet}")

        for i in range(len(self._segs)):
            a = self._segs[i]
            for j in range(i + 1, len(self._segs)):
                b = self._segs[j]
                if a[5] != b[5] or a[6] == b[6]:
                    continue
                clr = seg_seg_dist((a[0], a[1]), (a[2], a[3]), (b[0], b[1]), (b[2], b[3])) - a[4] / 2.0 - b[4] / 2.0
                if clr < 0.22:
                    errors.append(f"Seg-seg clearance {clr:.3f}mm ({a[5]}): {a[6]} vs {b[6]}")

        # 4. RF Keepout checks
        for ref, pnum, wx, wy, r, drill, ptype, pnet in self._pads:
            if ref == "U1":
                continue
            if in_any_keepout(wx, wy, r):
                errors.append(f"Pad inside RF keepout: {ref}.{pnum} @({wx},{wy})")
        for x1, y1, x2, y2, w, lay, snet in self._segs:
            for k in range(21):
                t = k / 20.0
                if in_any_keepout(x1 + t * (x2 - x1), y1 + t * (y2 - y1), w / 2.0):
                    errors.append(f"Track inside RF keepout: {lay} {snet} ({x1},{y1})->({x2},{y2})")
                    break

        # 5. Full connectivity per net (all connected nets, not unconnected-*)
        net_pads = {}
        for ref, pnum, wx, wy, r, drill, ptype, pnet in self._pads:
            if pnet and not pnet.startswith("unconnected-"):
                net_pads.setdefault(pnet, []).append((f"{ref}.{pnum}", wx, wy))
        for net, plist in sorted(net_pads.items()):
            if len(plist) <= 1:
                continue
            nodes = [(wx, wy, "BOTH") for _, wx, wy in plist]
            for vx, vy, _, _, vnet in self._vias_meta:
                if vnet == net:
                    nodes.append((vx, vy, "BOTH"))
            nseg = [(x1, y1, x2, y2, lay) for x1, y1, x2, y2, _, lay, snet in self._segs if snet == net]
            base = len(nodes)
            for x1, y1, x2, y2, lay in nseg:
                nodes.append((x1, y1, lay))
                nodes.append((x2, y2, lay))
            parent = list(range(len(nodes)))

            def find(idx):
                while parent[idx] != idx:
                    parent[idx] = parent[parent[idx]]
                    idx = parent[idx]
                return idx

            def union(a, b):
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent[ra] = rb

            for k in range(len(nseg)):
                union(base + 2 * k, base + 2 * k + 1)
            for i in range(len(nodes)):
                xi, yi, li = nodes[i]
                for j in range(i + 1, len(nodes)):
                    xj, yj, lj = nodes[j]
                    if (li == lj or li == "BOTH" or lj == "BOTH") and math.hypot(xi - xj, yi - yj) < 0.05:
                        union(i, j)
                for k, (x1, y1, x2, y2, lay) in enumerate(nseg):
                    if (li == lay or li == "BOTH") and dist_pt_seg(xi, yi, x1, y1, x2, y2) < 0.05:
                        union(i, base + 2 * k)
            roots = {find(i) for i in range(len(plist))}
            if len(roots) > 1:
                errors.append(f"Unconnected net {net}: {len(roots)} islands")

        # 6. Thermal-relief clearance check (no B.Cu non-GND segment within 1.5mm of GND pad on multiple sides)
        for ref, pnum, wx, wy, r, drill, ptype, pnet in self._pads:
            if pnet != "GND":
                continue
            near = []
            for x1, y1, x2, y2, w, lay, snet in self._segs:
                if lay == "B.Cu" and snet != "GND":
                    d = dist_pt_seg(wx, wy, x1, y1, x2, y2) - r - w / 2.0
                    if d < 1.5:
                        near.append((snet, d))
            if near:
                errors.append(f"B.Cu non-GND track within 1.5mm of GND pad {ref}.{pnum}: {near}")

        if errors:
            raise AssertionError(
                f"{self.project_name} failed geometric self-check:\n  - " + "\n  - ".join(errors)
            )
        print(f"  Self-check PASS for {self.project_name}: {len(self._pads)} pads, {len(self._segs)} segments, {len(self._vias_meta)} vias, 0 violations.")

    def render(self) -> str:
        net_lines = ['  (net 0 "")']
        for name, nid in sorted(self.nets.items(), key=lambda kv: kv[1]):
            net_lines.append(f'  (net {nid} "{name}")')
        nets_str = "\n".join(net_lines)
        fps = "\n".join(self.footprints)
        grs = "\n".join(self.graphics)
        segs = "\n".join(self.segments)
        vias = "\n".join(self.vias)
        zones = "\n".join(self.zones)
        return f"""(kicad_pcb
  (version 20240108)
  (generator "pcbnew")
  (generator_version "8.0")
  (general
    (thickness 1.6)
    (legacy_teardrops no)
  )
  (paper "A4")
  (title_block
    (title "{self.title}")
    (date "2026-12-13")
    (rev "2.1")
  )
  (layers
    (0 "F.Cu" signal)
    (31 "B.Cu" signal)
    (32 "B.Adhes" user "B.Adhesive")
    (33 "F.Adhes" user "F.Adhesive")
    (34 "B.Paste" user)
    (35 "F.Paste" user)
    (36 "B.SilkS" user "B.Silkscreen")
    (37 "F.SilkS" user "F.Silkscreen")
    (38 "B.Mask" user)
    (39 "F.Mask" user)
    (40 "Dwgs.User" user "User.Drawings")
    (41 "Cmts.User" user "User.Comments")
    (42 "Eco1.User" user "User.Eco1")
    (43 "Eco2.User" user "User.Eco2")
    (44 "Edge.Cuts" user)
    (45 "Margin" user)
    (46 "B.CrtYd" user "B.Courtyard")
    (47 "F.CrtYd" user "F.Courtyard")
    (48 "B.Fab" user)
    (49 "F.Fab" user)
  )
  (setup
    (pad_to_mask_clearance 0.05)
    (allow_soldermask_bridges_in_footprints no)
    (pcbplotparams
      (layerselection 0x00010fc_ffffffff)
      (plot_on_all_layers_selection 0x0000000_00000000)
      (disableapertmacros no)
      (usegerberextensions no)
      (usegerberattributes yes)
      (usegerberadvancedattributes yes)
      (creategerberjobfile yes)
      (svgprecision 4)
      (excludeedgelayer yes)
      (plotframeref no)
      (viasonmask no)
      (mode 1)
      (useauxorigin no)
      (hpglpennumber 1)
      (hpglpenspeed 20)
      (hpglpendiameter 15.000000)
      (pdf_front_fp_property_popups yes)
      (pdf_back_fp_property_popups yes)
      (dxfpolygonmode yes)
      (dxfimperialunits yes)
      (dxfusepcbnewfont yes)
      (psnegative no)
      (psa4output no)
      (plotreference yes)
      (plotvalue yes)
      (plotfptext yes)
      (plotinvisibletext no)
      (sketchpadsonfab no)
      (subtractmaskfromsilk no)
      (outputformat 1)
      (mirror no)
      (drillshape 1)
      (scaleselection 1)
      (outputdirectory "")
    )
  )
{nets_str}
{fps}
{grs}
{segs}
{vias}
{zones}
)
"""


def build_net_table(base_nets: list, pico_nets_override: dict, extra_unconnected: list = None):
    """Build deterministic KiCad-parity net map including unconnected-(...) nets."""
    nets = list(base_nets)
    pico_full = {}
    for pnum, pname, _ in PICO_PINS:
        if pnum in pico_nets_override:
            pico_full[pnum] = pico_nets_override[pnum]
        else:
            uname = f"unconnected-(U1-{pname}-Pad{pnum})"
            pico_full[pnum] = uname
            nets.append(uname)
    if extra_unconnected:
        nets.extend(extra_unconnected)
    return {name: idx for idx, name in enumerate(nets, 1)}, pico_full


def add_common_right_wing_pcb(pcb: PcbBuilder, pp, c_bulk_ref: str, d_led_ref: str,
                              r_led_ref: str, c_led_ref: str):
    """Place and route the single-column vertical Right-Wing Power (C_BULK, J2, D1) and APA106-F5 LED block."""
    # C_BULK (100uF electrolytic): Pad 1(+)=/VSYS (148.95), Pad 2(-)=GND (151.45)
    pcb.add_cap_electrolytic(c_bulk_ref, "100uF", 150.2, 106.5, "/VSYS", "GND")
    # J2 (EXT_5V_PWR) at (157.5, 115.5), wire opening facing East
    pcb.add_screw_terminal_2p(
        "J2", "EXT_5V_PWR", 157.5, 115.5, "/+5V_EXT", "GND", "+5V", "GND",
        angle=270, wire_edge="right"
    )
    # D1 (1N5817 DO-41, drill=1.1, pad=2.0): Pad 1(K)=/VSYS (148.92), Pad 2(A)=/+5V_EXT (159.08)
    pcb.add_axial(
        "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal", "D1", "1N5817",
        154.0, 125.0, "/VSYS", "/+5V_EXT", pitch=10.16, polarized=True, angle=0,
        drill=1.1, pad_size=2.0, body_len=5.2, body_w=2.7
    )
    # D_LED (1N4148 DO-35, angle=180): Pad 2(A)=/VSYS (149.69), Pad 1(K)=/LED_VDD (157.31)
    pcb.add_axial(
        "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal", d_led_ref, "1N4148",
        153.5, 130.5, "/LED_VDD", "/VSYS", pitch=7.62, polarized=True, angle=180,
        drill=0.8, pad_size=1.5, body_len=4.0, body_w=2.0
    )
    # R_LED (330R): Pad 1=/LED_GPIO (149.69), Pad 2=/LED_DIN (157.31)
    pcb.add_axial(
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal", r_led_ref, "330",
        153.5, 136.0, "/LED_GPIO", "/LED_DIN", pitch=7.62, angle=0,
        drill=0.8, pad_size=1.5, body_len=5.4, body_w=2.2
    )
    # C_LED (100nF ceramic): Pad 1=GND (151.46), Pad 2=/LED_VDD (156.54)
    pcb.add_cap_disc(c_led_ref, "100nF", 154.0, 141.5, "GND", "/LED_VDD")
    # LED1 (APA106-F5 staggered 1.27 mm) at (154.0, 149.0)
    pcb.add_led_apa106(
        "LED1", "APA106-F5", 154.0, 149.0,
        "/LED_DIN", "/LED_VDD", "GND", "unconnected-(LED1-DOUT-Pad4)"
    )

    # Routing (Right wing)
    pcb.add_track([(157.5, 112.96), (160.3, 112.96), (160.3, 125.0), (159.08, 125.0)], "/+5V_EXT", "F.Cu", 0.8)
    pcb.add_track([pp(39), (147.2, 109.41), (147.2, 106.5), (148.95, 106.5)], "/VSYS", "F.Cu", 0.8)
    pcb.add_track([(147.2, 109.41), (147.2, 125.0), (148.92, 125.0)], "/VSYS", "F.Cu", 0.8)
    pcb.add_track([(148.92, 125.0), (148.92, 130.5), (149.69, 130.5)], "/VSYS", "F.Cu", 0.6)
    pcb.add_track([(157.31, 130.5), (159.5, 130.5), (159.5, 141.5), (156.54, 141.5)], "/LED_VDD", "F.Cu", 0.5)
    pcb.add_track([(159.5, 141.5), (159.5, 148.365), (154.80, 148.365)], "/LED_VDD", "F.Cu", 0.5)
    pcb.add_track([pp(34), (153.5, 122.11), (153.5, 134.0), (149.69, 134.0), (149.69, 136.0)], "/LED_GPIO", "B.Cu", 0.35)
    pcb.add_track([(157.31, 136.0), (157.31, 138.8), (154.0, 138.8), (154.0, 144.8), (153.20, 145.6), (153.20, 147.095)],
                  "/LED_DIN", "F.Cu", 0.35)

    # Common B.Cu GND backbone (strictly outside RF keepout)
    for p in (3, 8, 13, 18):
        px_i, py_i = pp(p)
        pcb.add_track([(px_i, py_i), (124.5, py_i)], "GND", "B.Cu", 0.6)
    pcb.add_track([(124.5, pp(3)[1]), (124.5, pp(18)[1])], "GND", "B.Cu", 0.6)

    for p in (38, 33, 28):
        px_i, py_i = pp(p)
        pcb.add_track([(px_i, py_i), (142.0, py_i)], "GND", "B.Cu", 0.6)
    pcb.add_track([(142.0, pp(38)[1]), (142.0, pp(28)[1])], "GND", "B.Cu", 0.6)
    pcb.add_track([pp(23), (147.5, pp(23)[1]), (147.5, pp(28)[1]), pp(28)], "GND", "B.Cu", 0.6)
    pcb.add_track([(124.5, pp(3)[1]), (142.0, pp(38)[1])], "GND", "B.Cu", 0.8)

    pcb.add_track([pp(38), (151.45, 111.95), (151.45, 106.5)], "GND", "B.Cu", 0.6)
    pcb.add_track([(151.45, 111.95), (151.45, 118.04), (157.5, 118.04)], "GND", "B.Cu", 0.6)
    pcb.add_track([(147.5, 141.5), (151.46, 141.5), (151.46, 149.635), (153.20, 149.635)], "GND", "B.Cu", 0.6)


# ---------------------------------------------------------------------------
# Build Sensor Node PCB (v2.1)
# ---------------------------------------------------------------------------
def build_sensor_pcb() -> str:
    base_nets = [
        "GND", "+3V3", "/VSYS", "/+5V_EXT", "/LED_VDD", "/LED_GPIO", "/LED_DIN",
        "/ANEM_SIG", "/ANEM_CLAMP", "/VREF_0V3", "/SENSOR_OUT", "/SETUP_BTN",
    ]
    pico_override = {p: "GND" for p in PICO_GND_PINS}
    pico_override.update({19: "/SETUP_BTN", 20: "/SENSOR_OUT", 34: "/LED_GPIO", 36: "+3V3", 39: "/VSYS"})
    extra_nc = ["unconnected-(LED1-DOUT-Pad4)", "unconnected-(U2-OUT2-Pad7)"]
    nets, pico_nets = build_net_table(base_nets, pico_override, extra_nc)

    pcb = PcbBuilder("sensor-node", "Pico Anemometer — Sensor Node v2.1", nets)
    pcb.add_board_outline()
    pcb.add_mounting_holes()
    pcb.add_rf_keepout(RF_KEEPOUT_POLY)
    pcb.add_pico_footprint(PICO_CX, PICO_CY, pico_nets)

    def pp(n):
        return pico_pad_pos(n, PICO_CX, PICO_CY)

    add_common_right_wing_pcb(pcb, pp, c_bulk_ref="C3", d_led_ref="D4", r_led_ref="R4", c_led_ref="C2")

    # Left-wing Sensor Front-End (LM393 + Input Protection + Hysteresis)
    pcb.add_screw_terminal_2p(
        "J1", "ANEMOMETER", 105.0, 128.0, "/ANEM_SIG", "GND", "SIG", "GND",
        angle=270, wire_edge="left"
    )
    pcb.add_axial("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
                  "R6", "22k", 107.0, 118.0, "/ANEM_SIG", "GND")
    pcb.add_axial("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
                  "R5", "4.7k", 107.0, 138.0, "/ANEM_SIG", "/ANEM_CLAMP")
    pcb.add_axial("Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal", "D2", "BAT85",
                  107.0, 143.0, "/ANEM_CLAMP", "GND", polarized=True, angle=180,
                  body_len=4.0, body_w=2.0)
    pcb.add_axial("Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal", "D3", "1N4148",
                  107.0, 148.0, "+3V3", "/ANEM_CLAMP", polarized=True, angle=0,
                  body_len=4.0, body_w=2.0)

    pcb.add_dip8("U2", "LM393", 117.5, 132.0, {
        1: "/SENSOR_OUT",
        2: "/VREF_0V3",
        3: "/ANEM_CLAMP",
        4: "GND",
        5: "GND",
        6: "+3V3",
        7: "unconnected-(U2-OUT2-Pad7)",
        8: "+3V3",
    })
    pcb.add_cap_disc("C1", "100nF", 117.5, 122.8, "GND", "+3V3")
    pcb.add_axial("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
                  "R1", "100k", 117.5, 113.0, "/VREF_0V3", "+3V3")
    pcb.add_axial("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
                  "R2", "10k", 117.5, 118.0, "/VREF_0V3", "GND")
    pcb.add_axial("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
                  "R3", "10k", 117.5, 142.0, "/SENSOR_OUT", "+3V3")
    pcb.add_axial("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
                  "R7", "330k", 117.5, 147.0, "/ANEM_CLAMP", "/SENSOR_OUT")
    pcb.add_header_1x02("J4", "SETUP_BTN", 115.0, 154.0, "/SETUP_BTN", "GND")

    pcb.add_silk_text("PICO ANEMOMETER v2.1", PICO_CX, 102.0, "B.SilkS", 1.1, 0.15)
    pcb.add_silk_text("SENSOR NODE v2.1", 116.5, 159.2, "F.SilkS", 0.85, 0.15)

    # Routing (Left wing)
    # +3V3 routed North of U1 at Y=103.0 -> X=123.8 drop -> D3.1
    pcb.add_track([pp(36), (141.5, 117.03), (141.5, 103.0), (123.8, 103.0), (123.8, 113.0), (121.31, 113.0)], "+3V3", "F.Cu", 0.6)
    pcb.add_track([(123.8, 113.0), (123.8, 122.8), (120.04, 122.8)], "+3V3", "F.Cu", 0.6)
    pcb.add_track([(123.8, 122.8), (123.8, 128.19), (121.31, 128.19)], "+3V3", "F.Cu", 0.6)
    pcb.add_track([(123.8, 128.19), (123.8, 133.27), (121.31, 133.27)], "+3V3", "F.Cu", 0.6)
    pcb.add_track([(123.8, 133.27), (123.8, 142.0), (121.31, 142.0)], "+3V3", "F.Cu", 0.6)
    pcb.add_track([(123.8, 142.0), (123.8, 151.2), (103.19, 151.2), (103.19, 148.0)], "+3V3", "F.Cu", 0.4)

    pcb.add_track([(103.19, 118.0), (103.19, 123.65), (105.0, 125.46)], "/ANEM_SIG", "F.Cu", 0.4)
    pcb.add_track([(105.0, 125.46), (101.4, 125.46), (101.4, 138.0), (103.19, 138.0)], "/ANEM_SIG", "F.Cu", 0.4)
    pcb.add_track([(113.69, 133.27), (110.81, 133.27), (110.81, 138.0), (110.81, 143.0),
                   (110.81, 148.0), (112.69, 148.0), (113.69, 147.0)], "/ANEM_CLAMP", "F.Cu", 0.35)
    pcb.add_track([(113.69, 113.0), (113.69, 118.0), (111.5, 120.2), (111.5, 130.73), (113.69, 130.73)], "/VREF_0V3", "F.Cu", 0.35)
    pcb.add_track([(113.69, 128.19), (117.5, 128.19), (117.5, 142.0), (113.69, 142.0)], "/SENSOR_OUT", "F.Cu", 0.35)
    pcb.add_track([(117.5, 142.0), (117.5, 144.6), (121.31, 144.6), (121.31, 147.0)], "/SENSOR_OUT", "F.Cu", 0.35)
    pcb.add_track([(121.31, 147.0), (121.31, 155.13), pp(20)], "/SENSOR_OUT", "B.Cu", 0.35)
    pcb.add_track([(116.27, 154.0), (125.7, 154.0), pp(19)], "/SETUP_BTN", "F.Cu", 0.35)

    # Sensor B.Cu GND ties
    pcb.add_track([(124.5, pp(3)[1]), (124.5, 118.0), (121.31, 118.0), (117.5, 118.0),
                   (117.5, 122.8), (114.96, 122.8)], "GND", "B.Cu", 0.6)
    pcb.add_track([(117.5, 122.8), (117.5, 135.81), (113.69, 135.81)], "GND", "B.Cu", 0.6)
    pcb.add_track([(117.5, 135.81), (121.31, 135.81), (124.5, 135.81)], "GND", "B.Cu", 0.6)
    pcb.add_track([(114.96, 122.8), (110.81, 122.8), (110.81, 118.0)], "GND", "B.Cu", 0.6)
    pcb.add_track([(113.69, 135.81), (107.0, 135.81), (105.0, 133.81), (105.0, 130.54)], "GND", "B.Cu", 0.6)
    pcb.add_track([(107.0, 135.81), (107.0, 143.0), (103.19, 143.0)], "GND", "B.Cu", 0.6)
    pcb.add_track([(113.73, 154.0), (108.5, 154.0), (107.0, 152.5), (107.0, 143.0)], "GND", "B.Cu", 0.6)

    pcb.add_gnd_zone("B.Cu")
    pcb.verify_geometry()
    return pcb.render()


# ---------------------------------------------------------------------------
# Build Moving-Coil Dial Node PCB (v2.1)
# ---------------------------------------------------------------------------
def build_dial_coil_pcb() -> str:
    base_nets = [
        "GND", "+3V3", "/VSYS", "/+5V_EXT", "/LED_VDD", "/LED_GPIO", "/LED_DIN",
        "/DIAL_PWM", "/Q1_BASE", "/DIAL_R2", "/DIAL_POS", "/DIAL_NEG", "/SETUP_BTN",
    ]
    pico_override = {p: "GND" for p in PICO_GND_PINS}
    pico_override.update({
        16: "/DIAL_PWM", 19: "/SETUP_BTN",
        34: "/LED_GPIO", 36: "+3V3", 39: "/VSYS",
    })
    extra_nc = ["unconnected-(LED1-DOUT-Pad4)"]
    nets, pico_nets = build_net_table(base_nets, pico_override, extra_nc)

    pcb = PcbBuilder("dial-coil", "Pico Anemometer — Moving-Coil Dial v2.1", nets)
    pcb.add_board_outline()
    pcb.add_mounting_holes()
    pcb.add_rf_keepout(RF_KEEPOUT_POLY)
    pcb.add_pico_footprint(PICO_CX, PICO_CY, pico_nets)

    def pp(n):
        return pico_pad_pos(n, PICO_CX, PICO_CY)

    add_common_right_wing_pcb(pcb, pp, c_bulk_ref="C2", d_led_ref="D3", r_led_ref="R3", c_led_ref="C1")

    # Left-wing Moving-Coil PWM Driver + Bourns 3296W Coarse Trim + J4 Setup Button
    pcb.add_screw_terminal_2p(
        "J1", "ANALOG_DIAL", 105.0, 134.0, "/DIAL_POS", "/DIAL_NEG", "D+", "D-",
        angle=270, wire_edge="left"
    )
    pcb.add_axial("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
                  "R2", "100R", 116.5, 111.5, "/DIAL_R2", "+3V3", pitch=10.16)
    pcb.add_trimpot_3296w("RV1", "50k", 116.5, 119.5, "/DIAL_R2", "/DIAL_R2", "/DIAL_POS")
    pcb.add_axial("Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal", "D2", "1N4148",
                  116.5, 127.0, "/DIAL_POS", "/DIAL_NEG", pitch=7.62, polarized=True, angle=0,
                  body_len=4.0, body_w=2.0)
    pcb.add_to92("Q1", "PN2222A", 117.5, 136.5, "GND", "/Q1_BASE", "/DIAL_NEG")
    pcb.add_axial("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
                  "R1", "1k", 119.0, 144.97, "/Q1_BASE", "/DIAL_PWM", pitch=7.62)
    pcb.add_header_1x02("J4", "SETUP_BTN", 115.0, 154.0, "/SETUP_BTN", "GND")

    pcb.add_silk_text("PICO ANEMOMETER v2.1", PICO_CX, 102.0, "B.SilkS", 1.1, 0.15)
    pcb.add_silk_text("DIAL COIL v2.1", 116.5, 159.2, "F.SilkS", 0.85, 0.15)

    # Routing (Left wing)
    pcb.add_track([pp(36), (141.5, 117.03), (141.5, 103.0), (123.5, 103.0), (123.5, 111.5), (121.58, 111.5)], "+3V3", "F.Cu", 0.6)
    pcb.add_track([(111.42, 111.5), (111.42, 114.5), (116.5, 114.5), (116.5, 119.5), (119.04, 119.5)], "/DIAL_R2", "F.Cu", 0.5)
    pcb.add_track([(113.96, 119.5), (113.96, 125.73), (112.69, 127.0), (109.46, 127.0), (105.0, 131.46)], "/DIAL_POS", "F.Cu", 0.5)
    pcb.add_track([(120.31, 127.0), (120.31, 136.23), (120.04, 136.5), (120.04, 148.5),
                   (108.0, 148.5), (105.0, 145.5), (105.0, 136.54)], "/DIAL_NEG", "F.Cu", 0.5)
    pcb.add_track([(115.19, 144.97), (117.5, 142.66), (117.5, 136.5)], "/Q1_BASE", "F.Cu", 0.4)
    pcb.add_track([pp(16), (122.81, 144.97)], "/DIAL_PWM", "F.Cu", 0.4)
    pcb.add_track([(116.27, 154.0), (125.7, 154.0), pp(19)], "/SETUP_BTN", "F.Cu", 0.35)

    # GND ties (Left wing B.Cu -> U1 GND backbone)
    pcb.add_track([(114.96, 136.5), (114.96, 139.0), (124.5, 139.0)], "GND", "B.Cu", 0.6)
    pcb.add_track([(113.73, 154.0), (113.73, 150.05), (124.5, 150.05)], "GND", "B.Cu", 0.6)

    pcb.add_gnd_zone("B.Cu")
    pcb.verify_geometry()
    return pcb.render()


# ---------------------------------------------------------------------------
# Build Stepper Dial Node PCB (v2.1)
# ---------------------------------------------------------------------------
def build_dial_stepper_pcb() -> str:
    base_nets = [
        "GND", "+3V3", "/VSYS", "/+5V_EXT", "/LED_VDD", "/LED_GPIO", "/LED_DIN",
        "/STEP_A1", "/STEP_A2", "/STEP_B1", "/STEP_B2", "/SETUP_BTN",
    ]
    pico_override = {p: "GND" for p in PICO_GND_PINS}
    pico_override.update({
        19: "/SETUP_BTN",
        24: "/STEP_B2", 25: "/STEP_B1", 26: "/STEP_A2", 27: "/STEP_A1",
        34: "/LED_GPIO", 36: "+3V3", 39: "/VSYS",
    })
    extra_nc = ["unconnected-(LED1-DOUT-Pad4)"]
    nets, pico_nets = build_net_table(base_nets, pico_override, extra_nc)

    pcb = PcbBuilder("dial-stepper", "Pico Anemometer — Stepper Dial v2.1", nets)
    pcb.add_board_outline()
    pcb.add_mounting_holes()
    pcb.add_rf_keepout(RF_KEEPOUT_POLY)
    pcb.add_pico_footprint(PICO_CX, PICO_CY, pico_nets)

    def pp(n):
        return pico_pad_pos(n, PICO_CX, PICO_CY)

    add_common_right_wing_pcb(pcb, pp, c_bulk_ref="C2", d_led_ref="D10", r_led_ref="R1", c_led_ref="C1")

    # Left wing: J4 Setup Hold Button
    pcb.add_header_1x02("J4", "SETUP_BTN", 115.0, 154.0, "/SETUP_BTN", "GND")

    # Left-wing J3 X27.168 header + 4-column P7.62mm BAT85 Schottky clamp array + J4 setup button
    pcb.add_header_1x04(
        "J3", "X27_STEPPER", 105.0, 129.73,
        ["/STEP_A1", "/STEP_A2", "/STEP_B1", "/STEP_B2"],
        pin_labels=["A1", "A2", "B1", "B2"]
    )
    step_specs = [
        ("D6", "D2", 112.0, 125.92, "/STEP_A1"),
        ("D7", "D3", 115.0, 128.46, "/STEP_A2"),
        ("D8", "D4", 118.0, 131.00, "/STEP_B1"),
        ("D9", "D5", 121.0, 133.54, "/STEP_B2"),
    ]
    for d_up, d_dn, col_x, y_bus, net in step_specs:
        # Upper clamp (+3V3 K top @117.03, STEP_x A bottom @124.65): (-5.6, 0) rotated 270 -> above top pad
        pcb.add_axial("Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal", d_up, "BAT85",
                      col_x, 120.84, "+3V3", net, pitch=7.62,
                      polarized=True, angle=270, body_len=4.0, body_w=2.0,
                      ref_offset=(-5.6, 0), ref_angle=0)
        # Lower clamp (STEP_x K top @137.35, GND A bottom @144.97): (+5.6, 0) rotated 270 -> below bottom pad
        pcb.add_axial("Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal", d_dn, "BAT85",
                      col_x, 141.16, net, "GND", pitch=7.62,
                      polarized=True, angle=270, body_len=4.0, body_w=2.0,
                      ref_offset=(5.6, 0), ref_angle=0)

    pcb.add_silk_text("PICO ANEMOMETER v2.1", PICO_CX, 102.0, "B.SilkS", 1.1, 0.15)
    pcb.add_silk_text("DIAL STEPPER v2.1", 116.5, 159.2, "F.SilkS", 0.85, 0.15)

    # Routing (+3V3 routed North of U1 @103.0 -> left wing D6..D9 top pads @117.03)
    pcb.add_track([pp(36), (141.5, 117.03), (141.5, 103.0), (123.5, 103.0), (123.5, 117.03), (112.0, 117.03)],
                  "+3V3", "F.Cu", 0.6)

    # Stepper coils: pp(27..24) routed West under Pico (north of RF keepout) -> J3
    pcb.add_track([pp(27), (134.5, 139.89), (134.5, 125.92), (105.0, 125.92)], "/STEP_A1", "F.Cu", 0.35)
    pcb.add_track([pp(26), (132.5, 142.43), (132.5, 128.46), (105.0, 128.46)], "/STEP_A2", "F.Cu", 0.35)

    # /STEP_B1 crosses STEP_A1/A2 under Pico via B.Cu bridge between (137.0, 131.00) and (130.0, 131.00)
    pcb.add_track([pp(25), (146.7, 144.97), (146.7, 136.08), (137.0, 136.08), (137.0, 131.00)],
                  "/STEP_B1", "F.Cu", 0.35)
    pcb.add_via(137.0, 131.00, "/STEP_B1", size=0.8, drill=0.4)
    pcb.add_via(130.0, 131.00, "/STEP_B1", size=0.8, drill=0.4)
    pcb.add_track([(137.0, 131.00), (130.0, 131.00)], "/STEP_B1", "B.Cu", 0.35)
    pcb.add_track([(130.0, 131.00), (105.0, 131.00)], "/STEP_B1", "F.Cu", 0.35)

    # /STEP_B2 crosses STEP_A1/A2 under Pico via B.Cu bridge between (139.5, 133.54) and (130.0, 133.54)
    pcb.add_track([pp(24), (147.9, 147.51), (147.9, 133.54), (139.5, 133.54)],
                  "/STEP_B2", "F.Cu", 0.35)
    pcb.add_via(139.5, 133.54, "/STEP_B2", size=0.8, drill=0.4)
    pcb.add_via(130.0, 133.54, "/STEP_B2", size=0.8, drill=0.4)
    pcb.add_track([(139.5, 133.54), (130.0, 133.54)], "/STEP_B2", "B.Cu", 0.35)
    pcb.add_track([(130.0, 133.54), (105.0, 133.54)], "/STEP_B2", "F.Cu", 0.35)

    # Clamp-column B.Cu vertical links (D_up @124.65 -> D_dn @137.35) joined by 1 via per coil
    for _, _, col_x, y_bus, net in step_specs:
        pcb.add_via(col_x, y_bus, net, size=0.8, drill=0.4)
        pcb.add_track([(col_x, 124.65), (col_x, 137.35)], net, "B.Cu", 0.4)

    pcb.add_track([(116.27, 154.0), (125.7, 154.0), pp(19)], "/SETUP_BTN", "F.Cu", 0.35)

    pcb.add_track([(113.73, 154.0), (113.73, 150.05), (124.5, 150.05)], "GND", "B.Cu", 0.6)
    pcb.add_track([(112.0, 144.97), (124.5, 144.97)], "GND", "B.Cu", 0.6)

    pcb.add_gnd_zone("B.Cu")
    pcb.verify_geometry()
    return pcb.render()


# ---------------------------------------------------------------------------
# BOM & Assembly Guide (v2.1)
# ---------------------------------------------------------------------------
BOM_MD = """# Pico Anemometer — Hardware BOM & Fabrication Guide (v2.1)

All three boards (**Sensor Node**, **Moving-Coil Dial**, and **Stepper Dial**) share the exact same **62.0 mm × 62.0 mm**, 2-layer **1.6 mm FR-4** PCB form factor with **100% Through-Hole (THT)** components for easy hand-soldering, designed to JLCPCB's standard 2-layer rules (minimum trace 0.35 mm, clearance 0.22 mm, solid bottom GND plane with an explicit **RF Antenna Keepout** under the Pico 2 W antenna, and 4× M3 mounting holes on a 53.0 × 53.0 mm pattern).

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
| `D2–D9` | Schottky Clamp Diodes | `BAT85` | `DO-35_P7.62mm` | 8 | Inductive kickback clamps to `+3V3` (`D6–D9`) & `GND` (`D2–D5`) on `STEP_A1..B2` |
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
"""


def main():
    nodes = [
        ("sensor-node", build_sensor_schematic, build_sensor_pcb, SENSOR_ZIP_PATH),
        ("dial-coil", build_dial_coil_schematic, build_dial_coil_pcb, DIAL_COIL_ZIP_PATH),
        ("dial-stepper", build_dial_stepper_schematic, build_dial_stepper_pcb, DIAL_STEPPER_ZIP_PATH),
    ]
    for node, sch_fn, pcb_fn, _ in nodes:
        ndir = os.path.join(KICAD_DIR, node)
        os.makedirs(ndir, exist_ok=True)
        with open(os.path.join(ndir, f"{node}.kicad_pro"), "w", encoding="utf-8") as f:
            f.write(make_kicad_pro(node))
        with open(os.path.join(ndir, f"{node}.kicad_sch"), "w", encoding="utf-8") as f:
            f.write(sch_fn())
        with open(os.path.join(ndir, f"{node}.kicad_pcb"), "w", encoding="utf-8") as f:
            f.write(pcb_fn())
        print(f"Generated {node} in {ndir}")

    bom_path = os.path.join(KICAD_DIR, "BOM.md")
    with open(bom_path, "w", encoding="utf-8") as f:
        f.write(BOM_MD.lstrip())

    # Per-board PCBJam zips (root-level .kicad_pro/.kicad_sch/.kicad_pcb)
    for node, _, _, zpath in nodes:
        ndir = os.path.join(KICAD_DIR, node)
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
            for ext in ("kicad_pro", "kicad_sch", "kicad_pcb"):
                fname = f"{node}.{ext}"
                zf.write(os.path.join(ndir, fname), fname)
        print(f"Created PCBJam zip: {zpath}")

    # Combined archive
    with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(bom_path, "BOM.md")
        for node, _, _, _ in nodes:
            ndir = os.path.join(KICAD_DIR, node)
            for ext in ("kicad_pro", "kicad_sch", "kicad_pcb"):
                fname = f"{node}.{ext}"
                zf.write(os.path.join(ndir, fname), f"{node}/{fname}")
    print(f"Created combined archive: {ZIP_PATH}")


if __name__ == "__main__":
    main()
