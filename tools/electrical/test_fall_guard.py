# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy"]
# ///
"""Synthetic traces for fall_guard.py: a fall is never read as walking.

    uv run tools/electrical/test_fall_guard.py       # or: pytest tools/electrical/test_fall_guard.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fall_guard as G  # noqa: E402

DT, Z0 = 0.002, 0.8


def trace(duration_s, fall_at=None, kind="tilt", walker_fell=None):
    """A walking trace (small sway) that, from fall_at, tips over (tilt) or drops (z), with torques that jump in the fall."""
    t = np.arange(0, duration_s, DT)
    tilt = 0.08 * np.abs(np.sin(2 * np.pi * t / 0.9))
    z = Z0 * (1 + 0.03 * np.sin(2 * np.pi * t / 0.45))
    torque = np.tile(10 * np.sin(2 * np.pi * t / 0.9)[:, None], (1, 3))
    if fall_at is not None:
        f = t >= fall_at
        ramp = (t[f] - fall_at) / 0.4
        if kind == "tilt":
            tilt[f] += ramp
        else:
            z[f] *= 1 - 0.3 * ramp
        torque[f] = 200.0                                   # the fall's torques: must never reach the walking rows
    fell = walker_fell if walker_fell is not None else (-1.0 if fall_at is None else fall_at + 0.3)
    return dict(t=t, torque=torque, speed=torque * 0, fell=fell, source="synthetic", pelvis_z=z, tilt=tilt, pelvis_z0=Z0,
                motors=["a", "b", "c"], ids=["x", "x", "x"])


def test_no_fall_unchanged():
    tr = trace(7.0)
    out = G.steady_walk(tr, "steady")
    assert out["fall"] is None and len(out["t"]) == len(tr["t"]) and np.array_equal(out["torque"], tr["torque"])


def test_tilt_fall_cut_before_onset():
    out = G.steady_walk(trace(8.0, fall_at=6.0), "tilt fall")
    onset = out["fall"]["onset_s"]
    assert 6.0 <= onset < 6.2, onset
    assert out["t"][-1] < onset - G.MARGIN_S + DT
    assert np.abs(out["torque"]).max() < 11, "fall torques leaked into the walking trace"
    assert out["fell"] < 0 and out["fall"]["kept_s"] >= G.MIN_STEADY_S
    assert all(len(out[k]) == len(out["t"]) for k in ("torque", "speed", "pelvis_z", "tilt"))


def test_height_drop_fall_cut():
    out = G.steady_walk(trace(8.0, fall_at=5.5, kind="z"), "drop")
    assert 5.5 <= out["fall"]["onset_s"] < 5.8 and np.abs(out["torque"]).max() < 11


def test_short_walk_before_fall_refused():
    try:
        G.steady_walk(trace(4.0, fall_at=3.0), "early fall")
    except G.FallError as e:
        assert "falls at" in str(e) and "never used as walking" in str(e)
    else:
        raise AssertionError("a trace with under MIN_STEADY_S of walking before the fall was accepted")


def test_walker_fell_without_threshold_cuts_at_end():
    tr = trace(7.0, walker_fell=7.0)                      # the walker says it fell; the pelvis record shows nothing
    out = G.steady_walk(tr, "flag only")
    assert out["t"][-1] <= tr["t"][-1] - G.MARGIN_S + DT


def test_no_pelvis_record_and_fell_refused():
    tr = trace(8.0, fall_at=6.0)
    for k in ("pelvis_z", "tilt", "pelvis_z0"):
        tr.pop(k)
    try:
        G.steady_walk(tr, "old capture")
    except G.FallError as e:
        assert "capture_zmp.py" in str(e)
    else:
        raise AssertionError("a falling trace with no pelvis record was accepted")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in tests:
        f()
        print("ok", f.__name__)
    print(len(tests), "passed")
