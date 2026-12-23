// The robots the Design picker offers, in order: labels only, so the top bar, Describe and Train can name the
// picked robot without loading every spec. data/robots.ts adds each robot's spec.
import type { Morphology } from './robots'

export interface RobotEntryInfo {
  /** Spec id, when it differs from the morphology (a variant of that morphology). */
  id?: string
  morphology: Morphology
  label: string
  blurb: string
  /** Shown until the spec lands, e.g. "coming next". */
  pending: string
}

export const ROBOT_ENTRIES: RobotEntryInfo[] = [
  { morphology: 'humanoid', id: 'humanoid_streamlined', label: 'Humanoid · streamlined', blurb: 'Newest: slim, 1.32 m, about 45 kg. Shown finished; take the covers off to see frame and motors', pending: 'prototype' },
  { morphology: 'arm', label: 'Arm', blurb: '4-joint tabletop arm', pending: 'in progress' },
  { morphology: 'bimanual', label: 'Two arms', blurb: 'Mirrored arms on a torso mount', pending: 'being built' },
  { morphology: 'biped', label: 'Legs', blurb: 'Pelvis and two 6-joint legs', pending: 'being built' },
  { morphology: 'humanoid', label: 'Humanoid', blurb: 'Legs, torso, two arms and a head', pending: 'coming next' },
  { morphology: 'humanoid', id: 'humanoid_expressive', label: 'Humanoid · expressive face', blurb: 'The humanoid with a lifelike face instead of a screen', pending: 'coming next' },
  { morphology: 'humanoid', id: 'humanoid_expressive_parallel_ankle', label: 'Humanoid · expressive, parallel ankle', blurb: 'Wave 4 prototype: RSU parallel ankles, two motors per foot in the shank', pending: 'prototype' },
  { morphology: 'head', label: 'Head', blurb: 'Expressive head module', pending: 'coming next' },
]

/** The robot shown when none is picked. */
export const DEFAULT_ROBOT = 'humanoid_streamlined'
export const robotKey = (e: RobotEntryInfo) => e.id ?? e.morphology
export const entryFor = (key: string | null | undefined) => ROBOT_ENTRIES.find(e => robotKey(e) === key) ?? ROBOT_ENTRIES.find(e => robotKey(e) === DEFAULT_ROBOT)!
/** The spec file (spec/examples/<id>.robot.json) a picker entry shows: its own id, or its morphology's base spec. */
export const specIdFor = (key: string | null | undefined) => { const e = entryFor(key); return e.id ?? (e.morphology === 'head' ? 'expressive_head' : e.morphology) }
