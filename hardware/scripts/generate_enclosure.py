#!/usr/bin/env python3
"""
Generate JLC3DP-ready watertight STL files (base + lid) for the Pico Anemometer Dial Node PCB
(48.0 x 68.0 mm, M3 mounting holes at 40.0 x 60.0 mm spacing, GP28 5 mm RGB LED at (43.5, 33.0)).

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
    # PCB coordinate mapping (PCB is 48.0 x 68.0 mm):
    #   PCB X in [0, 48.0], PCB Y in [0, 68.0] (Y=68 is USB top edge, Y=0 is screw terminal bottom edge)
    #   Center of inner box: cx = 24.0, cy = 33.0
    cx, cy = 24.0, 33.0
    wall = 2.2
    floor_h = 2.2
    lid_h = 2.2
    inner_w = 54.0   # X: [-3.0, 51.0] (3 mm clearance on each side of 48 mm PCB)
    inner_l = 82.0   # Y: [-8.0, 74.0] (8 mm at screw terminals, 6 mm at USB end)
    outer_w = inner_w + 2 * wall  # 58.4 mm
    outer_l = inner_l + 2 * wall  # 86.4 mm
    base_h = 25.0                 # Z: [0, 25.0] (total height with lid = 27.2 mm)
    r_out = 3.2
    r_in = 1.6

    # ---------------- BASE ----------------
    outer = rounded_box(outer_w, outer_l, base_h, r_out).translate([cx, cy, 0.0])
    cavity = rounded_box(inner_w, inner_l, base_h, r_in).translate([cx, cy, floor_h])
    base = outer - cavity

    # 4x PCB Mounting Standoffs (exact 40.0 x 60.0 mm pattern matching Dial Node PCB)
    pcb_holes = [(4.0, 4.0), (44.0, 4.0), (4.0, 64.0), (44.0, 64.0)]
    standoff_h = 4.0  # Z = 2.2 .. 6.2 (PCB bottom at Z=6.2, top at Z=7.8)
    for hx, hy in pcb_holes:
        base = base + cyl(3.0, standoff_h, hx, hy, floor_h)
    for hx, hy in pcb_holes:
        # 2.7 mm pilot hole for self-tapping M3 x 6 mm screw
        base = base - cyl(1.35, standoff_h + 1.0, hx, hy, floor_h - 0.2)

    # 4x Corner Lid-Screw Pillars (Hammond-style, outside the 48 x 68 mm PCB footprint)
    lid_holes = [(0.5, -4.5), (47.5, -4.5), (0.5, 70.5), (47.5, 70.5)]
    pillar_h = base_h - floor_h  # flush with top rim Z=25.0
    for lx, ly in lid_holes:
        base = base + cyl(3.2, pillar_h, lx, ly, floor_h)
    for lx, ly in lid_holes:
        # 2.7 mm pilot hole (10 mm deep) for M3 x 8 mm lid screw
        base = base - cyl(1.35, 10.5, lx, ly, base_h - 10.0)

    # Micro-USB Cutout on North wall (Y = 74.0 .. 76.2), centered on Pico USB (X = 21.0, Z = 18.8)
    usb_w, usb_h = 13.0, 8.5
    usb_z0 = 14.5  # Z = 14.5 .. 23.0 (plenty of room for micro-USB plug overmolding)
    base = base - box(usb_w, wall + 2.0, usb_h, 21.0 - usb_w / 2.0, cy + inner_l / 2.0 - 1.0, usb_z0)

    # Dial & optional 5V Wire Exit Slot on South wall (Y = -10.2 .. -8.0), centered at X = 21.0
    wire_w, wire_h = 14.0, 6.5
    wire_z0 = 7.5  # Z = 7.5 .. 14.0 (right in front of J1 & J2 screw terminals)
    base = base - box(wire_w, wall + 2.0, wire_h, 21.0 - wire_w / 2.0, cy - inner_l / 2.0 - wall - 1.0, wire_z0)

    # ---------------- LID ----------------
    # Main lid plate (Z = 0 .. 2.2 when printed flat upside-down on build plate;
    # we orient it flat with outer face at Z=0 and inner lip pointing +Z for support-free printing!)
    lid = rounded_box(outer_w, outer_l, lid_h, r_out).translate([cx, cy, 0.0])

    # Recessed alignment lip (0.30 mm clearance inside cavity, 1.5 mm thick, 1.8 mm tall)
    lip_tol = 0.30
    lip_w = inner_w - 2 * lip_tol
    lip_l = inner_l - 2 * lip_tol
    lip_h = 1.8
    lip_outer = rounded_box(lip_w, lip_l, lip_h, max(0.8, r_in - lip_tol)).translate([cx, cy, lid_h])
    lip_inner = rounded_box(lip_w - 3.0, lip_l - 3.0, lip_h + 0.4, 0.8).translate([cx, cy, lid_h - 0.1])
    lip = lip_outer - lip_inner
    # Trim lip around the 4 corner screw pillars so it doesn't collide with them
    for lx, ly in lid_holes:
        lip = lip - cyl(3.7, lip_h + 1.0, lx, ly, lid_h - 0.2)
    lid = lid + lip

    # 4x M3 clearance holes (3.3 mm dia) + countersink recess on outer lid face (Z=0)
    for lx, ly in lid_holes:
        lid = lid - cyl(1.65, lid_h + 1.0, lx, ly, -0.5)
        # Shallow flat counterbore for M3 pan/socket head or countersink cone
        cone = m3d.Manifold.cylinder(1.5, 3.1, 1.65, 32).translate([lx, ly, -0.05])
        lid = lid - cone

    # 5.4 mm Status LED viewing hole directly over LED1 (PCB (43.5, 33.0))
    # Note: because lid is printed outer-face-down (flipped around X axis when installed),
    # mirror Y around cy? Wait: let's keep lid in INSTALLED orientation (inner lip pointing -Z,
    # outer top face at +Z) so X and Y match the base 1:1 with zero mirror confusion!
    # Let's rebuild lid in installed orientation: top plate Z=[0, lid_h], lip Z=[-lip_h, 0] -> shift by +lip_h!
    lid_inst = rounded_box(outer_w, outer_l, lid_h, r_out).translate([cx, cy, lip_h])
    lip_o = rounded_box(lip_w, lip_l, lip_h, max(0.8, r_in - lip_tol)).translate([cx, cy, 0.0])
    lip_i = rounded_box(lip_w - 3.0, lip_l - 3.0, lip_h + 0.4, 0.8).translate([cx, cy, -0.2])
    lip_inst = lip_o - lip_i
    for lx, ly in lid_holes:
        lip_inst = lip_inst - cyl(3.7, lip_h + 1.0, lx, ly, -0.2)
    lid_inst = lid_inst + lip_inst
    for lx, ly in lid_holes:
        lid_inst = lid_inst - cyl(1.65, lid_h + lip_h + 1.0, lx, ly, -0.5)
        # Countersink on top outer face (Z = lip_h + lid_h)
        csink = m3d.Manifold.cylinder(1.5, 1.65, 3.1, 32).translate([lx, ly, lip_h + lid_h - 1.45])
        lid_inst = lid_inst - csink

    # 5.4 mm viewing hole directly over LED1 at (43.5, 33.0)
    led_x, led_y = 43.5, 33.0
    lid_inst = lid_inst - cyl(2.7, lid_h + lip_h + 2.0, led_x, led_y, -0.5)

    # Export both STLs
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
