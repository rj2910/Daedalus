"""Idler bearing test pieces (strap and pin joined to their bracket here; on their own in strapparts.py). Fork links: output ring fixed, the bearing seat on rollers, load at the hand or sole.
Brackets: the bearing's push on the pin, taking the motor's output face as a plain hinge (no credit for the motor's own bearing).
Then: CASES=out_bearing python3 tools/streamlined_checks/fe.py"""
import sys, json, os
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "cad/templates"))
OUT = str(HERE / ("out_bearing_plain" if os.environ.get("PLAIN") else "out_bearing")) + "/"
os.makedirs(OUT, exist_ok=True)
import build123d as bd
from cad import model
import streamlined as S
import plain  # noqa: F401  (PLAIN=1 leaves the screw holes out)
from armpart import B, C, G, T, loads, ring


def tight(b, strap, sg=1):
    if os.environ.get("PLAIN"):
        return b
    """Fills the strap's screw holes: a tight screw carries load across them, and the mesher trips over the half-open ends."""
    S0, S.ARM_TILT = S.ARM_TILT, 0.0 if strap == "elbow_strap" else S.ARM_TILT
    rows = [r for r in S.attachments() if r[0] == strap + "_left"]
    S.ARM_TILT = S0
    for _, _, size, pts, d, la, lb, _ in rows:
        for p in pts:
            b += bd.Plane(bd.Vector(*p) + bd.Vector(*d) * 0.02, z_dir=d) * bd.Cylinder(size / 2 + 1.8 if strap == "elbow_strap" else size / 2 + 0.4, la + lb + 0.4, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    return b


def plug(r0, r1, y0, y1, xz):
    """Fixed boss on an output plate that also fills its screw holes (the screws are tight in them)."""
    return ring(r0, r1, y1 - y0, (xz[0], (y0 + y1) / 2, xz[1]), "y")


@model
def bearingparts():
    y, z = S.Y_ARM, S.Z_SHOULDER
    back = bd.Pos(0, y, z) * bd.Rot(-S.ARM_TILT, 0, 0) * bd.Pos(0, -y, -z)          # arm parts stand hanging straight again
    P = {p.label[:-5]: p for p in S.build().parts if p.label.endswith("_left")}
    A = lambda n: P[n].moved(back)
    out = {}
    # ---- arm
    lr, le = S.LEN("shoulder_roll") / 2, S.LEN("elbow") / 2
    xi, zb, ze = lr + S.GAP, z - S.R("shoulder_roll") - 2, z - S.L_UPPER
    d, zz = 330, z - 330
    b = A("link_upper") + ring(19, 25, 1, (xi - .5, y, z), "x") + C(27.5, 30, (0, y, zb - 8 - 15), "z") + T(y, zz + 24, zb - 20, 20)
    out["upper_link"] = (b, [("-X", {"x": xi - 1, "y": y, "z": z})], [("bore", 12, (-lr - S.IDLER - 3, y, z))], loads(y, zz + 24, d, 3.19, fx=60, fy=60, tz=34))
    yi = S.TORSO_HW + S.GAP
    b = P["shoulder_bracket"] + P["shoulder_strap"] + P["pin_shoulder_roll"] + plug(17, 27, yi - 1, yi + 7, (0, z))
    # no stand-in motor in the shoulder and hip brackets: it adds no stiffness here, and it left slivers in the screw pockets
    pin, sp = ("bore", 6, (-lr - .4 - S.STRAP - 3.3, y, z)), (xi + 3 + lr + S.IDLER + 3) / 1000
    b = tight(b, "shoulder_strap")
    out["shoulder_pin"] = (b, [("-Y", {"y": yi - 1, "x": 0, "z": z})], [], {f"peak_{n}": [(pin, [0, k * 34 / sp, 60 / sp])] for n, k in (("a", 1), ("b", -1))})
    d, zz, yo, z_wt = 275, ze - 275, y + le + S.GAP, ze - S.L_FOREARM
    b = A("link_forearm") + A("forearm_tube") + A("forearm_end") + ring(10, 16, 1, (0, yo - .5, ze), "y") + C(17.5, 30, (0, y, z_wt + 10), "z") + T(y, zz + 24, z_wt + 2)
    out["forearm"] = (b, [("-Y", {"x": 0, "y": yo - 1, "z": ze})], [("bore", 12, (0, y - le - S.IDLER - 3, ze))], loads(y, zz + 24, d, 1.90, fx=34, fy=60 * 382 / 582, tz=4.9))      # the wrist roll servo slips above 4.9 N.m
    zy = zb - 8 - S.LEN("shoulder_yaw")
    b = A("elbow_bracket") + A("elbow_strap") + A("pin_elbow") + ring(10, 16, 1, (0, y, zy - S.GAP + .5), "z") + C(S.R("elbow") + .2, 2 * le - 4, (0, y, ze), "y")
    pin, sp = ("bore", 6, (0, y - le - .4 - S.STRAP - 3.3, ze)), (2 * le + S.GAP + S.IDLER + 6) / 1000
    b = tight(b, "elbow_strap")
    out["elbow_pin"] = (b, [("+Z", {"x": 0, "y": y, "z": zy})], [], {f"peak_{n}": [(pin, [k * 34 / sp, 0, 39.4 / sp])] for n, k in (("a", 1), ("b", -1))})
    # ---- leg: twice body weight on one foot, with a sideways push
    y, ZH, ZK, ZU, W = S.Y_LEG, S.Z_HIP, S.Z_KNEE, S.Z_U0, [0, -176, 882]
    lr, kh, zt = S.LEN("hip_roll") / 2, S.LEN("knee") / 2, S.Z_HIP - S.YAW_DROP
    xi, xb = lr + S.GAP, lr + S.GAP + S.REAR_ROOM + 3.5

    def lever(x, top, r=22):
        return C(r, top - 30, (0, y, (top + 30) / 2), "z") + B(min(0, x) - r, max(0, x) + r, y - r, y + r, 10, 40) + B(x - 8, x + 8, y - 8, y + 8, 0, 11)
    b = P["hip_roll_bracket"] + ring(36, 41.5, 1, (xi - .5, y, ZH), "x") + ring(38, 47, 12, (0, y, zt - 5.9), "z") + C(47, 10, (0, y, zt - 16), "z") + lever(108, zt - 12)
    out["hip_yoke"] = (b, [("-X", {"x": xi - 1, "y": y, "z": ZH})], [("bore", 14, (-xb, y, ZH))], {"toe_2g": [(("-Z", {"x": 108, "y": y, "z": 0}), W)]})
    b = P["hip_pitch_bracket"] + P["hip_strap"] + P["pin_hip_roll"] + plug(29, 44, S.Y_PLATE - S.PLATE - 1, S.Y_PLATE, (0, ZH))
    pin, sp = ("bore", 7.5, (-xb, y, ZH)), xi + 3 + xb
    f = (108 - xi - 3) / sp
    b = tight(b, "hip_strap")
    out["hip_pin"] = (b, [("-Y", {"y": S.Y_PLATE - S.PLATE - 1, "x": 0, "z": ZH})], [],
                      {"toe_2g": [(pin, [0, 176 * f, -882 * f])], "pitch_motor_peak": [(pin, [0, 0, -200e3 / sp])]})
    ky, yb = kh + S.GAP, y - kh - S.IDLER - 3.5
    b = P["link_shank"] + P["shank_plate"] + plug(29, 41.5, y + ky - 1, y + ky + 5, (0, ZK)) + C(7, 66, (0, y, ZU), "y") + C(9, 30, (0, y, ZU), "y") + B(-10, 10, y - 10, y + 10, ZU - 30, ZU)
    for s, h in ((1, S.H_A), (-1, S.H_B)):
        q = ZU + h
        b += C(S.R("ankle_a") + S.BORE, 2 * S.CRANK_IN - 10, (0, y, q), "y") + B(-68, 0, y + s * 35 - 6, y + s * 35 + 6, q - 8, q + 8) + B(-68, -52, *sorted((y + s * 35, y + s * 58)), q - 8, q + 8)
    out["shank"] = (b, [("-Y", {"y": y + ky - 1, "x": 0, "z": ZK})], [("bore", 14, (0, yb, ZK))],
                    {"toe_2g": [(("-Z", {"x": 0, "y": y, "z": ZU - 30}), [0, -176, 1632]), (("-Y", {"x": -60, "y": y - 58}), [0, 0, -375]), (("+Y", {"x": -60, "y": y + 58}), [0, 0, -375])]})
    a, c = S.TUBE_X
    zc, zy = ZK + S.R("knee") + S.PLATE, zt - S.LEN("hip_yaw")
    b = P["link_thigh"] + P["knee_strap"] + P["pin_knee"] + B(a + .4, c - .4, y - kh + .4, y + kh - .4, zc - 4, zy - S.GAP - 5) - B(a + 6.5, c - 6.5, y - kh + 6.5, y + kh - 6.5, zc - 5, zy)
    b += ring(22, 32, 1, (0, y, zy - S.GAP + .5), "z") + C(S.R("knee") + S.BORE, 2 * kh - 2, (0, y, ZK), "y")
    pin, sp = ("bore", 7.5, (0, y - kh - .4 - S.STRAP - 3.8, ZK)), (ky + 3 + y - yb) / 1000
    out["knee_pin"] = (b, [("+Z", {"x": 0, "y": y, "z": zy})], [], {f"toe_2g_{n}": [(pin, [k * 19 / sp, 0, 62 / sp])] for n, k in (("a", 1), ("b", -1))})
    J = {}
    for k, (b, fx, ro, cs) in out.items():
        ss = sorted(b.solids(), key=lambda q: -q.volume)
        print(k, "solids", len(ss), [round(q.volume) for q in ss[:3]], "pin N", [round(sum(v * v for v in l[0][1]) ** .5) for l in cs.values()] if "pin" in k else "")
        bd.export_step(ss[0], OUT + k + ".step")
        J[k] = {"fix": fx, "roller": ro, "cases": cs}
    json.dump(J, open(OUT + "cases.json", "w"), indent=1)
    return bd.Box(1, 1, 1)


if __name__ == "__main__":
    bearingparts()
