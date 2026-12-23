# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy"]
# ///
"""Run every electrical check and write results/findings.{json,md}, results/details.json and results/bringup.md.

    uv run tools/electrical/capture_zmp.py        # once: Daedalus's own walker traces (needs mujoco)
    uv run tools/electrical/run_all.py            # the checks (numpy only)
    uv run tools/electrical/run_all.py --check    # also exit 1 if a validation case is off
    uv run tools/electrical/run_all.py --s3a <dir> # recompute the S3a rows from demand.py's demand_full_<tag>.npz (else the committed ones)

Margin rule (owner, 23 Dec): pass needs margin >= 1.5 (current, heat, voltage room), or >= 2.0 where any input is an
assumption or approximate. Margin >= 1 but under the target is "marginal". Under 1 is "fail". No limit or no value: "unknown".
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402
import params as PR  # noqa: E402
import validate  # noqa: E402
import s3a  # noqa: E402

ROOT = HERE.parents[1]
RES = HERE / "results"
CABLES = json.loads((ROOT / "portal" / "src" / "data" / "humanoidCables.json").read_text())
SPEC = json.loads((ROOT / "spec" / "examples" / "humanoid_streamlined.robot.json").read_text())
S3A = json.loads((HERE / "demand_s3a_summary.json").read_text())

# Battery and temperature cases. Hot: wires and windings at 100 C. Cold: cold cells, cold copper.
CASES = {
    "full_fresh_cool": dict(ocv=PR.v(PR.V_FULL), cell="fresh", wire_c=20.0, wind_c=25.0, about="50.4 V full, fresh cells, copper 20 C (regen worst)"),
    "low_fresh_hot": dict(ocv=PR.v(PR.V_LOW), cell="fresh", wire_c=100.0, wind_c=100.0, about="40 V low, fresh cells, copper 100 C"),
    "low_aged_hot": dict(ocv=PR.v(PR.V_LOW), cell="aged", wire_c=100.0, wind_c=100.0, about="40 V low, aged cells (1.5x R), copper 100 C"),
    "low_cold": dict(ocv=PR.v(PR.V_LOW), cell="cold", wire_c=20.0, wind_c=25.0, about="40 V low, cold cells (2.5x R), copper 20 C"),
}
WALKS = ["0.50", "0.67"]      # walker traces that stay up; 0.90 falls at 3.15 s and is used as the fall case
FINDINGS: list[dict] = []
DETAILS: dict = {}


def verdict(value, limit, inputs, kind="max", note="", item="", group="", confidence=None, source=""):
    """kind 'max': value must stay under limit (margin = limit/value). 'min': value must stay over limit (margin = value/limit)."""
    approx = any(k in ("assumption", "approximate") for k in inputs)
    target = 2.0 if approx else 1.5
    if value is None or limit is None or (isinstance(value, float) and not math.isfinite(value)):
        margin, status = None, "unknown"
    else:
        margin = (limit / value if value > 0 else math.inf) if kind == "max" else (value / limit if limit > 0 else math.inf)
        status = "pass" if margin >= target else "marginal" if margin >= 1.0 else "fail"
    if "unknown" in inputs and status != "fail":
        status = "unknown"
    if confidence is None:
        confidence = "low" if "unknown" in inputs or "assumption" in inputs else "medium" if approx or "summary" in inputs else "high"
    row = dict(group=group, item=item, value=_r(value), limit=_r(limit), margin=_r(margin), target=target, status=status,
               confidence=confidence, inputs=sorted(set(inputs)), source=source, note=note)
    FINDINGS.append(row)
    return row


def _r(x):
    if x is None:
        return None
    if isinstance(x, (int, float, np.floating)):
        x = float(x)
        return None if not math.isfinite(x) else round(x, 3 if abs(x) < 10 else 1)
    return x


def kinds_of(*ps):
    return [p.kind for p in ps]


# ------------------------------------------------------------------------------------------------------------------ demand
def load_trace(speed):
    f = RES / f"traces_zmp_{speed}.npz"
    if not f.exists():
        return None
    d = np.load(f)
    return dict(t=d["t"], motors=[str(x) for x in d["motors"]], ids=[str(x) for x in d["actuators"]],
                torque=d["motor_torque"].astype(float), speed=d["motor_speed"].astype(float), fell=float(d["fell"]),
                source=str(d["source"]))


def motor_power(tr, case, v_motor=None):
    """Per MyActuator motor: the torque the driver can give (clipped at the motor's peak, and when pushing at its torque-speed
    line at the voltage it sees), and its input power. Servo currents. The walker's position actuators know no back-EMF, so
    without the line clip they would ask for more power than any motor can give."""
    p, clipped, servo_i, line_cut = {}, {}, {}, {}
    for k, (n, mid) in enumerate(zip(tr["motors"], tr["ids"])):
        T, W = tr["torque"][:, k], tr["speed"][:, k]
        if mid in PR.MOTORS:
            m = PR.MOTORS[mid]
            clipped[n] = float((np.abs(T) > m.peak_nm).mean())
            Tc = np.clip(T, -m.peak_nm, m.peak_nm)
            volts = case["ocv"] if v_motor is None else np.nan_to_num(v_motor[n], nan=0.5 * case["ocv"])
            cap = M.line_torque(m, W, volts)
            push = Tc * W > 0
            line_cut[n] = float((push & (np.abs(Tc) > cap)).mean())
            Tc = np.where(push, np.sign(Tc) * np.minimum(np.abs(Tc), cap), Tc)
            p[n] = M.input_power(m, Tc, W, winding_c=case["wind_c"])
        elif mid == "feetech-sts3250":
            servo_i[n] = M.sts3250_current(T, W)
    return p, clipped, servo_i, line_cut


def aux_power(servo_i):
    """Loads other than the motors, as battery power (W): 12 V servos through a converter, the computer, USB, relay coil."""
    eta = PR.v(PR.CONVERTER_EFF)
    i12 = sum(servo_i.values()) if servo_i else 0.0
    p12 = 12.0 * i12 / eta
    p_comp = PR.v(PR.COMPUTER_W)[1] / eta + PR.v(PR.USB_W) / eta
    p_coil = PR.v(PR.RELAY["coil"])[3] / eta
    return p12 + p_comp + p_coil, i12


def feeds():
    ids = {leg["motor_joint"]: leg["actuator"] for tr in SPEC["transmissions"] for leg in tr["legs"]}
    ids.update({j["name"]: j["actuator"] for j in SPEC["joints"] if j.get("actuator")})
    return [M.Feed(r, ids) for r in CABLES["cables"] if r["kind"] == "power"]


def run_case(tr, case_name):
    """Motor powers at the pack's open-circuit voltage, then again at the voltage each motor sees, network solved each time."""
    case = CASES[case_name]
    fs = feeds()
    vm, net = None, None
    for _ in range(3):
        p, clipped, servo_i, line_cut = motor_power(tr, case, vm)
        p_aux, i12 = aux_power(servo_i)
        p_aux = np.broadcast_to(p_aux, tr["t"].shape).astype(float)
        net = M.solve_network(p, fs, case["ocv"], M.pack_r(case["cell"]), case["wire_c"], p_aux)
        vm = net["v_motor"]
    net.update(p_motor=p, clipped=clipped, line_cut=line_cut, i12=i12, p_aux=p_aux, feeds=fs)
    return net


def window_rms(x, dt, seconds):
    """Largest RMS over any window of `seconds` (x without NaN)."""
    x = np.nan_to_num(np.asarray(x, float))
    w = max(1, int(round(seconds / dt)))
    if len(x) < w:
        return rms(x)
    c = np.convolve(x ** 2, np.ones(w) / w, "valid")
    return float(np.sqrt(c.max()))


def cell_kinds(cn):
    """kinds of the cell-resistance input for a case: fresh is the sheet's typical, aged and cold are our multiples of it"""
    return kinds_of(PR.CELL_R_MOHM[CASES[cn]["cell"]], PR.PATH_R_MOHM)


def mida_min_open_s(mult):
    """OptiFuse MIDA minimum opening time at a multiple of its rating (sheet table, log-log between points)"""
    tab = sorted((k, v[0]) for k, v in PR.v(PR.MAIN_FUSE_OPEN_S).items())
    if mult < tab[0][0]:
        return math.inf
    for (k0, t0), (k1, t1) in zip(tab, tab[1:]):
        if mult <= k1:
            f = math.log(mult / k0) / math.log(k1 / k0)
            return math.exp(math.log(t0) + f * (math.log(t1) - math.log(t0)))
    return tab[-1][1]


def main_fuse_ride_through(i, dt):
    """For each multiple on the MIDA table (150-500 %), the longest stretch above it vs the fuse's minimum opening time there.
    Returns (margin, worst multiple, longest stretch s, min opening s). Pulses are taken one at a time: repeated pulses heat the
    element more than one, which only the I2t curve (not printed) would capture."""
    best = (math.inf, None, 0.0, math.inf)
    i = np.nan_to_num(np.asarray(i, float))
    for k in (1.5, 2.0, 3.0, 5.0):
        run = _longest_run(i > k * PR.v(PR.MAIN_FUSE_A)) * dt
        t_min = mida_min_open_s(k)
        m = t_min / run if run > 0 else math.inf
        if m < best[0] or best[1] is None:
            best = (m, k, run, t_min)
    return best


def coil_dip(v_board, collapse, dt):
    """longest stretch (s) with the bus under the coil supply's 17 V switch-off, collapsed steps counted as under it"""
    off = PR.v(PR.COIL_SUPPLY_UVLO)[1]
    return _longest_run(np.asarray(collapse) | (np.nan_to_num(v_board, nan=0.0) < off)) * dt


def coil_supply_row(dip_s, v_min, item, group, source, inputs, extra=""):
    """DDR-15L-12: a dip under 17 V shorter than its 16 ms hold-up is ridden through; a longer one stops the 12 V, the relay
    drops, and the supply needs 120 ms setup + 85 ms rise before the relay can close again."""
    hold = PR.v(PR.COIL_SUPPLY_HOLDUP_MS)
    off = PR.v(PR.COIL_SUPPLY_UVLO)[1]
    setup, rise = PR.v(PR.COIL_SUPPLY_START_MS)
    if dip_s <= 0:
        return verdict(v_min, off, inputs, kind="min", item=item, group=group, source=source,
                       note=f"lowest {v_min:.1f} V against the DDR-15L-12's {off:.0f} V switch-off (sheet; on again at 18 V). {extra}")
    return verdict(hold, dip_s * 1000, inputs + ["approximate"], kind="min", item=item + " (value = hold-up ms, limit = longest dip ms)", group=group, source=source,
                   note=f"the bus is under {off:.0f} V (or collapsed) for up to {dip_s*1000:.0f} ms; the sheet's hold-up is {hold:.0f} ms at full load (longer at the coil's 5.5 W). "
                        f"Past it the 12 V stops, the relay drops mid-step, and restarting takes {setup:.0f} ms + {rise:.0f} ms. {extra}")


def rms(x):
    return float(np.sqrt(np.nanmean(np.square(x))))


# ------------------------------------------------------------------------------------------------------------ 1 battery
def check_battery(runs):
    bat_in = kinds_of(PR.CELL_R_MOHM["fresh"], PR.PATH_R_MOHM)
    out = {}
    for sp in WALKS:
        for cn in CASES:
            n = runs[(sp, cn)]
            ok = ~n["collapse"]                    # statistics over steps with a stable solution; collapse reported apart
            ip, vb = n["i_pack"][ok], n["v_board"][ok]
            dt = float(np.diff(TRACES[sp]["t"]).mean())
            out[f"{sp}/{cn}"] = dict(i_pack_peak=float(np.nanmax(ip)), i_pack_rms_1s=window_rms(ip, dt, 1.0), i_pack_rms=rms(ip), i_pack_mean=float(np.nanmean(ip)),
                                     i_pack_min=float(np.nanmin(ip)), v_board_min=float(np.nanmin(vb)), v_board_max=float(np.nanmax(vb)),
                                     sag_peak=float(case_sag(cn, ip)), r_pack=M.pack_r(CASES[cn]["cell"]),
                                     collapse_pct=float(100 * n["collapse"].mean()),
                                     line_cut_pct_max=float(100 * max(n["line_cut"].values())))
    DETAILS["battery"] = out
    worst = max(out.values(), key=lambda r: r["i_pack_peak"])
    src = "Daedalus walker traces (sim/walk_zmp.py, 0.67 m/s; harder on the legs than S3a), network solved per 2 ms step"
    w67 = {cn: out[f"0.67/{cn}"] for cn in CASES}
    for cn in ("full_fresh_cool", "low_fresh_hot"):
        r = w67[cn]
        verdict(r["i_pack_rms_1s"], PR.v(PR.CELL_MAX_A), ["sheet", "repo", "approximate"], item=f"Pack worst 1 s RMS current vs 60 A continuous cell rating (walk 0.67 m/s, {CASES[cn]['about']})",
                group="1 Battery", source=src, note=f"whole-walk RMS {r['i_pack_rms']:.1f} A; millisecond peaks {r['i_pack_peak']:.0f} A go against the P50B pulse rating, which is not in the repo")
        verdict(r["i_pack_rms"], PR.v(PR.MAIN_FUSE_A), ["sheet", "repo", "approximate"], item=f"Pack RMS current vs 50 A main fuse rating (walk 0.67 m/s, {CASES[cn]['about']})", group="1 Battery", source=src,
                note=f"peaks {r['i_pack_peak']:.0f} A for milliseconds: see the MIDA ride-through rows (3 Fuses)")
    for sp in WALKS:
        for cn in CASES:
            r = out[f"{sp}/{cn}"]
            if r["collapse_pct"] > 0:
                FINDINGS.append(dict(group="1 Battery", item=f"Bus collapse: demand above what the pack can deliver (walk {sp} m/s, {CASES[cn]['about']})",
                                     value=_r(r["collapse_pct"]), limit=0.0, margin=0.0, target=2.0, status="fail", confidence="low",
                                     inputs=cell_kinds(cn) + ["approximate"], source=src.replace("0.67", sp),
                                     note=f"{r['collapse_pct']:.2f} % of 2 ms steps (value, in %) have no stable board voltage: the peak power asked for is more than "
                                          f"{CASES[cn]['ocv']:.1f} V across {r['r_pack']*1000:.0f} mOhm can give. On the robot the motors would sag under 20 V and drop out. "
                                          "Depends on the cell resistance (sheet typical, or our multiple of it) and on the walker's demand (harder than S3a)."))
    for cn in ("low_fresh_hot", "low_aged_hot", "low_cold"):
        r = w67[cn]
        if r["collapse_pct"] > 0:
            continue
        verdict(r["v_board_min"], PR.v(PR.MOTOR_V_MIN), cell_kinds(cn) + ["approximate"], kind="min",
                item=f"Lowest board voltage, walk 0.67 m/s, {CASES[cn]['about']}", group="1 Battery", source=src,
                note=f"peak {r['i_pack_peak']:.1f} A, RMS {r['i_pack_rms']:.1f} A, sag {r['sag_peak']:.1f} V across {r['r_pack']*1000:.0f} mOhm. Limit: the motors' 20 V minimum. Cell resistance: P50B sheet typical 12.8 mOhm (fresh), our 1.5x / 2.5x for aged / cold.")
    return out


def case_sag(cn, ip):
    return float(np.nanmax(ip) * M.pack_r(CASES[cn]["cell"]))


# ------------------------------------------------------------------------------------------------------------ 2 motors
def check_motors(runs):
    out = {}
    tr = TRACES["0.67"]
    n = runs[("0.67", "low_fresh_hot")]
    ok = ~n["collapse"]
    for k, (name, mid) in enumerate(zip(tr["motors"], tr["ids"])):
        if mid not in PR.MOTORS:
            continue
        m = PR.MOTORS[mid]
        T = np.clip(tr["torque"][ok, k], -m.peak_nm, m.peak_nm)
        W = tr["speed"][ok, k]
        i = M.phase_current(m, T)
        vm = n["v_motor"][name][ok]
        push = T * W > 0
        avail = M.line_torque(m, W, vm)
        short = np.where(push, np.abs(T) / np.maximum(avail, 1e-6), 0)
        out[name] = dict(actuator=mid, t_rms=rms(T), t_peak=float(np.abs(T).max()), i_rms=rms(i), i_peak=float(i.max()),
                         v_motor_min=float(np.nanmin(vm)), over_line_pct=float(100 * (short > 1.0).mean()),
                         demanded_over_peak_pct=100 * n["clipped"][name], line_cut_pct=100 * n["line_cut"][name])
    DETAILS["motors_walker_0.67_low_fresh_hot"] = out
    src_w = "Daedalus walker 0.67 m/s (not S3a), 40 V fresh pack, copper 100 C, collapsed steps left out; torque clipped at the motor's peak and line"
    for name, r in sorted(out.items()):
        m = PR.MOTORS[r["actuator"]]
        verdict(r["i_rms"], m.rated_a, ["sheet", "approximate"], item=f"{name}: RMS phase current vs rated (walker 0.67 m/s)", group="2 Motors (walker)",
                source=src_w, note=f"{r['actuator']}: RMS torque {r['t_rms']:.1f} N m vs rated {m.rated_nm}; demand over peak {r['demanded_over_peak_pct']:.1f} % of the time; "
                f"walker asked for more than the line allows {r['line_cut_pct']:.1f} % of the time (clipped); lowest motor voltage {r['v_motor_min']:.1f} V")
    # S3a summaries: the policy that will walk the robot.
    s3 = S3A["course_motors"]
    nn = runs[("0.67", "low_fresh_hot")]
    okk = ~nn["collapse"]
    worst_drop = max(float(np.nanmax((nn["v_board"] - nn["v_motor"][nm])[okk])) for nm in s3)
    v_mot_40 = PR.v(PR.V_LOW) - worst_drop
    res = {}
    for name, r in s3.items():
        m = PR.MOTORS[r["actuator"]]
        res[name] = {}
        verdict(r["peak_nm"], m.peak_nm, ["sheet", "summary"], item=f"{name}: S3a peak torque vs motor peak", group="2 Motors (S3a)",
                source=S3A["_source"], note=f"{r['actuator']}; phase current at that torque {float(M.phase_current(m, r['peak_nm'])):.1f} A vs sheet {m.peak_a or 'n/a'} A at peak")
        if r["rms_nm"] is not None:
            verdict(float(M.phase_current(m, r["rms_nm"])), m.rated_a, ["sheet", "summary"], item=f"{name}: S3a RMS phase current vs rated",
                    group="2 Motors (S3a)", source=S3A["_source"], note=f"RMS torque {r['rms_nm']} N m vs rated {m.rated_nm}")
        else:
            row = verdict(float(M.phase_current(m, r["p99_nm"])), m.rated_a, ["sheet", "summary"], item=f"{name}: S3a p99 phase current vs rated (no RMS logged; p99 >= RMS)",
                          group="2 Motors (S3a)", source=S3A["_source"], note=f"p99 torque {r['p99_nm']} N m vs rated {m.rated_nm}: an upper bound on RMS")
            if row["status"] != "pass":
                row["status"] = "unknown"
                row["note"] += ". The bound does not settle it: needs S3a's RMS (demand.py traces)"
    # speed against the line at 40 V less the worst feed drop, and against sheet note 2 (above rated voltage keep under rated speed)
    for case, d in S3A["walk_speed_cases"].items():
        volts = 48.0 if case.startswith("48") else 40.0
        for name, wpk in d["peak_speed_rad_s"].items():
            mid = s3[name]["actuator"] if name in s3 else "myactuator-x8-120"
            m = PR.MOTORS[mid]
            w0 = m.no_load_rpm * M.RPM * (volts - worst_drop) / m.v_rated
            if case in ("40V_1.5", "48V_1.5"):
                verdict(wpk, w0, ["sheet", "summary"], item=f"{name}: S3a peak speed vs no-load speed at {volts:.0f} V less {worst_drop:.1f} V feed drop (walk {d['speed_m_s']} m/s)",
                        group="2 Motors (S3a)", source=S3A["_source"], note=f"over no-load {d['over_no_load_pct'][name]} % of the time in knossos's run. Past no-load speed the motor gives no pushing torque and its "
                        "back-EMF exceeds the bus, so it brakes and sends current back (knossos README: about 0.4 V over a 48 V bus, small)")
    for name in ("knee_left", "knee_right"):
        m = PR.MOTORS["myactuator-x10-200"]
        wpk = max(S3A["walk_speed_cases"][c]["peak_speed_rad_s"][name] for c in S3A["walk_speed_cases"] if c.startswith("48"))
        verdict(wpk, m.rated_rpm * M.RPM, ["sheet", "summary"], item=f"{name}: S3a peak speed vs rated speed when the pack is above 48 V (sheet note 2)",
                group="2 Motors (S3a)", source=S3A["_source"],
                note="X10-200 sheet note 2: above the rated 48 V the speed must not exceed the rated 74 rpm (7.75 rad/s). A pack charged over 48 V (49.2 everyday, 50.4 full) puts the knee above 48 V.")
    DETAILS["s3a_v_motor_used"] = v_mot_40
    return out


# ------------------------------------------------------------------------------------------------------------ 3 wires, fuses
def check_wires(runs):
    out = {}
    hot = runs[("0.67", "low_fresh_hot")]
    ok = ~hot["collapse"]
    od, h = PR.v(PR.WIRE_OD_MM), PR.v(PR.CONVECTION_H)
    allow = PR.v(PR.WIRE_MAX_C) - PR.v(PR.AMBIENT_C)
    dt = float(np.diff(TRACES["0.67"]["t"]).mean())
    for f in hot["feeds"]:
        i = np.nan_to_num(hot["i_feed"][f.name][ok])
        i_rms, i_pk = rms(i), float(np.abs(i).max())
        r_per_m = M.wire_r(f.awg, 1.0, 100.0)
        dT = i_rms ** 2 * r_per_m / (h * math.pi * od[f.awg] / 1000)
        over = np.abs(i) > f.fuse_a
        runs_over = _longest_run(over) * dt
        # worst 100 ms I2t
        win = max(1, int(round(0.1 / dt)))
        i2t = float(np.convolve(i ** 2, np.ones(win), "valid").max() * dt)
        drop = max(float(np.nanmax((hot["v_board"] - hot["v_motor"][mn])[ok])) for mn in f.motors)
        out[f.name] = dict(wire=f.wire, fuse_a=f.fuse_a, trunk_m=f.trunk_m, branch_m=f.branch_m, i_rms=i_rms, i_peak=i_pk,
                           drop_peak_v=drop, dT_steady=dT, time_over_rating_s=runs_over, i2t_100ms=i2t,
                           r_loop_100c=f.r_trunk(100) + max(f.r_branch(mn, 100) for mn in f.motors))
    DETAILS["feeds_walker_0.67_low_fresh_hot"] = out
    src = "walker 0.67 m/s, 40 V fresh pack, copper 100 C, collapsed steps left out"
    heat_in = kinds_of(PR.WIRE_OD_MM, PR.CONVECTION_H, PR.AMBIENT_C, PR.WIRE_MAX_C) + ["approximate"]
    for name, r in out.items():
        verdict(math.sqrt(r["dT_steady"]), math.sqrt(allow), heat_in, item=f"Feed {name} ({r['wire']}): steady heating, current margin", group="3 Wires",
                source=src, note=f"RMS {r['i_rms']:.1f} A -> {r['dT_steady']:.1f} C rise vs {allow:.0f} C allowed (105 C cable in 40 C air; cable not chosen). "
                f"Margin shown on current (sqrt of the heat ratio {allow / max(r['dT_steady'], 1e-9):.1f}x)")
        verdict(r["drop_peak_v"], PR.v(PR.V_LOW) - PR.v(PR.MOTOR_V_MIN), ["physics", "repo", "approximate"], item=f"Feed {name}: peak voltage drop board->motor",
                group="3 Wires", source=src, note=f"{r['drop_peak_v']:.2f} V at {r['i_peak']:.1f} A peak, loop {r['r_loop_100c']*1000:.0f} mOhm at 100 C. Limit: room between 40 V and the motors' 20 V minimum")
        st = verdict(r["i_rms"], r["fuse_a"], ["repo", "unknown"], item=f"Feed {name}: RMS current vs {r['fuse_a']:.0f} A fuse", group="3 Fuses", source=src,
                     note=f"peak {r['i_peak']:.1f} A; over the rating for at most {r['time_over_rating_s']*1000:.0f} ms at a time; worst 100 ms I2t {r['i2t_100ms']:.0f} A2s. "
                     "Trip verdict needs the Littelfuse 997 curve (not in the repo)")
    # Fault coordination: bolted fault at the motor end of each feed.
    rows = {}
    for cn in ("full_fresh_cool", "low_cold"):
        c = CASES[cn]
        for f in hot["feeds"]:
            r = M.pack_r(c["cell"]) + f.r_trunk(c["wire_c"]) + max(f.r_branch(mn, c["wire_c"]) for mn in f.motors)
            i_f = c["ocv"] / r
            rows[f"{cn}/{f.name}"] = dict(i_fault=i_f, x_branch=i_f / f.fuse_a, x_main=i_f / PR.v(PR.MAIN_FUSE_A))
    DETAILS["fault_currents"] = rows
    lo = min(rows.values(), key=lambda r: r["x_branch"])
    hi = max(rows.values(), key=lambda r: r["i_fault"])
    t_main = mida_min_open_s(lo["x_main"])
    lo["main_min_open_s"] = t_main
    verdict(lo["x_branch"], None, ["repo", "assumption", "sheet", "unknown"], item="Fault on one feed: branch fuse clears before the 50 A main", group="3 Fuses",
            source="bolted fault at the motor end; cold pack (our 2.5x of the sheet's cell resistance)",
            note=f"weakest case: {lo['i_fault']:.0f} A = {lo['x_branch']:.1f}x the branch fuse and {lo['x_main']:.2f}x the main. The MIDA-50A (sheet) needs at least "
                 f"{t_main:.1f} s to open there, so the branch fuse must clear {lo['i_fault']:.0f} A in well under that. Its curve is the Littelfuse 997 sheet, "
                 "which the maker's site refused (403): still unknown")
    verdict(hi["i_fault"], 1000.0, ["repo", "sheet"], item="Largest fault current vs branch fuse breaking capacity (1 kA at 58 V DC)", group="3 Fuses",
            source="full fresh pack, short at a feed", note="Littelfuse 997 MINI 58V breaks 1 kA (humanoidParts.ts; its own sheet refused, 403)")
    r_short = M.pack_r("fresh")
    i_short = CASES["full_fresh_cool"]["ocv"] / r_short
    DETAILS["pack_short_a"] = i_short
    verdict(i_short, PR.v(PR.MAIN_FUSE_BREAK_A), ["sheet", "assumption"], item="Short right after the main fuse vs the MIDA's 1 kA interrupting rating at 58 V DC", group="3 Fuses",
            source="50.4 V across the pack alone (12 x 12.8 mOhm sheet + 12 mOhm path, assumed)",
            note=f"{i_short:.0f} A. The MIDA sheet gives 1000 A at 58 V DC (2000 A only at 32 V DC): humanoidParts.ts's '2 kA at 58 V' should read 1 kA")
    # Main fuse ride-through on the walker's pack current (sheet's minimum opening times)
    for cn in ("full_fresh_cool", "low_fresh_hot", "low_cold"):
        n = runs[("0.67", cn)]
        m_, k, run, tmin = main_fuse_ride_through(n["i_pack"][~n["collapse"]], dt)
        DETAILS.setdefault("main_fuse_ride_through", {})[f"walker_0.67/{cn}"] = dict(margin=m_, multiple=k, longest_s=run, min_open_s=tmin)
        verdict(tmin, run, cell_kinds(cn) + ["sheet", "approximate"], kind="min", item=f"Main fuse MIDA-50A rides through the walker's peaks (walk 0.67 m/s, {CASES[cn]['about']}) "
                "(value = min opening s, limit = longest stretch s)", group="3 Fuses", source="walker 0.67 m/s, collapsed steps left out; OptiFuse MIDA Rev N opening times",
                note=f"tightest at {k*100:.0f} % of 50 A: above it for {run*1000:.0f} ms at most, the fuse needs at least {tmin:.2f} s there. "
                     "Pulses taken one at a time; repeated pulses heat it more (no I2t on the sheet); derating above 25 C not applied")
    return out


def _longest_run(mask):
    best = cur = 0
    for x in mask:
        cur = cur + 1 if x else 0
        best = max(best, cur)
    return best


# ------------------------------------------------------------------------------------------------------------ 4 relay, pre-charge
def check_relay(runs):
    c_uf = PR.v(PR.BUS_CAP_UF)
    extra = PR.v(PR.MOTOR_INPUT_CAP_UF)
    c = (c_uf + (extra or 0)) * 1e-6
    v = PR.v(PR.V_FULL)
    rows = {}
    for r in (22.0, 47.0, 100.0):
        tau = r * c
        rows[f"{r:.0f} Ohm"] = dict(t95_ms=3 * tau * 1000, t99_ms=4.6 * tau * 1000, p_peak_w=v * v / r, energy_j=0.5 * c * v * v)
    DETAILS["precharge_per_1000uF"] = rows
    r_src = M.pack_r("fresh")
    inrush = v / r_src
    verdict(0.5 * c * v * v, None, ["repo", "unknown"], item="Pre-charge resistor energy per charge (1000 uF board cap only)", group="4 Relay",
            source="E = C V^2 / 2, any R", note=f"{0.5 * c * v * v:.2f} J at 50.4 V, plus the motors' own input capacitance (unknown, bench B5). Times for 22/47/100 Ohm to 95 %: "
            + ", ".join(f"{k} {x['t95_ms']:.0f} ms" for k, x in rows.items()) + " (per 1000 uF)")
    verdict(inrush, None, ["repo", "assumption", "unknown"], item="Inrush into the bus capacitors if the relay closes without pre-charge", group="4 Relay",
            source="V / pack resistance (capacitor ESR and wiring inductance lower it)", note=f"up to {inrush:.0f} A, limited by the pack only. The LEV100's capacitive make rating is not in the repo")
    n = runs[("0.67", "low_fresh_hot")]
    ok = ~n["collapse"]
    verdict(rms(n["i_pack"][ok]), PR.v(PR.RELAY["rated_a"]), ["repo", "approximate"], item="Relay continuous current (pack RMS, walk 0.67 m/s, 40 V) vs 100 A", group="4 Relay",
            source="walker 0.67 m/s, collapsed steps left out", note=f"peaks reach {np.nanmax(n['i_pack'][ok]):.0f} A for milliseconds; the 100 A is a continuous rating, the LEV100's short-time rating is not in the repo")
    FINDINGS.append(dict(group="4 Relay", item="Pre-charge sequencing: what holds the relay open until the bus is charged", value=None, limit=None, margin=None, target=1.5,
                         status="unknown", confidence="high", inputs=["repo"], source="humanoidWiring.ts STOP and POWER",
                         note="The stop button sits directly in the coil circuit, so releasing it closes the relay at once. At power-on the DDR-15L-12's own start "
                              f"({PR.v(PR.COIL_SUPPLY_START_MS)[0]:.0f} ms setup + {PR.v(PR.COIL_SUPPLY_START_MS)[1]:.0f} ms rise, sheet) delays the first close by about 0.2 s, "
                              "but not after a stop is released, since the supply stays on. Nothing in the plan delays the close until "
                              "the pre-charge resistor has charged the bus. A design item: a delay (timer relay or a small controller) between the button and the coil, "
                              "and a pre-charge path that does not keep the motor line live while stopped."))
    FINDINGS.append(dict(group="4 Relay", item="Relay contact rating at 48 V DC (make, break, capacitive inrush) and coil drop-out", value=None, limit=None, margin=None,
                         target=1.5, status="unknown", confidence="low", inputs=["unknown"], source="TE LEV100A4ANG sheet not in the repo", note="read the TE sheet"))
    return rows


# ------------------------------------------------------------------------------------------------------------ 5 regeneration
def check_regen(runs):
    out = {}
    c = PR.v(PR.BUS_CAP_UF) * 1e-6
    v0 = PR.v(PR.V_FULL)
    for key in [("0.50", "full_fresh_cool"), ("0.67", "full_fresh_cool"), ("0.90", "full_fresh_cool")]:
        n = runs[key]
        ip = n["i_pack"]
        dt = float(np.diff(TRACES[key[0]]["t"]).mean())
        p_net = np.nan_to_num(sum(n["p_motor"].values())) + n["p_aux"]
        # energy of the worst stretch of net regeneration (consecutive negative net power)
        e_worst, e = 0.0, 0.0
        for p in p_net:
            e = e + (-p * dt) if p < 0 else 0.0
            e_worst = max(e_worst, e)
        out[key[0]] = dict(regen_peak_w=float(max(0.0, -p_net.min())), regen_peak_a=float(max(0.0, -np.nanmin(ip))), v_board_max=float(np.nanmax(n["v_board"])),
                           worst_event_j=e_worst, v_if_isolated=math.sqrt(v0 ** 2 + 2 * e_worst / c),
                           fell=TRACES[key[0]]["fell"])
    DETAILS["regen"] = out
    w = out["0.67"]
    verdict(w["v_board_max"], PR.v(PR.MOTOR_V_MAX), ["repo", "sheet", "assumption"], item="Bus voltage during braking, battery taking the charge (walk 0.67 m/s, 50.4 V full)",
            group="5 Regen", source="walker 0.67 m/s", note=f"regen peak {w['regen_peak_a']:.1f} A into the pack raises it to {w['v_board_max']:.2f} V. Margin is on the room left: (55-50.4)/(V-50.4) shown as value/limit of the rise",
            kind="max")
    FINDINGS[-1]["value"], FINDINGS[-1]["limit"] = _r(w["v_board_max"] - v0), _r(PR.v(PR.MOTOR_V_MAX) - v0)
    rise_m = (PR.v(PR.MOTOR_V_MAX) - v0) / max(w["v_board_max"] - v0, 1e-9)
    FINDINGS[-1]["margin"] = _r(rise_m)
    FINDINGS[-1]["status"] = "pass" if rise_m >= 2 else "marginal" if rise_m >= 1 else "fail"
    FINDINGS[-1]["item"] += " (value/limit = rise above 50.4 V)"
    fall = out["0.90"]
    verdict(fall["v_board_max"], PR.v(PR.MOTOR_V_MAX), ["repo", "sheet", "assumption", "approximate"], item="Bus voltage during a fall, battery taking the charge (walker falls at 0.90 m/s, 50.4 V full)",
            group="5 Regen", source="walker 0.90 m/s trace (falls at 3.15 s), network solved with negative motor power",
            note=f"regen peak {fall['regen_peak_a']:.1f} A ({fall['regen_peak_w']:.0f} W) through {M.pack_r('fresh')*1000:.0f} mOhm lifts the bus to {fall['v_board_max']:.1f} V even with the pack "
                 "taking charge: over the motors' 55 V. Brake resistor needed at full charge; at 49.2 V (everyday charge) the rise is the same")
    for sp, r in (("0.67", w), ("0.90", fall)):
        verdict(r["regen_peak_a"], PR.v(PR.CELL_MAX_CHARGE_A), ["sheet", "approximate"], item=f"Regen current into a full pack vs the P50B 25 A maximum charge ({'fall' if r['fell'] > 0 else 'walk'} {sp} m/s, 50.4 V)",
                group="5 Regen", source=f"walker {sp} m/s", note=f"{r['regen_peak_a']:.1f} A peak for milliseconds. Sheet: 25 A maximum (70 C cut-off), 5 A standard. "
                "At 100 % charge the battery board may refuse charge entirely: then the isolated-bus rows apply")
    for sp in ("0.67", "0.90"):
        r = out[sp]
        verdict(r["v_if_isolated"], PR.v(PR.MOTOR_V_MAX), ["repo", "sheet", "approximate"], item=f"Bus voltage if the pack cannot take regen (BMS charge cut or relay open), 1000 uF only, worst braking stretch ({'fall' if r['fell'] > 0 else 'walk'} {sp} m/s)",
                group="5 Regen", source="energy of the worst stretch of net regeneration into C", note=f"{r['worst_event_j']:.2f} J into 1000 uF from 50.4 V. A brake resistor (or a pack that always takes charge) is required")
    p_brake = max(r["regen_peak_w"] for r in out.values())
    von = PR.v(PR.BRAKE_ON_V)
    DETAILS["brake_resistor"] = dict(peak_regen_w=p_brake, r_max_ohm=von ** 2 / max(p_brake, 1), at_v=von,
                                     note="R at most V_on^2 / P_peak so the resistor alone holds the bus at V_on with the pack off; the average power is far lower (see regen events)")
    # Stop with damping while the relay is open
    tr = TRACES["0.67"]
    kd = PR.v(PR.STOP["damp_kd"])
    w_abs = np.abs(tr["speed"])
    t_star = int(np.argmax(w_abs.sum(1)))
    p_damp = 0.0
    for k, mid in enumerate(tr["ids"]):
        if mid in PR.MOTORS:
            m = PR.MOTORS[mid]
            wv = tr["speed"][t_star, k]
            T = float(np.clip(-kd * wv, -m.peak_nm, m.peak_nm))
            p_damp += float(M.input_power(m, T, wv, standby_w=0.0))
    t55 = c * (PR.v(PR.MOTOR_V_MAX) ** 2 - v0 ** 2) / (2 * max(-p_damp, 1e-9)) if p_damp < 0 else math.inf
    DETAILS["stop_damping"] = dict(t_s=float(tr["t"][t_star]), net_power_w=p_damp, ms_to_55v=t55 * 1000)
    FINDINGS.append(dict(group="5 Regen", item="Stop: kokalos damps (kd 3) while the relay is open, legs moving at their fastest walking moment", value=_r(-p_damp), limit=None,
                         margin=None, target=2.0, status="fail" if p_damp < 0 else "pass", confidence="medium", inputs=["repo", "sheet", "approximate"],
                         source="walker 0.67 m/s, instant of the largest summed joint speed; damping torque -kd w on every MyActuator motor",
                         note=f"Net {-p_damp:.0f} W flows back into the bus. With the battery cut off and 1000 uF, 55 V is reached in {t55*1000:.2f} ms. "
                              "The brake resistor must sit after the relay, run from the bus itself, and take this power; otherwise the motors' 55 V limit is passed."))
    verdict(p_brake, None, ["approximate", "unknown"], item="Brake resistor: peak regen power to absorb", group="5 Regen", source="walker and fall traces",
            note=f"peak net regen {p_brake:.0f} W -> resistor at most {von ** 2 / max(p_brake, 1):.1f} Ohm at {von:.0f} V. Resistor and switch not chosen")
    return out


# ------------------------------------------------------------------------------------------------------------ 6 converters
def check_converters(runs):
    out = {}
    cs = PR.v(PR.COIL_SUPPLY)
    for cn in ("low_fresh_hot", "low_aged_hot", "low_cold"):
        for sp in WALKS:
            n = runs[(sp, cn)]
            ok = ~n["collapse"]
            out[f"{sp}/{cn}"] = dict(v_min=float(np.nanmin(n["v_board"][ok])), collapse_pct=float(100 * n["collapse"].mean()))
            out[f"{sp}/{cn}"]["dip_s"] = coil_dip(n["v_board"], n["collapse"], float(np.diff(TRACES[sp]["t"]).mean()))
    for cn in ("low_fresh_hot", "low_aged_hot", "low_cold"):
        k = max((f"{sp}/{cn}" for sp in WALKS), key=lambda q: (out[q]["dip_s"], -out[q]["v_min"]))
        coil_supply_row(out[k]["dip_s"], out[k]["v_min"], f"Relay coil supply (DDR-15L-12) rides through the bus sag (walker {k.split('/')[0]} m/s, {CASES[cn]['about']})",
                        "6 Converters", "walker traces, 40 V; DDR-15 spec p.3", cell_kinds(cn) + ["sheet"],
                        extra=f"Collapse {out[k]['collapse_pct']:.2f} % of steps.")
    verdict(PR.v(PR.RELAY["coil"])[2], cs[3], ["repo"], item="Relay coil supply load: 0.461 A coil vs 1.25 A rating", group="6 Converters", source="humanoidParts.ts")
    vmax = DETAILS["regen"]["0.67"]["v_board_max"]
    verdict(vmax, cs[2], ["repo", "assumption"], item="Relay coil supply input vs 75 V maximum (pack side, braking into a full pack)", group="6 Converters", source="walker 0.67 m/s")
    tr = TRACES["0.67"]
    _, _, si, _ = motor_power(tr, CASES["low_fresh_hot"])
    i12 = sum(si.values())
    stall = 8 * PR.v(PR.STS3250["stall_a"])
    DETAILS["servo_12v"] = dict(walk_mean_a=float(np.mean(i12)), walk_peak_a=float(np.max(i12)), all_stalled_a=stall,
                                per_servo_peak_a={k: float(v.max()) for k, v in si.items()})
    verdict(float(np.max(i12)), None, ["sheet", "unknown"], item="12 V servo converter: load while walking (8 STS3250)", group="6 Converters", source="walker 0.67 m/s, STS3250 spec currents",
            note=f"mean {np.mean(i12):.2f} A, peak {np.max(i12):.2f} A; all 8 stalled {stall:.1f} A. Converter not chosen (build round 2)")
    verdict(PR.v(PR.FINGER_SERVOS) * PR.v(PR.STS3032_STALL_A), None, ["repo", "unknown"], item="6 V finger converter: all 12 STS3032 blocked", group="6 Converters", source="humanoidWiring.ts",
            note="Converter not chosen; the finger design owns the load profile")
    verdict(PR.v(PR.COMPUTER_W)[1], None, ["repo", "unknown"], item="19 V computer converter: Jetson Orin Nano Super up to 25 W", group="6 Converters", source="humanoidParts.ts",
            note="Converter and NVIDIA carrier input range unknown; must take 36-55 V in and ride through pack sag (see 1 Battery) and start before the relay closes. "
                 "For scale, the DDR-15L family (sheet) switches off at 17 V and holds up 16 ms")
    i_first = float(np.max(i12))
    verdict(i_first, None, ["sheet", "unknown"], item="12 V servo daisy chain: current through the first 5264 plug (all 8 servos' current)", group="6 Converters",
            source="STS3250 spec 7-1 (5264-3P plug, no rating printed)", note=f"walking peak {i_first:.2f} A, all stalled {stall:.1f} A through one 3-pin plug. Rating unknown: feed the chain from both ends or in branches if it is low")
    verdict(max(v.max() for v in si.values()), PR.v(PR.STS3250["overcurrent"])[0], ["sheet", "approximate"], item="STS3250: peak current vs its 3.8 A over-current cut (2 s)", group="6 Converters", source="walker 0.67 m/s")
    return out


# ------------------------------------------------------------------------------------------------------------ 7 CAN
def check_can():
    C = PR.CAN
    br = PR.v(C["bitrate"])
    bits_nominal = 1 + 11 + 1 + 1 + 1 + 4 + 64 + 15 + 1 + 2 + 7 + 3                     # 8-byte standard frame + 3-bit interframe = 111
    stuff = (1 + 11 + 1 + 1 + 1 + 4 + 64 + 15 - 1) // 4                                 # worst-case stuff bits = 24
    pair = (2 * bits_nominal / br * 1e6, 2 * (bits_nominal + stuff) / br * 1e6)
    lines = {}
    for ln in CABLES["lines"]:
        if not ln["line"].startswith("can"):
            continue
        segs = [c for c in CABLES["cables"] if c["kind"] == "bus" and c.get("line") == ln["line"]]
        length = sum((s["route_mm"] + s["slack_mm"]) for s in segs) / 1000
        nmot = len(ln["motors"])
        cycle_us = 1e6 / PR.v(C["cycle_hz"])
        lines[ln["line"]] = dict(note=ln["note"], motors=nmot, length_m=length, load_lo=nmot * pair[0] / cycle_us, load_hi=nmot * pair[1] / cycle_us)
    DETAILS["can"] = dict(pair_us=pair, lines=lines)
    l_max = (PR.v(C["sample_point"]) * 1e9 / br / 2 - PR.v(C["transceiver_loop_ns"])) / PR.v(C["prop_ns_per_m"])
    for name, r in lines.items():
        verdict(r["length_m"], l_max, ["repo", "physics", "assumption"], item=f"{name} ({r['note']}): bus length vs timing limit at 1 Mbit/s", group="7 CAN",
                source="humanoidCables.json bus segments (route + slack)", note=f"{r['length_m']:.2f} m; limit {l_max:.0f} m from a {PR.v(C['sample_point']):.0%} sample point and {PR.v(C['transceiver_loop_ns']):.0f} ns transceiver loop (assumed)")
        verdict(r["load_hi"], 1.0, ["repo", "physics"], item=f"{name}: bus load at 500 Hz, worst-case bit stuffing", group="7 CAN", source="frame bits x motors / 2 ms",
                note=f"{r['motors']} motors: {r['load_lo']:.0%} to {r['load_hi']:.0%} (kokalos aims under 75 %). Margin = 1/load; 1.5 would need load under 67 %")
    FINDINGS.append(dict(group="7 CAN", item="Stubs: every motor is chained through its IN and OUT ports", value=0.0, limit=PR.v(C["max_stub_m"]), margin=None, target=1.5, status="pass",
                         confidence="medium", inputs=["repo"], source="humanoidWiring.ts BUS", note="No tee in the plan, so no stubs beyond each motor's board. A tee added at a Y-split feed would make one: keep it under 0.3 m"))
    FINDINGS.append(dict(group="7 CAN", item="Termination: 120 Ohm at the adapter and at the last motor (60 Ohm across CAN_H-CAN_L, power off)", value=60.0, limit=None, margin=None,
                         target=1.5, status="unknown", confidence="medium", inputs=["repo", "unknown"], source="humanoidWiring.ts RULES",
                         note="Plan is right. Unknown: whether the ODrive adapter terminates by default and whether any motor has a resistor fitted inside. Bench B8: measure 60 Ohm on each line"))
    servo = [c for c in CABLES["cables"] if c.get("line") == "servo_12v"]
    ls = sum(s["route_mm"] + s["slack_mm"] for s in servo) / 1000
    FINDINGS.append(dict(group="7 CAN", item="12 V servo bus (half-duplex TTL, 1 Mbit/s): chain length", value=_r(ls), limit=None, margin=None, target=2.0, status="unknown",
                         confidence="low", inputs=["repo", "unknown"], source="humanoidCables.json servo_12v",
                         note=f"{ls:.1f} m of single-ended 1 Mbit/s signal in one chain, beside motor feeds. No limit is published; test on the bench at 1 Mbit/s, or lower the rate"))
    return pair, lines


# ------------------------------------------------------------------------------------------------------------ 8 stop chain
def check_stop():
    S = PR.STOP
    sw = PR.v(S["software_damp_ms"])
    FINDINGS.append(dict(group="8 Stop", item="Order of events after the stop button", value=None, limit=None, margin=None, target=1.5, status="unknown", confidence="medium",
                         inputs=["repo", "unknown"], source="humanoidWiring.ts STOP; LEV100 drop-out not in the repo",
                         note=f"theseus damps every motor {sw[0]:.0f}-{sw[1]:.0f} ms after the button (with the planned second contact). The relay opens after its drop-out time "
                              "(unknown; a coil diode slows it). From then on damping pushes power into a bus with no battery (see 5 Regen): the brake resistor must work then."))
    c = PR.v(PR.BUS_CAP_UF) * 1e-6
    idle = 20 * PR.v(PR.DRIVER_STANDBY_W)
    t20 = c * (PR.v(PR.V_FULL) ** 2 - PR.v(PR.MOTOR_V_MIN) ** 2) / (2 * idle) * 1000
    FINDINGS.append(dict(group="8 Stop", item="After the relay opens with the motors idle: time until the bus falls under 20 V", value=_r(t20), limit=None, margin=None, target=2.0,
                         status="unknown", confidence="low", inputs=["assumption", "unknown"], source="1000 uF, 20 drivers at the assumed standby draw",
                         note=f"about {t20:.0f} ms with 1000 uF only; the motors' own capacitance (unknown) lengthens it. Motors keep listening to commands until then"))


# ------------------------------------------------------------------------------------------------------------ bring-up predictions
def bringup(runs):
    L = ["# Staged bring-up: what the model predicts at each stage", "",
         "Generated by run_all.py. Compare each measured value with the prediction; a difference beyond the band means stop and find out why before the next stage.",
         "Bands: +-20 % on currents and powers (the model's calibration against the sheets is within 6 %, the rest is the sheets' own spread); voltages +-0.5 V.", ""]
    L += ["## Stage 1: one motor on a current-limited bench supply (48 V, limit 3 A, then the stage's own limit)", "",
          "Hold the output locked (or against a torque arm on a scale) for the torque steps. DC current is what the supply shows.", "",
          "| Motor | Standstill, enabled, no torque | No-load at rated speed | Held 25 % rated | Held 50 % rated | Held rated | Phase current at rated (sheet) |", "|---|---|---|---|---|---|---|"]
    for mid, m in PR.MOTORS.items():
        v = 48.0 if m.v_rated == 48 else 24.0
        p0 = float(M.input_power(m, 0.0, 0.0))
        pnl = float(M.input_power(m, 0.0, m.rated_rpm * M.RPM))
        cells = [f"{p0 / v:.2f} A ({p0:.0f} W, assumed standby)", f"{pnl / v:.2f} A"]
        for frac in (0.25, 0.5, 1.0):
            pw = float(M.input_power(m, frac * m.rated_nm, 0.0))
            cells.append(f"{pw / v:.2f} A DC, {float(M.phase_current(m, frac * m.rated_nm)):.1f} A phase")
        L.append(f"| {m.model} at {v:.0f} V | " + " | ".join(cells) + f" | {m.rated_a} A |")
    L += ["", "Held torque at standstill draws only copper loss and standby: a much larger DC current means the torque or the motor is not what we think.",
          "These steps fill calibration.json `motors.<id>.current_scale`, `r_line_ohm` and `no_load_w` (bench B2).", ""]
    tr = TRACES["0.50"]
    t = tr["t"]
    stand = t < 0.9
    for cn in ("low_fresh_hot",):
        n = runs[("0.50", cn)]
        L += ["## Stage 2: one leg on the gantry, foot free", "",
              f"Six leg motors idle: {6 * PR.v(PR.DRIVER_STANDBY_W) / 48:.2f} A at 48 V (assumed standby; measure it in stage 1 first). Swing the leg slowly by command: "
              "the current should stay under 1 A except while accelerating.", "",
              "## Stage 3: the whole robot on the gantry, feet on the floor, standing", "",
              f"Walker trace, first 0.9 s (standing in its crouch): pack {np.nanmean(n['i_pack'][stand]):.1f} A mean at 40 V (computer, USB and coil included: "
              f"{np.mean(n['p_aux'][stand]):.0f} W). S3a stands less crouched: expect less. Board voltage {np.nanmin(n['v_board'][stand]):.1f} V at 40 V open circuit.", "",
              "## Stage 4: walking on the gantry (hoist slack), 0.5 m/s", ""]
        for cn2 in ("full_fresh_cool", "low_fresh_hot", "low_cold"):
            n2 = runs[("0.50", cn2)]
            ok = ~n2["collapse"]
            hot = max(n2["i_feed"], key=lambda k: rms(n2["i_feed"][k][ok]))
            col = f" The bus COLLAPSES on {100 * (~ok).mean():.1f} % of steps (left out of these figures): stop if the board voltage dips under 25 V." if (~ok).any() else ""
            L.append(f"- {CASES[cn2]['about']}: pack mean {np.nanmean(n2['i_pack'][ok]):.1f} A, RMS {rms(n2['i_pack'][ok]):.1f} A, peak {np.nanmax(n2['i_pack'][ok]):.1f} A, "
                     f"lowest board {np.nanmin(n2['v_board'][ok]):.1f} V, highest {np.nanmax(n2['v_board'][ok]):.1f} V; hottest feed {hot} RMS {rms(n2['i_feed'][hot][ok]):.1f} A.{col}")
    L += ["", "These are from Daedalus's ZMP walker, which crouches and works the hips harder than S3a: an upper band.", ""]
    sd = {k: v for k, v in DETAILS.get("s3a", {}).items() if "/" in k}
    if sd:
        L += ["### S3a, the policy that will walk (demand.py traces; waist, arms and servos from the walker)", "",
              "| Run | Pack case | Mean A | RMS A | Peak A | Lowest board V | Highest board V | Collapse % | Hottest feed RMS A |", "|---|---|---|---|---|---|---|---|---|"]
        for k, v in sd.items():
            tag, cn = k.split("/")
            hf = max(v["feeds"], key=lambda f: v["feeds"][f]["i_rms"])
            L.append(f"| {tag} ({v['speed_m_s']} m/s) | {CASES[cn]['about']} | {v['i_pack_mean']:.1f} | {v['i_pack_rms']:.1f} | {v['i_pack_peak']:.1f} | {v['v_board_min']:.1f} | "
                     f"{v['v_board_max']:.1f} | {v['collapse_pct']:.2f} | {hf} {v['feeds'][hf]['i_rms']:.1f} |")
        L += ["", "Use the S3a rows as the prediction for stage 4 when S3a walks; the walker rows when the walker does.", ""]
    (RES / "bringup.md").write_text("\n".join(L) + "\n")


# ------------------------------------------------------------------------------------------------------------ main
def write_tables():
    order = {"fail": 0, "marginal": 1, "unknown": 2, "pass": 3}
    (RES / "findings.json").write_text(json.dumps(FINDINGS, indent=1) + "\n")
    L = ["# Findings", "", "Generated by run_all.py. Margin rule: pass needs margin >= 1.5, or >= 2.0 when any input is an assumption or approximate (column 'target'). "
         "Under the target but >= 1 is marginal; under 1 is fail; no limit or a missing input is unknown.", "",
         "| # | Group | Item | Value | Limit | Margin | Target | Status | Confidence | Inputs | Note |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, f in enumerate(sorted(FINDINGS, key=lambda f: (f["group"], order[f["status"]]))):
        L.append(f"| {i + 1} | {f['group']} | {f['item']} | {_s(f['value'])} | {_s(f['limit'])} | {_s(f['margin'])} | {f['target']} | **{f['status']}** | {f['confidence']} | "
                 f"{', '.join(f['inputs'])} | {f['note']} |")
    counts = {s: sum(f["status"] == s for f in FINDINGS) for s in order}
    L.insert(4, "Totals: " + ", ".join(f"{k} {v}" for k, v in counts.items()) + "\n")
    (RES / "findings.md").write_text("\n".join(L) + "\n")
    (RES / "details.json").write_text(json.dumps(DETAILS, indent=1, default=_json) + "\n")
    return counts


def _s(x):
    return "" if x is None else str(x)


def _json(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


TRACES: dict = {}


def main():
    RES.mkdir(exist_ok=True)
    val = validate.run()
    DETAILS["validation"] = val
    for sp in ("0.50", "0.67", "0.90"):
        tr = load_trace(sp)
        if tr is None:
            sys.exit(f"missing results/traces_zmp_{sp}.npz: run  uv run tools/electrical/capture_zmp.py  first")
        TRACES[sp] = tr
    runs = {(sp, cn): run_case(TRACES[sp], cn) for sp in TRACES for cn in CASES}
    check_battery(runs)
    check_motors(runs)
    check_wires(runs)
    check_relay(runs)
    check_regen(runs)
    check_converters(runs)
    check_can()
    check_stop()
    s3a_dir = Path(sys.argv[sys.argv.index("--s3a") + 1]) if "--s3a" in sys.argv else None
    how = s3a.checks(sys.modules[__name__], s3a_dir)
    print("S3a traces:", how)
    bringup(runs)
    counts = write_tables()
    print("validation:", ", ".join(f"{r['case']}: {'ok' if r['ok'] else 'OFF'}" for r in val))
    print("findings:", counts)
    if "--check" in sys.argv and not all(r["ok"] for r in val):
        sys.exit("a validation case is off")


if __name__ == "__main__":
    main()
