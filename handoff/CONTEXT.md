# Context

## The idea
Daedalus is a platform where a person describes what a robot should do (chat) and shows it once (phone video); Daedalus produces the CAD design, picks actuators, builds the simulation model, trains a policy in simulation, handles sim-to-real, and outputs 3D-printing files, a parts list and wiring. People focus on what they need, not the engineering underneath. Open source (MIT), **bootstrapped** (no investors; decided 2026-12-13).

## Scope (grew over time)
Tabletop arm → two arms (bimanual) → legs (biped) → legs with arms on the pelvis (`biped_arms`, user request) → full humanoid (with a screen face and five-finger hands) → a stand-alone expressive mechanical head (Eva-style) → "bring your own design": import open-source CAD/URDF/BOM, correct it, and show every correction.

## Key decisions
- **Repo:** github.com/mkchoithani/Daedalus. `main` has README, licence, contributing docs. All build work is on integration branch **`feat/portal-ui`**; a PR to `main` has not been opened yet (needs GitHub sign-in in a browser).
- **Contract-first, parallel agents:** shared contracts in `spec/` and `docs/architecture.md`; each workstream owns separate files and its own branch; only the integrator merges. Every workstream keeps `docs/progress/<workstream>.md` and commits/pushes after each milestone so any session can resume.
- **Robot spec 0.2:** joints in the robot root frame in the built pose; actuator parts name the joint they drive (`drives`); `limits_deg` (revolute) / `limits_mm` (prismatic); `summary` for people; `estimates`; `explode_dir`/`explode_mm`. Wave 3 additions: `provenance`, per-part `source`, joint `mimic`, `expressions` (FACS AUs → joints, emotions, or a screen face), layer `skin`, morphology `head`. Validate with `uv run spec/validate.py`.
- **Actuators:** catalog in `actuators/catalog.json`, checked against official datasheets (MyActuator X4-36-L, X6-60, X8-120 = 120 N·m peak / 43 rated, X10-200 = 170 peak (200 stall), RH-25 = 157 peak; peaks from the parameter sheets, 22 Dec 2026; X12-320 and RH-32 unverified; Feetech STS3215/STS3250, ROBOTIS XL330). Marketplace prices are not trusted. Vendor STEP downloads need the user's approval per file.
- **Sizing:** `engine/sizing/` checks every joint against **rated** (continuous) torque with a 1.5× margin, using realistic pose sets (balanced stances), cross-checked against MuJoCo.
- **Third-party designs:** RoboParty (Roboto Origin, RP1) is GPL-3.0: reference only, never committed; used locally as a stand-in for walking training. Eva (Columbia, HardwareX 2020) is BSD-3-Clause: compatible, files on Zenodo (download needs user approval).
- **Portal UI:** React 19 + Vite + Tailwind v4 + shadcn/ui + Motion + React Three Fiber (bloom, studio lighting, reflective floor). Black canvas, teal gradient (`#0A8AA6 → #3FB4C6 → #CDF3EE`), Outfit / Inter / JetBrains Mono. The user rejected an earlier Material UI version as not state of the art. 3D views must support layers, explode/assemble, isolate and fly-to, zoom buttons (wheel scrolls the page).
- **Docs and assets:** README images and the overview deck (`docs/overview/Daedalus-Overview.pptx`) use the teal palette; the deck is the bootstrapped version (the earlier investor version remains in git history, which the user accepted).
- **Money:** any billable cloud resource (Runpod) needs the user's explicit go on a quoted price; auto-stop caps are mandatory.

## User preferences
- Wants fast progress through parallel agents, and to be able to resume after usage limits.
- Wants premium visuals and to see robots as layered 3D objects.
- Prefers being shown results (screenshots, live portal) and plain-language summaries.
