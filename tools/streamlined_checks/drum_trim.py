"""Which waist leans bring the torso, its back panel or the waist frame onto the cable drum, and how much the trim takes off.

    uv run -q --no-project --python 3.12 --with "cad[build123d,mujoco]==0.11.25" python tools/streamlined_checks/drum_trim.py

Builds the parts untrimmed (DRUM_TRIM=0), then at every waist pitch and roll of LIMITS in 5 degree steps measures each part against
the drum's room (the drum's outside and top grown by DRUM_CLEAR, streamlined.drum_room). Prints the poses that cut, as DRUM_TRIM wants
them, and per part the volume and the height the trim takes off its lower edge. Yaw does not matter: the drum is round about its axis.
"""
import os
import sys
from pathlib import Path

os.environ["DRUM_TRIM"] = "0"
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "cad/templates"), str(HERE.parents[1] / "cad/modules")]
import streamlined as S  # noqa: E402

PARTS = ("torso", "torso_back", "waist_frame", "waist_ring_b")


def main():
    P = {p.label: p for p in S.build().parts if p.label in PARTS}
    (p0, p1), (q0, q1) = S.LIMITS["waist_pitch"], S.LIMITS["waist_roll"]
    hits, cut = [], {n: None for n in PARTS}
    for p in range(p0, p1 + 1, 5):
        for q in range(q0, q1 + 1, 5):
            room = S.drum_room(p, q)
            rb = room.bounding_box()
            for n, part in P.items():
                if part.bounding_box().min.Z > rb.max.Z:
                    continue
                k = part & room
                v = sum(s.volume for s in k.solids()) if k is not None else 0.0
                if v > 1e-3:
                    hits.append((p, q))
                    cut[n] = k if cut[n] is None else cut[n] + k
    hits = sorted(set(hits))
    print("DRUM_TRIM =", hits)
    for n, k in cut.items():
        if k is None:
            print(f"{n:13} no cut")
            continue
        b, z0 = k.bounding_box(), P[n].bounding_box().min.Z
        print(f"{n:13} cut {sum(s.volume for s in k.solids()):7.0f} mm3, from its lowest point z {z0:.1f} up to z {b.max.Z:.1f} "
              f"({b.max.Z - z0:.1f} mm), x {b.min.X:.1f}..{b.max.X:.1f}, y {b.min.Y:.1f}..{b.max.Y:.1f}")


if __name__ == "__main__":
    main()
