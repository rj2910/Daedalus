# sim/: URDF and MJCF for every robot

Generated from the robot spec (`spec/examples/<id>.robot.json`), the actuator catalog
(`actuators/catalog.json`) and the robot's CAD module. **Never edit the generated files**: change the
inputs and rerun.

```bash
uv run sim/build.py biped              # one robot (arm, bimanual, biped, humanoid), or: all
uv run sim/build.py biped --torque rated   # force limits at the catalog's rated torque instead of peak
uv run sim/checks.py biped             # load, sweep, hold / stand, mass; writes sim/biped/checks.json
uv run --with pytest --with mujoco --with numpy python -m pytest sim/tests -q
cad urdf validate sim/biped/biped.urdf
cad mujoco check sim/biped/scene.xml
cad run mujoco-studio --model sim/biped/scene.xml   # look at it
```

## What each robot gets

| File | What |
|---|---|
| `sim/<id>/<id>.urdf` | Links, joints, inertials, limits; mesh paths relative to the file (`meshes/...`) |
| `sim/<id>/<id>.xml` | MuJoCo robot: bodies, joints, collision hulls, position actuators, `home` key. No floor |
| `sim/<id>/scene.xml` | Includes `<id>.xml` and adds a floor and a light: **load this one to simulate** |
| `sim/<id>/meshes/<part>.stl` | Visual mesh of each spec part, in its link's frame, metres |
| `sim/<id>/meshes/<part>_hull.stl` | Its convex hull (collision) |
| `sim/<id>/meshes/<part>_c<k>.stl` | Instead of the hull, for a concave part (hull > 1.5 × its volume): a CoACD convex decomposition, seeded so rebuilds are identical |
| `sim/<id>/build_report.json` | Links and parts, every mass and its source, gains and limits, contact excludes |
| `sim/<id>/checks.json` | Results of `sim/checks.py` |

## The model

- **Links** are the spec's parts grouped by `fixed` joints, named after the head part (the child of the
  joint that moves it; the root part for the root). Body names equal those labels; joint and actuator
  names equal the spec's joint names.
- **Frames:** every link frame is parallel to the robot's root frame and sits on its driving joint's
  origin in the built pose, so every joint is at 0 in the built pose, has rpy 0, and its axis is the spec's.
  Fixed-base robots (arm, bimanual) are bolted to the world at the root frame's origin. Floating-base
  robots (biped) get a `freejoint` named `root`; the root link frame (pelvis) is at the pelvis part's
  bounding-box centre, and the `home` key places it so the soles touch z = 0.
- **Mass:** actuator parts use the catalog mass; other parts use `mass_kg`, else `printed.grams`, else
  620 kg/m³ × CAD volume. Inertia comes from each part's exact CAD solid (uniform density at that mass),
  combined per link.
- **Actuators:** one `position` actuator per joint with a catalog actuator, `forcerange` = peak torque
  (or rated), `ctrlrange` = joint range, `kp` = force limit / 0.1 rad (saturates at 5.7° error),
  `dampratio` 1. Joint `armature` = 0.5 × (10 % of the actuator mass) × (0.3 × diameter)² × gear²
  (gear 250 where the catalog gives none); joint `damping` = 0.05 × peak torque / no-load speed.
  These are estimates, not measurements: tune them against hardware.
- **Coupled joints:** a joint with `mimic` `{joint, ratio, offset}` (spec units: deg, mm) follows its
  leader as follower = ratio × leader + offset (MJCF `<equality><joint polycoef="offset ratio 0 0 0">`, URDF
  `<mimic>`) and gets no actuator. Without `mimic`, a gripper's undriven finger slide follows the driven one
  1:1. The driven slide converts servo torque through an assumed 10 mm pinion.
- **Collision:** each part's convex hull, or its CoACD decomposition when the part is concave (one hull of a
  U-bracket would fill the U and stop joints that the real part clears). Bodies touching in the built pose
  first get their decomposed parts redone more finely; pairs still touching get a `<contact><exclude>`
  (listed in `build_report.json`).
- **CAD parts** come from the module's `<stem>_parts()` (a list of labelled shapes) or else `build()`.

## Checks

`sim/checks.py` runs, per robot: compile; every joint swept kinematically through its range and
dynamically by ramping its actuator end to end (no NaN, no MuJoCo warnings; joints that stop short of a
limit are listed as `blocked`, almost always a self-collision, and explained: the first parts to touch,
whether they are on the other side (e.g. the other leg, so the limb alone would reach its limit:
`reach_ignoring_other_side`) or the same side, and for a same-side block whether moving the joint above it
clears it (`full_range_with`, e.g. a knee that only bends fully once the hip pitches forward); the sweep
moves one joint with the rest at home, so a block is not necessarily a limit in real poses); fixed base: hold the built pose under
gravity for 5 s; floating base: stand on flat ground for 5 s, and the smallest gain scale that still
stands; total mass against the spec's `estimates`.

## Gantry scene

`uv run sim/gantry.py <id>` hangs a floating-base robot from a mocap hook at 0.9 m welded to its root body, for first
power-on (a lesson from the ROBOTIS K1, `docs/k1-lessons/ANALYSIS.md`), then releases it and reports drift, clearance and
landing. The scene is built in memory from `sim/<id>/scene.xml` (`gantry.load(id)`), so no robot folder gets a new file;
`--xml <path>` writes it out. Release with `d.eq_active[m.eq("gantry").id] = 0`; lower by moving the hook's mocap
position. Tested for every built floating-base robot (`sim/tests/test_gantry.py`).
