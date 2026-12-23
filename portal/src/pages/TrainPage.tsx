import { ExternalLink } from 'lucide-react'
import { useProject } from '@/data/ProjectContext'
import { entryFor } from '@/data/robotEntries'
import { RUNTIME_LINES, S3A_LINES, type Line } from '@/data/training'
import { Checkpoint, GlowPill, PageHeader, Panel, PanelTitle, Stat } from '@/components/kit'
import { Page, Stagger } from '@/components/motion'
import { CostNote } from '@/components/CostNote'

// Where training stands, per robot. Every figure is read from the README it links to; a robot with no training run
// shows no figures. Simulation results only: no robot has been built or run on hardware yet.

function Lines({ lines }: { lines: Line[] }) {
  return (
    <ul className="divide-y divide-line">
      {lines.map(s => (
        <li key={s.what} className="grid gap-1 py-3 text-sm md:grid-cols-[11rem_1fr_auto] md:gap-6">
          <p className="font-medium">{s.what}</p>
          <p className="text-muted-foreground">{s.detail}{s.cost && <CostNote />}</p>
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
