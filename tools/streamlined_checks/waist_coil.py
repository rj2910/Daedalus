# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Do the cables crossing the waist's turning joint fit a coil round the waist motor? (The owner's check, 23 Dec 2026.)

    uv run tools/streamlined_checks/waist_coil.py

The cables are the ones cad/templates/streamlined_cables.py routes across waist_yaw. The room is measured in the CAD with the power
board placed:
  - between the pelvis's top (z 753) and the waist bracket's underside (z 807.5);
  - from the waist motor's cup (radius 44, plus 2 mm clear) out to the pelvis's sides (|y| 64.5).
Nothing else is in that band.

Two ways a cable can follow a turning joint in a ring of room:
  - clock spring: the wires lie side by side as a flat band, in as many layers as the band's height needs. They wind tighter on the
    hub or looser against the outer wall. The turns it gives is the most the hub and the wall can differ by for one length of loop.
  - rolling loop: the band runs round the hub, makes a U-turn and runs back round the outer wall. The U-turn needs the radial gap
    to be 2 x the bending radius (10 x the thickest wire, streamlined_cables.BEND_X_OD).
Prints both, for the central power board (owner, 23 Dec) and for the fallback, a leg power board in the pelvis.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad" / "templates"))
import streamlined_cables as C  # noqa: E402

R_HUB, R_WALL = 44.0 + 2.0, 64.5       # mm: the waist motor's cup + 2 mm clear; the pelvis's sides
Z_BAND = (753.0, 807.5)                # mm: the pelvis's top, the waist bracket's underside
CLEAR = 2.5                            # mm kept free at the band's top and bottom
NEED = 300.0                           # deg: the waist turns ±150


def n_hub(L, r, t):
    return (-2 * r + math.sqrt(4 * r * r + 4 * t * L / math.pi)) / (2 * t)


def n_wall(L, r, t):
    d = 4 * r * r - 4 * t * L / math.pi
    return None if d < 0 else (2 * r - math.sqrt(d)) / (2 * t)


def spring(r1, r2, t):
    """Most degrees a clock spring of band thickness t gives between radius r1 and r2, and its loop length."""
    best, L = (0.0, 0.0), 10.0
    while True:
        nw, nh = n_wall(L, r2, t), n_hub(L, r1, t)
        if nw is None or nh * t > r2 - r1:
            return best
        best = max(best, ((nh - nw) * 360, L))
        L += 5.0


def wall_for(r1, t, deg):
    r2 = r1 + t
    while spring(r1, r2, t)[0] < deg:
        r2 += 1.0
    return r2, spring(r1, r2, t)[1]


def layers(ods, height):
    """Rows of wires the band needs, each row no taller than the band; the band's thickness is the rows' thickest wires."""
    rows, w, out = [], 0.0, []
    for d in sorted(ods, reverse=True):
        if w + d > height and out:
            rows.append(out)
            out, w = [], 0.0
        out.append(d)
        w += d
    rows.append(out)
    return len(rows), sum(max(r) for r in rows)


def report(name, ods):
    h = Z_BAND[1] - Z_BAND[0] - 2 * CLEAR
    n, t = layers(ods, h)
    deg, L = spring(R_HUB, R_WALL, t)
    r2, L2 = wall_for(R_HUB, t, NEED)
    bend = C.BEND_X_OD * max(ods)
    print(f"{name}: {len(ods)} wires, {sum(ods):.1f} mm side by side, {n} layer(s), band {t:.1f} mm thick")
    print(f"  clock spring in r {R_HUB:g}-{R_WALL:g}: {deg:.0f} deg of turn (loop {L:.0f} mm); for {NEED:g} deg the wall must be at r {r2:.0f} mm, loop {L2:.0f} mm")
    print(f"  rolling loop: needs {2 * bend:.0f} mm between hub and wall (bending radius {bend:.0f}); the room has {R_WALL - R_HUB:.1f}")
    print(f"  bending round the hub: radius {R_HUB:g} for {C.BEND_X_OD:g} x {max(ods):g} = {bend:.0f} mm: {'ok' if R_HUB >= bend else 'too tight'}")


def main():
    segs = C.segments()
    across = [s for s in segs if any(x["joint"] == "waist_yaw" for x in s["crossings"])]
    ods = [od for s in across for od in C.conductors(s)]
    print(f"Room before the drum: z {Z_BAND[0]:g}-{Z_BAND[1]:g} ({Z_BAND[1] - Z_BAND[0]:g} mm), r {R_HUB:g}-{R_WALL:g} mm. Needed: {NEED:g} deg.\n")
    # 23 Dec, first check: the central board, 14 cables across. Kept for the record (the owner's choice that failed).
    central = [C.WIRE[w][0] for w in ["12 AWG"] * 14 + ["14 AWG"] * 4 + ["16 AWG"] * 2] + [C.WIRE["CAN pair"][0]] * 3
    report("Central power board (first plan, 23 Dec): 14 cables, 25 wires", central + [C.WIRE["12 AWG"][0]] * 2)
    # As built now (owner, 23 Dec, revised): the leg board in the pelvis; what crosses is read from the routes.
    report(f"\nLeg power board in the pelvis (owner, revised 23 Dec): {len(across)} cables", ods)
    n, t = layers(ods, 60.0)
    deg, L = spring(C.DRUM_R_IN, 79.0, t)
    print(f"\nThe drum as drawn (streamlined.py DRUM_*): hub r {C.DRUM_R_IN:g}, wall r 79, band {sum(ods):.1f} mm tall in {n} layer, "
          f"{deg:.0f} deg of turn at most (loop {L:.0f} mm); the routes use a {C.DRUM_LOOP:g} mm loop: "
          f"{(n_hub(C.DRUM_LOOP, C.DRUM_R_IN, t) - n_wall(C.DRUM_LOOP, 79.0, t)) * 360:.0f} deg, needed {NEED:g}")


if __name__ == "__main__":
    main()
