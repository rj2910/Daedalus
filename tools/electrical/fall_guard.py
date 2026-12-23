"""Keep falls out of the walking rows.

A walker trace (capture_zmp.py) that falls carries, before the walker's own fall test fires, frames where the robot is
already going over: torques and speeds there are a fall, not walking, and fed to the walking rows they give false
failures (stop energy, brake heat, stop damping, motor RMS, coil ride-through). This module finds the fall in the
trace and keeps only the steady walking before it, or refuses the trace.

Fall onset: the first physics step where either
  - the pelvis tilts more than TILT_RAD from vertical (roll or pitch, as sim/walk_zmp.py measures it), or
  - the pelvis height leaves Z_BAND times its standing height (a drop, or the bounce a fall can throw it into).
Main's walker traces (0.50 and 0.67 m/s, 23 Dec) stay within 0.154 rad and 0.965-1.054 x standing height, so the
thresholds sit about 2x outside normal walking. The 0.90 m/s fall case crosses 0.30 rad at 1.91 s (physics time).
If the walker reports a fall (its own "fell") but neither threshold is crossed, the onset is taken as the trace's end.

Steady walking = the trace up to MARGIN_S before the onset. It must last at least MIN_STEADY_S, else FallError: the
RMS and peak rows need several gait cycles (0.67 m/s takes 0.45 s steps, so 4 s holds the ~1 s stand-up and 6+ steps).
A trace that has no pelvis record (captured before this guard) is refused if the walker says it fell.
"""
from __future__ import annotations

import numpy as np

TILT_RAD = 0.30          # 17 degrees; normal walking peaks at 0.154 rad
Z_BAND = (0.88, 1.12)    # x standing pelvis height; normal walking 0.965 to 1.054
MARGIN_S = 0.5           # cut this long before the onset
MIN_STEADY_S = 4.0       # shortest steady walking the walking rows accept


class FallError(RuntimeError):
    pass


def fall_onset(t, pelvis_z, tilt, z0, fell=-1.0):
    """Index of the first fall step, or None when the trace holds no fall."""
    zr = np.asarray(pelvis_z, float) / float(z0)
    bad = (np.asarray(tilt, float) > TILT_RAD) | (zr < Z_BAND[0]) | (zr > Z_BAND[1]) | ~np.isfinite(zr)
    if bad.any():
        return int(np.argmax(bad))
    if fell is not None and fell > 0:
        return len(t) - 1
    return None


def steady_walk(tr: dict, name: str) -> dict:
    """Return tr cut to its steady walking (unchanged when it does not fall). tr: run_all.load_trace's dict, with the
    pelvis record under 'pelvis_z', 'tilt', 'pelvis_z0' when captured. Raises FallError when too little walking is left."""
    t = tr["t"]
    if "pelvis_z" not in tr:
        if tr["fell"] > 0:
            raise FallError(f"walker trace {name} fell (walker time {tr['fell']} s) and has no pelvis record to find where: "
                            "rerun  uv run tools/electrical/capture_zmp.py")
        return dict(tr, fall=None)
    i = fall_onset(t, tr["pelvis_z"], tr["tilt"], tr["pelvis_z0"], tr["fell"])
    if i is None:
        return dict(tr, fall=None)
    t_on = float(t[i])
    keep = t < t_on - MARGIN_S
    kept_s = float(t[keep][-1] - t[0]) if keep.any() else 0.0
    info = dict(onset_s=round(t_on, 3), cut_s=round(t_on - MARGIN_S, 3), kept_s=round(kept_s, 3), tilt_rad=TILT_RAD, z_band=Z_BAND,
                margin_s=MARGIN_S, min_steady_s=MIN_STEADY_S, walker_fell=tr["fell"])
    if kept_s < MIN_STEADY_S:
        raise FallError(f"walker trace {name} falls at {t_on:.2f} s (physics time; pelvis tilt > {TILT_RAD} rad or height outside "
                        f"{Z_BAND[0]}-{Z_BAND[1]} x standing). Cutting {MARGIN_S} s before it leaves {kept_s:.2f} s of steady walking, "
                        f"under the {MIN_STEADY_S} s the walking rows need. Fix the walker or its gains; fall frames are never used as walking.")
    out = {k: (v[keep] if isinstance(v, np.ndarray) and len(v) == len(t) else v) for k, v in tr.items()}
    out["fall"] = info
    out["fell"] = -1.0                # what is kept does not fall; the walker's own figure stays in info
    out["source"] = tr["source"] + f"; cut at {info['cut_s']} s, {MARGIN_S} s before a fall at {info['onset_s']} s (fall_guard.py)"
    return out
