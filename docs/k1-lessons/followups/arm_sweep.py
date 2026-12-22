"""Phase-5 walk in the deploy runtime with the X12-320 joints' armature changed (the trained value is 0.516)."""
import json, sys
from pathlib import Path
import mujoco, numpy as np
from deploy import run_mujoco as rm
from deploy.safety import Mode

export = Path(sys.argv[1])
out = {}
for arm in (0.516, 0.2, 0.066, 0.02):
    for vx in (0.5, 1.0):
        c, robot, be, rt = rm.setup(export)
        big = be.m.dof_armature > 0.4
        be.m.dof_armature[big] = arm
        mujoco.mj_forward(be.m, be.d)
        dt = be.m.opt.timestep; t = 0.0; rr = rp = False; xs = []; zmin = 9
        while t < 12.0:
            s = be.sensors()
            if not rr and t >= 0.2: rr = rt.request_ready(t)
            if rr and not rp and rt.modes.ready_progress(t) >= 1.0: rp = rt.request_policy(t, s)
            cmd = (vx, 0, 0) if rt.modes.mode == Mode.POLICY and t - rt.t_policy > 1.0 else (0, 0, 0)
            be.send(rt.tick(t, s, cmd), t); be.step(); t += dt
            zmin = min(zmin, be.d.qpos[2])
            if abs(t - 8.0) < dt / 2 or abs(t - 12.0) < dt / 2: xs.append(be.d.qpos[0])
        # torque-level oscillation indicator: mean |qd| of hip/knee in the last steps is not kept; use action smoothness
        key = f"arm{arm}_vx{vx}"
        out[key] = {"dofs_changed": int(big.sum()), "final_mode": rt.modes.mode.value, "latched": rt.modes.latched,
                    "min_base_z": round(float(zmin), 3), "steady_vx": round(float((xs[-1] - xs[0]) / 4.0), 3) if len(xs) == 2 else None}
        print(key, out[key], flush=True)
Path(sys.argv[2]).write_text(json.dumps(out, indent=1))
