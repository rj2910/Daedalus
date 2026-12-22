"""uv run --python 3.12 --with pytest --with mujoco --with numpy python -m pytest tools/tests -q"""
import sys
import tomllib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import consistency  # noqa: E402

REPO = consistency.REPO


@pytest.mark.parametrize("robot", consistency.all_robots())
def test_no_errors_in_repo(robot):
    r = consistency.run(robot)
    assert r.count("error") == 0, [f["message"] for f in r.findings if f["level"] == "error"]


def test_catches_bad_toml(tmp_path):
    src = REPO / "training" / "locomotion" / "robots" / "humanoid_dynamic.toml"
    text = src.read_text().replace("knee_left = 0.50", "knee_left = -0.50").replace('match = "^hip_yaw"', 'match = "^hipyaw"')
    bad = tmp_path / "humanoid_dynamic.toml"
    bad.write_text(text)
    tomllib.loads(text)
    r = consistency.run("humanoid_dynamic", bad)
    checks = {f["check"] for f in r.findings if f["level"] == "error"}
    assert "toml/default_pose" in checks      # knee bent backwards, outside [0, 110 deg]
    assert "toml/pd" in checks                # hip_yaw now falls through to no rule
    assert any(f["check"] == "toml/pd-unused" for f in r.findings)


def test_voltage_range_covers_bus():
    """A motor rated 24 V on a 48 V bus is an info when its published range covers 48 V, a warning otherwise."""
    spec = {"joints": [{"name": "a", "actuator": "m48"}, {"name": "b", "actuator": "m48"}, {"name": "c", "actuator": "m24"}]}
    for rng, level in (([20, 55], "info"), ([20, 30], "warn"), (None, "warn")):
        m24 = {"id": "m24", "kind": "planetary", "voltage_v": 24, "verified": True, "peak_torque_nm": 1,
               "rated_speed_rpm": 1, "mass_kg": 1, **({"voltage_range_v": rng} if rng else {})}
        cat = {"m48": {"id": "m48", "kind": "planetary", "voltage_v": 48, "verified": True, "peak_torque_nm": 1,
                       "rated_speed_rpm": 1, "mass_kg": 1}, "m24": m24}
        r = consistency.Report("t")
        consistency.check_catalog(r, spec, cat)
        got = {f["level"] for f in r.findings if f["check"].startswith("catalog/voltage")}
        assert got == {level}, (rng, r.findings)
