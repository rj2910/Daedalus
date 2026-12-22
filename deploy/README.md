# Deploy

What happens to a trained policy after training: a file format, a contract, and a reference runtime with its safety
layer. Lessons from the ROBOTIS K1 (`docs/k1-lessons/ANALYSIS.md`, sections 2, 4, 5 and 6). Nothing here talks to
hardware yet; a MuJoCo backend stands in for the motors.

```bash
# 1. export a run (from training/locomotion/)
uv run export_policy.py runs/<run>                  # -> runs/<run>/export/policy.onnx + policy_contract.json
# 2. check the export does what the trained policy does (same robot, same start, step for step)
uv run deploy_parity.py runs/<run>
# 3. run it through the runtime in MuJoCo: DAMPING -> READY (3 s) -> POLICY (from the repo root)
uv run --python 3.12 --with mujoco==4.1.0 --with numpy --with onnxruntime python -m deploy.run_mujoco runs/<run>/export
# tests
uv run --python 3.12 --with pytest --with mujoco==4.1.0 --with numpy --with onnxruntime python -m pytest deploy/tests -q
```

| File | What it does |
|---|---|
| `contract.py` | Loads `policy.onnx` + `policy_contract.json` and checks them against each other: sizes, names, finite numbers, default pose inside the position limits, the ONNX file's hash and its input/output. Joints are matched by name (`index_in`), never by position |
| `runtime.py` | `Runtime.tick(now, sensors, command)`: sense → decide → act → command, every tick. The policy runs every `policy_dt` of measured time (`PolicyClock` keeps the remainder and drops a backlog), targets are held in between and blended over 0.1 s when a policy starts. `ObsHistory` fills with the first frame and rolls back a rejected step. Output is one MIT-style `MotorCommand(q, kp, kd, tau_ff)` per joint, for a motor that runs its own PD. The operator's velocity command is clipped to the contract's trained ranges (`velocity_command.ranges`) and a non-finite value becomes 0, counted in `stats["commands_clipped"]`: past its trained top speed a policy slows down or stumbles |
| `safety.py` | `ModeMachine` (DAMPING → READY → POLICY; any fault latches DAMPING with kp 0, kd 3 until an operator clears it in DAMPING), `validate_sensors` (finite, quaternion norm 0.9–1.1, every joint present, staleness), `HeartbeatLease`, fall angle, `entry_check` (torso tilt vs a motion's first frame), `AnkleTorqueGuard` (caps a parallel ankle's torque at its two crank motors, through `engine/ankle/rsu.py`; given the joint speeds and each motor's torque-speed line it is speed-aware: a driving crank gets what its line gives at its own speed, so the ankle runs at the speed its angle allows, about 12 rad/s near neutral, rather than one worst case of 4.85 rad/s everywhere) |
| `mujoco_backend.py` | The motors in simulation: per-joint PD on the last command at the physics rate, torque and speed limits as in training, the ankle guard (speed-aware: it replaces the flat joint limits on the ankle joints; with a `--real-motors` policy, training's own motor law instead), and a watchdog that drops a joint to damping if its command is older than 50 ms |
| `run_mujoco.py` | Power-on to walking in MuJoCo with every check live; prints the mode transitions, inferences, guard cuts (and how many of them were set by a crank motor's speed), the fastest crank speed as a fraction of its no-load speed, and watchdog trips |
| `tests/` | 23 tests on a smoke-trained `humanoid_dynamic` export (it stands, it does not walk) |

## Defaults, and how they compare with the K1

| | K1 (ai_sapiens) | here (`SafetyConfig`) |
|---|---|---|
| Sensor staleness | 0.5 s | 50 ms |
| Operator heartbeat | 0.2 s | 0.2 s |
| Fall angle | 115° | 45° (training ends an episode at 60°) |
| Joint command staleness | none (holds the last command) | 50 ms in the backend; the real motors need the same (MyActuator CAN timeout, to confirm in phase 8) |
| Position limits in the contract | none | every joint, from the MJCF |
| Contract precision | 3 significant digits in places | float64 as trained |

## Not done yet

- A hardware backend (CAN, one bus per leg, MyActuator motion mode) and a real-time runtime in C++/Rust or ROS 2 that
  reproduces `Runtime.tick` tick for tick, with lock-free hand-off from the ROS executor.
- The stop path as its own small process holding the heartbeat lease.
- Policies that share the robot (walking legs plus an arm skill): the contract lists the joints each policy owns, the
  runtime runs one policy at a time.
