"""Test pieces for the motor mounts and the wrist: the motor is a block that touches its ring only. Writes out_mounts/*.step + cases.json.
   cad run mountparts.py && CASES=out_mounts python3 fe.py"""
import sys, json, os; from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE.parents[1] / "cad/templates"), str(HERE)]; OUT = str(HERE / ("out_mounts_plain" if os.environ.get("PLAIN") else "out_mounts")) + "/"; os.makedirs(OUT, exist_ok=True)
import build123d as bd
from cad import model
import streamlined as S
import plain  # noqa: F401  (PLAIN=1 leaves the screw holes out)
from armpart import T, loads, ring, parts, G
B, C = S._box, S._cyl
def block(j, at, ax, sg, short=0):
    """The motor's housing, 0.4 mm thin so that it meets the part at the ring only."""
    m, c, n = S.RING[S.MOTOR[j]], list(at), S.LEN(j) - S.RING[S.MOTOR[j]]["back"] - short
    c["xyz".index(ax)] += sg * (S.LEN(j) / 2 - m["back"] - n / 2)
    return C(S.R(j) - .4, n, c, ax)
@model
def mountparts():
    S.ARM_TILT = 0.0; P = parts(); out = {}; y0, ZH = S.Y_LEG, S.Z_HIP; L = "_left"; zt = ZH - S.YAW_DROP; zy = zt - S.LEN("hip_yaw")
    foot = [(("-Z", {"x": 108, "y": y0, "z": 0}), [0, -176, 882])]; mid = [(("-Z", {"x": 22, "y": y0, "z": 0}), [0, -176, 882])]
    def lever(x, top, r=22): return C(r, top - 30, (0, y0, (top + 30) / 2), "z") + B(min(0, x) - r, max(0, x) + r, y0 - r, y0 + r, 10, 40) + B(x - 8, x + 8, y0 - 8, y0 + 8, 0, 11)
    for nm, x, c in (("toe", 108, foot), ("mid", 22, mid)):
        out["hip_yaw_cup_" + nm] = (P["hip_yaw_cup" + L] + block("hip_yaw", (0, y0, zt - S.LEN("hip_yaw") / 2), "z", -1, 10) + lever(x, zy + 8), [("+Z", {"z": zt})], [], {"2g": c})
        out["hip_pitch_bracket_" + nm] = (P["hip_pitch_bracket" + L] + ring(30, 41, 1, (0, S.Y_PLATE - S.PLATE - .5, ZH), "y") + block("hip_roll", (0, y0, ZH), "x", 1) + lever(x, ZH),
                                          [("-Y", {"y": S.Y_PLATE - S.PLATE - 1, "z": ZH})], [], {"2g": c})
    zw, zj = S.Z_WAIST, S.Z_YAW; M = 2 * 120 * 1.0; W = 2 * G * 20
    top = zj + 200; b = P["waist_yaw_cup"] + block("waist_yaw", (0, 0, zw + S.LEN("waist_yaw") / 2), "z", 1, 4) + C(24, 190, (0, 0, zj + 85), "z") + B(-30, 30, -30, 30, top - 30, top)
    out["waist_yaw_cup"] = (b, [("-Z", {"z": zw})], [], {"lean_peak": [(("+X", {"x": 30, "z": top - 15}), [M / .25, 0, 0]), (("+Z", {"z": top}), [0, 0, -W])],
                                                       "side_peak": [(("+Y", {"y": 30, "z": top - 15}), [0, M / .25, 0]), (("+Z", {"z": top}), [0, 0, -W])]})
    y, z = S.Y_ARM, S.Z_SHOULDER; hand = 582.
    d = 330; zz = z - d
    b = P["shoulder_bracket" + L] + ring(19, 25, 1, (0, S.TORSO_HW + S.GAP - .5, z), "y") + block("shoulder_roll", (0, y, z), "x", 1) + T(y, zz + 24, z, 20)
    out["shoulder_bracket"] = (b, [("-Y", {"y": S.TORSO_HW, "x": 0, "z": z})], [], loads(y, zz + 24, d, 3.19, fx=60, fy=60, tz=38))
    zb = z - S.R("shoulder_roll") - 2; sy = zb - 8 - S.LEN("shoulder_yaw"); ze = z - S.L_UPPER; le = S.LEN("elbow") / 2
    d = zb - 8 - (z - 546); zz = zb - 8 - d
    b = P["shoulder_yaw_cup" + L] + block("shoulder_yaw", (0, y, sy + S.LEN("shoulder_yaw") / 2), "z", -1, 6) + T(y, zz + 24, sy + 6, 10)
    out["shoulder_yaw_cup"] = (b, [("+Z", {"z": zb - 8})], [], loads(y, zz + 24, d, 2.9, fx=50, fy=60, tz=38))
    d = 293; zz = sy - d; hy = (hand - (z - sy)) / hand; he = (hand - (z - sy)) / (hand - 200)
    b = P["elbow_bracket" + L] + ring(10, 16, 1, (0, y, sy - S.GAP + .5), "z") + block("elbow", (0, y, ze), "y", 1) + T(y, zz + 24, ze - 10)
    out["elbow_bracket"] = (b, [("+Z", {"x": 0, "y": y, "z": sy})], [], loads(y, zz + 24, d, 2.52, fx=38 * he, fy=60 * hy, tz=38))
    z_wt = ze - S.L_FOREARM; zp = z_wt - S.WRIST_P; zf = z_wt + 2.5; zz = z - 546; d = zf - zz; hw = hand - (z - zp)
    b = P["wrist_bracket" + L] + C(7.1, 8, (0, y + 17, zp), "y") + C(5.1, 12, (0, y - 18, zp), "y") + B(-12, 12, y - 15, y + 15, zp - 12, zp + 12) + T(y, zz + 24, zp, 11)
    out["wrist_bracket"] = (b, [("+Z", {"x": 0, "y": y, "z": zf})], [], loads(y, zz + 24, d, 1.55, fx=12.25 * (zf - z + hand) / hw, fy=9.8 * (zf - z + hand) / (hw - S.WRIST_Y), tz=4.9))
    zq = zp - S.WRIST_Y; d = 170; zz = zp - d
    b = P["wrist_link" + L] + P["wrist_pitch_pulley" + L] + P["wrist_pitch_pin" + L] + C(4.1, 50, (-3.5, y, zq), "x") + B(-18, 12, y - 7, y + 7, zq - 7, zq + 7) + T(y, zz + 24, zq, 8)
    out["wrist_link"] = (b, [("+Y", {"x": 0, "y": y + 29.8, "z": zp})], [("bore", 5, (0, y - 19.6, zp), 4.0)], loads(y, zz + 24, d, 1.41, fx=12.25, fy=9.8 * hw / (hw - S.WRIST_Y), tz=4.9))
    d = 90; zz = zq - d; z0 = zq - S.PALM_D
    b = P["hand_mount" + L] + P["hand_mount_front" + L] + P["wrist_yaw_pin" + L] + B(-37.5, 38, y - 16, y + 16, z0 - 8, z0) + T(y, zz + 24, z0, 9)
    out["hand_mount"] = (b, [("-X", {"x": S.YAW_BELT_X - S.BELT_W / 2, "y": y, "z": zq}, 1.0)], [], loads(y, zz + 24, d, 1.23, fx=12.25 * (hw - S.WRIST_Y) / hw, fy=9.8, tz=4.9))
    # neck: servo screwed to the plate, its stall torque both ways at the pitch axis, and a 100 N knock on the head
    zn = S.Z_TORSO1 + S.GAP + 16.2
    b = P["neck_bracket"] + B(-12.3, 12.3, -10, 14.6, zn - 9.5, zn + 35) + B(-12.3, 12.3, -10, 9, zn + 34, zn + 100)
    tp = lambda f: [(("+X", {"x": 12.3, "y": 0, "z": zn + 45}, 8.0), f)] if f[0] else [(("+Z", {"z": zn + 100}), f)]
    out["neck_bracket"] = (b, [("-Z", {"x": 0, "y": 0, "z": S.Z_TORSO1 - S.WALL + 1.5})], [], {"stall_pitch": tp([4.9 / .045, 0, 0]), "knock_fwd": tp([100, 0, 0]), "knock_side": tp([0, 100, 0])})
    # palm (printed): held where the two feet are screwed on, 2 kg x 2 g hanging from the finger side, forwards and sideways
    q = P["palm" + L]; bb = q.bounding_box(); cx, cy = bb.center().X, bb.center().Y
    b = q + B(-37.5, 38, y - 16, y + 16, bb.max.Z - .5, bb.max.Z + 6) + B(cx - 38, cx + 38, cy - 17.5, cy + 17.5, bb.min.Z - 60, bb.min.Z + 1)
    e = ("-Z", {"x": cx, "y": cy, "z": bb.min.Z - 60})
    out["palm"] = (b, [("+Z", {"z": bb.max.Z + 6})], [], {"pull_2kg_2g": [(e, [0, 0, -39.2])], "fwd": [(e, [39.2, 0, 0])], "side": [(e, [0, 39.2, 0])]})
    J = {}
    for k, (b, fx, ro, cs) in out.items():
        ss = sorted(b.solids(), key=lambda q: -q.volume); print(k, "solids", len(ss), [round(q.volume) for q in ss[:3]])
        bd.export_step(ss[0], OUT + k + ".step"); J[k] = {"fix": fx, "roller": ro, "cases": cs}
    J["hip_yaw_cup_toe"]["mesh"] = J["hip_yaw_cup_mid"]["mesh"] = 7.0; J["wrist_link"]["mesh"] = 3.0      # the automatic size fails on these
    json.dump(J, open(OUT + "cases.json", "w"), indent=1)
    return bd.Box(1, 1, 1)
if __name__ == "__main__": mountparts()
