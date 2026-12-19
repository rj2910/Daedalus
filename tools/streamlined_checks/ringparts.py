"""Motor mounting rings that mountparts.py leaves out: knee, ankles, waist lean, shoulder pitch. The motor is a block touching its ring only.
Then: CASES=out_rings python3 tools/streamlined_checks/fe.py   (hip pitch's ring hangs on radial screws: see bolts.py)"""
import sys, json, os, math
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "cad/templates"), str(HERE)]
OUT = str(HERE / "out_rings") + "/"
os.makedirs(OUT, exist_ok=True)
import build123d as bd
from cad import model
import streamlined as S
from armpart import B, C, ring
from bearingparts import plug
from mountparts import block


@model
def ringparts():
    P, out = {p.label: p for p in S.build().parts}, {}
    y, ZK, ZU = S.Y_LEG, S.Z_KNEE, S.Z_U0
    # knee: thigh held at the hip yaw output; the shank's whole load through the ring, nothing through the idler bearing
    kh, zy = S.LEN("knee") / 2, S.Z_HIP - S.YAW_DROP - S.LEN("hip_yaw")
    a, c, zc = *S.TUBE_X, ZK + S.R("knee") + S.PLATE
    b = P["link_thigh_left"] + B(a + .4, c - .4, y - kh + .4, y + kh - .4, zc - 4, zy - S.GAP - 5) - B(a + 6.5, c - 6.5, y - kh + 6.5, y + kh - 6.5, zc - 5, zy)
    b += ring(22, 32, 1, (0, y, zy - S.GAP + .5), "z") + block("knee", (0, y, ZK), "y", 1, 8)
    b += C(14, ZK - 60, (0, y, (ZK - 20) / 2 + 10), "z") + B(-22, 122, y - 20, y + 20, 10, 40) + B(100, 116, y - 8, y + 8, 0, 11)
    pad = ("-Z", {"x": 108, "y": y, "z": 0})
    out["knee"] = (b, [("+Z", {"x": 0, "y": y, "z": zy})], [], {"toe_2g": [(pad, [0, -176, 882])], "stall": [(pad, [200 / ZK * 1000, 0, 0])]})

    def crank(b, j, at, o, x, yr):                         # output shaft and crank arm: the rod pulls at its end
        n = S.LEN(j) / 2
        b += block(j, at, "y", o, 6) + C(24, abs(yr - at[1]) + 6, (at[0], (yr + at[1]) / 2 + o * 3, at[2]), "y")
        return b + B(x - 8, at[0], *sorted((yr - o * 6, yr + o * 6)), at[2] - 10, at[2] + 10)
    # ankles
    b = P["link_shank_left"] + P["shank_plate_left"] + plug(29, 41.5, y + kh + S.GAP - 1, y + kh + S.GAP + 5, (0, ZK))
    rods = []
    for j, h, o in (("ankle_a", S.H_A, 1), ("ankle_b", S.H_B, -1)):
        b = crank(b, j, (0, y, ZU + h), o, -S.CRANK, y + o * S.ROD_Y)
        rods.append((("-X", {"x": -S.CRANK - 8, "y": y + o * S.ROD_Y, "z": ZU + h}), o))
    F = 105 / S.CRANK * 1000

    def joint(f):                                          # the ankle joint pushes up on the fork with everything the rods pull and the ground pushes
        return [(("bore", 7, (0, y + o * 25, ZU)), [0, 0, f / 2]) for o in (1, -1)]
    out["ankles"] = (b, [("-Y", {"x": 0, "y": y + kh + S.GAP - 1, "z": ZK})], [],
                     {"peak_push_off": [(r, [0, 0, -F]) for r, _ in rods] + joint(2 * F + 2 * F * S.CRANK / 108),        # ground force at the toe
                      "toe_2g": [(r, [0, 0, -794]) for r, _ in rods] + joint(2 * 794 + 882),
                      "foot_edge_2g": [(r, [0, 0, -o * 400]) for r, o in rods] + joint(882)})
    # waist lean
    xm, zm, xw = S.W_CRANK - S.W_BX, S.Z_UW + S.W_H, S.TORSO_LOW[0] / 2 - S.WALL - .2
    b, rods, F = P["waist_frame"] + P["waist_ring_b"], [], 105 / S.W_CRANK * 1000

    def joint(f):
        return [(("bore", 6, (0, o * 22.5, S.Z_UW)), [0, 0, f / 2]) for o in (1, -1)]
    for j, o in (("waist_a", 1), ("waist_b", -1)):
        q = P["actuator_" + j].bounding_box().center()
        b = crank(b, j, (xm, q.Y, zm), o, -S.W_BX, o * S.W_Y)
        rods.append((("-X", {"x": -S.W_BX - 8, "y": o * S.W_Y, "z": zm}), o))
    for sx, ys in ((1, (48, 12, -12, -48)), (-1, (36, 12, -12, -36))):      # held where its eight screws clamp it to the torso
        for w in ys:
            b += C(7, 2, (sx * (xw - .5), w, zm - 38), "x")
    for w in (53, -53):
        b += C(6, 2, (xw + 1.2 + .5 - 1, w, zm + 38), "x")
    out["waist"] = (b, [("+X", {"x": xw + .5}), ("+X", {"x": xw + 1.7}), ("-X", {"x": -xw - .5})], [],
                    {"peak_lean": [(r, [0, 0, -F]) for r, _ in rods] + joint(2 * F + 343), "peak_roll": [(r, [0, 0, -o * F]) for r, o in rods] + joint(343)})
    # shoulder pitch: ring held at its eight screws only (the printed wall behind it gives no help)
    z, at = S.Z_SHOULDER, (0, S.TORSO_HW - S.LEN("shoulder_pitch") / 2, S.Z_SHOULDER)
    m = S.RING[S.MOTOR["shoulder_pitch"]]
    y0 = S.TORSO_HW - m["back"]
    b = P["shoulder_ring_left"] + block("shoulder_pitch", at, "y", 1) + C(24, 60, (0, y0 + 30, z), "y")
    for k in (30, -5, -40, -75, -105, -140, -175, 150):
        b += C(3, 4, (47.5 * math.cos(math.radians(k)), y0 + .5, z + 47.5 * math.sin(math.radians(k))), "y")
    b += C(20, 320, (0, S.Y_ARM, z - 150), "z") + B(-20, 20, S.Y_ARM - 20, S.Y_ARM + 20, z - 330, z - 300)
    e = ("-Z", {"x": 0, "y": S.Y_ARM, "z": z - 330})
    out["shoulder_pitch"] = (b, [("-Y", {"y": y0 - 1.5})], [], {"peak_fwd": [(e, [182, 0, 0])], "peak_side": [(e, [0, 182, 0])]})
    J = {}
    for k, (b, fx, ro, cs) in out.items():
        ss = sorted(b.solids(), key=lambda q: -q.volume)
        print(k, "solids", len(ss), [round(q.volume) for q in ss[:3]])
        bd.export_step(ss[0], OUT + k + ".step")
        J[k] = {"fix": fx, "roller": ro, "cases": cs}
    json.dump(J, open(OUT + "cases.json", "w"), indent=1)
    return bd.Box(1, 1, 1)


if __name__ == "__main__":
    ringparts()
