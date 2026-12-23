import { motion } from 'motion/react'
import { Cpu } from 'lucide-react'
import { cn } from '@/lib/utils'
import { palette } from '@/lib/palette'
import { CALIBRATION_STEPS, TRAINING_CURVE } from '@/data/project'
import { useProject } from '@/data/ProjectContext'
import { Checkpoint, GlowPill, PageHeader, Panel, PanelTitle, Stat } from '@/components/kit'
import { Page, Stagger } from '@/components/motion'
import { entryFor } from '@/data/robotEntries'

/** Success rate in randomized simulation vs. training steps, drawn in on load. */
function TrainingChart() {
  const W = 720, H = 300, L = 44, R = 18, T = 18, B = 36
  const maxStep = TRAINING_CURVE[TRAINING_CURVE.length - 1].step
  const x = (s: number) => L + (s / maxStep) * (W - L - R)
  const y = (v: number) => T + (1 - v / 100) * (H - T - B)
  const d = TRAINING_CURVE.map((p, i) => `${i ? 'L' : 'M'}${x(p.step)},${y(p.success)}`).join(' ')
  const area = `${d} L${x(maxStep)},${y(0)} L${L},${y(0)} Z`
  const last = TRAINING_CURVE[TRAINING_CURVE.length - 1]
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img" aria-label={`Simulated success rate rises to ${last.success}% by ${last.step}k steps`}>
      <defs>
        <linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={palette.teal} stopOpacity="0.35" /><stop offset="1" stopColor={palette.teal} stopOpacity="0" /></linearGradient>
        <linearGradient id="stroke" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor={palette.tealDeep} /><stop offset="1" stopColor={palette.tealPale} /></linearGradient>
      </defs>
      {[0, 25, 50, 75, 100].map(v => (
        <g key={v}>
          <line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke={palette.line} />
          <text x={L - 10} y={y(v) + 4} textAnchor="end" fontSize="11" fill={palette.muted} fontFamily="JetBrains Mono Variable">{v}%</text>
        </g>
      ))}
      <line x1={L} x2={W - R} y1={y(90)} y2={y(90)} stroke={palette.done} strokeDasharray="4 6" />
      <text x={W - R} y={y(90) - 8} textAnchor="end" fontSize="11" fill={palette.done}>90% check</text>
      {TRAINING_CURVE.filter((_, i) => i % 2 === 0).map(p => (
        <text key={p.step} x={x(p.step)} y={H - 10} textAnchor="middle" fontSize="11" fill={palette.muted} fontFamily="JetBrains Mono Variable">{p.step}k</text>
      ))}
      <motion.path d={area} fill="url(#area)" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.9, duration: 0.8 }} />
      <motion.path d={d} fill="none" stroke="url(#stroke)" strokeWidth="3" strokeLinejoin="round" strokeLinecap="round"
        initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.6, ease: [0.22, 1, 0.36, 1], delay: 0.2 }} />
      <motion.circle cx={x(last.step)} cy={y(last.success)} r="6" fill={palette.tealPale} initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ delay: 1.7 }}
        style={{ filter: `drop-shadow(0 0 8px ${palette.teal})` }} />
    </svg>
  )
}

// Where training stands for the streamlined humanoid. Each line names its source; nothing here is a sample.
const KNOSSOS = 'https://github.com/rj2910/knossos', THESEUS = 'https://github.com/rj2910/theseus'
const STREAMLINED_STATUS: { what: string; detail: string; src: { label: string; url: string } }[] = [
  { what: 'Walking in the clips today', detail: 'A planned-step (ZMP) walker with balance feedback; nothing learned. Stays up at 0.5 m/s, falls at 0.8 m/s.', src: { label: 'knossos', url: KNOSSOS } },
  { what: 'Learned walking, in simulation', detail: 'Policies trained with PPO in MuJoCo MJX on randomised models, then checked sim-to-sim in plain MuJoCo. S1 walks 1.0 m/s and passes 9 of 9 sim-to-sim variants. S3a is the walking policy chosen to go forward.', src: { label: 'knossos', url: KNOSSOS } },
  { what: 'On the robot', detail: 'The runtime runs the policy at 50 Hz and sends motor commands at 1 kHz, with failsafes for stale sensors, joint limits, tilt and lost heartbeat. Not run on hardware yet: the robot is not built.', src: { label: 'theseus', url: THESEUS } },
  { what: 'Computer', detail: 'Not chosen yet. The Build page’s example is an NVIDIA Jetson Orin Nano Super Developer Kit; the policy is exported as ONNX.', src: { label: 'Build: Not chosen yet', url: `${import.meta.env.BASE_URL}build#parts` } },
]

function StreamlinedStatus() {
  return (
    <Panel className="p-6">
      <PanelTitle hint="From the training and runtime repos">Streamlined humanoid: where training stands</PanelTitle>
      <ul className="divide-y divide-line">
        {STREAMLINED_STATUS.map(s => (
          <li key={s.what} className="grid gap-1 py-3 text-sm md:grid-cols-[14rem_1fr_auto] md:gap-6">
            <p className="font-medium">{s.what}</p>
            <p className="text-muted-foreground">{s.detail}</p>
            <a href={s.src.url} target={s.src.url.startsWith('http') ? '_blank' : undefined} rel="noopener noreferrer" className="text-teal hover:underline">{s.src.label}</a>
          </li>
        ))}
      </ul>
    </Panel>
  )
}

export default function TrainPage() {
  const { groupStatus, robot } = useProject()
  const streamlined = robot === 'humanoid_streamlined'
  const locked = groupStatus('train') === 'pending'
  const last = TRAINING_CURVE[TRAINING_CURVE.length - 1]
  return (
    <Page>
      <PageHeader eyebrow="04 · Train & deploy" title="Learn in sim, prove it for real"
        subtitle="The policy learns from your video, then practises in thousands of randomized simulations. A short calibration on your robot closes the gap to reality."
        right={locked ? <GlowPill tone="warn">Unlocks after the build checkpoint</GlowPill> : <GlowPill>Ready to train</GlowPill>} />

      {streamlined && <StreamlinedStatus />}
      <p className="text-sm text-muted-foreground">
        <span className="font-medium text-warn">Sample: </span>
        {robot === 'arm' ? 'the numbers below show how training will be reported for the bench arm. They are illustrative, not a training result.'
          : `the numbers below are an illustrative sample for the bench arm, not a result for the ${entryFor(robot).label}.`}
      </p>

      <Stagger className="grid grid-cols-2 gap-6 md:grid-cols-4" delay={0.1}>
        <Stat value={last.success} unit="%" label="Success in randomized simulation" />
        <Stat value={last.step} unit="k" label="Training steps" />
        <Stat value={4} label="Calibration steps on your robot" />
        <Stat value={10} label="Real trial runs before approval" />
      </Stagger>

      <div className="grid gap-6 lg:grid-cols-[1.5fr_1fr]">
        <Panel className="p-6">
          <PanelTitle hint="Sample curve">Policy training</PanelTitle>
          <p className="-mt-2 mb-4 text-sm text-muted-foreground">Imitation from your video, then reinforcement learning with randomized friction, mass and lighting.</p>
          <TrainingChart />
        </Panel>

        <div className="flex flex-col gap-6">
          <Panel className={cn('p-6', locked && 'opacity-60')}>
            <PanelTitle>Sim-to-real calibration</PanelTitle>
            <ol className="relative space-y-5 before:absolute before:left-[11px] before:top-2 before:h-[calc(100%-16px)] before:w-px before:bg-line">
              {CALIBRATION_STEPS.map((s, i) => (
                <motion.li key={s.name} className="relative flex gap-4" initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.2 + i * 0.08 }}>
                  <span className="relative z-10 grid size-6 shrink-0 place-items-center rounded-full border border-teal/40 bg-ink font-mono text-[11px] text-teal">{i + 1}</span>
                  <div>
                    <p className="text-sm font-medium">{s.name}</p>
                    <p className="text-xs text-muted-foreground">{s.detail}</p>
                  </div>
                </motion.li>
              ))}
            </ol>
          </Panel>
          <Panel className="flex items-center gap-4 p-5">
            <span className="grid size-11 place-items-center rounded-xl border border-teal/40 bg-teal/10"><Cpu className="size-5 text-teal" /></span>
            <div>
              <p className="font-display text-sm font-semibold">Deploy target</p>
              <p className="text-sm text-muted-foreground">Bench arm sample: Raspberry Pi 5 · policy exported as ONNX</p>
            </div>
          </Panel>
        </div>
      </div>

      <Checkpoint group="train" detail="Watch 10 real trial runs, then approve to put the robot to work." />
    </Page>
  )
}
