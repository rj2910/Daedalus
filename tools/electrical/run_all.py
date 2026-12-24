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
import fall_guard  # noqa: E402

ROOT = HERE.parents[1]
RES = HERE / "results"
CABLES = json.loads((ROOT / "portal" / "src" / "data" / "humanoidCables.json").read_text())
SPEC = json.loads((ROOT / "spec" / "examples" / "humanoid_streamlined.robot.json").read_text())
S3A = json.loads((HERE / "demand_s3a_summary.json").read_text())

# Battery and temperature cases. Hot: wires and windings at 100 C. Cold: cold cells, cold copper.
# Full is the 48.0 V charge limit (R2); the 42 V cases are the cold/aged walking floor (R2).
CASES = {
    "full_fresh_cool": dict(ocv=PR.v(PR.V_CHARGE_LIMIT), cell="fresh", wire_c=20.0, wind_c=25.0, about="48.0 V charge limit, fresh cells, copper 20 C (regen worst)"),
    "low_fresh_hot": dict(ocv=PR.v(PR.V_LOW), cell="fresh", wire_c=100.0, wind_c=100.0, about="40 V low, fresh cells, copper 100 C"),
    "low_aged_hot": dict(ocv=PR.v(PR.V_LOW), cell="aged", wire_c=100.0, wind_c=100.0, about="40 V low, aged cells (1.5x R), copper 100 C"),
    "low_cold": dict(ocv=PR.v(PR.V_LOW), cell="cold", wire_c=20.0, wind_c=25.0, about="40 V low, cold cells (2.5x R), copper 20 C"),
    "floor_aged_hot": dict(ocv=PR.v(PR.V_WALK_FLOOR), cell="aged", wire_c=100.0, wind_c=100.0, about="42 V walking floor, aged cells (1.5x R), copper 100 C"),
    "floor_cold": dict(ocv=PR.v(PR.V_WALK_FLOOR), cell="cold", wire_c=20.0, wind_c=25.0, about="42 V walking floor, cold cells (2.5x R), copper 20 C"),
}
LOW_CASES = ("low_fresh_hot", "low_aged_hot", "low_cold", "floor_aged_hot", "floor_cold")
# Run only where named, not in every loop: the charger set to 50.4 V by mistake (the cells' own full charge).
EXTRA_CASES = {"misset_50v4": dict(ocv=PR.v(PR.V_FULL), cell="fresh", wire_c=20.0, wind_c=25.0, about="50.4 V (charger misset to the cells' full charge), fresh cells")}
WALKS = ["0.50", "0.67"]      # walking traces, cut before any fall (fall_guard.py); 0.90 falls (2.75 s on round 3's sim) and is used as the fall case
FINDINGS: list[dict] = []
DETAILS: dict = {}


def verdict(value, limit, inputs, kind="max", note="", item="", group="", confidence=None, source="", superseded=None):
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
    if superseded:                          # an owner's decision retired this requirement: kept for the record, counted apart
        status, note = "superseded", f"SUPERSEDED: {superseded}. Was {status}. {note}"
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
    tr = dict(t=d["t"], motors=[str(x) for x in d["motors"]], ids=[str(x) for x in d["actuators"]],
              torque=d["motor_torque"].astype(float), speed=d["motor_speed"].astype(float), fell=float(d["fell"]),
              source=str(d["source"]))
    if "pelvis_z" in d:
        tr.update(pelvis_z=d["pelvis_z"].astype(float), tilt=d["tilt_rad"].astype(float), pelvis_z0=float(d["pelvis_z0"]))
    if speed not in WALKS:
        return tr                     # the fall case: used whole, on purpose
    try:
        tr = fall_guard.steady_walk(tr, f"{speed} m/s")
    except fall_guard.FallError as e:
        sys.exit(f"walking trace refused: {e}")
    if tr["fall"] is not None:
        print(f"walker {speed} m/s falls at {tr['fall']['onset_s']} s: walking rows use the {tr['fall']['kept_s']} s before {tr['fall']['cut_s']} s")
        DETAILS.setdefault("walker_fall_guard", {})[speed] = tr["fall"]
    return tr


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
            volts = case["ocv"] if v_motor is None else np.nan_to_num(v_motor[n], nan=0.5 * case["ocv"])
            Tc, cap, cut = driver_torque(m, T, W, volts)
            line_cut[n] = float(cut.mean())
            p[n] = M.input_power(m, Tc, W, winding_c=case["wind_c"])
        elif mid == "feetech-sts3250":
            servo_i[n] = M.sts3250_current(T, W)
    return p, clipped, servo_i, line_cut


def driver_torque(m, T, W, volts):
    """The torque the driver gives for asked torque T at speed W with `volts` at the motor: clipped at the motor's peak and,
    when pushing, at its torque-speed line. Returns (torque, line torque available, where the line cut it)."""
    Tc = np.clip(T, -m.peak_nm, m.peak_nm)
    cap = M.line_torque(m, W, volts)
    push = Tc * W > 0
    cut = push & (np.abs(Tc) > cap)
    return np.where(push, np.sign(Tc) * np.minimum(np.abs(Tc), cap), Tc), cap, cut


def aux_power(servo_i):
    """Loads other than the motors, as battery power (W): 12 V servos through a converter, the computer, USB, relay coil."""
    eta = PR.v(PR.CONVERTER_EFF)
    i12 = sum(servo_i.values()) if servo_i else 0.0
    p12 = 12.0 * i12 / PR.v(PR.SERVO_12V["eff"])
    p_comp = PR.v(PR.COMPUTER_W)[1] / eta + PR.v(PR.USB_W) / eta
    p_coil = PR.v(PR.RELAY["coil"])[3] / eta
    return p12 + p_comp + p_coil, i12


def feeds():
    ids = {leg["motor_joint"]: leg["actuator"] for tr in SPEC["transmissions"] for leg in tr["legs"]}
    ids.update({j["name"]: j["actuator"] for j in SPEC["joints"] if j.get("actuator")})
    rows = [r for r in CABLES["cables"] if r["kind"] == "power"] + list(PR.v(PR.EXTRA_FEEDS))
    fs = [M.Feed(r, ids) for r in rows]
    sup = {r["feed"]: M.Supply(r) for r in CABLES["cables"] if r["kind"] == "supply"}
    for f, r in zip(fs, rows):
        if r.get("board") != "leg":
            continue
        name = next((k for k, keys in PR.v(PR.LEG_SUPPLY).items() if any(x in f.name for x in keys)), None)
        if name is None or name not in sup:
            sys.exit(f"leg-board feed {f.name}: no supply pair for it (params.LEG_SUPPLY, humanoidCables.json kind 'supply')")
        f.supply = sup[name]
        sup[name].feeds.append(f)
    return fs


def supplies(fs):
    return list({id(f.supply): f.supply for f in fs if f.supply is not None}.values())


def brake():
    """(on voltage, resistor + switch ohms) of R2's brake resistor, for solve_network"""
    awg, m = PR.v(PR.BRAKE["wire"])
    return (PR.v(PR.BRAKE["on_v"]), PR.v(PR.BRAKE["r_ohm"]) + PR.v(PR.BRAKE["fet_mohm"]) / 1000 + M.wire_r(awg, 2 * m, 20.0))


def isolated_bus(p_net, dt, v0, r_ohm=None, trace=False):
    """The motor side with the pack not taking charge (battery board refusing it, or the relay open), R2's brake on it.
    C dV/dt = -P/V - brake - bleed, the comparator's 51/52 V hysteresis kept; 5 us steps while power comes back (so the bus
    cannot jump past the comparator in one step), 200 us otherwise. Power drawn (P > 0) still comes
    from the pack (its discharge path conducts), so V does not fall under v0. Returns the highest V, the energy into the
    resistor and the switch, and the longest time the switch stays on in one go.
    trace=True also returns, per step of p_net, the highest V in the step (v_trace) and the brake current averaged over it
    (i_brake_trace): the same numbers, kept for export_power3d.py."""
    B = PR.BRAKE
    c = PR.v(PR.BUS_CAP_UF) * 1e-6
    r, rf = (r_ohm or PR.v(B["r_ohm"])), PR.v(B["fet_mohm"]) / 1000
    von, voff, rb = PR.v(B["on_v"]), PR.v(B["off_v"]), PR.v(PR.PRECHARGE["bleed_ohm"])
    vv, on, vmax, e_r, e_f, run, best = v0, False, v0, 0.0, 0.0, 0.0, 0.0
    tv, ti = [], []
    for pw in np.nan_to_num(np.asarray(p_net, float)):
        sub = max(1, int(round(dt / (5e-6 if pw < 0 else 2e-4))))
        h = dt / sub
        sv, sq = vv, 0.0
        for _ in range(sub):
            on = vv >= von or (on and vv > voff)
            ib = vv / (r + rf) if on else 0.0
            vv = max(v0, vv + h * (-pw / vv - ib - vv / rb) / c)
            vmax = max(vmax, vv)
            e_r += ib * ib * r * h
            e_f += ib * ib * rf * h
            run = run + h if on else 0.0
            best = max(best, run)
            sv, sq = max(sv, vv), sq + ib * h
        if trace:
            tv.append(sv)
            ti.append(sq / dt)
    out = dict(v_max=vmax, e_res_j=e_r, e_fet_j=e_f, p_avg_w=e_r / (len(p_net) * dt), longest_on_s=best)
    if trace:
        out.update(v_trace=np.array(tv), i_brake_trace=np.array(ti))
    return out


def housing_peak_c(e_j, dur_s, gap_s, n):
    """Brake resistor housing on its plate: one node (R2 final's estimate: 250 J/K, 2.27 K/W to the torso's 40 C air),
    n events of e_j over dur_s each, gap_s apart. Returns the peak temperature."""
    B = PR.BRAKE
    amb = PR.v(PR.AMBIENT_C)
    rth = PR.v(B["rth_k_w"])
    cth = PR.v(B["heat_cap_j_k"])
    h, t, temp, peak = 0.05, 0.0, amb, amb
    while t < n * gap_s:
        p = e_j / dur_s if (t % gap_s) < dur_s else 0.0
        temp += h * (p - (temp - amb) / rth) / cth
        peak = max(peak, temp)
        t += h
    return peak


N12 = PR.v(PR.SERVO_12V["model"])     # RECOM RPMGQ12-20 (owner, 24 Dec); the board still draws the Bel until the RECOM follow-up PR


def bel_dip(v_board, collapse, dt):
    """longest stretch (s) with the motor side under the 12 V brick's turn-off (sheet typical), collapsed steps counted as under it"""
    off = PR.v(PR.SERVO_12V["uvlo"])[1]
    return _longest_run(np.asarray(collapse) | (np.nan_to_num(v_board, nan=0.0) < off)) * dt


def _collapse_only(v_min, thr):
    """note text when a dip comes only from the model's collapse steps (no stable solution), not from a solved low voltage"""
    if v_min > thr:
        return (f"All of it is collapse steps: the lowest solved bus is {v_min:.1f} V. A collapse step means the pack cannot deliver what the motors ask "
                "(see the collapse rows), so the bus would fall there. ")
    return ""


def comp_dip(v_board, collapse, dt):
    """longest stretch (s) with the bus under the computer converter's 18 V input minimum (its UVLO is not read)"""
    off = PR.v(PR.COMPUTER_CONVERTER["v_in"])[0]
    return _longest_run(np.asarray(collapse) | (np.nan_to_num(v_board, nan=0.0) < off)) * dt


def comp_row(dip_s, v_min, item, group, source, inputs, extra=""):
    """Mean Well RSDW40G-12 (computer, always on): sheet not read; any dip under its 18 V input minimum is taken to stop it."""
    lo = PR.v(PR.COMPUTER_CONVERTER["v_in"])[0]
    if dip_s <= 0:
        return verdict(v_min, lo, inputs + ["repo"], kind="min", item=item, group=group, source=source,
                       note=f"lowest {v_min:.1f} V against the RSDW40G-12's {lo:.0f} V input minimum (distributor figure; UVLO and hold-up not read). {extra}")
    FINDINGS.append(dict(group=group, item=item + f" (value = longest dip ms under {lo:.0f} V)", value=_r(dip_s * 1000), limit=0.0, margin=0.0, target=2.0, status="fail",
                         confidence="low", inputs=sorted(set(inputs + ["repo", "unknown"])), source=source,
                         note=f"the bus is under {lo:.0f} V (or collapsed) for up to {dip_s*1000:.0f} ms; the RSDW40G-12's hold-up is not read (taken as 0): the computer "
                              f"would reset. {_collapse_only(v_min, lo)}{extra}"))
    return FINDINGS[-1]


def bel_row(dip_s, v_min, item, group, source, inputs, extra=""):
    """The 12 V brick (RECOM RPMGQ12-20: wrist and neck servos and the 6 V fingers): turn-off 14.0 V, turn-on 16.5 V, typical only
    (sheet). Its hold-up is not on the sheet: any dip under the turn-off is taken to stop the 12 V line."""
    on, off = PR.v(PR.SERVO_12V["uvlo"])
    if dip_s <= 0:
        return verdict(v_min, off, inputs + ["repo"], kind="min", item=item, group=group, source=source,
                       note=f"lowest {v_min:.1f} V against the {N12}'s {off:.1f} V turn-off (sheet typical, no maximum printed; on again at {on:.1f} V). {extra}")
    FINDINGS.append(dict(group=group, item=item + f" (value = longest dip ms under {off:.1f} V)", value=_r(dip_s * 1000), limit=0.0, margin=0.0, target=2.0, status="fail",
                         confidence="low", inputs=inputs + ["repo", "unknown"], source=source,
                         note=f"the motor side is under {off:.1f} V (or collapsed) for up to {dip_s*1000:.0f} ms; the {N12}'s hold-up is not on its sheet (taken as 0). "
                              f"The 12 V line stops: wrist and neck servos and the 6 V fingers go limp until the bus is back over {on:.1f} V and the brick restarts "
                              f"(about {PR.v(PR.SERVO_12V['restart_ms'])[1]:.0f} ms to full output, sheet typical), then theseus re-homes them (R2 final). {_collapse_only(v_min, off)}{extra}"))
    return FINDINGS[-1]


def derate(points, t_c):
    """load fraction at ambient t_c from a derating curve given as (C, fraction) points: flat before the first point, linear between"""
    xs, ys = zip(*points)
    return float(np.interp(t_c, xs, ys, left=ys[0], right=0.0))


def recom_rows(walk12, eased12):
    """The 12 V brick's heat limit against theseus's servo cap (16 A for 2 s at most, then 12 A or less), at the in-torso air
    temperature we assume (AMBIENT_C, 40 C), and the walking peaks against 12 A and 8 A."""
    S = PR.SERVO_12V
    amb = PR.v(PR.AMBIENT_C)
    i_out = PR.v(S["i_out"])
    burst_a, burst_s, cont_a = PR.v(PR.SERVO_CAP_12V)
    i_still = i_out * derate(PR.v(S["derate_still"]), amb)
    i_fan = i_out * derate(PR.v(S["derate_1ms"]), amb)
    loss = lambda i: PR.v(S["p_diss_max"]) * i / i_out           # the sheet's 10 W at 20 A, scaled with load (conservative: the I2R part falls faster)
    rise_k = (loss(burst_a) - loss(cont_a)) * burst_s / PR.v(S["heat_cap_j_k"])
    rise_all_k = loss(burst_a) * burst_s / PR.v(S["heat_cap_j_k"])
    g, src_ = "6 Converters", "RECOM RPMGQ-20 sheet p.5 (48 V in, natural convection); theseus ac7ec25 servo_power"
    DETAILS["servo_12v_cap"] = dict(ambient_c=amb, derated_still_a=i_still, derated_1ms_a=i_fan, burst_a=burst_a, burst_s=burst_s, cont_a=cont_a,
                                    loss_burst_w=loss(burst_a), loss_cont_w=loss(cont_a), burst_rise_k=rise_k, burst_rise_no_cooling_k=rise_all_k)
    fan = f"Reserve: with 1 m/s of air (sheet p.5: full load to about 50 C) it would carry {i_fan:.1f} A at {amb:.0f} C; no fan is fitted (owner, 24 Dec: mounting holes only). "
    verdict(cont_a, i_still, ["sheet", "approximate", "assumption", "repo"],
            item=f"12 V converter ({N12}): theseus's {cont_a:.0f} A continuous servo cap vs its derated rating in still air at {amb:.0f} C", group=g, source=src_,
            note=f"derated to {i_still / i_out * 100:.0f} % at {amb:.0f} C ({i_still:.1f} A), curve read by eye; {amb:.0f} C is our in-torso air. {fan}"
                 "Bench (checklist item 5, with the brake housing): the module's case temperature at 12 A steady in the closed torso")
    verdict(burst_a, i_still, ["sheet", "approximate", "assumption", "repo"],
            item=f"12 V converter ({N12}): theseus's {burst_a:.0f} A burst (2 s at most) vs its derated rating in still air at {amb:.0f} C, taken as steady", group=g, source=src_,
            note=f"the worst view: a 2 s burst does not reach steady state. Loss about {loss(burst_a):.0f} W against {loss(cont_a):.0f} W at {cont_a:.0f} A (the sheet's 10 W at 20 A, "
                 f"scaled); the extra {loss(burst_a) - loss(cont_a):.0f} W for {burst_s:.0f} s warms {PR.v(S['mass_g']):.0f} g ({PR.v(S['heat_cap_j_k']):.0f} J/K, ours) by about "
                 f"{rise_k:.2f} K ({rise_all_k:.1f} K even with no cooling at all): the burst does not heat it meaningfully. {fan}")
    verdict(burst_a, PR.v(S["i_limit"])[0], ["sheet", "repo"],
            item=f"12 V converter ({N12}): theseus's {burst_a:.0f} A burst vs its {PR.v(S['i_limit'])[0]:.1f} A over-current hiccup", group=g, source="RECOM RPMGQ-20 sheet p.4; theseus ac7ec25",
            note="the cap keeps the line under the hiccup with room for readback lag; above it the brick cuts out and recovers by itself")
    worst = max(walk12, key=lambda sp: float(np.max(walk12[sp][0])))
    i, dt = walk12[worst]
    pk = float(np.max(i))
    for cap in (cont_a, 8.0):
        over = float(np.mean(i > cap)) * 100
        verdict(pk, cap, ["sheet"], item=f"12 V servo line: walking peak current (8 STS3250, walker {worst} m/s) vs a {cap:.0f} A continuous cap", group=g,
                source="walker traces, STS3250 spec currents",
                note=f"peak {pk:.2f} A, mean {float(np.mean(i)):.2f} A (worst of {', '.join(walk12)} m/s); {over:.2f} % of steps over {cap:.0f} A. "
                     + ("theseus's merged cap" if cap == cont_a else "the lower cap discussed on 24 Dec, for comparison") + "; arms and neck in the walker move little, so real tasks may ask more")
    O, F, Q = PR.SERVO_12V_OUT, PR.FUSE_997, PR.SCR_CROWBAR
    cb, fuse = PR.v(O["crowbar_v"]), PR.v(O["fuse_a"])
    lo_t, hi_t = PR.v(PR.CROWBAR_TRIP_V)
    tol, step = PR.v(O["v_out_tol"])
    v_hi = 12.0 * (1 + tol) + step
    v_servo = PR.v(PR.STS3250["v_window"])[1]
    src_o = "Daedalus #68 POWER_BOARD.md (0997020.WXN 20 A, S6025LTP crowbar at 13.5 V, TL431B, 110 Ohm / 1 kOhm); RECOM RPMGQ-20 sheet; STS3250 spec"
    verdict(hi_t, v_servo, ["repo", "sheet"], item=f"12 V output crowbar ({PR.v(O['scr'])}): highest trip ({hi_t:.2f} V) vs the STS3250's {v_servo:.0f} V protection point",
            group=g, source=src_o,
            note=f"trip {lo_t:.2f}-{hi_t:.2f} V (#68: TL431B 0.5 % with drift, 0.1 % divider), {v_servo - hi_t:.2f} V of room at worst. Guards the non-isolated {N12} "
                 "against a shorted switch putting the bus on the 12 V line (its sheet lists no output over-voltage protection). The D24V150F6 on this line takes 40 V at most")
    verdict(lo_t, v_hi, ["repo", "sheet"], kind="min", item=f"12 V output crowbar: lowest trip ({lo_t:.2f} V) vs the highest normal 12 V output (no nuisance trip)",
            group=g, source=src_o, note=f"12 V +1 % plus a 95 mV load step (sheet typical) is {v_hi:.2f} V: {lo_t - v_hi:.2f} V of room at worst")
    amb = PR.v(PR.AMBIENT_C)
    load = f997_load_a(fuse, amb)
    eff = fuse * load / f997_load_a(fuse, 20.0)
    verdict(cont_a, load, ["sheet", "repo", "assumption"], item=f"12 V output fuse (0997020.WXN): theseus's {cont_a:.0f} A continuous cap vs its {load:.0f} A allowed at {amb:.0f} C",
            group=g, source=src_o + "; Littelfuse 997 sheet p.3",
            note=f"the sheet's max allowed load already holds a 20 % temperature margin, so {cont_a:.0f} A is about {fuse * load / f997_load_a(fuse, 20.0) / cont_a:.1f}x the "
                 f"fuse's typical carrying limit at {amb:.0f} C. Allowed: {f997_load_a(fuse, 20):.0f} A at 20 C, {f997_load_a(fuse, 60):.0f} A at 60 C, "
                 f"{f997_load_a(fuse, 80):.0f} A at 80 C, {f997_load_a(fuse, 100):.0f} A at 100 C: marginal at every ambient, a fail only near 100 C. Owner, 24 Dec: keep 20 A")
    verdict(burst_a, 1.1 * eff, ["sheet", "repo", "assumption", "approximate"],
            item=f"12 V output fuse: theseus's {burst_a:.0f} A burst ({burst_s:.0f} s) vs its no-open line (110 % of the rating, scaled to {amb:.0f} C)", group=g,
            source=src_o + "; Littelfuse 997 sheet p.3",
            note=f"the derating table is for continuous load, so the burst goes against the opening-time table: at 110 % the fuse needs 360,000 s at least. Hot rating "
                 f"{eff:.1f} A at {amb:.0f} C (scaled with the derating table), 110 % = {1.1 * eff:.1f} A. It stays under 135 % (0.75 s minimum) up to 100 C. "
                 f"The {PR.v(S['i_limit'])[0]:.1f} A hiccup pulses are about 110 % at {amb:.0f} C, lasting milliseconds: they do not open it. The sheet's I2t "
                 f"({PR.v(F['i2t'])[fuse]:.0f} A2s) is a melting figure from breaking tests, not for a 2 s pulse")
    verdict(DETAILS["regen_v_iso_max"], PR.v(F["v_rating"]), ["sheet", "repo"],
            item="12 V output fuse: highest motor-side bus it may have to break (the RECOM's switch shorted) vs its 58 V DC rating", group=g, source=src_o + "; Littelfuse 997 sheet p.1",
            note="its rating covers the fault, with little room. No MINI fuse is rated above 58 V (Littelfuse's 997 is the 58 V series). Owner, 24 Dec: 58 V and 997")
    verdict(PR.v(PR.V_FULL) / M.pack_r("fresh"), PR.v(F["interrupt_a"]), ["sheet", "assumption"], item="12 V output fuse: prospective short through a failed brick vs its 1000 A interrupting rating at 58 V DC",
            group=g, source=src_o + "; Littelfuse 997 sheet p.1", note="the pack's own short-circuit current at the board taken as the upper bound (the brick and the SCR only lower it)")
    i2t_f = PR.v(F["i2t"])[fuse]
    i_pk = PR.v(PR.V_FULL) / M.pack_r("fresh")
    t_melt = i2t_f / i_pk ** 2
    i2t_scr = PR.v(Q["i2t"]) * math.sqrt(min(t_melt, 0.0083) / 0.0083)
    verdict(None, None, ["sheet", "repo", "unknown"], item=f"12 V output crowbar SCR ({PR.v(O['scr'])}): I2t until the {fuse:.0f} A fuse clears (shorted brick switch)",
            group=g, source=src_o + "; Littelfuse Sxx25x sheet p.2; 997 sheet p.2",
            note=f"about {i_pk:.0f} A prospective: the fuse melts in about {t_melt*1000:.1f} ms ({i2t_f:.0f} A2s typical melting). The SCR's {PR.v(Q['i2t']):.0f} A2s at 8.3 ms is "
                 f"{PR.v(Q['i2t']) / i2t_f:.2f}x the melting figure, but the clearing I2t at 52 V (arc included) is not on the 997 sheet, and scaled to {t_melt*1000:.1f} ms with the "
                 f"usual sqrt(t) rule (not on the sheet) the SCR takes about {i2t_scr:.0f} A2s: under the fuse's melt. Peak {i_pk:.0f} A is under its {PR.v(Q['itsm_a'])[1]:.0f} A ITSM. "
                 "Unknown, leaning fail: a larger TO-220 SCR is to be proposed in a follow-up PR (owner, 24 Dec)")
    R_, rtol, r_gk, vref, i_max = PR.v(PR.CROWBAR_DRIVE)
    igt, vgt = PR.v(Q["igt_ma"]), PR.v(Q["vgt_v"])
    kx_i, kx_v = PR.v(Q["cold_x"])
    i_cold = ((lo_t - vref - kx_v * vgt) / (R_ * (1 + rtol)) - kx_v * vgt / r_gk) * 1000
    verdict(i_cold, kx_i * igt, ["sheet", "repo", "approximate"], kind="min",
            item=f"12 V crowbar gate drive at -40 C: TL431B through {R_:.0f} Ohm at the lowest trip (mA) vs 2x the SCR's {igt:.0f} mA IGT max", group=g,
            source=src_o + "; Littelfuse Sxx25x sheet p.2-3 (Fig. 1, 2)",
            note=f"({lo_t:.2f} V - {vref:.3f} V TL431 - {kx_v * vgt:.1f} V VGT cold) / {R_ * (1 + rtol):.1f} Ohm, less {kx_v * vgt / r_gk * 1000:.1f} mA into the 1 kOhm: "
                 f"{i_cold:.0f} mA against {kx_i * igt:.0f} mA (IGT 2x at -40 C, Fig. 1). At 0 C IGT is about 1.4x ({1.4 * igt:.0f} mA). A 40 mA-IGT SCR (2x = 80 mA) "
                 f"would need {(lo_t - vref - kx_v * vgt) / (kx_i * 40e-3 + kx_v * vgt / r_gk) / (1 + rtol):.0f} Ohm or less, where the TL431 would see "
                 f"{(hi_t - vref - 0.7) / ((lo_t - vref - kx_v * vgt) / (kx_i * 40e-3 + kx_v * vgt / r_gk) / (1 + rtol) * (1 - rtol)) * 1000:.0f} mA hot (pulse)")
    i_hot = (hi_t - vref - 0.7) / (R_ * (1 - rtol)) * 1000
    verdict(i_hot, i_max, ["sheet", "repo", "approximate"], item=f"12 V crowbar gate drive hot: TL431B cathode current at the highest trip (mA) vs its {i_max:.0f} mA continuous maximum",
            group=g, source=src_o + "; TI TL431",
            note=f"({hi_t:.2f} V - {vref:.3f} V - 0.7 V gate) / {R_ * (1 - rtol):.1f} Ohm = {i_hot:.0f} mA, and only for the microseconds until the SCR latches "
                 "(gate-controlled turn-on 2 us typical): a pulse, not continuous. #68 puts the TL431BI in SOIC-8 or SOT-89 for its dissipation")
    _ = eased12


def run_case(tr, case_name):
    """Motor powers at the pack's open-circuit voltage, then again at the voltage each motor sees, network solved each time."""
    case = CASES.get(case_name) or EXTRA_CASES[case_name]
    fs = feeds()
    vm, net = None, None
    for _ in range(3):
        vm_used = vm
        p, clipped, servo_i, line_cut = motor_power(tr, case, vm)
        p_aux, i12 = aux_power(servo_i)
        p_aux = np.broadcast_to(p_aux, tr["t"].shape).astype(float)
        net = M.solve_network(p, fs, case["ocv"], M.pack_r(case["cell"]), case["wire_c"], p_aux, brake())
        vm = net["v_motor"]
    net.update(p_motor=p, clipped=clipped, line_cut=line_cut, i12=i12, p_aux=p_aux, feeds=fs, v_used=vm_used)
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


def f997_load_a(rating, t_c):
    """Littelfuse 997: max allowed continuous load (A) at ambient t_c, from the sheet's typical derating table (20 % margin inside)"""
    temps, tab = PR.v(PR.FUSE_997["derate"])
    return float(np.interp(t_c, temps, tab[rating]))


def f997_open_s(mult, which=0):
    """Littelfuse 997 opening time (s) at a multiple of its rating: which=0 minimum, 1 maximum; log-log between the sheet's points"""
    tab = sorted((k, v[which]) for k, v in PR.v(PR.FUSE_997["open_s"]).items() if v[which] is not None)
    if mult < tab[0][0]:
        return math.inf
    for (k0, t0), (k1, t1) in zip(tab, tab[1:]):
        if mult <= k1:
            f = math.log(mult / k0) / math.log(k1 / k0)
            return math.exp(math.log(t0) + f * (math.log(t1) - math.log(t0)))
    (k0, t0), (k1, t1) = tab[-2], tab[-1]                      # beyond the last point: the last segment, extended
    return math.exp(math.log(t1) + math.log(mult / k1) / math.log(k1 / k0) * (math.log(t1) - math.log(t0)))


def f997_carry_row(item, i_rms, i_peak, over_s, rating, group, source, extra=""):
    """A 997 fuse carrying a walk: (a) RMS against the sheet's max allowed load at our in-torso air; (b) the peaks against its
    minimum opening times. The peak multiple is taken on the rating scaled with the derating table (hot fuses open sooner); the
    longest stretch over the nominal rating stands for the stretch at the peak (conservative). The binding check sets the row."""
    amb = PR.v(PR.AMBIENT_C)
    load = f997_load_a(rating, amb)
    eff = rating * load / f997_load_a(rating, 20.0)
    k_pk = i_peak / eff
    m_rms = load / i_rms if i_rms > 0 else math.inf
    if k_pk <= 1.1 or over_s <= 0:
        t_min, m_peak = math.inf, math.inf
    else:
        t_min = f997_open_s(min((k for k in PR.v(PR.FUSE_997["open_s"]) if k >= k_pk), default=k_pk))
        m_peak = t_min / over_s
    peaks = (f"peak {i_peak:.1f} A = {k_pk:.2f}x its {eff:.1f} A rating hot (scaled with the derating table); "
             + (f"over the rating for {over_s*1000:.0f} ms at most against a minimum opening of {t_min:.2f} s there ({m_peak:.1f}x). " if m_peak < math.inf
                else "never over 110 %, where it needs 360,000 s at least. "))
    inputs = ["sheet", "repo", "assumption", "approximate"]
    if m_peak < m_rms:
        return verdict(t_min, over_s, inputs, kind="min", item=item + " (value = min opening s at the peak, limit = longest stretch over the rating s)", group=group,
                       source=source + "; Littelfuse 997 sheet p.3", note=peaks + f"RMS {i_rms:.1f} A against {load:.1f} A allowed at {amb:.0f} C ({m_rms:.1f}x). {extra}")
    return verdict(i_rms, load, inputs, item=item + f" (RMS vs its {load:.1f} A allowed at {amb:.0f} C)", group=group, source=source + "; Littelfuse 997 sheet p.3",
                   note=f"the sheet's max allowed load at {amb:.0f} C (typical derating, 20 % margin inside); {amb:.0f} C is our in-torso air. " + peaks + extra)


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
                        f"Past it the 12 V stops, the relay drops mid-step, and the pre-charge sequencer (fed from it, R2) resets: restarting takes {setup:.0f} ms + {rise:.0f} ms, then a full pre-charge of at least {PR.v(PR.PRECHARGE['min_ms']):.0f} ms. {extra}")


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
    for cn in LOW_CASES:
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
        row = verdict(wpk, m.rated_rpm * M.RPM, ["sheet", "summary"], item=f"{name}: S3a peak speed vs rated speed when the pack is above 48 V (sheet note 2)",
                      group="2 Motors (S3a)", source=S3A["_source"],
                      note="X10-200 sheet note 2: above the rated 48 V the speed must not exceed the rated 74 rpm (7.75 rad/s). A pack charged over 48 V (49.2 everyday, 50.4 full) puts the knee above 48 V.")
        if PR.v(PR.V_CHARGE_LIMIT) <= 48.0 and row["status"] == "fail":
            row.update(status="pass", margin=None, confidence="medium", inputs=sorted(set(row["inputs"] + ["repo"])),
                       note=row["note"] + f" R2 charges to {PR.v(PR.V_CHARGE_LIMIT):.1f} V at most, so the pack is never above 48 V and the note does not apply: "
                            "this rests on the charger's setting. The bus still goes to 51-52 V for milliseconds while the brake works (5 Regen)")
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
        f997_carry_row(f"Feed {name}: {r['fuse_a']:.0f} A 997 fuse carries the walk", r["i_rms"], r["i_peak"], r["time_over_rating_s"], r["fuse_a"], "3 Fuses", src,
                       extra=f"Worst 100 ms I2t {r['i2t_100ms']:.0f} A2s")
    # Leg-board supply pairs (R2 final): each carries its leg's feeds across the waist drum.
    sup_out = {}
    for sp in supplies(hot["feeds"]):
        i = np.nan_to_num(hot["i_supply"][sp.name][ok])
        i_rms, i_pk = rms(i), float(np.abs(i).max())
        dT = i_rms ** 2 * M.wire_r(sp.awg, 1.0, 100.0) / (h * math.pi * od[sp.awg] / 1000)
        win = max(1, int(round(0.1 / dt)))
        sup_out[sp.name] = dict(wire=sp.wire, fuse_a=sp.fuse_a, trunk_m=sp.trunk_m, feeds=[f.name for f in sp.feeds], i_rms=i_rms, i_peak=i_pk,
                                i_rms_1s=window_rms(i, dt, 1.0), drop_peak_v=float(np.nanmax((hot["v_board"] - hot["v_leg"][sp.name])[ok])), dT_steady=dT,
                                time_over_rating_s=_longest_run(np.abs(i) > sp.fuse_a) * dt, i2t_100ms=float(np.convolve(i ** 2, np.ones(win), "valid").max() * dt),
                                r_loop_100c=sp.r_loop(100))
    DETAILS["leg_supply_walker_0.67_low_fresh_hot"] = sup_out
    for name, r in sup_out.items():
        verdict(math.sqrt(r["dT_steady"]), math.sqrt(allow), heat_in, item=f"Leg-board supply {name} ({r['wire']}, {r['trunk_m']:.2f} m with the drum loop): steady heating, current margin",
                group="3 Wires", source=src, note=f"RMS {r['i_rms']:.1f} A -> {r['dT_steady']:.1f} C rise vs {allow:.0f} C allowed. Feeds behind it: {', '.join(r['feeds'])}. "
                f"Wound in the drum the pair cools less than the free-air figure used here")
        verdict(r["drop_peak_v"], 2.0, ["physics", "repo", "approximate"], item=f"Leg-board supply {name}: peak voltage drop central board -> leg board (V) vs 2 V",
                group="3 Wires", source=src, note=f"{r['drop_peak_v']:.2f} V at {r['i_peak']:.1f} A peak, loop {r['r_loop_100c']*1000:.0f} mOhm at 100 C. "
                "Limit ours (2 V of the 20 V room to the motors' minimum); the feed rows above include it")
        f997_carry_row(f"Leg-board supply {name}: {r['fuse_a']:.0f} A 997 fuse carries the walk", r["i_rms"], r["i_peak"], r["time_over_rating_s"], r["fuse_a"], "3 Fuses", src,
                       extra=f"Worst 1 s RMS {r['i_rms_1s']:.1f} A; worst 100 ms I2t {r['i2t_100ms']:.0f} A2s")
    # Fault coordination: bolted fault at the motor end of each feed (behind its supply pair on the leg board), and at the leg board.
    rows = {}
    for cn in ("full_fresh_cool", "low_cold"):
        c = CASES[cn]
        for f in hot["feeds"]:
            r = M.pack_r(c["cell"]) + f.r_upstream(c["wire_c"]) + f.r_trunk(c["wire_c"]) + max(f.r_branch(mn, c["wire_c"]) for mn in f.motors)
            i_f = c["ocv"] / r
            rows[f"{cn}/{f.name}"] = dict(i_fault=i_f, x_branch=i_f / f.fuse_a, x_main=i_f / PR.v(PR.MAIN_FUSE_A),
                                          x_supply=(i_f / f.supply.fuse_a) if f.supply else None)
        for sp in supplies(hot["feeds"]):
            i_f = c["ocv"] / (M.pack_r(c["cell"]) + sp.r_loop(c["wire_c"]))
            rows[f"{cn}/{sp.name}"] = dict(i_fault=i_f, x_branch=i_f / sp.fuse_a, x_main=i_f / PR.v(PR.MAIN_FUSE_A), x_supply=None)
    DETAILS["fault_currents"] = rows
    lo = min(rows.values(), key=lambda r: r["x_branch"])
    hi = max(rows.values(), key=lambda r: r["i_fault"])
    t_main = mida_min_open_s(lo["x_main"])
    lo["main_min_open_s"] = t_main
    t_branch = f997_open_s(lo["x_branch"], 1)
    lo["branch_max_open_s"] = t_branch
    verdict(t_main, t_branch, ["repo", "assumption", "sheet", "approximate"], kind="min",
            item="Fault on one feed: branch fuse clears before the 50 A main (value = main's min opening s, limit = branch fuse's max opening s)", group="3 Fuses",
            source="bolted fault at the motor end; cold pack (our 2.5x of the sheet's cell resistance); MIDA Rev N and Littelfuse 997 opening-time tables",
            note=f"weakest case: {lo['i_fault']:.0f} A = {lo['x_branch']:.1f}x the branch fuse and {lo['x_main']:.2f}x the main. The MIDA-50A needs at least "
                 f"{t_main:.1f} s there; the 997 opens within {t_branch:.2f} s at most (log-log between the sheet's 200 % and 350 % points)")
    for sp in supplies(hot["feeds"]):
        big = max(f.fuse_a for f in sp.feeds)
        w = min((rows[k] for k in rows if k.split("/")[1] in [f.name for f in sp.feeds]), key=lambda r: r["x_supply"])
        i2t = PR.v(PR.FUSE_997["i2t"])
        x_feed = w["i_fault"] / big
        verdict(i2t[sp.fuse_a] / i2t[big], 1.0, ["sheet", "repo", "approximate"], kind="min",
                item=f"Fault on a leg feed behind {sp.name}: its fuse clears before the {sp.fuse_a:.0f} A supply fuse (value = melting I2t ratio, supply over feed)",
                group="3 Fuses", source="R2 final POWER_BOARD.md (MINI 58 V fuses on both boards); Littelfuse 997 sheet p.2-3; bolted fault at the motor end",
                note=f"largest feed fuse behind it {big:.0f} A ({i2t[big]:.0f} A2s typical melting) against the {sp.fuse_a:.0f} A supply fuse ({i2t[sp.fuse_a]:.0f} A2s): "
                     f"{i2t[sp.fuse_a] / i2t[big]:.2f}x, against the 2x our rule asks (the usual rule for one family too), since the feed fuse's clearing I2t "
                     f"(arc included, not on the sheet) is above its melting figure. Weakest fault {w['i_fault']:.0f} A: the {big:.0f} A fuse at {x_feed:.1f}x opens within "
                     f"{f997_open_s(x_feed, 1):.2f} s at most; the {sp.fuse_a:.0f} A at {w['x_supply']:.1f}x needs {f997_open_s(w['x_supply'], 0):.2f} s at least. "
                     "If it is not met, a leg-feed fault may also open the supply fuse and drop that whole leg (the robot stops anyway)")
    verdict(hi["i_fault"], PR.v(PR.FUSE_997["interrupt_a"]), ["sheet"], item="Largest fault current vs branch fuse breaking capacity (1 kA at 58 V DC)", group="3 Fuses",
            source="full fresh pack, short at a feed", note="Littelfuse 997 sheet p.1: interrupting rating 1000 A at 58 V DC")
    r_short = M.pack_r("fresh")
    i_short = PR.v(PR.V_FULL) / r_short
    DETAILS["pack_short_a"] = i_short
    verdict(i_short, PR.v(PR.MAIN_FUSE_BREAK_A), ["sheet", "assumption"], item="Short right after the main fuse vs the MIDA's 1 kA interrupting rating at 58 V DC", group="3 Fuses",
            source="50.4 V (the cells' full charge, if the charger were misset; R2 sets 48.0 V) across the pack alone (12 x 12.8 mOhm sheet + 12 mOhm path, assumed)",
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
    PC = PR.PRECHARGE
    c_uf = PR.v(PR.BUS_CAP_UF)
    extra = PR.v(PR.MOTOR_INPUT_CAP_UF)
    c = (c_uf + (extra or 0)) * 1e-6
    v = PR.v(PR.V_CHARGE_LIMIT)
    r = PR.v(PC["r_ohm"])
    frac = PR.v(PC["close_frac"])
    tau = r * c
    t_frac = -tau * math.log(1 - frac)
    t_close = max(PR.v(PC["min_ms"]) / 1000, t_frac)
    left_1000 = math.exp(-t_close / tau)
    r_src = M.pack_r("fresh")
    inrush = (1 - frac) * v / r_src
    timeout = PR.v(PC["timeout_s"])
    c_max_uf = timeout / (-r * math.log(1 - frac)) * 1e6
    p_start = v * v / r
    DETAILS["precharge"] = dict(r_ohm=r, c_uf=c * 1e6, tau_ms=tau * 1000, t95_ms=t_frac * 1000, t_close_ms=t_close * 1000, left_at_close=left_1000,
                                inrush_a_bound=inrush, inrush_a_1000uf=left_1000 * v / r_src, inrush_a_no_precharge=v / r_src, i_start_a=v / r,
                                p_start_w=p_start, energy_j=0.5 * c * v * v, c_max_uf_for_timeout=c_max_uf, short_energy_j=p_start * timeout)
    src = "R2 POWER_BOARD.md pre-charge sequencing; RC charge of the bus"
    verdict(v / r, PR.v(PC["relay_a"]), ["repo"], item="Pre-charge relay: current at the start (48 V across 47 Ohm) vs its 5 A", group="4 Relay", source=src,
            note=f"{v / r:.2f} A falling with tau {tau * 1000:.0f} ms (1000 uF). The relay also has to break it if the 2 s timeout opens everything with a short: still {v / r:.2f} A")
    mb = PR.v(PR.RELAY["make_break"])
    verdict(inrush, 50.0, ["repo", "sheet", "assumption"], item="Main relay inrush when it closes after pre-charge (5 % of 48 V left, fresh pack) vs the LEV100's 50 A make/break rating", group="4 Relay", source=src + "; TE LEV100 sheet p.5",
            note=f"The sequencer closes at 95 % and no sooner than {PR.v(PC['min_ms']):.0f} ms: at 1000 uF the 150 ms floor governs (95 % at {t_frac * 1000:.0f} ms), {left_1000 * 100:.1f} % left, "
                 f"{left_1000 * v / r_src:.1f} A; with the motors' own capacitance (unknown) the 95 % rule caps it at {inrush:.1f} A through {r_src * 1000:.0f} mOhm. "
                 f"Without pre-charge it was up to {v / r_src:.0f} A, against the sheet's 600 A make-only rating for just {mb['make_only_600a_cycles']} cycles. "
                 f"The 50 A rating is for {mb['make_break_50a_400v_cycles']:,} cycles at 400 V; at 48 V it is easier still")
    FINDINGS.append(dict(group="4 Relay", item="Pre-charge resistor: energy per charge and peak power (47 Ohm TO-220, 20 W class)", value=_r(0.5 * c * v * v), limit=None, margin=None,
                         target=1.5, status="unknown", confidence="medium", inputs=["repo", "unknown"], source=src,
                         note=f"{0.5 * c * v * v:.2f} J per charge at 48 V with 1000 uF (more with the motors' capacitance, bench B5), {p_start:.0f} W at the first instant. "
                              "The part is not named, so its pulse rating is not known; a 20 W TO-220 thick-film part usually takes a few joules in 0.1 s. Check the chosen part's pulse curve"))
    FINDINGS.append(dict(group="4 Relay", item="Pre-charge resistor if the motor side is shorted: 2 s at full voltage before the timeout opens everything", value=_r(p_start * timeout),
                         limit=None, margin=None, target=1.5, status="unknown", confidence="medium", inputs=["repo", "unknown"], source=src,
                         note=f"{p_start:.0f} W for {timeout:.0f} s = {p_start * timeout:.0f} J into the 47 Ohm part, far more than one charge ({0.5 * c * v * v:.1f} J). "
                              "If its pulse rating is lower, the sequencer can give up sooner when the motor side is not rising (say under half the battery side after 3 tau, "
                              f"{3 * tau * 1000:.0f} ms at 1000 uF). A design choice for build round 2"))
    FINDINGS.append(dict(group="4 Relay", item="Pre-charge timeout (2 s) vs the bus capacitance: the most capacitance that still reaches 95 % in time (uF)", value=_r(c_max_uf),
                         limit=None, margin=None, target=1.5, status="unknown", confidence="medium", inputs=["repo", "unknown"], source=src,
                         note=f"{c_max_uf:.0f} uF in all, so the 20 motors' own input capacitance may add up to {c_max_uf - c_uf:.0f} uF before a healthy start times out. "
                              "MyActuator gives no figure; bench B5 measures it"))
    n = runs[("0.67", "low_fresh_hot")]
    ok = ~n["collapse"]
    verdict(rms(n["i_pack"][ok]), PR.v(PR.RELAY["rated_a"]), ["sheet", "approximate"], item="Relay continuous current (pack RMS, walk 0.67 m/s, 40 V) vs 100 A", group="4 Relay",
            source="walker 0.67 m/s, collapsed steps left out", note=f"peaks reach {np.nanmax(n['i_pack'][ok]):.0f} A for milliseconds. Sheet: 100 A continuous with an 8.4 mm2 (8 AWG) conductor, 200 A for 3 minutes; "
                 "a 10 AWG lead runs the terminals a little hotter, far below that at this current")
    FINDINGS.append(dict(group="4 Relay", item="Pre-charge sequencing: what holds the relay open until the bus is charged", value=None, limit=None, margin=None, target=1.5,
                         status="pass", confidence="medium", inputs=["repo"], source="R2 POWER_BOARD.md, Pre-charge sequencing",
                         note=f"R2's sequencer closes the 47 Ohm path first and the main coil only at 95 % and after {PR.v(PC['min_ms']):.0f} ms, then opens the pre-charge relay "
                              f"{PR.v(PC['overlap_ms']):.0f} ms later; a 2 s timeout opens everything. The stop loop feeds both coils in series with the controller's switches, "
                              "so stop cuts both in hardware and the pre-charge path cannot keep the motor line live while stopped. Design only: firmware and the bench check (B5) are open"))
    te = "TE LEV100 sheet p.5 (Farnell copy)"
    i_break = float(np.nanmax(n["i_pack"][ok]))
    verdict(i_break, 200.0, ["sheet", "approximate"], item="Relay breaking the motor line on a stop at the worst moment (walker peak, 40 V) vs the 200 A make/break rating",
            group="4 Relay", source="walker 0.67 m/s; " + te,
            note=f"{i_break:.0f} A at the walker's peak; S3a's peak is 78 A. Sheet, at 400 V: 200 A make/break for {mb['make_break_200a_400v_cycles']} cycles, 100 A for "
                 f"{mb['make_break_100a_400v_cycles']:,}, 50 A for {mb['make_break_50a_400v_cycles']:,}; at 48 V the arc is far shorter, so life is longer (not printed). "
                 "A stop usually breaks far less: kokalos damps 2-4 ms before the contacts open (8 Stop)")
    i_short = PR.v(PR.V_FULL) / M.pack_r("fresh")
    k = i_short / PR.v(PR.MAIN_FUSE_A)
    FINDINGS.append(dict(group="4 Relay", item="Relay carrying a short on the motor side until the main fuse opens", value=_r(i_short), limit=None, margin=None, target=2.0,
                         status="unknown", confidence="medium", inputs=["sheet", "assumption"], source=te + "; OptiFuse MIDA sheet",
                         note=f"{i_short:.0f} A ({k:.1f}x the MIDA-50A, which opens in 0.1-1 s at 5x by its sheet). The LEV100 sheet gives {mb['short_circuit_half_cycle_a']:.0f} A for half a "
                              f"60 Hz cycle (8.3 ms) and 200 A for 3 minutes; nothing covers {i_short:.0f} A for up to 1 s, and 1,000 A break-only is rated for {mb['break_only_1000a_400v_cycles']} cycles. "
                              "Expect contact wear or welding after such a fault: replace or test the relay after any short"))
    verdict(12.0, PR.v(PR.RELAY["pickup_hot_v"]), ["sheet"], kind="min", item="Relay coil: 12 V supply vs the LEV100's 9.6 V maximum pick-up at 85 C", group="4 Relay", source=te + "; DDR-15L-12",
            note="the coil closes reliably from the DDR-15's 12 V with 1.25x in hand at 85 C (8 V at 20 C: 1.5x). Coil wire drop from the power board to the chest is not counted")
    verdict(12.0, PR.v(PR.RELAY["coil_max_v"]), ["sheet"], item="Relay coil: 12 V supply vs the 16 V maximum coil voltage", group="4 Relay", source=te + "; DDR-15L-12")
    FINDINGS.append(dict(group="4 Relay", item="Relay coil drop-out: what opens the relay", value=PR.v(PR.RELAY["dropout_v"]), limit=None, margin=None, target=1.5,
                         status="pass", confidence="high", inputs=["sheet"], source=te,
                         note=f"the contacts open only when the coil falls under {PR.v(PR.RELAY['dropout_v']):.1f} V. A sag of the 12 V supply does not open it; only the stop loop opening "
                              f"or the DDR-15 stopping (a bus dip past its 16 ms hold-up, 6 Converters) does. Release time {PR.v(PR.RELAY['dropout_ms']):.0f} ms"))
    return DETAILS["precharge"]


# ------------------------------------------------------------------------------------------------------------ 5 regeneration
def rise_row(vmax, v0, item, group, source, inputs, note, confidence="medium"):
    """bus rise above the pack voltage v0 vs the room left to the motors' 55 V"""
    room = PR.v(PR.MOTOR_V_MAX) - v0
    rise = vmax - v0
    m_ = room / rise if rise > 0 else math.inf
    target = 2.0 if any(k in ("assumption", "approximate") for k in inputs) else 1.5
    FINDINGS.append(dict(group=group, item=item + f" (value/limit = rise above {v0:.1f} V / room to 55 V)", value=_r(rise), limit=_r(room), margin=_r(m_), target=target,
                         status="pass" if m_ >= target else "marginal" if m_ >= 1 else "fail", confidence=confidence, inputs=sorted(set(inputs)), source=source,
                         note=f"highest {vmax:.2f} V. " + note))
    return FINDINGS[-1]


def worst_regen_j(p_net, dt):
    e_worst = e = 0.0
    for p in p_net:
        e = e + (-p * dt) if p < 0 else 0.0
        e_worst = max(e_worst, e)
    return e_worst


def damping_power(tr, legs_only=None):
    """net power the motors send into the bus when kokalos damps every motor (kd 3) at the trace's fastest moment"""
    kd = PR.v(PR.STOP["damp_kd"])
    cols = legs_only if legs_only is not None else list(range(len(tr["ids"])))
    t_star = int(np.argmax(np.abs(tr["speed"][:, cols]).sum(1)))
    p = 0.0
    for k, mid in enumerate(tr["ids"]):
        if mid in PR.MOTORS:
            m = PR.MOTORS[mid]
            wv = tr["speed"][t_star, k]
            p += float(M.input_power(m, float(np.clip(-kd * wv, -m.peak_nm, m.peak_nm)), wv, standby_w=0.0))
    return p, float(tr["t"][t_star])


def check_regen(runs):
    out = {}
    B = PR.BRAKE
    c = PR.v(PR.BUS_CAP_UF) * 1e-6
    v0 = CASES["full_fresh_cool"]["ocv"]
    von, (_, rbk) = PR.v(B["on_v"]), brake()
    p_cap52 = von ** 2 / rbk
    runs[("0.90", "misset_50v4")] = run_case(TRACES["0.90"], "misset_50v4")
    for key in [("0.50", "full_fresh_cool"), ("0.67", "full_fresh_cool"), ("0.90", "full_fresh_cool"), ("0.90", "misset_50v4")]:
        n = runs[key]
        ip = n["i_pack"]
        dt = float(np.diff(TRACES[key[0]]["t"]).mean())
        p_net = np.nan_to_num(sum(n["p_motor"].values())) + n["p_aux"]
        ocv = (CASES.get(key[1]) or EXTRA_CASES[key[1]])["ocv"]
        e_w = worst_regen_j(p_net, dt)
        iso = isolated_bus(p_net, dt, ocv)
        out["/".join(key)] = dict(regen_peak_w=float(max(0.0, -p_net.min())), regen_peak_a=float(max(0.0, -np.nanmin(ip))), v_board_max=float(np.nanmax(n["v_board"])),
                                  brake_peak_a=float(np.max(n["i_brake"])), brake_j=float(np.sum(n["v_board"] * n["i_brake"]) * dt),
                                  worst_event_j=e_w, v_if_isolated_no_brake=math.sqrt(ocv ** 2 + 2 * e_w / c), isolated=iso, fell=TRACES[key[0]]["fell"])
    DETAILS["regen"] = out
    src_b = f"R2 final brake resistor {PR.v(B['r_ohm']):.1f} Ohm (Arcol HS100) + 3 mOhm switch + 2 x 14 AWG pair, on at 52 V (clamp in the network solve)"
    w = out["0.67/full_fresh_cool"]
    rise_row(w["v_board_max"], v0, "Bus voltage during braking, battery taking the charge (walk 0.67 m/s, 48.0 V charge limit)", "5 Regen", "walker 0.67 m/s; " + src_b,
             ["repo", "sheet", "assumption"], f"regen peak {w['regen_peak_a']:.1f} A into the pack; brake resistor peak {w['brake_peak_a']:.1f} A.")
    fall = out["0.90/full_fresh_cool"]
    rise_row(fall["v_board_max"], v0, "Bus voltage during a fall, battery taking the charge (walker falls at 0.90 m/s, 48.0 V charge limit)", "5 Regen",
             "walker 0.90 m/s trace (falls at 3.15 s); " + src_b, ["repo", "sheet", "assumption", "approximate"],
             f"regen peak {fall['regen_peak_w']:.0f} W; the pack takes {fall['regen_peak_a']:.1f} A and the brake resistor up to {fall['brake_peak_a']:.1f} A ({fall['brake_j']:.1f} J). "
             f"Before R2 (50.4 V, no brake) this was 56.4 V. The brake holds the bus at its {von:.0f} V on-point; the 2x rule on the rise is not met because 52 V sits "
             f"{von - v0:.0f} V above the charge limit and {PR.v(PR.MOTOR_V_MAX) - von:.0f} V under the motors' 55 V")
    mis = out["0.90/misset_50v4"]
    verdict(mis["v_board_max"], PR.v(PR.MOTOR_V_MAX), ["repo", "sheet", "approximate"], item="Bus voltage during a fall if the charger is misset to 50.4 V (pack taking the charge)",
            group="5 Regen", source="walker 0.90 m/s; " + src_b,
            note=f"highest {mis['v_board_max']:.2f} V, brake up to {mis['brake_peak_a']:.1f} A. Margin here is the plain voltage ratio. The knees' 48 V speed note (X10-200 note 2) is the reason for the 48.0 V limit")
    for k, r in (("0.67/full_fresh_cool", w), ("0.90/full_fresh_cool", fall)):
        sp = k.split("/")[0]
        verdict(r["regen_peak_a"], PR.v(PR.CELL_MAX_CHARGE_A), ["sheet", "approximate"], item=f"Regen current into the pack vs the P50B 25 A maximum charge ({'fall' if r['fell'] > 0 else 'walk'} {sp} m/s, 48.0 V)",
                group="5 Regen", source=f"walker {sp} m/s; " + src_b,
                note=f"{r['regen_peak_a']:.1f} A peak for milliseconds. With the brake clamping at {von:.0f} V the pack can take at most ({von:.0f} - {v0:.0f}) V / {M.pack_r('fresh') * 1000:.0f} mOhm "
                     f"= {(von - v0) / M.pack_r('fresh'):.1f} A. Sheet: 25 A maximum (70 C cut-off), 5 A standard")
    for k in ("0.67/full_fresh_cool", "0.90/full_fresh_cool"):
        r = out[k]
        iso = r["isolated"]
        sp = k.split("/")[0]
        rise_row(iso["v_max"], v0, f"Bus voltage if the pack cannot take regen (battery board refusing charge), brake resistor on, worst braking ({'fall' if r['fell'] > 0 else 'walk'} {sp} m/s)",
                 "5 Regen", "50 us time steps of the 1000 uF bus with R2's brake (51/52 V hysteresis) and 10 kOhm bleed",
                 ["repo", "sheet", "approximate"], f"Without the brake: {r['v_if_isolated_no_brake']:.0f} V ({r['worst_event_j']:.2f} J into 1000 uF). "
                 f"Resistor takes {iso['e_res_j']:.1f} J, the switch {iso['e_fet_j']:.2f} J; on for up to {iso['longest_on_s'] * 1000:.0f} ms at a time. "
                 "Same with the relay open, as long as the brake's comparator runs from the motor side (R2)")
    p_peak = max(r["regen_peak_w"] for r in out.values())
    verdict(p_cap52, p_peak, ["repo", "approximate"], kind="min", item="Brake resistor power at its 52 V on-point vs the peak regen power (value = 52^2/R W, limit = peak W)",
            group="5 Regen", source="walker and fall traces; R2 brake resistor",
            note=f"{p_cap52:.0f} W at 52 V ({PR.v(PR.MOTOR_V_MAX) ** 2 / rbk:.0f} W at 55 V) against a {p_peak:.0f} W peak (the fall). The bus capacitor and the pack also take the peak, "
                 f"and the time-stepped rows above show the bus staying under 55 V, but the resistor alone has little margin. For 2x at 52 V it would be {von ** 2 / (2 * p_peak):.2f} Ohm "
                 "(R2: at most about 1.35 Ohm). Pending an S3a fall trace, as R2 says")
    n90 = runs[("0.90", "full_fresh_cool")]
    p90 = np.nan_to_num(sum(n90["p_motor"].values())) + n90["p_aux"]
    sweep = {f"{r:.2f} Ohm": isolated_bus(p90, float(np.diff(TRACES["0.90"]["t"]).mean()), v0, r)["v_max"] for r in (1.2, 1.1, 1.0, 0.82, 0.68)}
    DETAILS["brake_r_sweep_fall_isolated_v_max"] = sweep
    FINDINGS[-1]["note"] += ". Highest bus in the fall with the pack refusing charge, by resistor: " + ", ".join(f"{k} {x:.1f} V" for k, x in sweep.items())
    # Stop with damping while the relay is open
    p_damp, t_s = damping_power(TRACES["0.67"])
    DETAILS["stop_damping"] = dict(t_s=t_s, net_power_w=p_damp)
    if p_damp < 0:
        verdict(p_cap52, -p_damp, ["repo", "sheet", "approximate"], kind="min",
                item="Stop: kokalos damps (kd 3) while the relay is open, legs at their fastest walking moment: brake resistor power at 52 V vs the damping power (W)",
                group="5 Regen", source="walker 0.67 m/s, instant of the largest summed joint speed; damping torque -kd w on every MyActuator motor; R2 brake",
                note=f"Net {-p_damp:.0f} W flows back into a bus with no battery. Without the brake 55 V came in {c * (PR.v(PR.MOTOR_V_MAX) ** 2 - v0 ** 2) / (2 * -p_damp) * 1000:.2f} ms; "
                     f"the brake takes {-p_damp / von:.1f} A of its {von / rbk:.0f} A and holds the bus at 51-52 V")
    # Energy and temperature of the brake resistor
    e_fall = fall["isolated"]["e_res_j"]
    e_stop = 475.0 if p_damp > -475 else -p_damp
    DETAILS["brake_resistor"] = dict(r_ohm=PR.v(B["r_ohm"]), p_at_52v_w=p_cap52, peak_regen_w=p_peak, fall_j=e_fall, stop_bound_j=e_stop,
                                     fall_housing_rise_c=e_fall / PR.v(B["heat_cap_j_k"]),
                                     five_stops_peak_c=housing_peak_c(e_stop, 1.0, PR.v(B["event_gap_s"]), 5),
                                     walk_refusing_avg_w=out["0.67/full_fresh_cool"]["isolated"]["p_avg_w"])
    br = DETAILS["brake_resistor"]
    amb, tmax, cap = PR.v(PR.AMBIENT_C), PR.v(B["housing_max_c"]), PR.v(B["heat_cap_j_k"])
    p_cont = (tmax - amb) / PR.v(B["rth_k_w"])               # continuous watts at a 100 C housing, build's plate estimate
    e_req = PR.v(B["event_j_required"])
    br.update(cont_w_at_100c=p_cont, stops_avg_w=e_stop / PR.v(B["event_gap_s"]), five_stops_rise_k=br["five_stops_peak_c"] - amb)
    verdict(e_fall, PR.v(B["event_j"]), ["repo", "approximate", "unknown"], item="Brake resistor energy in the walker's fall, pack refusing charge (J) vs the HS100's 1 s pulse rating",
            group="5 Regen", source="walker 0.90 m/s, time-stepped isolated bus",
            note=f"housing and plate rise about {br['fall_housing_rise_c']:.1f} C ({cap:.0f} J/K, R2 final's estimate). With the pack taking charge the resistor gets {fall['brake_j']:.1f} J. "
                 f"The Arcol HS100's 1 s overload rating is not read (owner's requirement {e_req:.0f} J). S3a has no fall trace yet")
    verdict(e_stop, PR.v(B["event_j"]), ["repo", "assumption", "unknown"], item="Brake resistor energy after a stop (bound: damping power for 1 s) vs the HS100's 1 s pulse rating",
            group="5 Regen", source="damping row above (walker's fastest moment), or R2's 475 W if lower",
            note=f"the bound is {e_stop:.0f} J; the owner's requirement for the part is {e_req:.0f} J in 1 s ({e_req / e_stop:.2f}x). Arcol's rating is not read, so unknown. "
                 "The real figure depends on how fast the legs come to rest under damping (no stop trace)")
    verdict(br["five_stops_rise_k"], tmax - amb, ["repo", "assumption"], item="Brake resistor housing after five stops 30 s apart: rise over the 40 C air (K) vs 60 K to its 100 C",
            group="5 Regen", source="one-node heat model with R2 final's plate estimate (250 J/K, 2.27 K/W housing to air)",
            note=f"{e_stop:.0f} J in 1 s each time; peak {br['five_stops_peak_c']:.1f} C. Margin on the rise above the air: a pass needs the rise within 30 K (peak 70 C). "
                 "The build sized the plate on a stricter reading (the rise doubled within 30 K). To measure on the bench (B5)")
    verdict(br["stops_avg_w"], p_cont, ["repo", "assumption"], item="Brake resistor average power, a stop every 30 s without end (W) vs the plate's continuous rating at a 100 C housing",
            group="5 Regen", source="R2 final POWER_BOARD.md heat estimate (15 W -> 34 K on the 170 x 120 mm plate)",
            note=f"{e_stop:.0f} J every 30 s is {br['stops_avg_w']:.1f} W against about {p_cont:.1f} W (housing 100 C in 40 C air, build's estimate). A stop every 30 s for long is not a use case")
    verdict(p_cont, PR.v(B["cont_w_required"]), ["repo", "assumption"], kind="min",
            item="Brake plate: continuous W at a 100 C housing (build's estimate) vs the owner's 40 W requirement", group="5 Regen",
            source="R2 final POWER_BOARD.md: 40 W would take the housing to about 130 C on the drawn plate",
            note="the drawn 170 x 120 mm plate meets the five-stop rule (row above) but not 40 W continuous; the 190 x 196 mm plate would",
            superseded="owner, 23 Dec: the five-stop rule governs the brake plate; the 40 W continuous requirement is retired. Bench test B5 measures the housing")
    verdict(br["walk_refusing_avg_w"], p_cont, ["repo", "approximate", "assumption"], item="Brake resistor average power walking with the pack refusing charge (walk 0.67 m/s) vs the plate's continuous rating",
            group="5 Regen", source="walker 0.67 m/s, time-stepped isolated bus", note="walking itself sends back very little")
    return out


# ------------------------------------------------------------------------------------------------------------ 6 converters
def check_converters(runs):
    out = {}
    cs = PR.v(PR.COIL_SUPPLY)
    for cn in LOW_CASES:
        for sp in WALKS:
            n = runs[(sp, cn)]
            ok = ~n["collapse"]
            dt = float(np.diff(TRACES[sp]["t"]).mean())
            out[f"{sp}/{cn}"] = dict(v_min=float(np.nanmin(n["v_board"][ok])), collapse_pct=float(100 * n["collapse"].mean()),
                                     dip_s=coil_dip(n["v_board"], n["collapse"], dt), bel_dip_s=bel_dip(n["v_board"], n["collapse"], dt),
                                     comp_dip_s=comp_dip(n["v_board"], n["collapse"], dt))
    for cn in LOW_CASES:
        k = max((f"{sp}/{cn}" for sp in WALKS), key=lambda q: (out[q]["dip_s"], -out[q]["v_min"]))
        coil_supply_row(out[k]["dip_s"], out[k]["v_min"], f"Relay coil supply (DDR-15L-12) rides through the bus sag (walker {k.split('/')[0]} m/s, {CASES[cn]['about']})",
                        "6 Converters", "walker traces; DDR-15 spec p.3", cell_kinds(cn) + ["sheet"],
                        extra=f"Collapse {out[k]['collapse_pct']:.2f} % of steps.")
        k = max((f"{sp}/{cn}" for sp in WALKS), key=lambda q: (out[q]["bel_dip_s"], -out[q]["v_min"]))
        bel_row(out[k]["bel_dip_s"], out[k]["v_min"], f"12 V converter ({N12}) rides through the bus sag (walker {k.split('/')[0]} m/s, {CASES[cn]['about']})",
                "6 Converters", "walker traces; RECOM RPMGQ-20 sheet p.1", cell_kinds(cn) + ["sheet", "approximate"], extra=f"Collapse {out[k]['collapse_pct']:.2f} % of steps.")
        k = max((f"{sp}/{cn}" for sp in WALKS), key=lambda q: (out[q]["comp_dip_s"], -out[q]["v_min"]))
        comp_row(out[k]["comp_dip_s"], out[k]["v_min"], f"Computer converter (RSDW40G-12) rides through the bus sag (walker {k.split('/')[0]} m/s, {CASES[cn]['about']})",
                 "6 Converters", "walker traces; R2 final POWER_BOARD.md (distributor figures)", cell_kinds(cn) + ["approximate"], extra=f"Collapse {out[k]['collapse_pct']:.2f} % of steps.")
    DETAILS["converters"] = out
    verdict(PR.v(PR.RELAY["coil"])[2], cs[3], ["repo"], item="Relay coil supply load: 0.461 A coil vs 1.25 A rating", group="6 Converters", source="humanoidParts.ts",
            note="R2 also feeds the pre-charge relay's coil and the sequencer's 5 V regulator from it: both small, not quoted")
    vmax = DETAILS["regen"]["0.67/full_fresh_cool"]["v_board_max"]
    verdict(vmax, cs[2], ["repo", "assumption"], item="Relay coil supply input vs 75 V maximum (pack side, braking into the pack at 48.0 V)", group="6 Converters", source="walker 0.67 m/s")
    v_iso = max(r["isolated"]["v_max"] for r in DETAILS["regen"].values())
    DETAILS["regen_v_iso_max"] = v_iso
    verdict(v_iso, PR.v(PR.SERVO_12V["v_abs"])[0], ["sheet", "approximate"], item=f"12 V converter ({N12}, motor side) input vs its 80 V absolute maximum, worst braking with the brake resistor",
            group="6 Converters", source="time-stepped isolated bus, walker and fall traces", note=f"highest {v_iso:.1f} V. Without the brake the fall would have reached about 170 V on the motor side")
    tr = TRACES["0.67"]
    _, _, si, _ = motor_power(tr, CASES["low_fresh_hot"])
    i12 = sum(si.values())
    walk12 = {}
    for sp in WALKS:
        _, _, si_, _ = motor_power(TRACES[sp], CASES["low_fresh_hot"])
        walk12[sp] = (sum(si_.values()), float(np.diff(TRACES[sp]["t"]).mean()))
    stall = 8 * PR.v(PR.STS3250["stall_a"])
    DETAILS["servo_12v"] = dict(walk_mean_a=float(np.mean(i12)), walk_peak_a=float(np.max(i12)), all_stalled_a=stall,
                                per_servo_peak_a={k: float(v.max()) for k, v in si.items()})
    verdict(float(np.max(i12)), PR.v(PR.SERVO_12V["i_out"]), ["sheet"], item=f"12 V converter ({N12}, 20 A): load while walking (8 STS3250)", group="6 Converters",
            source="walker 0.67 m/s, STS3250 spec currents; RECOM RPMGQ-20 sheet p.1",
            note=f"mean {np.mean(i12):.2f} A, peak {np.max(i12):.2f} A; all 8 stalled {stall:.1f} A. The 6 V fingers also come off this line (next rows)")
    fin_all = PR.v(PR.FINGER_SERVOS) * PR.v(PR.STS3032_STALL_A)
    fin_eased = PR.v(PR.FINGER_SERVOS) * PR.v(PR.FINGER_6V["eased_a"])
    st12 = PR.v(PR.SERVO_STALL_12V)
    eased12 = 8 * st12[3] + fin_eased * 6 / 12 / 0.9
    lim_lo = PR.v(PR.SERVO_12V["i_limit"])[0]
    DETAILS["servo_12v"].update(all_blocked_a=stall + fin_all * 6 / 12 / 0.9, all_eased_a=eased12, fingers_blocked_a=fin_all, fingers_eased_a=fin_eased)
    verdict(stall + fin_all * 6 / 12 / 0.9, PR.v(PR.SERVO_12V["i_out"]), ["sheet", "repo", "assumption"],
            item=f"12 V converter ({N12}, 20 A): all 8 STS3250 stalled plus all 12 fingers blocked, before the stall rule eases them (first 0.3 s)", group="6 Converters",
            source="STS3250 spec, humanoidWiring.ts; 6 V module efficiency 90 % assumed; RECOM RPMGQ-20 sheet p.1 and p.4",
            note=f"a fault (owner, 23 Dec): a crash or a jam. Over the brick's {lim_lo:.1f} A over-current limit it hiccups (auto recovery; period not printed) "
                 "until the stall rule eases the servos; theseus then re-homes them. Faster than any readback: the rule makes it short, it cannot prevent the first cut-out")
    verdict(eased12, PR.v(PR.SERVO_12V["i_out"]), ["sheet", "repo", "assumption"],
            item=f"12 V converter ({N12}, 20 A): everything blocked after the stall rule eases it (wrist and neck 40 %, fingers 30 %)", group="6 Converters",
            source="R2 final POWER_BOARD.md, Servo stall rule; RECOM RPMGQ-20 sheet p.1",
            note=f"8 x {st12[3]:.1f} A + fingers {fin_eased:.1f} A at 6 V ({fin_eased * 6 / 12 / 0.9:.1f} A at 12 V). Needs the rule in theseus (requirement)")
    recom_rows(walk12, eased12)
    verdict(fin_all, PR.v(PR.FINGER_6V["i_out"]), ["repo"], item="6 V finger converter (Pololu D24V150F6, 15 A): all 12 STS3032 blocked, before the stall rule eases them",
            group="6 Converters", source="humanoidWiring.ts; R2 final POWER_BOARD.md (Pololu product page)",
            note="for 0.3 s at most with the stall rule. 15 A is typical and falls with input voltage and heat (Pololu's graph, not read here)")
    verdict(fin_eased, PR.v(PR.FINGER_6V["i_out"]), ["repo"], item="6 V finger converter (Pololu D24V150F6, 15 A): all 12 fingers eased by the stall rule",
            group="6 Converters", source="R2 final POWER_BOARD.md, Servo stall rule", note=f"12 x {PR.v(PR.FINGER_6V['eased_a']):.2f} A")
    p_comp = PR.v(PR.COMPUTER_W)[1] + PR.v(PR.USB_W)
    verdict(p_comp, PR.v(PR.COMPUTER_CONVERTER["p_out"]), ["repo", "assumption"], item="Computer converter (RSDW40G-12, 40 W): Jetson kit at 25 W plus USB loads", group="6 Converters",
            source="humanoidParts.ts; R2 final POWER_BOARD.md (distributor figures; sheet not read)",
            note=f"{PR.v(PR.COMPUTER_W)[1]:.0f} W kit + {PR.v(PR.USB_W):.0f} W USB (our figure: six USB-CAN adapters and two hubs). Without the USB loads 1.6x. "
                 "12 V out sits in the kit's 9-20 V jack range (NVIDIA SP-11324-001 p27)")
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
    rel = PR.v(PR.RELAY["dropout_ms"])
    FINDINGS.append(dict(group="8 Stop", item="Order of events after the stop button (value = relay release ms, limit = latest damping start ms)", value=rel, limit=sw[1], margin=None, target=1.5,
                         status="pass", confidence="medium", inputs=["repo", "sheet"], source="humanoidWiring.ts STOP; TE LEV100 sheet p.5",
                         note=f"theseus damps every motor {sw[0]:.0f}-{sw[1]:.0f} ms after the button (with the planned second contact); the stop loop cuts the coil at once and the "
                              f"contacts open about {rel:.0f} ms later (sheet release time; longer with a plain diode across the coil, bench B7). So damping starts with the battery still "
                              "connected, and the brake resistor takes over when the relay opens (5 Regen). The order holds as long as the release stays slower than 4 ms"))
    c = PR.v(PR.BUS_CAP_UF) * 1e-6
    idle = 20 * PR.v(PR.DRIVER_STANDBY_W)
    v0 = PR.v(PR.V_CHARGE_LIMIT)
    t20 = c * (v0 ** 2 - PR.v(PR.MOTOR_V_MIN) ** 2) / (2 * idle) * 1000
    FINDINGS.append(dict(group="8 Stop", item="After the relay opens with the motors idle: time until the bus falls under 20 V", value=_r(t20), limit=None, margin=None, target=2.0,
                         status="unknown", confidence="low", inputs=["assumption", "unknown"], source="1000 uF, 20 drivers at the assumed standby draw",
                         note=f"about {t20:.0f} ms from 48.0 V with 1000 uF only; the motors' own capacitance (unknown) lengthens it. Motors keep listening to commands until then. "
                              "While the legs damp, the brake holds the bus at 51-52 V instead (5 Regen)"))
    rb = PR.v(PR.PRECHARGE["bleed_ohm"])
    t5 = rb * c * math.log(v0 / 5.0)
    FINDINGS.append(dict(group="8 Stop", item="Bleed resistor alone (10 kOhm, drivers off): time for the motor side to fall under 5 V (s)", value=_r(t5), limit=None, margin=None, target=1.5,
                         status="unknown", confidence="medium", inputs=["repo", "unknown"], source="R2 POWER_BOARD.md: 10 kOhm bleed; RC discharge",
                         note=f"{t5:.0f} s per 1000 uF from 48.0 V ({v0 ** 2 / rb:.2f} W in the bleed); longer with the motors' own capacitance (bench B5). Wait this long, or measure, before touching the motor side"))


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
    order = {"fail": 0, "marginal": 1, "unknown": 2, "pass": 3, "superseded": 4}
    (RES / "findings.json").write_text(json.dumps(FINDINGS, indent=1) + "\n")
    L = ["# Findings", "", "Generated by run_all.py. Margin rule: pass needs margin >= 1.5, or >= 2.0 when any input is an assumption or approximate (column 'target'). "
         "Under the target but >= 1 is marginal; under 1 is fail; no limit or a missing input is unknown. "
         "Superseded: a requirement the owner retired, kept for the record and not counted with the others.", "",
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
