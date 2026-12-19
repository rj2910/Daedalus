import { Component, Suspense, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Canvas, useFrame, useThree, type ThreeEvent } from '@react-three/fiber'
import { CameraControls, CameraControlsImpl, ContactShadows, Environment, Grid, Lightformer, Line, MeshReflectorMaterial, useGLTF } from '@react-three/drei'
import { Bloom, EffectComposer, Vignette } from '@react-three/postprocessing'
import * as THREE from 'three'
import { marginColor } from '@/data/project'
import { actuatorRows, drivenJoint, parentJoint, rowMargin, type RobotSpec, type SpecJoint } from '@/data/robots'
import { palette } from '@/lib/palette'
import type { LayerStates } from './layers'
import EmotionFace from './EmotionFace'
import type { Emotion } from './faceEmotions'

/** CAD frame (X, Y, Z-up, mm) → scene frame (X, Y-up, -Z). */
const cad = (x: number, y: number, z: number) => new THREE.Vector3(x, z, -y)

// Arm-only overlays (demo data): reach from the shoulder and motion extracted from the demo video.
const SHOULDER_Z_MM = 90
const REACH_MM = 400
const WAYPOINTS = [cad(229, 0, 102), cad(240, 35, 120), cad(236, 70, 80), cad(230, 80, 38)]
const TARGET = cad(230, 80, 15)

const FADED_OPACITY = 0.07

export interface FaceState {
  label: string
  preview: boolean
  sizeMm: [number, number] | null
  emotion: Emotion
  gaze: boolean
}

export interface GhostState {
  spec: RobotSpec
  url: string
  /** Parts with open corrections: drawn in amber in the ghost. */
  tint: string[]
}

export type StageCommand = { n: number; kind: 'fitRobot' | 'fitPart' | 'zoomIn' | 'zoomOut' }

/** A recorded motion (sim/capabilities.py `<id>.motion.json`): joint tracks in spec units, pelvis orientation. */
export interface MotionData {
  fps: number
  frames: number
  /** Joints that don't move in this clip, at their value. */
  static: Record<string, number>
  tracks: Record<string, number[]>
  /** Pelvis orientation per frame, (w, x, y, z) in the robot root frame, relative to the built pose. */
  root_quat: number[][]
}
export interface ReplayClock { t: number; playing: boolean; speed: number }
/** Replay: the stage plays `motion` itself, at the clock's time; the clock is shared with the controls. */
export interface ReplayState { motion: MotionData; clock: React.MutableRefObject<ReplayClock> }

export const motionDuration = (m: MotionData) => (m.frames - 1) / m.fps

export interface StageProps {
  spec: RobotSpec
  url: string
  layers: LayerStates
  selected: string | null
  onSelect: (part: string | null) => void
  colorByMargin: boolean
  /** Explode target, 0 (assembled, exact CAD positions) … 1 (fully exploded). The stage springs toward it. */
  explode: number
  autoRotate: boolean
  onInteract: () => void
  command: StageCommand
  onError: () => void
  /** The screen face, for robots with a display (or a head preview); null for none. */
  face?: FaceState | null
  /** Joint positions to move to (deg / mm), e.g. from an expression; the stage eases toward them. */
  pose?: Record<string, number> | null
  /** Stand the posed robot on the floor from its actual box (whole-body poses such as a squat). */
  groundPose?: boolean
  /** A recorded motion to play exactly, frame by frame (overrides `pose` while set). */
  replay?: ReplayState | null
  /** Imported designs: the original, drawn as a wireframe ghost behind the corrected design. */
  ghost?: GhostState | null
}

/* ------------------------------------------------------------------ model prep */

interface PartRig {
  label: string
  node: THREE.Object3D
  base: THREE.Vector3 // CAD position in the node's parent frame; restored exactly at explode 0
  offsetLocal: THREE.Vector3 // full-explode offset in the parent frame
  offsetWorldY: number // its scene-Y component, for keeping the model above the floor
  baseMinY: number
  baseMatrix: THREE.Matrix4 // CAD pose of the node in its parent frame (position, rotation, scale)
  joint: SpecJoint | undefined // the joint this part hangs from, for posing (expressions)
}

interface Prepared {
  /** Current joint positions (deg / mm), eased toward the requested pose. Empty = built pose. */
  q: Record<string, number>
  root: THREE.Group
  rigs: PartRig[]
  byLabel: Map<string, PartRig>
  labelOf: (o: THREE.Object3D) => string | null
  radius: number
  floorLift: number
  model: THREE.Object3D
  /** Whole-body turn about the pelvis (replay: bows, leans), in the parts' parent (CAD) frame; null = none. */
  rootTurn: THREE.Matrix4 | null
  /** Centre of the chain's root part (the pelvis), in the CAD frame: the pivot for `rootTurn`. */
  rootPivot: THREE.Vector3
  /** Keep the posed robot on the floor from its actual box (replay: squats, lifted feet), not the built pose. */
  floorFromPose: boolean
}

function prepare(scene: THREE.Group, spec: RobotSpec): Prepared {
  const root = new THREE.Group()
  const model = scene.clone(true)
  root.add(model)
  root.updateMatrixWorld(true)

  // Millimetres expected; a model exported in metres is scaled up.
  const size0 = new THREE.Box3().setFromObject(model).getSize(new THREE.Vector3())
  if (Math.max(size0.x, size0.y, size0.z) < 5) model.scale.multiplyScalar(1000)
  root.updateMatrixWorld(true)

  const labels = new Set(spec.parts.map(p => p.label))
  const layerOf = new Map(spec.parts.map(p => [p.label, p.layer]))
  const nodes = new Map<string, THREE.Object3D>()
  model.traverse(o => { if (labels.has(o.name) && !nodes.has(o.name)) nodes.set(o.name, o) })
  const labelOf = (obj: THREE.Object3D) => {
    for (let o: THREE.Object3D | null = obj; o; o = o.parent) if (nodes.get(o.name) === o) return o.name
    return null
  }

  // Satin finish; actuators read as machined metal.
  model.traverse(o => {
    const m = o as THREE.Mesh
    if (!m.isMesh) return
    const src = m.material as THREE.MeshStandardMaterial
    const label = labelOf(m)
    const metal = label ? layerOf.get(label) === 'actuators' || layerOf.get(label) === 'fasteners' : false
    const color = src.color?.clone() ?? new THREE.Color('#8a979e')
    // Near-white printed parts get a softer satin finish: a glossy clearcoat on them blows out under the bloom.
    const hsl = color.getHSL({ h: 0, s: 0, l: 0 })
    const light = !metal && hsl.l > 0.62
    const mat = new THREE.MeshPhysicalMaterial({
      color,
      roughness: metal ? 0.28 : light ? 0.58 : 0.42, metalness: metal ? 0.35 : light ? 0.02 : 0.08,
      clearcoat: light ? 0.18 : 0.6, clearcoatRoughness: light ? 0.6 : 0.35,
    })
    m.material = mat
    m.userData.part = label
    m.userData.baseColor = mat.color.clone()
    m.userData.light = light
    m.castShadow = true
    m.receiveShadow = true
  })

  const box = new THREE.Box3().setFromObject(model)
  const sphere = box.getBoundingSphere(new THREE.Sphere())
  const radius = Math.max(sphere.radius, 50)

  // Explode directions, in scene space.
  const centre = (o: THREE.Object3D) => new THREE.Box3().setFromObject(o).getCenter(new THREE.Vector3())
  const centres = new Map([...nodes].map(([l, n]) => [l, centre(n)]))
  const inJoints = new Set(spec.joints.flatMap(j => [j.parent, j.child]))
  const dirOf = new Map<string, THREE.Vector3>()
  const absolute = new Set<string>() // parts with an explicit explode_mm: their travel is not added to their parent's
  // Travel per level of the joint chain, from the typical part size rather than the whole robot's size:
  // a tall robot (legs, humanoid) has a long chain, and radius-sized steps stack into a thin column.
  const diag = [...nodes.values()].map(n => new THREE.Box3().setFromObject(n).getSize(new THREE.Vector3()).length()).sort((a, b) => a - b)
  const medianDiag = diag.length ? diag[Math.floor(diag.length / 2)] : radius * 0.3
  const step = THREE.MathUtils.clamp(medianDiag * 1.25, radius * 0.12, radius * 0.42)

  // Sided robots (legs, two arms): left and right halves also spread apart sideways, so they separate clearly.
  const sideCentre = (side: 'left' | 'right') => {
    const cs = spec.parts.filter(p => p.side === side && centres.has(p.label)).map(p => centres.get(p.label)!)
    return cs.length ? cs.reduce((a, b) => a.add(b), new THREE.Vector3()).divideScalar(cs.length) : null
  }
  const lc = sideCentre('left'), rc = sideCentre('right')
  const lateral = lc && rc && lc.distanceTo(rc) > radius * 0.05 ? lc.clone().sub(rc).normalize() : null
  const sideOf = new Map(spec.parts.map(p => [p.label, p.side ?? 'center']))
  for (const p of spec.parts) {
    const node = nodes.get(p.label)
    if (!node) continue
    const c = centres.get(p.label)!
    const tiny = (v: THREE.Vector3) => v.length() < radius * 0.02
    const pj = parentJoint(spec, p.label)
    const driven = p.layer === 'actuators' ? drivenJoint(spec, p) ?? pj : pj
    let len = step
    let dir: THREE.Vector3
    if (p.explode_mm !== undefined) absolute.add(p.label)
    if (p.explode_dir) {
      // 1. The spec's own direction, in the CAD frame (the frame of the part's parent node).
      const q = node.parent!.getWorldQuaternion(new THREE.Quaternion())
      dir = new THREE.Vector3(...p.explode_dir).applyQuaternion(q)
    } else if (driven && p.layer === 'actuators' && new THREE.Vector3(...driven.axis).lengthSq() > 0) {
      // 2a. An actuator slides out along the axis of the joint it drives, away from the assembly centre.
      const q = node.parent!.getWorldQuaternion(new THREE.Quaternion())
      dir = new THREE.Vector3(...driven.axis).normalize().applyQuaternion(q)
      const away = c.clone().sub(sphere.center)
      if (dir.dot(away) < 0 || (Math.abs(dir.dot(away)) < 1e-6 && dir.x + dir.y + dir.z < 0)) dir.negate()
      len = step * 1.3
    } else if (pj) {
      // 2b. Joint chain: the child moves away from its parent part (or from the joint origin).
      const pc = centres.get(pj.parent)
      dir = pc ? c.clone().sub(pc) : new THREE.Vector3()
      if (tiny(dir)) dir = c.clone().sub(node.parent!.localToWorld(new THREE.Vector3(...pj.origin_mm)))
      if (tiny(dir)) dir = c.clone().sub(sphere.center)
    } else if (inJoints.has(p.label)) {
      dir = new THREE.Vector3() // the chain's root part is the anchor and stays put
    } else {
      // 3. Loose part: away from the assembly centre.
      dir = c.clone().sub(sphere.center)
      len = step * 1.6
    }
    if (dir.lengthSq() > 1e-9) dir.normalize().multiplyScalar(len)
    else if (pj || !inJoints.has(p.label)) dir.set(0, len, 0)
    // Where a left or right half starts (its parent is on the centre line), push the whole half sideways.
    const side = sideOf.get(p.label)
    if (lateral && !p.explode_dir && (side === 'left' || side === 'right') && (!pj || sideOf.get(pj.parent) !== side)) {
      dir.addScaledVector(lateral, (side === 'left' ? 1 : -1) * step * 0.7)
    }
    // Spec 0.2: explode_mm is the part's own travel at full explode, along explode_dir or the derived direction.
    if (p.explode_mm !== undefined && dir.lengthSq() > 1e-9) dir.setLength(p.explode_mm)
    dirOf.set(p.label, dir)
  }

  // Children travel with their parent: offsets accumulate down the joint chain.
  const worldOffset = new Map<string, THREE.Vector3>()
  const resolve = (label: string, seen = new Set<string>()): THREE.Vector3 => {
    const done = worldOffset.get(label)
    if (done) return done
    const own = dirOf.get(label)?.clone() ?? new THREE.Vector3()
    const pj = parentJoint(spec, label)
    if (!absolute.has(label) && pj && !seen.has(pj.parent) && nodes.has(pj.parent)) own.add(resolve(pj.parent, new Set([...seen, label])))
    worldOffset.set(label, own)
    return own
  }

  // Keep the exploded robot roughly as wide as it is tall: if derived travel stacks the parts into a column
  // much taller than the robot is wide, squash the vertical part of that travel (explicit explode_mm is kept).
  for (const label of nodes.keys()) resolve(label)
  {
    const size = box.getSize(new THREE.Vector3())
    const width = Math.max(size.x, size.z)
    let up = 0, down = 0, side = 0
    for (const [label, o] of worldOffset) {
      if (absolute.has(label)) continue
      up = Math.max(up, o.y); down = Math.min(down, o.y); side = Math.max(side, Math.hypot(o.x, o.z))
    }
    const explodedH = size.y + up - down
    const explodedW = width + 2 * side
    const maxH = Math.max(size.y * 1.6, explodedW * 1.3)
    if (explodedH > maxH && up - down > 1e-6) {
      const k = Math.max(0, maxH - size.y) / (up - down)
      for (const [label, o] of worldOffset) if (!absolute.has(label)) o.y *= k
    }
  }

  const rigs: PartRig[] = []
  for (const [label, node] of nodes) {
    const w = resolve(label)
    const parent = node.parent!
    const a = parent.worldToLocal(new THREE.Vector3())
    const b = parent.worldToLocal(w.clone())
    rigs.push({
      label, node, base: node.position.clone(), offsetLocal: b.sub(a), offsetWorldY: w.y,
      baseMinY: new THREE.Box3().setFromObject(node).min.y,
      baseMatrix: new THREE.Matrix4().compose(node.position, node.quaternion, node.scale),
      joint: parentJoint(spec, label),
    })
  }
  // Parents before children, so posing can compose transforms down the joint tree in one pass.
  const depth = (l: string, seen = 0): number => { const j = parentJoint(spec, l); return j && seen < 64 ? 1 + depth(j.parent, seen + 1) : 0 }
  rigs.sort((a, b) => depth(a.label) - depth(b.label))
  // The chain's root (a joint parent that is never a child): its centre in its parent frame is the replay pivot.
  const children = new Set(spec.joints.map(j => j.child))
  const rootLabel = spec.joints.map(j => j.parent).find(l => !children.has(l) && nodes.has(l))
  const rootNode = rootLabel ? nodes.get(rootLabel)! : null
  const rootPivot = rootNode ? rootNode.parent!.worldToLocal(centre(rootNode)) : new THREE.Vector3()
  return { q: {}, root, rigs, byLabel: new Map(rigs.map(r => [r.label, r])), labelOf, radius, floorLift: -box.min.y,
    model, rootTurn: null, rootPivot, floorFromPose: false }
}

/** Put every part at explode amount `x` (0 = exact CAD pose) and keep the model on the floor. */
function applyExplode(prep: Prepared, x: number) {
  let minY = Infinity
  const posed = !!prep.rootTurn || Object.values(prep.q).some(v => Math.abs(v) > 1e-6)
  const chain = new Map<string, THREE.Matrix4>() // part label -> its joint-tree transform in the CAD frame
  const m = new THREE.Matrix4()
  for (const r of prep.rigs) {
    if (posed) {
      // Joint origins and axes are in the robot root frame (spec 0.2) = the parts' parent frame.
      const j = r.joint
      const base = () => prep.rootTurn?.clone() ?? new THREE.Matrix4()
      const t = j ? (chain.get(j.parent)?.clone() ?? base()) : base()
      const v = j ? prep.q[j.name] ?? 0 : 0
      if (j && v) {
        const axis = new THREE.Vector3(...j.axis).normalize()
        if (j.type === 'revolute') {
          const o = new THREE.Vector3(...j.origin_mm)
          t.multiply(m.makeTranslation(o.x, o.y, o.z))
            .multiply(new THREE.Matrix4().makeRotationAxis(axis, THREE.MathUtils.degToRad(v)))
            .multiply(new THREE.Matrix4().makeTranslation(-o.x, -o.y, -o.z))
        } else if (j.type === 'prismatic') {
          t.multiply(m.makeTranslation(axis.x * v, axis.y * v, axis.z * v))
        }
      }
      chain.set(r.label, t)
      t.clone().multiply(r.baseMatrix).decompose(r.node.position, r.node.quaternion, r.node.scale)
      if (x !== 0) r.node.position.addScaledVector(r.offsetLocal, x)
    } else {
      if (x === 0) r.node.position.copy(r.base)
      else r.node.position.copy(r.base).addScaledVector(r.offsetLocal, x)
      r.node.quaternion.setFromRotationMatrix(m.extractRotation(r.baseMatrix))
    }
    minY = Math.min(minY, r.baseMinY + r.offsetWorldY * x)
  }
  prep.root.position.y = Number.isFinite(minY) ? -minY : prep.floorLift
  prep.root.updateMatrixWorld(true)
  if (prep.floorFromPose) {
    // Lowest point of the robot as posed (a squat lowers it, a lifted foot doesn't): stand on that.
    const low = new THREE.Box3().setFromObject(prep.model).min.y
    prep.root.position.y -= low
    prep.root.updateMatrixWorld(true)
  }
}

const _qa = new THREE.Quaternion()
const _qb = new THREE.Quaternion()
const _m = new THREE.Matrix4()

/** Set the robot to the replay clock's frame: joints interpolated between frames, pelvis turn slerped. */
function applyReplay(prep: Prepared, replay: ReplayState, dt: number) {
  const c = replay.clock.current
  const mo = replay.motion
  const dur = motionDuration(mo)
  if (c.playing && dur > 0) c.t = (c.t + Math.min(dt, 0.1) * c.speed) % dur
  const f = Math.min(Math.max(c.t, 0) * mo.fps, mo.frames - 1)
  const i = Math.floor(f), u = f - i, k = Math.min(i + 1, mo.frames - 1)
  const q: Record<string, number> = { ...mo.static }
  for (const n in mo.tracks) { const v = mo.tracks[n]; q[n] = v[i] + (v[k] - v[i]) * u }
  prep.q = q
  const a = mo.root_quat[i], b = mo.root_quat[k]
  if (a && b) {
    _qa.set(a[1], a[2], a[3], a[0]).slerp(_qb.set(b[1], b[2], b[3], b[0]), u)
    const p = prep.rootPivot
    prep.rootTurn = new THREE.Matrix4().makeTranslation(p.x, p.y, p.z)
      .multiply(_m.makeRotationFromQuaternion(_qa)).multiply(new THREE.Matrix4().makeTranslation(-p.x, -p.y, -p.z))
  }
  prep.floorFromPose = true
}

/** World-space box of the whole robot, or one part, as it will be once the explode reaches `x`. */
function boxAt(prep: Prepared, x: number, part?: THREE.Object3D): THREE.Box3 {
  const saved = prep.rigs.map(r => r.node.position.clone())
  const savedY = prep.root.position.y
  applyExplode(prep, x)
  const box = new THREE.Box3().setFromObject(part ?? prep.root)
  prep.rigs.forEach((r, i) => r.node.position.copy(saved[i]))
  prep.root.position.y = savedY
  prep.root.updateMatrixWorld(true)
  return box
}

/* ------------------------------------------------------------------ the robot */

interface ModelProps extends Omit<StageProps, 'url' | 'autoRotate' | 'onInteract' | 'command' | 'onError'> {
  url: string
  explodeRef: React.MutableRefObject<number>
  onReady: (p: Prepared) => void
}

function RobotModel({ spec, url, layers, selected, onSelect, colorByMargin, explode, explodeRef, onReady, face, pose, groundPose, replay }: ModelProps) {
  const { scene } = useGLTF(url)
  const prep = useMemo(() => prepare(scene, spec), [scene, spec])
  const [hovered, setHovered] = useState<string | null>(null)
  const vel = useRef(0)
  const layerOfPart = useMemo(() => new Map(spec.parts.map(p => [p.label, p.layer])), [spec])
  const hiddenParts = useMemo(() => new Set(spec.parts.filter(p => p.hidden).map(p => p.label)), [spec])

  useEffect(() => { onReady(prep) }, [prep, onReady])

  // Colour, glow and torque-margin tint. Opacity is animated per frame below.
  useLayoutEffect(() => {
    const marginByPart = new Map<string, number>()
    for (const r of actuatorRows(spec)) { const m = rowMargin(r); if (r.part && m !== null) marginByPart.set(r.part, m) }
    prep.root.traverse(o => {
      const m = o as THREE.Mesh
      if (!m.isMesh || !m.userData.part) return
      const part = m.userData.part as string
      const ls = layers[layerOfPart.get(part)!]
      const mat = m.material as THREE.MeshPhysicalMaterial
      m.visible = (ls?.visible ?? true) && !hiddenParts.has(part)
      const mg = marginByPart.get(part)
      const tint = colorByMargin && mg !== undefined ? new THREE.Color(marginColor(mg)) : null
      const isAct = layerOfPart.get(part) === 'actuators'
      mat.color.copy(tint ?? m.userData.baseColor)
      mat.emissive.set(part === selected || part === hovered ? palette.teal : tint ?? (isAct ? palette.teal : '#000000'))
      // Light parts already sit near the bloom threshold, so they get a gentler highlight.
      const light = m.userData.light as boolean
      mat.emissiveIntensity = part === selected ? (light ? 0.1 : 1.1) : part === hovered ? (light ? 0.08 : 0.45) : tint ? 0.5 : isAct ? 0.12 : 0
    })
  }, [prep, spec, layers, selected, hovered, colorByMargin, layerOfPart, hiddenParts])

  useFrame((_, dt) => {
    // Explode: a critically damped spring toward the target, solved exactly per frame so it takes the
    // same real time at any frame rate (no overshoot, so parts never pass through each other).
    const d = Math.min(dt, 0.25)
    const w = 9.5 // natural frequency; ~0.6 s to settle
    const e0 = explodeRef.current - explode
    const v0 = vel.current
    const decay = Math.exp(-w * d)
    let x = explode + (e0 + (v0 + w * e0) * d) * decay
    vel.current = (v0 - w * (v0 + w * e0) * d) * decay
    if (Math.abs(x - explode) < 1e-4 && Math.abs(vel.current) < 1e-3) { x = explode; vel.current = 0 }
    explodeRef.current = x
    if (replay) applyReplay(prep, replay, dt)
    else {
    // Leaving a replay: the body turn and posed floor go; joints ease back to the requested pose below.
    prep.rootTurn = null
    prep.floorFromPose = !!groundPose && Object.keys(prep.q).length > 0
    // Ease joints toward the requested pose (expressions); exact at rest.
    const kq = 1 - Math.exp(-Math.min(dt, 0.1) * 7)
    for (const name of new Set([...Object.keys(prep.q), ...Object.keys(pose ?? {})])) {
      const target = pose?.[name] ?? 0
      const cur = prep.q[name] ?? 0
      const next = Math.abs(target - cur) < 1e-3 ? target : cur + (target - cur) * kq
      if (next === 0 && !pose?.[name]) delete prep.q[name]
      else prep.q[name] = next
    }
    }
    applyExplode(prep, x)

    // Fade: isolate dims everything but the selected part.
    const a = 1 - Math.exp(-dt * 10)
    prep.root.traverse(o => {
      const m = o as THREE.Mesh
      if (!m.isMesh || !m.userData.part) return
      const part = m.userData.part as string
      const ls = layers[layerOfPart.get(part)!]
      const target = (ls?.opacity ?? 1) * (selected && part !== selected ? FADED_OPACITY : 1)
      const mat = m.material as THREE.MeshPhysicalMaterial
      mat.opacity += (target - mat.opacity) * a
      if (Math.abs(target - mat.opacity) < 1e-3) mat.opacity = target
      const transparent = mat.opacity < 0.999
      if (transparent !== mat.transparent) { mat.transparent = transparent; mat.depthWrite = !transparent; mat.needsUpdate = true }
      m.castShadow = mat.opacity > 0.5
    })
  })

  const faceHost = face ? prep.byLabel.get(face.label)?.node ?? null : null
  return (
    <>
    {face && faceHost && <EmotionFace host={faceHost} emotion={face.emotion} gaze={face.gaze} sizeMm={face.sizeMm} preview={face.preview} />}
    <primitive
      object={prep.root}
      onClick={(e: ThreeEvent<MouseEvent>) => { e.stopPropagation(); onSelect(prep.labelOf(e.object)) }}
      onPointerOver={(e: ThreeEvent<PointerEvent>) => { e.stopPropagation(); setHovered(prep.labelOf(e.object)); document.body.style.cursor = 'pointer' }}
      onPointerOut={() => { setHovered(null); document.body.style.cursor = '' }}
    />
    </>
  )
}

/* ------------------------------------------------------------------ ghost of the original design */

function GhostModel({ ghost, explodeRef }: { ghost: GhostState; explodeRef: React.MutableRefObject<number> }) {
  const { scene } = useGLTF(ghost.url)
  const prep = useMemo(() => {
    const p = prepare(scene, ghost.spec)
    p.root.traverse(o => {
      const m = o as THREE.Mesh
      if (!m.isMesh) return
      m.raycast = () => {} // never picked: clicks go to the corrected design
      m.castShadow = false
      m.receiveShadow = false
      m.renderOrder = 3
    })
    return p
  }, [scene, ghost.spec])
  useLayoutEffect(() => {
    const tinted = new Set(ghost.tint)
    prep.root.traverse(o => {
      const m = o as THREE.Mesh
      if (!m.isMesh) return
      const hot = !!m.userData.part && tinted.has(m.userData.part as string)
      m.material = new THREE.MeshBasicMaterial({
        color: hot ? palette.warn : palette.tealPale, wireframe: true, transparent: true,
        opacity: hot ? 0.5 : 0.14, depthTest: false, depthWrite: false, toneMapped: false,
      })
    })
  }, [prep, ghost.tint])
  useFrame(() => applyExplode(prep, explodeRef.current))
  return <primitive object={prep.root} />
}

/* ------------------------------------------------------------------ camera */

/**
 * Frame a box from the current viewing angle (camera-controls' fitToBox would snap to an axis view,
 * and a bounding sphere leaves long, thin robots tiny). `fill` is the share of the view the box may use.
 */
function fitBox(c: CameraControlsImpl, box: THREE.Box3, fill: number, smooth: boolean) {
  const cam = c.camera as THREE.PerspectiveCamera
  const centre = box.getCenter(new THREE.Vector3())
  const dir = new THREE.Vector3().setFromSphericalCoords(1, c.polarAngle, c.azimuthAngle) // target → camera
  const right = new THREE.Vector3().crossVectors(new THREE.Vector3(0, 1, 0), dir).normalize()
  const up = new THREE.Vector3().crossVectors(dir, right).normalize()
  const tanV = Math.tan(THREE.MathUtils.degToRad(cam.fov / 2)) * fill
  const tanH = tanV * cam.aspect
  let dist = 0
  for (let i = 0; i < 8; i++) {
    const p = new THREE.Vector3(i & 1 ? box.max.x : box.min.x, i & 2 ? box.max.y : box.min.y, i & 4 ? box.max.z : box.min.z).sub(centre)
    const z = p.dot(dir) // toward the camera
    dist = Math.max(dist, z + Math.abs(p.dot(right)) / tanH, z + Math.abs(p.dot(up)) / tanV)
  }
  dist = THREE.MathUtils.clamp(dist, c.minDistance, c.maxDistance)
  const eye = centre.clone().addScaledVector(dir, dist)
  c.setLookAt(eye.x, eye.y, eye.z, centre.x, centre.y, centre.z, smooth)
}

function CameraRig({ prep, selected, autoRotate, onInteract, command, explode, pose, frontal }: {
  prep: Prepared | null; selected: string | null; autoRotate: boolean; onInteract: () => void; command: StageCommand; explode: number; pose?: Record<string, number> | null; frontal?: boolean
}) {
  const ref = useRef<CameraControlsImpl>(null)
  const dragging = useRef(false)

  const fitRobot = (smooth = true) => {
    const c = ref.current
    if (!c || !prep) return
    // Framed for where the explode is heading, not where the spring is now, so slow frames can't crop it.
    // The same for a whole-body pose: framed for the pose it is moving to.
    const q = prep.q, floor = prep.floorFromPose
    if (pose) { prep.q = { ...pose }; prep.floorFromPose = true }
    const box = boxAt(prep, explode)
    prep.q = q
    prep.floorFromPose = floor
    fitBox(c, box, pose ? 0.7 : 0.78, smooth)
  }
  const fitPart = (label: string) => {
    const c = ref.current
    const rig = prep?.byLabel.get(label)
    if (!c || !rig) return
    // Small parts get a minimum frame so their neighbours stay readable.
    const box = boxAt(prep!, explode, rig.node)
    const min = prep!.radius * 0.2
    const size = box.getSize(new THREE.Vector3())
    box.expandByVector(new THREE.Vector3(Math.max(0, min - size.x), Math.max(0, min - size.y), Math.max(0, min - size.z)).multiplyScalar(0.5))
    fitBox(c, box, 0.45, true)
  }

  // First view: three-quarter angle, then fit.
  useEffect(() => {
    const c = ref.current
    if (!c || !prep) return
    c.minDistance = prep.radius * 0.15
    c.maxDistance = prep.radius * 10
    // Faces read best from the front (CAD +X = scene +X, azimuth π/2); everything else from three-quarters.
    if (frontal) c.rotateTo(Math.PI * 0.4, Math.PI * 0.44, false)
    else c.rotateTo(Math.PI * 0.27, Math.PI * 0.36, false)
    fitRobot(false)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [prep])

  useEffect(() => {
    if (!prep) return
    if (selected) fitPart(selected)
    else fitRobot()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected, prep])

  useEffect(() => {
    const c = ref.current
    if (!command.n || !c) return
    if (command.kind === 'fitRobot') fitRobot()
    else if (command.kind === 'fitPart' && selected) fitPart(selected)
    else if (command.kind === 'zoomIn') c.dolly(c.distance * 0.22, true)
    else if (command.kind === 'zoomOut') c.dolly(-c.distance * 0.28, true)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [command])

  // Re-frame once an explode/assemble settles, so the whole robot stays in view.
  const lastExplode = useRef(0) // starts assembled, so an initial ?explode= also re-frames
  useEffect(() => {
    if (!prep || explode === lastExplode.current) return
    lastExplode.current = explode
    // Short debounce so dragging the slider doesn't restart the camera move every frame.
    const t = setTimeout(() => (selected ? fitPart(selected) : fitRobot()), 120)
    return () => clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [explode, prep])

  // A new whole-body pose: raised arms and long steps need more room.
  const lastPose = useRef(pose)
  useEffect(() => {
    if (!prep || pose === lastPose.current) return
    lastPose.current = pose
    if (!selected) fitRobot()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pose, prep])

  useFrame((_, dt) => {
    if (autoRotate && !dragging.current && ref.current) ref.current.rotate(dt * 0.1, 0, false)
  })

  return (
    <CameraControls ref={ref} makeDefault smoothTime={0.45} draggingSmoothTime={0.12}
      maxPolarAngle={Math.PI / 2 - 0.04}
      mouseButtons={{ left: CameraControlsImpl.ACTION.ROTATE, middle: CameraControlsImpl.ACTION.DOLLY, right: CameraControlsImpl.ACTION.TRUCK, wheel: CameraControlsImpl.ACTION.NONE }}
      onControlStart={() => { dragging.current = true; onInteract() }} onControlEnd={() => { dragging.current = false }} />
  )
}

/* ------------------------------------------------------------------ set dressing */

function ReachEnvelope({ opacity }: { opacity: number }) {
  return (
    <group position={cad(0, 0, SHOULDER_Z_MM)}>
      <mesh>
        <sphereGeometry args={[REACH_MM, 40, 12, 0, Math.PI * 2, 0, Math.PI / 2]} />
        <meshBasicMaterial color={palette.teal} wireframe transparent opacity={0.025 * opacity} depthWrite={false} toneMapped={false} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -SHOULDER_Z_MM + 0.6, 0]}>
        <ringGeometry args={[REACH_MM - 3, REACH_MM, 128]} />
        <meshBasicMaterial color={palette.teal} toneMapped={false} transparent opacity={0.9 * opacity} side={THREE.DoubleSide} />
      </mesh>
    </group>
  )
}

function Waypoints({ opacity }: { opacity: number }) {
  const curve = useMemo(() => new THREE.CatmullRomCurve3(WAYPOINTS).getPoints(64), [])
  return (
    <group>
      <Line points={curve} color={palette.warn} lineWidth={2.2} dashed dashSize={8} gapSize={6} transparent opacity={opacity} />
      {WAYPOINTS.map((p, i) => (
        <mesh key={i} position={p}>
          <sphereGeometry args={[5.5, 24, 24]} />
          <meshStandardMaterial color={palette.warn} emissive={palette.warn} emissiveIntensity={1.6} toneMapped={false} transparent opacity={opacity} />
        </mesh>
      ))}
      <mesh position={TARGET} castShadow>
        <boxGeometry args={[30, 30, 30]} />
        <meshPhysicalMaterial color={palette.warn} transparent opacity={0.4 * opacity} roughness={0.2} transmission={0.4} />
      </mesh>
    </group>
  )
}

function Floor({ radius }: { radius: number }) {
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.5, 0]} receiveShadow>
      <circleGeometry args={[radius, 96]} />
      <MeshReflectorMaterial
        resolution={1024} blur={[400, 120]} mixBlur={1} mixStrength={18} depthScale={0.8} minDepthThreshold={0.4}
        maxDepthThreshold={1.2} color="#05090b" metalness={0.6} roughness={0.85} mirror={0}
      />
    </mesh>
  )
}

/** Shown while a robot's GLB is not exported yet: a slow holographic placeholder on the floor. */
function Hologram({ size }: { size: number }) {
  const g = useRef<THREE.Group>(null)
  const ring = useRef<THREE.Mesh>(null)
  useFrame(({ clock }) => {
    const t = clock.getElapsedTime()
    if (g.current) g.current.rotation.y = t * 0.25
    if (ring.current) {
      const s = 1 + (t * 0.35 % 1) * 0.8
      ring.current.scale.setScalar(s)
      ;(ring.current.material as THREE.MeshBasicMaterial).opacity = 0.6 * (1 - (t * 0.35 % 1))
    }
  })
  return (
    <group>
      <group ref={g} position={[0, size * 0.62, 0]}>
        <mesh>
          <icosahedronGeometry args={[size * 0.26, 1]} />
          <meshBasicMaterial color={palette.teal} wireframe transparent opacity={0.35} toneMapped={false} />
        </mesh>
        <mesh>
          <icosahedronGeometry args={[size * 0.09, 0]} />
          <meshStandardMaterial color={palette.tealDeep} emissive={palette.teal} emissiveIntensity={1.4} toneMapped={false} />
        </mesh>
      </group>
      <mesh ref={ring} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.6, 0]}>
        <ringGeometry args={[size * 0.3, size * 0.31, 96]} />
        <meshBasicMaterial color={palette.teal} transparent opacity={0.5} toneMapped={false} side={THREE.DoubleSide} />
      </mesh>
    </group>
  )
}

class LoadBoundary extends Component<{ onError: () => void; children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  componentDidCatch() { this.props.onError() }
  render() { return this.state.failed ? null : this.props.children }
}

/** Fit the default camera to the placeholder when there is no model. */
function PlaceholderCamera({ size }: { size: number }) {
  const controls = useThree(s => s.controls) as unknown as CameraControlsImpl | null
  useEffect(() => {
    if (!controls) return
    controls.rotateTo(Math.PI * 0.27, Math.PI * 0.4, false)
    controls.fitToSphere(new THREE.Sphere(new THREE.Vector3(0, size * 0.18, 0), size * 1.05), false)
  }, [controls, size])
  return null
}

/* ------------------------------------------------------------------ stage */

export default function RobotStage(props: StageProps & { status: 'checking' | 'ready' | 'missing' }) {
  const { spec, url, layers, autoRotate, onInteract, command, status, onError } = props
  const [prep, setPrep] = useState<Prepared | null>(null)
  const explodeRef = useRef(0)
  const r = prep?.radius ?? 300
  const isArm = spec.morphology === 'arm'

  return (
    <Canvas shadows dpr={[1, 2]} camera={{ position: [620, 330, 560], fov: 34, near: 1, far: 40000 }}
      gl={{ antialias: true, toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.05 }}
      onPointerMissed={() => props.onSelect(null)}>
      <color attach="background" args={[palette.ink]} />
      <fog attach="fog" args={[palette.ink, r * 9, r * 20]} />

      {/* Studio: soft overhead panel, teal rim, cool fill. Procedural, so nothing downloads. */}
      <Environment resolution={256} frames={1}>
        <Lightformer form="rect" intensity={3} position={[0, 800, 0]} rotation-x={Math.PI / 2} scale={[900, 600, 1]} />
        <Lightformer form="rect" intensity={2.2} color={palette.teal} position={[-900, 300, -300]} rotation-y={Math.PI / 2} scale={[400, 900, 1]} />
        <Lightformer form="rect" intensity={1.2} position={[900, 200, 600]} rotation-y={-Math.PI / 3} scale={[600, 400, 1]} />
        <Lightformer form="ring" intensity={1.5} color={palette.tealPale} position={[0, 400, 900]} scale={300} />
      </Environment>
      <ambientLight intensity={0.15} />
      <directionalLight position={[r * 1.2, r * 3.6, r * 1.6]} intensity={1.6} castShadow shadow-mapSize={[2048, 2048]}
        shadow-camera-left={-r * 2.4} shadow-camera-right={r * 2.4} shadow-camera-top={r * 2.4} shadow-camera-bottom={-r * 2.4}
        shadow-camera-far={r * 12} shadow-bias={-0.0004} />
      <spotLight position={[-r * 2.4, r * 2, -r * 2]} angle={0.5} penumbra={1} intensity={4} color={palette.teal} distance={r * 10} decay={0} />

      {status === 'ready' && (
        <LoadBoundary key={url} onError={onError}>
          <Suspense fallback={null}>
            <RobotModel {...props} explodeRef={explodeRef} onReady={setPrep} />
            {props.ghost && <GhostModel ghost={props.ghost} explodeRef={explodeRef} />}
          </Suspense>
        </LoadBoundary>
      )}
      {status === 'missing' && <><Hologram size={260} /><PlaceholderCamera size={260} /></>}
      {isArm && status === 'ready' && layers.reach.visible && <ReachEnvelope opacity={layers.reach.opacity} />}
      {isArm && status === 'ready' && layers.waypoints.visible && <Waypoints opacity={layers.waypoints.opacity} />}

      <Floor radius={Math.max(r * 14, 1400)} />
      {layers.grid.visible && (
        <Grid args={[1600, 1600]} cellSize={20} sectionSize={100} cellColor="#0f1a1f" sectionColor="#1d3a42"
          cellThickness={0.6} sectionThickness={1} fadeDistance={Math.max(r * 8, 1600)} fadeStrength={2} infiniteGrid position={[0, 0.3, 0]} />
      )}
      <ContactShadows position={[0, 0.4, 0]} opacity={0.6} scale={r * 4.5} blur={2.6} far={r * 1.5} />

      <CameraRig prep={status === 'ready' ? prep : null} selected={props.selected} autoRotate={autoRotate} onInteract={onInteract} command={command} explode={props.explode} pose={props.groundPose ? props.pose : null} frontal={spec.morphology === 'head'} />

      <EffectComposer multisampling={4}>
        <Bloom intensity={0.9} luminanceThreshold={1} luminanceSmoothing={0.12} mipmapBlur radius={0.7} />
        <Vignette offset={0.25} darkness={0.75} />
      </EffectComposer>
    </Canvas>
  )
}
