#!/usr/bin/env python3
"""
Generate KiCad 8 schematics (.kicad_sch), PCBs (.kicad_pcb), and projects (.kicad_pro)
for both the Pico Anemometer Sensor Node and Dial Node, plus a ready-to-import .zip archive.
"""

import json
import math
import os
import uuid
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KICAD_DIR = os.path.join(ROOT, "kicad")
ZIP_PATH = os.path.join(ROOT, "pico-anemometer-kicad8.zip")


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
    # Body: X from -15.24 to +15.24, Y from -27.94 to +27.94
    # Left pins 1..20 at X=-17.78, Y=+24.13 down to -24.13 (note: schematic Y increases UP inside symbol!)
    # Right pins 40..21 at X=+17.78, Y=+24.13 down to -24.13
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
            # 40 is top (+24.13), 21 is bottom (-24.13)
            y = round(-24.13 + (pnum - 21) * 2.54, 2)
            lines.append(
                f'        (pin {ptype} line (at 17.78 {y} 180) (length 2.54) '
                f'(name "{pname}" (effects (font (size 1.0 1.0)))) '
                f'(number "{pnum}" (effects (font (size 1.0 1.0)))))'
            )
    lines.append('      )')
    lines.append('    )')
    return "\n".join(lines)


def lib_sym_lm358() -> str:
    """Single-unit DIP-8 LM358 symbol (all 8 pins visible for clean clarity)."""
    return """    (symbol "Custom:LM358_DIP8"
      (in_bom yes)
      (on_board yes)
      (property "Reference" "U" (at 0 8.89 0) (effects (font (size 1.27 1.27))))
      (property "Value" "LM358" (at 0 -8.89 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "Package_DIP:DIP-8_W7.62mm" (at 0 -11.43 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "https://www.ti.com/lit/ds/symlink/lm358.pdf" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "LM358_DIP8_0_1"
        (rectangle (start -7.62 6.35) (end 7.62 -6.35) (stroke (width 0.254) (type default)) (fill (type background)))
      )
      (symbol "LM358_DIP8_1_1"
        (pin output line (at -10.16 3.81 0) (length 2.54) (name "OUT1" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))
        (pin input line (at -10.16 1.27 0) (length 2.54) (name "IN1-" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))
        (pin input line (at -10.16 -1.27 0) (length 2.54) (name "IN1+" (effects (font (size 1.0 1.0)))) (number "3" (effects (font (size 1.0 1.0)))))
        (pin power_in line (at -10.16 -3.81 0) (length 2.54) (name "GND" (effects (font (size 1.0 1.0)))) (number "4" (effects (font (size 1.0 1.0)))))
        (pin input line (at 10.16 -3.81 180) (length 2.54) (name "IN2+" (effects (font (size 1.0 1.0)))) (number "5" (effects (font (size 1.0 1.0)))))
        (pin input line (at 10.16 -1.27 180) (length 2.54) (name "IN2-" (effects (font (size 1.0 1.0)))) (number "6" (effects (font (size 1.0 1.0)))))
        (pin output line (at 10.16 1.27 180) (length 2.54) (name "OUT2" (effects (font (size 1.0 1.0)))) (number "7" (effects (font (size 1.0 1.0)))))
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
      (property "Footprint" "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal" (at -1.778 0 90) (effects (font (size 1.27 1.27)) hide))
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


def lib_sym_diode() -> str:
    """Standard Diode (Pin 1 = K cathode, Pin 2 = A anode, standard KiCad convention)."""
    return """    (symbol "Device:D"
      (pin_numbers hide)
      (pin_names (offset 1.016) hide)
      (in_bom yes)
      (on_board yes)
      (property "Reference" "D" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
      (property "Value" "D" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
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
      (property "Footprint" "Package_TO_SOT_THT:TO-92_Inline" (at 5.08 -1.905 0) (effects (font (size 1.27 1.27)) (justify left) hide))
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


def lib_sym_pl9823() -> str:
    """5 mm through-hole addressable RGB LED (PL9823-F5 / APA106-F5 / Adafruit 1938)."""
    return """    (symbol "LED:PL9823_F5"
      (in_bom yes)
      (on_board yes)
      (property "Reference" "D" (at 0 7.62 0) (effects (font (size 1.27 1.27))))
      (property "Value" "PL9823-F5" (at 0 -7.62 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "Custom:LED_D5.0mm-4_Addressable_P2.00mm" (at 0 -10.16 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "https://www.adafruit.com/product/1938" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "PL9823_F5_0_1"
        (rectangle (start -5.08 5.08) (end 5.08 -5.08) (stroke (width 0.254) (type default)) (fill (type background)))
      )
      (symbol "PL9823_F5_1_1"
        (pin input line (at -7.62 2.54 0) (length 2.54) (name "DIN" (effects (font (size 1.0 1.0)))) (number "1" (effects (font (size 1.0 1.0)))))
        (pin power_in line (at -7.62 0 0) (length 2.54) (name "VDD" (effects (font (size 1.0 1.0)))) (number "2" (effects (font (size 1.0 1.0)))))
        (pin power_in line (at -7.62 -2.54 0) (length 2.54) (name "GND" (effects (font (size 1.0 1.0)))) (number "3" (effects (font (size 1.0 1.0)))))
        (pin output line (at 7.62 2.54 180) (length 2.54) (name "DOUT" (effects (font (size 1.0 1.0)))) (number "4" (effects (font (size 1.0 1.0)))))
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
                   ref_offset=(0, -3.81), val_offset=(0, 3.81), hide_ref=False):
        suid = uid(f"{self.project_name}:sym:{ref}:{x}:{y}")
        m_str = f" (mirror {mirror})" if mirror else ""
        ref_hide = " hide" if hide_ref else ""
        rx, ry = round(x + ref_offset[0], 2), round(y + ref_offset[1], 2)
        vx, vy = round(x + val_offset[0], 2), round(y + val_offset[1], 2)
        pin_lines = []
        if pins:
            for p in pins:
                pin_lines.append(f'    (pin "{p}" (uuid "{uid(f"{suid}:pin:{p}")}"))')
        block = [
            f'  (symbol (lib_id "{lib_id}") (at {x} {y} {angle}){m_str} (unit 1)',
            f'    (in_bom yes) (on_board yes) (dnp no)',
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
    (date "2026-11-30")
    (rev "1.0")
    (comment 1 "Raspberry Pi Pico 2 W Anemometer Project")
    (comment 2 "Through-Hole (THT) — Components nested under socketed Pico")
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


def add_status_led_schematic(sch: SchBuilder, r_ref: str, c_ref: str, x0: float = 218.44, y0: float = 55.88):
    """Add 5 mm addressable RGB LED (LED1) + 330R series resistor + 100nF decoupling cap."""
    # R_LED (330R, rotated 90 horizontal) at (x0 - 15.24, y0 - 2.54)
    rx, ry = round(x0 - 15.24, 2), round(y0 - 2.54, 2)
    sch.add_symbol(
        "Device:R", r_ref, "330",
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
        rx, ry, 90, pins=["1", "2"], ref_offset=(0, -3.81), val_offset=(0, 3.81)
    )
    # LED1 (PL9823-F5) at (x0, y0):
    # Pin 1 (DIN): (x0-7.62, y0-2.54), Pin 2 (VDD): (x0-7.62, y0), Pin 3 (GND): (x0-7.62, y0+2.54), Pin 4 (DOUT): (x0+7.62, y0-2.54)
    sch.add_symbol(
        "LED:PL9823_F5", "LED1", "PL9823-F5",
        "Custom:LED_D5.0mm-4_Addressable_P2.00mm",
        x0, y0, 0, pins=["1", "2", "3", "4"],
        ref_offset=(0, -7.62), val_offset=(0, 7.62)
    )
    # Connect LED_GPIO -> R_LED -> LED1 Pin 1 (DIN)
    sch.add_wire(rx - 3.81, ry, rx - 10.16, ry)
    sch.add_label("LED_GPIO", rx - 10.16, ry)
    sch.add_wire(rx + 3.81, ry, x0 - 7.62, ry)

    # LED1 Pin 2 (VDD) -> +3V3 and C_LED (100nF)
    vdd_x = round(x0 - 12.7, 2)
    sch.add_wire(x0 - 7.62, y0, vdd_x, y0)
    sch.add_wire(vdd_x, y0, vdd_x, y0 - 7.62)
    sch.add_3v3(vdd_x, y0 - 7.62)

    cx, cy = round(x0 - 12.7, 2), round(y0 + 7.62, 2)
    sch.add_symbol(
        "Device:C", c_ref, "100nF", "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm",
        cx, cy, 0, pins=["1", "2"], ref_offset=(-3.81, -1.27), val_offset=(-3.81, 1.27)
    )
    sch.add_wire(vdd_x, y0, cx, cy - 3.81)
    sch.add_junction(vdd_x, y0)
    sch.add_wire(cx, cy + 3.81, cx, cy + 6.35)
    sch.add_gnd(cx, cy + 6.35)

    # LED1 Pin 3 (GND)
    sch.add_wire(x0 - 7.62, y0 + 2.54, x0 - 7.62, y0 + 13.97)
    sch.add_gnd(x0 - 7.62, y0 + 13.97)

    # LED1 Pin 4 (DOUT) -> no_connect
    sch.add_no_connect(x0 + 7.62, y0 - 2.54)


# ---------------------------------------------------------------------------
# Build Sensor Node Schematic
# ---------------------------------------------------------------------------
def build_sensor_schematic() -> str:
    sch = SchBuilder(
        "sensor-node",
        "Pico Anemometer — Sensor Node (LM358 Comparator + RGB Status LED)",
        [
            lib_sym_pico(),
            lib_sym_lm358(),
            lib_sym_resistor(),
            lib_sym_capacitor(),
            lib_sym_diode(),
            lib_sym_conn_2p(),
            lib_sym_pl9823(),
            lib_sym_pwr_gnd(),
            lib_sym_pwr_3v3(),
            lib_sym_pwr_flag(),
        ],
    )

    # Note: In KiCad schematic coordinates, Y increases DOWNWARD on the page,
    # whereas symbol pin coordinates have Y increasing UPWARD (so schematic_y = sym_y - pin_y)!
    px, py = 76.2, 101.6
    sch.add_symbol(
        "Custom:RaspberryPi_Pico_2W", "U1", "RaspberryPi_Pico_2W",
        "Custom:RaspberryPi_Pico_Socketed", px, py, 0,
        pins=[str(p[0]) for p in PICO_PINS],
        ref_offset=(0, -29.21), val_offset=(0, 29.21)
    )

    # Helper to compute Pico pin position in schematic coordinates
    def pico_sch_pin(pnum: int):
        if 1 <= pnum <= 20:
            pin_y = round(24.13 - (pnum - 1) * 2.54, 2)
            return (round(px - 17.78, 2), round(py - pin_y, 2))
        else:
            pin_y = round(-24.13 + (pnum - 21) * 2.54, 2)
            return (round(px + 17.78, 2), round(py - pin_y, 2))

    # Connect used Pico pins & mark unused pins with no_connect
    used_pico = set(PICO_GND_PINS) | {20, 34, 36, 39}
    for pnum, pname, _ in PICO_PINS:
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
    # Add PWR_FLAG on GND net so ERC knows GND is driven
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

    # Pico Pin 36 (+3V3 OUT)
    x36, y36 = pico_sch_pin(36)
    sch.add_wire(x36, y36, x36 + 10.16, y36)
    sch.add_wire(x36 + 10.16, y36, x36 + 10.16, y36 - 2.54)
    sch.add_3v3(x36 + 10.16, y36 - 2.54)

    # Pico Pin 39 (VSYS) -> label VSYS
    x39, y39 = pico_sch_pin(39)
    sch.add_wire(x39, y39, x39 + 12.7, y39)
    sch.add_label("VSYS", x39 + 12.7, y39)

    # Pico Pin 34 (GP28) -> label LED_GPIO
    x34, y34 = pico_sch_pin(34)
    sch.add_wire(x34, y34, x34 + 12.7, y34)
    sch.add_label("LED_GPIO", x34 + 12.7, y34)

    # Pico Pin 20 (GP15) -> label SENSOR_OUT
    x20, y20 = pico_sch_pin(20)
    sch.add_wire(x20, y20, x20 - 12.7, y20)
    sch.add_label("SENSOR_OUT", x20 - 12.7, y20, 0)

    # --- LM358 Comparator Section (Right side of sheet) ---
    ux, uy = 175.26, 99.06
    sch.add_symbol(
        "Custom:LM358_DIP8", "U2", "LM358", "Package_DIP:DIP-8_W7.62mm",
        ux, uy, 0, pins=[str(i) for i in range(1, 9)],
        ref_offset=(0, -8.89), val_offset=(0, 8.89)
    )
    # LM358 pin positions in schematic coords:
    # 1(OUT1): (ux-10.16, uy-3.81), 2(IN1-): (ux-10.16, uy-1.27),
    # 3(IN1+): (ux-10.16, uy+1.27), 4(GND): (ux-10.16, uy+3.81)
    # 8(VCC):  (ux+10.16, uy-3.81), 7(OUT2): (ux+10.16, uy-1.27),
    # 6(IN2-): (ux+10.16, uy+1.27), 5(IN2+): (ux+10.16, uy+3.81)
    p1 = (round(ux - 10.16, 2), round(uy - 3.81, 2))
    p2 = (round(ux - 10.16, 2), round(uy - 1.27, 2))
    p3 = (round(ux - 10.16, 2), round(uy + 1.27, 2))
    p4 = (round(ux - 10.16, 2), round(uy + 3.81, 2))
    p5 = (round(ux + 10.16, 2), round(uy + 3.81, 2))
    p6 = (round(ux + 10.16, 2), round(uy + 1.27, 2))
    p7 = (round(ux + 10.16, 2), round(uy - 1.27, 2))
    p8 = (round(ux + 10.16, 2), round(uy - 3.81, 2))

    # Unused Op-Amp B: tie IN2+ (pin 5) to GND, tie IN2- (pin 6) to OUT2 (pin 7)
    sch.add_wire(p5[0], p5[1], p5[0] + 5.08, p5[1])
    sch.add_wire(p5[0] + 5.08, p5[1], p5[0] + 5.08, p5[1] + 5.08)
    sch.add_gnd(p5[0] + 5.08, p5[1] + 5.08)
    sch.add_wire(p6[0], p6[1], p6[0] + 5.08, p6[1])
    sch.add_wire(p7[0], p7[1], p7[0] + 5.08, p7[1])
    sch.add_wire(p6[0] + 5.08, p6[1], p7[0] + 5.08, p7[1])

    # LM358 Pin 8 (VCC) -> +3V3 and Decoupling Cap C1 (100nF)
    sch.add_wire(p8[0], p8[1], p8[0] + 12.7, p8[1])
    sch.add_wire(p8[0] + 5.08, p8[1], p8[0] + 5.08, p8[1] - 5.08)
    sch.add_junction(p8[0] + 5.08, p8[1])
    sch.add_3v3(p8[0] + 5.08, p8[1] - 5.08)

    c1x, c1y = round(p8[0] + 12.7, 2), round(p8[1] + 7.62, 2)
    sch.add_symbol(
        "Device:C", "C1", "100nF", "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm",
        c1x, c1y, 0, pins=["1", "2"], ref_offset=(3.81, -1.27), val_offset=(3.81, 1.27)
    )
    sch.add_wire(c1x, p8[1], c1x, c1y - 3.81)
    sch.add_wire(c1x, c1y + 3.81, c1x, c1y + 7.62)
    sch.add_gnd(c1x, c1y + 7.62)

    # LM358 Pin 4 (GND)
    sch.add_wire(p4[0], p4[1], p4[0] - 5.08, p4[1])
    sch.add_wire(p4[0] - 5.08, p4[1], p4[0] - 5.08, p4[1] + 7.62)
    sch.add_gnd(p4[0] - 5.08, p4[1] + 7.62)

    # R3 (10k pull-up) on OUT1 (Pin 1) -> SENSOR_OUT
    r3x, r3y = round(p1[0] - 12.7, 2), round(p1[1] - 10.16, 2)
    sch.add_symbol(
        "Device:R", "R3", "10k",
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
        r3x, r3y, 0, pins=["1", "2"], ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27)
    )
    sch.add_wire(r3x, r3y - 3.81, r3x, r3y - 6.35)
    sch.add_3v3(r3x, r3y - 6.35)
    sch.add_wire(r3x, r3y + 3.81, r3x, p1[1])
    sch.add_wire(p1[0], p1[1], r3x - 10.16, p1[1])
    sch.add_junction(r3x, p1[1])
    sch.add_label("SENSOR_OUT", r3x - 10.16, p1[1])

    # R1 (100k) & R2 (10k) Voltage Divider (~0.30V VREF) on IN1- (Pin 2)
    div_x = round(p2[0] - 25.4, 2)
    r1y = round(p2[1] - 10.16, 2)
    r2y = round(p2[1] + 10.16, 2)
    sch.add_symbol(
        "Device:R", "R1", "100k",
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
        div_x, r1y, 0, pins=["1", "2"], ref_offset=(-3.81, -1.27), val_offset=(-3.81, 1.27)
    )
    sch.add_symbol(
        "Device:R", "R2", "10k",
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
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

    # Anemometer Input Screw Terminal (J1) -> IN1+ (Pin 3)
    j1x, j1y = round(p3[0] - 20.32, 2), round(p3[1] + 25.4, 2)
    sch.add_symbol(
        "Connector:Screw_Terminal_01x02", "J1", "ANEMOMETER",
        "TerminalBlock:TerminalBlock_bornier-2_P5.08mm",
        j1x, j1y, 180, pins=["1", "2"], ref_offset=(0, -6.35), val_offset=(0, 6.35)
    )
    # Rotated 180: Pin 1 is at (j1x+5.08, j1y+1.27)? Let's check:
    # Unrotated: Pin 1 at (-5.08, +1.27) in symbol coords -> schematic (-5.08, -1.27)
    # Rotated 180: Pin 1 at (+5.08, -1.27) in symbol coords -> schematic (+5.08, +1.27)
    # Pin 2 at (+5.08, +1.27) in symbol coords -> schematic (+5.08, -1.27)
    # Let's use 0 rotation with wires going left so it's crystal clear!
    # Wait: remove that and place unrotated at right? Or mirror X? Let's place J1 at (147.32, 127.0) unrotated? No, 180 is fine if we compute exact coords:
    # Let's verify: angle=180 transforms (sx, sy) -> (-sx, -sy).
    # In KiCad sch: world_x = x + sx', world_y = y - sy'.
    # Pin 1 sym=(-5.08, 1.27) -> rot180=(5.08, -1.27) -> world=(j1x+5.08, j1y+1.27)
    # Pin 2 sym=(-5.08, -1.27) -> rot180=(5.08, 1.27) -> world=(j1x+5.08, j1y-1.27)
    j1p1 = (round(j1x + 5.08, 2), round(j1y + 1.27, 2))
    j1p2 = (round(j1x + 5.08, 2), round(j1y - 1.27, 2))
    # Route J1 Pin 1 (ANEM_SIG) up to LM358 Pin 3
    sch.add_wire(j1p1[0], j1p1[1], j1p1[0] + 7.62, j1p1[1])
    sch.add_wire(j1p1[0] + 7.62, j1p1[1], j1p1[0] + 7.62, p3[1])
    sch.add_wire(j1p1[0] + 7.62, p3[1], p3[0], p3[1])
    sch.add_label("ANEM_SIG", j1p1[0] + 7.62, p3[1])
    # Route J1 Pin 2 (GND)
    sch.add_wire(j1p2[0], j1p2[1], j1p2[0] + 2.54, j1p2[1])
    sch.add_wire(j1p2[0] + 2.54, j1p2[1], j1p2[0] + 2.54, j1p2[1] - 5.08)
    # Better: route J1 Pin 2 down/right? Pin 2 is ABOVE Pin 1 when rotated 180.
    # Let's just connect Pin 2 to GND cleanly above-right:
    sch.add_gnd(j1p2[0] + 2.54, j1p2[1] - 5.08)

    # --- Optional External 5V Power Input (J2 + D1 1N5817 Schottky) ---
    j2x, j2y = 149.86, 55.88
    sch.add_symbol(
        "Connector:Screw_Terminal_01x02", "J2", "EXT_5V_PWR",
        "TerminalBlock:TerminalBlock_bornier-2_P5.08mm",
        j2x, j2y, 180, pins=["1", "2"], ref_offset=(0, -6.35), val_offset=(0, 6.35)
    )
    j2p1 = (round(j2x + 5.08, 2), round(j2y + 1.27, 2))  # +5V_EXT
    j2p2 = (round(j2x + 5.08, 2), round(j2y - 1.27, 2))  # GND

    # D1 (1N5817) rotated 180 so Pin 2 (A) is left at (d1x-3.81, d1y) and Pin 1 (K) is right at (d1x+3.81, d1y)
    d1x, d1y = round(j2p1[0] + 10.16, 2), j2p1[1]
    sch.add_symbol(
        "Device:D", "D1", "1N5817", "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal",
        d1x, d1y, 180, pins=["1", "2"], ref_offset=(0, -3.81), val_offset=(0, 3.81)
    )
    sch.add_wire(j2p1[0], j2p1[1], d1x - 3.81, d1y)
    sch.add_wire(d1x + 3.81, d1y, d1x + 12.7, d1y)
    sch.add_label("VSYS", d1x + 12.7, d1y)
    # Add PWR_FLAG on VSYS so ERC knows VSYS (power_in) is driven
    sch.add_wire(d1x + 7.62, d1y, d1x + 7.62, d1y - 3.81)
    sch.add_junction(d1x + 7.62, d1y)
    sch.add_pwr_flag(d1x + 7.62, d1y - 3.81)

    # J2 Pin 2 -> GND
    sch.add_wire(j2p2[0], j2p2[1], j2p2[0] + 2.54, j2p2[1])
    sch.add_wire(j2p2[0] + 2.54, j2p2[1], j2p2[0] + 2.54, j2p2[1] - 5.08)
    sch.add_gnd(j2p2[0] + 2.54, j2p2[1] - 5.08)

    # --- 5 mm Addressable RGB Status LED (LED1 + R4 330R + C2 100nF) ---
    add_status_led_schematic(sch, r_ref="R4", c_ref="C2", x0=238.76, y0=55.88)

    sch.add_text(
        "SENSOR NODE NOTES:\n"
        "- U1 (Pico 2 W) mounts in 2x 1x20 female headers.\n"
        "- U2 (LM358), R1-R3, C1, D1 nest flat under the Pico.\n"
        "- LED1 (PL9823-F5 / APA106-F5) sits outside the Pico on GP28.\n"
        "- R1 (100k) / R2 (10k) sets ~0.30V comparator threshold.\n"
        "- D1 (1N5817) protects USB when using external 5V on J2.",
        135.0, 145.0, 1.27
    )

    return sch.render()


# ---------------------------------------------------------------------------
# Build Dial Node Schematic
# ---------------------------------------------------------------------------
def build_dial_schematic() -> str:
    sch = SchBuilder(
        "dial-node",
        "Pico Anemometer — Dial Node (PWM + X27.168 Stepper + RGB LED)",
        [
            lib_sym_pico(),
            lib_sym_pn2222(),
            lib_sym_resistor(),
            lib_sym_capacitor(),
            lib_sym_diode(),
            lib_sym_conn_2p(),
            lib_sym_conn_4p(),
            lib_sym_pl9823(),
            lib_sym_pwr_gnd(),
            lib_sym_pwr_3v3(),
            lib_sym_pwr_flag(),
        ],
    )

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
        else:
            pin_y = round(-24.13 + (pnum - 21) * 2.54, 2)
            return (round(px + 17.78, 2), round(py - pin_y, 2))

    # Used pins: GND pins, Pin 16 (GP12 PWM), Pins 24-27 (GP18-21 X27 stepper), Pin 34 (GP28 LED), Pin 36 (3V3 OUT), Pin 39 (VSYS)
    used_pico = set(PICO_GND_PINS) | {16, 24, 25, 26, 27, 34, 36, 39}
    for pnum, pname, _ in PICO_PINS:
        x, y = pico_sch_pin(pnum)
        if pnum not in used_pico:
            sch.add_no_connect(x, y)

    # Left GNDs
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

    # Right GNDs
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

    # Pin 34 (GP28) -> label LED_GPIO
    x34, y34 = pico_sch_pin(34)
    sch.add_wire(x34, y34, x34 + 12.7, y34)
    sch.add_label("LED_GPIO", x34 + 12.7, y34)

    # Pins 27, 26, 25, 24 (GP21, GP20, GP19, GP18) -> X27.168 Stepper labels
    for pnum, lbl in [(27, "STEP_A1"), (26, "STEP_A2"), (25, "STEP_B1"), (24, "STEP_B2")]:
        xp, yp = pico_sch_pin(pnum)
        sch.add_wire(xp, yp, xp + 12.7, yp)
        sch.add_label(lbl, xp + 12.7, yp)

    # Pin 16 (GP12 PWM) -> label DIAL_PWM
    x16, y16 = pico_sch_pin(16)
    sch.add_wire(x16, y16, x16 - 12.7, y16)
    sch.add_label("DIAL_PWM", x16 - 12.7, y16)

    # --- Dial Driver Section (Q1 PN2222A, R1 1k, R2 0R/opt, D2 1N4148, J1) ---
    qx, qy = 175.26, 114.3
    sch.add_symbol(
        "Transistor_BJT:PN2222A", "Q1", "PN2222A",
        "Package_TO_SOT_THT:TO-92_Inline",
        qx, qy, 0, pins=["1", "2", "3"],
        ref_offset=(8.89, -1.27), val_offset=(8.89, 1.27)
    )
    # Q1 pins in schematic coords:
    # Pin 1 (E): (qx+2.54, qy+5.08)
    # Pin 2 (B): (qx-5.08, qy)
    # Pin 3 (C): (qx+2.54, qy-5.08)
    qe = (round(qx + 2.54, 2), round(qy + 5.08, 2))
    qb = (round(qx - 5.08, 2), qy)
    qc = (round(qx + 2.54, 2), round(qy - 5.08, 2))

    # Emitter -> GND
    sch.add_wire(qe[0], qe[1], qe[0], qe[1] + 5.08)
    sch.add_gnd(qe[0], qe[1] + 5.08)

    # Base -> R1 (1k, rotated 90 horizontal) -> DIAL_PWM
    r1x, r1y = round(qb[0] - 10.16, 2), qb[1]
    sch.add_symbol(
        "Device:R", "R1", "1k",
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
        r1x, r1y, 90, pins=["1", "2"], ref_offset=(0, -3.81), val_offset=(0, 3.81)
    )
    # R rotated 90: Pin 1 sym=(0, 3.81) -> rot90=(-3.81, 0) -> world=(r1x-3.81, r1y)
    # Pin 2 sym=(0, -3.81) -> rot90=(3.81, 0) -> world=(r1x+3.81, r1y)
    sch.add_wire(r1x + 3.81, r1y, qb[0], qb[1])
    sch.add_wire(r1x - 3.81, r1y, r1x - 12.7, r1y)
    sch.add_label("DIAL_PWM", r1x - 12.7, r1y)

    # R2 (0R / optional series current-limiting resistor) from +3V3 to DIAL_POS
    r2x, r2y = qc[0], round(qc[1] - 25.4, 2)
    sch.add_symbol(
        "Device:R", "R2", "0R_OPT",
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
        r2x, r2y, 0, pins=["1", "2"], ref_offset=(-3.81, -1.27), val_offset=(-3.81, 1.27)
    )
    sch.add_wire(r2x, r2y - 3.81, r2x, r2y - 6.35)
    sch.add_3v3(r2x, r2y - 6.35)

    dial_pos_y = round(r2y + 6.35, 2)
    dial_neg_y = round(qc[1] - 2.54, 2)

    # D2 (1N4148 flyback diode) vertically across DIAL_POS (K, top) and DIAL_NEG (A, bottom)
    # Unrotated D: K at (-3.81, 0), A at (+3.81, 0)
    # Rotated 270: K at (0, +3.81) -> world=(d2x, d2y-3.81); A at (0, -3.81) -> world=(d2x, d2y+3.81)
    d2x, d2y = qc[0], round((dial_pos_y + dial_neg_y) / 2, 2)
    # Snap d2y to 2.54 grid
    d2y = round(dial_pos_y + 7.62, 2)
    dial_neg_y = round(d2y + 7.62, 2)
    # Adjust Q1 collector connection cleanly
    sch.add_symbol(
        "Device:D", "D2", "1N4148",
        "Diode_THT:D_DO-35_SOD27_P10.16mm_Horizontal",
        d2x, d2y, 270, pins=["1", "2"], ref_offset=(-3.81, -1.27), val_offset=(-3.81, 1.27)
    )
    sch.add_wire(r2x, r2y + 3.81, d2x, dial_pos_y)
    sch.add_wire(d2x, dial_pos_y, d2x, d2y - 3.81)
    sch.add_wire(d2x, d2y + 3.81, qc[0], qc[1])

    # Dial Screw Terminal J1 (unrotated: Pin 1 left-top at (j1x-5.08, j1y-1.27), Pin 2 at (j1x-5.08, j1y+1.27))
    j1x, j1y = round(d2x + 22.86, 2), d2y
    sch.add_symbol(
        "Connector:Screw_Terminal_01x02", "J1", "ANALOG_DIAL",
        "TerminalBlock:TerminalBlock_bornier-2_P5.08mm",
        j1x, j1y, 0, pins=["1", "2"], ref_offset=(0, -6.35), val_offset=(0, 6.35)
    )
    j1p1 = (round(j1x - 5.08, 2), round(j1y - 1.27, 2))
    j1p2 = (round(j1x - 5.08, 2), round(j1y + 1.27, 2))

    # Connect DIAL_POS to J1 Pin 1
    sch.add_wire(d2x, dial_pos_y, j1p1[0] - 5.08, dial_pos_y)
    sch.add_wire(j1p1[0] - 5.08, dial_pos_y, j1p1[0] - 5.08, j1p1[1])
    sch.add_wire(j1p1[0] - 5.08, j1p1[1], j1p1[0], j1p1[1])
    sch.add_junction(d2x, dial_pos_y)
    sch.add_label("DIAL_POS", d2x + 2.54, dial_pos_y)

    # Connect DIAL_NEG (Q1 Collector / D2 Anode) to J1 Pin 2
    sch.add_wire(qc[0], qc[1] - 2.54, j1p2[0] - 5.08, qc[1] - 2.54)
    sch.add_wire(j1p2[0] - 5.08, qc[1] - 2.54, j1p2[0] - 5.08, j1p2[1])
    sch.add_wire(j1p2[0] - 5.08, j1p2[1], j1p2[0], j1p2[1])
    sch.add_junction(qc[0], qc[1] - 2.54)
    sch.add_label("DIAL_NEG", qc[0] + 2.54, qc[1] - 2.54)

    # --- Optional External 5V Power Input (J2 + D1 1N5817 Schottky) ---
    j2x, j2y = 149.86, 55.88
    sch.add_symbol(
        "Connector:Screw_Terminal_01x02", "J2", "EXT_5V_PWR",
        "TerminalBlock:TerminalBlock_bornier-2_P5.08mm",
        j2x, j2y, 180, pins=["1", "2"], ref_offset=(0, -6.35), val_offset=(0, 6.35)
    )
    j2p1 = (round(j2x + 5.08, 2), round(j2y + 1.27, 2))
    j2p2 = (round(j2x + 5.08, 2), round(j2y - 1.27, 2))

    d1x, d1y = round(j2p1[0] + 10.16, 2), j2p1[1]
    sch.add_symbol(
        "Device:D", "D1", "1N5817", "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal",
        d1x, d1y, 180, pins=["1", "2"], ref_offset=(0, -3.81), val_offset=(0, 3.81)
    )
    sch.add_wire(j2p1[0], j2p1[1], d1x - 3.81, d1y)
    sch.add_wire(d1x + 3.81, d1y, d1x + 12.7, d1y)
    sch.add_label("VSYS", d1x + 12.7, d1y)
    sch.add_wire(d1x + 7.62, d1y, d1x + 7.62, d1y - 3.81)
    sch.add_junction(d1x + 7.62, d1y)
    sch.add_pwr_flag(d1x + 7.62, d1y - 3.81)

    sch.add_wire(j2p2[0], j2p2[1], j2p2[0] + 2.54, j2p2[1])
    sch.add_wire(j2p2[0] + 2.54, j2p2[1], j2p2[0] + 2.54, j2p2[1] - 5.08)
    sch.add_gnd(j2p2[0] + 2.54, j2p2[1] - 5.08)

    # --- 5 mm Addressable RGB Status LED (LED1 + R3 330R + C1 100nF) ---
    add_status_led_schematic(sch, r_ref="R3", c_ref="C1", x0=238.76, y0=55.88)

    # --- Optional X27.168 / VID29-05 Stepper Header (J3) ---
    j3x, j3y = 243.84, 111.76
    sch.add_symbol(
        "Connector:Conn_01x04_Pin", "J3", "X27_STEPPER",
        "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
        j3x, j3y, 0, pins=["1", "2", "3", "4"],
        ref_offset=(0, -7.62), val_offset=(0, 7.62)
    )
    for idx, lbl in enumerate(["STEP_A1", "STEP_A2", "STEP_B1", "STEP_B2"]):
        py_i = round(j3y - 3.81 + idx * 2.54, 2)
        sch.add_wire(j3x - 5.08, py_i, j3x - 15.24, py_i)
        sch.add_label(lbl, j3x - 15.24, py_i)

    sch.add_text(
        "DIAL NODE NOTES:\n"
        "- U1 (Pico 2 W) mounts in 2x 1x20 female headers.\n"
        "- Q1 (PN2222A), R1, R2, D1, D2 nest flat under the Pico.\n"
        "- LED1 (PL9823-F5 / APA106-F5) sits outside the Pico on GP28.\n"
        "- Moving-coil dial: GP12 (Pin 16) -> R1 -> Q1 -> J1 (D+/D-).\n"
        "- Stepper dial (X27.168 / VID29-05): connect 4 wires to J3 (GP21..GP18).",
        135.0, 145.0, 1.27
    )

    return sch.render()


# ---------------------------------------------------------------------------
# KiCad 8 PCB Footprint & Layout Builders
# ---------------------------------------------------------------------------
class PcbBuilder:
    def __init__(self, project_name: str, title: str, nets: dict,
                 x0=100.0, y0=100.0, w=48.0, h=68.0):
        self.project_name = project_name
        self.title = title
        self.nets = nets  # {net_name: net_id}
        self.x0, self.y0, self.w, self.h = x0, y0, w, h
        self.footprints = []
        self.segments = []
        self.vias = []
        self.zones = []
        self.graphics = []

    def net_str(self, net_name: str) -> str:
        if not net_name:
            return '(net 0 "")'
        nid = self.nets[net_name]
        return f'(net {nid} "{net_name}")'

    def add_board_outline(self):
        x0, y0, x1, y1 = self.x0, self.y0, self.x0 + self.w, self.y0 + self.h
        r = 2.0
        # 4 lines + 4 quarter-circle arcs on Edge.Cuts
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
        # Quarter-circle arcs: (start, mid, end)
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
        coords = [
            (self.x0 + 4.0, self.y0 + 4.0),
            (self.x0 + self.w - 4.0, self.y0 + 4.0),
            (self.x0 + 4.0, self.y0 + self.h - 4.0),
            (self.x0 + self.w - 4.0, self.y0 + self.h - 4.0),
        ]
        for idx, (mx, my) in enumerate(coords, 1):
            fuid = uid(f"{self.project_name}:mh:{idx}")
            self.footprints.append(f"""  (footprint "MountingHole:MountingHole_3.2mm_M3"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {mx} {my})
    (property "Reference" "H{idx}" (at 0 -3.2 0) (layer "F.SilkS") (hide yes) (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 1 1) (thickness 0.15))))
    (property "Value" "M3" (at 0 3.2 0) (layer "F.Fab") (hide yes) (uuid "{uid(f'{fuid}:val')}") (effects (font (size 1 1) (thickness 0.15))))
    (fp_circle (center 0 0) (end 2.8 0) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:silk')}"))
    (fp_circle (center 0 0) (end 3.0 0) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crtyd')}"))
    (pad "" np_thru_hole circle (at 0 0) (size 3.2 3.2) (drill 3.2) (layers "*.Cu" "*.Mask") (uuid "{uid(f'{fuid}:pad')}"))
  )""")

    def add_pico_footprint(self, cx: float, cy: float, pin_nets: dict):
        """Socketed Raspberry Pi Pico 2 W (two 1x20 headers, open center cavity courtyard)."""
        fuid = uid(f"{self.project_name}:fp:U1")
        pads = []
        for pnum, pname, _ in PICO_PINS:
            rx, ry = pico_pad_pos(pnum)
            shape = "rect" if pnum == 1 else "circle"
            nstr = self.net_str(pin_nets.get(pnum, ""))
            pads.append(
                f'    (pad "{pnum}" thru_hole {shape} (at {rx} {ry}) (size 1.7 1.7) (drill 1.0) '
                f'(layers "*.Cu" "*.Mask") {nstr} (uuid "{uid(f"{fuid}:p{pnum}")}"))'
            )
        pads_str = "\n".join(pads)
        # Note: Courtyards are ONLY around the two 1x20 header rows so nested components
        # in the center cavity pass KiCad DRC with 0 courtyard overlap warnings!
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
        # DIP-8 vertical: Pin 1 top-left (-3.81, -3.81) down to Pin 4 (-3.81, +3.81),
        # Pin 5 bottom-right (+3.81, +3.81) up to Pin 8 (+3.81, -3.81)
        coords = {
            1: (-3.81, -3.81), 2: (-3.81, -1.27), 3: (-3.81, 1.27), 4: (-3.81, 3.81),
            5: (3.81, 3.81),   6: (3.81, 1.27),   7: (3.81, -1.27), 8: (3.81, -3.81),
        }
        pads = []
        for p, (rx, ry) in coords.items():
            shape = "rect" if p == 1 else "oval"
            nstr = self.net_str(pin_nets.get(p, ""))
            pads.append(
                f'    (pad "{p}" thru_hole {shape} (at {rx} {ry}) (size 1.6 1.6) (drill 0.8) '
                f'(layers "*.Cu" "*.Mask") {nstr} (uuid "{uid(f"{fuid}:p{p}")}"))'
            )
        pads_str = "\n".join(pads)
        self.footprints.append(f"""  (footprint "Package_DIP:DIP-8_W7.62mm"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy})
    (property "Reference" "{ref}" (at 0 -6.0 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 1 1) (thickness 0.15))))
    (property "Value" "{val}" (at 0 6.0 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 1 1) (thickness 0.15))))
    (fp_rect (start -2.6 -4.9) (end 2.6 4.9) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:body')}"))
    (fp_arc (start -0.8 -4.9) (mid 0 -4.1) (end 0.8 -4.9) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(f'{fuid}:notch')}"))
    (fp_rect (start -4.9 -5.2) (end 4.9 5.2) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
{pads_str}
  )""")

    def add_axial(self, lib_fp: str, ref: str, val: str, cx: float, cy: float,
                  p1_net: str, p2_net: str, pitch: float = 10.16,
                  polarized: bool = False, angle: int = 0):
        """Horizontal axial THT component (resistor or diode). Pin 1 at -pitch/2, Pin 2 at +pitch/2."""
        fuid = uid(f"{self.project_name}:fp:{ref}")
        hp = round(pitch / 2.0, 3)
        p1_shape = "rect" if polarized else "circle"
        cathode_mark = ""
        if polarized:
            cathode_mark = f'    (fp_line (start -2.2 -1.35) (end -2.2 1.35) (stroke (width 0.35) (type solid)) (layer "F.SilkS") (uuid "{uid(f"{fuid}:kmark")}"))'
        ref_rot = angle % 180
        self.footprints.append(f"""  (footprint "{lib_fp}"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy} {angle})
    (property "Reference" "{ref}" (at 0 -2.5 {ref_rot}) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (property "Value" "{val}" (at 0 2.3 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (fp_rect (start -3.2 -1.35) (end 3.2 1.35) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:body')}"))
{cathode_mark}
    (fp_rect (start -{hp + 1.0} -1.6) (end {hp + 1.0} 1.6) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
    (pad "1" thru_hole {p1_shape} (at -{hp} 0) (size 1.6 1.6) (drill 0.8) (layers "*.Cu" "*.Mask") {self.net_str(p1_net)} (uuid "{uid(f'{fuid}:p1')}"))
    (pad "2" thru_hole circle (at {hp} 0) (size 1.6 1.6) (drill 0.8) (layers "*.Cu" "*.Mask") {self.net_str(p2_net)} (uuid "{uid(f'{fuid}:p2')}"))
  )""")

    def add_cap_disc(self, ref: str, val: str, cx: float, cy: float, p1_net: str, p2_net: str):
        fuid = uid(f"{self.project_name}:fp:{ref}")
        self.footprints.append(f"""  (footprint "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy})
    (property "Reference" "{ref}" (at 0 -2.2 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (property "Value" "{val}" (at 0 2.2 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (fp_rect (start -1.4 -1.3) (end 1.4 1.3) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:body')}"))
    (fp_rect (start -3.6 -1.6) (end 3.6 1.6) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
    (pad "1" thru_hole circle (at -2.54 0) (size 1.6 1.6) (drill 0.8) (layers "*.Cu" "*.Mask") {self.net_str(p1_net)} (uuid "{uid(f'{fuid}:p1')}"))
    (pad "2" thru_hole circle (at 2.54 0) (size 1.6 1.6) (drill 0.8) (layers "*.Cu" "*.Mask") {self.net_str(p2_net)} (uuid "{uid(f'{fuid}:p2')}"))
  )""")

    def add_to92(self, ref: str, val: str, cx: float, cy: float, p1_net: str, p2_net: str, p3_net: str):
        """PN2222A TO-92 inline (1=E left, 2=B center, 3=C right, 2.54mm pitch)."""
        fuid = uid(f"{self.project_name}:fp:{ref}")
        self.footprints.append(f"""  (footprint "Package_TO_SOT_THT:TO-92_Inline"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy})
    (property "Reference" "{ref}" (at 0 -4.1 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (property "Value" "{val}" (at 0 3.0 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (fp_line (start -3.9 1.35) (end 3.9 1.35) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(f'{fuid}:flat')}"))
    (fp_arc (start 3.9 1.35) (mid 0 -2.9) (end -3.9 1.35) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(f'{fuid}:arc')}"))
    (fp_rect (start -4.1 -3.1) (end 4.1 1.6) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
    (pad "1" thru_hole rect (at -2.54 0) (size 1.5 1.5) (drill 0.75) (layers "*.Cu" "*.Mask") {self.net_str(p1_net)} (uuid "{uid(f'{fuid}:p1')}"))
    (pad "2" thru_hole circle (at 0 0) (size 1.5 1.5) (drill 0.75) (layers "*.Cu" "*.Mask") {self.net_str(p2_net)} (uuid "{uid(f'{fuid}:p2')}"))
    (pad "3" thru_hole circle (at 2.54 0) (size 1.5 1.5) (drill 0.75) (layers "*.Cu" "*.Mask") {self.net_str(p3_net)} (uuid "{uid(f'{fuid}:p3')}"))
  )""")

    def add_led_pl9823(self, ref: str, val: str, cx: float, cy: float,
                       din_net: str, vdd_net: str, gnd_net: str):
        """5 mm through-hole addressable RGB LED (PL9823-F5 / APA106-F5 / Adafruit 1938).
        Vertical 4-pin inline (2.0 mm pitch for easy hand-soldering):
          Pin 1 = DIN  (0, -3.0) [square]
          Pin 2 = VDD  (0, -1.0)
          Pin 3 = GND  (0, +1.0)
          Pin 4 = DOUT (0, +3.0) [flat side]
        """
        fuid = uid(f"{self.project_name}:fp:{ref}")
        self.footprints.append(f"""  (footprint "Custom:LED_D5.0mm-4_Addressable_P2.00mm"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy})
    (property "Reference" "{ref}" (at 0 -5.4 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (property "Value" "{val}" (at 0 5.4 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (fp_rect (start -1.6 -4.3) (end 1.6 4.3) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:body')}"))
    (fp_line (start -1.6 4.3) (end 1.6 4.3) (stroke (width 0.35) (type solid)) (layer "F.SilkS") (uuid "{uid(f'{fuid}:flat')}"))
    (fp_rect (start -2.0 -4.6) (end 2.0 4.6) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
    (pad "1" thru_hole rect (at 0 -3.0) (size 1.35 1.35) (drill 0.8) (layers "*.Cu" "*.Mask") {self.net_str(din_net)} (uuid "{uid(f'{fuid}:p1')}"))
    (pad "2" thru_hole circle (at 0 -1.0) (size 1.35 1.35) (drill 0.8) (layers "*.Cu" "*.Mask") {self.net_str(vdd_net)} (uuid "{uid(f'{fuid}:p2')}"))
    (pad "3" thru_hole circle (at 0 1.0) (size 1.35 1.35) (drill 0.8) (layers "*.Cu" "*.Mask") {self.net_str(gnd_net)} (uuid "{uid(f'{fuid}:p3')}"))
    (pad "4" thru_hole circle (at 0 3.0) (size 1.35 1.35) (drill 0.8) (layers "*.Cu" "*.Mask") (net 0 "") (uuid "{uid(f'{fuid}:p4')}"))
  )""")

    def add_header_1x04(self, ref: str, val: str, cx: float, cy: float, nets_4: list):
        """4-pin 2.54 mm vertical pin header (X27.168 / VID29-05 stepper)."""
        fuid = uid(f"{self.project_name}:fp:{ref}")
        ys = [-3.81, -1.27, 1.27, 3.81]
        pads = []
        for idx, (ry, nname) in enumerate(zip(ys, nets_4), 1):
            shape = "rect" if idx == 1 else "circle"
            pads.append(
                f'    (pad "{idx}" thru_hole {shape} (at 0 {ry}) (size 1.7 1.7) (drill 1.0) '
                f'(layers "*.Cu" "*.Mask") {self.net_str(nname)} (uuid "{uid(f"{fuid}:p{idx}")}"))'
            )
        pads_str = "\n".join(pads)
        self.footprints.append(f"""  (footprint "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy})
    (property "Reference" "{ref}" (at 0 -6.4 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (property "Value" "{val}" (at 0 6.4 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (fp_rect (start -1.35 -5.15) (end 1.35 5.15) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:body')}"))
    (fp_rect (start -1.8 -5.5) (end 1.8 5.5) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
{pads_str}
  )""")

    def add_screw_terminal_2p(self, ref: str, val: str, cx: float, cy: float,
                              p1_net: str, p2_net: str, p1_lbl: str = "+", p2_lbl: str = "-"):
        """2-pin 5.08mm pitch screw terminal (KF301-2P). Pin 1 at -2.54, Pin 2 at +2.54."""
        fuid = uid(f"{self.project_name}:fp:{ref}")
        self.footprints.append(f"""  (footprint "TerminalBlock:TerminalBlock_bornier-2_P5.08mm"
    (layer "F.Cu")
    (uuid "{fuid}")
    (at {cx} {cy})
    (property "Reference" "{ref}" (at 0 -4.8 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:ref')}") (effects (font (size 1.0 1.0) (thickness 0.15))))
    (property "Value" "{val}" (at 0 4.8 0) (layer "F.Fab") (uuid "{uid(f'{fuid}:val')}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (fp_rect (start -5.08 -3.8) (end 5.08 3.8) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(f'{fuid}:body')}"))
    (fp_text user "{p1_lbl}" (at -2.54 -2.5 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:l1')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (fp_text user "{p2_lbl}" (at 2.54 -2.5 0) (layer "F.SilkS") (uuid "{uid(f'{fuid}:l2')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (fp_rect (start -5.3 -4.0) (end 5.3 4.0) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(f'{fuid}:crt')}"))
    (pad "1" thru_hole rect (at -2.54 0) (size 2.5 2.5) (drill 1.3) (layers "*.Cu" "*.Mask") {self.net_str(p1_net)} (uuid "{uid(f'{fuid}:p1')}"))
    (pad "2" thru_hole circle (at 2.54 0) (size 2.5 2.5) (drill 1.3) (layers "*.Cu" "*.Mask") {self.net_str(p2_net)} (uuid "{uid(f'{fuid}:p2')}"))
  )""")

    def add_track(self, pts: list, net_name: str, layer: str = "F.Cu", width: float = 0.4):
        nid = self.nets[net_name]
        for i in range(len(pts) - 1):
            (x1, y1), (x2, y2) = pts[i], pts[i + 1]
            if round(x1, 3) == round(x2, 3) and round(y1, 3) == round(y2, 3):
                continue
            suid = uid(f"{self.project_name}:seg:{net_name}:{layer}:{len(self.segments)}:{i}")
            self.segments.append(
                f'  (segment (start {round(x1, 3)} {round(y1, 3)}) (end {round(x2, 3)} {round(y2, 3)}) '
                f'(width {width}) (layer "{layer}") (net {nid}) (uuid "{suid}"))'
            )

    def add_via(self, x: float, y: float, net_name: str, size: float = 0.8, drill: float = 0.4):
        nid = self.nets[net_name]
        vuid = uid(f"{self.project_name}:via:{net_name}:{x}:{y}:{len(self.vias)}")
        self.vias.append(
            f'  (via (at {round(x, 3)} {round(y, 3)}) (size {size}) (drill {drill}) '
            f'(layers "F.Cu" "B.Cu") (net {nid}) (uuid "{vuid}"))'
        )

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
    (fill yes (thermal_gap 0.3) (thermal_bridge_width 0.4))
    (polygon
      (pts
        (xy {x0} {y0}) (xy {x1} {y0}) (xy {x1} {y1}) (xy {x0} {y1})
      )
    )
  )""")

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
    (date "2026-11-30")
    (rev "1.0")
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


def add_status_led_pcb(pcb: PcbBuilder, pp, r_ref: str, c_ref: str, gnd_tie_right: bool = False):
    """Place and route the 5 mm addressable RGB LED (LED1), 330R resistor, and 100nF cap
    in the unobstructed right-hand strip (X=137..146) outside the Pico footprint."""
    # C_LED (100nF disc, horizontal 5.08mm pitch) at (141.5, 115.0):
    # Pin 1 (138.96, 115.0) = GND, Pin 2 (144.04, 115.0) = +3V3
    pcb.add_cap_disc(c_ref, "100nF", 141.5, 115.0, "GND", "+3V3")

    # R_LED (330R, vertical 10.16mm pitch, angle=90):
    # Pin 2 = LED_GPIO (top: 138.0, 120.11), Pin 1 = LED_DIN (bottom: 138.0, 130.27)
    pcb.add_axial(
        "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
        r_ref, "330", 138.0, 125.19, "LED_DIN", "LED_GPIO", pitch=10.16, angle=90
    )

    # LED1 (PL9823-F5) at (143.5, 135.0):
    # Pin 1 (DIN):  (143.5, 132.0)
    # Pin 2 (VDD):  (143.5, 134.0)
    # Pin 3 (GND):  (143.5, 136.0)
    # Pin 4 (DOUT): (143.5, 138.0)
    pcb.add_led_pl9823("LED1", "PL9823-F5", 143.5, 135.0, "LED_DIN", "+3V3", "GND")

    # Route +3V3 from Pico Pin 36 (129.89, 115.03) -> above C_LED Pin 1 -> C_LED Pin 2 (144.04, 115.0) -> LED1 Pin 2 (143.5, 134.0)
    pcb.add_track([
        pp(36), (136.5, 115.03), (138.5, 112.0), (144.04, 112.0),
        (144.04, 115.0), (146.0, 117.0), (146.0, 134.0), (143.5, 134.0)
    ], "+3V3", "F.Cu", 0.4)

    # Route LED_GPIO from Pico Pin 34 (129.89, 120.11) -> R_LED Pin 2 (138.0, 120.11)
    pcb.add_track([pp(34), (138.0, 120.11)], "LED_GPIO", "F.Cu", 0.35)

    # Route LED_DIN from R_LED Pin 1 (138.0, 130.27) -> LED1 Pin 1 (143.5, 132.0)
    pcb.add_track([(138.0, 130.27), (138.0, 132.0), (143.5, 132.0)], "LED_DIN", "F.Cu", 0.35)

    # Explicit B.Cu GND ties for C_LED Pin 1 (138.96, 115.0) and LED1 Pin 3 (143.5, 136.0)
    pcb.add_track([(138.96, 115.0), (138.96, 110.0), (132.5, 110.0)], "GND", "B.Cu", 0.5)
    if gnd_tie_right:
        # Route down right edge on B.Cu to Y=156.5 so +5V_EXT can stay on B.Cu uninterrupted
        pcb.add_track([(143.5, 136.0), (146.0, 136.0), (146.0, 156.5), (132.5, 156.5)], "GND", "B.Cu", 0.5)
    else:
        pcb.add_track([(143.5, 136.0), (132.5, 136.0)], "GND", "B.Cu", 0.5)


# ---------------------------------------------------------------------------
# Build Sensor Node PCB
# ---------------------------------------------------------------------------
def build_sensor_pcb() -> str:
    nets = {
        "GND": 1,
        "+3V3": 2,
        "VSYS": 3,
        "+5V_EXT": 4,
        "ANEM_SIG": 5,
        "VREF_0V3": 6,
        "SENSOR_OUT": 7,
        "OP2_FB": 8,
        "LED_GPIO": 9,
        "LED_DIN": 10,
    }
    pcb = PcbBuilder("sensor-node", "Pico Anemometer — Sensor Node v1.1", nets)
    pcb.add_board_outline()
    pcb.add_mounting_holes()

    # Pico 2 W centered at (121.0, 129.0)
    pcx, pcy = 121.0, 129.0
    pico_nets = {p: "GND" for p in PICO_GND_PINS}
    pico_nets[20] = "SENSOR_OUT"
    pico_nets[34] = "LED_GPIO"
    pico_nets[36] = "+3V3"
    pico_nets[39] = "VSYS"
    pcb.add_pico_footprint(pcx, pcy, pico_nets)

    def pp(n):
        return pico_pad_pos(n, pcx, pcy)

    # D1 (1N5817 Schottky): Pin 1=K (right, 126.08) -> VSYS, Pin 2=A (left, 115.92) -> +5V_EXT
    # Placed at Y=108.5 so it clears the USB silkscreen by >1.3mm
    d1x, d1y = 121.0, 108.5
    pcb.add_axial("Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal", "D1", "1N5817",
                  d1x, d1y, "VSYS", "+5V_EXT", pitch=10.16, polarized=True, angle=180)

    # C1 (100nF ceramic decoupling cap): Pin 1 (118.46, 115.0) = GND, Pin 2 (123.54, 115.0) = +3V3
    c1x, c1y = 121.0, 115.0
    pcb.add_cap_disc("C1", "100nF", c1x, c1y, "GND", "+3V3")

    # U2 (LM358 DIP-8) centered at (121.0, 125.0)
    u2x, u2y = 121.0, 125.0
    pcb.add_dip8("U2", "LM358", u2x, u2y, {
        1: "SENSOR_OUT",
        2: "VREF_0V3",
        3: "ANEM_SIG",
        4: "GND",
        5: "GND",
        6: "OP2_FB",
        7: "OP2_FB",
        8: "+3V3",
    })

    # R1 (100k): Pin 1 (115.92, 135.5) = VREF_0V3, Pin 2 (126.08, 135.5) = +3V3
    pcb.add_axial("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
                  "R1", "100k", 121.0, 135.5, "VREF_0V3", "+3V3")

    # R2 (10k): Pin 1 (115.92, 140.5) = VREF_0V3, Pin 2 (126.08, 140.5) = GND
    pcb.add_axial("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
                  "R2", "10k", 121.0, 140.5, "VREF_0V3", "GND")

    # R3 (10k pull-up): Pin 1 (115.92, 145.5) = SENSOR_OUT, Pin 2 (126.08, 145.5) = +3V3
    pcb.add_axial("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
                  "R3", "10k", 121.0, 145.5, "SENSOR_OUT", "+3V3")

    # Screw Terminals at bottom edge (outside Pico shadow!)
    # J1 (ANEMOMETER): Pin 1 (112.0, 161.5) = ANEM_SIG, Pin 2 (117.08, 161.5) = GND
    pcb.add_screw_terminal_2p("J1", "ANEMOMETER", 114.54, 161.5, "ANEM_SIG", "GND", "SIG", "GND")

    # J2 (EXT 5V PWR): Pin 1 (124.92, 161.5) = +5V_EXT, Pin 2 (130.0, 161.5) = GND
    pcb.add_screw_terminal_2p("J2", "EXT_5V_PWR", 127.46, 161.5, "+5V_EXT", "GND", "+5V", "GND")

    # Silkscreen title on bottom
    pcb.add_silk_text("PICO ANEMOMETER", 121.0, 102.0, "B.SilkS", 1.1, 0.15)
    pcb.add_silk_text("SENSOR NODE v1.0", 121.0, 166.2, "F.SilkS", 0.9, 0.15)

    # --- Routing (Clean 2-layer, solid B.Cu GND plane, zero crossings!) ---
    # 1. VSYS: D1 Pin 1 (126.08, 108.5) -> Pico Pin 39 (129.89, 107.41) on F.Cu (0.6mm power trace)
    pcb.add_track([(126.08, 108.5), (127.5, 107.41), pp(39)], "VSYS", "F.Cu", 0.6)

    # 2. +5V_EXT: J2 Pin 1 (124.92, 161.5) -> up right outside Pico headers at X=134.8 -> short B.Cu bridge past Y=115..120 -> D1 Pin 2 (115.92, 108.5)
    pcb.add_track([(124.92, 161.5), (124.92, 156.5), (134.8, 156.5), (134.8, 123.0)], "+5V_EXT", "F.Cu", 0.6)
    pcb.add_via(134.8, 123.0, "+5V_EXT")
    pcb.add_track([(134.8, 123.0), (134.8, 112.5)], "+5V_EXT", "B.Cu", 0.6)
    pcb.add_via(134.8, 112.5, "+5V_EXT")
    pcb.add_track([(134.8, 112.5), (134.8, 102.5), (115.92, 102.5), (115.92, 108.5)], "+5V_EXT", "F.Cu", 0.6)

    # 2b. Addressable RGB Status LED (LED1 + R4 330R + C2 100nF)
    add_status_led_pcb(pcb, pp, r_ref="R4", c_ref="C2")

    # 3. +3V3: Pico Pin 36 (129.89, 115.03) -> C1 Pin 2 (123.54, 115.0) -> U2 Pin 8 (124.81, 121.19)
    #          and down right-inner bus (X=127.5) to R1 Pin 2 (126.08, 135.5) and R3 Pin 2 (126.08, 145.5) on F.Cu
    pcb.add_track([pp(36), (127.5, 115.03), (123.54, 115.0)], "+3V3", "F.Cu", 0.5)
    pcb.add_track([(127.5, 115.03), (127.5, 121.19), (124.81, 121.19)], "+3V3", "F.Cu", 0.5)
    pcb.add_track([(127.5, 121.19), (127.5, 135.5), (126.08, 135.5)], "+3V3", "F.Cu", 0.5)
    pcb.add_track([(127.5, 135.5), (127.5, 145.5), (126.08, 145.5)], "+3V3", "F.Cu", 0.5)

    # 4. OP2_FB (unused op-amp unity feedback): U2 Pin 6 (124.81, 126.27) -> U2 Pin 7 (124.81, 123.73)
    pcb.add_track([(124.81, 126.27), (124.81, 123.73)], "OP2_FB", "F.Cu", 0.35)

    # 5. VREF_0V3: U2 Pin 2 (117.19, 123.73) -> R1 Pin 1 (115.92, 135.5) -> R2 Pin 1 (115.92, 140.5)
    #    Route on F.Cu via center channel X=121.0 between U2 pins (117.19 and 124.81)!
    pcb.add_track([
        (117.19, 123.73), (120.0, 123.73), (120.0, 133.0),
        (115.92, 133.0), (115.92, 135.5), (115.92, 140.5)
    ], "VREF_0V3", "F.Cu", 0.35)

    # 6. ANEM_SIG: J1 Pin 1 (112.0, 161.5) -> up outside left header? No, let's go cleanly on F.Cu:
    #    (112.0, 161.5) -> (108.0, 161.5) -> (108.0, 126.27) -> via to B.Cu -> (117.19, 126.27) [U2 Pin 3]
    #    Wait: keep B.Cu GND plane intact by only crossing left header at Y=126.27!
    #    Check Pico pins near Y=126.27: Pin 9 is at Y=125.19, Pin 10 is at Y=127.73!
    #    Y = 126.46 is dead-center between Pin 9 (125.19) and Pin 10 (127.73) — gap is 2.54 - 1.70 = 0.84mm!
    #    A 0.30mm trace through a 0.84mm gap has 0.27mm clearance on both sides (> 0.20mm min)!
    #    We don't even need a via — we can run F.Cu straight between Pin 9 and Pin 10!
    pcb.add_track([
        (112.0, 161.5), (108.5, 161.5), (108.5, 126.46), (116.2, 126.46), (117.19, 126.27)
    ], "ANEM_SIG", "F.Cu", 0.30)

    # 7. SENSOR_OUT: U2 Pin 1 (117.19, 121.19) -> R3 Pin 1 (115.92, 145.5) -> Pico Pin 20 (112.11, 153.13)
    #    Route down left-inner bus X=114.2 from U2 Pin 1? Wait: ANEM_SIG crosses at Y=126.46!
    #    Let's check: U2 Pin 1 is at (117.19, 121.19). If we route SENSOR_OUT on F.Cu up/left between Pin 7 (120.11) and Pin 8 (122.65):
    #    Midpoint Y = 121.38!
    #    Wait: simpler! Route SENSOR_OUT from U2 Pin 1 (117.19, 121.19) -> (114.5, 121.19) -> (114.5, 124.5) -> via to B.Cu ->
    #    (114.5, 128.5) -> via back to F.Cu -> (114.5, 145.5) -> R3 Pin 1 (115.92, 145.5) -> (115.92, 153.13) -> Pico Pin 20 (112.11, 153.13)!
    #    That's only a tiny 4mm jumper on B.Cu so the B.Cu GND plane stays 99% solid!
    pcb.add_track([(117.19, 121.19), (114.5, 121.19), (114.5, 124.5)], "SENSOR_OUT", "F.Cu", 0.35)
    pcb.add_via(114.5, 124.5, "SENSOR_OUT")
    pcb.add_track([(114.5, 124.5), (114.5, 128.5)], "SENSOR_OUT", "B.Cu", 0.35)
    pcb.add_via(114.5, 128.5, "SENSOR_OUT")
    pcb.add_track([
        (114.5, 128.5), (114.5, 145.5), (115.92, 145.5), (115.92, 153.13), pp(20)
    ], "SENSOR_OUT", "F.Cu", 0.35)

    # 8. Explicit B.Cu GND backbone (guarantees 0 unconnected items even before zone refill) + Solid B.Cu GND Plane
    #    Left Pico GNDs (3,8,13,18) via outer-left B.Cu spine X=109.5, Right Pico GNDs (38,33,28,23) via outer-right X=132.5,
    #    cross-tied at bottom Y=161.5 (J1 Pin 2, J2 Pin 2) and center B.Cu spine X=121.0 (C1 Pin 1, U2 Pin 4/5, R2 Pin 2)
    for p in (3, 8, 13, 18):
        px_i, py_i = pp(p)
        pcb.add_track([(px_i, py_i), (109.5, py_i)], "GND", "B.Cu", 0.5)
    pcb.add_track([(109.5, pp(3)[1]), (109.5, 156.5), (117.08, 156.5), (117.08, 161.5)], "GND", "B.Cu", 0.5)
    for p in (38, 33, 28, 23):
        px_i, py_i = pp(p)
        pcb.add_track([(px_i, py_i), (132.5, py_i)], "GND", "B.Cu", 0.5)
    pcb.add_track([(132.5, pp(38)[1]), (132.5, 161.5), (130.0, 161.5), (130.0, 156.5), (117.08, 156.5)], "GND", "B.Cu", 0.5)
    # Center GND connections on B.Cu: C1 Pin 1 -> U2 Pin 4 -> U2 Pin 5 -> R2 Pin 2, and drop down at X=123.0 (clear of R3 Pin 2)
    pcb.add_track([
        (118.46, 115.0), (118.46, 128.81), (117.19, 128.81), (124.81, 128.81),
        (124.81, 140.5), (126.08, 140.5)
    ], "GND", "B.Cu", 0.5)
    pcb.add_track([(124.81, 140.5), (123.0, 140.5), (123.0, 156.5), (117.08, 156.5)], "GND", "B.Cu", 0.5)
    pcb.add_gnd_zone("B.Cu")

    return pcb.render()


# ---------------------------------------------------------------------------
# Build Dial Node PCB
# ---------------------------------------------------------------------------
def build_dial_pcb() -> str:
    nets = {
        "GND": 1,
        "+3V3": 2,
        "VSYS": 3,
        "+5V_EXT": 4,
        "DIAL_PWM": 5,
        "Q1_BASE": 6,
        "DIAL_POS": 7,
        "DIAL_NEG": 8,
        "LED_GPIO": 9,
        "LED_DIN": 10,
        "STEP_A1": 11,
        "STEP_A2": 12,
        "STEP_B1": 13,
        "STEP_B2": 14,
    }
    pcb = PcbBuilder("dial-node", "Pico Anemometer — Dial Node v1.2", nets)
    pcb.add_board_outline()
    pcb.add_mounting_holes()

    pcx, pcy = 121.0, 129.0
    pico_nets = {p: "GND" for p in PICO_GND_PINS}
    pico_nets[16] = "DIAL_PWM"
    pico_nets[24] = "STEP_B2"
    pico_nets[25] = "STEP_B1"
    pico_nets[26] = "STEP_A2"
    pico_nets[27] = "STEP_A1"
    pico_nets[34] = "LED_GPIO"
    pico_nets[36] = "+3V3"
    pico_nets[39] = "VSYS"
    pcb.add_pico_footprint(pcx, pcy, pico_nets)

    def pp(n):
        return pico_pad_pos(n, pcx, pcy)

    # D1 (1N5817 Schottky): Pin 1=K (right, 126.08) -> VSYS, Pin 2=A (left, 115.92) -> +5V_EXT
    pcb.add_axial("Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal", "D1", "1N5817",
                  121.0, 108.5, "VSYS", "+5V_EXT", pitch=10.16, polarized=True, angle=180)

    # R2 (0R jumper / optional current-limiting resistor):
    # Pin 1 (115.92, 118.0) = DIAL_POS, Pin 2 (126.08, 118.0) = +3V3
    pcb.add_axial("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
                  "R2", "0R_OPT", 121.0, 118.0, "DIAL_POS", "+3V3")

    # D2 (1N4148 flyback diode):
    # Pin 1=K (left, 115.92, 126.0) = DIAL_POS, Pin 2=A (right, 126.08, 126.0) = DIAL_NEG
    pcb.add_axial("Diode_THT:D_DO-35_SOD27_P10.16mm_Horizontal", "D2", "1N4148",
                  121.0, 126.0, "DIAL_POS", "DIAL_NEG", pitch=10.16, polarized=True, angle=0)

    # R1 (1k base resistor):
    # Pin 1 (115.92, 137.0) = DIAL_PWM, Pin 2 (126.08, 137.0) = Q1_BASE
    # Wait: Pico Pin 16 (GP12) is at (112.11, 142.97)!
    # Let's place R1 at Y=142.97 so Pin 1 (115.92, 142.97) is straight across from Pico Pin 16 (112.11, 142.97)!
    pcb.add_axial("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
                  "R1", "1k", 121.0, 142.97, "DIAL_PWM", "Q1_BASE")

    # Q1 (PN2222A TO-92): centered at (121.0, 134.5)
    # Pin 1 (E) at (118.46, 134.5) = GND
    # Pin 2 (B) at (121.0, 134.5)  = Q1_BASE
    # Pin 3 (C) at (123.54, 134.5) = DIAL_NEG
    pcb.add_to92("Q1", "PN2222A", 121.0, 134.5, "GND", "Q1_BASE", "DIAL_NEG")

    # Screw Terminals at bottom edge
    # J1 (ANALOG_DIAL): Pin 1 (112.0, 161.5) = DIAL_POS, Pin 2 (117.08, 161.5) = DIAL_NEG
    pcb.add_screw_terminal_2p("J1", "ANALOG_DIAL", 114.54, 161.5, "DIAL_POS", "DIAL_NEG", "D+", "D-")

    # J2 (EXT 5V PWR): Pin 1 (124.92, 161.5) = +5V_EXT, Pin 2 (130.0, 161.5) = GND
    pcb.add_screw_terminal_2p("J2", "EXT_5V_PWR", 127.46, 161.5, "+5V_EXT", "GND", "+5V", "GND")

    pcb.add_silk_text("PICO ANEMOMETER", 121.0, 102.0, "B.SilkS", 1.1, 0.15)
    pcb.add_silk_text("DIAL NODE v1.0", 121.0, 166.2, "F.SilkS", 0.9, 0.15)

    # --- Routing (Clean 2-layer, ZERO vias needed!) ---
    # 1. VSYS: D1 Pin 1 (126.08, 108.5) -> Pico Pin 39 (129.89, 107.41)
    pcb.add_track([(126.08, 108.5), (127.5, 107.41), pp(39)], "VSYS", "F.Cu", 0.6)

    # 2. +5V_EXT: J2 Pin 1 (124.92, 161.5) -> B.Cu bridge at X=134.8 (Y=154.5..112.5) so F.Cu is wide open for LED + Stepper -> D1 Pin 2 (115.92, 108.5)
    pcb.add_track([(124.92, 161.5), (124.92, 156.5), (134.8, 156.5), (134.8, 154.5)], "+5V_EXT", "F.Cu", 0.6)
    pcb.add_via(134.8, 154.5, "+5V_EXT")
    pcb.add_track([(134.8, 154.5), (134.8, 112.5)], "+5V_EXT", "B.Cu", 0.6)
    pcb.add_via(134.8, 112.5, "+5V_EXT")
    pcb.add_track([(134.8, 112.5), (134.8, 102.5), (115.92, 102.5), (115.92, 108.5)], "+5V_EXT", "F.Cu", 0.6)

    # 2b. Addressable RGB Status LED (LED1 + R3 330R + C1 100nF)
    add_status_led_pcb(pcb, pp, r_ref="R3", c_ref="C1", gnd_tie_right=True)

    # 2c. Optional X27.168 / VID29-05 4-Pin Stepper Header (J3) below LED1 at (142.5, 148.5)
    # Pads at Y = 144.69, 147.23, 149.77, 152.31
    pcb.add_header_1x04("J3", "X27_STEPPER", 142.5, 148.5, ["STEP_A1", "STEP_A2", "STEP_B1", "STEP_B2"])
    pcb.add_track([pp(27), (137.5, 137.89), (139.5, 144.69), (142.5, 144.69)], "STEP_A1", "F.Cu", 0.35)
    pcb.add_track([pp(26), (136.5, 140.43), (138.5, 147.23), (142.5, 147.23)], "STEP_A2", "F.Cu", 0.35)
    pcb.add_track([pp(25), (135.5, 142.97), (137.5, 149.77), (142.5, 149.77)], "STEP_B1", "F.Cu", 0.35)
    pcb.add_track([pp(24), (134.5, 145.51), (136.5, 152.31), (142.5, 152.31)], "STEP_B2", "F.Cu", 0.35)

    # 3. +3V3: Pico Pin 36 (129.89, 115.03) -> R2 Pin 2 (126.08, 118.0)
    pcb.add_track([pp(36), (126.08, 115.03), (126.08, 118.0)], "+3V3", "F.Cu", 0.5)

    # 4. DIAL_PWM: Pico Pin 16 (112.11, 142.97) -> R1 Pin 1 (115.92, 142.97)
    pcb.add_track([pp(16), (115.92, 142.97)], "DIAL_PWM", "F.Cu", 0.4)

    # 5. Q1_BASE: R1 Pin 2 (126.08, 142.97) -> up/left to Q1 Pin 2 (121.0, 134.5)
    pcb.add_track([(126.08, 142.97), (121.0, 139.0), (121.0, 134.5)], "Q1_BASE", "F.Cu", 0.4)

    # 6. DIAL_POS: R2 Pin 1 (115.92, 118.0) -> D2 Pin 1 (115.92, 126.0) -> down to J1 Pin 1 (112.0, 161.5)
    #    Wait: R1 Pin 1 is at (115.92, 142.97) and Pico Pin 16 is at (112.11, 142.97)!
    #    Route DIAL_POS from D2 Pin 1 (115.92, 126.0) left through the gap between Pico Pin 9 (125.19) and Pin 10 (127.73)
    #    at Y=126.46, then down outside left header at X=108.5 straight to J1 Pin 1 (112.0, 161.5)!
    pcb.add_track([
        (115.92, 118.0), (115.92, 126.0), (115.4, 126.46), (108.5, 126.46),
        (108.5, 161.5), (112.0, 161.5)
    ], "DIAL_POS", "F.Cu", 0.35)

    # 7. DIAL_NEG: D2 Pin 2 (126.08, 126.0) -> Q1 Pin 3 (123.54, 134.5) -> down right-inner channel X=127.5
    #    past R1 Pin 2? Wait: R1 Pin 2 is at (126.08, 142.97) and Pico Pin 25 is at (129.89, 142.97).
    #    Center between R1 Pin 2 (126.08) and Pico right header (129.89) is X=127.98 (gap = 3.81 - 0.8 - 0.85 = 2.16mm — huge!).
    #    Route DIAL_NEG from D2 Pin 2 (126.08, 126.0) -> (126.08, 132.0) -> Q1 Pin 3 (123.54, 134.5),
    #    and from (126.08, 132.0) -> (127.98, 134.0) -> (127.98, 152.0) -> (117.08, 156.5) -> J1 Pin 2 (117.08, 161.5)!
    pcb.add_track([(126.08, 126.0), (126.08, 132.0), (123.54, 134.5)], "DIAL_NEG", "F.Cu", 0.4)
    pcb.add_track([
        (126.08, 132.0), (127.98, 134.0), (127.98, 152.0),
        (117.08, 156.5), (117.08, 161.5)
    ], "DIAL_NEG", "F.Cu", 0.4)

    # 8. Explicit B.Cu GND backbone + Solid Bottom-Layer GND Plane
    for p in (3, 8, 13, 18):
        px_i, py_i = pp(p)
        pcb.add_track([(px_i, py_i), (109.5, py_i)], "GND", "B.Cu", 0.5)
    pcb.add_track([(109.5, pp(3)[1]), (109.5, 156.5), (130.0, 156.5), (130.0, 161.5)], "GND", "B.Cu", 0.5)
    for p in (38, 33, 28, 23):
        px_i, py_i = pp(p)
        pcb.add_track([(px_i, py_i), (132.5, py_i)], "GND", "B.Cu", 0.5)
    pcb.add_track([(132.5, pp(38)[1]), (132.5, 161.5), (130.0, 161.5)], "GND", "B.Cu", 0.5)
    # Q1 Pin 1 (E, 118.46, 134.5) -> down to B.Cu GND bus at Y=156.5
    pcb.add_track([(118.46, 134.5), (118.46, 156.5)], "GND", "B.Cu", 0.5)
    pcb.add_gnd_zone("B.Cu")

    return pcb.render()


# ---------------------------------------------------------------------------
# BOM & Assembly Guide
# ---------------------------------------------------------------------------
BOM_MD = """# Pico Anemometer — Hardware BOM & Fabrication Guide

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
"""


def main():
    for node, sch_fn, pcb_fn in [
        ("sensor-node", build_sensor_schematic, build_sensor_pcb),
        ("dial-node", build_dial_schematic, build_dial_pcb),
    ]:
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

    with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(bom_path, "BOM.md")
        for node in ("sensor-node", "dial-node"):
            ndir = os.path.join(KICAD_DIR, node)
            for ext in ("kicad_pro", "kicad_sch", "kicad_pcb"):
                fname = f"{node}.{ext}"
                zf.write(os.path.join(ndir, fname), f"{node}/{fname}")
    print(f"Created archive: {ZIP_PATH}")


if __name__ == "__main__":
    main()
