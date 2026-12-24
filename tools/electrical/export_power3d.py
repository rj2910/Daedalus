# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy"]
# ///
"""Export the electrical model's own time series for the portal's "Power in 3D" section (Build page).

    uv run tools/electrical/capture_zmp.py                      # once: the walker traces (the fall scenario uses them)
    uv run tools/electrical/export_power3d.py                   # write portal/src/data/power3d/*.json
    uv run tools/electrical/export_power3d.py --s3a <dir>       # also recompute the S3a scenarios from demand.py's npz
    uv run tools/electrical/export_power3d.py --check           # CI: exit 1 if the committed files differ from the model

No new physics: every number is the model's (run_all.run_case, run_all.isolated_bus, details*.json, findings.json, params.py).
This script only picks windows, bins them and rounds.

Scenarios
- walk_s3a_1.0 / walk_s3a_1.5: S3a walking 1.0 / 1.5 m/s, motor lines at 48 V, pack at the 48.0 V charge limit, fresh cells.
- switch_on: pre-charge of the 1000 uF bus through 47 Ohm, the main relay closing at 95 % and >= 150 ms (closed form, the
  same RC the model checks; the numbers are details.json "precharge").
- fall_accepting / fall_refusing: Daedalus's own walker falling at 0.90 m/s (S3a has no fall trace), 48.0 V; the pack
  taking the charge (network solve with the brake clamp) or refusing it (time-stepped isolated bus with the brake).
- stop: S3a 1.0 m/s up to the moment of the largest summed leg speed (details_s3a.json stop_damping), then the stop chain's
  timings from params.py STOP and RELAY and the damping power the model computed for that moment.
- low_cold / low_aged / floor_cold: S3a 1.5 m/s (made at 40 V) with cold (2.5x R) or aged (1.5x R) cells at 40 V, and cold
  at R2's 42 V floor. The cell multiples are assumptions until bench test B3.

Bins: pack and bus every 10 ms (the same bins as results/s3a_pack_10ms.csv: max and mean current, lowest board voltage),
motors and feeds every 20 ms (each motor at the 2 ms step with its highest phase current in the bin). Steps where the
network has no stable solution (collapse) are left out of every statistic and flagged; a bin with only collapsed steps
has null values.

S3a traces are not in git (see s3a.py), so CI cannot recompute the S3a scenarios. --check then verifies them against the
committed s3a_pack_10ms.csv (every bin must match) and recomputes everything else in full.
"""
from __future__ import annotations

import csv
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_all as R  # noqa: E402
import model as M  # noqa: E402
import params as PR  # noqa: E402
import s3a as S3  # noqa: E402

ROOT = HERE.parents[1]
OUT = ROOT / "portal" / "src" / "data" / "power3d"
RES = HERE / "results"
PACK_DT, MOTOR_DT = 0.01, 0.02
WINDOW_S = 4.0
S3A_IDS = ("walk_s3a_1.0", "walk_s3a_1.5", "stop", "low_cold", "low_aged", "floor_cold")
# Numbers may differ in the last digits between machines (MuJoCo on Linux and macOS): the check allows this much.
TOL_ABS, TOL_REL = 0.06, 0.01


def rd(x, nd=2):
    if x is None:
        return None
    x = float(x)
    return None if not math.isfinite(x) else round(x, nd)


def arr(a, nd=2):
    return [rd(x, nd) for x in a]


def src(p: PR.P) -> str:
    return f"{p.source} [{p.kind}]"


# ---------------------------------------------------------------------------------------------------- binning
def bin_pack(t, net, s0, s1, ocv, refusing=None):
    """10 ms bins of pack current and board voltage over steps s0..s1 (2 ms steps), as s3a.py bins its CSV."""
    dt = float(np.diff(t).mean())
    b = max(1, int(round(PACK_DT / dt)))
    out = dict(t=[], i_max=[], i_mean=[], i_min=[], v_min=[], v_max=[], collapse=[], brake_a=[], i12=[])
    i12 = np.broadcast_to(np.asarray(net["i12"], float), t.shape)
    for j in range(s0, s1 - b + 1, b):
        sl = slice(j, j + b)
        ok = ~net["collapse"][sl]
        out["t"].append(rd(t[j] - t[s0], 3))
        out["collapse"].append(int((~ok).any()))
        out["i12"].append(rd(np.max(i12[sl]), 2))
        if refusing is not None:                      # pack refusing charge: the isolated bus, pack current not modelled
            out["v_min"].append(rd(np.min(refusing["v_trace"][sl])))
            out["v_max"].append(rd(np.max(refusing["v_trace"][sl])))
            out["brake_a"].append(rd(np.max(refusing["i_brake_trace"][sl])))
            for k in ("i_max", "i_mean", "i_min"):
                out[k].append(None)
            continue
        if not ok.any():
            for k in ("i_max", "i_mean", "i_min", "v_min", "v_max", "brake_a"):
                out[k].append(None)
            continue
        ip, vb = net["i_pack"][sl][ok], net["v_board"][sl][ok]
        out["i_max"].append(rd(np.max(ip)))
        out["i_mean"].append(rd(np.mean(ip)))
        out["i_min"].append(rd(np.min(ip)))
        out["v_min"].append(rd(np.min(vb)))
        out["v_max"].append(rd(np.max(vb)))
        out["brake_a"].append(rd(np.max(net["i_brake"][sl][ok])))
    return out


def bin_motors(tr, net, case, s0, s1):
    """20 ms bins per MyActuator motor, at the step with the highest phase current, and per feed (mean and peak)."""
    t = tr["t"]
    dt = float(np.diff(t).mean())
    b = max(1, int(round(MOTOR_DT / dt)))
    starts = list(range(s0, s1 - b + 1, b))
    motors, feeds = {}, {}
    for k, (n, mid) in enumerate(zip(tr["motors"], tr["ids"])):
        if mid not in PR.MOTORS:
            continue
        m = PR.MOTORS[mid]
        vu = net["v_used"]
        volts = case["ocv"] if vu is None else np.nan_to_num(vu[n], nan=0.5 * case["ocv"])
        Tc, cap, _ = R.driver_torque(m, tr["torque"][:, k], tr["speed"][:, k], volts)
        # what the driver allows: the torque-speed line when pushing, the peak when braking (as driver_torque clips)
        cap = np.where(Tc * tr["speed"][:, k] > 0, np.broadcast_to(cap, Tc.shape), m.peak_nm)
        iph = M.phase_current(m, Tc)
        rec = dict(i=[], isup=[], w=[], tq=[], ta=[], v=[])
        for j in starts:
            sl = np.arange(j, j + b)
            ok = sl[~net["collapse"][sl]]
            if len(ok) == 0:
                for kk in rec:
                    rec[kk].append(None)
                continue
            s = int(ok[np.argmax(iph[ok])])
            rec["i"].append(rd(iph[s], 1))
            rec["isup"].append(rd(net["i_motor"][n][s], 2))
            rec["w"].append(rd(tr["speed"][s, k], 2))
            rec["tq"].append(rd(Tc[s], 1))
            rec["ta"].append(rd(cap[s], 1))
            rec["v"].append(rd(net["v_motor"][n][s], 1))
        motors[n] = rec
    for f in net["feeds"]:
        fi = net["i_feed"][f.name]
        rec = dict(i=[], ip=[])
        for j in starts:
            sl = np.arange(j, j + b)
            ok = sl[~net["collapse"][sl]]
            rec["i"].append(rd(np.mean(fi[ok]), 2) if len(ok) else None)
            rec["ip"].append(rd(np.max(np.abs(fi[ok])), 2) if len(ok) else None)
        feeds[f.name] = rec
    supplies = {}
    for sp in R.supplies(net["feeds"]):                    # leg-board supply pairs: the summed current of the feeds behind them
        si = net["i_supply"][sp.name]
        rec = dict(i=[], ip=[], v=[])
        for j in starts:
            sl = np.arange(j, j + b)
            ok = sl[~net["collapse"][sl]]
            rec["i"].append(rd(np.mean(si[ok]), 2) if len(ok) else None)
            rec["ip"].append(rd(np.max(np.abs(si[ok])), 2) if len(ok) else None)
            rec["v"].append(rd(np.min(net["v_leg"][sp.name][ok]), 2) if len(ok) else None)
        supplies[sp.name] = rec
    return dict(motor_t=[rd(t[j] - t[s0], 3) for j in starts], motors=motors, feeds=feeds, supplies=supplies)


def window(t, centre_s, length=WINDOW_S):
    dt = float(np.diff(t).mean())
    n = int(round(length / dt))
    c = int(np.searchsorted(t, centre_s))
    s0 = int(np.clip(c - n // 2, 0, max(0, len(t) - n)))
    s0 -= s0 % align(t)                  # on the same 10 ms grid as s3a_pack_10ms.csv (bins from step 0)
    return s0, min(len(t), s0 + n)


def align(t):
    return max(1, int(round(MOTOR_DT / float(np.diff(t).mean()))))


def case_info(cn):
    c = R.CASES.get(cn) or R.EXTRA_CASES[cn]
    return dict(name=cn, ocv=c["ocv"], cell=c["cell"], about=c["about"], r_pack_mohm=rd(M.pack_r(c["cell"]) * 1000, 1))


# ---------------------------------------------------------------------------------------------------- scenarios
def scen_walk(traces, tag, sid, label):
    tr, cn = traces[tag], "full_fresh_cool"
    net = R.run_case(tr, cn)
    ok = ~net["collapse"]
    peak_t = float(tr["t"][np.argmax(np.where(ok, net["i_pack"], -np.inf))])
    s0, s1 = window(tr["t"], peak_t)
    return dict(id=sid, label=label, kind="walk", source=tr["source"], case=case_info(cn), t0_s=rd(tr["t"][s0], 3),
                note=f"4 s of the 17 s run, centred on its highest pack current (t = {peak_t:.2f} s).",
                pack=bin_pack(tr["t"], net, s0, s1, R.CASES[cn]["ocv"]), **bin_motors(tr, net, R.CASES[cn], s0, s1),
                relay=[dict(t=0.0, state="closed")], events=[])


def scen_low(traces, tag, cn, sid, label):
    tr = traces[tag]
    net = R.run_case(tr, cn)
    col = np.flatnonzero(net["collapse"])
    if len(col):
        centre, why = float(tr["t"][col[0]]), "its first collapse"
    else:
        vb = np.where(net["collapse"], np.inf, net["v_board"])
        centre, why = float(tr["t"][np.argmin(vb)]), "its lowest board voltage"
    s0, s1 = window(tr["t"], centre)
    seg = net["collapse"][s0:s1]
    dip = R.bel_dip(net["v_board"][s0:s1], seg, float(np.diff(tr["t"]).mean()))
    return dict(id=sid, label=label, kind="low", source=tr["source"], case=case_info(cn), t0_s=rd(tr["t"][s0], 3),
                note=f"4 s of the 17 s run, centred on {why} (t = {centre:.2f} s). Collapsed steps: {100 * seg.mean():.2f} % of this window, "
                     f"{100 * net['collapse'].mean():.2f} % of the run. Longest stretch under the 12 V brick's {PR.v(PR.SERVO_12V['uvlo'])[1]:.1f} V turn-off in this window: {dip * 1000:.0f} ms.",
                pack=bin_pack(tr["t"], net, s0, s1, (R.CASES[cn])["ocv"]), **bin_motors(tr, net, R.CASES[cn], s0, s1),
                relay=[dict(t=0.0, state="closed")], events=[])


def scen_stop(traces):
    det = json.loads((RES / "details_s3a.json").read_text())["stop_damping"]
    tag, t_stop, p_damp = det["tag"], float(det["t_s"]), float(det["net_power_w"])
    tr, cn = traces[tag], "full_fresh_cool"
    net = R.run_case(tr, cn)
    s1 = int(np.searchsorted(tr["t"], t_stop)) + 1
    s0 = max(0, s1 - int(round(2.0 / float(np.diff(tr["t"]).mean()))))
    s0 -= s0 % align(tr["t"])
    t_rel = float(tr["t"][s1 - 1] - tr["t"][s0])
    sw = PR.v(PR.STOP["software_damp_ms"])
    rel = PR.v(PR.RELAY["dropout_ms"])
    von, voff = PR.v(PR.BRAKE["on_v"]), PR.v(PR.BRAKE["off_v"])
    after = dict(damping_w=rd(-p_damp, 0), brake_a=rd(-p_damp / von, 1), bus_v=[voff, von],
                 brake_capacity_a=rd(von / R.brake()[1], 0),
                 note=f"After the relay opens the legs send {-p_damp:.0f} W back (kokalos damping, kd {PR.v(PR.STOP['damp_kd']):.0f}, at this moment). "
                      f"The brake resistor takes {-p_damp / von:.1f} A of its {von / R.brake()[1]:.0f} A and holds the bus at {voff:.0f}-{von:.0f} V. "
                      "How fast the legs then come to rest is not modelled (no stop trace), so motor currents after the stop are not shown.")
    return dict(id="stop", label="Emergency stop", kind="stop", source=tr["source"], case=case_info(cn), t0_s=rd(tr["t"][s0], 3),
                note=f"S3a {tag} walking for 2 s up to t = {t_stop:.2f} s, the moment of the largest summed leg speed (details_s3a.json stop_damping); "
                     "the stop button is pressed there.",
                pack=bin_pack(tr["t"], net, s0, s1, R.CASES[cn]["ocv"]), **bin_motors(tr, net, R.CASES[cn], s0, s1),
                relay=[dict(t=0.0, state="closed"), dict(t=rd(t_rel + rel / 1000, 3), state="open")],
                events=[dict(t=rd(t_rel, 3), label="Stop button", detail="The stop loop cuts the relay coil (hardware)."),
                        dict(t=rd(t_rel + sw[1] / 1000, 3), label=f"Motors damped ({sw[0]:.0f}-{sw[1]:.0f} ms)",
                             detail=f"theseus/kokalos damp every motor (kp 0, kd {PR.v(PR.STOP['damp_kd']):.0f}) {sw[0]:.0f}-{sw[1]:.0f} ms after the button: "
                                    + src(PR.STOP["software_damp_ms"])),
                        dict(t=rd(t_rel + rel / 1000, 3), label=f"Relay opens ({rel:.0f} ms)", detail=src(PR.RELAY["dropout_ms"]))],
                after=after)


def scen_switch_on():
    pc = json.loads((RES / "details.json").read_text())["precharge"]
    v, r = PR.v(PR.V_CHARGE_LIMIT), pc["r_ohm"]
    tau, t_close = pc["tau_ms"] / 1000, pc["t_close_ms"] / 1000
    overlap = PR.v(PR.PRECHARGE["overlap_ms"]) / 1000
    bel_on = PR.v(PR.SERVO_12V["uvlo"])[0]
    dt = 0.005
    t = np.arange(0.0, t_close + overlap + 0.1 + 1e-9, dt)
    vb = np.where(t < t_close, v * (1 - np.exp(-t / tau)), v)
    ipre = np.where(t < t_close, (v - vb) / r, np.where(t < t_close + overlap, 0.0, 0.0))
    t_bel = -tau * math.log(1 - bel_on / v)
    pack = dict(t=arr(t, 3), i_max=arr(ipre, 3), i_mean=arr(ipre, 3), i_min=arr(ipre, 3), v_min=arr(vb), v_max=arr(vb),
                collapse=[0] * len(t), brake_a=[0.0] * len(t), i12=[None] * len(t))
    return dict(id="switch_on", label="Switch-on with pre-charge", kind="switch_on",
                source="details.json precharge (R2 POWER_BOARD.md pre-charge sequencing; RC charge of the 1000 uF bus through 47 Ohm)",
                case=case_info("full_fresh_cool"), t0_s=0.0, pack_dt=dt,
                note=f"Bus = {v:.1f} V x (1 - e^(-t/{pc['tau_ms']:.0f} ms)); pre-charge current = (battery - bus) / {r:.0f} Ohm. "
                     f"The 20 motors' own input capacitance is unknown (bench B5), so the real charge is slower. "
                     "Current shown is the pre-charge path only; the computer and the coil supply (battery side) are not included.",
                pack=pack, motor_t=[], motors={}, feeds={}, supplies={},
                relay=[dict(t=0.0, state="precharge"), dict(t=rd(t_close, 3), state="closed")],
                events=[dict(t=rd(t_bel, 3), label=f"12 V brick starts (bus {bel_on:.0f} V)", detail=src(PR.SERVO_12V["uvlo"])),
                        dict(t=rd(pc["t95_ms"] / 1000, 3), label="Bus at 95 %", detail=f"{pc['t95_ms']:.0f} ms: " + src(PR.PRECHARGE["close_frac"])),
                        dict(t=rd(t_close, 3), label=f"Main relay closes ({pc['t_close_ms']:.0f} ms)",
                             detail=f"inrush {pc['inrush_a_1000uf']:.1f} A for microseconds ({pc['left_at_close'] * 100:.1f} % of {v:.1f} V left); "
                                    f"without pre-charge it would be up to {pc['inrush_a_no_precharge']:.0f} A. " + src(PR.PRECHARGE["min_ms"])),
                        dict(t=rd(t_close + overlap, 3), label="Pre-charge relay opens", detail=src(PR.PRECHARGE["overlap_ms"]))],
                after=dict(inrush_a=rd(pc["inrush_a_1000uf"], 1), i_start_a=rd(pc["i_start_a"], 3), energy_j=rd(pc["energy_j"], 2),
                           tau_ms=rd(pc["tau_ms"], 1), t_close_ms=rd(pc["t_close_ms"], 1)))


def scen_fall(refusing: bool):
    tr, cn = R.TRACES["0.90"], "full_fresh_cool"
    net = R.run_case(tr, cn)
    dt = float(np.diff(tr["t"]).mean())
    iso = None
    if refusing:
        p_net = np.nan_to_num(sum(net["p_motor"].values())) + net["p_aux"]
        iso = R.isolated_bus(p_net, dt, R.CASES[cn]["ocv"], trace=True)
    s0, s1 = 0, len(tr["t"])
    rb = PR.v(PR.BRAKE["r_ohm"])
    if refusing:
        note = (f"The battery board refuses charge: the 1000 uF bus with the {rb:g} Ohm brake (on at 52 V, off at 51 V) and the 10 kOhm bleed, "
                f"time-stepped. Highest bus {iso['v_max']:.2f} V; the resistor takes {iso['e_res_j']:.1f} J. Pack current is not modelled in this case "
                "(it only supplies, never takes charge). Motor figures are the same as with the pack accepting.")
    else:
        note = (f"The pack takes the charge; the brake ({rb:g} Ohm) clamps the bus at its 52 V on-point in the network solve. "
                f"Highest bus {np.nanmax(net['v_board']):.2f} V; regen into the pack up to {max(0.0, -np.nanmin(net['i_pack'])):.1f} A.")
    return dict(id="fall_refusing" if refusing else "fall_accepting",
                label="Fall, pack refusing charge" if refusing else "Fall, pack accepting charge", kind="fall",
                source=tr["source"] + " (Daedalus's own ZMP walker, a stress case: S3a has no fall trace)", case=case_info(cn), t0_s=0.0,
                note=note + f" The trace ends where the walker falls (sim/walk_zmp.py stops there and reports fell = {tr['fell']:.2f}).",
                pack=bin_pack(tr["t"], net, s0, s1, R.CASES[cn]["ocv"], refusing=iso), **bin_motors(tr, net, R.CASES[cn], s0, s1),
                relay=[dict(t=0.0, state="closed")],
                events=[dict(t=rd(tr["t"][-1] - tr["t"][s0], 3), label="Walker falls (trace ends)", detail="sim/walk_zmp.py's 0.90 m/s run stops at the fall")],
                peak=dict(v_max=rd(iso["v_max"] if refusing else np.nanmax(net["v_board"])),
                          brake_j=rd(iso["e_res_j"] if refusing else float(np.sum(net["v_board"] * net["i_brake"]) * dt), 1)))


# ---------------------------------------------------------------------------------------------------- static data
PART_RULES = [   # (part key, regex on item) in order; first match wins. Motor and feed names are matched before these.
    ("coil_supply", r"coil supply|DDR-15"),
    ("converter_6v", r"6 V finger|Pololu"),
    ("converter_12v", r"12 V converter|Bel\b|RECOM|STS3250|12 V servo|servo daisy"),
    ("computer", r"19 V computer|[Cc]omputer converter"),
    ("brake_resistor", r"[Bb]rake resistor"),
    ("main_fuse", r"[Mm]ain fuse|MIDA|Short right after the main fuse"),
    ("contactor", r"^(Main relay|Relay|Order of events|After the relay opens|Bleed resistor)"),
    ("power_board", r"[Pp]re-charge|Fault on one feed|branch fuse|[Bb]us voltage|[Bb]us rise|bus if the pack"),
    ("battery", r"[Pp]ack|[Bb]us collapse|open-circuit pack|[Rr]egen current|board voltage"),
]
GROUP_PART = {"7 CAN": "computer", "8 Stop": "contactor"}


def part_of(f, motor_names, feed_names, supply_names=()):
    item = f["item"]
    m = re.match(r"(?:S3a feed |Feed )(\w+)", item)
    if m and m.group(1) in feed_names:
        return "feed:" + m.group(1)
    m = re.match(r"(\w+):", item)
    if m and m.group(1) in motor_names:
        return "motor:" + m.group(1)
    for sp in supply_names:                                 # leg-board supply pairs: "Leg-board supply leg_board_a ...", "... behind leg_board_a ..."
        if re.search(rf"\b{re.escape(sp)}\b", item):
            return "supply:" + sp
    for key, rx in PART_RULES:
        if re.search(rx, item):
            return key
    return GROUP_PART.get(f["group"], "power_board")


def static(traces_any):
    ids = {leg["motor_joint"]: leg["actuator"] for tr in R.SPEC["transmissions"] for leg in tr["legs"]}
    ids.update({j["name"]: j["actuator"] for j in R.SPEC["joints"] if j.get("actuator")})
    motors = {}
    for n, mid in sorted(ids.items()):
        if mid not in PR.MOTORS:
            continue
        m = PR.MOTORS[mid]
        motors[n] = dict(model=m.model, rated_a=m.rated_a, peak_a=m.peak_a, rated_nm=m.rated_nm, peak_nm=m.peak_nm,
                         no_load_rad_s_48v=rd(m.no_load_rpm * M.RPM * 48.0 / m.v_rated, 2), sheet=m.sheet)
    fs = R.feeds()
    feeds = [dict(name=f.name, motors=f.motors, fuse_a=f.fuse_a, wire=f.wire, supply=f.supply.name if f.supply else None) for f in fs]
    supplies = [dict(name=sp.name, feeds=[f.name for f in sp.feeds], fuse_a=sp.fuse_a, wire=sp.wire, length_m=rd(sp.trunk_m, 3)) for sp in R.supplies(fs)]
    limits = dict(
        floor_v=dict(v=PR.v(PR.V_WALK_FLOOR), label="42 V walking floor (cold or aged)", source=src(PR.V_WALK_FLOOR)),
        charge_v=dict(v=PR.v(PR.V_CHARGE_LIMIT), label="48.0 V charge limit", source=src(PR.V_CHARGE_LIMIT)),
        motor_max_v=dict(v=PR.v(PR.MOTOR_V_MAX), label="55 V motor limit", source=src(PR.MOTOR_V_MAX)),
        motor_min_v=dict(v=PR.v(PR.MOTOR_V_MIN), label="20 V motor minimum", source=src(PR.MOTOR_V_MIN)),
        bel_off_v=dict(v=PR.v(PR.SERVO_12V["uvlo"])[1], label=f"{PR.v(PR.SERVO_12V['uvlo'])[1]:.1f} V: 12 V brick stops", source=src(PR.SERVO_12V["uvlo"])),
        brake_on_v=dict(v=PR.v(PR.BRAKE["on_v"]), label="52 V brake on", source=src(PR.BRAKE["on_v"])),
        low_v=dict(v=PR.v(PR.V_LOW), label="40 V low charge", source=src(PR.V_LOW)),
        main_fuse_a=dict(v=PR.v(PR.MAIN_FUSE_A), label="50 A main fuse", source=src(PR.MAIN_FUSE_A)),
        brake_r_ohm=dict(v=PR.v(PR.BRAKE["r_ohm"]), label="brake resistor", source=src(PR.BRAKE["r_ohm"])),
    )
    loads = dict(computer_w=dict(v=PR.v(PR.COMPUTER_W)[1], source=src(PR.COMPUTER_W)),
                 usb_w=dict(v=PR.v(PR.USB_W), source=src(PR.USB_W)),
                 coil_w=dict(v=PR.v(PR.RELAY["coil"])[3], source="TE LEV100 coil (params.py RELAY coil)"),
                 converter_eff=dict(v=PR.v(PR.CONVERTER_EFF), source=src(PR.CONVERTER_EFF)))
    return motors, feeds, supplies, limits, loads


def findings_export(motor_names, feed_names, supply_names=()):
    rows = json.loads((RES / "findings.json").read_text())
    out = []
    for f in rows:
        if f["status"] == "superseded":                     # retired by the owner: listed in index.superseded, not drawn
            continue
        out.append(dict(id=len(out), part=part_of(f, motor_names, feed_names, supply_names), group=f["group"], item=f["item"], value=f["value"], limit=f["limit"],
                        margin=f["margin"], target=f["target"], status=f["status"], confidence=f["confidence"], source=f["source"], note=f["note"]))
    counts = {s: sum(r["status"] == s for r in rows) for s in ("pass", "marginal", "fail", "unknown")}
    return out, counts


# ---------------------------------------------------------------------------------------------------- build / check
def build(s3a_dir: Path | None):
    for sp in ("0.50", "0.67", "0.90"):
        tr = R.load_trace(sp)
        if tr is None:
            sys.exit(f"missing results/traces_zmp_{sp}.npz: run  uv run tools/electrical/capture_zmp.py  first")
        R.TRACES[sp] = tr
    files = {}
    if s3a_dir is not None:
        traces = {tag: S3.load(s3a_dir, tag, R.TRACES["0.67"], R.S3A) for tag in S3.TAGS}
        if any(v is None for v in traces.values()):
            sys.exit(f"missing demand_full_<tag>.npz in {s3a_dir}")
        files["walk_s3a_1.0"] = scen_walk(traces, "48v_1.0", "walk_s3a_1.0", "Normal walk, S3a 1.0 m/s")
        files["walk_s3a_1.5"] = scen_walk(traces, "48v_1.5", "walk_s3a_1.5", "Normal walk, S3a 1.5 m/s")
        files["stop"] = scen_stop(traces)
        files["low_cold"] = scen_low(traces, "40v_1.5", "low_cold", "low_cold", "Cold battery, 40 V")
        files["low_aged"] = scen_low(traces, "40v_1.5", "low_aged_hot", "low_aged", "Aged battery, 40 V, hot")
        files["floor_cold"] = scen_low(traces, "40v_1.5", "floor_cold", "floor_cold", "Cold battery at the 42 V floor")
    files["switch_on"] = scen_switch_on()
    files["fall_accepting"] = scen_fall(False)
    files["fall_refusing"] = scen_fall(True)
    motors, feeds, supplies, limits, loads = static(None)
    fnd, counts = findings_export(set(motors), {f["name"] for f in feeds}, [sp["name"] for sp in supplies])
    order = ["walk_s3a_1.0", "walk_s3a_1.5", "switch_on", "fall_accepting", "fall_refusing", "stop", "low_cold", "low_aged", "floor_cold"]
    index = dict(
        generated_by="tools/electrical/export_power3d.py (from run_all.py, details*.json, findings.json, params.py)",
        label="Simulation, not measured",
        b3_note="The cold and aged cell resistances (2.5x and 1.5x the P50B sheet's 12.8 mOhm) are assumptions until bench test B3.",
        pack_dt=PACK_DT, motor_dt=MOTOR_DT, counts=counts, limits=limits, loads=loads, motors=motors, feeds=feeds, supplies=supplies,
        scenarios=[dict(id=k, file=f"scen_{k}.json") for k in order],
        superseded=[dict(item=f["item"], note=f["note"]) for f in json.loads((RES / "findings.json").read_text()) if f["status"] == "superseded"],
    )
    return index, files, fnd


def write_json(path: Path, obj):
    path.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False) + "\n")


def close(a, b, where, errs):
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            errs.append(f"{where}: keys differ {sorted(set(a) ^ set(b))[:6]}")
            return
        for k in a:
            close(a[k], b[k], f"{where}.{k}", errs)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            errs.append(f"{where}: length {len(a)} vs {len(b)}")
            return
        for i, (x, y) in enumerate(zip(a, b)):
            close(x, y, f"{where}[{i}]", errs)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        if abs(a - b) > TOL_ABS + TOL_REL * max(abs(a), abs(b)):
            errs.append(f"{where}: {a} vs {b}")
    elif a != b:
        errs.append(f"{where}: {str(a)[:60]!r} vs {str(b)[:60]!r}")


def check_s3a_against_csv(scen, errs):
    """Each 10 ms pack bin of an S3a scenario must equal the committed results/s3a_pack_10ms.csv row (non-collapsed bins)."""
    tag = {"walk_s3a_1.0": "48v_1.0", "walk_s3a_1.5": "48v_1.5", "low_cold": "40v_1.5", "low_aged": "40v_1.5"}.get(scen["id"])
    if scen["id"] == "stop":
        tag = json.loads((RES / "details_s3a.json").read_text())["stop_damping"]["tag"]
    if tag is None:
        return 0                     # the 42 V floor cases are not in the CSV (s3a.py keeps it small)
    rows = {}
    with open(RES / "s3a_pack_10ms.csv") as fh:
        for r in csv.DictReader(fh):
            if r["tag"] == tag and r["case"] == scen["case"]["name"]:
                rows[round(float(r["t_s"]), 3)] = r
    p, n = scen["pack"], 0
    for k, t in enumerate(p["t"]):
        r = rows.get(round(t + scen["t0_s"], 3))
        if r is None:
            errs.append(f"{scen['id']}: no CSV row at t = {t + scen['t0_s']:.3f}")
            continue
        if p["collapse"][k] or int(r["collapse"]):
            continue
        for key, col in (("i_max", "i_pack_max_a"), ("i_mean", "i_pack_mean_a"), ("v_min", "v_board_min_v")):
            if abs(p[key][k] - float(r[col])) > 0.011:
                errs.append(f"{scen['id']} t={t:.2f}: {key} {p[key][k]} vs CSV {r[col]}")
        n += 1
    return n


def main():
    check = "--check" in sys.argv
    s3a_dir = Path(sys.argv[sys.argv.index("--s3a") + 1]) if "--s3a" in sys.argv else None
    index, files, fnd = build(s3a_dir)
    if not check:
        OUT.mkdir(parents=True, exist_ok=True)
        for sid in S3A_IDS:
            if sid not in files and not (OUT / f"scen_{sid}.json").exists():
                sys.exit(f"scen_{sid}.json is not committed yet: run once with --s3a <dir>")
        write_json(OUT / "index.json", index)
        write_json(OUT / "findings.json", fnd)
        for sid, sc in files.items():
            write_json(OUT / f"scen_{sid}.json", sc)
        sizes = {p.name: p.stat().st_size for p in sorted(OUT.glob("*.json"))}
        print("wrote", OUT.relative_to(ROOT), {k: f"{v / 1024:.0f} kB" for k, v in sizes.items()})
        print("findings:", index["counts"])
    errs: list[str] = []
    close(index, json.loads((OUT / "index.json").read_text()), "index", errs)
    close(fnd, json.loads((OUT / "findings.json").read_text()), "findings", errs)
    for sid, sc in files.items():
        close(sc, json.loads((OUT / f"scen_{sid}.json").read_text()), sid, errs)
    csv_bins = 0
    for sid in S3A_IDS:
        sc = json.loads((OUT / f"scen_{sid}.json").read_text())
        csv_bins += check_s3a_against_csv(sc, errs)
    recomputed = sorted(files)
    print(f"recomputed and compared: {', '.join(recomputed)}; S3a scenarios checked against s3a_pack_10ms.csv: {csv_bins} bins")
    if errs:
        print(f"{len(errs)} differences between the model and portal/src/data/power3d (first 20):")
        print("\n".join("  " + e for e in errs[:20]))
        print("Rerun  uv run tools/electrical/export_power3d.py  (with --s3a <dir> for the S3a scenarios) and commit the result.")
        sys.exit(1)
    print("power3d export matches the model")


if __name__ == "__main__":
    main()
