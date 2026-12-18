# /// script
# dependencies = ["scipy", "numpy"]
# requires-python = ">=3.10"
# ///
"""Ankle-motor layout search for humanoid_dynamic that scores real loads, push-off speed and knee flexion together.

optimise.py (phase 1) scored combined roll + pitch demand only. CAD v0 then showed ankle motor a at 1.37x, a slow ankle
toe down, and a knee that stops early when the hip is extended. This search maximises pitch speed toe down under hard
limits on the motor margin for the sizing pose set's own loads and on knee flexion. Changes nothing; prints JSON lines.

    uv run tools/feasibility/layout_search.py --check                       # 2D model against the CAD results of v0
    uv run tools/feasibility/layout_search.py --margin 1.55 --knee0 100     # one search (all crank directions)

Geometry rules and constants: shank_and_hip.py. Shank 275 mm, thigh 200 mm.
"""
import argparse
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shank_and_hip as S  # noqa: E402

L = 275.0
OMEGA = 127 * 2 * math.pi / 60       # X8-120 rated speed, rad/s
PUSH_OFF = (0, 10, 20, 30)           # toe-down pitch (deg) whose slowest speed is scored
# Ankle loads of the sizing pose set at 46.9 kg, left-leg frame: (roll deg, pitch deg, roll N m, pitch N m). Duplicates
# and loads under 15 N m left out. From engine/sizing on humanoid_dynamic v0, same poses as the committed reports.
LOADS = [(15, p, 0, 27) for p in (-3, -5, -10, -15)] + [(15, p, 0, -52) for p in (-3, -5, -10, -15)] + \
        [(15, p, r, -13) for p in (-3, -5, -10, -15) for r in (-24, 24)] + \
        [(0, -40, 0, 17), (0, 0, 0, -14), (0, 10, -3, -10), (0, -10, -4, -13)]
# Hip-roll bracket in the leg's side view, relative to the hip pitch axis: rear of the robot is -x. Its lowest front
# corner is the bridge under the hip-roll motor (biped.py: X_HIP_ROLL, PLATE, GAP with the X12-320).
BRACKET_FRONT, BRACKET_REAR, BRACKET_BOTTOM = -76.0, -179.0, -71.0

# Crank arms run at |y| 45.75 .. 53.75, the same slice as the thigh beam's and knee yoke's side plates (up to 51.5), so
# they must clear those in the side view. Shank frame, z from U0.
CRANK_R = 10.0                                   # crank tip disc (arm half-width 9)
STRUT = (-16.0, 40.0, 204.0)                     # knee strut: x range, lowest z (biped.py _lower_leg_staggered)
THIGH_FROM = 70.0                                # thigh beam starts this far from the knee axis

V0 = [("a", 10.4, 109.2, 81.2, -1, 19.6, -128.3), ("b", -79.0, 164.9, 46.6, 1, 13.6, -30.5)]
# Best of the 2026-12-18 search (--margin 1.65 --knee0 110 --hold 55 --dirs=1,-1 --iter 260 --seed 2)
CANDIDATE = [("a", -22.3, 102.2, 63.0, 1, 15.1, 73.7), ("b", 79.8, 146.9, 56.8, -1, 3.6, 51.0)]
# CAD, v0: first contact of the knee by hip pitch (2 deg steps)
CAD_V0 = {30: 56, 20: 66, 15: 74, 10: 80, 5: 86, 0: 92, -5: 96, -10: 100}


def rot(deg, x, z):
    t = math.radians(deg)
    return x * math.cos(t) + z * math.sin(t), -x * math.sin(t) + z * math.cos(t)


def bracket_gap(m, hip, knee):
    """Distance (mm) from the nearest ankle-motor case to the hip-roll bracket (a box in the side view)."""
    kx, kz = rot(hip, 0.0, -S.L_THIGH)
    out = math.inf
    for _, ax, az, *_ in m:
        dx, dz = rot(hip + knee, ax, az - L)
        x, z = kx + dx, kz + dz
        ex = max(BRACKET_REAR - x, 0.0, x - BRACKET_FRONT)
        ez = max(BRACKET_BOTTOM - z, 0.0)
        out = min(out, math.hypot(ex, ez) - S.R_M)
    return out


def knee_at_hip(m, hip, step=1):
    """Largest knee flexion (deg) at this hip pitch before a motor case touches the bracket or the thigh."""
    top = S.knee_flex_limit(m, L)
    for q in range(0, top + 1, step):
        if bracket_gap(m, hip, q) < 0:
            return q - step
    return top


class Legs:
    """Both RSU legs, vectorised over (roll, pitch): motor angles and the Jacobian."""

    def __init__(self, m):
        self.m = m

    def alpha(self, i, r, p):
        _, ax, az, c, d, a0, bx = self.m[i]
        y = S.ROD_Y if i == 0 else -S.ROD_Y
        t = math.radians(a0)
        rod2 = (ax + d * c * math.cos(t) - bx) ** 2 + (az + c * math.sin(t) - S.ROD_Z) ** 2
        # foot point: Ry(p) Rx(r) (bx, y, ROD_Z)
        by, bz = np.cos(r) * y - np.sin(r) * S.ROD_Z, np.sin(r) * y + np.cos(r) * S.ROD_Z
        ux, uz = np.cos(p) * bx + np.sin(p) * bz, -np.sin(p) * bx + np.cos(p) * bz
        dx, dy, dz = ax - ux, y - by, az - uz
        k = (rod2 - c * c - dx * dx - dy * dy - dz * dz) / 2
        A, B = c * d * dx, c * dz
        rho = np.hypot(A, B)
        x = k / rho
        if np.any(np.abs(x) >= 0.999):
            return None
        phase, ac = np.arctan2(B, A), np.arccos(x)
        return phase, ac

    def angles(self, r, p):
        """(alpha_a, alpha_b) on the branch that has each crank at its built angle in the neutral pose; None if open."""
        out = []
        z = np.zeros(1)
        for i in (0, 1):
            n, g = self.alpha(i, z, z), self.alpha(i, r, p)
            if n is None or g is None:
                return None
            a0 = math.radians(self.m[i][5])
            br = min((1, -1), key=lambda b: abs(math.remainder(float(n[0][0] + b * n[1][0]) - a0, 2 * math.pi)))
            if abs(math.remainder(float(n[0][0] + br * n[1][0]) - a0, 2 * math.pi)) > 0.01:
                return None
            out.append(g[0] + br * g[1])
        return out

    def jac(self, r, p, h=1e-5):
        """(d a/d roll, d a/d pitch, d b/d roll, d b/d pitch) arrays, or None."""
        q = [self.angles(r + h, p), self.angles(r - h, p), self.angles(r, p + h), self.angles(r, p - h)]
        if any(x is None for x in q):
            return None
        w = lambda u, v: np.remainder(u - v + np.pi, 2 * np.pi) - np.pi  # noqa: E731
        return [w(q[j][i], q[j + 1][i]) / (2 * h) for i in (0, 1) for j in (0, 2)]


_R, _P = (np.radians(a.ravel()) for a in np.meshgrid(np.arange(-25, 26, 5.0), np.arange(-40, 41, 5.0)))
_l = np.array(LOADS, float)
_ql = np.radians(_l[:, 0]), np.radians(_l[:, 1])
_pp = np.radians(np.array(PUSH_OFF, float))


def motor_worst(legs):
    """(motor a, motor b): largest torque over LOADS, N m; None if the linkage does not close there."""
    J = legs.jac(*_ql)
    if J is None:
        return None
    a, c, b, d = J
    det = a * d - b * c
    if np.min(np.abs(det)) < 1e-6:
        return None
    tr, tp = _l[:, 2], _l[:, 3]
    return float(np.max(np.abs((d * tr - b * tp) / det))), float(np.max(np.abs((-c * tr + a * tp) / det)))


def pitch_speed(legs, p):
    """Pitch speed (rad/s) at roll 0 with the faster motor at rated speed."""
    J = legs.jac(np.zeros_like(p), p)
    return None if J is None else OMEGA / np.maximum(np.abs(J[1]), np.abs(J[3]))


def hold_worst(legs):
    """Smallest pure roll and pure pitch torque (N m) held at rated motor torque anywhere in the ankle range."""
    J = legs.jac(_R, _P)
    if J is None:
        return 0.0, 0.0
    a, c, b, d = J
    det = np.abs(a * d - b * c)
    return (float(np.min(S.MOTOR_NM * det / np.maximum(np.abs(d), np.abs(c)))),
            float(np.min(S.MOTOR_NM * det / np.maximum(np.abs(b), np.abs(a)))))


def static_penalty(m, heel):
    p = 0.0
    (_, ax, az, *_), (_, bx, bz, *_) = m
    p += max(0, 2 * S.R_M + S.MOTOR_GAP - math.hypot(ax - bx, az - bz))
    for _, x, z, *_, sx in m:
        p += max(0, S.R_K + S.R_M + S.KNEE_GAP - math.hypot(x, L - z)) + max(0, S.FOOT_GAP - S.foot_clear(x, z))
        p += max(0, S.HEEL + heel - sx) + max(0, sx - (S.TOE - heel))
    return p


def seg_point(px, pz, ax, az, bx, bz):
    """Distance from a point to segments (arrays)."""
    vx, vz = bx - ax, bz - az
    u = np.clip(((px - ax) * vx + (pz - az) * vz) / (vx * vx + vz * vz), 0, 1)
    return np.hypot(px - ax - u * vx, pz - az - u * vz)


def crank_clear(ax, az, tx, tz, y, knee):
    """Crank arm (pivot -> tips tx, tz over the ankle range) clear of the knee flange, knee strut, thigh beam and sole."""
    r = CRANK_R + 2
    if np.min(seg_point(0.0, L, ax, az, tx, tz)) < S.KNEE_FLANGE_R + r:
        return False
    u = np.linspace(0, 1, 9)[:, None]                       # points along the arm
    px, pz = ax + u * (tx - ax), az + u * (tz - az)
    dx, dz = np.maximum(np.maximum(STRUT[0] - px, px - STRUT[1]), 0), np.maximum(STRUT[2] - pz, 0)
    if np.min(np.hypot(dx, dz)) < r:
        return False
    for q in np.radians(np.arange(0, knee + 1, 10)):
        ex, ez = -math.sin(q), math.cos(q)
        if np.min(seg_point(px, pz, THIGH_FROM * ex, L + THIGH_FROM * ez, S.L_THIGH * ex, L + S.L_THIGH * ez)) < S.BEAM_X / 2 + r:
            return False
    # crank tip in the foot frame, against the sole's top face
    fx, fz = np.cos(_P) * tx - np.sin(_P) * tz, np.sin(_P) * tx + np.cos(_P) * tz
    z = -np.sin(_R) * y + np.cos(_R) * fz
    return not np.any((z < S.SOLE_TOP + r) & (fx > S.HEEL - r) & (fx < S.TOE + r))


def linkage_ok(m, legs, knee=110, rod_sf=2.5):
    """Closure, crank-rod angle, rod length and buckling, and crank clearances over the whole ankle range."""
    al = legs.angles(_R, _P)
    if al is None:
        return False
    for (_, ax, az, c, d, a0, sx), y, a in zip(m, (S.ROD_Y, -S.ROD_Y), al):
        t = math.radians(a0)
        rod = math.hypot(ax + d * c * math.cos(t) - sx, az + c * math.sin(t) - S.ROD_Z)
        tx, tz = ax + d * c * np.cos(a), az + c * np.sin(a)
        if rod < 40 or np.min(np.hypot(tx, tz - L)) < S.KNEE_FLANGE_R + S.BALL + 2:
            return False
        bz = np.sin(_R) * y + np.cos(_R) * S.ROD_Z
        ux, uz = np.cos(_P) * sx + np.sin(_P) * bz, -np.sin(_P) * sx + np.cos(_P) * bz
        cosv = ((tx - ax) * (ux - tx) + (tz - az) * (uz - tz)) / (c * rod)
        ang = np.degrees(np.arccos(np.clip(cosv, -1, 1)))
        if ang.min() < S.TX_RANGE[0] or ang.max() > S.TX_RANGE[1]:
            return False
        # rod buckling at peak motor torque and the worst crank-rod angle (S.rod_buckling)
        pcr = math.pi ** 2 * 200e3 * math.pi * (2 * S.ROD_R) ** 4 / 64 / rod ** 2
        if pcr * c * np.sin(np.radians(ang)).min() / (S.PEAK_NM * 1000) < rod_sf:
            return False
        if not crank_clear(ax, az, tx, tz, y, knee):
            return False
    return True


def design(v, dirs):
    ax, az, ca, aa, sa, bx, bz, cb, ab, sb = (float(x) for x in v)
    return [("a", ax, az, ca, dirs[0], aa, sa), ("b", bx, bz, cb, dirs[1], ab, sb)]


def cost(v, dirs, a):
    m = design(v, dirs)
    p = static_penalty(m, a.heel)
    if p > 0:
        return 2000 + p
    k = max(0, a.knee - S.knee_flex_limit(m, L)) + max(0, a.knee0 - knee_at_hip(m, 0, 2))
    if k > 0:
        return 1000 + k
    legs = Legs(m)
    if not linkage_ok(m, legs, a.knee, a.rod_sf):
        return 900
    w = motor_worst(legs)
    if w is None:
        return 800
    over = max(0, max(w) - S.MOTOR_NM / a.margin)
    over += max(0, a.hold - min(hold_worst(legs)))
    if over > 0:
        return 100 + over
    return -float(np.min(pitch_speed(legs, _pp)))


def describe(m):
    """Figures of a layout, from engine/ankle/rsu.py on a 2.5 deg grid (not the vectorised copy)."""
    ank = S.make_ankle(m)
    rep = ank.workspace_report(*S.REGION, (S.MOTOR_NM, S.MOTOR_NM), 2.5)
    w = [max(abs(ank.motor_torques(math.radians(r), math.radians(p), tr, tp)[i]) for r, p, tr, tp in LOADS) for i in (0, 1)]
    spd, cap = {}, {}
    roll = min(OMEGA / max(abs(J[0][0]), abs(J[1][0])) for r, p in ank.grid((-15, 15), (-30, 30), 5) for J in [ank.jacobian(r, p)])
    for p in (-40, -20, 0, 10, 20, 30, 40):
        J = ank.jacobian(0.0, math.radians(p))
        spd[p] = round(OMEGA / max(abs(J[0][1]), abs(J[1][1])), 1)
        cap[p] = round(ank.axis_capacity(0.0, math.radians(p), (S.PEAK_NM, S.PEAK_NM))[1])
    return {"motors": [[n, *(round(x, 1) for x in r)] for n, *r in m], "margin_a_b": [round(S.MOTOR_NM / x, 2) for x in w],
            "pitch_speed": spd, "roll_speed_min": round(roll, 1), "peak_pitch_nm": cap, "knee_thigh": S.knee_flex_limit(m, L),
            "knee_by_hip": {h: knee_at_hip(m, h) for h in (20, 10, 0, -10)},
            "hold_roll_pitch": [round(rep["min_roll_capacity_nm"]), round(rep["min_pitch_capacity_nm"])],
            "closes": rep["closes"], "crank_rod": rep["transmission_angle_deg"],
            "rod_SF": [r["SF"] for r in S.rod_buckling(m, ank)], "stud_to_edge": round(min(min(x[6] - S.HEEL, S.TOE - x[6]) for x in m), 1)}


def check():
    print("hip pitch: 2D first contact / CAD first contact")
    print({h: (knee_at_hip(V0, h) + 1, c) for h, c in CAD_V0.items()})
    ank, legs = S.make_ankle(V0), Legs(V0)
    J = legs.jac(_R, _P)
    worst = max(abs(x - y) for i, (r, p) in enumerate(zip(_R, _P))
                for x, y in zip((J[0][i], J[1][i], J[2][i], J[3][i]), sum(ank.jacobian(r, p), [])))
    print("largest Jacobian difference, vectorised against rsu.py:", f"{worst:.1e}")
    print("v0:", json.dumps(describe(V0)), "in limits:", linkage_ok(V0, legs))
    print("candidate:", json.dumps(describe(CANDIDATE)), "in limits:", linkage_ok(CANDIDATE, Legs(CANDIDATE)))


def main():
    from scipy.optimize import differential_evolution
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--margin", type=float, default=1.55, help="least ankle-motor margin on rated torque")
    ap.add_argument("--knee0", type=float, default=100, help="least knee flexion with the hip straight, deg")
    ap.add_argument("--knee", type=float, default=110, help="least knee flexion against the thigh, deg")
    ap.add_argument("--heel", type=float, default=10, help="least distance of a ball stud from the sole's end, mm")
    ap.add_argument("--hold", type=float, default=50, help="least roll and pitch torque held at rated anywhere, N m")
    ap.add_argument("--rod-sf", type=float, default=2.5, help="least rod buckling safety factor at peak torque")
    ap.add_argument("--dirs", default="all", help="crank directions of a,b such as -1,1 (default: all four)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--iter", type=int, default=250)
    a = ap.parse_args()
    if a.check:
        return check()
    pairs = list(itertools.product((1, -1), repeat=2)) if a.dirs == "all" else [tuple(int(x) for x in a.dirs.split(","))]
    for dirs in pairs:
        one = [(-110, 80), (80, 200), (35, 110), (-60, 60), (S.HEEL + a.heel, S.TOE - a.heel)]
        r = differential_evolution(cost, one * 2, args=(dirs, a), seed=a.seed, maxiter=a.iter, popsize=12, tol=1e-6,
                                   polish=False)
        out = {"margin": a.margin, "knee0": a.knee0, "hold": a.hold, "dirs": dirs, "seed": a.seed, "score": round(-r.fun, 2)}
        if r.fun < 0:
            out.update(describe(design(r.x, dirs)))
        print(json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
