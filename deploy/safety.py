"""Safety layer for the reference runtime (K1 lesson 5): mode machine with latching failsafes, sensor validation,
timeouts, a heartbeat lease, a fall-angle check, a motion entry check and a torque guard for the parallel ankle.

Modes, as on the K1 (ai_sapiens mode_controller), with tighter numbers:

    DAMPING --request_ready--> READY (blend from the measured pose to the policy's default over ready_s)
    READY   --request_policy--> POLICY (only once the blend is done and the entry check passes)
    any     --fault--> DAMPING, latched: kp = 0, kd = damping_kd; only clear_faults() in DAMPING unlatches

Faults: invalid or stale IMU / joint data, missed operator heartbeat, a command that could not be sent, a policy action
that is not finite or out of range, tilt past fall_tilt_deg. The K1 uses 0.5 s timeouts and a 115 deg fall angle and
holds the last command forever; the defaults here are 50 ms, 45 deg and a 50 ms command staleness limit (the motor
side must hold to that too: MyActuator's CAN communication timeout is to be confirmed in phase 8).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

import numpy as np


class Mode(str, Enum):
    DAMPING = "damping"
    READY = "ready"
    POLICY = "policy"


@dataclass
class SafetyConfig:
    sensor_timeout_s: float = 0.05     # K1: 0.5
    heartbeat_timeout_s: float = 0.2   # operator / remote lease
    command_timeout_s: float = 0.05    # motors drop to damping if no fresh command (K1: holds forever)
    fall_tilt_deg: float = 45.0        # K1: 115
    entry_tilt_tol_deg: float = 10.0   # before starting a policy, torso tilt vs the motion's first frame
    ready_s: float = 3.0               # DAMPING -> READY blend
    policy_blend_s: float = 0.1        # READY -> POLICY blend of targets
    damping_kd: float = 3.0            # N m s / rad in DAMPING (kp = 0)
    quat_norm_range: tuple = (0.9, 1.1)
    max_action_abs: float = 1.0 + 1e-6


@dataclass
class SensorFrame:
    """One reading. Times in seconds on the runtime's monotonic clock."""
    t_imu: float
    quat_wxyz: np.ndarray
    gyro: np.ndarray                   # rad/s, root/IMU frame
    t_joints: float
    q: dict[str, float]
    qd: dict[str, float]


def validate_sensors(s: SensorFrame, joint_names: list[str], now: float, cfg: SafetyConfig) -> list[str]:
    """Every problem with this reading (empty list: usable). Normalises the quaternion in place when it passes."""
    faults = []
    q = np.asarray(s.quat_wxyz, float)
    if q.shape != (4,) or not np.all(np.isfinite(q)):
        faults.append("imu: quaternion missing or not finite")
    else:
        nrm = float(np.linalg.norm(q))
        if not cfg.quat_norm_range[0] <= nrm <= cfg.quat_norm_range[1]:
            faults.append(f"imu: quaternion norm {nrm:.3f} outside {cfg.quat_norm_range}")
        else:
            s.quat_wxyz = q / nrm
    g = np.asarray(s.gyro, float)
    if g.shape != (3,) or not np.all(np.isfinite(g)):
        faults.append("imu: gyro missing or not finite")
    if now - s.t_imu > cfg.sensor_timeout_s:
        faults.append(f"imu: stale by {1000 * (now - s.t_imu):.0f} ms")
    if now - s.t_joints > cfg.sensor_timeout_s:
        faults.append(f"joints: stale by {1000 * (now - s.t_joints):.0f} ms")
    missing = [n for n in joint_names if n not in s.q or n not in s.qd]
    if missing:
        faults.append(f"joints: no reading for {missing[:4]}{'...' if len(missing) > 4 else ''}")
    bad = [n for n in joint_names if n in s.q and n in s.qd and not (math.isfinite(s.q[n]) and math.isfinite(s.qd[n]))]
    if bad:
        faults.append(f"joints: not finite: {bad[:4]}")
    return faults


def projected_gravity(quat_wxyz) -> np.ndarray:
    """Gravity direction in the body frame (env.Joystick._gravity): R^T [0, 0, -1]."""
    w, x, y, z = quat_wxyz
    # third row of R, negated
    return -np.array([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)])


def tilt_deg(quat_wxyz) -> float:
    g = projected_gravity(quat_wxyz)
    return math.degrees(math.acos(float(np.clip(-g[2], -1.0, 1.0))))


class HeartbeatLease:
    """The operator (remote, API, VR) must renew within `timeout_s`. Usable from a separate stop process."""

    def __init__(self, timeout_s: float):
        self.timeout_s, self.last = timeout_s, None

    def renew(self, now: float):
        self.last = now

    def expired(self, now: float) -> bool:
        return self.last is None or now - self.last > self.timeout_s


def entry_check(quat_wxyz, first_frame_gravity, tol_deg: float) -> str | None:
    """None if the torso's tilt matches the motion's first frame within tol_deg, else the reason (K1's
    policy_entry_validator)."""
    g, g0 = projected_gravity(quat_wxyz), np.asarray(first_frame_gravity, float)
    ang = math.degrees(math.acos(float(np.clip(np.dot(g, g0) / (np.linalg.norm(g) * np.linalg.norm(g0)), -1, 1))))
    return None if ang <= tol_deg else f"torso tilt is {ang:.1f} deg from the motion's first frame (limit {tol_deg})"


@dataclass
class ModeMachine:
    cfg: SafetyConfig = field(default_factory=SafetyConfig)
    mode: Mode = Mode.DAMPING
    latched: list[str] = field(default_factory=list)
    t_mode: float = 0.0
    log: list[tuple] = field(default_factory=list)

    def _go(self, mode: Mode, now: float, why: str):
        self.log.append((now, self.mode.value, mode.value, why))
        self.mode, self.t_mode = mode, now

    def fault(self, reasons: list[str], now: float):
        if not reasons:
            return
        new = [r for r in reasons if r not in self.latched]
        self.latched += new
        if self.mode != Mode.DAMPING or new:
            self._go(Mode.DAMPING, now, "fault: " + "; ".join(reasons))

    def clear_faults(self, now: float) -> bool:
        """Operator action. Only in DAMPING, so a fault never clears itself while the motors are stiff."""
        if self.mode != Mode.DAMPING:
            return False
        self.latched = []
        self.log.append((now, "damping", "damping", "faults cleared"))
        return True

    def request_ready(self, now: float) -> bool:
        if self.mode == Mode.DAMPING and not self.latched:
            self._go(Mode.READY, now, "ready requested")
            return True
        return False

    def ready_progress(self, now: float) -> float:
        if self.mode != Mode.READY:
            return 0.0
        return 1.0 if self.cfg.ready_s <= 0 else min(1.0, (now - self.t_mode) / self.cfg.ready_s)

    def request_policy(self, now: float, entry_problem: str | None = None) -> bool:
        if self.mode != Mode.READY or self.latched or self.ready_progress(now) < 1.0:
            return False
        if entry_problem:
            self.log.append((now, "ready", "ready", "policy refused: " + entry_problem))
            return False
        self._go(Mode.POLICY, now, "policy started")
        return True

    def request_damping(self, now: float):
        if self.mode != Mode.DAMPING:
            self._go(Mode.DAMPING, now, "damping requested")


def motor_line(actuator: dict) -> list[list[float]]:
    """[[rpm, N m], ...]: a catalog actuator's torque-speed line at its rated voltage, as training/locomotion/motors.py
    draws it: its published `torque_speed`, else straight lines through (0, peak), the rated point and (no-load, 0);
    without a published no-load speed, 1.25 x rated speed."""
    ts = actuator.get("torque_speed")
    if ts:
        return [list(map(float, p)) for p in ts["points_rpm_nm"]]
    rated = actuator["rated_speed_rpm"]
    return [[0.0, actuator["peak_torque_nm"]], [rated, actuator.get("rated_torque_nm") or actuator["peak_torque_nm"]],
            [actuator.get("no_load_speed_rpm") or 1.25 * rated, 0.0]]


class AnkleTorqueGuard:
    """Caps the torque asked of a parallel (RSU) ankle where it is felt: at its two crank motors. The capacity of the
    virtual roll/pitch joints changes with the ankle angle, so a fixed joint-space limit is either unsafe or wasteful.
    Plan in joint space, enforce in motor space (K1's torque_guard, for a linkage).

    With motor_lines (one torque-speed line per crank motor, motor_line()) and the joint speeds, the cap is also
    speed-aware: a motor driving in the direction it turns gets only what its line gives at its own speed (the busier
    crank reaches its limit first, at a speed that depends on the ankle angle); braking keeps the peak. This is the
    same law training uses with motor_limits, so the joint is not held to one worst-case joint speed everywhere
    (humanoid_streamlined's ankle: the busier crank turns up to 1.49x faster toes-down at the edge of the range than at
    neutral). The same class guards any RSU linkage, e.g. a parallel waist."""

    def __init__(self, transmission: dict, motor_peak_nm: list[float], motor_lines: list[list[list[float]]] | None = None,
                 voltage_scale: float = 1.0):
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine" / "ankle"))
        import rsu
        self.ankle = rsu.from_transmission(transmission)
        self.roll, self.pitch = transmission["joints"]["roll"], transmission["joints"]["pitch"]
        self.limit = [float(x) for x in motor_peak_nm]
        rpm = 2 * math.pi / 60
        self.lines = None if motor_lines is None else [
            ([p[0] * rpm * voltage_scale for p in ln], [p[1] for p in ln]) for ln in motor_lines]
        self.speed_limited = False  # the last apply() was cut by a motor's speed, not only its peak

    def motor_speeds(self, roll: float, pitch: float, droll: float, dpitch: float) -> list[float]:
        """Crank motor speeds (rad/s) for these joint speeds: alpha_dot = J q_dot."""
        J = self.ankle.jacobian(roll, pitch)
        return [J[i][0] * droll + J[i][1] * dpitch for i in range(2)]

    def overspeed(self, roll: float, pitch: float, droll: float, dpitch: float) -> float:
        """The busier motor's speed as a fraction of its no-load speed (> 1: driven faster than it can drive itself,
        e.g. back-driven by an impact). 0 without motor lines."""
        if self.lines is None:
            return 0.0
        w = self.motor_speeds(roll, pitch, droll, dpitch)
        return max(abs(w[i]) / self.lines[i][0][-1] for i in range(2))

    def _available(self, i: int, w: float) -> float:
        v, t = self.lines[i]
        x = abs(w)
        if x >= v[-1]:
            return 0.0
        for k in range(len(v) - 1):
            if x <= v[k + 1]:
                return t[k] + (t[k + 1] - t[k]) * (x - v[k]) / (v[k + 1] - v[k])
        return 0.0

    def apply(self, roll: float, pitch: float, tau_roll: float, tau_pitch: float,
              droll: float | None = None, dpitch: float | None = None):
        """(tau_roll, tau_pitch, motor torques, scale): both joint torques scaled by the same factor so that neither
        motor exceeds its limit; scale is 1 when nothing was cut. Pass the joint speeds to make the limit speed-aware."""
        tm = self.ankle.motor_torques(roll, pitch, tau_roll, tau_pitch)
        lim = list(self.limit)
        if self.lines is not None and droll is not None and dpitch is not None:
            w = self.motor_speeds(roll, pitch, droll, dpitch)
            for i in range(2):
                if tm[i] * w[i] > 0:  # driving: the line at this speed; braking keeps the peak
                    lim[i] = min(lim[i], self._available(i, w[i]))
        s = min([1.0] + [lim[i] / abs(tm[i]) for i in range(2) if abs(tm[i]) > 1e-12])
        peak_only = min([1.0] + [self.limit[i] / abs(tm[i]) for i in range(2) if abs(tm[i]) > 1e-12])
        self.speed_limited = s < peak_only - 1e-12
        return tau_roll * s, tau_pitch * s, [t * s for t in tm], s
