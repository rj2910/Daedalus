"""uv run --with pytest --with mujoco --with numpy python -m pytest sim/tests/test_gantry.py -q

The gantry scene (sim/gantry.py, built in memory): the robot hangs still with its feet clear, and lands on its feet
once released. Every built robot with a floating base.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gantry  # noqa: E402

HUNG = [r for r in gantry.ROBOTS_WITH_FREE_BASE if (gantry.SIM / r / "scene.xml").exists()]


@pytest.mark.parametrize("robot", HUNG)
def test_hangs_then_lands(robot):
    r = gantry.check(robot)
    assert r["finite"]
    assert r["max_root_drift_while_hanging_m"] < 0.02
    assert r["floor_contacts_while_hanging"] == 0 and r["min_clearance_while_hanging_m"] > 0.0
    assert r["floor_contacts_after_release"] > 0
    assert r["root_z_after_release_m"] < r["root_z_at_release_m"] - 0.1
