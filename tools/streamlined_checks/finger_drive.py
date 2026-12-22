"""Finger drive of the streamlined humanoid's hand: what a cable drive from the palm's STS3032 servos gives at the fingertip.

    python3 tools/streamlined_checks/finger_drive.py

Proposal (handoff/streamlined/CAD_OPEN_ITEMS.md, item 3): each servo turns a spool on its 25-tooth spline; a closed
cable loop (flexor and extensor, no return spring) runs over two redirect idlers to a pulley on the proximal phalanx at the
MCP. PIP and DIP follow through fixed cross cables at 1.0 and 0.75 (humanoid.py FINGER_RATIO, the model's `mimic`).
Fingertip force here is the force along the tip's path that the servo holds, from virtual work with the coupled joints.
Plain Python, no dependencies; finger sizes from cad/templates/humanoid.py.
"""

import math

STS3032 = dict(rated=0.147, peak=0.441, rpm=111.0)       # N.m at 6 V, actuators/catalog.json
SPOOL_R, MCP_R = 3.0, 6.5                                # mm: spool drum on the spline (streamlined.py SPOOL_R); MCP pulley inside the 16 mm thick finger
EFF = 0.85                                               # two redirect idlers and the MCP pulley, cable on small bearings
CABLE_BREAK_N = 400.0                                    # 0.8 mm braided UHMWPE (Dyneema) line, a common rating; check the reel
FINGERS = {"index": (38.0, 23.0, 18.0), "middle": (41.0, 26.0, 19.0), "ring": (38.0, 24.0, 18.0), "little": (30.0, 19.0, 16.0)}
BUILT = (25.0, 30.0, 20.0)                               # deg from straight in the built pose (humanoid.py FINGER_BUILT)
RATIO = (1.0, 1.0, 0.75)
MCP_RANGE = (-35.0, 60.0)                                # from the built pose (humanoid.py FINGER_LIMITS)
THUMB = ((34.0, 27.0), (20.0, 15.0), (1.0, 1.0))         # MCP -> tip lengths, built angles, ratios (humanoid.py THUMB)


def lever(lengths, built, ratio, t):
    """|d tip / d theta| in mm per rad, theta the driven MCP angle from the built pose."""
    x = y = 0.0
    dx = dy = 0.0
    cum = dcum = 0.0
    for L, b, r in zip(lengths, built, ratio):
        cum += math.radians(b + r * t)
        dcum += r
        x += L * math.sin(cum)
        y -= L * math.cos(cum)
        dx += L * math.cos(cum) * dcum
        dy += L * math.sin(cum) * dcum
    return math.hypot(dx, dy)


def main():
    k = MCP_R / SPOOL_R
    print(f"Reduction {k:.2f} (spool r {SPOOL_R} mm, MCP pulley r {MCP_R} mm), efficiency {EFF}")
    print(f"Servo travel for the MCP range {MCP_RANGE[1] - MCP_RANGE[0]:.0f} deg: {(MCP_RANGE[1] - MCP_RANGE[0]) * k:.0f} deg; "
          f"full close in {(MCP_RANGE[1] - MCP_RANGE[0]) * k / (STS3032['rpm'] * 6):.2f} s at no load")
    print(f"Cable tension at servo peak: {STS3032['peak'] / (SPOOL_R / 1000):.0f} N; breaking {CABLE_BREAK_N:.0f} N, "
          f"{CABLE_BREAK_N / (STS3032['peak'] / (SPOOL_R / 1000)):.1f}x")
    print("\n| Finger | Lever open / built / closed, mm | Tip force rated, N (open / built / closed) | Tip force peak, N |")
    print("|---|---|---|---|")
    rows = [(f, L, BUILT, RATIO) for f, L in FINGERS.items()] + [("thumb", THUMB[0], THUMB[1], THUMB[2])]
    for f, L, b, r in rows:
        lv = [lever(L, b, r, t) for t in (MCP_RANGE[0], 0.0, MCP_RANGE[1] if f != "thumb" else 50.0)]
        tau = {n: STS3032[n] * k * EFF * 1000 for n in ("rated", "peak")}            # N.mm at the MCP
        cols = [" / ".join(f"{v:.0f}" for v in lv)] + [" / ".join(f"{tau[n] / v:.1f}" for v in lv) for n in ("rated", "peak")]
        print("| " + " | ".join([f] + cols) + " |")
    # 1 kg in a hook grip (a bag handle across the middle phalanges): each of four fingers holds a quarter, about 25 mm
    # from its MCP once curled round the handle.
    hook = 9.81 / 4 * 25.0 / 1000
    print(f"\nHook grip, 1 kg on four fingers: {hook:.3f} N.m per MCP against {STS3032['rated'] * k * EFF:.3f} rated "
          f"({STS3032['rated'] * k * EFF / hook:.1f}x)")
    # Pinch: thumb against index, friction 0.5 on both faces, so the weight held is 2 x 0.5 x the thumb's tip force.
    for n in ("rated", "peak"):
        ft = STS3032[n] * k * EFF * 1000 / lever(*THUMB, 0.0)
        print(f"Pinch at {n}: thumb tip {ft:.1f} N holds {2 * 0.5 * ft / 9.81:.2f} kg")


if __name__ == "__main__":
    main()
