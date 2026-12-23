"""S3a, the chosen walking policy: its full torque and speed traces through the electrical model.

The traces come from training/locomotion/demand.py (knossos's demand_s3a.py wrapper) run on the CPU with the S3a weights read in
place (never copied): see README, "S3a traces". They are not in git (weights and large traces stay out). What is committed:
  results/findings_s3a.json   the S3a findings, merged into findings.md by every run (CI too)
  results/details_s3a.json    the numbers behind them
  results/s3a_pack_10ms.csv   pack current and board voltage, 10 ms bins (max and mean), per case: a downsampled record
When run_all.py is given --s3a <dir with demand_full_<tag>.npz>, these are recomputed; without it, the committed files are used.

demand.py logs the leg motors (hips, knees, the four ankle cranks) and the two waist cranks. The waist turn and arm motors and the 12 V servos are
taken from the walker's 0.67 m/s trace, repeated to S3a's length: they draw little (README), and this is stated in each row.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np

import model as M
import params as PR

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
# tag -> (pack cases it is run in). The policy ran with its motor lines at the tag's voltage.
TAGS = {"48v_1.0": ("full_fresh_cool",), "48v_1.5": ("full_fresh_cool",),
        "40v_1.0": ("low_fresh_hot", "low_aged_hot", "low_cold"), "40v_1.5": ("low_fresh_hot", "low_aged_hot", "low_cold")}


def load(dirpath: Path, tag: str, walker: dict, s3a_summary: dict):
    f = dirpath / f"demand_full_{tag}.npz"
    if not f.exists():
        return None
    d = np.load(f, allow_pickle=False)
    meta = json.loads(str(d["meta"]))
    names = [str(x) for x in d["motors"]]
    spec = json.loads((HERE.parents[1] / "spec" / "examples" / "humanoid_streamlined.robot.json").read_text())
    idmap = {leg["motor_joint"]: leg["actuator"] for tr in spec["transmissions"] for leg in tr["legs"]}
    idmap.update({j["name"]: j["actuator"] for j in spec["joints"] if j.get("actuator")})
    ids = [idmap[n] for n in names]
    t = d["t"].astype(float)
    T, W = d["motor_torque"].astype(float), d["motor_speed"].astype(float)
    # walker's other motors, tiled to S3a's length on S3a's time base
    wt = walker["t"]
    idx = np.searchsorted(wt, np.mod(t - t[0], wt[-1]))
    idx = np.clip(idx, 0, len(wt) - 1)
    extra = [k for k, n in enumerate(walker["motors"]) if n not in names]
    names += [walker["motors"][k] for k in extra]
    ids += [walker["ids"][k] for k in extra]
    T = np.hstack([T, walker["torque"][idx][:, extra]])
    W = np.hstack([W, walker["speed"][idx][:, extra]])
    return dict(t=t, motors=names, ids=ids, torque=T, speed=W, fell=1.0 if meta["result"]["fell"] else -1.0, meta=meta,
                leg=set(str(x) for x in d["motors"]), source=f"S3a demand.py {tag} (full model, motor lines at {meta['bus_voltage']} V), "
                f"{meta['result']['speed_m_s']} m/s for {meta['result']['seconds']} s; waist turn, arms and servos from the walker 0.67 m/s")


def checks(R, s3a_dir: Path | None):
    """R: the run_all module (verdict, run_case, rms, CASES, FINDINGS, DETAILS, TRACES). Appends S3a findings."""
    if s3a_dir is None:
        f, dj = RES / "findings_s3a.json", RES / "details_s3a.json"
        if f.exists():
            rows = json.loads(f.read_text())
            R.FINDINGS.extend(rows)
            R.DETAILS["s3a"] = json.loads(dj.read_text()) if dj.exists() else {}
            return "committed"
        return "absent"
    start = len(R.FINDINGS)
    det, csv_rows = {}, []
    walker = R.TRACES["0.67"]
    traces = {tag: load(s3a_dir, tag, walker, R.S3A) for tag in TAGS}
    traces = {k: v for k, v in traces.items() if v is not None}
    if not traces:
        raise SystemExit(f"no demand_full_<tag>.npz in {s3a_dir}")
    for tag, tr in traces.items():
        for cn in TAGS[tag]:
            n = R.run_case(tr, cn)
            ok = ~n["collapse"]
            ip, vb = n["i_pack"][ok], n["v_board"][ok]
            dt = float(np.diff(tr["t"]).mean())
            p_net = np.nan_to_num(sum(n["p_motor"].values())) + n["p_aux"]
            e_worst = e = 0.0
            for p in p_net:
                e = e + (-p * dt) if p < 0 else 0.0
                e_worst = max(e_worst, e)
            leg_i = {m: R.rms(M.phase_current(PR.MOTORS[i], np.clip(tr["torque"][:, k], -PR.MOTORS[i].peak_nm, PR.MOTORS[i].peak_nm)))
                     for k, (m, i) in enumerate(zip(tr["motors"], tr["ids"])) if m in tr["leg"]}
            feeds = {f.name: dict(i_rms=R.rms(n["i_feed"][f.name][ok]), i_peak=float(np.nanmax(np.abs(n["i_feed"][f.name][ok]))),
                                  drop=max(float(np.nanmax((n["v_board"] - n["v_motor"][mn])[ok])) for mn in f.motors), fuse_a=f.fuse_a, wire=f.wire,
                                  over_ms=1000 * dt * R._longest_run(np.abs(n["i_feed"][f.name][ok]) > f.fuse_a))
                     for f in n["feeds"]}
            det[f"{tag}/{cn}"] = dict(i_pack_peak=float(ip.max()), i_pack_rms=R.rms(ip), i_pack_rms_1s=R.window_rms(ip, dt, 1.0), i_pack_mean=float(ip.mean()), v_board_min=float(vb.min()),
                                      v_board_max=float(vb.max()), collapse_pct=float(100 * (~ok).mean()), regen_peak_a=float(max(0.0, -ip.min())),
                                      regen_peak_w=float(max(0.0, -p_net.min())), worst_regen_j=e_worst, line_cut_pct={k: 100 * v for k, v in n["line_cut"].items() if k in tr["leg"]},
                                      leg_phase_rms_a=leg_i, feeds=feeds, speed_m_s=tr["meta"]["result"]["speed_m_s"], fell=tr["meta"]["result"]["fell"],
                                      main_fuse=dict(zip(("margin", "multiple", "longest_s", "min_open_s"), R.main_fuse_ride_through(ip, dt))),
                                      coil_dip_s=R.coil_dip(n["v_board"], n["collapse"], dt))
            # 10 ms bins
            b = max(1, int(round(0.01 / dt)))
            for j in range(0, len(tr["t"]) - b + 1, b):
                sl = slice(j, j + b)
                csv_rows.append([tag, cn, round(float(tr["t"][j]), 3), round(float(np.nanmax(n["i_pack"][sl])), 2), round(float(np.nanmean(n["i_pack"][sl])), 2),
                                 round(float(np.nanmin(n["v_board"][sl])), 2), int(n["collapse"][sl].any())])
    R.DETAILS["s3a"] = det
    src = lambda tag: traces[tag]["source"]
    # 1 battery
    for key, r in det.items():
        tag, cn = key.split("/")
        about = R.CASES[cn]["about"]
        g = "1 Battery (S3a)"
        if r["collapse_pct"] > 0:
            R.FINDINGS.append(dict(group=g, item=f"S3a {tag}: bus collapse ({about})", value=round(r["collapse_pct"], 3), limit=0.0, margin=0.0, target=2.0, status="fail",
                                   confidence="low", inputs=R.cell_kinds(cn) + ["approximate"], source=src(tag),
                                   note=f"% of 2 ms steps with no stable board voltage: demand above what {R.CASES[cn]['ocv']:.0f} V across {M.pack_r(R.CASES[cn]['cell'])*1000:.0f} mOhm can give "
                                        "(cell resistance: sheet typical 12.8 mOhm fresh; aged and cold are our 1.5x / 2.5x)"))
        R.verdict(r["i_pack_rms_1s"], PR.v(PR.CELL_MAX_A), ["sheet", "repo", "approximate"] + (["assumption"] if cn != "full_fresh_cool" else []),
                  item=f"S3a {tag}: pack worst 1 s RMS current vs 60 A continuous cell rating ({about})", group=g, source=src(tag),
                  note=f"whole-walk RMS {r['i_pack_rms']:.1f} A, mean {r['i_pack_mean']:.1f} A; peak {r['i_pack_peak']:.1f} A for milliseconds (P50B pulse rating not in the repo); "
                       f"lowest board {r['v_board_min']:.1f} V")
        R.verdict(r["i_pack_rms"], PR.v(PR.MAIN_FUSE_A), ["repo", "approximate"], item=f"S3a {tag}: pack RMS current vs 50 A main fuse ({about})", group=g, source=src(tag),
                  note=f"peak {r['i_pack_peak']:.1f} A for milliseconds: see the MIDA ride-through row")
        mf = r["main_fuse"]
        R.verdict(mf["min_open_s"], mf["longest_s"], R.cell_kinds(cn) + ["sheet", "approximate"], kind="min",
                  item=f"S3a {tag}: main fuse MIDA-50A rides through the peaks ({about}) (value = min opening s, limit = longest stretch s)", group="3 Fuses (S3a)", source=src(tag),
                  note=(f"tightest at {mf['multiple']*100:.0f} % of 50 A: above it for {mf['longest_s']*1000:.0f} ms at most; the sheet's minimum opening time there is {mf['min_open_s']:.2f} s. "
                        if mf["longest_s"] > 0 else "never above 150 % of 50 A (75 A). ") + "Pulses one at a time (no I2t on the sheet); derating above 25 C not applied")
        R.coil_supply_row(r["coil_dip_s"], r["v_board_min"], f"S3a {tag}: relay coil supply (DDR-15L-12) rides through the bus sag ({about})", g, src(tag),
                          R.cell_kinds(cn) + ["sheet"], extra=f"Sag {R.CASES[cn]['ocv'] - r['v_board_min']:.1f} V at {r['i_pack_peak']:.1f} A through {M.pack_r(R.CASES[cn]['cell'])*1000:.0f} mOhm. "
                          "The motors need 20 V; the 12 V, 6 V and 19 V converters (not chosen) must ride through this too")
    # 2 motors: RMS current of every leg motor, worst case over tags
    worst = {}
    for key, r in det.items():
        for m, i in r["leg_phase_rms_a"].items():
            if i > worst.get(m, (0, ""))[0]:
                worst[m] = (i, key)
    for m, (i, key) in sorted(worst.items()):
        tr = traces[key.split("/")[0]]
        mid = tr["ids"][tr["motors"].index(m)]
        R.verdict(i, PR.MOTORS[mid].rated_a, ["sheet"], item=f"{m}: S3a RMS phase current vs rated (worst of {len(traces)} runs: {key.split('/')[0]})",
                  group="2 Motors (S3a traces)", source=src(key.split("/")[0]),
                  note=f"{mid}; pushing past its torque-speed line {max(det[k]['line_cut_pct'].get(m, 0) for k in det):.2f} % of the time at most (clipped)")
    # 3 wires and fuses: worst feed over tags at 40 V hot
    hot = {k: v for k, v in det.items() if k.endswith("low_fresh_hot")}
    od, h = PR.v(PR.WIRE_OD_MM), PR.v(PR.CONVECTION_H)
    allow = PR.v(PR.WIRE_MAX_C) - PR.v(PR.AMBIENT_C)
    for fname in next(iter(hot.values()))["feeds"]:
        key, fr = max(((k, v["feeds"][fname]) for k, v in hot.items()), key=lambda kv: kv[1]["i_rms"])
        awg = M.awg_of(fr["wire"])
        dT = fr["i_rms"] ** 2 * M.wire_r(awg, 1.0, 100.0) / (h * math.pi * od[awg] / 1000)
        R.verdict(math.sqrt(dT), math.sqrt(allow), ["assumption", "approximate"], item=f"S3a feed {fname} ({fr['wire']}): steady heating, current margin", group="3 Wires (S3a)",
                  source=src(key.split("/")[0]) + ", 40 V fresh, copper 100 C", note=f"RMS {fr['i_rms']:.1f} A -> {dT:.1f} C rise of {allow:.0f} C allowed; peak drop {fr['drop']:.2f} V at {fr['i_peak']:.1f} A")
        st = R.verdict(fr["i_rms"], fr["fuse_a"], ["repo", "unknown"], item=f"S3a feed {fname}: RMS vs {fr['fuse_a']:.0f} A fuse", group="3 Fuses (S3a)", source=src(key.split("/")[0]),
                       note=f"peak {fr['i_peak']:.1f} A, longest stretch over the rating {fr['over_ms']:.0f} ms. Trip verdict needs the Littelfuse 997 curve")
    # 5 regen with S3a at full charge
    for key, r in det.items():
        if not key.endswith("full_fresh_cool"):
            continue
        tag = key.split("/")[0]
        c = PR.v(PR.BUS_CAP_UF) * 1e-6
        v0 = PR.v(PR.V_FULL)
        rise = r["v_board_max"] - v0
        room = PR.v(PR.MOTOR_V_MAX) - v0
        m_ = room / rise if rise > 0 else math.inf
        R.FINDINGS.append(dict(group="5 Regen (S3a)", item=f"S3a {tag}: bus rise above 50.4 V while walking, pack taking the charge", value=R._r(rise), limit=R._r(room),
                               margin=R._r(m_), target=2.0, status="pass" if m_ >= 2 else "marginal" if m_ >= 1 else "fail", confidence="medium",
                               inputs=["repo", "sheet", "assumption"], source=src(tag), note=f"net regen peak {r['regen_peak_w']:.0f} W / {r['regen_peak_a']:.1f} A"))
        R.verdict(r["regen_peak_a"], PR.v(PR.CELL_MAX_CHARGE_A), ["sheet", "approximate"], item=f"S3a {tag}: regen current into a full pack vs the P50B 25 A maximum charge",
                  group="5 Regen (S3a)", source=src(tag), note=f"{r['regen_peak_a']:.1f} A peak (sheet: 25 A maximum, 5 A standard)")
        v_iso = math.sqrt(v0 ** 2 + 2 * r["worst_regen_j"] / c)
        R.verdict(v_iso, PR.v(PR.MOTOR_V_MAX), ["repo", "sheet", "approximate"], item=f"S3a {tag}: bus if the pack cannot take regen, 1000 uF only", group="5 Regen (S3a)", source=src(tag),
                  note=f"worst stretch of net regen {r['worst_regen_j']:.3f} J")
    # stop with damping, S3a speeds
    kd = PR.v(PR.STOP["damp_kd"])
    best = None
    for tag, tr in traces.items():
        legk = [k for k, m in enumerate(tr["motors"]) if m in tr["leg"]]
        t_star = int(np.argmax(np.abs(tr["speed"][:, legk]).sum(1)))
        p = 0.0
        for k, mid in enumerate(tr["ids"]):
            if mid in PR.MOTORS:
                m = PR.MOTORS[mid]
                wv = tr["speed"][t_star, k]
                p += float(M.input_power(m, float(np.clip(-kd * wv, -m.peak_nm, m.peak_nm)), wv, standby_w=0.0))
        if best is None or p < best[0]:
            best = (p, tag, float(tr["t"][t_star]))
    p, tag, ts = best
    c = PR.v(PR.BUS_CAP_UF) * 1e-6
    t55 = c * (PR.v(PR.MOTOR_V_MAX) ** 2 - PR.v(PR.V_FULL) ** 2) / (2 * -p) if p < 0 else math.inf
    R.DETAILS["s3a"]["stop_damping"] = dict(tag=tag, t_s=ts, net_power_w=p, ms_to_55v=t55 * 1000)
    R.FINDINGS.append(dict(group="5 Regen (S3a)", item="Stop: damping (kd 3) with the relay open, S3a's fastest leg moment", value=R._r(-p), limit=None, margin=None, target=2.0,
                           status="fail" if p < 0 else "pass", confidence="medium", inputs=["repo", "sheet", "approximate"], source=src(tag),
                           note=f"net {-p:.0f} W back into the bus at t = {ts:.2f} s; with 1000 uF and no battery, 55 V in {t55*1000:.2f} ms. Brake resistor after the relay needed"))
    rows = R.FINDINGS[start:]
    (RES / "findings_s3a.json").write_text(json.dumps(rows, indent=1) + "\n")
    (RES / "details_s3a.json").write_text(json.dumps(R.DETAILS["s3a"], indent=1, default=R._json) + "\n")
    with open(RES / "s3a_pack_10ms.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["tag", "case", "t_s", "i_pack_max_a", "i_pack_mean_a", "v_board_min_v", "collapse"])
        w.writerows(csv_rows)
    return "computed"
