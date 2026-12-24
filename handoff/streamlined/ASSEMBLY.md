# Assembly guide: state on 19 Dec 2026

Branch `wave6/assembly-guide`. The robot can now be put together, and the guide for customers exists: 43 steps in 7 chapters, a picture
each, one six-minute captioned video, and all 637 screws. It is on the website's Build page: https://rj2910.github.io/Daedalus/build (published 19 Dec 2026 from 622f0b5).

**After that, not yet on the site:** two 5 x 16 mm locating pins in the second waist motor's ring (`WAIST_PIN_AT`). Its three screws alone would slip
at the waist motor's peak (grip 0.3); the pins carry it with 2.5 to spare (`bolts.py`). To publish: merge this branch into
`main` and push that to `fork`.

## What changed in the design so that it can be assembled
Screwed straps and loose steel pins at hip roll, knee, shoulder roll and elbow; cross joints with bushings and pins at ankles and waist; second
waist motor on its own ring; palm in two halves; screwed back panel on the torso; electronics tray that slides in; forearm end and wrist
split. The torso's side walls are 5 mm. 211 parts, 46.5 kg, 1 kg payload in each hand on top.

## How it is made
| File | Does |
|---|---|
| `tools/assembly/steps.py` | the order: every move and its path; the single source |
| `tools/assembly/dump.py` | CAD to `robot.pkl` and `screws.json` |
| `clash.py`, `check.py`, `access.py` | parts overlap; every move is clear; every screw can be reached with its key |
| `guide.py` | the 43 steps: text, view, screws, tightening values |
| `render.py` | pictures, clips, video, `guide.json` (about 4 minutes) |
| `screwpics.py` | one picture per screw type |
| `portal/src/components/AssemblyGuide.tsx`, `ScrewDrawing.tsx`, `portal/src/data/assembly.ts` | the page |

After a design change: dump, the three checks, 25 poses (`cad model interference`), `streamlined.py --spec`, sizing, render, copy
`assembly.mp4`, `poster.jpg`, `NN.jpg` to `portal/public/assembly/` and `guide.json` to `portal/src/data/assembly.json`, export both GLBs.

## Checks on the final shape
- 101 moves clear, all screws reachable, no overlaps in 25 poses, all 31 motors pass with the payload (knee is the tightest, 1.50).
- Strength, safety factor against yield at peak motor force, lowest case: hip strap 3.4, knee strap 2.1, shoulder strap 4.2, elbow strap 1.3
  raw peak (about 2 averaged), ankle cross 8, waist cross 10, waist ring 1.6, hip bracket 2.0, shoulder bracket 2.4, elbow bracket 3.2,
  wrist bracket 1.6, forearm end 2.0, knee and hip pins 3.0 and up, shoulder pin 2.2.
- Torso with its back panel held by eight screws (`tools/streamlined_checks/second.py`): full reach 3.1, peak forward 5.2, peak sideways 1.6
  averaged over one element, 1.06 at a single point at the edge of the opening near the shoulder. **Without the panel it is 0.9 at peak: never
  run the robot with the back open.** A carbon or aluminium torso would add margin; not designed.
- Screws by hand (`bolts.py`): hip yaw with 8 screws grip 1.6, shear 9.9.
- Some brackets were tested without their screw holes (`PLAIN=1`) because the mesher could not handle them.

## Still open (the page says so too)
Updated 22 Dec 2026 (branch `claude/build-open-items`). No robot has been built from this.

Closed:
- **Covers:** the shin covers are drawn (`cover_shank_*`, PA12 printed solid, 2 mm, about 40 g each), held by four M3 x 8 into rivet nuts
  in the carbon shin channel's flanges. They replace the 0.25 kg-per-shin allowance. There are no covers above the knee (owner, 22 Dec).
- **Battery straps:** two 20 mm hook-and-loop straps (`battery_strap_*`) round battery and tray, through slots beside the battery and
  inside the torso's rails. For room, the tray is 3 mm lower (`TRAY_Z` 1001.9) and the battery's space is 33 mm high (the 12S1P pack is 22 mm of cells).
- **Board screws:** 8 countersunk M3 x 10 up through the tray, 8 nylon spacers 6 x 3 mm (`board_spacers`), 8 nylon-insert nuts. The
  straps pass under the boards on the spacers.
- **Power board** (23 Dec, branch `claude/build-round-2`): a custom board, defined in `POWER_BOARD.md` and drawn upright inside the
  back panel on five M3 screws into heat-set inserts. It carries the main fuse, pre-charge, 7 fused feeds (two of them to the leg power board in the pelvis), and the 12 V and 6 V
  converters. 0.25 kg allowed. It has a new bench step before "Close the back".
- **Cables:** a checked wiring plan on the Build page, and the routes drawn in the CAD (`cad/templates/streamlined_cables.py`): 47 cables,
  32.2 m of cable runs (50 cables), 1.39 kg of wire, slack and bend radius at every joint.

Still open:
- Finger drive (a separate session).
- The cable itself: not chosen. Its lengths, clips and ties are counted (`streamlined_cables.py` `bill()`).
- Waist crossing: the central board's 14 cables did not fit a coil (checked 23 Dec). **Revised 23 Dec (owner):** a leg power board in
  the pelvis and a printed cable drum round the waist motor; 5 cables cross. Drawn, with assembly steps "Fit the leg power board" and
  "Fit the cable drum". The torso's lower corners and the waist frame are trimmed where they would come down onto the drum in a combined
  lean (owner, 23 Dec), so every pose keeps at least 2 mm.
- Bench: belt tension (Optibelt's compact catalogue, saved by the owner, gives no pretension values; its p. 87 names the optibelt TT
  frequency tester: set the span by its vibration frequency, with the target from Optibelt's design software or technical service), the tightening values (ours, kept under the published 12.9 steel-thread figures; none
  published for tapped 7075 or for heat-set inserts in PA12-CF; MyActuator's figures for screws into the motors), one spline hub tried on a real STS3250 before cutting all of them, and the current a motor's OUT plug may carry.
- Board holes: the bus adapters' plate is held through the corner adapters' own holes (ODrive, 25 × 32 mm, M2.5), and the USB hubs'
  pattern is from Adafruit's 3D model (15.24 × 25.4 mm); the hubs' deck is not drawn (`CAD_OPEN_ITEMS.md` §5). The computer's holes are
  NVIDIA's: four M2.5 corner holes on 92 × 58 mm, on 8 mm spacers. Where its plugs go is open (`CAD_OPEN_ITEMS.md` §5).
- Wiring (round 3): a Wiring chapter, one step per cable group (legs through the leg board and drum, waist, arms, servo bus, computer
  and USB, stop circuit, brake pair), with the cables list's 45 P-clips drawn (`streamlined_clips.json`, placed clear of every part at
  25 poses by `tools/assembly/clipfit.py`). Tension and slack: checked on the first robot. The brake resistor's guard is drawn.
- The computer converter: a space on the power board until NVIDIA's carrier spec gives the kit's input range. Arcol's 1 s rating for the brake resistor (not published).

## Who does what
- This branch: CAD, spec, guide. Session `build-page-parts` (branch `claude/build-page-parts-e0780b`): realistic screw pictures, parts to buy
  with links and prices, connection plan.
- `main`: simulation and the published site. It rebuilds the simulation and re-records its videos from the
  final commit of this branch. Pushing it publishes the site.
