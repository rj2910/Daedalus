// Types and helpers for the Power in 3D section. Every number shown comes from portal/src/data/power3d/*.json, which
// tools/electrical/export_power3d.py writes from the electrical model (CI checks that it matches the model).
import { palette } from '@/lib/palette'

export type Status = 'pass' | 'marginal' | 'fail' | 'unknown'
export const STATUSES: Status[] = ['fail', 'marginal', 'unknown', 'pass']
export const STATUS_COLOR: Record<Status, string> = { pass: palette.done, marginal: palette.warn, fail: palette.bad, unknown: palette.muted }
export const STATUS_LABEL: Record<Status, string> = { pass: 'Pass', marginal: 'Marginal', fail: 'Fail', unknown: 'Unknown' }

export interface Finding {
  id: number; part: string; group: string; item: string; value: number | null; limit: number | null; margin: number | null
  target: number; status: Status; confidence: string; source: string; note: string
}
export interface Limit { v: number; label: string; source: string }
export interface MotorInfo { model: string; rated_a: number; peak_a: number | null; rated_nm: number; peak_nm: number; no_load_rad_s_48v: number; sheet: string }
export interface FeedInfo { name: string; motors: string[]; fuse_a: number; wire: string; supply?: string | null }
/** A leg-board supply pair: one fused pair from the power board to the pelvis leg board, feeding `feeds` from there. */
export interface SupplyInfo { name: string; feeds: string[]; fuse_a: number; wire: string; length_m: number }
export interface Index {
  generated_by: string; label: string; b3_note: string; pack_dt: number; motor_dt: number
  counts: Record<Status, number>
  limits: Record<'floor_v' | 'charge_v' | 'motor_max_v' | 'motor_min_v' | 'bel_off_v' | 'brake_on_v' | 'low_v' | 'main_fuse_a' | 'brake_r_ohm', Limit>
  loads: Record<string, { v: number; source: string }>
  motors: Record<string, MotorInfo>
  feeds: FeedInfo[]
  supplies?: SupplyInfo[]
  scenarios: { id: string; file: string }[]
}
type Num = number | null
export interface Pack { t: number[]; i_max: Num[]; i_mean: Num[]; i_min: Num[]; v_min: Num[]; v_max: Num[]; collapse: number[]; brake_a: Num[]; i12: Num[] }
export interface MotorSeries { i: Num[]; isup: Num[]; w: Num[]; tq: Num[]; ta: Num[]; v: Num[] }
export interface ScenEvent { t: number; label: string; detail: string }
export interface Scenario {
  id: string; label: string; kind: 'walk' | 'switch_on' | 'fall' | 'stop' | 'low'; source: string; note: string; t0_s: number; pack_dt?: number
  case: { name: string; ocv: number; cell: string; about: string; r_pack_mohm: number }
  pack: Pack; motor_t: number[]; motors: Record<string, MotorSeries>; feeds: Record<string, { i: Num[]; ip: Num[] }>
  /** Leg-board supply pairs: summed current of the feeds behind them, and the lowest voltage at the leg board. */
  supplies?: Record<string, { i: Num[]; ip: Num[]; v: Num[] }>
  relay: { t: number; state: 'closed' | 'open' | 'precharge' }[]; events: ScenEvent[]
  after?: { damping_w?: number; brake_a?: number; bus_v?: [number, number]; brake_capacity_a?: number; note?: string; inrush_a?: number; i_start_a?: number; energy_j?: number; tau_ms?: number; t_close_ms?: number }
  peak?: { v_max: number; brake_j: number }
}

/** The scenario menu: one button per scenario family, variants inside it. */
export const MENU: { id: string; label: string; variants: { id: string; label: string }[] }[] = [
  { id: 'walk', label: 'Normal S3a walk', variants: [{ id: 'walk_s3a_1.0', label: '1.0 m/s' }, { id: 'walk_s3a_1.5', label: '1.5 m/s' }] },
  { id: 'switch_on', label: 'Switch-on, pre-charge', variants: [{ id: 'switch_on', label: 'Pre-charge' }] },
  { id: 'fall', label: 'Fall, brake resistor', variants: [{ id: 'fall_accepting', label: 'Pack accepts charge' }, { id: 'fall_refusing', label: 'Pack refuses charge' }] },
  { id: 'stop', label: 'Emergency stop', variants: [{ id: 'stop', label: 'Stop' }] },
  { id: 'low', label: 'Cold or aged battery', variants: [{ id: 'low_cold', label: 'Cold, 40 V' }, { id: 'low_aged', label: 'Aged, 40 V' }, { id: 'floor_cold', label: 'Cold, 42 V floor' }] },
]
/** Playback speed each scenario starts at: the switch-on and the stop happen in milliseconds. */
export const START_SPEED: Record<string, number> = { switch_on: 0.1 }

/** Parts other than motors and feeds. Where they sit: the spec part with one of `labels`, else the first spec part whose name
 * matches `name`, else drawn at `fallback` (and said so). Build round 2 (#51) adds parts; they are found by these rules. */
export interface PartDef { key: string; label: string; labels: string[]; name?: RegExp; fallback?: string; optional?: boolean }
export const PARTS: PartDef[] = [
  { key: 'battery', label: 'Battery (12S P50B)', labels: ['battery'] },
  { key: 'main_fuse', label: 'Main fuse 50 A', labels: ['main_fuse'], name: /main fuse/i, fallback: 'battery' },
  { key: 'contactor', label: 'Motor relay (TE LEV100)', labels: ['contactor'], name: /motor relay/i },
  { key: 'coil_supply', label: 'Relay coil supply (DDR-15)', labels: ['coil_supply'], name: /coil supply|DDR-15/i, fallback: 'contactor' },
  { key: 'power_board', label: 'Power board: pre-charge, feeds, bus', labels: ['power_board'], name: /^power board/i, fallback: 'electronics_tray' },
  { key: 'brake_resistor', label: 'Brake resistor', labels: ['brake_resistor'], name: /brake resistor/i, fallback: 'power_board' },
  { key: 'converter_12v', label: '12 V converter (Bel), servos', labels: ['servo_converter_12v', 'converter_12v_servo'], name: /\bBel\b|SQE48|12 V servo/i, fallback: 'power_board' },
  { key: 'converter_6v', label: '6 V finger converter (Pololu)', labels: ['converter_6v'], name: /Pololu|6 V finger|D42V110/i, fallback: 'power_board' },
  { key: 'computer', label: 'Computer and bus adapters', labels: ['compute'], name: /^compute/i },
  { key: 'leg_board', label: 'Pelvis leg board', labels: ['leg_board', 'pelvis_leg_board'], name: /leg (power )?board/i, optional: true },
  { key: 'cable_drum', label: 'Waist cable drum', labels: ['cable_drum', 'waist_cable_drum'], name: /cable drum/i, optional: true },
]

export const motorNode = (m: string) => `actuator_${m}`
/** Joints a route crosses → the model part whose centre the drawn route passes through. */
export const jointNode = (j: string) => (j === 'waist_pitch' || j === 'waist_roll' ? 'waist_cross' : `actuator_${j}`)

export const worst = (fs: Finding[]): Status | null => (fs.length ? fs.reduce<Status>((w, f) => (STATUSES.indexOf(f.status) < STATUSES.indexOf(w) ? f.status : w), 'pass') : null)

export function fmt(x: number | null | undefined, digits = 1, unit = ''): string {
  if (x === null || x === undefined || !Number.isFinite(x)) return 'not modelled'
  return `${x.toFixed(digits)}${unit ? ' ' + unit : ''}`
}

/** Load colour: dim teal at rest, amber at the rated current, red at twice it and above. */
export function loadColor(ratio: number | null): string {
  if (ratio === null) return '#3a454b'
  const stops: [number, string][] = [[0, '#13414b'], [0.5, palette.teal], [1, palette.warn], [2, palette.bad]]
  const r = Math.max(0, ratio)
  for (let k = 1; k < stops.length; k++) {
    if (r <= stops[k][0]) return mix(stops[k - 1][1], stops[k][1], (r - stops[k - 1][0]) / (stops[k][0] - stops[k - 1][0]))
  }
  return palette.bad
}
/** Torque room (available ÷ asked): red under 1.2, amber under 2, green from 2. */
export function roomColor(room: number | null): string {
  if (room === null) return '#3a454b'
  return room < 1.2 ? palette.bad : room < 2 ? palette.warn : palette.done
}
function mix(a: string, b: string, t: number): string {
  const pa = [1, 3, 5].map(i => parseInt(a.slice(i, i + 2), 16)), pb = [1, 3, 5].map(i => parseInt(b.slice(i, i + 2), 16))
  return '#' + pa.map((v, i) => Math.round(v + (pb[i] - v) * Math.min(1, Math.max(0, t))).toString(16).padStart(2, '0')).join('')
}

export const torqueRoom = (tq: number | null, ta: number | null) => (tq === null || ta === null ? null : Math.abs(tq) < 1e-6 ? null : ta / Math.abs(tq))
export const at = <T,>(a: T[] | undefined, k: number): T | null => (a && a.length ? a[Math.min(Math.max(k, 0), a.length - 1)] : null)

export function relayState(s: Scenario, t: number) {
  let st = s.relay[0]?.state ?? 'closed'
  for (const r of s.relay) if (t >= r.t) st = r.state
  return st
}
export const duration = (s: Scenario) => {
  const dt = s.pack_dt ?? 0.01
  const last = s.pack.t.length ? s.pack.t[s.pack.t.length - 1] + dt : 0
  const ev = s.events.reduce((m, e) => Math.max(m, e.t), 0)
  return s.kind === 'stop' ? Math.max(last, ev + 0.05) : last
}
/** Index of the bin that holds time t (bins of dt from 0); the small offset keeps 2.51 / 0.01 in bin 251. */
export const frame = (t: number, dt: number) => Math.floor(t / dt + 1e-6)
