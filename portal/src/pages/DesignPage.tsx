import { Fragment, lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import { Activity, AlertTriangle, ExternalLink, Ghost, Lightbulb, ShieldCheck, Smile, Expand, Focus, Gauge, Minus, Plus, RotateCw, Scan, Shrink, Sparkles, Undo2 } from 'lucide-react'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Slider } from '@/components/ui/slider'
import { cn } from '@/lib/utils'
import { MARGIN_TARGET, marginColor } from '@/data/project'
import { checkpointCost, budgetFor, budgetSplit, usd } from '@/data/costs'
import { summaryOf } from '@/data/specText'
import { CostNote } from '@/components/CostNote'
import { sizingFor, sizingMethodLine } from '@/data/sizing'
import { actuatorRows, glbUrl, humanize, partName, ROBOTS, rowMargin, type Morphology, type RobotEntry, type RobotSpec } from '@/data/robots'
import { Checkpoint, GlowPill, PageHeader, Panel, PanelTitle, Stat, VrLink } from '@/components/kit'
import { Page, Stagger } from '@/components/motion'
import type { MotionData, ReplayClock, StageCommand } from '@/components/viewer/RobotStage'
import { useGlbStatus } from '@/components/viewer/useGlbStatus'
import { DEFAULT_ROBOT } from '@/data/robotEntries'
import { useProject } from '@/data/ProjectContext'

// three.js, R3F, drei and postprocessing load in their own chunk, only when the 3D stage mounts.
const RobotStage = lazy(() => import('@/components/viewer/RobotStage'))

function StageLoading() {
  return (
    <div className="absolute inset-0 grid place-items-center">
      <div className="flex items-center gap-2.5 text-xs text-muted-foreground">
        <span className="size-2 animate-pulse rounded-full bg-teal shadow-[0_0_12px_rgba(63,180,198,0.8)]" />
        Loading 3D stage
      </div>
    </div>
  )
}
import { InspectorOverlay, LayersOverlay } from '@/components/viewer/Overlays'
import { PosesPanel } from '@/components/PosesPanel'
import { finishFor, finishUrl, stageSpecFor } from '@/data/finish'
import { CorrectionsPanel } from '@/components/CorrectionsPanel'
import { CapabilitiesPanel, capabilitiesBase, ReplayBar, useCapabilities, type CapabilityEntry } from '@/components/CapabilitiesPanel'
import { applyCorrections, correctionPart, importById, type CorrectionStatus, type ImportEntry } from '@/data/imports'
import { ActionUnitSliders, EmotionPicker, glyphFor } from '@/components/viewer/EmotionPicker'
import { actionUnits, auForEmotion, emotionNames, hasMechanicalFace, poseFromAus, type AuValues } from '@/data/expressions'
import { faceHostFor, isEmotion, type Emotion } from '@/components/viewer/faceEmotions'
import { initialLayerStates, layerDefsFor, type LayerId, type LayerStates } from '@/components/viewer/layers'

function Toggle({ on, onClick, icon: Icon, children, compact }: { on: boolean; onClick: () => void; icon: typeof Gauge; children: string; compact?: boolean }) {
  return (
    <button onClick={onClick} aria-label={children} title={children} aria-pressed={on}
      className={cn('flex items-center gap-2 rounded-full py-1.5 text-xs font-medium transition', compact ? 'px-2' : 'px-3.5', on ? 'bg-teal/15 text-teal ring-1 ring-teal/40' : 'text-muted-foreground hover:text-foreground')}>
      <Icon className="size-3.5" /> {!compact && children}
    </button>
  )
}

/** True when the viewport is at least `px` wide; follows resizes. */
function useWide(px: number) {
  const query = `(min-width: ${px}px)`
  const [wide, setWide] = useState(() => typeof window === 'undefined' || window.matchMedia(query).matches)
  useEffect(() => {
    const mq = window.matchMedia(query)
    const on = () => setWide(mq.matches)
    on()
    mq.addEventListener('change', on)
    return () => mq.removeEventListener('change', on)
  }, [query])
  return wide
}

function IconButton({ label, onClick, disabled, children }: { label: string; onClick: () => void; disabled?: boolean; children: React.ReactNode }) {
  return (
    <button aria-label={label} title={label} onClick={onClick} disabled={disabled}
      className="grid size-7 place-items-center rounded-full text-muted-foreground transition hover:bg-white/10 hover:text-foreground disabled:pointer-events-none disabled:opacity-30">
      {children}
    </button>
  )
}

/** The VR app has two builds: the streamlined humanoid and the tabletop arm. */
function VrBanner({ arm }: { arm: boolean }) {
  return (
    <div className="glass flex flex-wrap items-center justify-between gap-3 rounded-2xl px-5 py-3">
      <p className="text-sm text-muted-foreground">
        <span className="font-medium text-foreground">See it built in VR.</span>{' '}
        Two technicians assemble the {arm ? 'tabletop arm' : 'streamlined humanoid'} part by part and talk you through every step. Meta Quest or any browser.
      </p>
      <VrLink kit={arm ? 'arm' : 'humanoid'} />
    </div>
  )
}

function RobotPicker({ value, onChange }: { value: string | null; onChange: (m: string) => void }) {
  return (
    <div role="radiogroup" aria-label="Robot" className="glass flex flex-wrap items-center gap-1 rounded-2xl p-1">
      {ROBOTS.map(r => {
        const active = (r.id ?? r.morphology) === value
        const disabled = !r.spec && r.morphology === 'humanoid'
        return (
          <button key={r.id ?? r.morphology} role="radio" aria-checked={active} disabled={disabled} onClick={() => onChange(r.id ?? r.morphology)}
            title={r.spec ? r.blurb : `${r.blurb} · ${r.pending}`}
            className={cn('relative flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-medium transition',
              active ? 'text-ink' : 'text-muted-foreground hover:text-foreground', disabled && 'cursor-not-allowed opacity-55 hover:text-muted-foreground')}>
            {active && <motion.span layoutId="robot-pick" className="absolute inset-0 rounded-full bg-gradient-to-r from-teal-deep to-teal shadow-[0_0_18px_rgba(63,180,198,0.45)]" transition={{ type: 'spring', bounce: 0.18, duration: 0.5 }} />}
            <span className="relative">{r.label}</span>
            {!r.spec && <span className={cn('relative rounded-full px-1.5 text-[9px] uppercase tracking-wider', active ? 'bg-ink/20' : 'bg-white/[0.06] text-muted-foreground')}>{r.pending}</span>}
            {r.fixture && <span className={cn('relative rounded-full px-1.5 text-[9px] uppercase tracking-wider', active ? 'bg-ink/20' : 'bg-white/[0.06] text-muted-foreground')}>sample</span>}
          </button>
        )
      })}
    </div>
  )
}

function MissingCard({ entry, reason }: { entry: RobotEntry; reason: 'spec' | 'glb' }) {
  const spec = entry.spec
  const layers = spec ? [...new Set(spec.parts.map(p => p.layer))].length : 0
  return (
    <motion.div initial={{ opacity: 0, y: 10, filter: 'blur(6px)' }} animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }} transition={{ duration: 0.5 }}
      className="glass pointer-events-auto w-[22rem] rounded-2xl p-5 text-center">
      <Sparkles className="mx-auto size-5 text-teal" />
      <p className="mt-2 font-display text-lg font-semibold">{entry.label}: {reason === 'spec' ? 'spec in progress' : '3D model in progress'}</p>
      <p className="mt-1.5 text-[13px] text-muted-foreground">
        {reason === 'spec'
          ? `${entry.blurb}. Its robot spec isn't written yet, so there is nothing to show; it is ${entry.pending}.`
          : `The spec is ready (${spec!.parts.length} parts across ${layers} layers, ${spec!.joints.filter(j => j.type !== 'fixed').length} moving joints), but ${glbUrl(spec!).split('/').pop()} hasn't been exported yet.`}
      </p>
      {reason === 'glb' && <p className="mt-2 text-[11px] text-muted-foreground">The Parts tab already lists every part from the spec.</p>}
    </motion.div>
  )
}

export default function DesignPage() {
  const [params, setParams] = useSearchParams()
  // Imported designs (?import=<id>): the page shows the corrected spec, recomputed as corrections are decided;
  // the 3D geometry comes from the imported spec, which does not change, so the view doesn't reset.
  const imp = importById(params.get('import'))
  const [corrStatus, setCorrStatus] = useState<Record<string, CorrectionStatus>>({})
  const [highlightedCorr, setHighlightedCorr] = useState<string | null>(null)
  const [showGhost, setShowGhost] = useState(() => params.get('ghost') === '1')
  useEffect(() => { setCorrStatus({}); setHighlightedCorr(null) }, [imp?.id])
  const corrected = useMemo(() => (imp ? applyCorrections(imp.imported, imp.corrections?.corrections ?? [], corrStatus) : null), [imp, corrStatus])
  const morph = imp ? null : (ROBOTS.find(r => (r.id ?? r.morphology) === params.get('robot')) ? params.get('robot')! : DEFAULT_ROBOT)
  const entry: RobotEntry = imp
    ? { morphology: imp.imported.morphology, label: 'Imported design', blurb: imp.imported.summary ?? 'An imported design', spec: corrected, pending: '', fixture: imp.fixture }
    : ROBOTS.find(r => (r.id ?? r.morphology) === morph)!
  const spec = entry.spec
  const { setRobot } = useProject()
  useEffect(() => { if (morph) setRobot(morph) }, [morph, setRobot])
  // Finished look: covers on (the default where a robot has them), or off to see the frame. ?look=frame&pose=squat
  const finish = imp ? null : finishFor(spec?.id)
  const [covers, setCovers] = useState(() => params.get('look') !== 'frame' && !params.get('part'))
  const [poseId, setPoseId] = useState<string | null>(() => params.get('pose'))
  const finished = !!finish && covers
  const bodyPose = useMemo(() => finish?.poses.find(p => p.id === poseId) ?? null, [finish, poseId])
  const stageSpec = useMemo(() => (imp ? imp.imported : spec && finish ? stageSpecFor(spec, finish, covers) : spec), [imp, spec, finish, covers])
  const sectionRef = useRef<HTMLElement>(null)
  const ghostTint = useMemo(() => {
    if (!imp?.corrections) return []
    return imp.corrections.corrections
      .filter(c => (corrStatus[c.id] ?? c.status) !== 'rejected')
      .map(c => correctionPart(imp.imported, c))
      .filter((p): p is string => !!p)
  }, [imp, corrStatus])
  const url = spec ? (finished ? finishUrl(finish) : glbUrl(spec)) : null
  const glb = useGlbStatus(url)
  const [loadFailed, setLoadFailed] = useState<string | null>(null)
  const status = !spec ? 'missing' : loadFailed === url ? 'missing' : glb

  const [layers, setLayers] = useState<LayerStates>(() => {
    const l = initialLayerStates()
    for (const id of params.get('hide')?.split(',') ?? []) if (id in l) l[id as LayerId].visible = false
    return l
  })
  // Deep links: ?robot=biped&part=link_upper&explode=0.6&hide=structure,links
  const [selected, setSelected] = useState<string | null>(() => params.get('part'))
  const wide = useWide(1024)
  const [colorByMargin, setColorByMargin] = useState(false)
  const [autoRotate, setAutoRotate] = useState(() => !params.get('part') && params.get('spin') !== '0')
  const [explode, setExplode] = useState(() => Math.min(Math.max(Number(params.get('explode')) || 0, 0), 1))
  // Screen face (robots with a display_face, or a preview on a humanoid's head): ?face=happy&gaze=0
  const [emotion, setEmotionState] = useState<Emotion>(() => { const f = params.get('face'); return isEmotion(f) ? f : 'neutral' })
  const setEmotion = (e: string) => { if (isEmotion(e)) setEmotionState(e) }
  const [gaze, setGaze] = useState(() => params.get('gaze') !== '0')
  const [facePanel, setFacePanel] = useState(() => !!params.get('face'))
  const [command, setCommand] = useState<StageCommand>({ n: 0, kind: 'fitRobot' })
  const send = (kind: StageCommand['kind']) => setCommand(c => ({ n: c.n + 1, kind }))
  const update = (id: LayerId, p: Partial<LayerStates[LayerId]>) => setLayers(l => ({ ...l, [id]: { ...l[id], ...p } }))
  const defs = useMemo(() => layerDefsFor(stageSpec), [stageSpec])

  const pick = (m: string) => {
    setSelected(null)
    setExplode(0)
    setFacePanel(false)
    setPoseId(null)
    setCovers(true)
    setLayers(initialLayerStates())
    // The default robot needs no parameter; every other robot, the arm included, is named in the URL.
    setParams(m === DEFAULT_ROBOT ? {} : { robot: m }, { replace: true })
  }
  const select = useCallback((p: string | null) => { setSelected(p); if (p) setAutoRotate(false) }, [])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setSelected(null) }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  // Capabilities (sim/capabilities.py): clips below the stage, and "Replay in 3D" of their motion on the stage.
  const capabilities = useCapabilities(imp ? undefined : spec?.id)
  const [replay, setReplay] = useState<{ cap: CapabilityEntry; motion: MotionData } | null>(null)
  const replayClock = useRef<ReplayClock>({ t: 0, playing: true, speed: 1 })
  useEffect(() => { setReplay(null) }, [spec?.id])
  const startReplay = useCallback(async (cap: CapabilityEntry, scroll = true) => {
    if (!spec) return
    const res = await fetch(capabilitiesBase(spec.id) + cap.motion)
    if (!res.ok) return
    const motion = (await res.json()) as MotionData
    replayClock.current = { t: 0, playing: true, speed: replayClock.current.speed }
    setReplay({ cap, motion })
    setExplode(0)
    setFacePanel(false)
    setSelected(null)
    if (scroll) sectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }, [spec])

  const faceHost = useMemo(() => faceHostFor(spec), [spec])
  // Mechanical face (FACS): an emotion sets every action unit; the sliders then fine-tune them.
  const mech = hasMechanicalFace(spec)
  const units = useMemo(() => (spec && mech ? actionUnits(spec) : []), [spec, mech])
  const mechEmotions = useMemo(() => (spec && mech ? emotionNames(spec).map(id => ({ id, label: humanize(id), glyph: glyphFor(id) })) : []), [spec, mech])
  const [mechEmotion, setMechEmotion] = useState<string | null>(null)
  const [aus, setAus] = useState<AuValues>({})
  useEffect(() => {
    if (!spec || !mech) { setAus({}); setMechEmotion(null); return }
    const f = params.get('face')
    const start = f && spec.expressions?.emotions?.[f] ? f : spec.expressions?.emotions?.neutral ? 'neutral' : null
    setMechEmotion(start)
    setAus(start ? auForEmotion(spec, start) : {})
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [spec?.id, mech])
  const pickMechEmotion = (e: string) => { if (spec) { setMechEmotion(e); setAus(auForEmotion(spec, e)) } }
  const setAu = (au: string, v: number) => { setMechEmotion(null); setAus(a => ({ ...a, [au]: v })) }
  const pose = useMemo(() => (spec && mech ? poseFromAus(spec, aus) : null), [spec, mech, aus])
  const faceJointParts = useMemo(() => {
    if (!spec || !mech) return new Set<string>()
    const joints = new Set(units.flatMap(u => u.drives.map(d => d.joint)))
    return new Set(spec.joints.filter(j => joints.has(j.name) || (j.mimic && joints.has(j.mimic.joint))).map(j => j.child))
  }, [spec, mech, units])
  const hasFace = (!!faceHost && !finish) || mech
  const rows = useMemo(() => (spec ? actuatorRows(spec) : []), [spec])
  const target = spec?.requirements.torque_margin_target ?? MARGIN_TARGET
  const margins = rows.map(rowMargin).filter((m): m is number => m !== null)
  const worst = margins.length ? Math.min(...margins) : null
  const failing = rows.filter(r => { const m = rowMargin(r); return r.status ? r.status === 'fail' : m !== null && m < target })
  const sizing = spec ? sizingFor(spec.id) : null
  const stats = spec ? statsFor(spec, { worst, target, rows: rows.length, sizedMassKg: sizing?.totalMassKg ?? null }) : []
  const dof = spec ? spec.joints.filter(j => j.type !== 'fixed').length : 0
  const selectedPart = stageSpec?.parts.find(p => p.label === selected)

  return (
    <Page>
      <PageHeader eyebrow="02 · Design & simulate" title={spec ? spec.name : `${entry.label}, ${entry.pending}`}
        subtitle={(spec ? summaryOf(spec) : undefined) ?? spec?.description ?? `${entry.blurb}. The 3D view appears here as soon as its spec and model land.`}
        right={<RobotPicker value={morph} onChange={pick} />} />

      {/* The VR app has two builds only: the streamlined humanoid and the tabletop arm. */}
      {!imp && (morph === DEFAULT_ROBOT || morph === 'arm') && <VrBanner arm={morph === 'arm'} />}

      {imp && <ProvenanceBar entry={imp} />}

      {spec && (
        <Stagger key={spec.id} className={cn('grid grid-cols-2 gap-6', STAT_COLS[stats.length])} delay={0.15}>
          {stats.map(st => <Stat key={st.label} {...st} />)}
        </Stagger>
      )}
      {spec && budgetSplit(spec.id) && (
        <p className="-mt-2 text-sm text-muted-foreground">
          {budgetFor(spec.id)!.label} about {usd(budgetFor(spec.id)!.usd)}<CostNote robot={spec.id} budget /> ·{' '}
          <Link to="/build#budget" className="text-teal hover:underline">see how it splits on Build</Link>
        </p>
      )}

      <motion.section ref={sectionRef} initial={{ opacity: 0, scale: 0.985 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1], delay: 0.1 }}
        className="relative h-[min(74vh,760px)] min-h-[560px] overflow-hidden rounded-3xl border border-line bg-ink">
        <Suspense fallback={<StageLoading />}>
        <RobotStage key={imp ? `import-${imp.id}` : (entry.id ?? entry.morphology)} spec={stageSpec ?? PLACEHOLDER_SPEC} url={url ?? ''} status={status} onError={() => setLoadFailed(url)}
          layers={layers} selected={selected} onSelect={select} colorByMargin={colorByMargin} explode={explode}
          autoRotate={autoRotate && !selected} onInteract={() => setAutoRotate(false)} command={command}
          face={faceHost && !finished && status === 'ready' ? { ...faceHost, emotion, gaze } : null} pose={bodyPose ? bodyPose.q : pose} groundPose={!!finish}
          replay={replay && status === 'ready' ? { motion: replay.motion, clock: replayClock } : null}
          ghost={imp && showGhost && status === 'ready' ? { spec: imp.imported, url: glbUrl(imp.imported), tint: ghostTint } : null} />
        </Suspense>

        <div className="pointer-events-none absolute inset-4 flex items-start justify-between gap-4">
          <LayersOverlay spec={stageSpec} defs={defs} layers={layers} onChange={update} selected={selected} onSelect={p => select(p === selected ? null : p)} compact={!wide} />
          <InspectorOverlay spec={stageSpec} part={selected} onClose={() => setSelected(null)} hint={status === 'ready'}
            extra={faceHost && selected === faceHost.label ? (
              <div className="mt-4 border-t border-white/5 pt-3">
                <p className="mb-2 font-display text-[10px] font-semibold uppercase tracking-[0.18em] text-teal">Face{faceHost.preview ? ' · preview' : ''}</p>
                <EmotionPicker value={emotion} onChange={setEmotion} gaze={gaze} onGaze={setGaze} layoutId="emotion-pick-inspector" />
              </div>
            ) : mech && selected && faceJointParts.has(selected) ? (
              <div className="mt-4 border-t border-white/5 pt-3">
                <p className="mb-2 font-display text-[10px] font-semibold uppercase tracking-[0.18em] text-teal">Face expression</p>
                <EmotionPicker value={mechEmotion} onChange={pickMechEmotion} options={mechEmotions} layoutId="emotion-pick-inspector" />
              </div>
            ) : undefined} />
        </div>

        {status === 'missing' && (
          <div className="pointer-events-none absolute inset-x-0 bottom-[4.5rem] flex justify-center">
            <MissingCard entry={entry} reason={spec ? 'glb' : 'spec'} />
          </div>
        )}

        <AnimatePresence>
          {selectedPart && (
            <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}
              className={cn('glass absolute left-1/2 flex -translate-x-1/2 items-center gap-2 whitespace-nowrap rounded-full py-1 pl-3.5 pr-1 text-xs', wide ? 'top-4' : 'bottom-16')}>
              <Focus className="size-3.5 text-teal" />
              <span className="text-muted-foreground">Isolated</span>
              <span className="font-medium">{partName(selectedPart)}</span>
              <button onClick={() => setSelected(null)} className="ml-1 flex items-center gap-1.5 rounded-full bg-white/[0.07] px-3 py-1 font-medium transition hover:bg-white/[0.12]">
                <Undo2 className="size-3.5" /> Full robot <kbd className="font-mono text-[10px] text-muted-foreground">Esc</kbd>
              </button>
            </motion.div>
          )}
        </AnimatePresence>

        <AnimatePresence>
          {hasFace && status === 'ready' && facePanel && (
            <motion.div initial={{ opacity: 0, y: 8, filter: 'blur(4px)' }} animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }} exit={{ opacity: 0, y: 8 }}
              className={cn('glass absolute max-h-[60%] overflow-y-auto rounded-2xl p-1.5',
                mech && wide ? 'bottom-16 right-4 w-[27rem]' : 'bottom-16 left-1/2 w-max max-w-[calc(100%-2rem)] -translate-x-1/2')}>
              {faceHost && (
                <>
                  <div className="flex items-center gap-2 px-2 pb-1 pt-0.5 text-[10px] text-muted-foreground">
                    <Smile className="size-3 text-teal" />
                    <span className="font-display font-semibold uppercase tracking-[0.18em] text-teal">Screen face</span>
                    {faceHost.preview && <span>preview on the head until the display part lands</span>}
                  </div>
                  <EmotionPicker value={emotion} onChange={setEmotion} gaze={gaze} onGaze={setGaze} />
                </>
              )}
              {mech && (
                <>
                  <div className="flex items-center gap-2 px-2 pb-1 pt-0.5 text-[10px] text-muted-foreground">
                    <Smile className="size-3 text-teal" />
                    <span className="font-display font-semibold uppercase tracking-[0.18em] text-teal">Mechanical face</span>
                    <span>{units.length} action units · {mechEmotion ? humanize(mechEmotion) : 'custom mix'}</span>
                  </div>
                  <EmotionPicker value={mechEmotion} onChange={pickMechEmotion} options={mechEmotions} layoutId="emotion-pick-mech" />
                  <div className="mt-2 border-t border-white/5 px-2 pb-1 pt-2">
                    <ActionUnitSliders units={units} values={aus} onChange={setAu} />
                  </div>
                </>
              )}
            </motion.div>
          )}
        </AnimatePresence>

        <AnimatePresence>
          {replay && capabilities && status === 'ready' && (
            <div className="pointer-events-none absolute inset-x-0 bottom-16 flex justify-center">
              <ReplayBar key="replay" caps={capabilities.capabilities} cap={replay.cap} motion={replay.motion} clock={replayClock}
                onPick={c => startReplay(c, false)} onClose={() => setReplay(null)} compact={!wide} />
            </div>
          )}
        </AnimatePresence>

        {finish && !replay && !facePanel && (
          <div className="pointer-events-none absolute inset-x-0 bottom-16 flex justify-center">
            <div className="glass pointer-events-auto flex items-center gap-1 rounded-full p-1">
              {([[true, 'Finished look'], [false, 'Frame only']] as const).map(([on, label]) => (
                <button key={label} aria-pressed={covers === on} onClick={() => { setCovers(on); setSelected(null); if (on) setColorByMargin(false) }}
                  className={cn('rounded-full px-3.5 py-1.5 text-xs font-medium transition', covers === on ? 'bg-teal/15 text-teal ring-1 ring-teal/40' : 'text-muted-foreground hover:text-foreground')}>
                  {label}
                </button>
              ))}
              <span className="mx-1 h-4 w-px bg-white/10" />
              <select aria-label="Pose" value={bodyPose?.id ?? finish.poses[0].id} onChange={e => { setPoseId(e.target.value); setExplode(0) }}
                className="rounded-full border border-line bg-ink/60 px-2.5 py-1 text-xs font-medium text-foreground outline-none focus-visible:ring-2 focus-visible:ring-teal">
                {finish.poses.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            </div>
          </div>
        )}

        <div className="glass absolute bottom-4 left-1/2 flex w-max max-w-[calc(100%-1rem)] -translate-x-1/2 items-center gap-1 overflow-x-auto whitespace-nowrap rounded-full p-1">
          <Toggle compact={!wide} on={autoRotate && !selected} onClick={() => setAutoRotate(v => !v)} icon={RotateCw}>Turntable</Toggle>
          {margins.length > 0 && <Toggle compact={!wide} on={colorByMargin} onClick={() => { setColorByMargin(v => !v); setCovers(false) }} icon={Gauge}>Torque margin</Toggle>}
          <span className="mx-1 h-4 w-px bg-white/10" />
          <button onClick={() => setExplode(e => (e > 0.5 ? 0 : 1))} disabled={status !== 'ready'}
            aria-label={explode > 0.5 ? 'Assemble' : 'Explode'} title={explode > 0.5 ? 'Assemble' : 'Explode'}
            className={cn('flex items-center gap-2 rounded-full py-1.5 text-xs font-medium transition disabled:opacity-30', wide ? 'w-[6.5rem] px-3.5' : 'px-2',
              explode > 0 ? 'bg-teal/15 text-teal ring-1 ring-teal/40' : 'text-muted-foreground hover:text-foreground')}>
            {explode > 0.5 ? <Shrink className="size-3.5" /> : <Expand className="size-3.5" />} {wide && (explode > 0.5 ? 'Assemble' : 'Explode')}
          </button>
          <Slider className={cn('px-1', wide ? 'w-28' : 'w-16')} min={0} max={100} step={1} value={[Math.round(explode * 100)]} disabled={status !== 'ready'}
            onValueChange={([v]) => setExplode(v / 100)} aria-label="Explode amount" />
          <span className="mx-1 h-4 w-px bg-white/10" />
          <IconButton label="Fit robot" onClick={() => send('fitRobot')} disabled={status !== 'ready'}><Scan className="size-3.5" /></IconButton>
          <IconButton label="Fit part" onClick={() => send('fitPart')} disabled={!selected}><Focus className="size-3.5" /></IconButton>
          <IconButton label="Zoom out" onClick={() => send('zoomOut')} disabled={status !== 'ready'}><Minus className="size-3.5" /></IconButton>
          <IconButton label="Zoom in" onClick={() => send('zoomIn')} disabled={status !== 'ready'}><Plus className="size-3.5" /></IconButton>
          {imp && status === 'ready' && (
            <>
              <span className="mx-1 h-4 w-px bg-white/10" />
              <Toggle compact={!wide} on={showGhost} onClick={() => setShowGhost(v => !v)} icon={Ghost}>Original</Toggle>
            </>
          )}
          {hasFace && status === 'ready' && (
            <>
              <span className="mx-1 h-4 w-px bg-white/10" />
              <Toggle compact={!wide} on={facePanel} onClick={() => { setFacePanel(v => !v); setReplay(null) }} icon={Smile}>Face</Toggle>
            </>
          )}
          {capabilities && status === 'ready' && (
            <>
              <span className="mx-1 h-4 w-px bg-white/10" />
              <Toggle compact={!wide} on={!!replay} onClick={() => (replay ? setReplay(null) : startReplay(capabilities.capabilities[0], false))} icon={Activity}>Motion</Toggle>
            </>
          )}
        </div>
      </motion.section>

      {imp && (
        <CorrectionsPanel entry={imp} status={corrStatus} onStatus={(id, st) => setCorrStatus(m => ({ ...m, [id]: st }))}
          highlighted={highlightedCorr}
          onHighlight={(c, part) => {
            setHighlightedCorr(c.id)
            if (part) { select(part); sectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' }) }
          }} />
      )}

      {finish && (
        <PosesPanel finish={finish} active={bodyPose?.id ?? null} onPick={id => {
          setReplay(null); setPoseId(id); setCovers(true); setSelected(null); setExplode(0)
          sectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })
        }} />
      )}

      {!imp && <CapabilitiesPanel robotId={spec?.id} manifest={capabilities} onReplay={c => startReplay(c)} />}

      {spec && rows.length > 0 && (
        <Panel className="p-6">
          <PanelTitle hint={sizing
            ? `Sizing engine: ${sizingMethodLine(sizing)} · target ≥ ${target}×`
            : `Spec values; not yet run through the sizing engine · target ≥ ${target}×`}>Actuators</PanelTitle>
          <Table>
            <TableHeader>
              <TableRow className="border-line hover:bg-transparent">
                {['Joint', 'Motor', 'Needs (N·m)', sizing?.basis === 'peak' ? 'Peak (N·m)' : 'Rated (N·m)', 'Margin'].map((h, i) => (
                  <TableHead key={h} className={cn('font-display text-[11px] uppercase tracking-[0.12em]', i > 1 && 'text-right')}>{h}</TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.map(a => {
                const m = rowMargin(a)
                return (
                  <Fragment key={a.joint}>
                  <TableRow data-state={a.part && a.part === selected ? 'selected' : undefined} onClick={() => a.part && select(a.part)}
                    className={cn('border-line data-[state=selected]:bg-teal/10', a.part && 'cursor-pointer')}>
                    <TableCell className="font-medium">{a.jointLabel}</TableCell>
                    <TableCell className="text-muted-foreground">{a.motor}{!a.verified && <span className="ml-1.5 text-[10px] uppercase tracking-wider text-muted-foreground/60">unverified</span>}</TableCell>
                    <TableCell className="text-right font-mono tabular-nums"
                      title={a.source ? `From ${a.source === 'realistic' ? 'realistic task poses' : a.source === 'envelope' ? 'the worst pose of the sweep' : a.source}${a.worstPose ? `: ${a.worstPose}` : ''}` : undefined}>
                      {a.requiredNm?.toFixed(2) ?? '–'}
                    </TableCell>
                    <TableCell className="text-right font-mono tabular-nums">{a.ratedNm?.toFixed(2) ?? '–'}</TableCell>
                    <TableCell className="text-right">
                      {m !== null ? (
                        <div className="ml-auto flex w-36 items-center justify-end gap-3">
                          <div className="h-1 flex-1 overflow-hidden rounded-full bg-white/10">
                            <div className="h-full rounded-full" style={{ width: `${Math.min(m / 4, 1) * 100}%`, background: marginColor(m) }} />
                          </div>
                          <span className="w-12 font-mono tabular-nums" style={{ color: marginColor(m) }} title={`${m.toFixed(2)}×`}>{m > 99 ? '>99×' : `${m.toFixed(2)}×`}</span>
                        </div>
                      ) : (
                        <span className="text-muted-foreground" title={a.note ?? undefined}>
                          {a.sized && a.status === 'pass' ? 'no gravity load' : a.status === 'no_actuator' ? 'no actuator' : 'not sized'}
                        </span>
                      )}
                    </TableCell>
                  </TableRow>
                  {a.status === 'fail' && (a.reason || a.suggestion) && (
                    <TableRow className="border-line hover:bg-transparent">
                      <TableCell colSpan={5} className="pb-3 pt-0 whitespace-normal">
                        <div className="flex items-start gap-2 pl-3 text-[12px] leading-relaxed text-muted-foreground">
                          <Lightbulb className="mt-0.5 size-3.5 shrink-0 text-warn" />
                          <span>
                            {a.suggestion && <span className="font-medium text-foreground">Use {a.suggestion}. </span>}
                            {a.reason}
                          </span>
                        </div>
                      </TableCell>
                    </TableRow>
                  )}
                  </Fragment>
                )
              })}
            </TableBody>
          </Table>
          {failing.length > 0 && (
            <div className="mt-5 flex items-start gap-3 rounded-xl border border-warn/30 bg-warn/[0.06] p-3.5 text-sm">
              <AlertTriangle className="mt-0.5 size-4 shrink-0 text-warn" />
              <p>
                <span className="font-medium text-warn">{failing.map(a => a.jointLabel).join(', ')} below target. </span>
                <span className="text-muted-foreground">
                  {failing.map(a => `${a.jointLabel}: ${rowMargin(a)!.toFixed(2)}×`).join(' · ')} vs {target}×.{' '}
                  {failing.some(a => a.suggestion || a.reason) ? "Each failing joint lists the sizing engine's recommendation above." : 'Run the sizing engine for a recommended actuator per joint.'}
                </span>
              </p>
            </div>
          )}
          {sizing && sizing.warnings.length > 0 && (
            <ul className="mt-3 space-y-1 text-[11px] text-muted-foreground">
              {sizing.warnings.map(w => <li key={w}>Sizing note: {w}</li>)}
            </ul>
          )}
        </Panel>
      )}

      <Checkpoint group="design" detail={<DesignCheckpointText name={spec?.name ?? 'robot'} id={spec?.id} failing={failing.map(a => a.jointLabel)} />} />
    </Page>
  )
}

/** Stage input when a robot has no spec yet: the stage only shows the placeholder. */
const PLACEHOLDER_SPEC: RobotSpec = {
  spec_version: '0.1', id: 'placeholder', name: 'Placeholder', morphology: 'humanoid', requirements: {}, parts: [], joints: [], assets: { cad_module: '' },
}

type StatProps = { value: number; decimals?: number; prefix?: string; unit?: string; label: string; tone?: string; note?: React.ReactNode }

/** The Design checkpoint sentence: the robot's own cost from data/costs.ts, with its `*` disclaimer. */
function DesignCheckpointText({ name, id, failing }: { name: string; id?: string; failing: string[] }) {
  const { text, cost } = checkpointCost(id)
  const warn = failing.length > 0 && (
    <span className="text-warn"> The motors are not strong enough yet at {failing.length === 1 ? 'one joint' : `${failing.length} joints`} ({failing.join(', ')}): see Actuators before approving.</span>
  )
  if (!cost) return <>Review the {name} and its motors, then approve to generate the print kit. {text}{warn}</>
  return <>Review the {name}, the motors and {text}<CostNote cost={cost} />, then approve to generate the print kit.{warn}</>
}
const STAT_COLS: Record<number, string> = { 1: 'md:grid-cols-1', 2: 'md:grid-cols-2', 3: 'md:grid-cols-3', 4: 'md:grid-cols-4', 5: 'md:grid-cols-5' }

/** Up to five stat cards, only for values the spec (or its sizing report) actually has, in priority order. */
function statsFor(spec: RobotSpec, ctx: { worst: number | null; target: number; rows: number; sizedMassKg: number | null }): StatProps[] {
  const r = spec.requirements
  const out: StatProps[] = []
  if (r.height_mm !== undefined) out.push({ value: r.height_mm, unit: 'mm', label: 'Standing height' })
  else if (r.reach_mm !== undefined) out.push({ value: r.reach_mm, unit: 'mm', label: 'Task reach' })
  if (r.payload_kg !== undefined) out.push({ value: r.payload_kg, decimals: 2, unit: 'kg', label: 'Payload' })
  const mass = spec.estimates?.total_mass_kg ?? ctx.sizedMassKg
  if (mass !== null && mass !== undefined) {
    out.push({ value: mass, decimals: mass < 10 ? 2 : 1, unit: 'kg', label: r.mass_budget_kg !== undefined ? `Estimated mass · target ${r.mass_budget_kg} kg${mass > r.mass_budget_kg ? ' (not met)' : ''}` : 'Estimated mass' })
  } else if (r.mass_budget_kg !== undefined) out.push({ value: r.mass_budget_kg, unit: 'kg', label: 'Mass budget' })
  const dof = spec.joints.filter(j => j.type !== 'fixed').length
  const rev = spec.joints.filter(j => j.type === 'revolute').length
  const pri = spec.joints.filter(j => j.type === 'prismatic').length
  out.push({ value: dof, unit: 'DOF', label: pri ? `${rev} revolute · ${pri} prismatic` : `${rev} revolute joints` })
  if (ctx.worst !== null) out.push({ value: ctx.worst, decimals: 2, unit: '×', label: `Lowest torque margin · target ${ctx.target}×`, tone: marginColor(ctx.worst) })
  else if (ctx.rows) out.push({ value: ctx.rows, unit: 'joints', label: 'Actuated · torque not sized yet' })
  out.push({ value: spec.parts.length, unit: 'parts', label: `${spec.parts.filter(p => p.printed).length} printed · ${spec.parts.filter(p => p.layer === 'actuators').length} actuators` })
  const budget = budgetFor(spec.id)?.usd ?? r.budget_usd
  if (budget !== undefined) out.push({ value: budget, prefix: '$', label: 'Budget (target, not a cost)', note: <CostNote robot={spec.id} budget /> })
  return out.slice(0, 5)
}

const COMPAT: Record<string, { label: string; tone: string }> = {
  compatible: { label: 'compatible: files may be committed', tone: 'text-done' },
  copyleft_local_only: { label: 'copyleft: kept on your machine only', tone: 'text-warn' },
  unknown: { label: 'unknown: needs your decision', tone: 'text-warn' },
  incompatible: { label: 'incompatible: not imported', tone: 'text-bad' },
}

/** Where an imported design came from, under the page header. */
function ProvenanceBar({ entry }: { entry: ImportEntry }) {
  const r = entry.report
  const compat = r?.licenseCompat ? COMPAT[r.licenseCompat] : null
  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}
      className="glass -mt-4 flex flex-wrap items-center gap-x-5 gap-y-2 rounded-2xl px-4 py-2.5 text-xs text-muted-foreground">
      <span className="font-display text-[10px] font-semibold uppercase tracking-[0.18em] text-teal">Imported design{entry.fixture ? ' · sample' : ''}</span>
      {r?.sourceUrl && (
        <a href={r.sourceUrl} target="_blank" rel="noreferrer" className="flex items-center gap-1.5 text-foreground hover:text-teal">
          {r.sourceUrl.replace(/^https?:\/\//, '')} <ExternalLink className="size-3" />
        </a>
      )}
      {r?.commit && <span className="font-mono">{r.commit}</span>}
      {r?.license && (
        <span className="flex items-center gap-1.5"><ShieldCheck className={cn('size-3.5', compat?.tone)} /> {r.license}{compat && <span className={compat.tone}>· {compat.label}</span>}</span>
      )}
      {r && <span>{r.files.length} files read</span>}
    </motion.div>
  )
}
