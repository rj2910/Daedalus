import { useEffect, useRef, useState } from 'react'
import { Check, CirclePlay, TriangleAlert, Wrench } from 'lucide-react'
import { Checkbox } from '@/components/ui/checkbox'
import { Panel, PanelTitle, Stat } from '@/components/kit'
import { Stagger } from '@/components/motion'
import ScrewDrawing from '@/components/ScrewDrawing'
import { cn } from '@/lib/utils'
import { CHAPTERS, GUIDE, OPEN_ITEMS, POSTER, SCREWS, SCREW_TOTAL, TOOLS, VIDEO, clock, picture, screwShape, stepsUsing } from '@/data/assembly'

const KEY = 'daedalus.assembly.streamlined'
const load = (): number[] => { try { return JSON.parse(localStorage.getItem(KEY) ?? '[]') } catch { return [] } }

export default function AssemblyGuide() {
  const video = useRef<HTMLVideoElement>(null)
  const box = useRef<HTMLDivElement>(null)
  const [now, setNow] = useState(0)
  const [done, setDone] = useState<number[]>(load)
  useEffect(() => { try { localStorage.setItem(KEY, JSON.stringify(done)) } catch { /* private window: ticks last for this visit */ } }, [done])
  const at = GUIDE.steps.reduce((k, s, i) => (now >= s.start - 0.05 ? i : k), -1)

  const play = (t: number) => {
    const v = video.current
    if (!v) return
    v.currentTime = t + 0.05
    void v.play().catch(() => { /* the viewer can press play */ })
    box.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  return (
    <>
      <Stagger className="grid grid-cols-2 gap-6 md:grid-cols-4" delay={0.1}>
        <Stat value={GUIDE.steps.length} label="Steps with pictures" />
        <Stat value={CHAPTERS.length} label="Chapters" />
        <Stat value={SCREW_TOTAL} label="Screws, all listed" />
        <Stat value={Math.round(GUIDE.seconds / 60)} unit="min" label="Video" />
      </Stagger>

      <div ref={box} className="scroll-mt-24">
        <Panel className="p-4 sm:p-6">
          <PanelTitle hint={at >= 0 ? `Step ${at + 1} of ${GUIDE.steps.length}` : clock(GUIDE.seconds)}>Watch the whole build</PanelTitle>
          <video ref={video} src={VIDEO} poster={POSTER} controls playsInline preload="metadata" onTimeUpdate={e => setNow(e.currentTarget.currentTime)}
            aria-label="Captioned video of the full assembly. The same text is in the steps below." className="aspect-video w-full rounded-xl bg-black" />
          <div className="mt-4 flex flex-wrap gap-2">
            {CHAPTERS.map((c, i) => {
              const on = now >= c.start && now < (CHAPTERS[i + 1]?.start ?? Infinity)
              return (
                <button key={c.name} type="button" onClick={() => play(c.start)}
                  className={cn('rounded-full border px-3.5 py-2 text-sm transition', on ? 'border-teal bg-teal/15 text-teal' : 'border-line text-muted-foreground hover:border-teal/50 hover:text-foreground')}>
                  {c.name} <span className="ml-1 font-mono text-xs opacity-70">{clock(c.start)}</span>
                </button>
              )
            })}
          </div>
        </Panel>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Panel className="p-6">
          <PanelTitle hint={<Wrench className="size-4" />}>Before you start</PanelTitle>
          <ul className="space-y-2 text-sm">
            {TOOLS.map(t => <li key={t} className="flex gap-2.5"><Check className="mt-0.5 size-4 shrink-0 text-teal" />{t}</li>)}
          </ul>
        </Panel>
        <Panel className="p-6">
          <PanelTitle hint={<TriangleAlert className="size-4" />}>Still open in the design</PanelTitle>
          <ul className="space-y-2 text-sm text-muted-foreground">
            {OPEN_ITEMS.map(t => <li key={t} className="flex gap-2.5"><span className="mt-2 size-1.5 shrink-0 rounded-full bg-amber-400" />{t}</li>)}
          </ul>
        </Panel>
      </div>

      {CHAPTERS.map(c => (
        <section key={c.name} aria-label={c.name}>
          <div className="mb-4 flex items-baseline justify-between gap-4">
            <h2 className="font-display text-2xl font-semibold">{c.name}</h2>
            <span className="text-sm text-muted-foreground">{c.steps.filter(s => done.includes(s.i)).length} of {c.steps.length} done</span>
          </div>
          <div className="grid gap-6 md:grid-cols-2">
            {c.steps.map(s => {
              const ok = done.includes(s.i)
              return (
                <Panel key={s.i} className={cn('flex flex-col overflow-hidden p-0', ok && 'opacity-60')}>
                  <button type="button" onClick={() => play(s.start)} aria-label={`Play step ${s.i + 1} in the video`} className="group relative block w-full">
                    <img src={picture(s.i)} alt={`Step ${s.i + 1}: ${s.title}, parts pulled apart`} loading="lazy" width={1280} height={584} className="w-full" />
                    <span className="absolute bottom-3 right-3 flex items-center gap-1.5 rounded-full bg-black/70 px-3 py-1.5 text-xs text-white transition group-hover:bg-teal-deep"><CirclePlay className="size-4" />{clock(s.start)}</span>
                  </button>
                  <div className="flex flex-1 flex-col gap-3 p-5">
                    <div className="flex items-start justify-between gap-3">
                      <h3 className="font-display text-lg font-semibold"><span className="mr-2 text-teal">{s.i + 1}</span>{s.title}</h3>
                      {s.times === 2 && <span className="shrink-0 rounded-full border border-teal/40 px-2.5 py-1 text-xs text-teal">Left and right</span>}
                    </div>
                    <p className="text-sm">{s.text}</p>
                    {s.screws.length > 0 && (
                      <ul className="space-y-1 text-xs text-muted-foreground">
                        {s.screws.map(q => <li key={q.size + q.head + q.torque} className="flex items-center gap-3"><img src={screwShape(q.size, q.head).img} alt="" loading="lazy" width={80} height={36} className="h-9 w-20 shrink-0 rounded-md object-cover" /><span><span className="font-mono text-foreground">{q.count} × {q.size.replace(' x ', '×')}</span> {q.head}, {q.key} mm key, {q.torque} N·m</span></li>)}
                      </ul>
                    )}
                    {s.note && <p className="text-xs text-muted-foreground">{s.note}</p>}
                    <label className="mt-auto flex cursor-pointer items-start gap-3 border-t border-line pt-3 text-sm">
                      <Checkbox checked={ok} onCheckedChange={v => setDone(d => (v === true ? [...d, s.i] : d.filter(x => x !== s.i)))} className="mt-0.5" />
                      <span><span className="font-medium">Check:</span> {s.check}</span>
                    </label>
                  </div>
                </Panel>
              )
            })}
          </div>
        </section>
      ))}

      <Panel className="p-6">
        <PanelTitle hint={`${SCREW_TOTAL} in all, class 12.9`}>Every screw</PanelTitle>
        <ul className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
          {SCREWS.map(r => (
            <li key={r.size + r.head} className="overflow-hidden rounded-xl border border-line">
              <img src={screwShape(r.size, r.head).img} alt={`3D picture of the ${r.size.replace(' x ', '×')} ${r.head} screw`} loading="lazy" width={480} height={216} className="w-full" />
              <div className="px-3 pt-2"><ScrewDrawing size={r.size} head={r.head} hex={r.key} /></div>
              <div className="space-y-1 p-4 pt-1 text-sm">
                <div className="flex items-baseline justify-between gap-3">
                  <h3 className="font-display text-lg font-semibold">{r.size.replace(' x ', '×')} <span className="text-sm font-normal text-muted-foreground">{r.head}</span></h3>
                  <span className="font-mono text-teal">{r.count} pcs</span>
                </div>
                <p className="text-muted-foreground">{r.key} mm key, tighten to {[...r.torques].sort((a, b) => b - a).join(' or ')} N·m</p>
                <p className="text-xs text-muted-foreground">{screwShape(r.size, r.head).standard}. Used in {stepsUsing(r.size, r.head).length === 1 ? 'step' : 'steps'} {stepsUsing(r.size, r.head).join(', ')}</p>
              </div>
            </li>
          ))}
        </ul>
        <p className="mt-4 text-xs text-muted-foreground">All sizes are in millimetres. The 3D pictures share one scale, and so do the 2D drawings. They are drawn to the standard sizes; they are not photos. Where two values are given, the lower one is for screws into printed parts. The M2 screws that fasten the wrist and neck servos come with the servos and are not counted here.</p>
      </Panel>
    </>
  )
}
