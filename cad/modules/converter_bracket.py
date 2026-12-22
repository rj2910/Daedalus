"""Converter bracket for the streamlined humanoid: a printed shelf inside the front of the chest. It carries a short
piece of DIN rail, and the Mean Well DDR-15L-12 (the motor relay's coil supply) lies on it. The DDR-15L-5, if the USB
hubs ever need it, is the same size.

Frame and units as cad/templates/streamlined.py: +x forward, +y left, +z up, mm, the robot standing.

Why lying down: the DDR-15's screw terminals sit at its two short ends, output (pins 1, 2) at one end and input
(pins 3, 4) at the other, and the wires go in along its 90 mm length. Standing upright in the corner left no room for
wires under the chest's top plate. Lying with its length across the chest, its leads run out to the sides, where the
front of the chest is empty.

Parts (labels):
  converter_bracket  printed, PA12-CF like the torso: a shelf against the front wall, a flange below it that two
                     M3 screws hold to the wall, two ribs, and a lip at the back so that neither the rail nor the
                     converter can slide off
  converter_rail     18 mm cut from a 35 x 7.5 mm steel DIN rail (TS35/7.5), drilled for two M3 screws
  converter_12v      Mean Well DDR-15L-12, 17.5 x 90 x 54.5 mm, as a plain box (the real one is smaller at the front)
  converter_leads    room for its wires at both ends, kept free; not a part

Hardware: 2 x M3 x 12 button head screws through the front wall into nuts held in the flange; 2 x M3 x 8 button
head screws through the rail into nuts held in the shelf; 4 x M3 hex nuts.
The torso needs two 3.2 mm holes through its front wall, at HOLES: torso_part() in streamlined.py cuts them, and build() there
adds the bracket, rail and converter to the robot.

    cad run cad/modules/converter_bracket.py                    # bracket, rail and converter (document id printed)
    cad run cad/modules/converter_bracket.py --print            # the bracket alone, for its print files
    cad model export <id> converter_bracket.step
    cad run cad/modules/converter_bracket.py --check            # clashes with the robot, and the way in
"""
import sys
from pathlib import Path

import build123d as bd
from cad import model

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "templates"))
import streamlined as S  # noqa: E402

_box, _cyl, _tag = S._box, S._cyl, S._tag

X_WALL = S.TORSO_CHEST[0] / 2 - S.WALL     # inner face of the chest's front wall (71)
Z_SHELF = 1044.0                           # top of the shelf: the rail sits on it. Higher, and the converter's top
                                           # catches the back panel's screw strip (z 1105) on the way in
T_SHELF, T_FLANGE = 5.0, 6.0
Y_HALF = 20.0                              # the bracket is 40 mm wide, across the chest
Y_MID = 24.0                               # its middle, left of the chest's: clear of the computer (y < 3, top 1042.3)
Z_FLANGE = 1020.0                          # bottom of the flange
Z_LOFT = S.Z_SHOULDER - S.R("shoulder_pitch") - 12   # below this the chest narrows to the waist: the wall moves in 0.2 mm
RAIL_L, RAIL_H, RAIL_W = 18.0, 7.5, 35.0
X_RAIL = X_WALL - RAIL_L                   # the rail runs from the lip to the wall
CONV = (17.5, 90.0, 54.5)                  # along the rail, across it, out from it
CONV_BACK = 58.4 - 54.5                    # its back sits this far above the rail's base
GAP = 0.5                                  # between the converter and the wall
HOLES = [(X_WALL + S.WALL / 2, y, 1029.0) for y in (Y_MID + 10, Y_MID - 10)]     # through the front wall, on the flange's middle
RAIL_HOLES = [(X_RAIL + 7.0, Y_MID + d) for d in (7.0, -7.0)]
M3, NUT_AF, NUT_T = 3.2, 5.7, 2.6           # clearance hole, nut pocket across flats and depth


Y = (0, Y_MID, 0)


def _hex(at, axis, depth):
    """Pocket for an M3 nut: its across-flats is NUT_AF, `depth` deep from `at` along `axis` ('+x', '-z', ...)."""
    sign, ax = (1 if axis[0] == "+" else -1), axis[1]
    normal = {"x": (sign, 0, 0), "z": (0, 0, sign)}[ax]
    plane = bd.Plane(origin=at, z_dir=normal)
    return bd.extrude(plane * bd.RegularPolygon(NUT_AF / 2, 6, major_radius=False), amount=depth)


def bracket():
    x0 = X_RAIL - 2.5                                                   # back face of the lip
    b = _box(x0, X_WALL, -Y_HALF, Y_HALF, Z_SHELF - T_SHELF, Z_SHELF)  # shelf
    b += _box(X_WALL - T_FLANGE, X_WALL, -Y_HALF, Y_HALF, Z_FLANGE, Z_SHELF)        # flange on the wall
    b += _box(x0, X_RAIL - 0.2, -Y_HALF, Y_HALF, Z_SHELF, Z_SHELF + 18)              # lip: stops rail and converter
    xf, zs = X_WALL - T_FLANGE, Z_SHELF - T_SHELF
    for s in (1, -1):                                                   # two ribs under the shelf, at its edges
        tri = bd.Polyline((x0 + 4, zs), (xf, zs), (xf, Z_FLANGE + 4), close=True)
        rib = bd.extrude(bd.Plane.XZ * bd.make_face(tri), amount=4)  # Plane.XZ extrudes toward -y
        b += rib.translate((0, Y_HALF if s > 0 else 4 - Y_HALF, 0))
    b -= _box(X_WALL - 0.4, X_WALL + 1, -Y_HALF - 1, Y_HALF + 1, Z_FLANGE - 1, Z_LOFT)       # relief where the wall slopes in
    b = b.translate(Y)                                                  # drawn on the chest's middle, then moved left
    for x, y, z in HOLES:                                               # wall screws: hole and nut pocket on the inner face
        b -= _cyl(M3 / 2, 2 * T_FLANGE + 2, (X_WALL, y, z), "x")
        b -= _hex((xf, y, z), "+x", NUT_T)
    for x, y in RAIL_HOLES:                                             # rail screws: hole and nut pocket from below
        b -= _cyl(M3 / 2, 2 * T_SHELF + 2, (x, y, Z_SHELF), "z")
        b -= _hex((x, y, zs), "+z", NUT_T)
    assert max(px for px, _ in RAIL_HOLES) + NUT_AF / 3 ** .5 < xf, "rail nut pocket runs into the flange"
    return _tag(b, "converter_bracket", S.H.C_LINK)


def rail():
    """TS35/7.5 hat section, 1 mm steel, cut to RAIL_L and drilled."""
    x0, x1, z = X_RAIL, X_WALL, Z_SHELF
    r = _box(x0, x1, -12.5, 12.5, z, z + 1)
    for s in (1, -1):
        r += _box(x0, x1, *sorted((s * 11.5, s * 12.5)), z, z + RAIL_H)
        r += _box(x0, x1, *sorted((s * 12.5, s * RAIL_W / 2)), z + RAIL_H - 1, z + RAIL_H)
    r = r.translate(Y)
    for x, y in RAIL_HOLES:
        r -= _cyl(M3 / 2, 4, (x, y, z), "z")
    return _tag(r, "converter_rail", "#9AA3AB")


def converter():
    x1 = X_WALL - GAP
    c = _box(x1 - CONV[0], x1, -CONV[1] / 2, CONV[1] / 2, Z_SHELF + CONV_BACK, Z_SHELF + CONV_BACK + CONV[2])
    c -= _box(x1 - CONV[0] - 1, x1 + 1, -RAIL_W / 2 - 0.3, RAIL_W / 2 + 0.3, Z_SHELF, Z_SHELF + RAIL_H + 0.3)     # the clip's recess round the rail
    return _tag(c.translate(Y), "converter_12v", "#3A4A57")


def leads():
    """Room for the wires: 15 mm beyond each end, the converter's own depth, kept free."""
    x1 = X_WALL - GAP
    return [_box(x1 - CONV[0], x1, *sorted((s * CONV[1] / 2, s * (CONV[1] / 2 + 15))), Z_SHELF + 8, Z_SHELF + CONV_BACK + CONV[2] - 4).translate(Y)
            for s in (1, -1)]


@model
def converter_bracket():
    parts = [bracket(), rail(), converter()]
    for p in parts:
        print(f"{p.label}: {p.volume / 1000:.1f} cm3", f"(about {p.volume / 1000 * S.H.PRINT_G_PER_CM3:.0f} g printed)" if p.label == "converter_bracket" else "")
    return bd.Compound(children=parts, label="converter_bracket_assembly")


@model
def converter_bracket_print():
    """The bracket alone, for the print files."""
    return bracket()


MINE = ("converter_bracket", "converter_rail", "converter_12v")


def check():
    """Clashes with the built robot, then the way in through the open back before the neck servo is fitted."""
    rig = S.build()
    mine = [bracket(), rail(), converter()]
    keep = leads()
    near = [p for p in rig.parts if p.label not in MINE and p.bounding_box().max.X > 40 and p.bounding_box().min.Z < 1130 and p.bounding_box().max.Z > 1010]
    bad = 0
    for a in mine + keep:
        for p in near:
            v = (a & p).volume
            if v > 0.5:
                bad += 1
                print(f"CLASH {getattr(a, 'label', '') or 'leads'} x {p.label}: {v:.1f} mm3")
    print("clashes with the robot:", bad or "none", f"({len(near)} parts near the front checked)")
    torso = next(p for p in rig.parts if p.label == "torso")
    one = mine[0] + mine[1] + mine[2]
    worst, at = 0.0, 0.0
    for d in range(0, 165, 5):                                            # slide it out backwards through the window
        v = (one.translate((-d, 0, 0)) & torso).volume
        if v > worst:
            worst, at = v, d
    print(f"way in along x from behind: largest overlap with the torso {worst:.1f} mm3 at {at} mm")
    bb = one.bounding_box()
    print(f"assembly box: x {bb.min.X:.1f}..{bb.max.X:.1f}, y {bb.min.Y:.1f}..{bb.max.Y:.1f}, z {bb.min.Z:.1f}..{bb.max.Z:.1f}")
    print("room above the converter to the top plate:", f"{S.Z_TORSO1 - S.WALL - (Z_SHELF + CONV_BACK + CONV[2]):.1f} mm")


if __name__ == "__main__":
    if "--check" in sys.argv:
        check()
    elif "--print" in sys.argv:
        converter_bracket_print()
    else:
        converter_bracket()
