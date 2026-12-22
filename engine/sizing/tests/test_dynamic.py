"""Hand-computed checks for the dynamic sizing (size.py --dynamic).

    uv run --with pytest --with numpy --with jsonschema pytest engine/sizing/tests/test_dynamic.py
"""
import json
import math
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import dynamic  # noqa: E402
import size  # noqa: E402

ROOT = HERE.parents[2]
RPM = 2 * math.pi / 60
# 100 N m at standstill, 40 N m at 100 rpm, 0 at 120 rpm, all at 48 V. Rotor: 0.1 kg m2 at the output.
ACT = {"id": "m", "peak_torque_nm": 100, "rated_torque_nm": 40, "rated_speed_rpm": 100, "no_load_speed_rpm": 120, "voltage_v": 48,
       "gear_ratio": 10, "rotor_inertia_kgm2": 0.001, "mass_kg": 1, "size_mm": {"diameter": 100}, "verified": True,
       "electrical": {"line_resistance_ohm": 0.12, "torque_constant_nm_per_a": 3.0, "efficiency_pct": 80}}
SPEC = {"joints": [{"name": "knee", "actuator": "m"}]}


def trace(tau, w, h=0.01, skill="walk", cmd=None, worked=True, names=("knee",), **meta):
    n = len(tau)
    tau, w = (np.asarray(x, float).reshape(n, -1) for x in (tau, w))
    return {"t": np.arange(1, n + 1) * h, "motors": np.array(names), "motor_torque": tau, "motor_speed": w,
            "cmd": np.ones(n) if cmd is None else np.asarray(cmd, float),
            "meta": {"skill": skill, "model": "full", "mass_kg": 40.0, "motor_limits": False, "result": {"worked": worked}, **meta}}


def check(tr, mass=None, **st):
    motors = dynamic.motors_of(SPEC, {"m": ACT})
    c = dynamic.check_trace(tr, motors, dynamic.Settings(**st), mass)
    return c, c["motors"][0]


def test_lower_voltage_scales_the_speeds_not_the_torque():
    m = dynamic.motor(ACT)
    assert m.available(0, 40) == 100
    assert m.available(100 * RPM * 40 / 48, 40) == pytest.approx(40)
    assert m.available(100 * RPM, 40) == pytest.approx(0)         # 120 rpm x 40/48
    assert m.no_load(40) == pytest.approx(100 * RPM)


def test_higher_voltage_keeps_the_rated_line():
    """A motor rated below the bus voltage (24 V on 48 V) is not credited with extra speed: it keeps its rated line."""
    m = dynamic.motor({**ACT, "voltage_v": 24.0})
    assert m.speed_scale(48) == 1.0 and m.speed_scale(12) == pytest.approx(0.5)
    assert m.no_load(48) == pytest.approx(120 * RPM)              # not 240 rpm
    assert m.available(120 * RPM, 48) == pytest.approx(0)
    assert m.available(100 * RPM, 48) == pytest.approx(dynamic.motor(ACT).available(100 * RPM, 48))


def test_torque_speed_with_margin():
    w = 50 * RPM * 40 / 48                                        # half way to the rated point: 70 N m, 60.9 with 15 % margin
    _, ok = check(trace([60.0] * 1000, [w] * 1000))
    _, bad = check(trace([65.0] * 1000, [w] * 1000))
    assert ok["torque_speed"]["status"] == "pass" and ok["torque_speed"]["worst_use"] == pytest.approx(60 / (70 / 1.15), abs=0.01)
    assert bad["torque_speed"]["status"] == "fail" and bad["torque_speed"]["time_outside"] == 1.0


def test_braking_is_not_limited_by_the_speed():
    _, r = check(trace([-80.0] * 1000, [15.0] * 1000))            # faster than no-load, but braking
    assert r["torque_speed"]["status"] == "pass"
    assert r["speed_of_no_load"] == pytest.approx(15 / (100 * RPM), abs=0.01)


def test_thermal_limit_is_derated_and_scaled_to_the_real_mass():
    _, r = check(trace([29.0] * 1000, [0.0] * 1000))
    assert (r["thermal"]["status"], r["thermal"]["limit_nm"], r["thermal"]["rms_nm"]) == ("pass", 30.0, 29.0)
    c, r = check(trace([29.0] * 1000, [0.0] * 1000), mass=44.0)   # 10 % heavier than simulated
    assert c["torque_scaled_by"] == 1.1 and r["thermal"]["status"] == "fail" and r["thermal"]["rms_nm"] == pytest.approx(31.9)
    c, _ = check(trace([29.0] * 1000, [0.0] * 1000), mass=36.0)   # never scaled down
    assert c["torque_scaled_by"] == 1.0


def test_steady_part_only_for_a_walk():
    cmd = [0.0] * 300 + [1.0] * 700                               # 3 s standing, 7 s walking; the first 2 s of it are left out
    tau = [10.0] * 300 + [99.0] * 200 + [20.0] * 500
    c, r = check(trace(tau, [0.0] * 1000, cmd=cmd))
    assert r["thermal"]["rms_nm"] == pytest.approx(20, abs=0.5) and r["standing_rms_nm"] == 10.0


def test_a_landing_is_followed_by_standing_up_to_60_s():
    tau = [80.0] * 100 + [20.0] * 300                             # 1 s at 80, then 20 to the end: held for the rest of the minute
    _, r = check(trace(tau, [0.0] * 400, skill="drop"))
    assert r["thermal"]["rms_nm"] == pytest.approx(math.sqrt((80 ** 2 + 59 * 20 ** 2) / 60), abs=0.1)
    _, long = check(trace([80.0] * 100 + [20.0] * 7900, [0.0] * 8000, skill="drop"))
    assert long["thermal"]["rms_nm"] == r["thermal"]["rms_nm"]


def test_a_skill_is_known_by_its_kind_not_its_name():
    cmd = [0.0] * 300 + [0.3] * 900                               # jumps: no 2 s left out after the command starts
    tau = [10.0] * 300 + [40.0] * 100 + [20.0] * 800
    _, r = check(trace(tau, [0.0] * 1200, skill="jump_low_battery", kind="jump", cmd=cmd))
    assert r["thermal"]["rms_nm"] == pytest.approx(math.sqrt((1600 + 8 * 400) / 9), abs=0.1)


def test_gearbox_carries_the_rotors_inertia():
    w = np.zeros(1000)
    w[500:] = 10.0                                                # 10 rad/s in 10 ms: 1000 rad/s2 x 0.1 kg m2 = 100 N m
    _, r = check(trace([-20.0] * 1000, w))
    assert r["gearbox"]["peak_nm"] == pytest.approx(120) and r["gearbox"]["status"] == "fail"
    _, r = check(trace([-20.0] * 1000, [10.0] * 1000))
    assert r["gearbox"]["peak_nm"] == pytest.approx(20) and r["gearbox"]["status"] == "pass"


def test_current_and_regeneration():
    m = dynamic.motor(ACT)
    assert m.copper == pytest.approx(1.5 * 0.12 / 9)              # 0.02 W per (N m)^2
    c, _ = check(trace([30.0] * 1000, [5.0] * 1000))
    watts = 30 * 5 + 0.02 * 900 + m.drag * 5
    assert c["electrical"]["peak_power_w"] == round(watts) and c["electrical"]["mean_current_a"] == round(watts / 40, 1)
    assert c["electrical"]["regen_peak_w"] == 0
    c, _ = check(trace([30.0] * 500 + [-30.0] * 100 + [30.0] * 400, [5.0] * 1000))     # brakes for 1 s
    assert c["electrical"]["regen_peak_w"] == 150 - 18 and c["electrical"]["regen_largest_burst_j"] == pytest.approx(132)


def test_a_skill_that_did_not_work_fails():
    c, r = check(trace([1.0] * 1000, [0.0] * 1000, worked=False))
    assert r["torque_speed"]["status"] == r["thermal"]["status"] == r["gearbox"]["status"] == "pass"
    assert c["status"] == "fail" and c["fails"] == ["skill did not work"]


def test_estimates_are_marked():
    b = dynamic.motor(ACT).basis
    assert b["rated_torque"] == "published"
    assert all(b[k].startswith("estimate") for k in ("torque_speed", "low_voltage", "gearbox_limit", "losses"))
    published = dynamic.motor({**ACT, "gearbox_momentary_nm": 250, "torque_speed": {
        "points_rpm_nm": [[0, 100], [100, 40], [120, 0]], "published_curve": True, "measured_at_v": 48}})
    assert published.basis["gearbox_limit"] == "published" and published.gearbox == 250
    assert published.basis["torque_speed"] == "published curve"


def test_stand_and_walk_takes_the_worse_of_the_two():
    cmd = [0.0] * 300 + [1.0] * 700
    c, _ = check(trace([32.0] * 300 + [10.0] * 700, [0.0] * 1000, cmd=cmd))
    (row,) = dynamic.stand_and_walk([c], dynamic.motors_of(SPEC, {"m": ACT}), dynamic.Settings())
    assert row["status"] == "fail" and (row["standing_nm"], row["walking_nm"]) == (32.0, 10.0)


def test_cli_on_the_real_robot(tmp_path, capsys):
    """Ankles come in as their two crank motors; the report fits the schema; nothing changes without --dynamic."""
    jsonschema = pytest.importorskip("jsonschema")
    spec = ROOT / "spec" / "examples" / "humanoid_dynamic.robot.json"
    names = [f"{j}_{s}" for s in ("left", "right") for j in ("hip_yaw", "hip_roll", "hip_pitch", "knee", "ankle_a", "ankle_b")]
    tr = trace(np.full((1000, 12), 5.0), np.zeros((1000, 12)), names=names, mass_kg=46.9)
    tr["meta"] = json.dumps(tr["meta"])
    np.savez(tmp_path / "demand.npz", **tr)
    args = [str(spec), "--no-sweep", "--out", str(tmp_path)]
    size.main(args)
    plain = json.loads((tmp_path / "humanoid_dynamic.sizing.json").read_text())
    assert "dynamic" not in plain and "dynamic" not in plain["inputs"]
    size.main(args + ["--dynamic", str(tmp_path / "demand.npz")])
    rep = json.loads((tmp_path / "humanoid_dynamic.sizing.json").read_text())
    jsonschema.validate(rep, json.loads((HERE.parent / "sizing-report.schema.json").read_text()))
    assert rep["dynamic"]["status"] == "pass" and len(rep["dynamic"]["traces"][0]["motors"]) == 12
    assert {r["actuator"] for r in rep["dynamic"]["traces"][0]["motors"] if "ankle" in r["motor"]} == {"myactuator-x8-120"}
    rep.pop("dynamic"), rep["inputs"].pop("dynamic")
    assert rep == plain
    assert "Dynamic checks at 40 V" in capsys.readouterr().out


def test_same_motor_lines_as_the_simulation():
    """training/locomotion/motors.py holds the simulated motors to the line this check uses."""
    pytest.importorskip("mujoco")
    sys.path.insert(0, str(ROOT / "training" / "locomotion"))
    motors = pytest.importorskip("motors")
    catalog = {a["id"]: a for a in json.loads((ROOT / "actuators" / "catalog.json").read_text())["actuators"]}
    for i in ("myactuator-x12-320", "myactuator-x10-200", "myactuator-x8-120"):
        lines, m = motors.Lines([catalog[i]], 40.0, 0.15), dynamic.motor(catalog[i])
        for w in (0.0, 3.0, 6.0, 9.0, 12.0, 15.0):
            given = lines.clip(np.array([1e4]), np.array([w]), np.ones(1), np)[0]
            assert given == pytest.approx(m.available(w, 40.0) / 1.15, abs=1e-9)
