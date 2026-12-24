"""Test pieces for the parts that came loose to make the robot buildable (Dec 2026): bearing straps, waist motor b's ring, crosses, forearm
end, split palm, torso with its back panel OFF. Loose parts are joined at their screws only (a disc 1.5 head radii wide), never face to face.
Pins and shafts are steel and checked by hand at the bottom.   Then: CASES=out_straps python3 tools/streamlined_checks/fe.py"""
import json, math, os, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "cad/templates"), str(HERE)]
OUT = str(HERE / "out_straps") + "/"
os.makedirs(OUT, exist_ok=True)
import build123d as bd
import streamlined as S
import plain  # noqa: F401  (PLAIN=1 leaves the screw holes out)
from armpart import B, C, G, T, loads, parts, ring
from mountparts import block

TILT = S.ARM_TILT
WIDE = {2.5: 3.4, 3: 4.1, 4: 5.2, 5: 6.4}


def disc(p, ax, r, a, b):
    """Cylinder along axis ax from a to b (absolute), through point p."""
    c = list(p); c["xyz".index(ax)] = (a + b) / 2
    return C(r, abs(b - a), c, ax)


def main():
    P, out = parts(), {}
    y, z, yl, ZH, ZK, ZU = S.Y_ARM, S.Z_SHOULDER, S.Y_LEG, S.Z_HIP, S.Z_KNEE, S.Z_U0
    lean, S.ARM_TILT = S.ARM_TILT, 0.0                     # attachments() for the arm hanging straight, as parts() stands
    AT = S.attachments()
    S.ARM_TILT = lean
    pts = lambda a, b: [(q, s) for aa, bb, s, qq, *_ in AT if (aa, bb) == (a + "_left", b + "_left") for q in qq]

    # ---- straps: held by discs at the screws on the face that meets the bracket; the bearing's push on the pin
    def strap(name, other, joint, ax, sg, t, at, sp, cases):
        i, k = "xyz".index(ax), S.BEARING[joint]
        d, w = S.BEARING_MM[k][0], S.BEARING_MM[k][2]
        inner = at[i] - sg * t
        b = P[name + "_left"] + P[f"pin_{joint}_left"] if joint != "elbow" and joint != "shoulder_roll" else P[name + "_left"]
        for a0, a1, r in ((-t, S.SEAT, S.PIN_THREAD[k] / 2), (S.SEAT, S.SEAT + w, d / 2), (S.SEAT + w, S.SEAT + w + 2, d / 2 + 2)):
            b += disc(at, ax, r, at[i] + sg * a0, at[i] + sg * a1)
        for p, s in pts(name, other):
            b += disc(p, ax, WIDE[s], inner - sg * 1, inner + sg * 0.5) + disc(p, ax, s / 2 + 0.6, inner, at[i])
        c = list(at); c[i] += sg * (S.SEAT + w / 2)
        out[name] = (b, [("+-"[sg > 0] + ax.upper(), {ax: inner - sg * 1})], [], {n: [(("bore", d / 2, tuple(c)), f)] for n, f in cases.items()})
    lr, kh, le = S.LEN("hip_roll") / 2, S.LEN("knee") / 2, S.LEN("elbow") / 2
    xs, sp = -lr - S.GAP - S.REAR_ROOM + 0.6, lr + S.GAP + 3 + lr + S.GAP + S.REAR_ROOM + 3.5
    f = (108 - lr - S.GAP - 3) / sp
    strap("hip_strap", "hip_pitch_bracket", "hip_roll", "x", -1, 6, (xs, yl, ZH), sp, {"toe_2g": [0, 176 * f, -882 * f], "pitch_motor_peak": [0, 0, -200e3 / sp]})
    sp = (2 * kh + S.GAP + 3 + S.IDLER + 3.5) / 1000
    strap("knee_strap", "link_thigh", "knee", "y", -1, 4, (0, yl - kh - .4 - S.STRAP, ZK), sp, {"a": [19 / sp, 0, 62 / sp], "b": [-19 / sp, 0, 62 / sp]})
    ls = S.LEN("shoulder_roll") / 2
    sp = (2 * ls + S.GAP + 3 + S.IDLER + 3) / 1000
    strap("shoulder_strap", "shoulder_bracket", "shoulder_roll", "x", -1, 4, (-ls - .4 - S.STRAP, y, z), sp, {"a": [0, 34 / sp, 60 / sp], "b": [0, -34 / sp, 60 / sp]})
    sp, ze = (2 * le + S.GAP + S.IDLER + 6) / 1000, z - S.L_UPPER
    strap("elbow_strap", "elbow_bracket", "elbow", "y", -1, 4, (0, y - le - .4 - S.STRAP, ze), sp, {"a": [34 / sp, 0, 39.4 / sp], "b": [-34 / sp, 0, 39.4 / sp]})

    # ---- waist: frame and loose ring touch at their three screws only
    xm, zm, lm, xw, F = S.W_CRANK - S.W_BX, S.Z_UW + S.W_H, S.LEN("waist_a"), S.TORSO_LOW[0] / 2 - S.WALL - .2, 105 / S.W_CRANK * 1000
    gap = B(-80, 80, -S.W_SPLIT - .4, -S.W_SPLIT, zm - 90, zm - 20) + B(xw - 9, xw + 3, -S.W_SPLIT - .4, -S.W_SPLIT, zm - 90, zm - 25.6) + B(xw - 8, xw + 3, -S.W_SPLIT, -40, zm - 26, zm - 25.6)
    for x, dz, s in S.WAIST_RING_AT:                       # a tightened screw presses the faces over a cone: head radius + 0.3 x clamped length
        gap -= C(.75 * s + .3 * 14, 60, (x, -S.W_SPLIT, zm + dz), "y")
    b = P["waist_frame"] + P["waist_ring_b"] - gap
    for x, dz, s in S.WAIST_RING_AT: b += C(s / 2 + .3, 16, (x, -S.W_SPLIT - 2, zm + dz), "y")          # the screw fills its hole
    for x, dz in S.WAIST_PIN_AT: b += C(2.6, 15.5, (x, -S.W_SPLIT, zm + dz), "y")                      # the locating pins fill theirs
    rods = []
    for j, o in (("waist_a", 1), ("waist_b", -1)):
        at, yr = (xm, o * (1 + lm / 2), zm), o * S.W_Y
        b += block(j, at, "y", o, 6) + C(24, abs(yr - at[1]) + 6, (xm, (yr + at[1]) / 2 + o * 3, zm), "y") + B(-S.W_BX - 8, xm, *sorted((yr - o * 6, yr + o * 6)), zm - 10, zm + 10)
        rods.append((("-X", {"x": -S.W_BX - 8, "y": yr, "z": zm}), o))
    for sx, ys in ((1, (48, 12, -12, -48)), (-1, (36, 12, -12, -36))):
        for w in ys: b += C(7, 2, (sx * (xw - .5), w, zm - 38), "x")
    for w in (53, -53): b += C(6, 2, (xw - .5, w, zm + 38), "x")
    pin = lambda f: [(("bore", 6, (0, o * 22.5, S.Z_UW)), [0, 0, f / 2]) for o in (1, -1)]
    out["waist"] = (b, [("+X", {"x": xw + .5}), ("-X", {"x": -xw - .5})], [], {"peak_lean": [(r, [0, 0, -F]) for r, _ in rods] + pin(2 * F + 343), "peak_roll": [(r, [0, 0, -o * F]) for r, o in rods] + pin(343)})

    # ---- crosses: held in the shaft's bore, pushed at the two side pins
    Fa, Fw = 2 * 1750 * (1 + 60 / 108), 2 * F + 343
    for n, at, q in (("ankle", (0, yl, ZU), Fa), ("waist", (0, 0, S.Z_UW), Fw)):
        u = S.UJOINT[n]; tail = "_left" if n == "ankle" else ""
        pad = lambda o: ("bore", u["r"], (0, at[1] + o * (u["box"][1] - 2), at[2]))
        out[n + "_cross"] = (P[f"{n}_cross{tail}"], [("bore", u["r"], at, 3.0)], [], {"peak": [(pad(o), [0, 0, q / 2]) for o in (1, -1)], "peak_side": [(pad(o), [q / 4, 0, q / 2]) for o in (1, -1)]})

    # ---- forearm end: the servo's case bolted on, held at its four screws
    z_wt, hand = ze - S.L_FOREARM, 582.
    b = P["forearm_end_left"]
    for (px, py, pz), s in [(q, 3) for aa, bb, s, qq, *_ in AT if aa == "forearm_tube_left" for q in qq]:
        o = 1 if px > 0 else -1
        b += disc((px, py, pz), "x", 3.4, o * 16, o * 19)
    zz = z - 546; b += B(-12.3, 12.3, y - 9.5, y + 35.5, z_wt + 3.9, z_wt + 30) + T(y, zz + 24, z_wt + 12, 6.5)
    d = z_wt - zz
    out["forearm_end"] = (b, [("+X", {"x": 19}), ("-X", {"x": -19})], [], loads(y, zz + 24, d, 1.6, fx=12.25 * 1.4, fy=9.8 * 1.6, tz=4.9))

    # ---- palm: the halves touch at the four posts; held by the hand mounts' feet (both halves), pulled at the knuckle side
    q = P["palm_left"] + bd.Part((bd.Pos(0, y, z) * bd.Rot(-TILT, 0, 0) * bd.Pos(0, -y, -z) * bd.Part(P["palm_back_left"].wrapped)).wrapped if False else P["palm_back_left"].wrapped)
    bb = q.bounding_box(); cx, cy, zt = bb.center().X, bb.center().Y, bb.max.Z
    ys = y + S.PALM_SPLIT
    b = q - B(-60, 60, ys - .2, ys + .2, bb.min.Z - 5, zt + 5)
    for x, zz_ in S.palm_posts(bb.min.Z): b += B(x - 2.9, x + 2.9, ys - 2, ys + 2, zz_ - 3.9, zz_ + 3.9) + C(1.9, 26, (x, ys - 2, zz_), "y")
    b += B(-37.5, 38, y - 16, y + 16, zt - .5, zt + 6)
    for s0, s1 in ((-17.4, S.PALM_SPLIT - .3), (S.PALM_SPLIT + .3, 17.4)): b += B(cx - 38, cx + 38, y + s0, y + s1, bb.min.Z - 8, bb.min.Z + 1)
    b += B(cx - 38, cx + 38, y - 17.4, y + 17.4, bb.min.Z - 60, bb.min.Z - 7)
    e = ("-Z", {"x": cx, "y": cy, "z": bb.min.Z - 60}, 1.0)
    out["palm"] = (b, [("+Z", {"z": zt + 6})], [], {"pull_2kg_2g": [(e, [0, 0, -39.2])], "fwd": [(e, [39.2, 0, 0])], "side": [(e, [0, 39.2, 0])]})

    # ---- torso without its back panel (drawn without screw holes: the mesher loses the front face otherwise): one arm at peak torque or at full reach, and a knock from behind
    rm = S.R("waist_a"); yt = S.TORSO_HW
    b = S.torso_part()[0] + B(xw - .5, xw + 1, -63, 63, zm - rm - 3, zm - 26) + B(-xw - 1, -xw + .5, -44, 44, zm - rm - 3, zm - 26)
    b += C(S.R("shoulder_pitch") + .3, 20, (0, yt - 12, z), "y") + C(32, 214, (0, yt + 95, z), "y") + B(-60, 60, yt + 201, yt + 229, z - 34, z + 34)
    ar = ("-Z", {"x": 0, "y": yt + 215, "z": z - 34}); e = [("+X", {"x": 60, "y": yt + 215, "z": z}), ("-X", {"x": -60, "y": yt + 215, "z": z})]
    out["torso"] = (b, [("-X", {"x": xw - .5}), ("+X", {"x": -xw + .5})], [], {"reach_side": [(ar, [0, 0, -2 * G * 3.19 * 330 / 217])], "peak_side": [(ar, [0, 0, -60 / .217])], "peak_pitch": [(e[0], [0, 0, -500]), (e[1], [0, 0, 500])]})
    # the same with the back panel on, as one shell: in use its eight screws hold it tight on the strips
    shut = S.torso_part(False)[0] + (b - S.torso_part()[0])
    out["torso_closed"] = (b + shut, [("-X", {"x": xw - .5}), ("+X", {"x": -xw + .5})], [], {"reach_side": [(ar, [0, 0, -2 * G * 3.19 * 330 / 217])], "peak_side": [(ar, [0, 0, -60 / .217])], "peak_pitch": [(e[0], [0, 0, -500]), (e[1], [0, 0, 500])]})
    # and with the panel held at its eight screws only, free along its edges
    held = S.torso_part()[1]
    for zz in (S.PANEL_Z[0] + 4.5, S.PANEL_Z[1] - 4.5):
        for w in (54, 18, -18, -54): held += B(-S.TORSO_AT(zz) + 1.5, -S.TORSO_AT(zz) + 7, w - 4.5, w + 4.5, zz - 3.5, zz + 3.5)
    out["torso_screwed"] = (b + held, [("-X", {"x": xw - .5}), ("+X", {"x": -xw + .5})], [], {"reach_side": [(ar, [0, 0, -2 * G * 3.19 * 330 / 217])], "peak_side": [(ar, [0, 0, -60 / .217])], "peak_pitch": [(e[0], [0, 0, -500]), (e[1], [0, 0, 500])]})
    # the same, with the panel 2 mm off the torso everywhere but at its screws: the mesher cannot bridge the 0.3 mm gap (round 3)
    held2 = S.torso_part(test_gap=2.0)[1]
    for zz in (S.PANEL_Z[0] + 4.5, S.PANEL_Z[1] - 4.5):
        for w in (54, 18, -18, -54): held2 += B(-S.TORSO_AT(zz) + 1.5, -S.TORSO_AT(zz) + 7, w - 4.5, w + 4.5, zz - 3.5, zz + 3.5)
    out["torso_screwed_apart"] = (b + held2, [("-X", {"x": xw - .5}), ("+X", {"x": -xw + .5})], [], {"reach_side": [(ar, [0, 0, -2 * G * 3.19 * 330 / 217])], "peak_side": [(ar, [0, 0, -60 / .217])], "peak_pitch": [(e[0], [0, 0, -500]), (e[1], [0, 0, 500])]})
    # proposal test: five more screws down each side edge of the panel, into inserts in the corner pads (round 3, not drawn)
    held3 = held2
    for zz in (920.0, 945.0, 1030.0, 1060.0, 1090.0):
        for sy in (1, -1): held3 += B(-S.TORSO_AT(zz) + 1.5, -60.0, *sorted((sy * 91.0, sy * 99.5)), zz - 3.5, zz + 3.5)
    out["torso_screwed_sides"] = (b + held3, [("-X", {"x": xw - .5}), ("+X", {"x": -xw + .5})], [], {"reach_side": [(ar, [0, 0, -2 * G * 3.19 * 330 / 217])], "peak_side": [(ar, [0, 0, -60 / .217])], "peak_pitch": [(e[0], [0, 0, -500]), (e[1], [0, 0, 500])]})
    held4 = held2                                         # six per side, spread over both pads' full heights
    for zz in (902.0, 928.0, 954.0, 1018.0, 1056.0, 1094.0):
        for sy in (1, -1): held4 += B(-S.TORSO_AT(zz) + 1.5, -60.0, *sorted((sy * 91.0, sy * 99.5)), zz - 3.5, zz + 3.5)
    out["torso_screwed_sides6"] = (b + held4, [("-X", {"x": xw - .5}), ("+X", {"x": -xw + .5})], [], {"reach_side": [(ar, [0, 0, -2 * G * 3.19 * 330 / 217])], "peak_side": [(ar, [0, 0, -60 / .217])], "peak_pitch": [(e[0], [0, 0, -500]), (e[1], [0, 0, 500])]})
    held5 = held2                                         # as drawn (owner, 24 Dec): the side screws where SIDE_SCREWS puts them, into the bosses
    for xo, y, zz, dep in S.SIDE_SCREWS():
        for sy in (1, -1): held5 += C(2.75, dep + 7.0, (xo + 1.0 + (dep + 7.0) / 2, sy * y, zz), "x")
    out["torso_screwed_drawn_rod"] = (b + held5, [("-X", {"x": xw - .5}), ("+X", {"x": -xw + .5})], [], {"reach_side": [(ar, [0, 0, -2 * G * 3.19 * 330 / 217])], "peak_side": [(ar, [0, 0, -60 / .217])], "peak_pitch": [(e[0], [0, 0, -500]), (e[1], [0, 0, 500])]})
    held6 = held2                                         # as drawn, each side screw as its clamped joint: the panel bears on the boss's whole face
    for xo, y, zz, dep in S.SIDE_SCREWS():                # (r 4.5) across the test's 2 mm gap, not a 5.5 mm rod fused through panel and boss,
        for sy in (1, -1): held6 += C(4.5, 3.3, (xo + 3.65, sy * y, zz), "x")     # whose re-entrant corners make a peak that moves with the mesh
    out["torso_screwed_drawn"] = (b + held6, [("-X", {"x": xw - .5}), ("+X", {"x": -xw + .5})], [], {"reach_side": [(ar, [0, 0, -2 * G * 3.19 * 330 / 217])], "peak_side": [(ar, [0, 0, -60 / .217])], "peak_pitch": [(e[0], [0, 0, -500]), (e[1], [0, 0, 500])]})
    J = {}
    for k, (b, fx, ro, cs) in out.items():
        ss = sorted(b.solids(), key=lambda q: -q.volume); print(k, "solids", len(ss), [round(q.volume) for q in ss[:3]])
        bd.export_step(ss[0], OUT + k + ".step"); J[k] = {"fix": fx, "roller": ro, "cases": cs}
    json.dump(J, open(OUT + "cases.json", "w"), indent=1)

    # ---- pins by hand: hardened steel, 800 MPa yield; bending where they leave the aluminium, pressure on the plain bushings (80 MPa allowed)
    w = lambda d, b=0.0: math.pi / 32 * (d ** 4 - b ** 4) / d
    for n, F_, arm, W in (("hip pin", 1818, 4.0, w(10.8)), ("knee pin", 853, 4.0, w(10.8)), ("shoulder pin", 867, 3.5, w(8.8)), ("elbow pin", 713, 3.5, w(8.8)),
                          ("ankle side pin", Fa / 2, 5.0, w(12)), ("ankle shaft", Fa / 2, 5.0, w(12, 6)), ("waist side pin", Fw / 2, 3.5, w(10)), ("waist shaft", Fw / 2, 5.0, w(10, 5))):
        print(f"{n:15} {F_:5.0f} N  {F_ * arm / W:4.0f} MPa, {800 / (F_ * arm / W):.1f}x")
    print("bushing pressure: ankle %.0f MPa, waist %.0f MPa" % (Fa / 2 / 12 / 8, Fw / 2 / 10 / 5))


if __name__ == "__main__":
    main()
