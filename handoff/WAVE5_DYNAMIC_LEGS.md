# Hand-off: wave 5, dynamic legs (`humanoid_dynamic`)

Snapshot 2026-12-19, after the phase 5 checks (jump and drop to be retrained). Any Claude account can continue from these files.

## Where the work is right now (read this first)
| What | Where |
|---|---|
| Phases 0 and 1 (commit daaffd2) | on `origin` and on the fork, branch `wave5/dynamic-legs` |
| Phase 3, CAD v0.1 | done, on the fork |
| Phase 4 training code | applied in `training/locomotion/`, in the commit that contains this line |
| Merge of `feat/portal-ui` (8717627) | done; G0 with `--base 8717627` and the sim tests pass after it |

`look_around` is fixed: the arms are 8 deg out for `humanoid_dynamic` only (`ARMS_OUT` in `sim/capabilities.py`, the user's choice);
all 13 capabilities, the stand test and the 38 sim tests pass. The parallel-ankle robot also failed this move when run here at
4 deg, although `handoff/CAPABILITIES.md` records a pass at 89 %; cause not investigated, robot not changed.

The pull request is not open: the first Mac's GitHub token may not create one in mkchoithani/Daedalus. Open it in the browser:
https://github.com/mkchoithani/Daedalus/compare/feat/portal-ui...rj2910:Daedalus:wave5/dynamic-legs?expand=1

Never `git add -A` in the first Mac's folder: `STREAMLINED_HUMANOID_PLAN.md`, `comparison.png`, `concept*.png`, the nested
`Daedalus/` folder and the branch `wave6/streamlined-humanoid` are separate from this work and stay out.

**What the user has already approved:** pushing phase 3 to the fork; a pull request from
`rj2910:wave5/dynamic-legs` into `mkchoithani/Daedalus` `feat/portal-ui`; merging `feat/portal-ui` (8717627) into this branch;
starting phase 4; Runpod GPU runs for phase 4 (post the price and expected total before starting a pod). Commits for
phase 4: ask first.

## GPU training: all four skills run (2026-12-18)
Results and the motor table: `training/locomotion/results/2026-12-18-humanoid-dynamic-rtx4090-demand/README.md`.
- **Walk and run worked**, also in the full robot model; the jump falls just short of its pass height (see below). The first drop run landed at 23x body
  weight; the second, with fixed rewards, at 3.5-3.7x averaged over 20 ms (5.2x peak). Use its 96.5M-step policy
  (`runs/wave5-phase4-drop2/best/`), not the last one. It passes in both models.
- **Finding for phase 5:** the ankle motors (X8-120), mainly motor a, are the limit: 118 % of peak torque in the run, 226 % in the jump.
  The knee reaches 109 % in the jump. Everything else has room. The motors were relaxed, so retraining at real limits may avoid these peaks.
- The pod was deleted on 2026-12-18 with the user's OK; nothing is left on Runpod. The runs cost $2.29, the second
  drop run about $0.40 (its pod is deleted too).
- Policies, traces and videos are only on the first Mac, in `training/locomotion/runs/wave5-phase4/` and `wave5-phase4-drop2/` (git-ignored). Copy them to
  continue on another machine; they can't be fetched from GitHub.
- **Decided 2026-12-18:** the drop's pass limit is 5x body weight averaged over 20 ms (`DROP_LIMIT_BW` in `demand.py`).
- The copy loop to the Mac stopped at 18:17 EST, before the drop ended; cause not looked into.

- **Real motor limits** (`motors.py`, `train.py --real-motors`): walk, run and drop work on them without retraining, also with motors at 90 %.
- **Jump, retrained on the real limits (2026-12-18, pod deleted, about $0.60):** stays up, rises 0.20 m when asked for 0.25 (pass: 0.225 m);
  asked for 0.30 it passes in both models (0.238 / 0.227 m), but not with motors at 90 %. The first, relaxed jump was no better (0.21 / 0.20 m):
  its reported 0.278 m was a measuring error in `demand.py`, now fixed. So the motors are not the main reason for the shortfall.
- Local files: `training/locomotion/runs/wave5-phase4-jump2/` on the first Mac (git-ignored).
- **Decided 2026-12-19:** keep the X8-120 ankles (plan decision 13). Before buying, ask MyActuator for their torque-speed curve: ours is assumed.

## Phase 5: dynamic sizing, checks done (2026-12-19)
Results: `training/locomotion/results/2026-12-19-humanoid-dynamic-phase5-sizing/README.md`. At 40 V, 15 % torque margin and the real 46.9 kg:
- **Walk and run pass** on every motor. **The drop works**, but in one of the two models the robot ends with twisted feet and the hip yaw motors push against each
  other at 84 % of rated (limit 75 %).
- **The jump fails**: 0.18 m (needs 0.225), and it falls in the full model. With a full battery (48 V, no margin) it passes when asked for 0.35 m.
- No motor, geometry or CAD was changed. `size.py --dynamic` is tested.
- The policies and traces are only on the first Mac, in `training/locomotion/runs/wave5-phase5/` (git-ignored).

**Decided 2026-12-19** (plan decisions 14 and 15): the jump's landing passes at up to 5x body weight averaged over 20 ms, like the drop; the hip yaw motor
stays; retrain the jump and the drop. Both are prepared in `humanoid_dynamic.toml`, at 40 V, 15 % margin and a weight centred on 46.9 kg:
- `jump_low_battery`: heights 0.10-0.35 m, penalties on uneven legs and on landings above 4x.
- `drop_relaxed`: a penalty on hip yaw and roll torque while both feet are down.

The new rewards are in `skills.py` and off for every other skill. **The GPU run has not started.** It needs this code on the fork and the user's go on the
price. Run with `SKILLS="jump_low_battery drop_relaxed"`, `REPO_URL` = the fork, `BRANCH=wave5/dynamic-legs`, `CAP_HOURS=2`, and a separate
stop of the pod after 90 minutes. Expected: about 65 min, $1.00 at $0.89/h (RTX 4090, secure); at most $1.35. Compare several
checkpoints, copy the results to the Mac during the run, and delete the pod once they are there.
If the jump still falls short: a lower target at low battery, or stronger motors / option K of plan 6.1. A 14S pack is not recommended: 58.8 V
when full, and the X8-120 and X10-200 stop at 55 V.

## Moving the code from the fork to mkchoithani
On a machine signed in to GitHub as **mkchoithani** (`gh auth status`):
```bash
git clone https://github.com/mkchoithani/Daedalus.git
cd Daedalus
git remote add fork https://github.com/rj2910/Daedalus.git
git fetch fork
git switch -c wave5/dynamic-legs --track origin/wave5/dynamic-legs
git merge --ff-only fork/wave5/dynamic-legs
git push origin wave5/dynamic-legs
```
This is a plain fast-forward while nobody else pushes to that branch on `origin` (it was at daaffd2 on 2026-12-18); if the merge
refuses, stop and look. Nothing here touches `feat/portal-ui`, so the live site doesn't change until the pull request is
merged. Afterwards pull from and push to `origin`, and the fork is no longer needed. Merging the pull request on GitHub
instead also brings the code over, but it lands on `feat/portal-ui`, which GitHub Pages deploys.

Chats, Claude memory, the Runpod connection and the installed tools don't move with the code: set up uv and cad again (resume
prompt, step 1) and connect Runpod in the new Claude account.

## Phase 4 training code
In `training/locomotion/`. It contains:
- `robots/humanoid_dynamic.toml`: the robot, its motor limits, and the skills walk, run, jump and drop, relaxed to 2x torque and
  1.5x speed.
- `skills.py` (jump and drop tasks), `demand.py` (torque and speed of every leg motor, checked against its torque-speed
  line), and opt-in changes to `robot.py`, `env.py` and `train.py`.
- Checked: smoke training of the parallel-ankle robot gives the same metrics and a byte-identical policy with and without it.
- The training stand test passes on `humanoid_dynamic`. Smoke runs of walk, run, jump and drop, with
  `demand.py`, finish without errors (about a minute of training each, so the motor figures mean nothing yet).
- `demand.py` passes a drop only if the robot stays up **and** the ground force averaged over 20 ms is at most 5x body weight.
- `runpod/run_on_pod.sh` takes `REPO_URL` (default: the mkchoithani repo) and `SKILLS="walk run jump drop"`; defaults are unchanged.
- GPU price seen 2026-12-18: RTX 4090 $0.89/h secure, $0.34/h community. The last 200M-step run took 29 min of training.

## Status
| Phase | State |
|---|---|
| 0 guard, 1 feasibility | done |
| 3 CAD v0, spec, GLB, sim build | done; replaced by v0.1 |
| 3b layout search, CAD v0.1 | adopted and rebuilt; stands, 13 of 13 capabilities pass |
| 4 demand capture | done: demand captured, checked on real motor limits; X8-120 ankles stay |
| 5 dynamic sizing | checks done; walk and run pass, jump and drop stance fail at 40 V and are to be retrained |
| 6 to 8 | not started |

## Where things are
- **Branch `wave5/dynamic-legs`**, made from `feat/portal-ui` @ c51874e. GitHub Pages deploys only `feat/portal-ui`, so the
  live site is unaffected. Fresh clone: `git clone https://github.com/mkchoithani/Daedalus.git`, then
  `git remote add fork https://github.com/rj2910/Daedalus.git`, `git fetch fork`, `git switch -c wave5/dynamic-legs fork/wave5/dynamic-legs`. (The first machine used a worktree, `~/Daedalus-wave5-dynamic-legs`.)
- Merged in from `origin/feat/portal-ui`, **8717627**: walking run 3 for the parallel-ankle humanoid (feet-spacing penalty,
  leg-to-leg collision boxes, `training/locomotion/sim2sim.py`). No file is changed on both sides except
  `sim/capabilities.py`, and a trial merge is clean.
- The agreed plan is `docs/plans/DYNAMIC_LEGS_PLAN_v2.md`.
- **Once pushed, the latest commits are on the fork** `https://github.com/rj2910/Daedalus` (git remote `fork`), same branch name, from 2026-12-18 on:
  the account on this Mac cannot push to `mkchoithani/Daedalus`. Until they are merged there by pull request, pull this
  branch from the fork. `origin` is still the original repo, and `feat/portal-ui` comes from there.

## Read first
1. `docs/plans/DYNAMIC_LEGS_PLAN_v2.md`: the plan. Its decisions log has row 10 (shank) and row 11 (ankle layout).
2. `docs/progress/wave5-dynamic-legs.md`: what phases 0–1 found (G0, shank, hip width, catalog, CAN, questions for MyActuator).
3. `handoff/CONTEXT.md`: the whole project and the user's preferences.

## Done (phases 0 and 1)
- **G0 regression guard:** `uv run tools/regression_guard.py --base 8717627` takes about 5 minutes or more. It passes. (The
  default base needs a local `feat/portal-ui` branch.)
  - Two `humanoid` sizing reports were already out of date on `feat/portal-ui`; the guard lists them as STALE, not as failures.
  - `biped_arms` is skipped: its overrides file `biped-rev.overrides.json` isn't in the repo.
- **Shank study:** `python3 tools/feasibility/shank_and_hip.py` (0.4 s). The candidate designs come from
  `uv run tools/feasibility/optimise.py` (scipy).
- **Decision (user):** staggered ankle-motor layout, shank (knee axis → U0) = **275 mm**. The 230 mm goal is dropped.
  - Ankle motors: ~1.57× rated at 48 kg.
  - Knee flexion limited to ~110° in the 2D check.
  - Motor a: axis x +10, z 109 above U0; crank 81 mm pointing back at +20°; stud x −128 (heel).
  - Motor b: axis x −79, z 165; crank 47 mm pointing forward at +14°; stud x −30.
  - The exact numbers are in `BEST` in `shank_and_hip.py`.
- **Hip width:** X12-320 at hip pitch fits at `HIP_Y` = 110 mm. The gap between the legs is 117 mm, or 67.5 mm with
  both hips rolled 25° inward. No widening is needed.
- **Catalog:** `myactuator-x12-320` is filled from MyActuator's official sheet, V4 product manual and CAN protocol V4.4.
  Only new optional fields were added (schema extended additively).
  - The CAN motion mode (0x400+ID, in-motor PD) is also recorded on the X8-120 and X10-200.
  - `verified` is still `false`: flipping it may change other robots' sizing recommendations. Open decision.
  - The downloaded PDFs were kept outside the repo; only facts and source names were recorded.

## Phase 3 results (details and tables: the progress doc)
- `humanoid_dynamic`: 46.9 kg (budget 48, aim 46.5), 1.365 m, 178 parts. All shared-code changes are opt-in; the seven
  existing leg and humanoid models are identical before and after.
- Rebuild: `cad run cad/templates/humanoid.py --head expressive --ankle parallel --legs dynamic` (add `--spec` for the spec;
  `cad model export <id> portal/public/models/humanoid_dynamic.glb` for the GLB), then
  `uv run sim/build.py humanoid_dynamic --jobs 6` (about 15 min) and `uv run sim/checks.py humanoid_dynamic`.
- v0.1 ankle layout: motors 1.66x / 1.71x, push-off speed equal to today's robot. Knee clear to 111 deg with the hip
  straight and 93 with the leg 20 deg back (ankle motor a meets the hip-roll bracket). Cranks, rods and legs are clear.

## Open decisions (user)
0. ~~Continue wave 5 or pause it for `humanoid_streamlined`?~~ **Decided 2026-12-18: continue wave 5, layout search first.**
   (`STREAMLINED_HUMANOID_PLAN.md`, untracked in the repo folder, had recommended pausing; it is not part of this branch.)
1. ~~New ankle layout~~ **Decided 2026-12-18: adopted as CAD v0.1.**
2. ~~Merge `origin/feat/portal-ui` (8717627) into this branch?~~ **Decided 2026-12-18: yes**, after the phase 3 commit.
   Done the same day.
2b. ~~Wider arms in `look_around`~~ **Decided 2026-12-18: 8 deg, `humanoid_dynamic` only.**
3. Flip X12-320 `verified` in the catalog (may change other robots' sizing recommendations).
4. Send the MyActuator questions (end of the phase 1 section of the progress doc). Two matter most now: whether
   12.9 kg cm2 is the rotor or the output side (the sim assumes rotor: 0.516 kg m2 at the joint, 8x the old estimate), and
   the torque-speed curve.

## Known limits of v0.1
- Knee 1.375x against its 1.36x exception: no room for extra mass. The thermal rule (RMS torque) passes in simulation (phase 5).
- The spec has no `margin_target` yet, so sizing prints "fail" for the knee and hip roll.
- The sim weighs 42.6 kg: like the other robots it leaves out the spec's +10 % for fasteners, bearings and wiring.
- The torque-speed clamp is not in the sim yet, so motor limits there are optimistic.
- The soles touch the floor as plain boxes in the sim (`FLAT_SOLES` in `sim/build.py`): mesh soles made the robot rock.
- The foot-shank contact pair is excluded in the sim (as on today's parallel-ankle robot).
- Motor b sticks out 43 mm past the toe at shin height (151 to 247 mm above the floor): it hits steps or the floor first in a
  forward fall. Add a guard or allow for it in phase 6.
- The ankle holds 61 N m in roll and 56 in pitch at rated torque anywhere in its range (plan 6.1 asked for 65).
- Ball stud a is 6.0 mm from the sole's side edge and 11.3 mm from its front edge: boss or metal insert in phase 6.
- No portal entry or capability videos yet (phase 7).

## Rules (from the user)
- Don't change any existing robot's files or behaviour; shared code changes are additive and opt-in.
- No pushes, no purchases, no paid GPU/Runpod work without an explicit go.
- Commit only with the user's OK. Decisions that the plan sends back to the user go back to the user.
- One phase group per session, to save tokens.

## Resume prompt (paste into a new Claude Code session)
```text
Continue wave 5 (humanoid_dynamic) of Daedalus on branch wave5/dynamic-legs. Work only in the Daedalus folder.
Read first: handoff/WAVE5_DYNAMIC_LEGS.md (start with "Where the work is right now"),
docs/plans/DYNAMIC_LEGS_PLAN_v2.md, docs/progress/wave5-dynamic-legs.md and handoff/CONTEXT.md.
Chats and memory don't carry over; these files do.

1. Run git status, git log -3 and git remote -v, and tell me which steps in the handoff are done: phase 3 commit,
   merge of feat/portal-ui, push, pull request, phase 4 draft applied. If I am signed in to GitHub as mkchoithani,
   follow "Moving the code from the fork to mkchoithani" and use origin from then on; otherwise push to the fork.
2. Check that git, uv and cad are installed (cad: uv tool install --python 3.12 cad, then cad server start).
3. Run the G0 guard: uv run tools/regression_guard.py --base 8717627.
4. Finish the open steps in the handoff's order.
5. The phase 5 checks are done. Read "Phase 5: dynamic sizing, checks done" in the handoff and the results README it names. Check whether
   `jump_low_battery` and `drop_relaxed` have been trained; if not, give me the price and wait
   for my go before starting a GPU. Afterwards repeat the phase 5 checks (commands in the results README) and update decisions, progress notes and handoff.
   Don't start phase 6 in the same session. The ankle motors stay X8-120 (decision 13).

Rules: don't change any existing robot's files or behaviour; changes to shared code are additive and opt-in, and G0
must stay green. Don't push, buy anything, or start paid GPU/Runpod work without my explicit go. Ask me before each
commit and before any decision the plan sends back to me. Never merge the pull request yourself.
At the end: update handoff/WAVE5_DYNAMIC_LEGS.md and give me the exact prompt for the next session.
```
