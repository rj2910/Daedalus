// Demo data for the first portal build. Every number here is illustrative, not a measured result.

export type StageStatus = 'done' | 'active' | 'pending'
export type GroupId = 'understand' | 'design' | 'build' | 'train'

export interface Stage { id: string; name: string; group: GroupId }
export interface Group { id: GroupId; name: string; path: string; checkpoint: string }

export const GROUPS: Group[] = [
  { id: 'understand', name: 'Understand', path: '/describe', checkpoint: 'Confirm the spec' },
  { id: 'design', name: 'Design', path: '/design', checkpoint: 'Approve design + cost' },
  { id: 'build', name: 'Build', path: '/build', checkpoint: 'Assemble + calibrate' },
  { id: 'train', name: 'Train & deploy', path: '/train', checkpoint: 'Approve the real trial' },
]

export const STAGES: Stage[] = [
  { id: 'talk', name: 'Talk → spec', group: 'understand' },
  { id: 'video', name: 'Video → task', group: 'understand' },
  { id: 'cad', name: 'CAD design', group: 'design' },
  { id: 'actuators', name: 'Actuators', group: 'design' },
  { id: 'sim', name: 'Sim model', group: 'design' },
  { id: 'print', name: 'Print kit', group: 'build' },
  { id: 'wiring', name: 'Parts & wiring', group: 'build' },
  { id: 'policy', name: 'Policy training', group: 'train' },
  { id: 'sim2real', name: 'Sim-to-real', group: 'train' },
  { id: 'deploy', name: 'Deploy', group: 'train' },
]

export interface SpecField { key: string; label: string; value: string }

export const INITIAL_SPEC: SpecField[] = [
  { key: 'task', label: 'Task', value: 'Sort small parts from a tray into two bins' },
  { key: 'payload', label: 'Payload', value: '0.25 kg' },
  { key: 'reach', label: 'Reach', value: '300 mm' },
  { key: 'precision', label: 'Precision', value: '± 3 mm' },
  { key: 'cycle', label: 'Cycle time', value: '6 s per part' },
  { key: 'workspace', label: 'Workspace', value: 'Bench, 600 × 400 mm' },
  { key: 'gripper', label: 'Gripper', value: '2-finger parallel' },
  { key: 'budget', label: 'Budget', value: '$350' },
]

export interface ChatMessage { from: 'assistant' | 'user'; text: string }

export const INITIAL_CHAT: ChatMessage[] = [
  { from: 'assistant', text: 'Hi! What should your robot do? Describe the task in your own words.' },
  { from: 'user', text: 'I want a small arm on my bench that picks screws and washers out of a tray and drops them into two bins.' },
  { from: 'assistant', text: 'Got it: a sorting task. How heavy is the heaviest part, and how far apart are the tray and the bins?' },
  { from: 'user', text: 'Under 250 grams. Everything fits within about 30 cm of the arm.' },
  { from: 'assistant', text: 'Thanks. I have filled in the spec on the right. Upload a short phone video of you doing the sort, and I will extract the motion.' },
]

export const ASSISTANT_FOLLOWUPS = [
  'Noted. I updated the spec. Anything else about speed, precision or budget?',
  'Understood. Once the video is in, confirm the spec to move on to design.',
  'Good detail. I will keep that in mind when choosing the arm template.',
]

// Actuator sizing: required torque comes from simulating the demo motion with the payload.
export interface Actuator {
  joint: string
  part: string | null // CAD part label the motor maps to in the 3D model
  requiredNm: number
  motor: string
  ratedNm: number
}

export const ACTUATORS: Actuator[] = [
  { joint: 'Base yaw', part: 'actuator_base_yaw', requiredNm: 0.5, motor: 'Serial bus servo · 20 kg·cm', ratedNm: 1.96 },
  { joint: 'Shoulder', part: 'actuator_shoulder_pitch', requiredNm: 2.13, motor: 'Serial bus servo · 30 kg·cm', ratedNm: 2.94 },
  { joint: 'Elbow', part: 'actuator_elbow_pitch', requiredNm: 1.1, motor: 'Serial bus servo · 20 kg·cm', ratedNm: 1.96 },
  { joint: 'Wrist', part: 'actuator_wrist_pitch', requiredNm: 0.35, motor: 'Serial bus servo · 6 kg·cm', ratedNm: 0.59 },
  { joint: 'Gripper', part: null, requiredNm: 0.3, motor: 'Serial bus servo · 6 kg·cm', ratedNm: 0.59 },
]

export const MARGIN_TARGET = 1.5
export const margin = (a: Actuator) => a.ratedNm / a.requiredNm
export const marginColor = (m: number) => (m >= MARGIN_TARGET ? '#8FDCCF' : m >= 1.2 ? '#F5B454' : '#F06464')

export interface PrintPart { part: string; label: string; qty: number; grams: number; hours: number }

export const PRINT_PARTS: PrintPart[] = [
  { part: 'base_plate', label: 'Base plate', qty: 1, grams: 95, hours: 4.1 },
  { part: 'turntable', label: 'Turntable', qty: 1, grams: 70, hours: 3.2 },
  { part: 'shoulder_bracket', label: 'Shoulder bracket', qty: 1, grams: 60, hours: 2.8 },
  { part: 'link_upper', label: 'Upper link', qty: 1, grams: 48, hours: 2.3 },
  { part: 'link_forearm', label: 'Forearm', qty: 1, grams: 36, hours: 1.9 },
  { part: 'link_wrist', label: 'Wrist link', qty: 1, grams: 12, hours: 0.7 },
  { part: 'gripper_palm', label: 'Gripper palm', qty: 1, grams: 14, hours: 0.8 },
  { part: 'finger_left', label: 'Finger', qty: 2, grams: 5, hours: 0.4 },
]

export interface Hardware { item: string; qty: number; unitUsd: number }

export const HARDWARE: Hardware[] = [
  { item: 'Serial bus servo · 30 kg·cm', qty: 1, unitUsd: 32 },
  { item: 'Serial bus servo · 20 kg·cm', qty: 2, unitUsd: 24 },
  { item: 'Serial bus servo · 6 kg·cm', qty: 2, unitUsd: 12 },
  { item: 'Servo bus driver board', qty: 1, unitUsd: 15 },
  { item: 'Raspberry Pi 5 (4 GB)', qty: 1, unitUsd: 60 },
  { item: '12 V 5 A power supply', qty: 1, unitUsd: 14 },
  { item: 'Slewing bearing, 80 mm', qty: 1, unitUsd: 11 },
  { item: 'M3 screws + heat inserts kit', qty: 1, unitUsd: 9 },
  { item: 'PLA filament (≈ 0.4 kg)', qty: 1, unitUsd: 8 },
]

export const WIRING_STEPS = [
  'Daisy-chain the five servos on one bus cable, base first',
  'Connect the bus to the driver board, then the driver to the Pi over USB',
  'Power the driver from the 12 V supply; the Pi from its own USB-C supply',
  'Set servo IDs 1–5 with the setup script before mounting',
  'Route cables through the turntable hole, leaving slack for ±170° of base yaw',
]

export const HARDWARE_TOTAL = HARDWARE.reduce((s, h) => s + h.qty * h.unitUsd, 0)
