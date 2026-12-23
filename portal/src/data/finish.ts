// The finished look: the robot as built, coloured by material, and the poses the viewer offers. Written by
// cad/templates/streamlined_concept.py --portal. The streamlined robot has no covers beyond its shin covers, which are
// parts of the frame, so `covers` and `hidden` are empty for it.
import streamlined from './humanoid_streamlined_finished.json'
import type { RobotSpec, SpecJoint, SpecPart, Vec3 } from './robots'

export interface FinishPose { id: string; name: string; q: Record<string, number> }
export interface Finish {
  robot: string
  glb: string
  /** Parts the covers replace or fully enclose: not drawn in this look. */
  hidden: string[]
  covers: string[]
  joints: { name: string; type: string; parent: string; child: string; axis: number[]; origin_mm: number[] }[]
  poses: FinishPose[]
}

const FINISHES = [streamlined as unknown as Finish]
export const finishFor = (id?: string) => FINISHES.find(f => f.robot === id) ?? null
export const finishUrl = (f: Finish) => `${import.meta.env.BASE_URL}${f.glb}`
export const poseImage = (f: Finish, p: FinishPose) => `${import.meta.env.BASE_URL}poses/${f.robot}/${p.id}.jpg`

/** The spec as the 3D stage needs it: push rods can turn, and with `covers` the covers are parts too. */
export function stageSpecFor(spec: RobotSpec, f: Finish, covers: boolean): RobotSpec {
  const byName = new Map(f.joints.map(j => [j.name, j]))
  const joints: SpecJoint[] = spec.joints.map(j => {
    const k = byName.get(j.name)
    return k && k.type !== j.type ? { ...j, type: k.type as SpecJoint['type'], axis: k.axis as Vec3, origin_mm: k.origin_mm as Vec3 } : j
  })
  if (!covers) return { ...spec, joints }
  const hidden = new Set(f.hidden), isCover = new Set(f.covers)
  const side = (l: string): SpecPart['side'] => (l.endsWith('_left') ? 'left' : l.endsWith('_right') ? 'right' : 'center')
  const name = (l: string) => { const n = l.replace(/^cover_/, '').replace(/_/g, ' '); return `${n[0].toUpperCase()}${n.slice(1)} cover` }
  return {
    ...spec,
    parts: [...spec.parts.map(p => (hidden.has(p.label) ? { ...p, hidden: true } : p)),
      ...f.covers.map((l): SpecPart => ({ label: l, name: name(l), layer: 'skin', side: side(l) }))],
    joints: [...joints, ...f.joints.filter(j => isCover.has(j.child)) as unknown as SpecJoint[]],
  }
}
