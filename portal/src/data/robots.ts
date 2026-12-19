// Robot specs (spec/robot-spec.schema.json) and the actuator catalog, imported at build time.
// Any spec added to spec/examples/ shows up here without a portal change.

import { sizingFor } from './sizing'

export type ModelLayerId = 'structure' | 'links' | 'actuators' | 'gripper' | 'electronics' | 'sensors' | 'fasteners' | 'skin'
export type Vec3 = [number, number, number]

export interface SpecPart {
  label: string
  name?: string
  layer: ModelLayerId
  side?: 'left' | 'right' | 'center'
  actuator?: string
  cad_fidelity?: 'vendor_step' | 'modelled' | 'proxy'
  printed?: { material?: string; grams?: number; hours?: number }
  explode_dir?: Vec3
  /** Exploded-view travel at full explode, mm (spec 0.2). */
  explode_mm?: number
  /** For actuator parts: the joint this actuator drives (spec 0.2). */
  drives?: string
  mass_kg?: number
  /** Not drawn (replaced by a cover in the finished look). */
  hidden?: boolean
  /** Imported parts: where the part came from (Wave 3). */
  source?: { file?: string; original_label?: string }
}

export interface SpecJoint {
  name: string
  type: 'revolute' | 'prismatic' | 'fixed'
  parent: string
  child: string
  axis: Vec3
  origin_mm: Vec3
  limits_deg?: [number, number]
  limits_mm?: [number, number]
  actuator?: string
  required_torque_nm?: number
  /** Coupled joint: position = ratio × leader + offset (Wave 3). */
  mimic?: { joint: string; ratio: number; offset?: number }
}

/** Facial expressions (Wave 3, FACS): action units drive joints; emotions mix action units; or a screen part. */
export interface SpecExpressions {
  action_units?: { au: number; name: string; drives: { joint: string; at_full: number }[] }[]
  /** Emotion name → { AU number as string → intensity 0..1 }. */
  emotions?: Record<string, Record<string, number>>
  screen?: { part?: string; width_mm?: number; height_mm?: number; resolution_px?: [number, number] }
}

export interface SpecProvenance {
  source_url: string
  commit?: string
  license: string
  license_compat?: 'compatible' | 'copyleft_local_only' | 'unknown' | 'incompatible'
  attribution?: string
  imported_at?: string
  files?: { path: string; kind?: string; sha256?: string }[]
  corrections?: string
}

export interface RobotSpec {
  spec_version: string
  id: string
  name: string
  morphology: Morphology
  description?: string
  summary?: string
  estimates?: { total_mass_kg?: number; actuator_mass_kg?: number; notes?: string }
  requirements: {
    task?: string; payload_kg?: number; reach_mm?: number; height_mm?: number; mass_budget_kg?: number
    precision_mm?: number; budget_usd?: number; torque_margin_target?: number
  }
  parts: SpecPart[]
  joints: SpecJoint[]
  assets: { cad_module: string; glb?: string; urdf?: string; mjcf?: string }
  expressions?: SpecExpressions
  provenance?: SpecProvenance
}

export interface CatalogActuator {
  id: string; vendor: string; model: string; kind: string
  peak_torque_nm: number; rated_torque_nm?: number; mass_kg: number
  verified: boolean
}

export type Morphology = 'arm' | 'bimanual' | 'biped' | 'humanoid' | 'head'

const specModules = import.meta.glob<RobotSpec>('../../../spec/examples/*.robot.json', { eager: true, import: 'default' })
// Portal-owned stand-ins, used only until the real spec for that morphology lands (see src/fixtures/README.md).
const fixtureModules = import.meta.glob<RobotSpec>('../fixtures/robots/*.robot.json', { eager: true, import: 'default' })
const catalogModules = import.meta.glob<{ actuators: CatalogActuator[] }>('../../../actuators/catalog.json', { eager: true, import: 'default' })

export const SPECS: RobotSpec[] = Object.values(specModules)
export const CATALOG: CatalogActuator[] = Object.values(catalogModules)[0]?.actuators ?? []
export const actuatorById = (id?: string) => (id ? CATALOG.find(a => a.id === id) : undefined)
/** Rated (continuous) torque if the catalog has it, else peak. */
export const ratedTorque = (a: CatalogActuator) => a.rated_torque_nm ?? a.peak_torque_nm

/** The four robots the picker offers, in order. A robot is available once its spec exists. */
export interface RobotEntry {
  /** Spec id, when it differs from the morphology (a variant of that morphology). */
  id?: string
  morphology: Morphology
  label: string
  blurb: string
  spec: RobotSpec | null
  /** Shown until the spec lands, e.g. "coming next". */
  pending: string
  /** True when the spec is a portal fixture standing in for a workstream's spec. */
  fixture?: boolean
}

const ENTRIES: Omit<RobotEntry, 'spec'>[] = [
  { morphology: 'humanoid', id: 'humanoid_streamlined', label: 'Humanoid · streamlined', blurb: 'Newest: slim, 1.32 m, 46 kg. Shown finished; take the covers off to see frame and motors', pending: 'prototype' },
  { morphology: 'arm', label: 'Arm', blurb: '4-joint tabletop arm', pending: 'in progress' },
  { morphology: 'bimanual', label: 'Two arms', blurb: 'Mirrored arms on a torso mount', pending: 'being built' },
  { morphology: 'biped', label: 'Legs', blurb: 'Pelvis and two 6-joint legs', pending: 'being built' },
  { morphology: 'humanoid', label: 'Humanoid', blurb: 'Legs, torso, two arms and a head', pending: 'coming next' },
  { morphology: 'humanoid', id: 'humanoid_expressive', label: 'Humanoid · expressive face', blurb: 'The humanoid with a lifelike face instead of a screen', pending: 'coming next' },
  { morphology: 'humanoid', id: 'humanoid_expressive_parallel_ankle', label: 'Humanoid · expressive, parallel ankle', blurb: 'Wave 4 prototype: RSU parallel ankles, two motors per foot in the shank', pending: 'prototype' },
  { morphology: 'head', label: 'Head', blurb: 'Expressive head module', pending: 'coming next' },
]

const FIXTURES: RobotSpec[] = Object.values(fixtureModules)

export const ROBOTS: RobotEntry[] = ENTRIES.map(e => {
  const real = e.id ? SPECS.find(s => s.id === e.id) : (SPECS.find(s => s.morphology === e.morphology && s.id === e.morphology) ?? SPECS.find(s => s.morphology === e.morphology))
  const fixture = real ? undefined : FIXTURES.find(s => s.morphology === e.morphology)
  return { ...e, spec: real ?? fixture ?? null, fixture: !!fixture }
})

/** Public URL of a spec's GLB: `portal/public/models/x.glb` → `/models/x.glb`; falls back to the id. */
export function glbUrl(spec: RobotSpec): string {
  const p = spec.assets.glb?.replace(/^portal\/public\//, '').replace(/^\//, '') ?? `models/${spec.id}.glb`
  return `${import.meta.env.BASE_URL}${p}`
}

export const partName = (p: SpecPart) => p.name ?? humanize(p.label)
export const humanize = (label: string) => label.replace(/_/g, ' ').replace(/^\w/, c => c.toUpperCase())

/** Joint that a part hangs from (the joint whose child it is). */
export const parentJoint = (spec: RobotSpec, label: string) => spec.joints.find(j => j.child === label)

/**
 * The driven joint an actuator body powers. By convention the body is labelled `actuator_<joint>`;
 * otherwise it is the moving joint with the same catalog actuator that shares the body's mount parent.
 */
export function drivenJoint(spec: RobotSpec, part: SpecPart): SpecJoint | undefined {
  const moving = spec.joints.filter(j => j.type !== 'fixed')
  // Spec 0.2: actuator parts name their joint. The fallbacks below cover 0.1 specs.
  if (part.drives) return spec.joints.find(j => j.name === part.drives)
  if (part.label.startsWith('actuator_')) {
    const j = moving.find(j => j.name === part.label.slice('actuator_'.length))
    if (j) return j
  }
  if (!part.actuator) return undefined
  const mount = parentJoint(spec, part.label)
  return moving.find(j => j.actuator === part.actuator && mount && j.parent === mount.parent)
    ?? moving.find(j => j.actuator === part.actuator && j.child === part.label)
}

export interface ActuatorRow {
  joint: string
  jointLabel: string
  part: string | null
  motor: string
  requiredNm: number | null
  ratedNm: number | null
  verified: boolean
  /** From the sizing report, when there is one. */
  margin?: number | null
  status?: string | null
  /** Recommended catalog actuator (display name) when it differs from the current one, and the engine's reason. */
  suggestion?: string | null
  reason?: string | null
  /** 'envelope' | 'realistic' | 'mujoco', and the pose that sets the requirement. */
  source?: string | null
  worstPose?: string | null
  note?: string | null
  sized: boolean
}

/** One row per actuated joint: the sizing table and the torque-margin colours come from here. */
export function actuatorRows(spec: RobotSpec): ActuatorRow[] {
  const bodies = spec.parts.filter(p => p.layer === 'actuators')
  const sizing = sizingFor(spec.id)
  const bodyOf = (name: string) => bodies.find(b => drivenJoint(spec, b)?.name === name)
  // Actuated: the joint names an actuator, an actuator part drives it, or the sizing engine sized it.
  const actuated = spec.joints.filter(j => j.type !== 'fixed' && (j.actuator || bodyOf(j.name)?.actuator || sizing?.joints.get(j.name)?.actuator))
  return actuated.map(j => {
    const body = bodyOf(j.name)
    const sz = sizing?.joints.get(j.name)
    const actuatorId = j.actuator ?? body?.actuator ?? sz?.actuator ?? undefined
    const cat = actuatorById(actuatorId)
    const recommended = sz?.recommendedId && sz.recommendedId !== actuatorId ? sz.recommendedId : null
    return {
      joint: j.name,
      jointLabel: humanize(j.name),
      part: body?.label ?? null,
      motor: cat?.model ?? actuatorId ?? 'No actuator',
      requiredNm: sz?.status === 'not_sized' ? null : sz?.requiredNm ?? j.required_torque_nm ?? null,
      ratedNm: sz?.capacityNm ?? (cat ? ratedTorque(cat) : null),
      verified: cat?.verified ?? false,
      margin: sz ? sz.margin : undefined,
      status: sz?.status ?? null,
      suggestion: recommended ? (actuatorById(recommended)?.model ?? recommended) : null,
      reason: sz?.reason ?? null,
      source: sz?.requiredSource ?? null,
      worstPose: sz?.worstPose ?? null,
      note: sz?.note ?? null,
      sized: !!sz,
    }
  })
}

/** Torque margin: the sizing report's when it has one, else rated ÷ required. Null when there is no load to size. */
export const rowMargin = (r: ActuatorRow) =>
  r.margin !== undefined ? r.margin : r.requiredNm && r.ratedNm ? r.ratedNm / r.requiredNm : null
