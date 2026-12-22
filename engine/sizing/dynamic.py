"""Dynamic sizing: check leg motors against captured motions (training/locomotion/demand.py, demand*.npz). Needs numpy.

Used by `size.py --dynamic`; see README.md, "Dynamic checks". Four checks per motor and skill, parallel ankles at their two crank
motors:
  torque_speed   torque and speed inside the motor's torque-speed line at a low bus voltage, with a torque margin
  thermal        RMS torque over the skill's 60 s cycle at most `derating` x rated torque
  gearbox        torque through the gears (motor torque minus what its own rotor takes) at most the momentary limit
  skill          the robot still did the skill (recorded by demand.py)
and per skill, all leg motors together: electrical power, bus current, energy fed back.

Every number the catalog does not publish is estimated here, and listed as such in `basis` of the report.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

RPM = 2 * math.pi / 60
TOL = 0.01                  # over a limit by up to 1 % of the motor's peak torque is rounding: motors.py fits the ankle linkage
                            # with a polynomial, and near no-load speed the line itself goes to zero
CYCLE_S = 60.0
EFFICIENCY = 0.75           # at the rated point where the catalog has none (X12-320's published value)
COPPER_SHARE = 0.4          # of the rated-point losses where no winding resistance is published (X12-320: 119 of 297 W)
# sim/build.py's estimate for rotors without a published inertia
ROTOR_MASS_FRACTION, ROTOR_RADIUS_FRACTION = 0.10, 0.30


@dataclass
class Settings:
    voltage: float = 40.0       # V at the motors: a 12S pack at its cut-off, minus sag
    margin: float = 0.15
    derating: float = 0.75


@dataclass
class Motor:
    """What the check uses of one catalog actuator, and where each value comes from."""
    id: str
    rated: float
    peak: float
    speeds: np.ndarray          # rad/s at the rated voltage
    torques: np.ndarray
    rated_voltage: float
    gearbox: float
    inertia: float              # at the output, kg m2
    copper: float               # W per (N m)^2
    drag: float                 # W per rad/s: every other loss
    basis: dict

    def speed_scale(self, voltage: float) -> float:
        """How the speeds scale at this bus voltage: down in proportion below the rated voltage, never up above it. A
        motor run above its rated voltage (a 24 V X4-36-L on a 48 V bus, inside its 20-55 V range) must not exceed its
        rated speed (MyActuator's sheet, note 2), so it keeps the rated line."""
        return min(voltage / self.rated_voltage, 1.0)

    def available(self, speed, voltage: float):
        return np.interp(np.abs(speed), self.speeds * self.speed_scale(voltage), self.torques)

    def no_load(self, voltage: float) -> float:
        return float(self.speeds[-1] * self.speed_scale(voltage))


def motor(a: dict) -> Motor:
    rated, peak = a["rated_torque_nm"], a["peak_torque_nm"]
    ts, v0 = a.get("torque_speed"), a.get("voltage_v") or 48.0
    if ts:
        pts, v0 = ts["points_rpm_nm"], ts.get("measured_at_v", v0)
        line = "published curve" if ts.get("published_curve") else "estimate: straight lines through peak, rated and no-load"
    else:
        top = a.get("no_load_speed_rpm")
        pts = [[0, peak], [a["rated_speed_rpm"], rated], [top or 1.25 * a["rated_speed_rpm"], 0]]
        line = "estimate: straight lines through peak, rated and no-load" + ("" if top else " (no-load speed: 1.25 x rated)")
    x, y = np.array(pts, float).T
    ratio = a.get("gear_ratio") or 1.0
    if a.get("rotor_inertia_kgm2"):
        inertia, inertia_src = a["rotor_inertia_kgm2"] * ratio ** 2, "published, taken as rotor side (side not stated)"
    else:
        r = ROTOR_RADIUS_FRACTION * a["size_mm"]["diameter"] / 1000
        inertia = 0.5 * ROTOR_MASS_FRACTION * a["mass_kg"] * r * r * ratio ** 2
        inertia_src = "estimate from mass and diameter (as in sim/build.py)"
    el = a.get("electrical") or {}
    w_rated = a["rated_speed_rpm"] * RPM
    loss = rated * w_rated * (1 / (el.get("efficiency_pct", 100 * EFFICIENCY) / 100) - 1)
    if el.get("line_resistance_ohm") and el.get("torque_constant_nm_per_a"):
        copper = 1.5 * el["line_resistance_ohm"] / el["torque_constant_nm_per_a"] ** 2
        loss_src = "estimate from published resistance, torque constant (taken as per A rms) and efficiency"
    else:
        copper = COPPER_SHARE * loss / rated ** 2
        loss_src = f"estimate: {EFFICIENCY:.0%} efficient at the rated point, {COPPER_SHARE:.0%} of the loss in the winding"
    gearbox = a.get("gearbox_momentary_nm")
    return Motor(a["id"], rated, peak, x * RPM, y, v0, gearbox or peak, inertia, copper, max(loss - copper * rated ** 2, 0) / w_rated,
                 {"rated_torque": "published",
                  "peak_torque": a.get("peak_torque_basis", "catalog value, see its notes"),
                  "torque_speed": line, "low_voltage": "estimate: below the rated voltage speeds scale with it, torque does not; above it, the rated line",
                  "gearbox_limit": "published" if gearbox else "estimate: the motor's own peak torque",
                  "rotor_inertia": inertia_src, "losses": loss_src})


def motors_of(spec: dict, catalog: dict) -> dict[str, Motor]:
    """{motor joint name: Motor}: joints with an actuator, and the crank motors of parallel ankles."""
    ids = {j["name"]: j["actuator"] for j in spec["joints"] if j.get("actuator")}
    for tr in spec.get("transmissions", []):
        ids.update({leg["motor_joint"]: leg["actuator"] for leg in tr["legs"]})
    cache = {}
    out = {}
    for name, i in ids.items():
        if catalog.get(i, {}).get("rated_torque_nm") and catalog[i].get("rated_speed_rpm"):
            out[name] = cache.setdefault(i, motor(catalog[i]))
    return out


def load(path: Path) -> dict:
    z = np.load(path, allow_pickle=False)
    tr = {k: z[k] for k in z.files}
    if "meta" not in tr:
        raise ValueError(f"{path}: no `meta` in the trace; capture it again with the current demand.py")
    tr["meta"] = json.loads(str(tr["meta"]))
    return tr


def mean(x, n: int):
    return np.convolve(x, np.ones(n) / n, "valid") if n > 1 else x


def kind_of(meta: dict) -> str:
    """jump, drop or joystick; a skill table may have any name (older traces only have the name)."""
    return meta.get("kind") or meta["skill"]


def phases(tr: dict) -> tuple[np.ndarray, np.ndarray]:
    """(samples of the skill's steady cycle, samples standing before it). Walk and run: from 2 s after reaching top speed."""
    t, cmd, kind = tr["t"], tr["cmd"], kind_of(tr["meta"])
    if kind == "drop":
        return np.ones(len(t), bool), np.zeros(len(t), bool)
    top = cmd == cmd.max()
    start = t[top][0]
    if kind != "jump":
        top &= t > start + 2.0
    return top, (cmd == 0) & (t < start) & (t > 1.0)


def square_over_cycle(x2, on, t, once: bool) -> float:
    """Mean square over a 60 s cycle: the steady part repeated, or (once: a landing) the whole trace, cut at 60 s or
    continued with its last second."""
    if not once:
        return float(x2[on].mean())
    if t[-1] >= CYCLE_S:
        return float(x2[t <= CYCLE_S].mean())
    return float((x2.mean() * t[-1] + x2[t > t[-1] - 1.0].mean() * (CYCLE_S - t[-1])) / CYCLE_S)


def check_trace(tr: dict, motors: dict[str, Motor], st: Settings, mass_kg: float | None = None, name: str = "") -> dict:
    meta, t = tr["meta"], tr["t"]
    h = float(np.median(np.diff(t)))
    on, standing = phases(tr)
    once = kind_of(meta) == "drop"
    # The captured robot may be lighter than the spec says: holding torque grows with weight.
    heavier = max(1.0, mass_kg / meta["mass_kg"]) if mass_kg else 1.0
    if heavier < 1.005:
        heavier = 1.0
    limited = bool(meta.get("motor_limits")) and meta.get("bus_voltage", 48.0) <= st.voltage and meta.get("torque_margin", 0) >= st.margin
    rows, power, regen, shaft = [], np.zeros(len(t)), np.zeros(len(t)), np.zeros(len(t))
    for k, n in enumerate(str(x) for x in tr["motors"]):
        a, tau, w = motors[n], tr["motor_torque"][:, k], tr["motor_speed"][:, k]
        avail = np.where(tau * w > 0, a.available(w, st.voltage), a.peak) / (1 + st.margin)   # braking: no back-EMF limit
        over = np.abs(tau) - avail
        out, at = over > TOL * a.peak, (np.abs(over) <= TOL * a.peak) & (np.abs(tau) > TOL * a.peak)
        use = np.where(np.abs(tau) > TOL * a.peak, np.abs(tau) / np.maximum(avail, TOL * a.peak), 0.0)
        rms = heavier * math.sqrt(square_over_cycle(tau ** 2, on, t, once))
        limit = st.derating * a.rated
        through = tau[:-1] - a.inertia * np.diff(w) / h             # what reaches the gears' output
        gear = float(np.abs(through).max())
        mech = tau * w
        copper = a.copper * tau ** 2
        shaft += mech
        power += mech + copper + a.drag * np.abs(w)
        regen += mech + copper
        rows.append({
            "motor": n, "actuator": a.id,
            "torque_speed": {"status": "fail" if out.any() else "pass", "worst_use": round(float(use.max()), 2),
                             "worst_over_nm": round(max(0.0, float(over.max())), 1),
                             "time_outside": round(float(out.mean()), 5), "time_at_limit": round(float(at.mean()), 5)},
            "thermal": {"status": "pass" if rms <= limit * (1 + 1e-9) else "fail", "rms_nm": round(rms, 1), "limit_nm": round(limit, 1),
                        "rms_of_rated": round(rms / a.rated, 3)},
            "gearbox": {"status": "pass" if gear <= a.gearbox * (1 + TOL) else "fail", "peak_nm": round(gear, 1),
                        "limit_nm": a.gearbox, "time_over": round(float((np.abs(through) > a.gearbox).mean()), 5)},
            "peak_torque_nm": round(float(np.abs(tau).max()), 1),
            "peak_speed_rad_s": round(float(np.abs(w).max()), 1),
            "speed_of_no_load": round(float(np.abs(w).max()) / a.no_load(st.voltage), 2),
            "peak_power_w": round(float(mech.max())),
            "standing_rms_nm": round(heavier * math.sqrt(float((tau[standing] ** 2).mean())), 1) if standing.any() else None})
    n10 = max(1, round(0.01 / h))
    p, back = mean(power, n10), np.minimum(regen, 0.0)
    cyc = np.ones(len(t), bool) if once else on
    # The energy of the largest single stretch of feeding back: what a brake resistor or the pack must take at once.
    edge = np.flatnonzero(np.diff(np.r_[0, (back < 0).astype(int), 0]))
    burst = max((-back[s:e].sum() * h for s, e in zip(edge[::2], edge[1::2])), default=0.0)
    electrical = {"peak_mechanical_w": round(float(mean(shaft, n10).max())), "peak_power_w": round(float(p.max())), "mean_power_w": round(float(power[cyc].mean())),
                  "peak_current_a": round(float(p.max()) / st.voltage, 1), "mean_current_a": round(float(power[cyc].mean()) / st.voltage, 1),
                  "regen_peak_w": round(float(-mean(back, n10).min())), "regen_largest_burst_j": round(float(burst), 1),
                  "regen_j_per_60s": round(float(-back[cyc].mean() * CYCLE_S if not once else -back[t <= CYCLE_S].sum() * h), 1)}
    res = meta["result"]
    fails = sorted({f"{r['motor']}: {c}" for r in rows for c in ("torque_speed", "thermal", "gearbox") if r[c]["status"] == "fail"})
    worked = bool(res.get("worked"))
    return {"trace": name, "skill": meta["skill"], "model": meta["model"], "trace_mass_kg": meta["mass_kg"], "torque_scaled_by": round(heavier, 3),
            "captured_within_limits": limited, "skill_worked": worked, "skill_result": res,
            "status": "pass" if worked and not fails else "fail", "fails": ([] if worked else ["skill did not work"]) + fails,
            "motors": rows, "electrical": electrical}


def stand_and_walk(traces: list[dict], motors: dict[str, Motor], st: Settings) -> list[dict]:
    """5-minute stand-and-walk cycle: the mix isn't fixed, and the RMS of any mix lies between standing and walking, so
    the worse of the two is checked; half and half is shown."""
    out = []
    for c in (c for c in traces if c["skill"] == "walk"):
        for r in c["motors"]:
            if r["standing_rms_nm"] is None:
                continue
            s, w, a = r["standing_rms_nm"], r["thermal"]["rms_nm"], motors[r["motor"]]
            limit = st.derating * a.rated
            out.append({"trace": c["trace"], "motor": r["motor"], "standing_nm": s, "walking_nm": w,
                        "half_and_half_nm": round(math.sqrt((s * s + w * w) / 2), 1), "limit_nm": round(limit, 1),
                        "status": "pass" if max(s, w) <= limit else "fail"})
    return out


def check(spec: dict, catalog: dict, paths: list[Path], st: Settings | None = None, names: list[str] | None = None) -> dict:
    st = st or Settings()
    motors = motors_of(spec, catalog)
    mass = (spec.get("estimates") or {}).get("total_mass_kg")
    traces = [check_trace(load(p), motors, st, mass, n) for p, n in zip(paths, names or [str(p) for p in paths])]
    cycle = stand_and_walk(traces, motors, st)
    used = {motors[r["motor"]].id: motors[r["motor"]] for c in traces for r in c["motors"]}
    return {"settings": {"bus_voltage_v": st.voltage, "torque_margin": st.margin, "derating": st.derating, "cycle_s": CYCLE_S},
            "basis": {i: m.basis for i, m in sorted(used.items())},
            "traces": traces, "stand_and_walk": cycle,
            "status": "fail" if any(x["status"] == "fail" for x in traces + cycle) else "pass",
            "note": "Leg motors only: arms, waist, head and electronics are not in the power figures. Torque-speed passes on traces "
                    "captured within the same limits by construction: there the proof is that the skill still worked."}


def markdown(d: dict) -> str:
    st = d["settings"]
    out = [f"\nDynamic checks at {st['bus_voltage_v']:g} V, {st['torque_margin']:.0%} torque margin, RMS limit {st['derating']:.0%} of rated: "
           f"**{d['status']}**. (e) = limit or input is an estimate."]
    mark = lambda r, c: " FAIL" if r[c]["status"] == "fail" else ""  # noqa: E731
    for c in d["traces"]:
        e = c["electrical"]
        out += ["", f"### {c['trace']}: {c['skill']}, {c['model']} model, {c['trace_mass_kg']} kg: {c['status']}"
                + ("" if c["skill_worked"] else " (skill did not work)"), "",
                "| Motor | Use of the line (e) | Over it by, N m | At limit, % of time | RMS / rated | Gearbox / limit, N m (e) | Speed / no-load (e) |", "|---|---|---|---|---|---|---|"]
        for r in c["motors"]:
            ts, th, g = r["torque_speed"], r["thermal"], r["gearbox"]
            out.append(f"| {r['motor']} | {ts['worst_use']:.2f}{mark(r, 'torque_speed')} | {ts['worst_over_nm']:g} | {100 * ts['time_at_limit']:.1f} | "
                       f"{th['rms_of_rated']:.0%}{mark(r, 'thermal')} | {g['peak_nm']:.0f} / {g['limit_nm']:g}{mark(r, 'gearbox')} | "
                       f"{r['speed_of_no_load']:.2f} |")
        out.append(f"\nLeg motors together (e): peak {e['peak_power_w']} W ({e['peak_mechanical_w']} W of it at the shafts) = {e['peak_current_a']} A, mean {e['mean_power_w']} W = "
                   f"{e['mean_current_a']} A; fed back at most {e['regen_peak_w']} W, {e['regen_largest_burst_j']} J in one go.")
    bad = [r for r in d["stand_and_walk"] if r["status"] == "fail"]
    if d["stand_and_walk"]:
        out.append(f"\n5-minute stand-and-walk, any mix: {'FAIL ' + ', '.join(sorted({r['motor'] for r in bad})) if bad else 'pass'}.")
    return "\n".join(out)
