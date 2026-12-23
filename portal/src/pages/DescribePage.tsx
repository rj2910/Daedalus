import { useEffect, useRef, useState } from 'react'
import { entryFor, specIdFor } from '@/data/robotEntries'
import type { RobotSpec } from '@/data/robots'
import { AnimatePresence, motion } from 'motion/react'
import { ArrowUp, Bot, FileJson, Film, Upload, User } from 'lucide-react'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { ASSISTANT_FOLLOWUPS, INITIAL_CHAT, type ChatMessage } from '@/data/project'
import { useProject } from '@/data/ProjectContext'
import { Checkpoint, PageHeader, Panel, PanelTitle } from '@/components/kit'
import { Page, Stagger, StaggerItem } from '@/components/motion'
import { ImportFlow } from '@/components/ImportFlow'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { CostNote } from '@/components/CostNote'
import { budgetAssumptions, budgetFor, usd } from '@/data/costs'
import { massText, summaryOf } from '@/data/specText'
import { S3A_TOP_SPEED } from '@/data/training'
import { requirements as streamlinedReq } from '../../../spec/examples/humanoid_streamlined.robot.json'

/** A scripted interview: canned replies, not a live assistant. Every figure in it comes from the robot's spec or budget. */
interface Interview { messages: ChatMessage[]; followups: string[] }

const streamlinedBudget = budgetFor('humanoid_streamlined')!.usd
const INTERVIEWS: Record<string, Interview> = {
  arm: { messages: INITIAL_CHAT, followups: ASSISTANT_FOLLOWUPS },
  humanoid_streamlined: {
    messages: [
      { from: 'assistant', text: 'Hi! What should your robot do? Describe the task in your own words.' },
      { from: 'user', text: 'A humanoid that can stand, walk and squat, and pick up light things with both hands.' },
      { from: 'assistant', text: 'Got it. How tall should it be, and what is the heaviest thing it lifts and carries?' },
      { from: 'user', text: `About ${streamlinedReq.height_mm / 1000} m tall. Nothing heavier than ${streamlinedReq.payload_kg} kg.` },
      { from: 'assistant', text: 'Should the hands have fingers, or is a simple gripper enough?' },
      { from: 'user', text: 'Five fingers on each hand.' },
      { from: 'assistant', text: 'Where will it work, and how fast should it walk?' },
      { from: 'user', text: 'Indoors, on a flat floor, at an easy walking pace.' },
      { from: 'assistant', text: `In simulation, the walking policy trained for it reaches up to ${S3A_TOP_SPEED} m/s, so pace is not the limit. How long should it run per charge?` },
      { from: 'user', text: 'As long as it reasonably can.' },
      { from: 'assistant', text: 'Run time is not worked out yet: it depends on the battery, which is not chosen yet. I have noted it as open. What should happen if something goes wrong?' },
      { from: 'user', text: 'I need to be able to stop it at once.' },
      { from: 'assistant', text: 'There is a hand-held stop button that cuts power to the motors, and a software stop that damps every motor first. How heavy may the robot itself be, and what can one build cost?' },
      { from: 'user', text: `Under ${streamlinedReq.mass_budget_kg} kg if it can be done, and roughly ${usd(streamlinedBudget)} for one build.` },
      { from: 'assistant', text: 'Thanks. I have filled in the spec on the right. Upload a short phone video of you doing the task with your whole body in view, and I will extract the motion.' },
    ],
    followups: [
      'Noted. I updated the spec. Anything else about where it works, how long it runs or the budget?',
      'Understood. Once the video is in, confirm the spec to move on to design.',
      'Good detail. I will keep that in mind when sizing the motors.',
    ],
  },
}

function Chat({ interview }: { interview: Interview }) {
  const [chat, setChat] = useState(interview.messages)
  const [draft, setDraft] = useState('')
  const [typing, setTyping] = useState(false)
  // Keep the newest message in view by scrolling the message list only: scrollIntoView would also scroll the page,
  // which on first load pushed the page title up under the header.
  const list = useRef<HTMLDivElement>(null)
  // Not on first show: the scripted conversation reads from its first question.
  const shown = useRef(false)
  useEffect(() => {
    if (!shown.current) { shown.current = true; return }
    const el = list.current
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })
  }, [chat, typing])

  const send = () => {
    const text = draft.trim()
    if (!text || typing) return
    const reply = interview.followups[chat.filter(m => m.from === 'user').length % interview.followups.length]
    const next = [...chat, { from: 'user' as const, text }]
    setChat(next)
    setDraft('')
    setTyping(true)
    setTimeout(() => { setTyping(false); setChat([...next, { from: 'assistant', text: reply }]) }, 900)
  }

  return (
    <Panel className="flex h-[620px] flex-col overflow-hidden">
      <div className="flex items-center gap-3 border-b border-line px-5 py-4">
        <span className="grid size-8 place-items-center rounded-lg border border-teal/40 bg-teal/10"><Bot className="size-4 text-teal" /></span>
        <div>
          <p className="font-display text-sm font-semibold">Robot interview</p>
          <p className="text-xs text-muted-foreground">Plain words in, a structured spec out · scripted demo</p>
        </div>
      </div>
      <div ref={list} className="flex-1 space-y-4 overflow-y-auto p-5">
        <AnimatePresence initial={false}>
          {chat.map((m, i) => {
            const mine = m.from === 'user'
            return (
              <motion.div key={i} layout initial={{ opacity: 0, y: 10, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
                className={cn('flex items-start gap-3', mine && 'flex-row-reverse')}>
                <span className={cn('grid size-7 shrink-0 place-items-center rounded-full', mine ? 'bg-white/10' : 'bg-teal/15')}>
                  {mine ? <User className="size-3.5 text-foreground/80" /> : <Bot className="size-3.5 text-teal" />}
                </span>
                <p className={cn('max-w-[78%] rounded-2xl px-4 py-2.5 text-[14px] leading-relaxed', mine ? 'rounded-tr-md bg-gradient-to-b from-teal/25 to-teal/10 text-foreground ring-1 ring-teal/25' : 'rounded-tl-md bg-white/[0.04] ring-1 ring-white/5')}>
                  {m.text}
                </p>
              </motion.div>
            )
          })}
          {typing && (
            <motion.div key="typing" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="flex items-center gap-3">
              <span className="grid size-7 place-items-center rounded-full bg-teal/15"><Bot className="size-3.5 text-teal" /></span>
              <span className="flex gap-1 rounded-2xl bg-white/[0.04] px-4 py-3 ring-1 ring-white/5">
                {[0, 1, 2].map(d => <motion.span key={d} className="size-1.5 rounded-full bg-teal" animate={{ opacity: [0.2, 1, 0.2] }} transition={{ repeat: Infinity, duration: 1, delay: d * 0.15 }} />)}
              </span>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
      <form className="flex gap-2 border-t border-line p-3" onSubmit={e => { e.preventDefault(); send() }}>
        <Input value={draft} onChange={e => setDraft(e.target.value)} placeholder="Describe what the robot should do…" className="h-11 rounded-xl border-line bg-white/[0.03]" />
        <Button type="submit" size="icon" aria-label="Send" className="size-11 rounded-xl bg-teal text-primary-foreground hover:bg-teal-pale"><ArrowUp className="size-4" /></Button>
      </form>
    </Panel>
  )
}

function SpecSheet() {
  const { spec } = useProject()
  return (
    <Panel className="p-6">
      <PanelTitle hint={<span className="inline-flex items-center gap-1.5 font-mono"><FileJson className="size-3.5" />robot-spec.json</span>}>Robot spec · bench arm</PanelTitle>
      <Stagger className="divide-y divide-line" step={0.04} delay={0.2}>
        {spec.map(f => (
          <StaggerItem key={f.key} className="flex items-baseline justify-between gap-4 py-2.5">
            {f.key === 'budget' ? (
              <>
                <span className="text-sm text-muted-foreground">{budgetFor('arm')!.label}</span>
                <span className="text-right text-sm font-medium">{usd(budgetFor('arm')!.usd)}<CostNote robot="arm" budget /></span>
              </>
            ) : (
              <>
                <span className="text-sm text-muted-foreground">{f.label}</span>
                <span className="text-right text-sm font-medium">{f.value}</span>
              </>
            )}
          </StaggerItem>
        ))}
      </Stagger>
    </Panel>
  )
}

// Each spec loads on its own, only when its robot is picked.
const SPEC_FILES = import.meta.glob<RobotSpec>('../../../spec/examples/*.robot.json', { import: 'default' })
const loadSpec = (id: string) => SPEC_FILES[`../../../spec/examples/${id}.robot.json`]?.() ?? Promise.resolve(null)

/** The picked robot's own spec (spec/examples/<id>.robot.json): what Design and Build show for it. */
function PickedRobotSpec({ robot, interview }: { robot: string; interview?: boolean }) {
  const [spec, setSpec] = useState<RobotSpec | null | undefined>(undefined)
  const id = specIdFor(robot)
  useEffect(() => { let on = true; setSpec(undefined); loadSpec(id).then(s => { if (on) setSpec(s) }); return () => { on = false } }, [id])
  const r = spec?.requirements
  // The budget in data/costs.ts wins over the spec's own, so every page shows the same figure.
  const b = budgetFor(spec?.id)
  const budget = b?.usd ?? r?.budget_usd
  const streamlined = spec?.id === 'humanoid_streamlined'
  const movingJoints = spec?.joints.filter(j => j.type !== 'fixed') ?? []
  const handJoints = movingJoints.filter(j => /^(finger|thumb)_/.test(j.name)).length
  const moving = movingJoints.length
  const rows: [string, React.ReactNode][] = r ? ([
    ['Task', r.task],
    ['Standing height', r.height_mm !== undefined ? `${r.height_mm} mm` : undefined],
    ['Reach', r.reach_mm !== undefined ? `${r.reach_mm} mm` : undefined],
    ['Mass', spec ? massText(spec) : undefined],
    ['Payload', r.payload_kg !== undefined ? `${r.payload_kg} kg` : undefined],
    ['Precision', r.precision_mm !== undefined ? `± ${r.precision_mm} mm` : undefined],
    ['Moving joints', moving ? (handJoints ? `${moving - handJoints} in the body, ${handJoints} in the hands` : `${moving}`) : undefined],
    ['Hands', streamlined ? 'Two, five fingers each' : undefined],
    ['Walking speed', streamlined ? `Up to ${S3A_TOP_SPEED} m/s, in simulation (S3a policy)` : undefined],
    ['Emergency stop', streamlined ? 'Hand-held button cuts motor power; a software stop damps the motors first' : undefined],
    ['Torque margin target', !streamlined && r.torque_margin_target !== undefined ? `${r.torque_margin_target}×` : undefined],
    [b?.label ?? 'Budget', budget !== undefined ? <>{b && !b.illustrative ? 'about ' : ''}{usd(budget)}<CostNote robot={spec?.id} budget /></> : undefined],
  ] as [string, React.ReactNode][]).filter(([, v]) => v !== undefined) : []
  return (
    <Panel className="p-6">
      <PanelTitle hint={<span className="inline-flex items-center gap-1.5 break-all font-mono"><FileJson className="size-3.5 shrink-0" />{id}.robot.json</span>}>{`Robot spec · ${entryFor(robot).label}`}</PanelTitle>
      {spec === undefined ? <p className="text-sm text-muted-foreground">Loading the spec…</p>
        : spec === null ? <p className="text-sm text-muted-foreground">{entryFor(robot).blurb}. Its spec is not written yet ({entryFor(robot).pending}).</p>
        : (
          <>
            {spec.summary && <p className="mb-3 text-sm text-muted-foreground">{summaryOf(spec)}</p>}
            <dl className="divide-y divide-line">
              {rows.map(([k, v]) => (
                <div key={k} className="flex items-baseline justify-between gap-4 py-2.5">
                  <dt className="text-sm text-muted-foreground">{k}</dt>
                  <dd className="text-right text-sm font-medium">{v}</dd>
                </div>
              ))}
            </dl>
          </>
        )}
    </Panel>
  )
}

function VideoDrop({ humanoid }: { humanoid: boolean }) {
  const { video, setVideo } = useProject()
  const input = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)
  const pick = (f?: File) => { if (f) setVideo({ name: f.name, url: URL.createObjectURL(f) }) }
  return (
    <Panel className="p-6">
      <PanelTitle hint="Stays in your browser in this demo">Demonstration video</PanelTitle>
      <input ref={input} type="file" accept="video/*" hidden onChange={e => pick(e.target.files?.[0])} />
      {video ? (
        <div className="space-y-3">
          <video src={video.url} controls className="max-h-52 w-full rounded-xl bg-black" />
          <div className="flex items-center justify-between text-xs text-muted-foreground">
            <span className="truncate">{video.name}</span>
            <button className="text-teal hover:underline" onClick={() => setVideo(null)}>Replace</button>
          </div>
        </div>
      ) : (
        <motion.button type="button" onClick={() => input.current?.click()} whileHover={{ scale: 1.01 }}
          onDragOver={e => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
          onDrop={e => { e.preventDefault(); setOver(false); pick(e.dataTransfer.files?.[0]) }}
          className={cn('flex w-full flex-col items-center gap-2 rounded-2xl border border-dashed p-8 text-center transition-colors', over ? 'border-teal bg-teal/10' : 'border-white/15 hover:border-teal/60 hover:bg-teal/[0.04]')}>
          <span className="grid size-11 place-items-center rounded-xl bg-teal/10 ring-1 ring-teal/30"><Upload className="size-5 text-teal" /></span>
          <span className="font-display text-sm font-semibold">{humanoid ? 'Film yourself doing the task, then drop the video here' : 'Drop a phone video, or click to choose'}</span>
          <span className="text-xs text-muted-foreground">{humanoid ? 'Under 30 s · one task · your whole body in view, feet included' : 'Under 30 s · one task · hands visible'}</span>
        </motion.button>
      )}
      {humanoid
        ? <p className="mt-4 flex items-center gap-2 text-xs text-muted-foreground"><Film className="size-3.5 text-warn" /> Demo: in this version the video is only shown back to you; nothing is extracted from it yet.</p>
        : <p className="mt-4 flex items-center gap-2 text-xs text-muted-foreground"><Film className="size-3.5 text-warn" /> Demo motion: 4 waypoints extracted (see the waypoint layer on Design)</p>}
    </Panel>
  )
}

export default function DescribePage() {
  // ?mode=import&source=<url> opens "Start from an existing design" (and reads that source).
  const [params, setParams] = useSearchParams()
  const { robot } = useProject()
  const arm = robot === 'arm'
  const script = INTERVIEWS[robot]
  const assumptions = budgetAssumptions(robot)
  const navigate = useNavigate()
  const mode = params.get('mode') === 'import' ? 'import' : 'new'
  const setMode = (m: 'new' | 'import') => setParams(m === 'import' ? { mode: 'import' } : {}, { replace: true })
  return (
    <Page>
      <PageHeader eyebrow="01 · Understand" title={mode === 'import' ? 'Start from an existing design' : 'Tell it what you need'}
        subtitle={mode === 'import'
          ? 'Bring an open-source robot or your own files. Daedalus reads them, checks them with the same tools it uses for its own robots, and shows every correction next to the original.'
          : 'Describe the job in your own words and show it once on video. Daedalus turns that into a precise spec, with no engineering terms needed.'}
        right={
          <div role="radiogroup" aria-label="How to start" className="glass grid grid-cols-2 items-center gap-1 self-start rounded-2xl p-1 sm:flex">
            {([['new', 'Describe a new robot'], ['import', 'Start from an existing design']] as const).map(([id, label]) => (
              <button key={id} role="radio" aria-checked={mode === id} onClick={() => setMode(id)}
                className={cn('relative rounded-full px-3.5 py-1.5 text-center text-xs font-medium transition', mode === id ? 'text-ink' : 'text-muted-foreground hover:text-foreground')}>
                {mode === id && <motion.span layoutId="describe-mode" className="absolute inset-0 rounded-full bg-gradient-to-r from-teal-deep to-teal shadow-[0_0_18px_rgba(63,180,198,0.45)]" transition={{ type: 'spring', bounce: 0.18, duration: 0.5 }} />}
                <span className="relative">{label}</span>
              </button>
            ))}
          </div>
        } />
      {mode === 'import' ? (
        <ImportFlow key="import" initialSource={params.get('source') ?? ''} />
      ) : (
        <>
          {script ? (
            <div className="grid gap-6 lg:grid-cols-[1.35fr_1fr] [&>*]:min-w-0">
              <Chat key={robot} interview={script} />
              <div className="flex flex-col gap-6">
                {arm ? <SpecSheet /> : <PickedRobotSpec robot={robot} />}
                <VideoDrop humanoid={!arm} />
              </div>
            </div>
          ) : (
            <div className="grid gap-6 lg:grid-cols-[1.35fr_1fr] [&>*]:min-w-0">
              <PickedRobotSpec robot={robot} />
              <div className="flex flex-col gap-6">
                <p className="text-sm text-muted-foreground">There is no scripted interview for the {entryFor(robot).label} yet.</p>
                <VideoDrop humanoid={entryFor(robot).morphology !== 'arm'} />
              </div>
            </div>
          )}
          {assumptions.length > 0 && (
            <Panel className="p-6">
              <PanelTitle hint={<a href={`${import.meta.env.BASE_URL}build#budget`} onClick={e => { e.preventDefault(); navigate('/build#budget') }} className="text-teal hover:underline">See the split on Build</a>}>
                {budgetFor(robot)!.label}: about {usd(budgetFor(robot)!.usd)}<CostNote robot={robot} budget />
              </PanelTitle>
              <p className="mb-2 text-sm text-muted-foreground">What this figure assumes:</p>
              <ul className="list-disc space-y-1.5 pl-5 text-sm text-foreground/90">{assumptions.map(l => <li key={l}>{l}</li>)}</ul>
            </Panel>
          )}
          <Checkpoint group="understand" detail={arm ? 'Check the spec and the video, then confirm to start the design.' : `Check the ${entryFor(robot).label} spec, then confirm to start the design.`} />
        </>
      )}
    </Page>
  )
}
