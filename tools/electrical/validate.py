"""Known cases the models must reproduce before their results are used. run_all.py runs these first; --check fails on any 'OFF'.

1. Motor loss model vs each sheet's rated-point efficiency, WITHOUT the fitted gear efficiency (copper + no-load loss only).
   The model may read higher than the sheet (gear loss is missing there); it must be within 6 efficiency points.
2. Torque-speed line voltage scaling vs the no-load speeds knossos used at 48 V and 40 V (deploy/demand_40v.json, S3a).
3. CAN frame timing vs kokalos's measured 222-270 us per command and reply at 1 Mbit/s (humanoidWiring.ts BUS).
4. RC pre-charge: a step-by-step integration vs the closed form (3 tau -> 95.0 %).
5. Feed solver vs the closed form for one resistor and a constant-power load.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

import model as M
import params as PR

HERE = Path(__file__).resolve().parent


def run() -> list[dict]:
    rows = []
    for mid, m in PR.MOTORS.items():
        if m.efficiency is None:
            rows.append(dict(case=f"efficiency {m.model}", model=None, reference=None, ok=True, note="sheet prints no efficiency: nothing to compare"))
            continue
        w = m.rated_rpm * M.RPM
        p_in = float(M.input_power(m, m.rated_nm, w, standby_w=0.0, fitted=False))
        eff = m.rated_nm * w / p_in
        err = eff - m.efficiency
        rows.append(dict(case=f"efficiency {m.model}", model=round(eff, 3), reference=m.efficiency, error=round(err, 3), ok=abs(err) <= 0.06,
                         note=f"fitted gear/drive efficiency {M.gear_eff(m):.3f} closes the gap in the run"))
    s3a = json.loads((HERE / "demand_s3a_summary.json").read_text())["walk_speed_cases"]
    # knossos's demand_40v.json carries no_load per motor; the snapshot keeps peaks only, so compare with the values it printed
    ref = {("48", "myactuator-x10-200"): 8.38, ("40", "myactuator-x10-200"): 6.98, ("48", "myactuator-x8-120"): 16.55, ("40", "myactuator-x8-120"): 13.79}
    for (volts, mid), r in ref.items():
        m = PR.MOTORS[mid]
        w0 = m.no_load_rpm * M.RPM * float(volts) / m.v_rated
        rows.append(dict(case=f"no-load speed {m.model} at {volts} V", model=round(w0, 2), reference=r, error=round(w0 - r, 3), ok=abs(w0 - r) < 0.01,
                         note="knossos S3a deploy/demand_40v.json no_load"))
    assert s3a  # the snapshot exists
    bits, stuff = 111, 24
    pair = (2 * bits, 2 * (bits + stuff))
    rows.append(dict(case="CAN command+reply at 1 Mbit/s (us)", model=list(pair), reference=[222, 270], ok=tuple(pair) == (222, 270),
                     note="8-byte standard frames with interframe space; worst case adds 24 stuff bits each"))
    R, C, V = 47.0, 1000e-6, 50.4
    dt, v, t = 1e-6, 0.0, 0.0
    while t < 3 * R * C:
        v += (V - v) / (R * C) * dt
        t += dt
    rows.append(dict(case="RC pre-charge at 3 tau", model=round(v / V, 4), reference=round(1 - math.exp(-3), 4), ok=abs(v / V - (1 - math.exp(-3))) < 1e-3, note="explicit Euler, 1 us steps"))
    r, p, ocv = 0.05, 1500.0, 40.0
    i_exact = (ocv - math.sqrt(ocv * ocv - 4 * r * p)) / (2 * r)

    class F:
        name, motors, ids = "x", ["m"], {"m": "none"}

        def r_trunk(self, _):
            return r

        def r_branch(self, *_):
            return 0.0
    out = M.solve_network({"m": np.array([p])}, [F()], ocv, 0.0, 20.0, np.array([0.0]))
    i_m = float(out["i_motor"]["m"][0])
    rows.append(dict(case="feed solver, 50 mOhm, 1500 W at 40 V (A)", model=round(i_m, 4), reference=round(i_exact, 4), ok=abs(i_m - i_exact) < 1e-3, note="V I - R I^2 = P"))
    return rows


if __name__ == "__main__":
    for row in run():
        print(row)
