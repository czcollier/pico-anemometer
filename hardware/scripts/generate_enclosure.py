#!/usr/bin/env python3
"""
Generate JLC3DP-ready watertight STL files (base + lid) shared by all three
Pico Anemometer v2.0/v2.1 PCBs (`sensor-node`, `dial-coil`, `dial-stepper`:
70.0 x 62.0 mm, M3 mounting holes at 61.0 x 53.0 mm spacing, APA106-F5 5 mm RGB LED at (63.5, 31.5)).

Run with:
    uv run --with manifold3d --with trimesh python -I hardware/scripts/generate_enclosure.py
"""

import os
import numpy as np
import manifold3d as m3d
import trimesh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "enclosure")
os.makedirs(OUT_DIR, exist_ok=True)


def rounded_box(w: float, l: float, h: float, r: float, segs: int = 24) -> m3d.Manifold:
    """Create a Z-extruded rounded rectangle centered at X=0, Y=0, Z in [0, h]."""
    pts = []
    hw, hl = w / 2.0 - r, l / 2.0 - r
    corners = [
        (hw, hl, 0.0, np.pi / 2.0),
        (-hw, hl, np.pi / 2.0, np.pi),
        (-hw, -hl, np.pi, 3.0 * np.pi / 2.0),
        (hw, -hl, 3.0 * np.pi / 2.0, 2.0 * np.pi),
    ]
    for cx, cy, a0, a1 in corners:
        for i in range(segs + 1):
            a = a0 + (a1 - a0) * i / segs
            pts.append([cx + r * np.cos(a), cy + r * np.sin(a)])
    cs = m3d.CrossSection([pts])
    return cs.extrude(h)


def cyl(r: float, h: float, x: float, y: float, z: float = 0.0, segs: int = 32) -> m3d.Manifold:
    return m3d.Manifold.cylinder(h, r, r, segs).translate([x, y, z])


def box(dx: float, dy: float, dz: float, x0: float, y0: float, z0: float) -> m3d.Manifold:
    return m3d.Manifold.cube([dx, dy, dz], center=False).translate([x0, y0, z0])


def to_trimesh(man: m3d.Manifold) -> trimesh.Trimesh:
    mesh = man.to_mesh()
    verts = np.asarray(mesh.vert_properties, dtype=np.float64)[:, :3]
    faces = np.asarray(mesh.tri_verts, dtype=np.int64)
    return trimesh.Trimesh(vertices=verts, faces=faces, process=True)


def build_dial_enclosure():
    # v2.1 PCB coordinate mapping (70.0 x 62.0 mm, shared by Dial Node & Sensor Node):
    #   PCB X in [0, 70.0]  (pcb_x - 100.0)
    #   PCB Y in [0, 62.0]  (62.0 - (pcb_y - 100.0): Y=62 is North USB edge, Y=0 is South Antenna edge)
    cx, cy = 35.0, 31.0
    wall = 2.2
    floor_h = 2.2
    lid_h = 2.2
    inner_w = 80.0   # X: [-5.0, 75.0] (5 mm clearance on West/East wings)
    inner_l = 76.0   # Y: [-7.0, 69.0] (7 mm clearance on North/South ends)
    outer_w = inner_w + 2 * wall  # 84.4 mm
    outer_l = inner_l + 2 * wall  # 80.4 mm
    base_h = 33.0                 # Z: [0, 33.0] (total height with lid = 35.2 mm; clears USB + J3 DuPonts)
    r_out = 3.2
    r_in = 1.6

    # ---------------- BASE ----------------
    outer = rounded_box(outer_w, outer_l, base_h, r_out).translate([cx, cy, 0.0])
    cavity = rounded_box(inner_w, inner_l, base_h, r_in).translate([cx, cy, floor_h])
    base = outer - cavity

    # 4x PCB Mounting Standoffs (exact 61.0 x 53.0 mm pattern matching 70x62mm v2.1 PCBs)
    pcb_holes = [(4.5, 4.5), (65.5, 4.5), (4.5, 57.5), (65.5, 57.5)]
    standoff_h = 4.0  # Z = 2.2 .. 6.2 (PCB bottom at Z=6.2, top at Z=7.8)
    for hx, hy in pcb_holes:
        base = base + cyl(3.0, standoff_h, hx, hy, floor_h)
    for hx, hy in pcb_holes:
        # 2.7 mm pilot hole for self-tapping M3 x 6 mm screw
        base = base - cyl(1.35, standoff_h + 1.0, hx, hy, floor_h - 0.2)

    # 4x Corner Lid-Screw Pillars (outside the 70 x 62 mm PCB footprint)
    lid_holes = [(-1.0, -3.5), (71.0, -3.5), (-1.0, 65.5), (71.0, 65.5)]
    pillar_h = base_h - floor_h  # flush with top rim Z=33.0
    for lx, ly in lid_holes:
        base = base + cyl(3.2, pillar_h, lx, ly, floor_h)
    for lx, ly in lid_holes:
        # 2.7 mm pilot hole (10 mm deep) for M3 x 8 mm lid screw
        base = base - cyl(1.35, 10.5, lx, ly, base_h - 10.0)

    # Micro-USB Cutout on North wall (Y = 69.0 .. 71.2), centered on Pico USB (X = 36.0)
    usb_w, usb_h = 14.0, 10.5
    usb_z0 = 16.0  # Z = 16.0 .. 26.5 (clears standard micro-USB overmold & 31.2 mm lid lip)
    base = base - box(usb_w, wall + 2.0, usb_h, 36.0 - usb_w / 2.0, cy + inner_l / 2.0 - 1.0, usb_z0)

    # West Wire Exit Slot for J1 (Y = 22.0 .. 40.0 covers both Sensor J1@34 and Dial J1@28)
    base = base - box(wall + 2.0, 18.0, 8.0, cx - inner_w / 2.0 - wall - 1.0, 22.0, 7.5)

    # East Wire Exit Slots for J2 (Ext 5V @ Y=47.0) and J3 (Stepper @ Y=18.3)
    # South wall stays completely solid (zero metal/wires near Pico Wi-Fi antenna)
    base = base - box(wall + 2.0, 12.0, 8.0, cx + inner_w / 2.0 - 1.0, 41.0, 7.5)
    base = base - box(wall + 2.0, 13.0, 16.5, cx + inner_w / 2.0 - 1.0, 12.0, 7.5)

    # ---------------- LID (exported in installed orientation) ----------------
    lip_tol = 0.30
    lip_w = inner_w - 2 * lip_tol
    lip_l = inner_l - 2 * lip_tol
    lip_h = 1.8

    lid_inst = rounded_box(outer_w, outer_l, lid_h, r_out).translate([cx, cy, lip_h])
    lip_o = rounded_box(lip_w, lip_l, lip_h, max(0.8, r_in - lip_tol)).translate([cx, cy, 0.0])
    lip_i = rounded_box(lip_w - 3.0, lip_l - 3.0, lip_h + 0.4, 0.8).translate([cx, cy, -0.2])
    lip_inst = lip_o - lip_i
    for lx, ly in lid_holes:
        lip_inst = lip_inst - cyl(3.7, lip_h + 1.0, lx, ly, -0.2)
    lid_inst = lid_inst + lip_inst
    for lx, ly in lid_holes:
        lid_inst = lid_inst - cyl(1.65, lid_h + lip_h + 1.0, lx, ly, -0.5)
        csink = m3d.Manifold.cylinder(1.5, 1.65, 3.1, 32).translate([lx, ly, lip_h + lid_h - 1.45])
        lid_inst = lid_inst - csink

    # 5.4 mm viewing hole directly over LED1 at (63.5, 31.5)
    led_x, led_y = 63.5, 31.5
    lid_inst = lid_inst - cyl(2.7, lid_h + lip_h + 2.0, led_x, led_y, -0.5)

    for name, man in [("dial-enclosure-base.stl", base), ("dial-enclosure-lid.stl", lid_inst)]:
        tm = to_trimesh(man)
        out_path = os.path.join(OUT_DIR, name)
        tm.export(out_path)
        ext = tm.extents
        print(
            f"Exported {name}: {ext[0]:.1f} x {ext[1]:.1f} x {ext[2]:.1f} mm | "
            f"tris={len(tm.faces)} | watertight={tm.is_watertight} | volume={tm.volume/1000:.2f} cm^3"
        )
        assert tm.is_watertight, f"{name} is NOT watertight!"


if __name__ == "__main__":
    build_dial_enclosure()
