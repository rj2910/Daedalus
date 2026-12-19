# Phase 5: dynamic sizing of humanoid_dynamic, 2026-12-19

Do the leg motors survive walking, running, dropping and jumping with a nearly empty battery? Checked at **40 V with 15 % torque in
hand** and at the robot's **real weight, 46.9 kg** (the simulated robot weighs 42.6 kg: it leaves out fasteners, bearings and wiring).
Policies from phase 4, not retrained. Run on the Mac, no GPU. Checks: `engine/sizing/size.py --dynamic`.

## Result

| Skill (40 V, 15 % margin, 46.9 kg) | Does it work? (training / full model) | Motors |
|---|---|---|
| walk, 1 m/s | yes / yes: 0.94 m/s | all pass |
| run, 1.5 m/s | yes / yes: 1.51 / 1.52 m/s | all pass; ankle motor a just touches its limit |
| drop, 0.3 m, then 60 s standing | yes / yes: lands at 3.5 / 3.6x body weight over 20 ms | **hip yaw too hot in the training model**; all pass in the full model |
| squat jump, 0.25 m (pass: 0.225 m) | **no / no**: 0.185 m / 0.177 m and it falls | **fails** |

| Joint | Torque-speed at 40 V | Heat: worst RMS / rated, limit 75 % | Gearbox (limit is an estimate) |
|---|---|---|---|
| Hip yaw X10-200 | walk, run, drop pass; jump at its limit | **84 % standing after the drop**, 25 % otherwise | pass |
| Hip roll X12-320 | walk, run, drop pass; jump at its limit | 34 % walk, run and drop; 44 % jump | pass |
| Hip pitch X12-320 | same | 45 %; 41 % jump | pass |
| Knee X12-320 | same | 51 %; 59 % jump | **jump 433 of 320 N m** |
| Ankle a X8-120 | same, touches its limit in the run | 62 %; 30 % jump | pass |
| Ankle b X8-120 | same | 43 %; 38 % jump | **jump 120 of 105 N m** |

Jump figures here are from the training model, where the robot stays up; after a fall they mean nothing. The 5-minute stand-and-walk passes for
every motor, whatever the mix. So the knee and hip roll keep their static exceptions (1.375x and 1.439x) on heat, for the four skills as captured.
The bench test still has to confirm the temperatures.

## The jump
Lowest rise of four jumps, m (pass: 0.225). "Asked" is the height commanded; training range 0.10-0.28.

Height only, not the landing.

| Voltage, margin | Weight | Asked | Training model | Full model |
|---|---|---|---|---|
| 48 V, none | 42.6 kg | 0.25 | 0.198 | 0.195 |
| 48 V, none | 42.6 | 0.30 | **0.238** | 0.225 (just passes) |
| 48 V, none | 46.9 | 0.30 | 0.220 | 0.219 |
| 48 V, none | 46.9 | 0.35 | **0.244** | **0.251** |
| 48 V, 15 % | 42.6 | 0.30 | 0.217 | not run |
| 44 V, none | 42.6 | 0.30 | 0.220 | not run |
| 44 V, 15 % | 42.6 | 0.30 | 0.203 | not run |
| 40 V, none | 42.6 | 0.30 | 0.217 | not run |
| 40 V, 15 % | 42.6 | 0.25 | 0.172 | 0.166 |
| 40 V, 15 % | 42.6 | 0.30 | 0.199 | 0.163 |
| 40 V, 15 % | 42.6 | 0.35 | 0.210 | not run |
| 40 V, 15 % | 42.6 | 0.40 | 0.218, falls | not run |
| 40 V, 15 % | 46.9 | 0.30 | 0.185 | 0.177, falls |

- Full battery: the motors can do it at the real weight, if asked for 0.35 m. Nearly empty: this policy can't, whatever it is asked.
- In the last 0.2 s before take-off the left knee and left ankle motor a are at their limits about 30 % of the time, the right ones less; the right hip pitch does
  half the work of the left. The policy was trained at 48 V, at about 42.6 kg, and pushes unevenly, so retraining may gain height. Not shown yet.
- **Landing:** 5.1-5.9x body weight averaged over 20 ms where it stays up (one case 7.1x). The limit is 5x, the same as
  the drop (plan decision 14, set after these runs). So the jumps marked as passing here pass on height only, not yet on landing.
- The gearbox goes over its estimated limit at 48 V too: knee 418, ankle b 153 N m, for a few milliseconds at landing.

## Points carried over from phase 4
- **Hip yaw after the drop:** held for the whole 60 s, 46 and 50 N m (77 and 84 % of rated), in opposite directions on the two legs, feet
  turned out. The feet land twisted, friction keeps them there, and the two motors push against each other through the floor. In the full model the feet
  creep and it settles at 16 N m (21-32 % RMS). So it comes from the stance, not from weight, and voltage makes no difference.
- **Knee flexion with the hip extended:** not a limit. The closest any captured motion comes to the CAD contact table (v0.1) is 37 deg in the jump (28 in the one that falls),
  63 in the run and drop, 67 in the walk. These gaits barely swing the leg back (4 deg at most), so a faster run may differ.
- **Bearings** (peak, at 46.9 kg):

| | Walk | Run | Drop | Jump (48 V, asked 0.35) | Published |
|---|---|---|---|---|---|
| Knee, across the axis | 1.0 kN | 1.9 | 2.1 | 3.4 | 5 kN |
| Hip pitch, across | 0.9 | 1.7 | 1.9 | 3.1 | 5 kN |
| Hip roll, across | 0.8 | 1.5 | 1.7 | 2.8 | 5 kN |
| X12-320 joints, along the axis (worst) | 0.2 | 0.2 | 0.5 | 0.8 | 4.5 kN |
| X12-320 joints, tilting (worst) | 105 N m | 204 | 278 | 305 | not published |
| Hip yaw X10-200: along / across / tilting | 0.7 kN / 0.2 / 87 N m | 1.4 / 0.3 / 188 | 1.6 / 0.3 / 252 | 2.5 / 0.9 / 436 N m | nothing published |

  Forces are inside the X12-320's published ratings. Tilting moment can't be judged: ask MyActuator, or add an outboard bearing (phase 6).
  Ankle motors: not captured.

## Electrical (leg motors only, all estimates)

| 40 V, 46.9 kg | Walk | Run | Drop | Jump |
|---|---|---|---|---|
| Mean current | 9 A | 15 A | 2-4 A | 8 A |
| Peak current | 37 A | 51 A | 32 A | **183 A** |
| Fed back, peak | 0.2 kW | 1.1 kW | 1.5 kW | 2.4 kW |
| Fed back, largest single burst | 4 J | 24 J | 33 J | 69 J |

- **The jump's 183 A is about three times the plan's 50-70 A.** More than half is heat in the windings at high torque. A pack that sags more than assumed at that current makes
  the jump harder still.
- Landings spin the ankle motors to about twice their no-load speed at 40 V (equal to roughly 70-90 V) for a moment. The X8-120's range ends at 55 V. Whether
  its driver copes is a question for MyActuator and for the over-voltage plan (phase 6).

## Estimates, not published values
- Every torque-speed line (straight lines through peak, rated and no-load), and that speed scales with voltage.
- Peak torque of the X8-120 (torque constant x peak current) and X10-200 (model name).
- Gearbox momentary limits: taken as the motor's peak torque.
- Rotor inertia: X12-320 published, but taken as rotor side; the others from size and weight. The gearbox loads depend on it.
- Losses: the X12-320 from its resistance, torque constant and efficiency; the others as 75 % efficient with the same split.
- 40 V at the motors, and the 75 % heat limit: the plan's assumptions.

Published: rated torque, rated and no-load speeds, X12-320 peak torque and bearing forces.

## Files and how to repeat
`<skill>/demand[_full]_<tag>.json`: `48v` and `40v` (40 V with 15 % margin), `469` = 46.9 kg, `j30` / `j35` / `j40` = jump asked for 0.30 / 0.35 / 0.40 m.
`sizing_40v.json`: the full report. `sizing_jump_48v.json`: the jump at 48 V. The static part of both says "fail" for knee and hip roll,
because sizing doesn't know their agreed exceptions yet. Traces (`.npz`) and policies are git-ignored, on the first Mac in `training/locomotion/runs/wave5-phase5/`.

```bash
cd training/locomotion
uv run demand.py runs/wave5-phase5/run --full --no-video --bus-voltage 40 --margin 0.15 --mass-kg 46.9 --bearings --tag 40v_469
cd ../..
uv run --python 3.12 --with numpy engine/sizing/size.py spec/examples/humanoid_dynamic.robot.json --no-sweep \
    --overrides engine/sizing/examples/humanoid_parallel_ankle.overrides.json --pose-set engine/sizing/poses/humanoid.realistic.json \
    --dynamic training/locomotion/runs/wave5-phase5/run/demand_full_40v_469.npz --out /tmp/sizing
```

One scripted flat-floor run per case, no pushes. A jump result near 0.225 m can fall either way.
