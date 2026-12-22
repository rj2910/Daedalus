"""uv run --python 3.12 --with pytest --with mujoco==4.1.0 --with numpy --with onnxruntime python -m pytest deploy/tests -q

The fixture is a smoke-trained humanoid_streamlined policy (2,560 steps: it stands, it does not walk), exported with
training/locomotion/export_policy.py. It tests the contract and the runtime, not the policy.
"""
import copy
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from deploy.contract import ContractError, check, load  # noqa: E402
from deploy.runtime import ObsHistory, PolicyClock, Runtime  # noqa: E402
from deploy.safety import (AnkleTorqueGuard, HeartbeatLease, Mode, ModeMachine, SafetyConfig, SensorFrame,  # noqa: E402
                           entry_check, tilt_deg, validate_sensors)

FIX = Path(__file__).resolve().parent / "fixtures" / "humanoid_streamlined_smoke"


@pytest.fixture(scope="module")
def contract():
    return load(FIX)


def upright():
    return np.array([1.0, 0.0, 0.0, 0.0])


def frame_for(c, t=0.0, quat=None):
    names = c.joint_names + c.held_joint_names
    q = {j["name"]: j["default_position"] for j in c.data["joints"] + c.data["held_joints"]}
    return SensorFrame(t, upright() if quat is None else quat, np.zeros(3), t, q, {n: 0.0 for n in names})


# ------------------------------------------------------------------ contract
def test_fixture_loads(contract):
    assert contract.n == 12 and contract.data["observation"]["size"] == 47
    assert all(j["position_limit"] for j in contract.data["joints"])


def test_name_matching(contract):
    names = list(reversed(contract.joint_names)) + ["extra"]
    idx = contract.index_in(names)
    assert [names[i] for i in idx] == contract.joint_names
    with pytest.raises(ContractError):
        contract.index_in(contract.joint_names[:-1])


@pytest.mark.parametrize("breakage, expect", [
    (lambda d: d["observation"].update(history=2), "observation size"),
    (lambda d: d["joints"][0].update(default_position=9.0), "outside"),
    (lambda d: d["joints"][1].update(name=d["joints"][0]["name"]), "duplicate"),
    (lambda d: d["onnx"].update(sha256="0" * 64), "sha256"),
    (lambda d: d["observation"]["terms"].append({"name": "camera", "size": 0}), "unknown observation"),
    (lambda d: d["joints"][2].update(kp=float("nan")), "not finite"),
    (lambda d: d.update(version=99), "not supported"),
])
def test_contract_rejects(tmp_path, breakage, expect):
    shutil.copy(FIX / "policy.onnx", tmp_path / "policy.onnx")
    d = json.loads((FIX / "policy_contract.json").read_text())
    breakage(d)
    errs = check(d, tmp_path)
    assert any(expect in e for e in errs), errs


def test_onnx_shape_mismatch_caught(tmp_path):
    shutil.copy(FIX / "policy.onnx", tmp_path / "policy.onnx")
    d = json.loads((FIX / "policy_contract.json").read_text())
    d2 = copy.deepcopy(d)
    for k in ("input_size",):
        d2["onnx"][k] = 48
    d2["observation"]["size"] = 48
    d2["observation"]["frame_size"] = 48
    d2["observation"]["terms"][-1]["size"] = 3
    assert any("graph shapes" in e for e in check(d2, tmp_path))


# ------------------------------------------------------------------ history and clock
def test_history_fills_with_first_frame_and_rolls_back():
    h = ObsHistory(2, 3)
    h.push(np.array([1.0, 1.0]))
    assert h.vector().tolist() == [1, 1, 1, 1, 1, 1]
    h.push(np.array([2.0, 2.0]))
    assert h.vector().tolist() == [1, 1, 1, 1, 2, 2]
    h.push(np.array([9.0, 9.0]))
    h.reject_latest()
    assert h.vector().tolist() == [1, 1, 1, 1, 2, 2]


def test_clock_keeps_remainder_and_skips_backlog():
    c = PolicyClock(0.02)
    c.reset(0.0)
    ticks = [0.0, 0.007, 0.013, 0.021, 0.028, 0.041, 0.049]  # jittery 7 ms ticks
    assert [c.due(t) for t in ticks] == [True, False, False, True, False, True, False]
    c.reset(1.0)
    assert c.due(1.0)
    assert c.due(1.2)        # 10 periods late: one step ...
    assert not c.due(1.201)  # ... not a burst


# ------------------------------------------------------------------ safety
def test_sensor_validation():
    cfg = SafetyConfig()
    s = SensorFrame(1.0, np.array([2.0, 0, 0, 0]), np.zeros(3), 1.0, {"a": 0.0}, {"a": 0.0})
    assert any("norm" in f for f in validate_sensors(s, ["a"], 1.0, cfg))
    s = SensorFrame(1.0, np.array([1.05, 0, 0, 0]), np.zeros(3), 0.9, {"a": 0.0}, {"a": float("nan")})
    faults = validate_sensors(s, ["a", "b"], 1.0, cfg)
    assert any("joints: stale" in f for f in faults) and any("no reading" in f for f in faults)
    assert any("not finite" in f for f in faults)
    assert abs(np.linalg.norm(s.quat_wxyz) - 1.0) < 1e-12  # normalised when its norm is acceptable


def test_mode_machine_latches():
    mm = ModeMachine(SafetyConfig(ready_s=1.0))
    assert not mm.request_policy(0.0)
    assert mm.request_ready(0.0) and not mm.request_policy(0.5)  # blend not finished
    assert mm.request_policy(1.0)
    mm.fault(["imu: stale"], 2.0)
    assert mm.mode == Mode.DAMPING and not mm.request_ready(2.1)  # latched
    assert mm.clear_faults(3.0) and mm.request_ready(3.0)
    assert not mm.clear_faults(3.1)  # never while stiff


def test_entry_check_and_tilt():
    tilted = np.array([math.cos(math.radians(15)), math.sin(math.radians(15)), 0, 0])  # 30 deg roll
    assert abs(tilt_deg(tilted) - 30.0) < 1e-9
    assert entry_check(upright(), [0, 0, -1], 10) is None
    assert "tilt" in entry_check(tilted, [0, 0, -1], 10)


def test_heartbeat():
    hb = HeartbeatLease(0.2)
    assert hb.expired(0.0)
    hb.renew(1.0)
    assert not hb.expired(1.19) and hb.expired(1.21)


def test_ankle_guard_uses_motor_space():
    spec = json.loads((REPO / "spec" / "examples" / "humanoid_streamlined.robot.json").read_text())
    t = spec["transmissions"][0]
    g = AnkleTorqueGuard(t, [105.0, 105.0])
    tr, tp, tm, s = g.apply(0.0, 0.0, 10.0, 20.0)
    assert s == 1.0 and (tr, tp) == (10.0, 20.0)
    tr, tp, tm, s = g.apply(0.0, 0.0, 0.0, 400.0)
    assert s < 1.0 and max(abs(x) for x in tm) == pytest.approx(105.0)
    # the same joint torque costs more motor torque near the edge of the range than at neutral
    _, _, tm_edge, _ = g.apply(math.radians(20), math.radians(-35), 0.0, 50.0)
    _, _, tm_mid, _ = g.apply(0.0, 0.0, 0.0, 50.0)
    assert max(map(abs, tm_edge)) != pytest.approx(max(map(abs, tm_mid)), rel=1e-3)


# ------------------------------------------------------------------ runtime
def test_runtime_modes_and_faults(contract):
    cfg = SafetyConfig(ready_s=0.1, policy_blend_s=0.0)
    rt = Runtime(contract, cfg)
    s = frame_for(contract)
    cmds = rt.tick(0.0, s)
    assert rt.modes.mode == Mode.DAMPING and all(c.kp == 0 for c in cmds.values())
    assert rt.request_ready(0.0)
    rt.tick(0.05, frame_for(contract, 0.05))
    assert not rt.request_policy(0.05, s)
    rt.tick(0.1, frame_for(contract, 0.1))
    assert rt.request_policy(0.1, frame_for(contract, 0.1))
    cmds = rt.tick(0.1, frame_for(contract, 0.1))
    assert rt.stats["inferences"] == 1 and set(cmds) == set(contract.joint_names + contract.held_joint_names)
    # stale joints latch a fault and command damping
    s = frame_for(contract, 0.2)
    s.t_joints = 0.0
    cmds = rt.tick(0.2, s)
    assert rt.modes.mode == Mode.DAMPING and rt.modes.latched and all(c.kp == 0 for c in cmds.values())


def test_runtime_rejects_bad_action(contract):
    class Broken:
        def run(self, *_a, **_k):
            return [np.full((1, contract.n), np.nan, np.float32)]

    rt = Runtime(contract, SafetyConfig(ready_s=0.0), session=Broken())
    rt.request_ready(0.0)
    rt.request_policy(0.0, frame_for(contract))
    rt.tick(0.0, frame_for(contract))
    assert rt.modes.mode == Mode.DAMPING and rt.stats["rejected"] == 1 and rt.history.buf is None


def test_runtime_refuses_policy_when_tilted(contract):
    rt = Runtime(contract, SafetyConfig(ready_s=0.0))
    rt.request_ready(0.0)
    tilted = np.array([math.cos(math.radians(10)), math.sin(math.radians(10)), 0, 0])
    assert not rt.request_policy(0.0, frame_for(contract, quat=tilted))


def test_runtime_fall_latches(contract):
    rt = Runtime(contract, SafetyConfig(ready_s=0.0))
    rt.request_ready(0.0)
    rt.request_policy(0.0, frame_for(contract))
    fallen = np.array([math.cos(math.radians(30)), math.sin(math.radians(30)), 0, 0])  # 60 deg
    rt.tick(0.01, frame_for(contract, 0.01, fallen))
    assert rt.modes.mode == Mode.DAMPING and any("tilt" in r for r in rt.modes.latched)


def test_observation_history_layout(contract):
    d = copy.deepcopy(contract.data)
    d["observation"]["history"] = 3
    d["observation"]["size"] = 3 * 47

    class Echo:
        def __init__(self):
            self.seen = []

        def run(self, _out, feed):
            self.seen.append(next(iter(feed.values()))[0].copy())
            return [np.zeros((1, contract.n), np.float32)]

    from deploy.contract import Contract
    echo = Echo()
    rt = Runtime(Contract(d, FIX), SafetyConfig(ready_s=0.0, policy_blend_s=0.0), session=echo)
    rt.request_ready(0.0)
    rt.request_policy(0.0, frame_for(contract))
    for k in range(3):
        rt.tick(0.02 * k, frame_for(contract, 0.02 * k))
    first = echo.seen[0].reshape(3, 47)
    assert np.allclose(first[0], first[2])                     # filled with the first frame
    clock0 = first[2][-2:]
    later = echo.seen[2].reshape(3, 47)
    assert np.allclose(later[0][-2:], clock0) and not np.allclose(later[2][-2:], clock0)  # oldest first


def test_mujoco_end_to_end():
    pytest.importorskip("mujoco")
    from deploy.run_mujoco import run
    # every joint 0.05 rad off its default, to exercise the READY blend (0.1 leans humanoid_streamlined off its feet)
    r = run(FIX, seconds=4.5, command=(0.0, 0.0, 0.0), start_crouched=0.05)
    assert r["final_mode"] == "policy" and not r["latched"]
    assert 60 <= r["inferences"] <= 66  # 50 Hz for the ~1.3 s after READY
    assert r["min_base_z"] > 0.5


def test_backend_torque_limit_hook():
    """An opt-in torque law (e.g. training's motor lines) replaces the joint clip; without one nothing changes."""
    mujoco = pytest.importorskip("mujoco")
    from deploy.mujoco_backend import MujocoBackend
    from deploy.runtime import MotorCommand
    m = mujoco.MjModel.from_xml_string("""<mujoco><worldbody><body><joint name="j" type="hinge"/>
        <geom size="0.1" mass="1"/></body></worldbody><actuator><motor name="j" joint="j"/></actuator></mujoco>""")
    seen = []
    plain = MujocoBackend(m, ["j"], {"j": 5.0})
    hooked = MujocoBackend(m, ["j"], {"j": 5.0}, torque_limit=lambda t, q, qd: seen.append(t.copy()) or 0.5 * t)
    for be in (plain, hooked):
        be.send({"j": MotorCommand(q=1.0, kp=100.0, kd=0.0)}, 0.0)
    assert plain.torques()[0] == pytest.approx(5.0)        # 100 N m clipped to the 5 N m limit
    assert hooked.torques()[0] == pytest.approx(50.0)      # the hook sees the raw PD torque and decides
    assert seen[0][0] == pytest.approx(100.0)


def test_ankle_guard_speed_aware():
    """With torque-speed lines the guard limits a driving crank motor at its own speed, which depends on the ankle angle;
    braking keeps the peak; without joint speeds it is the plain peak-torque guard."""
    from deploy.safety import motor_line
    spec = json.loads((REPO / "spec" / "examples" / "humanoid_streamlined.robot.json").read_text())
    cat = {a["id"]: a for a in json.loads((REPO / "actuators" / "catalog.json").read_text())["actuators"]}
    t = spec["transmissions"][0]
    acts = [cat[leg["actuator"]] for leg in t["legs"]]
    g = AnkleTorqueGuard(t, [a["peak_torque_nm"] for a in acts], [motor_line(a) for a in acts])
    # at rest: the peak, as before
    _, _, tm0, s0 = g.apply(0.0, 0.0, 0.0, 400.0, 0.0, 0.0)
    assert s0 < 1.0 and max(map(abs, tm0)) == pytest.approx(105.0) and not g.speed_limited
    # pitching fast in the direction of the torque: less available, speed-limited
    _, _, tm1, s1 = g.apply(0.0, 0.0, 0.0, 400.0, 0.0, 8.0)
    assert s1 < s0 and g.speed_limited
    # the same joint speed against the torque (braking): back to the peak
    _, _, _, s2 = g.apply(0.0, 0.0, 0.0, 400.0, 0.0, -8.0)
    assert s2 == pytest.approx(s0)
    # joint speed that is fine at neutral drives the busier crank faster at some corner of the range (which corner
    # depends on the linkage: humanoid_streamlined's is toes down, roll +-20 deg pitch +40, 1.49x neutral)
    w_mid = max(map(abs, g.motor_speeds(0.0, 0.0, 0.0, 4.0)))
    w_edge = max(max(map(abs, g.motor_speeds(math.radians(r), math.radians(p), 0.0, 4.0)))
                 for r in (-20, 20) for p in (-40, 40))
    assert w_edge > 1.3 * w_mid
    assert g.overspeed(0.0, 0.0, 0.0, 0.0) == 0.0
    assert g.overspeed(0.0, 0.0, 0.0, 20.0) > 1.0  # 20 rad/s of pitch turns a crank past its no-load speed


def test_runtime_clips_command_to_trained_ranges(contract):
    """A command outside the contract's velocity_command ranges reaches the policy clipped; NaN becomes 0."""
    rt = Runtime(contract, SafetyConfig())
    rng = next(t for t in contract.data["observation"]["terms"] if t["name"] == "velocity_command")["ranges"]
    c = rt.clip_command((5.0, -5.0, 0.3))
    assert list(c) == [rng["vx"][1], rng["vy"][0], 0.3] and rt.stats["commands_clipped"] == 1
    c = rt.clip_command((0.2, 0.0, float("nan")))
    assert list(c) == [0.2, 0.0, 0.0] and rt.stats["commands_clipped"] == 2
    c = rt.clip_command((0.2, 0.1, -0.1))
    assert list(c) == [0.2, 0.1, -0.1] and rt.stats["commands_clipped"] == 2
    # in the observation the policy gets, the command term holds the clipped value
    f = rt.frame(frame_for(contract), rt.clip_command((9.0, 0.0, 0.0)))
    off = sum(t["size"] for t in rt.terms[:[t["name"] for t in rt.terms].index("velocity_command")])
    assert f[off] == pytest.approx(rng["vx"][1])
