# Daedalus architecture (Wave 0 contract)

This document is the contract every workstream builds against. It exists so that several agents can work in parallel without their pieces drifting apart. **Change it only through the integration branch** (`feat/portal-ui` for now); a workstream that needs a change says so in its hand-off instead of editing it.

## Robots we support

| Morphology | Example | Status |
|---|---|---|
| `arm` | 4-joint tabletop arm + gripper | Built (`cad/arm.py`, portal demo) |
| `bimanual` | Two mirrored arms on a torso mount | Wave 1 |
| `biped` | Pelvis + two 6-joint legs | Wave 1 |
| `biped_arms` | Biped legs with two arms on the pelvis, no torso or head: picking from the floor or a low table, the cheapest legged manipulator | Planned (after legs and arms are merged) |
| `head` | A stand-alone head module (screen face or expressive mechanical face) that mounts on a humanoid neck | Wave 3 |
| `humanoid` | Biped + torso + two arms + head | Wave 2 (assembled from the above) |

## How the pieces connect

```
 robot-spec.json  ──►  CAD template (build123d)  ──►  GLB (labelled parts)  ──►  portal 3D stage
   (spec/)               (cad/templates/)              (portal/public/models/)     (layers, explode)
        │                       │
        │                       └──►  URDF / MJCF (Wave 2)  ──►  training (training/)
        └──►  actuator sizing (engine/sizing/)  ◄──  actuator catalog (actuators/)
```

Every arrow is a file. No workstream calls another's code at runtime in Wave 1.

## The contracts

1. **Robot spec**: [`spec/robot-spec.schema.json`](../spec/robot-spec.schema.json). One JSON file per robot: morphology, task requirements, parts (with labels and layers), joints (with axes, limits and actuator references) and asset paths. Examples live in `spec/examples/`.
2. **Actuator**: [`spec/actuator.schema.json`](../spec/actuator.schema.json). One entry per actuator model in [`actuators/catalog.json`](../actuators/catalog.json): torque, speed, mass, size, mounting, comms, CAD file and where each number came from.
3. **Validation**: `uv run spec/validate.py` checks every spec example and the catalog against the schemas. Run it before pushing. The schemas and the validator are a pinned copy of [minos](https://github.com/rj2910/minos) (`spec/MINOS_VERSION`): change them there, then run `tools/sync_minos.sh <tag>`.

## Conventions

- **Units:** millimetres, degrees, kilograms, newton-metres, seconds. CAD is +Z up; the portal converts to +Y up.
- **Part labels** (the build123d `label`, which becomes the GLB node name): `snake_case`, unique per robot, in the form `<role>[_<side>][_<index>]`, for example `link_upper_left`, `actuator_knee_right`, `foot_left`. Sides are `left` / `right` from the robot's own point of view.
- **Layers:** every part declares one layer in the spec: `structure`, `links`, `actuators`, `gripper`, `electronics`, `sensors`, `fasteners`. The portal reads layers from the spec, not from label prefixes.
- **Frames (spec 0.2):** every joint origin and axis is in the **robot's root frame, in the pose the CAD module builds** (the "built pose"). Limits are relative to that pose.
- **Joints:** named `<joint>[_<side>]`, e.g. `hip_pitch_left`. Each has a parent part, a child part, an axis, an origin in millimetres, and limits: `limits_deg` for revolute joints, `limits_mm` for prismatic ones. A joint driven by a catalog actuator gives its `actuator` id.
- **Actuator parts:** every part on the `actuators` layer names the joint it drives (`"drives": "<joint>"`) and is labelled `actuator_<joint>`.
- **Text:** `summary` is one plain-language sentence for people (the portal shows it); technical notes go in `description`.
- **Height and mass:** `requirements.height_mm` is the highest point standing in the built pose (pelvis top for legs-only). Estimated masses go in `estimates` (`total_mass_kg`, `actuator_mass_kg`); known part masses in `parts[].mass_kg`.
- **Exploded view:** a part moves along `explode_dir` by `explode_mm` at full explode when given; otherwise the portal derives both (joint chain first, then away from the assembly centre).
- **Actuators in CAD:** use the real vendor STEP body where the catalog has one (`step.read` in build123d), labelled `actuator_<joint>`. Fall back to a simple cylinder of the catalog's diameter and length when no STEP is available, and say so in the spec (`"cad_fidelity": "proxy"`).
- **GLB export:** one GLB per robot at `portal/public/models/<robot-id>.glb`, exported with `cad model export`. Node names must equal the part labels in the spec.

## Workstreams and file ownership

Each workstream works on its own branch and **only edits the paths it owns**. Shared contract files are read-only for workstreams.

| Workstream | Branch | Owns | Reads |
|---|---|---|---|
| A · Two-arm CAD | `wave1/bimanual-cad` | `cad/templates/bimanual.py`, `spec/examples/bimanual.robot.json`, `portal/public/models/bimanual.glb` | spec, catalog, `cad/arm.py` |
| B · Legs CAD | `wave1/biped-cad` | `cad/templates/biped.py`, `spec/examples/biped.robot.json`, `portal/public/models/biped.glb` | spec, catalog |
| C · Actuators + sizing | `wave1/actuators` | `actuators/` (except the schema), `engine/sizing/` | spec |
| D · Portal 3D views | `wave1/portal-views` | `portal/` (except `portal/public/models/*.glb` from A and B) | spec, examples |
| E · Locomotion training | `wave1/locomotion` | `training/locomotion/` | spec |

### Wave 2

| Workstream | Branch | Owns | Reads |
|---|---|---|---|
| B2 · Legs revision | `wave2/biped-rev` | `cad/templates/biped.py`, `spec/examples/biped.robot.json`, `portal/public/models/biped.glb` | spec, catalog |
| C2 · Sizing for all robots | `wave2/sizing` | `engine/sizing/`, `actuators/` (except the schema) | spec examples |
| D2 · Portal polish + humanoid view | `wave2/portal` | `portal/` (except GLBs) | spec examples, `engine/sizing/out/` |
| E2 · Locomotion GPU run | `wave2/locomotion` | `training/locomotion/` | `sim/` |
| S · URDF / MJCF export | `wave2/sim-export` | `sim/` | spec examples, `cad/` |
| H · Humanoid assembly | `wave2/humanoid` | `cad/templates/humanoid.py`, `spec/examples/humanoid.robot.json`, `portal/public/models/humanoid.glb` | `cad/templates/biped.py`, `cad/templates/bimanual.py` (import, never edit) |

Each Wave 2 workstream starts by merging the latest `origin/feat/portal-ui` into its branch.

**Next:** BA · Legs with arms, branch `wave3/biped-arms`, owns `cad/templates/biped_arms.py`, `spec/examples/biped_arms.robot.json`, `portal/public/models/biped_arms.glb`; imports `biped.py` and `bimanual.py` without editing them. Arms mount forward of the pelvis or on a beam wider than the legs (hanging hands touch the legs at 44° hip swing out).

### Wave 3

New contract pieces (additive, spec 0.2): `provenance` (imported designs), per-part `source`, joint `mimic` (coupled joints such as tendon-driven fingers), `expressions` (FACS action units mapped to joints, emotions as AU mixes, or a `screen` part for screen faces), layer `skin`, morphology `head`, and [`spec/corrections.schema.json`](../spec/corrections.schema.json). Import design: [docs/import-and-corrections.md](import-and-corrections.md).

| Workstream | Branch | Owns | Reads |
|---|---|---|---|
| BA · Legs with arms | `wave3/biped-arms` | see above | `biped.py`, `bimanual.py` |
| HD · Expressive head module | `wave3/expressive-head` | `cad/modules/expressive_head.py`, `spec/examples/expressive_head.robot.json`, `portal/public/models/expressive_head.glb` | Eva paper, catalog |
| IM · Importer | `wave3/importer` | `importer/`, `imports/` (except `corrections.json`) | schemas |
| CR · Checks and corrections | `wave3/corrections` | `corrections/`, `imports/*/corrections.json` | `engine/sizing/`, `sim/`, validator |
| D3 · Portal: faces, import flow, corrections panel | `wave2/portal` (same session) | `portal/` (except GLBs) | everything above |

Contract files owned by integration only: `docs/architecture.md`, `spec/*.schema.json`, `spec/validate.py`, `spec/examples/arm.robot.json`. `spec/*.schema.json`, `spec/motor_limits.json`, `spec/validate.py` and `spec/sim2real.py` come from minos; CI (`.github/workflows/minos.yml`) fails if they are edited here.

## Third-party material

- **RoboParty (Roboto Origin, RP1):** reference only. Roboto Origin is GPL-3.0 and Daedalus is MIT, so none of their files (CAD, code, URDF/MJCF) are committed here. Proportions, joint layouts and actuator choices may inform our own designs.
- **MyActuator STEP files:** downloaded only with the user's approval, per file. Check the licence before committing a vendor file; if redistribution is unclear, keep it out of git (`actuators/step/` is git-ignored) and record its source URL in the catalog.
- **Prices:** marketplace prices can be wrong or misleading. Record a price only with its source and date, and mark it unverified until checked.

## Resuming work (if a session stops)

Sessions can stop at any time, for example when a usage limit runs out. Every workstream must be resumable from the repo alone:

1. **Progress file:** each workstream keeps `docs/progress/<workstream>.md` (e.g. `docs/progress/wave1-biped-cad.md`) with: goal, what is done, what is next (as a checklist), decisions made, open questions, and how to verify the current state.
2. **Small commits, pushed often:** commit and push the branch after each milestone (at least every hour of work), with the progress file updated in the same commit. Nothing important lives only in a session's memory or an uncommitted file.
3. **Resume rule:** a session that starts or restarts on a workstream first runs `git pull`, reads `docs/architecture.md` and its progress file, then continues from the first unchecked item.

## Integration

Workstreams push their branch and stop; they do not open pull requests or merge. The integration session reviews each branch, merges it into the integration branch, and resolves contract changes.
