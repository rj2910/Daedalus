// Assembly guide of the streamlined humanoid. assembly.json is written by tools/assembly/render.py from the CAD; pictures and video sit in public/assembly.
import raw from './assembly.json'

export interface Screw { size: string; head: string; count: number; key: number; torque: number }
export interface AssemblyStep { chapter: string; title: string; text: string; check: string; times: number; start: number; screws: Screw[]; note?: string | null }

export const GUIDE = raw as { seconds: number; steps: AssemblyStep[] }
const base = `${import.meta.env.BASE_URL}assembly/`
export const VIDEO = `${base}assembly.mp4`
export const POSTER = `${base}poster.jpg`
export const picture = (i: number) => `${base}${String(i + 1).padStart(2, '0')}.jpg`
export const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`

export const CHAPTERS = [...new Set(GUIDE.steps.map(s => s.chapter))].map(name => {
  const steps = GUIDE.steps.map((s, i) => ({ ...s, i })).filter(s => s.chapter === name)
  return { name, steps, start: steps[0].start }
})

// every screw of the robot, both sides counted
export const SCREWS = (() => {
  const m = new Map<string, { size: string; head: string; key: number; count: number; torques: Set<number> }>()
  for (const s of GUIDE.steps) for (const q of s.screws) {
    const k = `${q.size}|${q.head}`
    const r = m.get(k) ?? { size: q.size, head: q.head, key: q.key, count: 0, torques: new Set<number>() }
    r.count += q.count * s.times; r.torques.add(q.torque); m.set(k, r)
  }
  const n = (z: string) => z.slice(1).split(' x ').map(Number)
  return [...m.values()].sort((a, b) => n(a.size)[0] - n(b.size)[0] || n(a.size)[1] - n(b.size)[1] || a.head.localeCompare(b.head))
})()
export const SCREW_TOTAL = SCREWS.reduce((s, r) => s + r.count, 0)

// standard sizes: ISO 4762 (cap head) and ISO 10642 (countersunk), in mm
const SIZES: Record<string, { dk: number; k: number; pitch: number }> = {
  '2.5': { dk: 4.5, k: 2.5, pitch: 0.45 }, '3': { dk: 5.5, k: 3, pitch: 0.5 }, '4': { dk: 7, k: 4, pitch: 0.7 }, '5': { dk: 8.5, k: 5, pitch: 0.8 },
}
export function screwShape(size: string, head: string) {
  const [d, n] = size.slice(1).split(' x ')
  const csk = head === 'countersunk'
  return { d: Number(d), length: Number(n), csk, standard: csk ? 'ISO 10642' : 'ISO 4762', ...(csk ? { dk: 6, k: 1.7, pitch: 0.5 } : SIZES[d]), img: `${base}screws/M${d}x${n}${csk ? '-csk' : ''}.jpg` }
}
export const stepsUsing = (size: string, head: string) => GUIDE.steps.flatMap((s, i) => (s.screws.some(q => q.size === size && q.head === head) ? [i + 1] : []))

export const TOOLS = [
  'Hexagon keys: 2, 2.5, 3 and 4 mm',
  'A long 3 mm key, at least 150 mm, for the hip screws',
  'A short 3 mm key for the elbow',
  'Torque wrench, 0.5 to 10 N·m',
  'Small press or vice with soft jaws, for bearings and bushings',
  'Pliers for the shaft clips',
  'Medium-strength thread lock and a paint marker',
  'A stand or hoist rated for at least 60 kg, and a second person',
]

// said plainly to the reader: what the drawings do not settle yet
export const OPEN_ITEMS = [
  'No robot has been built from this guide yet. The pictures and the video are computer drawings of the design, and each part was checked on the computer for a clear way in.',
  'Fingers are shown in place only. How they are held and driven is still being designed.',
  'Wiring is now in the steps: one step per cable group, following the wiring plan below and the cables list, with the 45 cable clips drawn where the list puts them. Cable lengths, slack loops and clip places are worked out from the CAD; the tension and slack of each run are checked on the first robot.',
  'The servo hubs are drawn with a 25-tooth spline that matches the STS3250 sheet (25 teeth, 5.9 mm); try one on a real servo before cutting them all. The tightening values are ours, kept under the published figures for class 12.9 screws in steel threads; no maker publishes values for tapped 7075 aluminium, for heat-set inserts in PA12-CF, or an installation tension for these 3M belts, so check all three on the bench before you build.',
]
