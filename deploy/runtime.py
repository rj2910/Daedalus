"""Reference runtime: runs an exported policy (deploy/contract.py) on any backend with a fixed per-tick order
(K1 lesson 4): sense -> decide -> act -> command.

    rt = Runtime(contract, safety=SafetyConfig())
    every tick (1 kHz on hardware, the physics rate in simulation):
        cmds = rt.tick(now, sensors, command)      # {joint: MotorCommand(q, kp, kd, tau_ff)}
        backend.send(cmds, now)

The policy runs every `policy_dt` of measured time (PolicyClock keeps the remainder, so a late tick does not drift the
schedule); between inferences the last targets are held. Each policy joint is matched by name. MotorCommand is the
MIT-style command a motor with its own PD takes (position, gains, feed-forward torque), so the PD runs in the motor at
its own rate, not on this computer.

This is the reference for behaviour, in Python. A hardware runtime (C++/Rust, real-time thread, lock-free buffers from
the ROS executor) should reproduce it tick for tick; deploy/tests check this one.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .contract import Contract
from .safety import Mode, ModeMachine, SafetyConfig, SensorFrame, entry_check, projected_gravity, tilt_deg, validate_sensors


@dataclass
class MotorCommand:
    q: float
    kp: float
    kd: float
    tau_ff: float = 0.0


class ObsHistory:
    """The last `length` frames, oldest first. The first push fills every slot with that frame (as K1 and env.py do);
    reject_latest() undoes the last push, so one rejected action doesn't leave a bad frame in the next input."""

    def __init__(self, frame_size: int, length: int):
        self.frame_size, self.length = frame_size, length
        self.buf: np.ndarray | None = None
        self._prev: np.ndarray | None = None

    def reset(self):
        self.buf = self._prev = None

    def push(self, frame: np.ndarray):
        frame = np.asarray(frame, np.float64)
        assert frame.shape == (self.frame_size,), frame.shape
        self._prev = None if self.buf is None else self.buf.copy()
        self.buf = np.tile(frame, (self.length, 1)) if self.buf is None else np.vstack([self.buf[1:], frame])

    def reject_latest(self):
        self.buf = self._prev
        self._prev = None

    def vector(self) -> np.ndarray:
        return self.buf.reshape(-1)


class PolicyClock:
    """Counts policy steps from measured time: accumulate the elapsed time, run when a full period has built up,
    keep the remainder (K1's advance_policy_tick). Several missed periods give one step, not a burst."""

    def __init__(self, period: float):
        self.period, self.acc, self.last = period, 0.0, None

    def reset(self, now: float):
        self.acc, self.last = self.period, now  # due at once: the first inference happens on the first tick

    def due(self, now: float) -> bool:
        if self.last is None:
            self.reset(now)
        self.acc += now - self.last
        self.last = now
        if self.acc + 1e-9 >= self.period:
            self.acc -= self.period
            if self.acc >= self.period:  # missed whole periods: drop them rather than catch up in a burst
                self.acc = 0.0
            return True
        return False


def smoothstep(p: float) -> float:
    p = min(max(p, 0.0), 1.0)
    return p * p * (3 - 2 * p)


class Runtime:
    def __init__(self, contract: Contract, safety: SafetyConfig | None = None, session=None,
                 first_frame_gravity=(0.0, 0.0, -1.0)):
        self.c = contract
        self.cfg = safety or SafetyConfig()
        self.modes = ModeMachine(self.cfg)
        self.sess = session or contract.onnx_session()
        d = contract.data
        self.names = contract.joint_names
        self.held = contract.held_joint_names
        self.default = np.array(contract.field("default_position"))
        self.kp, self.kd = np.array(contract.field("kp")), np.array(contract.field("kd"))
        self.held_default = {j["name"]: j for j in d.get("held_joints", [])}
        self.scale = float(d["action"]["scale"])
        self.terms = d["observation"]["terms"]
        self.history = ObsHistory(d["observation"]["frame_size"], d["observation"]["history"])
        self.clock = PolicyClock(contract.policy_dt)
        clock_term = next((t for t in self.terms if t["name"] == "gait_clock"), None)
        self.phase_rate = float(clock_term.get("phase_rate_hz") or 0.0) if clock_term else 0.0
        self.first_frame_gravity = np.asarray(first_frame_gravity, float)
        self.publish_failed = False
        self.heartbeat = None          # a HeartbeatLease, or None for no operator lease (simulation)
        self._reset_policy_state()
        self.q_start: dict[str, float] = {}
        self.ready_target = self.default.copy()
        self.t_policy = 0.0
        self.stats = {"inferences": 0, "rejected": 0, "ticks": 0, "commands_clipped": 0}
        # The command ranges the policy was trained on (contract velocity_command.ranges): a command outside them is
        # clipped, not passed on. Past its trained top speed a policy slows down or stumbles (humanoid_dynamic walk_k1, on wave5/dynamic-legs:
        # 1.32 m/s at its 1.5 m/s maximum, 0.35 m/s when asked for 2.0).
        vel = next((t for t in self.terms if t["name"] == "velocity_command"), None)
        rng = (vel or {}).get("ranges") or {}
        keys = ("vx", "vy", "wz")
        self.cmd_lo = np.array([rng[k][0] for k in keys]) if all(k in rng for k in keys) else None
        self.cmd_hi = np.array([rng[k][1] for k in keys]) if self.cmd_lo is not None else None
        self.last_command = np.zeros(3)

    # ---------------------------------------------------------------- operator requests
    def request_ready(self, now: float) -> bool:
        return self.modes.request_ready(now)

    def request_policy(self, now: float, sensors: SensorFrame) -> bool:
        problem = entry_check(sensors.quat_wxyz, self.first_frame_gravity, self.cfg.entry_tilt_tol_deg)
        ok = self.modes.request_policy(now, problem)
        if ok:
            self._reset_policy_state()
            self.clock.reset(now)
            self.t_policy = now
        return ok

    def _reset_policy_state(self):
        self.history.reset()
        self.last_action = np.zeros(len(self.names))
        self.targets = self.default.copy()
        self.phase = 0.0

    # ---------------------------------------------------------------- observation
    def frame(self, s: SensorFrame, command) -> np.ndarray:
        q = np.array([s.q[n] for n in self.names])
        qd = np.array([s.qd[n] for n in self.names])
        parts = []
        for t in self.terms:
            n = t["name"]
            if n == "base_angular_velocity":
                v = np.asarray(s.gyro, float)
            elif n == "projected_gravity":
                v = projected_gravity(s.quat_wxyz)
            elif n in ("velocity_command", "jump_command", "fall_command"):
                v = np.asarray(command, float)
            elif n == "joint_position":
                v = q - self.default
            elif n == "joint_velocity":
                v = qd
            elif n == "last_action":
                v = self.last_action
            elif n == "gait_clock":
                v = np.array([math.sin(2 * math.pi * self.phase), math.cos(2 * math.pi * self.phase)])
            else:
                raise ValueError(f"unknown observation term {n}")
            parts.append(v * t.get("scale", 1.0))
        return np.concatenate(parts)

    def clip_command(self, command) -> np.ndarray:
        """The operator's command as the policy will see it: non-finite values become 0, and with the contract's ranges
        each of vx, vy, wz is clipped into its trained range. Other command kinds (jump, fall) pass through."""
        c = np.asarray(command, float).copy()
        bad = ~np.isfinite(c)
        c[bad] = 0.0
        if self.cmd_lo is not None and c.shape == (3,):
            clipped = np.clip(c, self.cmd_lo, self.cmd_hi)
            if bad.any() or np.any(clipped != c):
                self.stats["commands_clipped"] += 1
            c = clipped
        elif bad.any():
            self.stats["commands_clipped"] += 1
        return c

    # ---------------------------------------------------------------- one tick
    def tick(self, now: float, s: SensorFrame, command=(0.0, 0.0, 0.0)) -> dict[str, MotorCommand]:
        self.stats["ticks"] += 1
        # 1. sense
        faults = validate_sensors(s, self.names + self.held, now, self.cfg)
        if not faults and tilt_deg(s.quat_wxyz) > self.cfg.fall_tilt_deg and self.modes.mode != Mode.DAMPING:
            faults.append(f"tilt {tilt_deg(s.quat_wxyz):.0f} deg past {self.cfg.fall_tilt_deg}")
        if self.heartbeat is not None and self.heartbeat.expired(now) and self.modes.mode != Mode.DAMPING:
            faults.append("operator heartbeat lost")
        if self.publish_failed:
            faults.append("a motor command could not be sent")
            self.publish_failed = False
        # 2. decide
        self.modes.fault(faults, now)
        mode = self.modes.mode
        if mode == Mode.READY and not self.q_start:
            self.q_start = {n: s.q[n] for n in self.names + self.held}
        if mode != Mode.READY:
            self.q_start = {} if mode == Mode.DAMPING else self.q_start
        # 3. act
        if mode == Mode.POLICY and self.clock.due(now):
            self.last_command = self.clip_command(command)
            self._infer(now, s, self.last_command)
        # 4. command
        return self._commands(now, s)

    def _infer(self, now, s, command):
        self.history.push(self.frame(s, command))
        obs = self.history.vector().astype(np.float32)[None]
        a = self.sess.run([self.c.data["onnx"]["output"]], {self.c.data["onnx"]["input"]: obs})[0][0].astype(np.float64)
        if a.shape != (len(self.names),) or not np.all(np.isfinite(a)) or np.max(np.abs(a)) > self.cfg.max_action_abs:
            self.history.reject_latest()
            self.stats["rejected"] += 1
            self.modes.fault(["policy action not finite or out of range"], now)
            return
        a = np.clip(a, -1.0, 1.0)
        self.stats["inferences"] += 1
        self.targets = self.default + self.scale * a
        self.last_action = a
        self.phase = (self.phase + self.c.policy_dt * self.phase_rate) % 1.0

    def _commands(self, now, s) -> dict[str, MotorCommand]:
        mode = self.modes.mode
        out = {}
        if mode == Mode.DAMPING:
            for n in self.names + self.held:
                out[n] = MotorCommand(s.q.get(n, 0.0), 0.0, self.cfg.damping_kd)
            return out
        if mode == Mode.READY:
            p = smoothstep(self.modes.ready_progress(now))
            for i, n in enumerate(self.names):
                q0 = self.q_start.get(n, s.q[n])
                out[n] = MotorCommand(q0 + p * (self.default[i] - q0), self.kp[i], self.kd[i])
            self.ready_target = self.default.copy()
        else:  # POLICY: blend from the ready pose to the policy's targets over policy_blend_s
            b = smoothstep((now - self.t_policy) / self.cfg.policy_blend_s) if self.cfg.policy_blend_s > 0 else 1.0
            tgt = self.ready_target + b * (self.targets - self.ready_target)
            for i, n in enumerate(self.names):
                out[n] = MotorCommand(float(tgt[i]), self.kp[i], self.kd[i])
        p = smoothstep(self.modes.ready_progress(now)) if mode == Mode.READY else 1.0
        for n, j in self.held_default.items():
            q0 = self.q_start.get(n, s.q.get(n, j["default_position"]))
            out[n] = MotorCommand(q0 + p * (j["default_position"] - q0), j["kp"], j["kd"])
        return out
