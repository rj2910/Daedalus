import { useEffect, useMemo, useRef } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import * as THREE from 'three'
import { mergeVertices, toCreasedNormals } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'
import { screwShape } from '@/data/assembly'

// The same shape as tools/assembly/screwpics.py, which draws the pictures: change both together.
const SOCKET: Record<number, number> = { 2.5: 1.3, 3: 1.6, 4: 2.2, 5: 2.75 }, TEETH: Record<number, number> = { 2.5: 36, 3: 42, 4: 48, 5: 54 }
const TAU = 2 * Math.PI
type Ring = { r: number | ((th: number) => number); z: number }

function tube(rows: ((i: number) => [number, number, number])[], n: number, jump = 0) {
  const pos: number[] = [], idx: number[] = []
  for (const row of rows) for (let i = 0; i < n; i++) pos.push(...row(i))
  for (let r = 0; r + 1 + jump < rows.length; r++) for (let i = 0; i < n; i++) {
    const j = (i + 1) % n, s = i === n - 1 ? jump : 0                         // a helix closes onto its next turn
    const a = r * n + i, b = (r + s) * n + j, c = (r + 1 + s) * n + j, d = (r + 1) * n + i
    idx.push(a, d, c, a, c, b)
  }
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx)
  return g
}

function build(size: string, head: string, key: number) {
  const { d, length, csk, dk, k, pitch } = screwShape(size, head)
  const R = dk / 2, top = csk ? 0 : k, deep = csk ? 1.15 : SOCKET[d] ?? d / 2, teeth = TEETH[d] ?? 48, n = csk ? 144 : teeth * 6
  const hex = (th: number) => key / 2 / Math.cos((th % (Math.PI / 3)) - Math.PI / 6), rim = (key / Math.sqrt(3)) * 1.04, lip = (th: number) => Math.max(hex(th), rim)
  const knurl = (th: number) => R - 0.03 * R * (Math.abs((((th * teeth) / TAU) % 1) - 0.5) * 2) ** 1.4, c = 0.11 * d
  const rings: Ring[] = [
    { r: 0.005, z: top - deep - 0.28 * key }, { r: hex, z: top - deep }, { r: hex, z: top - 0.1 }, { r: lip, z: top },
    ...(csk
      ? [{ r: R - 0.12, z: top }, { r: R, z: top - 0.12 }, { r: R, z: top - 0.28 }, { r: d / 2 + 0.05, z: -k + 0.05 }, { r: d / 2 - 0.02, z: -k - 0.05 }]
      : [{ r: R - c, z: top }, { r: R - 0.033 * R, z: top - 0.95 * c }, { r: knurl, z: top - 1.35 * c }, { r: knurl, z: 1.2 * c }, { r: R - 0.033 * R, z: 0.75 * c }, { r: R - 0.09 * R, z: 0 }, { r: d / 2 + 0.1 * d, z: 0 }, { r: d / 2 - 0.02, z: -0.1 * d }]),
  ]
  const ring = (q: Ring, m: number) => (i: number): [number, number, number] => { const th = (i / m) * TAU, r = typeof q.r === 'number' ? q.r : q.r(th); return [r * Math.cos(th), r * Math.sin(th), q.z] }
  const z0 = csk ? -k - 0.05 : -0.1 * d, per = 24, m = 96, rows = []
  for (let u = -per; u <= ((length + z0) / pitch) * per + per; u++) rows.push((i: number): [number, number, number] => {
    const th = (i / m) * TAU, z = Math.min(z0, Math.max(-length, z0 - pitch * (u / per + th / TAU)))
    const phase = (z0 - z) / pitch - th / TAU, x = Math.abs(phase - Math.floor(phase) - 0.5) * pitch
    const t = Math.min(1, Math.max(0, (x - pitch / 16) / (pitch * 0.3125)))
    const fade = Math.min(1, Math.max(0, (z0 - z) / (1.3 * pitch) - 0.15))    // the thread fades in under the head
    const r = Math.min(d / 2 - 0.02 - 0.6134 * pitch * t * fade, d / 2 - 0.66 * pitch + Math.max(0, z + length))
    return [r * Math.cos(th), r * Math.sin(th), z]
  })
  const tip = d / 2 - 0.66 * pitch
  const thread = mergeVertices(tube(rows, m, per), 1e-4); thread.computeVertexNormals()
  return { parts: [toCreasedNormals(tube(rings.slice(0, 3).map(q => ring(q, n)), n), 0.45), toCreasedNormals(tube(rings.slice(2).map(q => ring(q, n)), n), 0.45), thread, toCreasedNormals(tube([{ r: tip, z: -length }, { r: 0.005, z: -length }].map(q => ring(q, m)), m), 0.45)], middle: (top - length) / 2 }
}

function Studio({ onReady }: { onReady: () => void }) {
  const frames = useRef(0)
  useFrame(() => { if (++frames.current === 3) onReady() })                    // the first frame can take seconds while the browser prepares
  const { gl, scene } = useThree()
  useEffect(() => {
    const pm = new THREE.PMREMGenerator(gl), room = new RoomEnvironment(), map = pm.fromScene(room, 0.03).texture
    scene.environment = map; room.dispose()
    return () => { scene.environment = null; map.dispose(); pm.dispose() }
  }, [gl, scene])
  return null
}

/** One screw to turn by hand, at the size it really is: all views share one scale, like the pictures. */
export default function Screw3D({ size, head, hex, onReady }: { size: string; head: string; hex: number; onReady: () => void }) {
  const { parts, middle } = useMemo(() => build(size, head, hex), [size, head, hex])
  useEffect(() => () => parts.forEach(g => g.dispose()), [parts])
  return (
    <Canvas dpr={[1, 2]} camera={{ position: [-36, 20, 38], fov: 19, near: 1, far: 300 }} gl={{ toneMappingExposure: 1.25 }}
      style={{ background: 'linear-gradient(#dfe4e8, #b9c1c7)', touchAction: 'pan-y' }} aria-label={`3D model of the ${size.replace(' x ', '×')} ${head} screw. Drag to turn it.`}>
      <Studio onReady={onReady} />
      <directionalLight position={[-20, 40, 30]} intensity={2} />
      <group rotation={[0, -Math.PI / 2, 0]}>
        {parts.map((g, i) => <mesh key={i} geometry={g} position={[0, 0, -middle]}><meshStandardMaterial color={i ? '#3a3d42' : '#0d0e10'} metalness={1} roughness={i ? 0.33 : 0.5} side={THREE.DoubleSide} /></mesh>)}
      </group>
      <OrbitControls enablePan={false} enableZoom={false} />
    </Canvas>
  )
}
