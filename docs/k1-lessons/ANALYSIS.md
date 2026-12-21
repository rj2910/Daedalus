# K1 lessons for Daedalus: analysis

Written 2026-12-21 on branch `claude/k1-lessons-b42b10`, cut from `wave5/dynamic-legs` @ 39aee08.

## Sources

From `mkchoithani/pantheon` (read 2026-12-21, treated as reference data):

- `plans/k1-lessons-for-daedalus.md`: ten sections of lessons (§1–§10 below).
- `comparisons/k1-vs-humanoid-streamlined.md`: K1 vs `humanoid_streamlined`.
- `comparisons/k1-capabilities-and-specs.md`: what the K1 can do, its specs and materials.

From Daedalus: `spec/`, `actuators/`, `cad/`, `sim/`, `training/locomotion/`, `engine/`, `docs/`, `handoff/`,
`corrections/`, `README.md`, and the untracked `STREAMLINED_HUMANOID_PLAN.md` in the main checkout (read only).

## A correction first

The pantheon comparison says Daedalus has "planned steps corrected by balance feedback; nothing learned yet". That is
true of the `humanoid_streamlined` clips it looked at (`sim/capabilities.py`, scripted keyframes). It is **not true of this
branch**: `training/locomotion/` already trains RL velocity policies in MJX + Brax PPO, and
`humanoid_dynamic` has trained walk (0.96 m/s), run (1.53 m/s), jump and drop policies, all passing a sim-to-sim check
in the full robot model (`training/locomotion/results/2026-12-18-humanoid-dynamic-rtx4090-demand/README.md`). The
parallel-ankle humanoid's walking policy passes 9 of 9 sim-to-sim variants
(`results/2026-12-18-humanoid-parallel-ankle-rtx4090-run3/README.md`).

So most of K1 lesson §1 is already done. **The real gaps are everything after training:** there is no exported policy
format, no policy contract, no on-robot runtime, no mode machine or failsafes, no gantry scene and no cross-file
consistency check. These are what stands between a trained policy and a first power-on, and they cost no GPU time.

## Lesson by lesson

Priority: **P1** do now on this branch (local, no cost); **P2** needs a GPU run or a user decision; **P3** hardware stage
or later. Effort: S < half a day, M ≈ 1–2 days, L > 3 days. Risk is the chance of breaking existing work or of the change
being wrong.

### §1 Learned locomotion

| K1 lesson | Daedalus today | Gap | Proposed change | P / effort / risk |
|---|---|---|---|---|
| RL velocity policy, joint position targets | Done: `training/locomotion/env.py` (`Joystick`), offsets from the default pose × `action_scale`, PD at 200 Hz, policy at 50 Hz | none | — | — |
| K1 command ranges (−0.8…1.5, ±0.5, ±1.8) | `TaskConfig` default vx −0.5…1.0, vy ±0.4, wz ±1.0 (`env.py:57–59`); `humanoid_dynamic` walk −0.5…1.2, run 0…1.8 | narrower omnidirectional range, especially turning | Add an `omni` skill with K1's ranges to `humanoid_dynamic.toml` once runtime work is done; measure the top speed | P2 / S / low |
| 5-step observation history, filled with the first frame at start | None: the actor sees one frame (`env.py:400–430`) | no history; the policy has to infer velocity from one frame plus the gait clock | Opt-in `obs_history` in `[task]`; default 1 keeps today's policies byte-identical | **P1** / M / low (opt-in) |
| No base position or linear velocity in the actor | Done: actor sees gyro, gravity, command, joints, last action, gait clock | none. The drop skill's `sees_height` breaks this on purpose; the real robot will need a foot-height estimate | Record `sees_height` as a sensor requirement in the contract | P1 (with §2) / S / low |
| Asymmetric critic | Done: `privileged_state` adds linear velocity, height, contacts, foot heights, motor strengths | none | — | — |
| Domain randomisation incl. joint friction/damping | Done and wider than K1: friction, mass, payload, motor strength, pushes, latency, joint friction, armature, obs noise (`training/locomotion/README.md`); the MJCF has armature and damping (`sim/build.py:71–75, 298–304`), unlike K1's zeros | latency only 0–20 ms; the CAN plan expects 1–3 ms state age plus jitter (plan v2 §12) | Fine-grained latency randomisation at the physics rate | P2 / M / low |
| Rough terrain and stairs | Flat floor only | same as K1 | Heightfield terrain curriculum; this is where Daedalus can beat K1 | P2 / L / medium (needs GPU) |

### §2 Sim-to-real contract shipped with every policy

| K1 lesson | Daedalus today | Gap | Proposed change | P / effort / risk |
|---|---|---|---|---|
| `policy.onnx` + `sim2real.yaml` | Brax `.params` pickles and `run.json` only (`train.py:139–157`) | **no deployable policy file and no contract**; the observation layout lives only in `env.py` code | `training/locomotion/export_policy.py`: run folder → `policy.onnx` + `policy_contract.json` (joint names in policy order, step and physics dt, default pose, kp/kd/effort/velocity per joint, action scale, observation layout with scales, history length, normaliser folded into the graph) | **P1** / M / low (new file) |
| Match joints by name | Policy joints selected by regex (`policy_joints`) and listed in `run.json` | no runtime yet | The contract lists names; the runtime maps by name | **P1** / S / low |
| Check the contract against the ONNX at load | — | — | `deploy/contract.py`: load, check sizes, dtype, names, finite values, limits | **P1** / S / low |
| Beat K1: full precision, real position limits | — | — | Store float64 values as written; add per-joint position limits from the MJCF | **P1** / S / low |

### §3 Actuator modelling and gains

| K1 lesson | Daedalus today | Gap | Proposed change | P / effort / risk |
|---|---|---|---|---|
| Gains from reflected inertia: kp = I·ω², kd = 2ζ·I·ω (K1: 10 Hz, ζ = 2) | Hand-tuned per joint group in each robot TOML (e.g. knee kp 800, kd 12) | no principled link between armature and gains | `training/locomotion/gains.py`: report K1-style gains from the model's armature next to today's gains. Report only; switching gains needs retraining and a user decision | **P1** / S / low |
| Catalog as single source of truth | Catalog has torque, speed, torque-speed lines; `rotor_inertia_kgm2` only on the X12-320; `sim/build.py` estimates the rest from mass and diameter; training TOMLs repeat effort and velocity by hand | effort/velocity duplicated between catalog, MJCF and TOML; rotor inertia missing for X8-120 / X10-200 | The consistency check (§10) flags drift now; ask MyActuator for rotor inertias (already in the plan's question list) | P1 (check) / P3 (data) |
| Affine actuator with bias = −kp·q − kd·q̇ | Training uses torque actuators with PD computed in JAX (`env.py` step); `sim/build.py` writes position actuators | equivalent in effect; sim and training differ in where PD runs | Keep; document in the contract that PD runs at the physics rate | — |
| PD inside the motor at kHz (MIT mode) | Plan v2 §12: CAN motion mode 0x400+ID recorded on X8-120, X10-200, X12-320; bench-confirm in phase 8 | not confirmed on hardware | Phase 8 bench test | P3 / M / medium |

### §4 On-robot runtime

| K1 lesson | Daedalus today | Gap | Proposed change | P / effort / risk |
|---|---|---|---|---|
| Fixed tick order: sense → decide → act → command | No runtime | everything | `deploy/runtime.py`: a reference runtime, hardware-agnostic, driven by a MuJoCo backend first | **P1** / M / low (new folder) |
| Policy 50 Hz, commands 1 kHz, hold last target, 0.1 s blend | Training: policy 50 Hz, PD 200 Hz | no runtime | In the reference runtime | **P1** / S |
| Time the policy from the clock, keep the remainder | — | — | In the reference runtime (`PolicyClock`) | **P1** / S |
| Lock-free hand-off to the real-time thread | — | — | Real-time thread design belongs with the hardware runtime (C++/Rust or ROS 2); note only | P3 |
| Validate every sensor message (finite, quaternion norm 0.9–1.1, all joints) | — | — | `deploy/safety.py` (`validate_sensors`) | **P1** / S |
| Roll back history when an action is rejected | — | — | `ObsHistory.reject_latest()` | **P1** / S |
| Each policy drives a subset of joints | Training: `policy_joints` regex; others held at default | runtime needs joint-subset ownership | The contract lists the joints each policy owns; runtime holds the rest | **P1** / S |

### §5 Safety

| K1 lesson | Daedalus today | Gap | Proposed change | P / effort / risk |
|---|---|---|---|---|
| Mode machine with latching failsafes: Damping → ReadyPose (3 s) → Walk/Mimic; faults latch into damping (kp 0, kd 3) | Plan v2 §13 lists physical test safety (harness, e-stop, ramped limits); no software mode machine | **no software safety layer** | `deploy/safety.py`: `ModeMachine` with latching faults; reset only by an explicit operator action from Damping | **P1** / M / low |
| Triggers: stale IMU/joints, lost remote, missed heartbeat, publish failure, action limits, tilt | Training terminates at 60° tilt and a pelvis height (`env.py:298`) | no runtime triggers | All six in `SafetyConfig`, with tighter numbers than K1 (below) | **P1** / S |
| Angle-dependent torque ceiling for linkage joints | Training: `motors.py` limits the RSU ankle in motor space via the linkage Jacobian; `engine/ankle/rsu.py` has `motor_torques` | not in a runtime | `AnkleTorqueGuard` in `deploy/safety.py`: map the virtual ankle torque to the two crank motors with `rsu.Ankle`, scale down if either exceeds its limit | **P1** / S / low |
| Check torso tilt against a motion's first frame before starting it | — | — | `entry_check()` in the mode machine | **P1** / S |
| Beat K1: timeouts < 0.5 s, fall angle ≪ 115°, joint-command staleness timeout, motor-side watchdog | — | — | Defaults: sensor staleness 50 ms, heartbeat 0.2 s, fall angle 45°, command staleness 50 ms (runtime); motor-side watchdog is a firmware setting to confirm with MyActuator | **P1** (software) / P3 (firmware) |
| Stop path in its own small process with a 300 ms lease | — | — | `HeartbeatLease` class usable from a separate process; process split comes with the hardware runtime | P1 (class) / P3 (process) |

### §6 Bring-up workflow

| K1 lesson | Daedalus today | Gap | Proposed change | P / effort / risk |
|---|---|---|---|---|
| Gantry scene in sim (weld at 0.9 m, release/attach) | `sim/<id>/scene.xml` floor only | no hanging scene | `sim/gantry.py`: writes `sim/<id>/scene_gantry.xml` (weld equality on the root body, toggled at run time); test that the robot hangs and that release drops it | **P1** / S / low (new file per robot, existing files untouched) |
| Start torque-off, sync to current pose, then enable | — | — | ReadyPose in the mode machine starts from the measured pose, never from a fixed one | **P1** / S |
| Mock-hardware and MuJoCo twin launches | `sim2sim.py` runs policies in plain MuJoCo | no shared runtime between sim and hardware | `deploy/` backends: `MujocoBackend` now, hardware backend later, same runtime | **P1** / S |

### §7 Skills beyond walking

| K1 lesson | Daedalus today | Gap | Proposed change | P / effort / risk |
|---|---|---|---|---|
| Motion imitation (BeyondMimic) | Scripted keyframe capabilities (`sim/capabilities.py`); "video → task" is a pipeline stage for arms | no imitation training | New skill kind in `skills.py` (anchor-aligned tracking reward, failure-weighted start sampling) | P2 / L / medium |
| Get-up policy and fall recovery | None (crash tests in `sim/capabilities.py` only check falling) | same as K1 | New `getup` skill kind | P2 / L / medium |
| Walk + upper-body skill together | Training freezes or holds non-policy joints | needs joint-subset ownership | Runtime support (§4) first, then training | P2 / M |

### §8 Hardware and design choices

| K1 lesson | Daedalus today | Gap | Proposed change | P / effort / risk |
|---|---|---|---|---|
| 48 V for everything | Plan v2 §11: provisional 12S pack, sized at cut-off; `humanoid_expressive` arms still have a 24 V X4-36-L shoulder (catalog `voltage_v`) | mixed voltages on some robots | Consistency check flags 24 V actuators on a 48 V robot (report only) | P1 (check) / P3 |
| 6 Mbaud bus, 1 kHz sync-read | One 1 Mbit/s CAN bus per leg, ~300–500 Hz per motor (plan v2 §12) | 2–3× lower loop rate; fine only if PD runs in the motor | Phase 8: benchmark; EtherCAT on the X12-320 `-E` variant is the fallback | P3 / M |
| Actuators as structure, metal at loaded brackets, printed covers | Wave 5: printed PA12-CF structure (plan v2 §10); `STREAMLINED_HUMANOID_PLAN.md` proposes 6061/7075 + printed covers | K1 is 35 kg at 1.36 m vs `humanoid_dynamic` 46.9 kg at 1.365 m | User decision, tied to the streamlined plan; not changed here | P3 / L / high |
| Jetson-class compute, TensorRT | Not in the spec schema | spec has no sensors, compute or power section | Optional `electronics` block in the spec schema (IMU, compute, battery, buses) | P2 / S / low |

### §9 Data and teleop pipeline

LeRobot format, raw timestamped streams, action chunking, separate model and motor processes. Daedalus's arm pipeline
already names LeRobot (README). Nothing to do for the humanoid until there is a runtime; the reference runtime's split
between policy and safety owner (§4, §5) is the first step. **P3.**

### §10 Packaging and checks

| K1 lesson | Daedalus today | Gap | Proposed change | P / effort / risk |
|---|---|---|---|---|
| Cross-file consistency check | `sim/checks.py` checks the model alone; `corrections/` checks a spec; `spec/validate.py` checks schemas | **nothing compares spec ↔ MJCF ↔ training TOML ↔ catalog** | `tools/consistency.py`: joint names, ranges, efforts, speeds, armature vs catalog, placeholder values; JSON report | **P1** / M / low (read-only tool) |
| One joint table, description + bringup + config | Spec is the joint table; MJCF/URDF generated from it; TOML written by hand | TOML duplicates effort/velocity | Later: generate `[[pd]]` effort/velocity from the spec + catalog | P2 / M |
| `spec/` as a versioned package that generates portal TS types | Portal has hand-written types | drift risk | Generate types from the JSON schema | P2 / M |

## Prioritised implementation plan

Do now on this branch (all additive, opt-in or new files; no existing robot's files or behaviour change; no GPU):

1. **Cross-file consistency check** (`tools/consistency.py`, §10). Cheapest way to find real mismatches before anything
   else builds on the files.
2. **Policy export and contract** (`training/locomotion/export_policy.py`, `deploy/contract.py`, §2). ONNX with the
   normaliser folded in; a JSON contract at full precision with position limits; checked against Brax inference on a
   smoke run.
3. **Opt-in observation history** (`obs_history` in `[task]`, §1). Default 1: today's smoke policy must stay
   byte-identical.
4. **Gains report** (`training/locomotion/gains.py`, §3). Report only.
5. **Reference runtime and safety layer** (`deploy/`, §4–§6): mode machine with latching failsafes, sensor
   validation, staleness and heartbeat timeouts, fall angle, ankle torque guard in motor space, motion entry check,
   clock-based policy timing, history rollback, 0.1 s blend; a MuJoCo backend that runs an exported policy end to end.
6. **Gantry scene** (`sim/gantry.py`, §6) for `humanoid_dynamic`, with a hang/release test.

Needs the user (GPU cost or a design decision), in this order:

7. Retrain `humanoid_dynamic` walk with `obs_history = 5` and K1's omnidirectional ranges; export it; run it through
   the reference runtime in MuJoCo. About one 200M-step run (~30 min, ~$0.50 on an RTX 4090 at $0.89/h).
8. Terrain curriculum (heightfield, stairs). 9. Get-up skill. 10. Motion imitation skill.
11. Decide whether training gains should come from armature (§3; the gains report is in `RESULTS.md`), which means retraining.
12. Hardware: bench-test the CAN motion mode, its loop rate and a motor-side watchdog (phase 8); metal brackets per
    the streamlined plan.

Results of the P1 work are in `docs/k1-lessons/RESULTS.md`.
