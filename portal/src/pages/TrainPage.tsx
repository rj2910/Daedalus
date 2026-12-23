import { ExternalLink } from 'lucide-react'
import { useProject } from '@/data/ProjectContext'
import { entryFor } from '@/data/robotEntries'
import { Checkpoint, GlowPill, PageHeader, Panel, PanelTitle, Stat } from '@/components/kit'
import { Page, Stagger } from '@/components/motion'

// Where training stands, per robot. Every figure is read from the README it links to; a robot with no training run
// shows no figures. Simulation results only: no robot has been built or run on hardware yet.

// knossos, the training repo: the S3a run folder, pinned to the commit its figures were read from (23 Dec 2026).
const S3A = 'https://github.com/rj2910/knossos/blob/399b8e4be37db4b8134cfaef957798575072b052/training/locomotion/results/2026-12-22-humanoid-streamlined-rtx4090-s3a/README.md'
const S3A_SIM2SIM = `${S3A}#on-icarus-v030-23-dec`
const S3A_PUSH = `${S3A}#full-push-test-with-the-motor-limits-capped_pushjson-from-capped_pushpy`
const S3A_DEPLOY = `${S3A}#deploy-checks-22-23-dec-mac-no-pods`
const KNOSSOS = 'https://github.com/rj2910/knossos'
const THESEUS = 'https://github.com/rj2910/theseus'

interface Line { what: string; detail: string; src: { label: string; url: string } }

const S3A_LINES: Line[] = [
  { what: 'Training', detail: 'Brax PPO, walk_k1 skill, with the real motor limits and the ankle cranks capped at 52.5 N·m. About 403M steps in about 66 min on one RTX 4090 (about $2.18 of cloud GPU).', src: { label: 'S3a README', url: S3A } },
  { what: 'Sim-to-sim', detail: '9 of 9 variants walk the 21 s course in plain MuJoCo on the full model (soft contacts, 85 % motor strength, low friction, a shove, 20 ms delay and more), also re-checked on icarus v0.3.0.', src: { label: 'Sim-to-sim', url: S3A_SIM2SIM } },
  { what: 'Push test', detail: 'With the crank cap: 960 of 990 pushes survived (100 to 400 N, six weights from 46.0 to 47.2 kg). Every push up to 300 N, and every front and back push, stays up.', src: { label: 'Push test', url: S3A_PUSH } },
  { what: 'Top speed', detail: '1.42 m/s at a 1.5 m/s command.', src: { label: 'Deploy checks', url: S3A_DEPLOY } },
  { what: 'Deploy checks', detail: 'On theseus’s runtime (MuJoCo backend): ONNX export, parity with training, and the minos contract pass; 10 s at 1.0 m/s and the 21 s course run with no faults.', src: { label: 'Deploy checks', url: S3A_DEPLOY } },
  { what: 'Misses', detail: 'The final eval’s episode length is 980 against a 990 mark, and its velocity error 0.173 m/s against a 0.15 mark.', src: { label: 'S3a README', url: S3A } },
]

const RUNTIME_LINES: Line[] = [
  { what: 'On the robot', detail: 'The runtime runs the policy at 50 Hz and sends motor commands at 1 kHz, with failsafes for stale sensors, joint limits, tilt and a lost heartbeat.', src: { label: 'theseus', url: THESEUS } },
  { what: 'Walking in the clips', detail: 'The clips on Design use the planned-step (ZMP) walker, nothing learned: it stays up at 0.5 m/s and falls at 0.8 m/s.', src: { label: 'knossos', url: KNOSSOS } },
  { what: 'Computer', detail: 'Not chosen yet. The Build page’s example is an NVIDIA Jetson Orin Nano Super Developer Kit.', src: { label: 'Build: Not chosen yet', url: `${import.meta.env.BASE_URL}build#parts` } },
]

function Lines({ lines }: { lines: Line[] }) {
  return (
    <ul className="divide-y divide-line">
      {lines.map(s => (
        <li key={s.what} className="grid gap-1 py-3 text-sm md:grid-cols-[11rem_1fr_auto] md:gap-6">
          <p className="font-medium">{s.what}</p>
          <p className="text-muted-foreground">{s.detail}</p>
          <a href={s.src.url} target={s.src.url.startsWith('http') ? '_blank' : undefined} rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-teal hover:underline">{s.src.label}{s.src.url.startsWith('http') && <ExternalLink className="size-3" />}</a>
        </li>
      ))}
    </ul>
  )
}

function StreamlinedTraining() {
  return (
    <>
      <Stagger className="grid grid-cols-2 gap-6 md:grid-cols-4" delay={0.1}>
        <Stat value={9} unit="/ 9" label="Sim-to-sim variants that walk" />
        <Stat value={960} unit="/ 990" label="Pushes survived, crank cap on" />
        <Stat value={1.42} decimals={2} unit="m/s" label="Top speed at a 1.5 m/s command" />
        <Stat value={403} unit="M" label="Training steps, about 66 min on one GPU" />
      </Stagger>
      <Panel className="p-6">
        <PanelTitle hint={<GlowPill tone="warn">Simulation results, not yet on hardware</GlowPill>}>Walking policy S3a: the one chosen to go forward</PanelTitle>
        <Lines lines={S3A_LINES} />
      </Panel>
      <Panel className="p-6">
        <PanelTitle hint="Not built yet">Deploy</PanelTitle>
        <Lines lines={RUNTIME_LINES} />
      </Panel>
    </>
  )
}

export default function TrainPage() {
  const { groupStatus, robot } = useProject()
  const locked = groupStatus('train') === 'pending'
  const streamlined = robot === 'humanoid_streamlined'
  return (
    <Page>
      <PageHeader eyebrow="04 · Train & deploy" title="Learn in sim, prove it for real"
        subtitle="The policy learns to walk in thousands of randomised simulations, is checked in other simulators and with pushes, then is exported to the robot’s runtime. A short calibration on the robot closes the gap to reality."
        right={locked ? <GlowPill tone="warn">Unlocks after the build checkpoint</GlowPill> : <GlowPill>Ready to train</GlowPill>} />

      {streamlined ? <StreamlinedTraining /> : (
        <Panel className="p-6">
          <PanelTitle>{entryFor(robot).label}: not trained yet</PanelTitle>
          <p className="text-sm text-muted-foreground">
            There is no training run for this robot, so this page shows no figures for it. The streamlined humanoid is the
            robot being trained: pick it on Design to see its results.
          </p>
        </Panel>
      )}

      <Checkpoint group="train" detail="Watch the robot’s real trial runs, then approve to put it to work." />
    </Page>
  )
}
