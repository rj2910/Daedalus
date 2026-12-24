import { useEffect, useMemo, useRef, type MutableRefObject } from 'react'
import { Canvas, useFrame, useThree, type ThreeEvent } from '@react-three/fiber'
import { Billboard, OrbitControls, useGLTF } from '@react-three/drei'
import * as THREE from 'three'
import { parts as SPEC_PARTS } from '../../../../spec/examples/humanoid_streamlined.robot.json'
import { FEEDS } from '@/data/humanoidWiring'
import { palette } from '@/lib/palette'
import {
  PARTS, STATUS_COLOR, at, frame, jointNode, loadColor, motorNode, relayState, roomColor, torqueRoom, worst,
  type Finding, type Index, type Scenario,
} from './data'

export const GLB_URL = `${import.meta.env.BASE_URL}models/humanoid_streamlined.glb`
export type ColorBy = 'load' | 'room' | 'status'
export interface Placement { node: string | null; on: string | null }
export interface Layout { placed: Record<string, Placement>; approximate: string[] }

interface SceneProps {
  scen: Scenario | null
  index: Index
  findingsByPart: Map<string, Finding[]>
  clock: MutableRefObject<{ t: number }>
  colorBy: ColorBy
  reduced: boolean
  selected: string | null
  onSelect: (key: string | null) => void
  showMarkers: boolean
  active: boolean
  onLayout: (l: Layout) => void
}

type Kind = 'pack' | 'supply' | 'feed' | 'branch' | 'brake' | 'bus12' | 'static'
interface PathDef {
  id: string; kind: Kind; part: string; points: THREE.Vector3[]; approx: boolean
  /** Current (A) at this moment, signed (negative: back towards the battery); null: not modelled. */
  current: (s: Scenario, kp: number, km: number, t: number) => number | null
}

const DOMAIN: Record<Kind, string> = { pack: palette.tealPale, supply: palette.teal, feed: palette.teal, branch: palette.teal, brake: palette.bad, bus12: palette.warn, static: '#5c6b73' }
const RADIUS: Record<Kind, number> = { pack: 6, supply: 4.8, feed: 3.4, branch: 2.8, brake: 4, bus12: 2.6, static: 2 }

/* ------------------------------------------------------------------ model */

interface Loaded { root: THREE.Object3D; centre: (name: string) => THREE.Vector3 | null; radius: number; mid: THREE.Vector3; motorMats: Map<string, THREE.MeshStandardMaterial>; meshPart: Map<THREE.Object3D, string> }

function useRobot(index: Index): Loaded {
  const { scene } = useGLTF(GLB_URL)
  return useMemo(() => {
    const root = scene.clone(true)
    const size0 = new THREE.Box3().setFromObject(root).getSize(new THREE.Vector3())
    if (Math.max(size0.x, size0.y, size0.z) < 5) root.scale.multiplyScalar(1000)
    root.updateMatrixWorld(true)
    const ghost = new THREE.MeshStandardMaterial({ color: '#6f9aa4', transparent: true, opacity: 0.1, depthWrite: false, roughness: 0.6, metalness: 0.1 })
    const solid = new THREE.MeshStandardMaterial({ color: '#2a3c43', roughness: 0.5, metalness: 0.2, transparent: true, opacity: 0.85 })
    const electronics = new Set(SPEC_PARTS.filter(p => (p as { layer?: string }).layer === 'electronics').map(p => p.label))
    const motorMats = new Map<string, THREE.MeshStandardMaterial>()
    const meshPart = new Map<THREE.Object3D, string>()
    for (const m of Object.keys(index.motors)) {
      const node = root.getObjectByName(motorNode(m))
      if (!node) continue
      const mat = new THREE.MeshStandardMaterial({ color: '#13414b', roughness: 0.35, metalness: 0.3, emissive: '#000000' })
      motorMats.set(m, mat)
      node.traverse(o => { if ((o as THREE.Mesh).isMesh) { (o as THREE.Mesh).material = mat; meshPart.set(o, `motor:${m}`) } })
    }
    root.traverse(o => {
      const mesh = o as THREE.Mesh
      if (!mesh.isMesh || meshPart.has(mesh)) return
      let label: string | null = null
      for (let p: THREE.Object3D | null = mesh; p && !label; p = p.parent) if (electronics.has(p.name)) label = p.name
      mesh.material = label ? solid : ghost
      if (!label) mesh.raycast = () => {}           // clicks go through the shell to the motors and markers
      mesh.castShadow = mesh.receiveShadow = false
    })
    const box = new THREE.Box3().setFromObject(root)
    const sphere = box.getBoundingSphere(new THREE.Sphere())
    const cache = new Map<string, THREE.Vector3 | null>()
    const centre = (name: string) => {
      if (!cache.has(name)) {
        const n = root.getObjectByName(name)
        cache.set(name, n ? new THREE.Box3().setFromObject(n).getCenter(new THREE.Vector3()) : null)
      }
      return cache.get(name)!?.clone() ?? null
    }
    return { root, centre, radius: sphere.radius, mid: sphere.center.clone(), motorMats, meshPart }
  }, [scene, index])
}

/** Where each non-motor part is: its own model part, or drawn at another one (said so in the part list). */
function placeParts(has: (n: string) => boolean): Record<string, Placement> {
  const out: Record<string, Placement> = {}
  const resolve = (key: string, depth = 0): Placement => {
    if (out[key]) return out[key]
    const def = PARTS.find(p => p.key === key)
    if (!def) return { node: has(key) ? key : null, on: null }
    let node = def.labels.find(has) ?? null
    if (!node && def.name) node = SPEC_PARTS.find(p => def.name!.test((p as { name?: string }).name ?? '') && has(p.label))?.label ?? null
    if (node) return (out[key] = { node, on: null })
    if (def.fallback && depth < 4) {
      const f = PARTS.find(p => p.key === def.fallback) ? resolve(def.fallback, depth + 1) : { node: has(def.fallback) ? def.fallback : null, on: null }
      return (out[key] = { node: f.node, on: def.fallback })
    }
    return (out[key] = { node: null, on: null })
  }
  PARTS.forEach(p => resolve(p.key))
  return out
}

/* ------------------------------------------------------------------ paths */

function buildPaths(L: Loaded, placed: Record<string, Placement>, index: Index): PathDef[] {
  const pos = (key: string) => { const p = placed[key]; return p?.node ? L.centre(p.node) : null }
  const paths: PathDef[] = []
  const chain = (...pts: (THREE.Vector3 | null)[]) => pts.filter((p, i, a): p is THREE.Vector3 => !!p && !a.slice(0, i).some(q => q && q.distanceTo(p) < 1))
  const board = pos('power_board'), battery = pos('battery')
  const off = (s: Scenario, t: number) => relayState(s, t) === 'open'
  const add = (p: PathDef) => { if (p.points.length >= 2) paths.push(p) }
  add({ id: 'pack', kind: 'pack', part: 'battery', approx: true, points: chain(battery, pos('main_fuse'), pos('contactor'), board),
    current: (s, kp, _km, t) => (off(s, t) ? 0 : at(s.pack.i_mean, kp)) })
  // Not placed in the model yet: drawn as a short stub beside the power board (the part list says so).
  const brakeAt = placed.brake_resistor?.on && board ? board.clone().add(new THREE.Vector3(0, L.radius * 0.03, L.radius * 0.09)) : pos('brake_resistor')
  add({ id: 'brake', kind: 'brake', part: 'brake_resistor', approx: true, points: chain(board, brakeAt),
    current: (s, kp, _km, t) => (s.kind === 'stop' && off(s, t) ? s.after?.brake_a ?? null : at(s.pack.brake_a, kp)) })
  add({ id: 'computer', kind: 'static', part: 'computer', approx: true, points: chain(battery, pos('computer')), current: () => null })
  add({ id: 'coil', kind: 'static', part: 'coil_supply', approx: true, points: chain(battery, pos('coil_supply'), pos('contactor')), current: () => null })
  const c12 = pos('converter_12v'), c6 = pos('converter_6v')
  for (const tgt of ['actuator_neck_yaw', 'actuator_wrist_roll_left', 'actuator_wrist_roll_right'])
    add({ id: `bus12:${tgt}`, kind: 'bus12', part: 'converter_12v', approx: true, points: chain(board, c12, L.centre(tgt)),
      current: (s, kp, _km, t) => (s.kind === 'stop' && off(s, t) ? 0 : at(s.pack.i12, kp)) })
  for (const tgt of ['palm_left', 'palm_right'])
    add({ id: `bus6:${tgt}`, kind: 'static', part: 'converter_6v', approx: true, points: chain(board, c6, L.centre(tgt)), current: () => null })

  const legBoard = pos('leg_board')
  const ROUTES = FEEDS as { feed: string; crossings?: { joint: string }[] }[]
  const stopped = (s: Scenario, t: number) => s.kind === 'stop' && off(s, t)
  // Leg-board supply pairs (the model's network): power board -> the waist joints their CAD route crosses -> the leg board.
  const supplied = new Set<string>()
  if (legBoard) (index.supplies ?? []).forEach((sp, n) => {
    const route = ROUTES.find(r => r.feed === sp.name)
    const spread = new THREE.Vector3((n - ((index.supplies?.length ?? 1) - 1) / 2) * 9, 0, 0)
    const via = (route?.crossings ?? []).map(c => L.centre(jointNode(c.joint))).filter((p): p is THREE.Vector3 => !!p).map(p => p.add(spread))
    add({ id: `supply:${sp.name}`, kind: 'supply', part: `supply:${sp.name}`, approx: !route, points: chain(board, ...via, legBoard.clone().add(spread)),
      current: (s, _kp, km, t) => (stopped(s, t) ? null : at(s.supplies?.[sp.name]?.i, km)) })
    sp.feeds.forEach(f => supplied.add(f))
  })
  index.feeds.forEach((f, n) => {
    const route = ROUTES.find(r => r.feed === f.name)
    const spread = new THREE.Vector3(((n % 4) - 1.5) * 5, 0, (Math.floor(n / 4) - 1.5) * 5)   // keeps a bundle's feeds apart
    const via = (route?.crossings ?? []).map(c => L.centre(jointNode(c.joint))).filter((p): p is THREE.Vector3 => !!p).map(p => p.add(spread))
    // A feed behind a supply pair starts at the leg board; the others at the power board.
    const start = chain(supplied.has(f.name) && legBoard ? legBoard : board)
    const motors = f.motors.map(m => L.centre(motorNode(m)))
    if (f.motors.length === 1) {
      add({ id: `feed:${f.name}`, kind: 'feed', part: `feed:${f.name}`, approx: !route, points: chain(...start, ...via, motors[0]),
        current: (s, _kp, km, t) => (stopped(s, t) ? null : at(s.feeds[f.name]?.i, km)) })
      return
    }
    const ok = motors.filter((p): p is THREE.Vector3 => !!p)
    if (!ok.length) return
    const midM = ok.reduce((a, b) => a.clone().add(b), new THREE.Vector3()).divideScalar(ok.length)
    const last = via.length ? via[via.length - 1] : start[start.length - 1] ?? midM
    const y = last.clone().lerp(midM, 0.6)
    add({ id: `feed:${f.name}`, kind: 'feed', part: `feed:${f.name}`, approx: !route, points: chain(...start, ...via, y),
      current: (s, _kp, km, t) => (stopped(s, t) ? null : at(s.feeds[f.name]?.i, km)) })
    f.motors.forEach((m, j) => add({ id: `branch:${m}`, kind: 'branch', part: `motor:${m}`, approx: true, points: chain(y, motors[j]),
      current: (s, _kp, km, t) => (stopped(s, t) ? null : at(s.motors[m]?.isup, km)) }))
  })
  return paths
}

/* ------------------------------------------------------------------ flows */

const pulseSpeed = (a: number) => 60 * Math.sqrt(Math.abs(a))          // mm per second shown, from the simulated current
const pulseSize = (a: number) => Math.min(12, 3 + 1.4 * Math.sqrt(Math.abs(a)))

function Flows({ paths, scen, clock, reduced, selected }: { paths: PathDef[]; scen: Scenario | null; clock: MutableRefObject<{ t: number }>; reduced: boolean; selected: string | null }) {
  const curves = useMemo(() => paths.map(p => {
    const c = new THREE.CatmullRomCurve3(p.points, false, 'centripetal')
    const len = c.getLength()
    const lut = c.getSpacedPoints(96), tan = Array.from({ length: 97 }, (_, i) => c.getTangentAt(i / 96))
    return { c, len, lut, tan, n: Math.max(3, Math.min(14, Math.round(len / 45))) }
  }), [paths])
  const tubes = useMemo(() => curves.map((cv, i) => {
    const r = RADIUS[paths[i].kind]
    return { core: new THREE.TubeGeometry(cv.c, Math.max(16, Math.round(cv.len / 12)), r, 6, false), halo: new THREE.TubeGeometry(cv.c, Math.max(16, Math.round(cv.len / 12)), r * 2.6, 6, false) }
  }), [curves, paths])
  useEffect(() => () => tubes.forEach(t => { t.core.dispose(); t.halo.dispose() }), [tubes])
  const coreMats = useRef<THREE.MeshBasicMaterial[]>([]), haloMats = useRef<THREE.MeshBasicMaterial[]>([])
  const total = curves.reduce((s, c) => s + (reduced ? 2 : c.n), 0)
  const inst = useRef<THREE.InstancedMesh>(null)
  const phase = useRef<number[]>([])
  const dummy = useMemo(() => new THREE.Object3D(), [])
  const col = useMemo(() => new THREE.Color(), [])
  const last = useRef(clock.current.t)
  const up = useMemo(() => new THREE.Vector3(0, 1, 0), [])

  useFrame(() => {
    const m = inst.current
    if (!m) return
    const t = clock.current.t
    const dt = Math.max(-0.5, Math.min(0.5, t - last.current))
    last.current = t
    const kp = scen ? frame(t, scen.pack_dt ?? 0.01) : 0, km = scen ? frame(t, 0.02) : 0
    let k = 0
    curves.forEach((cv, i) => {
      const p = paths[i]
      const a = scen ? p.current(scen, kp, km, t) : null
      const mag = a === null ? 0 : Math.abs(a)
      const sel = selected !== null && (p.part === selected || p.id === selected)
      const cm = coreMats.current[i], hm = haloMats.current[i]
      if (cm && hm) {
        cm.opacity = a === null ? (p.kind === 'static' ? 0.35 : 0.18) : 0.55 + Math.min(0.45, mag / 30)
        hm.opacity = a === null ? 0 : Math.min(0.35, 0.04 + mag / 60) + (sel ? 0.15 : 0)
        cm.color.set(sel ? '#ffffff' : DOMAIN[p.kind])
      }
      const neg = a !== null && a < 0
      col.set(neg ? palette.warn : p.kind === 'bus12' ? palette.warn : p.kind === 'brake' ? palette.bad : palette.tealPale)
      if (reduced) {                        // two still arrows per path, pointing with the current, sized by it
        for (const f of [0.35, 0.75]) {
          const j = Math.round(f * 96)
          dummy.position.copy(cv.lut[j])
          const dir = cv.tan[j].clone().multiplyScalar(neg ? -1 : 1)
          dummy.quaternion.setFromUnitVectors(up, dir)
          const s = mag < 0.05 ? 0 : pulseSize(mag) * 1.6
          dummy.scale.set(s, s * 1.8, s)
          dummy.updateMatrix()
          m.setMatrixAt(k, dummy.matrix); m.setColorAt(k, col); k++
        }
        return
      }
      const ph = (phase.current[i] = ((phase.current[i] ?? 0) + (neg ? -1 : 1) * pulseSpeed(mag) * dt / cv.len) % 1)
      for (let q = 0; q < cv.n; q++) {
        let f = (q / cv.n + ph) % 1
        if (f < 0) f += 1
        const x = f * 96, j = Math.floor(x)
        dummy.position.copy(cv.lut[j]).lerp(cv.lut[Math.min(96, j + 1)], x - j)
        const s = mag < 0.05 ? 0 : pulseSize(mag)
        dummy.scale.setScalar(s)
        dummy.quaternion.identity()
        dummy.updateMatrix()
        m.setMatrixAt(k, dummy.matrix); m.setColorAt(k, col); k++
      }
    })
    m.count = k
    m.instanceMatrix.needsUpdate = true
    if (m.instanceColor) m.instanceColor.needsUpdate = true
  })

  return (
    <group>
      {tubes.map((g, i) => (
        <group key={paths[i].id}>
          <mesh geometry={g.core} renderOrder={2} raycast={() => {}}>
            <meshBasicMaterial ref={el => { if (el) coreMats.current[i] = el }} color={DOMAIN[paths[i].kind]} transparent opacity={0.6} depthWrite={false} depthTest={false} />
          </mesh>
          <mesh geometry={g.halo} renderOrder={1} raycast={() => {}}>
            <meshBasicMaterial ref={el => { if (el) haloMats.current[i] = el }} color={DOMAIN[paths[i].kind]} transparent opacity={0.1} depthWrite={false} depthTest={false} blending={THREE.AdditiveBlending} />
          </mesh>
        </group>
      ))}
      <instancedMesh key={`${total}-${reduced}`} ref={inst} args={[undefined, undefined, Math.max(1, total)]} renderOrder={3} raycast={() => {}} frustumCulled={false}>
        {reduced ? <coneGeometry args={[1, 1, 10]} /> : <sphereGeometry args={[1, 10, 8]} />}
        <meshBasicMaterial toneMapped={false} depthWrite={false} depthTest={false} transparent opacity={0.95} />
      </instancedMesh>
    </group>
  )
}

/* ------------------------------------------------------------------ motors, markers */

function MotorTint({ L, scen, clock, colorBy, findingsByPart, index, selected }: { L: Loaded; scen: Scenario | null; clock: MutableRefObject<{ t: number }>; colorBy: ColorBy; findingsByPart: Map<string, Finding[]>; index: Index; selected: string | null }) {
  const c = useMemo(() => new THREE.Color(), [])
  useFrame(({ clock: rc }) => {
    const t = clock.current.t
    const km = scen ? frame(t, 0.02) : 0
    const stopped = !!scen && scen.kind === 'stop' && relayState(scen, t) === 'open'
    L.motorMats.forEach((mat, m) => {
      const s = scen?.motors[m]
      let hex: string
      if (colorBy === 'status') {
        const w = worst(findingsByPart.get(`motor:${m}`) ?? [])
        hex = w ? STATUS_COLOR[w] : '#3a454b'
      } else if (!s || stopped) hex = '#3a454b'
      else if (colorBy === 'load') { const i = at(s.i, km); hex = loadColor(i === null ? null : i / index.motors[m].rated_a) }
      else hex = roomColor(torqueRoom(at(s.tq, km), at(s.ta, km)))
      c.set(hex)
      mat.color.copy(c)
      const glow = selected === `motor:${m}` ? 0.55 + 0.25 * Math.sin(rc.elapsedTime * 5) : 0.28
      mat.emissive.copy(c).multiplyScalar(glow)
    })
  })
  return null
}

function Markers({ spots, findingsByPart, selected, onSelect, scale }: { spots: { key: string; at: THREE.Vector3 }[]; findingsByPart: Map<string, Finding[]>; selected: string | null; onSelect: (k: string) => void; scale: number }) {
  return (
    <group>
      {spots.map(s => {
        const w = worst(findingsByPart.get(s.key) ?? [])
        if (!w) return null
        const sel = selected === s.key
        return (
          <Billboard key={s.key} position={s.at}>
            <mesh renderOrder={5} scale={scale * (sel ? 1.6 : 1)} onClick={(e: ThreeEvent<MouseEvent>) => { e.stopPropagation(); onSelect(s.key) }}>
              <circleGeometry args={[1, 20]} />
              <meshBasicMaterial color={STATUS_COLOR[w]} depthTest={false} transparent opacity={0.95} toneMapped={false} />
            </mesh>
            <mesh renderOrder={4} scale={scale * (sel ? 2.3 : 1.45)} raycast={() => {}}>
              <ringGeometry args={[0.78, 1, 24]} />
              <meshBasicMaterial color={sel ? '#ffffff' : '#030405'} depthTest={false} transparent opacity={0.9} />
            </mesh>
          </Billboard>
        )
      })}
    </group>
  )
}

function Fit({ L }: { L: Loaded }) {
  const { camera, controls } = useThree() as unknown as { camera: THREE.PerspectiveCamera; controls: { target: THREE.Vector3; update: () => void } | null }
  useEffect(() => {
    const r = L.radius
    const dir = new THREE.Vector3(1, 0.22, 0.8).normalize().multiplyScalar(r * 3.1)
    camera.position.copy(L.mid).add(dir)
    camera.near = r / 100; camera.far = r * 40
    camera.updateProjectionMatrix()
    if (controls) { controls.target.copy(L.mid); controls.update() }
  }, [L, camera, controls])
  return null
}

function World(props: SceneProps) {
  const { index, scen, clock, findingsByPart, selected, onSelect, onLayout } = props
  const L = useRobot(index)
  const placed = useMemo(() => placeParts(n => !!L.root.getObjectByName(n)), [L])
  const paths = useMemo(() => buildPaths(L, placed, index), [L, placed, index])
  useEffect(() => onLayout({ placed, approximate: paths.filter(p => p.approx).map(p => p.id) }), [placed, paths, onLayout])
  const spots = useMemo(() => {
    const out: { key: string; at: THREE.Vector3 }[] = []
    const lift = new THREE.Vector3(0, L.radius * 0.035, 0)
    for (const def of PARTS) { const p = placed[def.key]; const c = p?.node ? L.centre(p.node) : null; if (c) out.push({ key: def.key, at: c.add(lift).add(new THREE.Vector3(p.on ? L.radius * 0.04 : 0, 0, 0)) }) }
    for (const m of Object.keys(index.motors)) { const c = L.centre(motorNode(m)); if (c) out.push({ key: `motor:${m}`, at: c.add(lift).add(lift) }) }
    for (const p of paths) if (p.kind === 'feed' || p.kind === 'supply') { const c = new THREE.CatmullRomCurve3(p.points, false, 'centripetal'); out.push({ key: p.part, at: c.getPointAt(p.kind === 'supply' ? 0.5 : 0.72) }) }
    return out
  }, [L, placed, paths, index])
  const click = (e: ThreeEvent<MouseEvent>) => {
    const k = L.meshPart.get(e.object)
    if (k) { e.stopPropagation(); onSelect(k) }
  }
  return (
    <>
      <primitive object={L.root} onClick={click} />
      <Flows paths={paths} scen={scen} clock={clock} reduced={props.reduced} selected={selected} />
      <MotorTint L={L} scen={scen} clock={clock} colorBy={props.colorBy} findingsByPart={findingsByPart} index={index} selected={selected} />
      {props.showMarkers && <Markers spots={spots} findingsByPart={findingsByPart} selected={selected} onSelect={onSelect} scale={L.radius * 0.011} />}
      <Fit L={L} />
    </>
  )
}

export default function PowerScene(props: SceneProps) {
  return (
    <Canvas frameloop={props.active ? 'always' : 'never'} dpr={[1, 1.5]} gl={{ antialias: true, powerPreference: 'high-performance' }}
      camera={{ position: [900, 400, 800], fov: 32, near: 5, far: 30000 }} onPointerMissed={() => props.onSelect(null)}>
      <color attach="background" args={[palette.ink]} />
      <ambientLight intensity={0.55} />
      <directionalLight position={[600, 1200, 800]} intensity={1.4} />
      <directionalLight position={[-800, 400, -600]} intensity={0.6} color={palette.teal} />
      <World {...props} />
      <OrbitControls makeDefault enableDamping enablePan={false} minDistance={200} maxDistance={6000} />
    </Canvas>
  )
}
