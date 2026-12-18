# Capabilities showcase: handoff

Branch: `wave4/capabilities-showcase` (from `wave4/parallel-ankle` @ 38339c8). Last updated 2026-12-17.

## Goal

Show visitors what `humanoid_expressive_parallel_ankle` can do on the design page
(`/design?robot=humanoid_expressive_parallel_ankle`): poses, gestures, balance, expressions, tasks. Generate them
in simulation, then export videos and joint-motion data. The site only plays back the finished results; visitors
don't run a simulator.

Decision (from the user): phases A–C (poses, gestures, expressions, simple tasks) run **locally on the Mac** with
MuJoCo 3.4, at no Runpod cost. Runpod is only for walking (phase D, MJX/Brax policy training in
`training/locomotion/`). Before creating any billable Runpod resource, give the user the GPU type and hourly price
and wait for their go. Don't push the site live or open a PR without their review.

## What exists

- `sim/capabilities.py` (new): 13 capabilities defined as keyframes (`capabilities()`):
  arm_range, squat, bow, one_leg, step_in_place, ankle_sway, wave, point, nod_shake, look_around, expressions,
  reach_low, reach_forward.
  - A whole-body stance solver (`Robot.solve`, damped least squares over the floating base and 12 leg joints)
    keeps both soles flat (or one foot lifted), puts the CoM over the support point and applies pelvis drop/lean,
    every 10 ms.
  - Full MuJoCo physics with a free base tracks those targets using the model's position actuators. Face, eye and
    finger joints have no motors in the MJCF, so they are set kinematically (the manifest says so).
  - Health per clip: fell, pelvis tilt deviation, foot slip, peak |torque|/forcerange, tracking error.
    `ok` = no fall, tilt < 8°, slip < 20 mm, torque < 100 %.
  - Export to `portal/public/capabilities/<robot>/`: `<id>.mp4` (H.264 720p), `.webm` (VP9), `.jpg` poster,
    `.motion.json` (joint tracks in spec units at 30 fps, plus pelvis quaternion and height change), and
    `manifest.json` (titles, categories, descriptions, specs, checks).
  - The video scene is restyled to the portal palette (dark studio, parts coloured by layer).
  - Run: `python3 sim/capabilities.py humanoid_expressive_parallel_ankle [--only wave squat] [--no-video] [--out DIR]`
- `sim/play_capabilities.py` (new): watch them live in the MuJoCo window, one after another in real physics
  (same plans; driven from `mujoco.set_mjcb_control` inside the managed viewer, so plain `python3` works on
  macOS). `python3 sim/play_capabilities.py [--only wave squat] [--no-loop] [--list]`. Planning is shared
  through `make_plan` / `plan_targets` / `apply_targets` in `capabilities.py`.
- Physics results: **all 13 pass** (2026-12-17, after the solver and control fixes below). No falls, pelvis within
  5° of the plan, peak torque ≤ 89 % (wrist_roll in look_around), foot slip ≤ 18.4 mm (one_leg, the closest to the
  20 mm limit). Run time about 40 s for all 13 with `--no-video`.
- What was wrong and how it was fixed (all in `sim/capabilities.py`):
  1. **Stance solver** (`Robot.solve`). It aimed the CoM at the ankle (foot body origin), but the middle of the
     sole is 2.5 cm behind it (sole runs x -0.136 to +0.086). It now uses the sole centre (`Robot.sole`, from the
     foot collision meshes). The knees could lock straight (a singularity, then clamping made it diverge); planning
     now keeps knees ≥ 8°. It also has an active set (joints the step would push past a limit are frozen and the
     rest re-solve), a 0.25 rad trust region and a backtracking line search. `last_residual` now covers only the
     hard goals (feet, CoM, pelvis orientation), not the soft pelvis height.
  2. **Foot creep**: the default pyramidal friction cone let standing feet slide ~30 mm in 13 s. The video/test
     model now uses an elliptic cone, impratio 10 and noslip_iterations 3 (set in `Robot._styled`). `sim/build.py` now
     writes the same settings into the legged robots' `scene.xml` (not `<robot>.xml`: training/locomotion loads
     that one into MJX, which has no noslip). Checks rerun for biped, humanoid, humanoid_expressive and this robot:
     all pass; 33 sim tests pass.
  3. **Joint sag** (the real cause of the balance falls): position actuators only push once off target, so a
     stance hip carrying the body sagged a few degrees and the CoM drifted to the edge of the foot. `Balance` adds
     gravity feedforward: for the planned pose, the joint torques that hold it still (weight split between the feet
     on the floor by where the CoM is between them), applied as a target offset of torque / kp. Ankle PID feedback
     was tried first and made things worse (the ankles are very strong levers in double stance), so it was removed.
  4. Balance motions are slower and quasi-static (weight moves over 1.8–2 s, a short hold before a foot lifts);
     step_in_place lifts 6 cm instead of 8.

## Robot facts (from Phase 0)

- MJCF: `sim/humanoid_expressive_parallel_ankle/scene.xml`; 40.8 kg; 26 motors (legs 12, waist, 2×5 arm, neck 2,
  jaw); 76 moving joints. It stands for 5 s and reaches every joint's full range except knees (116° of 135°) and
  inward hip roll (~18°).
- The parallel ankle is modelled as virtual `ankle_pitch` (±40°) / `ankle_roll` (±25°) joints; the crank meshes
  are visual only.
- Conventions: +x forward, z up. shoulder_pitch negative = arm forward/up; left shoulder_roll positive = out
  (right side is mirrored, handled by `arm()`); elbow negative = bend; hip_pitch negative = thigh forward; knee
  positive = bend; ankle_pitch positive = toes down; finger mcp positive = curl.
- Joint range (checked 2026-12-17, now explained by `sim/checks.py`): the knee stops at ~117° only with the
  thigh hanging straight (its ankle motor meets the hip-roll bracket); with hip pitch ≥ 30° forward it reaches
  the full 135°. Inward hip roll stops at ~18° because the foot meets the other foot (feet 2.2 cm apart); the
  leg alone reaches 25°. Walking uses knee ~60–70° and hip roll ~±10°, so **no CAD change is needed**; moving
  the ankle motors down the shank would add shank inertia, which is worse for walking.
- No grasping: the fingers have no motors in the sim, so there are no pick-and-place clips (`reach_low` shows the
  motion only).

## Portal facts

- `portal/src/components/viewer/RobotStage.tsx` takes a `pose` prop (joint → deg/mm) and eases toward it (k=7/s).
  For replay it needs: (1) an immediate, non-eased mode; (2) root rotation about the pelvis from
  `root_quat`/`pivot_mm` (for bows and leans); (3) floor contact from the *posed* bounding box. Today
  `applyExplode` uses the static `baseMinY`, so a squat would float.
- `DesignPage.tsx` reads `?robot=`; the robot registry is `portal/src/data/robots.ts`. Palette:
  `portal/src/lib/palette.ts`.

## Done on 2026-12-17 (second session)

- Rendered the 9 passing clips into `portal/public/capabilities/humanoid_expressive_parallel_ankle/` (7.6 MB of
  video in all). The video scene has no horizon haze, a tighter camera, and a raised-hand wave (shoulder yaw 90).
  `manifest.json` has a `planned` list (capabilities that don't pass yet, plus Walking) that the page shows as
  "In progress".
- `portal/src/components/CapabilitiesPanel.tsx`: a "What it can do" panel on the design page, under the 3D stage.
  It fetches the manifest (hidden when a robot has none) and has category filters with counts, poster cards
  (muted preview on mouse hover, lazy images), a modal player (webm then mp4, Esc to close) with that clip's
  physics checks, and the "In progress" line. Checked in the browser at desktop and 375 px mobile.
- (Earlier, `expressions` was shown with `ok` false because of 22.5 mm slip. After the contact fix it passes with 0.1 mm.)

## Walking (2026-12-18)

The robot walks: run 2 on one RTX 4090 (22 min training, ~$0.40), results in
`training/locomotion/results/2026-12-18-humanoid-parallel-ankle-rtx4090/`. The walk is the 14th capability
(`walk`, category Locomotion): `training/locomotion/export_rollout.py <run>` replays the policy on CPU into an
.npz, then `python3 sim/capabilities.py --walk <npz>` renders it (camera and lights follow the robot) and writes
`walk.motion.json`. Nothing is "in progress" any more. Runpod: nothing left (no pods; the checkpoint volume
`piap2jylub` was deleted 2026-12-18). The final policy, video and results are on the owner's Mac in
`~/Documents/Daedalus-training-results/2026-12-18-humanoid-parallel-ankle-rtx4090/`; the intermediate snapshots
and `ckpt/` went with the volume, so this run can't be resumed (a new run, or fine-tuning from
`policy_latest.params`, doesn't need them).

**Sim-to-sim (2026-12-18):** run 2's walk tripped in the full model (its feet crossed). Run 3 (feet-spacing penalty +
leg-to-leg collision boxes in training) passes 9 of 9 full-model variants, feet never closer than 16.2 cm; the
site's walking clip is now run 3's. Details: `training/locomotion/results/2026-12-18-humanoid-parallel-ankle-rtx4090-run3/`.
Runpod: nothing left (pods and volumes deleted).

## Next steps

1. (Done: the solver and balance fixes; all 13 pass.)
2. When a fixed capability passes, render it with `--only <id>`. It moves from "In progress" into the grid by
   itself.
3. (Done: the Capabilities panel and its key-specs strip. Live at https://mkchoithani.github.io/Daedalus/design?robot=humanoid_expressive_parallel_ankle;
   publishing = merge into `feat/portal-ui` and push, the Pages workflow deploys.) Deep links now get a 200:
   `portal/scripts/pages-postbuild.mjs` writes one `<route>.html` per page.
4. (Done: "Replay in 3D".) `RobotStage` takes a `replay` prop ({motion, clock}): it plays `<id>.motion.json` frame
   by frame (joints interpolated, no easing), turns the whole body about the pelvis from `root_quat` (bows, leans)
   and keeps the posed robot on the floor from its actual box (squats, lifted feet). The controls
   (`ReplayBar` in `CapabilitiesPanel.tsx`) pick the motion, play/pause, scrub and change speed (1x/0.5x/0.25x).
   Entry points: the "Motion" toggle in the stage toolbar and "Replay in 3D" in each clip's player.
5. Verify with `cd portal && npm run dev` in the browser at desktop and mobile widths, and take screenshots.
6. A README section on how to add a capability. Then commit, push and show the user. Phase D (walking on Runpod)
   comes only after the user approves the cost.
