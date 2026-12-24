"""The electrical model: motor current and input power from torque and speed, the torque-speed line at a given voltage, wire
resistance at temperature, and the battery and feed network solved together at every time step.

All parameters come from params.py (cited there). Calibration values from calibration.json replace the marked ones.
"""
from __future__ import annotations

import math

import numpy as np

import params as PR

RPM = 2 * math.pi / 60


# ----------------------------------------------------------------------------------------------------------------- motors
def phase_current(m: PR.Motor, torque):
    """Phase current, A rms, for output torque (N m): through the sheet's (torque, current) points, then on at the sheet's Kt."""
    t = np.abs(np.asarray(torque, float))
    pts = [(0.0, 0.0)] + sorted(m.current_points)
    tx, ix = np.array([p[0] for p in pts]), np.array([p[1] for p in pts])
    i = np.interp(t, tx, ix)
    beyond = t > tx[-1]
    scale = PR.motor_cal(m.id, "current_scale") or 1.0
    return scale * np.where(beyond, ix[-1] + (t - tx[-1]) / m.kt, i)


def r_line(m: PR.Motor) -> float:
    return PR.motor_cal(m.id, "r_line_ohm") or m.r_line


def no_load_w(m: PR.Motor) -> float:
    return PR.motor_cal(m.id, "no_load_w") or m.v_rated * m.no_load_a


def copper_factor(temp_c: float) -> float:
    a = PR.v(PR.CU_ALPHA)
    return (1 + a * (temp_c - 20)) / (1 + a * 5)          # sheet resistance taken at 25 C


def gear_eff(m: PR.Motor) -> float:
    """Drive/gear efficiency that makes the model match the sheet's rated-point efficiency (validate.py)."""
    if m.efficiency is None:
        return PR.motor_cal(m.id, "gear_eff") or PR.v(PR.RH25_GEAR_EFF)
    w = m.rated_rpm * RPM
    p_out = m.rated_nm * w
    p_in = p_out / m.efficiency
    other = 1.5 * m.rated_a ** 2 * m.r_line + m.v_rated * m.no_load_a * m.rated_rpm / m.no_load_rpm   # sheet values
    return min(1.0, p_out / (p_in - other))


def input_power(m: PR.Motor, torque, speed, winding_c=25.0, standby_w=None, fitted=True):
    """Electrical input power (W) of one motor, signed: negative when it sends power back to the bus.

    P = T w / eta_g (motoring) or T w (braking: gear loss ignored, which over-states regen: the safe side)
        + 1.5 I^2 R_line(T) + v_rated I_no_load |w| / w_no_load + standby."""
    torque, speed = np.asarray(torque, float), np.asarray(speed, float)
    standby = PR.v(PR.DRIVER_STANDBY_W) if standby_w is None else standby_w
    eta = gear_eff(m) if fitted else 1.0
    mech = torque * speed
    shaft = np.where(mech > 0, mech / eta, mech)
    i = phase_current(m, torque)
    cu = 1.5 * i ** 2 * r_line(m) * copper_factor(winding_c)
    nl = no_load_w(m) * np.minimum(np.abs(speed) / (m.no_load_rpm * RPM), 1.5)
    return shaft + cu + nl + standby


def line_torque(m: PR.Motor, speed, volts):
    """Torque available (N m) when pushing at |speed| with `volts` at the motor: straight lines through (0, peak), the rated
    point and (no-load speed, 0), speeds scaled by volts / v_rated. The same line as training/locomotion/motors.py, which
    knossos trained S3a against (no maker curve is published for these motors)."""
    s = np.maximum(np.nan_to_num(np.asarray(volts, float)), 1e-3) / m.v_rated
    w = np.abs(np.asarray(speed, float))
    w_r, w_0 = m.rated_rpm * RPM * s, m.no_load_rpm * RPM * s
    return np.where(w <= w_r, m.peak_nm + (m.rated_nm - m.peak_nm) * w / w_r,
                    np.maximum(m.rated_nm * (w_0 - w) / np.maximum(w_0 - w_r, 1e-9), 0.0))


# ----------------------------------------------------------------------------------------------------------------- servos
def sts3250_current(torque, speed):
    S = PR.STS3250
    t, w = np.abs(np.asarray(torque, float)), np.abs(np.asarray(speed, float))
    i = np.where(w > 0.05, PR.v(S["running_a"]), PR.v(S["idle_a"])) + t / PR.v(S["kt"])
    return np.minimum(i, PR.v(S["stall_a"]))


# ----------------------------------------------------------------------------------------------------------------- wires
def wire_r(awg: int, metres: float, temp_c: float = 20.0) -> float:
    r20 = PR.v(PR.AWG_MOHM_PER_M_20C)[awg] / 1000 * metres
    return r20 * (1 + PR.v(PR.CU_ALPHA) * (temp_c - 20))


def awg_of(wire: str) -> int:
    return int(wire.split("x")[1].split("AWG")[0])          # "2 x 12 AWG" -> 12


class Feed:
    """One fused feed from the power board: a trunk (route + slack, out and back) shared by its motors, then per motor its
    branch (branch_mm, same wire) and the motor's own lead where the repo gives one."""

    def __init__(self, row: dict, motor_ids: dict):
        self.name, self.fuse_a, self.wire = row["feed"], float(row["fuse_a"]), row["wire"]
        self.awg = awg_of(row["wire"])
        self.trunk_m = (row["route_mm"] + row["slack_mm"]) / 1000
        self.branch_m = row["branch_mm"] / 1000
        self.motors = [s.strip() for s in row["to"].split("+")]
        self.ids = {n: motor_ids[n] for n in self.motors}
        self.supply = None                                   # a Supply when the feed starts on the leg board

    def r_trunk(self, temp_c):
        return wire_r(self.awg, 2 * self.trunk_m, temp_c)

    def r_upstream(self, temp_c):
        """the supply pair's loop resistance in front of this feed (0 on the central board)"""
        return self.supply.r_loop(temp_c) if self.supply is not None else 0.0

    def r_branch(self, motor, temp_c):
        r = wire_r(self.awg, 2 * self.branch_m, temp_c) if len(self.motors) > 1 else 0.0
        lead = PR.v(PR.MOTOR_LEADS).get(self.ids[motor])
        if lead:
            r += wire_r(lead[1], 2 * lead[0], temp_c)
        return r


class Supply:
    """A fused supply pair from the central board to the leg board (humanoidCables.json kind "supply"): route + slack, out and
    back, shared by the leg-board feeds behind it."""

    def __init__(self, row: dict):
        self.name, self.fuse_a, self.wire = row["feed"], float(row["fuse_a"]), row["wire"]
        self.awg = awg_of(row["wire"])
        self.trunk_m = (row["route_mm"] + row["slack_mm"]) / 1000
        self.feeds: list = []

    @property
    def motors(self):
        return [m for f in self.feeds for m in f.motors]

    def r_loop(self, temp_c):
        return wire_r(self.awg, 2 * self.trunk_m, temp_c)


# ----------------------------------------------------------------------------------------------------------------- network
def pack_r(case: str) -> float:
    return PR.v(PR.CELLS_S) * PR.v(PR.CELL_R_MOHM[case]) / 1000 + PR.v(PR.PATH_R_MOHM) / 1000


def _feed_currents(f, v_board, p_motor, wire_c):
    """Currents of one feed at board voltage v_board (arrays). Constant-power motors: V I - R I^2 = P on each branch, the trunk
    shared. Where a branch cannot deliver its power (past the maximum-power point) it draws V/2R and is flagged."""
    r_t = f.r_trunk(wire_c)
    bad = np.zeros(v_board.shape, bool)
    if len(f.motors) == 1:                                   # one motor: trunk and branch in series, exact
        mname = f.motors[0]
        r = r_t + f.r_branch(mname, wire_c)
        p = p_motor[mname]
        disc = v_board ** 2 - 4 * r * p
        bad |= disc < 0
        i = (v_board - np.sqrt(np.maximum(disc, 0.0))) / (2 * r) if r > 0 else p / np.maximum(v_board, 1e-3)
        cur, i_tr = {mname: i}, i
    else:                                                    # shared trunk: fixed point on the trunk current
        i_tr = np.zeros_like(v_board)
        for _k in range(30):
            v_y = v_board - i_tr * r_t
            cur = {}
            for mname in f.motors:
                r_b, p = f.r_branch(mname, wire_c), p_motor[mname]
                disc = v_y ** 2 - 4 * r_b * p
                if _k == 29:
                    bad |= disc < 0
                cur[mname] = (v_y - np.sqrt(np.maximum(disc, 0.0))) / (2 * r_b) if r_b > 0 else p / np.maximum(v_y, 1e-3)
            i_tr = 0.5 * i_tr + 0.5 * sum(cur.values())
    v_y = v_board - i_tr * r_t
    vm = {mname: v_y - cur[mname] * f.r_branch(mname, wire_c) for mname in f.motors}
    return i_tr, cur, vm, bad


def solve_network(p_motor: dict, feeds: list, ocv: float, r_pack: float, wire_c: float, p_aux: np.ndarray, brake=None):
    """Battery (OCV behind r_pack) -> board -> feeds (trunk, branches) -> motors drawing p_motor[name] (W, signed, arrays over
    time) and the auxiliary loads p_aux (W, at the board). Solved at every time step for the board voltage by bisection
    between ocv/2 (about the pack's maximum-power point) and ocv + 30 V, keeping the upper (stable) solution. Steps with no
    stable solution (demand above what the pack and wires can deliver) are flagged in 'collapse'.
    brake = (v_on, r_ohm): a brake resistor switched across the board when it reaches v_on. Its hysteresis band (51-52 V) is
    shorter than a 2 ms step, so it is taken as a clamp at v_on: the resistor's average current is whatever holds the board
    there, up to v_on / r. Above that the board rises with the resistor fully on."""
    n = len(p_aux)
    direct = [f for f in feeds if getattr(f, "supply", None) is None]
    supplies = list({id(f.supply): f.supply for f in feeds if getattr(f, "supply", None) is not None}.values())

    def supply_current(sp, vb):
        """leg-board supply pair: fixed point on its current; returns (current, leg-board voltage, its feeds' results)"""
        r_s, i_s = sp.r_loop(wire_c), np.zeros_like(vb)
        for _k in range(30):
            v_l = vb - i_s * r_s
            i_s = 0.5 * i_s + 0.5 * sum(_feed_currents(f, v_l, p_motor, wire_c)[0] for f in sp.feeds)
        v_l = vb - i_s * r_s
        res = [_feed_currents(f, v_l, p_motor, wire_c) for f in sp.feeds]
        return sum(r[0] for r in res), v_l, res

    def total(vb, with_brake=True):
        i = p_aux / np.maximum(vb, 1e-3)
        for f in direct:
            i = i + _feed_currents(f, vb, p_motor, wire_c)[0]
        for sp in supplies:
            i = i + supply_current(sp, vb)[0]
        if brake is not None and with_brake:
            i = i + np.where(vb > brake[0], vb / brake[1], 0.0)
        return i

    lo, hi = np.full(n, 0.5 * ocv), np.full(n, ocv + 30.0)
    g = lambda vb: ocv - r_pack * total(vb) - vb
    collapse = g(lo) < 0
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        pos = g(mid) > 0
        lo, hi = np.where(pos, mid, lo), np.where(pos, hi, mid)
    vb = np.where(collapse, 0.5 * ocv, 0.5 * (lo + hi))
    out = {"i_motor": {}, "v_motor": {}, "i_feed": {}, "i_supply": {}, "v_leg": {}}
    i_pack = p_aux / vb
    done = [(f, _feed_currents(f, vb, p_motor, wire_c)) for f in direct]
    for sp in supplies:
        i_s, v_l, res = supply_current(sp, vb)
        out["i_supply"][sp.name], out["v_leg"][sp.name] = i_s, v_l
        i_pack = i_pack + i_s
        done += list(zip(sp.feeds, res))
    for f, (i_tr, cur, vm, bad) in done:
        collapse |= bad
        out["i_feed"][f.name] = i_tr
        out["i_motor"].update(cur)
        out["v_motor"].update(vm)
        if getattr(f, "supply", None) is None:
            i_pack = i_pack + i_tr
    i_brake = np.zeros(n)
    if brake is not None:
        on = vb >= brake[0] - 1e-6
        i_brake = np.where(on, np.clip((ocv - vb) / r_pack - i_pack, 0.0, vb / brake[1]), 0.0)
        i_pack = i_pack + i_brake
    out.update(v_board=vb, i_pack=i_pack, collapse=collapse, i_brake=i_brake)
    return out
