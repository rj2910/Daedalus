# Assembly guide: state on 19 Dec 2026

Branch `wave6/assembly-guide`. The robot can now be put together, and the guide for customers exists: 43 steps in 7 chapters, a picture
each, one six-minute captioned video, and all 637 screws. It is on the website's Build page: https://rj2910.github.io/Daedalus/build (published 19 Dec 2026 from 622f0b5).

**After that, not yet on the site:** two 5 x 16 mm locating pins in the second waist motor's ring (`WAIST_PIN_AT`). Its three screws alone would slip
at the waist motor's peak (grip 0.3); the pins carry it with 2.5 to spare (`bolts.py`). To publish: merge this branch into
`claude/streamlined-strength-pages-256158` and push that to `fork`.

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
No robot has been built from this. Finger drive, cables and plugs, cover fixings, servo splines, belt tensioners, battery straps and board
screws are not designed. Tightening values are calculated for 12.9 screws: confirm against the motor makers' sheets.

## Who does what
- This branch: CAD, spec, guide. Session `build-page-parts` (branch `claude/build-page-parts-e0780b`): realistic screw pictures, parts to buy
  with links and prices, connection plan.
- `claude/streamlined-strength-pages-256158`: simulation and the published site. It rebuilds the simulation and re-records its videos from the
  final commit of this branch. Pushing it publishes the site.
