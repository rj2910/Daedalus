"""A MuJoCo stand-in for the robot's hardware, so the reference runtime runs unchanged in simulation (K1 lesson 6:
the same code in sim, mock and real).

It behaves like the motors will: each joint runs its own PD on the last MotorCommand it got, at the physics rate,
clipped to its torque limit (with the training's speed taper) and, for a parallel ankle, to what its two crank motors
can give at the current angle and speed (AnkleTorqueGuard, along each motor's torque-speed line). A joint whose command is older than command_timeout_s drops to
damping by itself, as the motor-side watchdog must.

    uv run --python 3.12 --with mujoco --with numpy --with onnxruntime python -m deploy.run_mujoco <export folder>
"""
from __future__ import annotations

import sys
from pathlib import Path

import mujoco
import numpy as np

from .runtime import MotorCommand
from .safety import AnkleTorqueGuard, SafetyConfig, SensorFrame, motor_line

REPO = Path(__file__).resolve().parent.parent
SPEED_TAPER = 0.2  # as training/locomotion/robot.py


def training_robot(robot_toml: str | Path):
    """The robot exactly as training builds it (motor actuators on every hinge, feet-only contacts)."""
    sys.path.insert(0, str(REPO / "training" / "locomotion"))
    from robot import build, load_config
    return build(load_config(robot_toml))


def ankle_guards(spec_path: Path, catalog_path: Path | None = None, voltage_scale: float = 1.0,
                 speed_aware: bool = True, no_load_rpm: dict[str, float] | None = None) -> list[AnkleTorqueGuard]:
    """One guard per parallel (RSU) linkage: the ankles, and a parallel waist where the spec has one. speed_aware:
    limit each crank motor along its torque-speed line (catalog, rated voltage x voltage_scale), not only at its peak
    torque. no_load_rpm: published no-load speeds by actuator id, a robot file's [motors.no_load_rpm], used as
    training/locomotion/motors.py uses them."""
    import json
    spec = json.loads(spec_path.read_text())
    cat = {a["id"]: a for a in json.loads((catalog_path or REPO / "actuators" / "catalog.json").read_text())["actuators"]}
    for aid, rpm in (no_load_rpm or {}).items():
        cat[aid] = {**cat[aid], "no_load_speed_rpm": float(rpm)}
    out = []
    for t in spec.get("transmissions", []):
        if t.get("type") == "rsu_ankle":
            acts = [cat[leg["actuator"]] for leg in t["legs"]]
            out.append(AnkleTorqueGuard(t, [a["peak_torque_nm"] for a in acts],
                                        [motor_line(a) for a in acts] if speed_aware else None, voltage_scale))
    return out


class MujocoBackend:
    def __init__(self, m: mujoco.MjModel, joint_names: list[str], effort: dict[str, float],
                 velocity: dict[str, float | None] | None = None, root_body: str | int = 1,
                 guards: list[AnkleTorqueGuard] | None = None, safety: SafetyConfig | None = None,
                 damping_kd: float | None = None, torque_limit=None):
        """torque_limit: optional (tau, q, qd) -> tau in joint order, used instead of the joint clip and the ankle
        guards, e.g. training's motor torque-speed lines (motors.limited_torque) for a run trained with motor_limits."""
        self.m, self.d = m, mujoco.MjData(m)
        self.torque_limit = torque_limit
        self.names = joint_names
        jid = [m.joint(n).id for n in joint_names]
        self.qadr = np.array([m.jnt_qposadr[j] for j in jid])
        self.vadr = np.array([m.jnt_dofadr[j] for j in jid])
        self.act = np.array([m.actuator(n).id for n in joint_names])
        self.eff = np.array([effort[n] for n in joint_names])
        v = velocity or {}
        self.vmax = np.array([v.get(n) or np.inf for n in joint_names])
        self.root = m.body(root_body).id if isinstance(root_body, str) else root_body
        self.cfg = safety or SafetyConfig()
        self.damping_kd = self.cfg.damping_kd if damping_kd is None else damping_kd
        self.guards = []
        # Joints under a speed-aware ankle guard are limited by it alone, at their two crank motors; the joint-space
        # clip (one worst-case torque and speed for the whole range) would hold them back everywhere else.
        self.by_guard = np.zeros(len(joint_names), bool)
        for g in guards or []:
            if g.roll in joint_names and g.pitch in joint_names:
                ir, ip = joint_names.index(g.roll), joint_names.index(g.pitch)
                self.guards.append((g, ir, ip))
                if g.lines is not None:
                    self.by_guard[[ir, ip]] = True
        n = len(joint_names)
        self.q_t, self.kp, self.kd, self.ff = np.zeros(n), np.zeros(n), np.full(n, self.damping_kd), np.zeros(n)
        self.t_cmd = np.full(n, -np.inf)
        self.time = 0.0
        self.guard_cuts = 0
        self.speed_cuts = 0       # of guard_cuts, those set by a crank motor's speed
        self.max_overspeed = 0.0  # busiest crank motor's speed / its no-load speed, over the run
        self.watchdog_trips = 0

    # ---------------------------------------------------------------- what the robot reports
    def sensors(self) -> SensorFrame:
        d = self.d
        q = d.qpos[self.qadr]
        qd = d.qvel[self.vadr]
        return SensorFrame(t_imu=self.time, quat_wxyz=d.qpos[3:7].copy(), gyro=d.qvel[3:6].copy(),
                           t_joints=self.time, q=dict(zip(self.names, q.tolist())), qd=dict(zip(self.names, qd.tolist())))

    # ---------------------------------------------------------------- what it is told
    def send(self, cmds: dict[str, MotorCommand], now: float):
        for i, n in enumerate(self.names):
            c = cmds.get(n)
            if c is not None:
                self.q_t[i], self.kp[i], self.kd[i], self.ff[i], self.t_cmd[i] = c.q, c.kp, c.kd, c.tau_ff, now

    # ---------------------------------------------------------------- the motors and the world
    def torques(self) -> np.ndarray:
        d = self.d
        q, qd = d.qpos[self.qadr], d.qvel[self.vadr]
        stale = self.time - self.t_cmd > self.cfg.command_timeout_s
        if np.any(stale & (self.kp > 0)):
            self.watchdog_trips += 1
        kp = np.where(stale, 0.0, self.kp)
        kd = np.where(stale, self.damping_kd, self.kd)
        tau = kp * (self.q_t - q) - kd * qd + np.where(stale, 0.0, self.ff)
        if self.torque_limit is not None:
            return np.asarray(self.torque_limit(tau, q, qd), dtype=float)
        vmax = np.where(np.isfinite(self.vmax) & ~self.by_guard, self.vmax, 1e6)
        eff = np.where(self.by_guard, 1e6, self.eff)
        room = np.clip((vmax - np.abs(qd)) / (SPEED_TAPER * vmax), 0.0, 1.0)
        tau = np.clip(tau, -eff * np.where(qd < 0, room, 1.0), eff * np.where(qd > 0, room, 1.0))
        for g, ir, ip in self.guards:
            tr, tp, _, s = g.apply(q[ir], q[ip], tau[ir], tau[ip], qd[ir], qd[ip])
            self.max_overspeed = max(self.max_overspeed, g.overspeed(q[ir], q[ip], qd[ir], qd[ip]))
            if s < 1.0:
                self.guard_cuts += 1
                self.speed_cuts += g.speed_limited
                tau[ir], tau[ip] = tr, tp
        return tau

    def step(self, hold: list[tuple[int, int, float]] = ()):
        self.d.ctrl[self.act] = self.torques()
        for qa, va, v in hold:
            self.d.qpos[qa], self.d.qvel[va] = v, 0.0
        mujoco.mj_step(self.m, self.d)
        self.time += self.m.opt.timestep
