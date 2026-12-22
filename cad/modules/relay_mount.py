"""Motor relay mount for the streamlined humanoid: a printed hanger under the chest's top plate that holds the TE Kilovac
LEV100A4ANG contactor lying across the chest, behind the converter bracket and in front of the neck servo.

Frame and units as cad/templates/streamlined.py: +x forward, +y left, +z up, mm, the robot standing.

The free room there is a box x 10..50.3, y -36..36, z 1054..1102 (checked against every part of the robot and the converter
bracket); above it the chest is empty up to the top plate (z 1126). The contactor lies with its axis along y: its bottom
plate against the hanger's end wall on the right (y -36), its two M5 power studs on the left. The shoulder pitch motors
start just past both ends (|y| > 37.5), so the cable lugs on the studs must turn up, into the room under the top plate.

Parts (labels):
  relay_mount   printed, PA12-CF like the torso: a top plate screwed up under the chest's top plate, an end wall down from
                it that the contactor's bottom plate is screwed to, and a cradle under the contactor's body that keeps it
                from sagging. Ribs join the end wall to the top plate.
  contactor     TE Kilovac LEV100A4ANG, 0.19 kg: body about 39.5 mm across and 58 mm long, bottom plate and studs included.
                Drawn as a plain cylinder on a 3 mm plate, with two M5 studs
  relay_lugs    room for the two cable lugs, turned up from the studs, kept free; not a part

Not confirmed from TE's drawing (the data sheet could not be read when this was drawn): the bottom plate's shape and the
spacing of its two M4 holes, and the studs' spacing. The end wall's M4 holes are slots, HOLE_DZ +/- SLOT mm from the
axis, so that a spacing between 2 * (HOLE_DZ - SLOT) and 2 * (HOLE_DZ + SLOT) fits. Check the part before printing.

Hardware: 3 x M3 x 10 button head screws down through the chest's top plate into nuts held in the top plate of the mount;
2 x M4 x 8 countersunk screws through the end wall into the contactor's bottom plate (put in on the bench, from the
right: the wall's outer face is flush at y -36); 3 x M3 hex nuts.
The torso needs three 3.2 mm holes through its top plate, at ROOF_HOLES (in torso_part()).

    cad run cad/modules/relay_mount.py                    # mount and contactor (document id printed)
    cad run cad/modules/relay_mount.py --print            # the mount alone, for its print files
    cad model export <id> relay_mount.step
    cad run cad/modules/relay_mount.py --check            # clashes with the robot, and the way in
"""
import sys
from pathlib import Path

import build123d as bd
from cad import model

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "templates"))
import streamlined as S  # noqa: E402

_box, _cyl, _tag = S._box, S._cyl, S._tag

BOX = (10.0, 50.3, -36.0, 36.0, 1054.0, 1102.0)   # the free room the contactor must stay in
X_AX, Z_AX = 30.15, 1078.0                         # contactor axis, along y, in the middle of that room
R_BODY, L_ALL, T_PLATE = 39.5 / 2, 58.0, 3.0       # contactor body radius, length with its bottom plate, plate thickness
PLATE_X, PLATE_Z = 39.5, 38.0                      # its bottom plate, as drawn (not confirmed)
STUD_R, STUD_L, STUD_DX = 2.5, 8.0, 9.0            # M5 studs, length out of the body, half spacing (along x)
Z_ROOF = S.Z_TORSO1 - S.WALL                       # underside of the chest's top plate (1126)
Y_OUT, T_WALL = BOX[2], 5.0                        # end wall: outer face on the room's right edge
Y_PLATE = Y_OUT + T_WALL                           # the contactor's bottom plate sits against the wall here
Y_END = Y_PLATE + L_ALL                            # the contactor's stud face
T_TOP = 6.0                                        # top plate of the mount
Y_TOP = 18.0                                       # top plate and cradle end here: the lugs turn up beyond
X0, X1 = BOX[0] + 1.0, BOX[1] - 1.0                # the mount stays 1 mm inside the room's x limits
HOLE_DZ, SLOT = 15.0, 2.5                          # M4 holes in the end wall: z = Z_AX +/- HOLE_DZ, slotted +/- SLOT
ROOF_HOLES = [(20.0, -26.0), (40.0, -26.0), (30.0, 10.0)]   # M3 up through the chest's top plate; > 31 mm from the neck axis
M3, NUT_AF, NUT_T = 3.2, 5.7, 2.6
M4, CSK_D = 4.4, 8.4                               # M4 clearance and countersink (ISO 10642 head 8 mm)
GAP = 0.3                                          # cradle to body
DROP = 24.0                                        # way in: lowered this far, its top passes under the back panel's upper screw strip (z 1105)


def _hex(at, depth):
    """Pocket for an M3 nut, from `at` upwards."""
    return bd.extrude(bd.Plane(origin=at, z_dir=(0, 0, 1)) * bd.RegularPolygon(NUT_AF / 2, 6, major_radius=False), amount=depth)


def mount():
    zb = BOX[4] + 0.5
    m = _box(X0, X1, Y_OUT, Y_PLATE, zb, Z_ROOF)                                         # end wall
    m += _box(X0 + 1, X1 - 1, Y_OUT, Y_TOP, Z_ROOF - T_TOP, Z_ROOF)                    # top plate under the chest's top plate
    cradle = _box(X0 + 3, X1 - 3, Y_PLATE + T_PLATE + 0.5, Y_TOP, zb, Z_AX - PLATE_Z / 2 - 0.5)   # cradle under the body: lower than the plate, which slides in over it
    m += cradle - _cyl(R_BODY + GAP, 200, (X_AX, 0, Z_AX), "y")
    m += _box(X0 + 3, X1 - 3, Y_PLATE - 0.01, Y_PLATE + T_PLATE + 0.5, zb, Z_AX - R_BODY - GAP)       # foot joining the cradle to the wall, under the plate and body
    for x in (X0 + 1, X1 - 4):                                                          # ribs: end wall to top plate, above the body
        face = bd.make_face(bd.Polyline((Y_PLATE - 0.01, Z_ROOF - T_TOP + 0.01), (Y_PLATE + 22, Z_ROOF - T_TOP + 0.01), (Y_PLATE - 0.01, Z_AX + R_BODY + 3), close=True))
        m += bd.extrude(bd.Plane(origin=(x, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * face, amount=3)
    for s in (1, -1):                                                                   # M4 slots for the contactor's plate, countersunk outside
        z = Z_AX + s * HOLE_DZ
        for d, r in ((M4, 2 * T_WALL + 2), (CSK_D, 2.6)):
            slot = _box(X_AX - d / 2, X_AX + d / 2, Y_OUT - 1, Y_OUT + r / 2, z - SLOT, z + SLOT)
            slot += _cyl(d / 2, r, (X_AX, Y_OUT, z - SLOT), "y") + _cyl(d / 2, r, (X_AX, Y_OUT, z + SLOT), "y")
            m -= slot
    for x, y in ROOF_HOLES:                                                             # M3 up through the roof: hole, nut pocket from below
        m -= _cyl(M3 / 2, 2 * T_TOP + 2, (x, y, Z_ROOF), "z")
        m -= _hex((x, y, Z_ROOF - T_TOP - 0.01), NUT_T + 0.01)
    return _tag(m, "relay_mount", S.H.C_LINK)


def contactor():
    c = _box(X_AX - PLATE_X / 2, X_AX + PLATE_X / 2, Y_PLATE, Y_PLATE + T_PLATE, Z_AX - PLATE_Z / 2, Z_AX + PLATE_Z / 2)
    c += _cyl(R_BODY, L_ALL - T_PLATE, (X_AX, Y_PLATE + T_PLATE + (L_ALL - T_PLATE) / 2, Z_AX), "y")
    for s in (1, -1):
        c += _cyl(STUD_R, STUD_L + 0.5, (X_AX + s * STUD_DX, Y_END + (STUD_L - 0.5) / 2, Z_AX), "y")
    return _tag(c, "contactor", "#C8CCD0")


def lugs():
    """Room for the cable lugs on the studs, turned up: 10 mm wide, from the stud's axis up to 27 mm above the body, short of the chest's top plate."""
    return [_box(X_AX + s * STUD_DX - 5, X_AX + s * STUD_DX + 5, Y_END + 0.5, Y_END + STUD_L - 0.5, Z_AX - 5, Z_AX + R_BODY + 27) for s in (1, -1)]


@model
def relay_mount():
    parts = [mount(), contactor()]
    for p in parts:
        print(f"{p.label}: {p.volume / 1000:.1f} cm3", f"(about {p.volume / 1000 * S.H.PRINT_G_PER_CM3:.0f} g printed)" if p.label == "relay_mount" else "")
    return bd.Compound(children=parts, label="relay_mount_assembly")


@model
def relay_mount_print():
    """The mount alone, for the print files."""
    return mount()


MINE = ("relay_mount", "contactor")


def check():
    """Clashes with the built robot, the room the contactor must stay in, and the way in through the open back."""
    rig = S.build()
    mine, keep = [mount(), contactor()], lugs()
    near = [p for p in rig.parts if p.label not in MINE and p.bounding_box().max.X > 0 and p.bounding_box().min.Z < 1140 and p.bounding_box().max.Z > 1040]
    bad = 0
    for a in mine + keep:
        for p in near:
            v = (a & p).volume
            if v > 0.5:
                bad += 1
                print(f"CLASH {getattr(a, 'label', '') or 'lugs'} x {p.label}: {v:.1f} mm3")
    print("clashes with the robot:", bad or "none", f"({len(near)} parts near checked)")
    bb = mine[1].bounding_box()
    inside = BOX[0] <= bb.min.X and bb.max.X <= BOX[1] and BOX[2] <= bb.min.Y and bb.max.Y <= BOX[3] and BOX[4] <= bb.min.Z and bb.max.Z <= BOX[5]
    print(f"contactor box: x {bb.min.X:.1f}..{bb.max.X:.1f}, y {bb.min.Y:.1f}..{bb.max.Y:.1f}, z {bb.min.Z:.1f}..{bb.max.Z:.1f}:", "inside the free room" if inside else "OUTSIDE the free room")
    bb = mine[0].bounding_box()
    print(f"mount box: x {bb.min.X:.1f}..{bb.max.X:.1f}, y {bb.min.Y:.1f}..{bb.max.Y:.1f}, z {bb.min.Z:.1f}..{bb.max.Z:.1f}")
    torso = next(p for p in rig.parts if p.label == "torso")
    one = mine[0] + mine[1]
    worst, at = 0.0, ""
    for dz, dx in [(-d, 0) for d in range(0, 25, 4)] + [(-DROP, -d) for d in range(0, 205, 5)]:   # down, under the back panel's screw strip, then out backwards
        v = (one.translate((dx, 0, dz)) & torso).volume
        if v > worst:
            worst, at = v, f"down {-dz}, back {-dx}"
    print(f"way in: largest overlap with the torso {worst:.1f} mm3", f"at {at} mm" if at else "")


if __name__ == "__main__":
    if "--check" in sys.argv:
        check()
    elif "--print" in sys.argv:
        relay_mount_print()
    else:
        relay_mount()
