import { CircleCheck, ExternalLink, PencilRuler, TriangleAlert } from 'lucide-react'
import { GlowPill, Panel, PanelTitle } from '@/components/kit'
import { BILL, BUS, CONNECTIONS, FEEDS, LINES, POWER, PROPOSALS, ROUTE_FACTS, ROUTES, RULES, SOURCES, STOP, type Fact, type Source, type Status } from '@/data/humanoidWiring'

type Box = { x: number; y: number; w: number; h: number; lines: string[]; open?: boolean }
type Wire = { d: string; data?: boolean; label?: [number, number, string, ('start' | 'middle' | 'end')?] }

// The same plan twice: wide for a desktop, tall for a phone. Solid lines carry power, dashed lines carry data.
const WIDE: { size: [number, number]; boxes: Box[]; wires: Wire[] } = {
  size: [1000, 470],
  boxes: [
    { x: 10, y: 60, w: 130, h: 64, lines: ['Battery', '12S, 43 to 50 V'], open: true },
    { x: 200, y: 60, w: 140, h: 64, lines: ['Main fuse,', 'stop relay'], open: true },
    { x: 400, y: 60, w: 140, h: 64, lines: ['Power board', 'shares the power'], open: true },
    { x: 760, y: 50, w: 230, h: 84, lines: ['23 motors', 'legs, waist, shoulders,', 'elbows'] },
    { x: 560, y: 190, w: 130, h: 56, lines: ['Converter', 'to 12 V'], open: true },
    { x: 760, y: 184, w: 230, h: 68, lines: ['8 servos', 'wrists and neck'] },
    { x: 560, y: 290, w: 130, h: 56, lines: ['Converter', 'to 6 V'], open: true },
    { x: 760, y: 284, w: 230, h: 68, lines: ['12 servos', 'fingers'] },
    { x: 200, y: 250, w: 140, h: 64, lines: ['Computer', 'runs the robot'], open: true },
    { x: 10, y: 250, w: 130, h: 64, lines: ['Motion sensor', 'in the torso'], open: true },
    { x: 400, y: 190, w: 110, h: 56, lines: ['Motor bus', 'board (CAN)'], open: true },
    { x: 400, y: 390, w: 110, h: 56, lines: ['Servo bus', 'board'], open: true },
  ],
  wires: [
    { d: 'M140,92 H192' }, { d: 'M340,92 H392' },
    { d: 'M540,82 H752', label: [646, 72, '48 V'] },
    { d: 'M540,106 H536 M540,106 H550 V318 H552 M550,218 H552' },
    { d: 'M690,218 H752', label: [720, 208, '12 V'] }, { d: 'M690,318 H752', label: [720, 308, '6 V'] },
    { d: 'M430,124 V156 H270 V242', label: [350, 148, '19 V, before the relay'] },
    { d: 'M140,282 H192', data: true },
    { d: 'M340,270 H370 V218 H392', data: true }, { d: 'M340,296 H370 V418 H392', data: true },
    { d: 'M455,190 V166 H725 V116 H752', data: true, label: [640, 158, '5 CAN lines, 1 Mbit/s, 500 Hz'] },
    { d: 'M510,404 H734 V236 H752', data: true, label: [622, 395, 'servo bus, 12 V servos'] },
    { d: 'M510,430 H875 V360', data: true, label: [642, 449, 'servo bus, finger servos'] },
  ],
}
const TALL: typeof WIDE = {
  size: [340, 760],
  boxes: [
    { x: 80, y: 8, w: 180, h: 54, lines: ['Battery', '12S, 43 to 50 V'], open: true },
    { x: 80, y: 94, w: 180, h: 54, lines: ['Main fuse,', 'stop relay'], open: true },
    { x: 80, y: 180, w: 180, h: 54, lines: ['Power board', 'shares the power'], open: true },
    { x: 40, y: 286, w: 124, h: 54, lines: ['Converter', 'to 12 V'], open: true },
    { x: 40, y: 366, w: 124, h: 54, lines: ['Converter', 'to 6 V'], open: true },
    { x: 206, y: 286, w: 126, h: 54, lines: ['8 servos', 'wrists, neck'] },
    { x: 206, y: 366, w: 126, h: 54, lines: ['12 servos', 'fingers'] },
    { x: 206, y: 466, w: 126, h: 70, lines: ['23 motors', 'legs, waist,', 'arms'] },
    { x: 40, y: 474, w: 124, h: 54, lines: ['Motor bus', 'board (CAN)'], open: true },
    { x: 40, y: 570, w: 124, h: 54, lines: ['Servo bus', 'board'], open: true },
    { x: 206, y: 608, w: 126, h: 54, lines: ['Computer', 'runs the robot'], open: true },
    { x: 206, y: 698, w: 126, h: 54, lines: ['Motion sensor', 'in the torso'], open: true },
  ],
  wires: [
    { d: 'M170,62 V86' }, { d: 'M170,148 V172' },
    { d: 'M80,207 H26 V313 H32 M26,313 V393 H32' },
    { d: 'M164,313 H198', label: [181, 305, '12 V'] }, { d: 'M164,393 H198', label: [181, 385, '6 V'] },
    { d: 'M190,234 V501 H198', label: [184, 262, '48 V', 'end'] },
    { d: 'M164,515 H198', data: true, label: [181, 530, 'CAN'] },
    { d: 'M60,570 V560 H6 V270 H268 V278', data: true },
    { d: 'M90,570 V548 H14 V350 H268 V358', data: true, label: [58, 444, 'servo bus', 'middle'] },
    { d: 'M206,628 H184 V550 H120 V536', data: true }, { d: 'M206,644 H102 V632', data: true },
    { d: 'M269,698 V670', data: true },
  ],
}

function Plan({ plan, className, id }: { plan: typeof WIDE; className: string; id: string }) {
  const tip = (k: string, fill: string) => <marker id={`${id}-${k}`} viewBox="0 0 8 8" refX="1" refY="4" markerWidth="8" markerHeight="8" markerUnits="userSpaceOnUse" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill={fill} /></marker>
  return (
    <svg viewBox={`0 0 ${plan.size[0]} ${plan.size[1]}`} role="img" className={className}
      aria-label="Connection plan. Power goes from the battery through the main fuse and the stop relay to the power board, then at 48 volts to the 23 motors, and through converters at 12 volts to 8 servos and at 6 volts to 12 servos. The computer reads the motion sensor and talks to the motors over the motor bus board and to the servos over the servo bus board.">
      <defs>{tip('p', '#f5b454')}{tip('d', '#3fb4c6')}</defs>
      {plan.wires.map(w => {
        const subs = w.d.split(/ (?=M)/)
        return subs.map(d => <path key={d} d={d} fill="none" stroke={w.data ? 'var(--color-teal)' : 'var(--color-warn)'} strokeWidth={2} strokeDasharray={w.data ? '6 5' : undefined} markerEnd={`url(#${id}-${w.data ? 'd' : 'p'})`} />)
      })}
      {plan.wires.map(w => w.label && <text key={w.label[2]} x={w.label[0]} y={w.label[1]} textAnchor={w.label[3] ?? 'middle'} fontSize={12.5} fill="currentColor" stroke="var(--color-panel)" strokeWidth={5} paintOrder="stroke">{w.label[2]}</text>)}
      {plan.boxes.map(b => (
        <g key={b.lines.join()}>
          <rect x={b.x} y={b.y} width={b.w} height={b.h} rx={12} fill="#0e161a" stroke={b.open ? '#5c6b73' : 'var(--color-teal)'} strokeWidth={1.4} strokeDasharray={b.open ? '4 4' : undefined} />
          {b.lines.map((t, i) => <text key={t} x={b.x + b.w / 2} y={b.y + b.h / 2 + 5 + (i - (b.lines.length - 1) / 2) * 18} textAnchor="middle" fontSize={i ? 12.5 : 14.5} fontWeight={i ? 400 : 600} fill="currentColor" opacity={i ? 0.75 : 1}>{t}</text>)}
        </g>
      ))}
    </svg>
  )
}

const Ref = ({ s }: { s: Source }) => (
  <a href={SOURCES[s].url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1 py-1 text-xs text-teal hover:underline">{SOURCES[s].label}<ExternalLink className="size-3" /></a>
)

// Every item says whether it was checked (and against what) or is our proposal.
const Mark = ({ status, by }: { status: Status; by: string }) => (
  <span className={`mt-1 flex gap-1.5 text-xs ${status === 'checked' ? 'text-teal' : 'text-warn'}`}>
    {status === 'checked' ? <CircleCheck className="mt-0.5 size-3.5 shrink-0" /> : <PencilRuler className="mt-0.5 size-3.5 shrink-0" />}
    <span><span className="font-display uppercase tracking-[0.1em]">{status === 'checked' ? 'Checked' : 'Proposal'}</span><span className="text-muted-foreground"> · {by}</span></span>
  </span>
)

const Facts = ({ items }: { items: Fact[] }) => (
  <ul className="grid gap-x-8 gap-y-4 text-sm lg:grid-cols-2">
    {items.map(f => <li key={f.text}>{f.text}<Mark status={f.status} by={f.by} />{f.source && <Ref s={f.source} />}</li>)}
  </ul>
)

const Grid = ({ label, head, rows, cols }: { label: string; head: string[]; rows: (string | number)[][]; cols: string }) => (
  <div role="table" aria-label={label} className="overflow-x-auto text-sm">
    <div role="row" className="grid min-w-[36rem] gap-3 border-b border-line pb-2 font-display text-[11px] uppercase tracking-[0.12em] text-muted-foreground" style={{ gridTemplateColumns: cols }}>
      {head.map(h => <span role="columnheader" key={h}>{h}</span>)}
    </div>
    {rows.map(r => (
      <div role="row" key={r.join('|')} className="grid min-w-[36rem] gap-3 border-b border-line py-2 last:border-0" style={{ gridTemplateColumns: cols }}>
        {r.map((v, i) => <span role="cell" key={i} className={i === 0 ? 'font-medium' : 'text-muted-foreground'}>{v}</span>)}
      </div>
    ))}
  </div>
)

const words = (j: string) => j.replace(/_left$/, '').replace(/_/g, ' ')
const KIND: Record<string, string> = { bend: 'loop', wrap: 'coil round the motor', twist: 'twist along the axis', drum: 'clock spring in the cable drum' }

export default function HumanoidWiring() {
  return (
    <section aria-label="Connection plan" className="space-y-6">
      <div>
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="font-display text-2xl font-semibold">Connection plan</h2>
          <GlowPill tone="warn">Checked plan, not built</GlowPill>
        </div>
        <p className="mt-2 max-w-3xl text-sm text-muted-foreground">Which part connects to which, on which motor line, from which fuse, along which route. Every item is marked: <span className="text-teal">checked</span> against the maker’s sheet or our own tested code, or <span className="text-warn">our proposal</span>. Nothing is built: the power board is defined and placed but not laid out, the cable itself is still to choose, and the first robot is wired on the bench, one motor at a time.</p>
      </div>

      <Panel className="p-4 sm:p-6">
        <Plan plan={WIDE} id="wide" className="hidden w-full md:block" />
        <Plan plan={TALL} id="tall" className="mx-auto w-full max-w-sm md:hidden" />
        <ul className="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-xs text-muted-foreground">
          <li className="flex items-center gap-2"><svg width="28" height="4" aria-hidden><path d="M0,2 H28" stroke="var(--color-warn)" strokeWidth={2} /></svg>Power</li>
          <li className="flex items-center gap-2"><svg width="28" height="4" aria-hidden><path d="M0,2 H28" stroke="var(--color-teal)" strokeWidth={2} strokeDasharray="6 5" /></svg>Data</li>
          <li className="flex items-center gap-2"><span className="h-3.5 w-6 rounded border border-teal" />Model chosen</li>
          <li className="flex items-center gap-2"><span className="h-3.5 w-6 rounded border border-dashed border-[#5c6b73]" />Not chosen yet</li>
        </ul>
      </Panel>

      <Panel className="p-5 sm:p-6">
        <PanelTitle>What connects to what</PanelTitle>
        <div role="table" aria-label="Connections" className="text-sm">
          <div role="row" className="hidden grid-cols-[1.1fr_1.2fr_1fr_1fr_1.2fr] gap-4 border-b border-line pb-2 font-display text-[11px] uppercase tracking-[0.12em] text-muted-foreground lg:grid">
            {['From', 'To', 'Power', 'Data', 'Plug on the part'].map(h => <span role="columnheader" key={h}>{h}</span>)}
          </div>
          {CONNECTIONS.map(c => (
            <div role="row" key={c.from + c.to} className="grid gap-x-4 gap-y-1.5 border-b border-line py-3.5 last:border-0 lg:grid-cols-[1.1fr_1.2fr_1fr_1fr_1.2fr]">
              {([['From', c.from], ['To', c.to], ['Power', c.power], ['Data', c.data], ['Plug', c.plug]] as const).map(([k, v], i) => (
                <div role="cell" key={k} className="grid grid-cols-[4rem_1fr] gap-2 lg:block">
                  <span className="text-xs leading-5 text-muted-foreground lg:hidden">{k}</span>
                  <div>
                    <span className={v.startsWith('Open') ? 'text-warn' : i === 1 ? 'font-medium' : undefined}>{v}</span>
                    {i === 4 && <Mark status={c.status} by={c.by} />}
                    {i === 4 && c.sources.map(s => <div key={s}><Ref s={s} /></div>)}
                  </div>
                </div>
              ))}
            </div>
          ))}
        </div>
      </Panel>

      <Panel className="p-6">
        <PanelTitle>What the makers ask for</PanelTitle>
        <Facts items={RULES} />
      </Panel>

      <Panel className="space-y-5 p-6">
        <PanelTitle>Motor bus lines</PanelTitle>
        <Facts items={BUS} />
        <Grid label="Motor bus lines" head={['Line', 'What', 'Motors, by number on the line']} cols="5rem 1fr 3fr"
          rows={LINES.map(l => [l.line, l.note, l.motors.map((m, i) => `${i + 1} ${words(m).replace(/ right$| left$/, '')}`).join(' · ')])} />
      </Panel>

      <Panel className="space-y-5 p-6">
        <PanelTitle>Power from the battery</PanelTitle>
        <Facts items={POWER} />
        <Grid label="Motor power feeds" head={['Feed', 'Motors', 'Wire', 'Fuse', 'Length to order']} cols="1fr 2fr 1fr 4rem 7rem"
          rows={FEEDS.filter(f => !f.feed?.endsWith('_right')).map(f => [words(f.feed ?? ''), f.to.split(' + ').map(words).join(' + ') + (f.feed?.endsWith('_left') ? ' (each side)' : ''), f.wire, `${f.fuse_a} A`, `${((f.order_mm + (f.branch_mm ?? 0)) / 1000).toFixed(2)} m`])} />
        <Mark status="proposal" by="feeds, wire sizes and fuses are ours; lengths from the CAD routes" />
      </Panel>

      <Panel className="p-6">
        <PanelTitle>The stop path</PanelTitle>
        <Facts items={STOP} />
      </Panel>

      <Panel className="space-y-5 p-6">
        <PanelTitle>Cable routes through the joints</PanelTitle>
        <Facts items={ROUTE_FACTS} />
        <Grid label="Slack at each joint" head={['Joint', 'Range', 'How it crosses', 'Radius', 'Slack per cable', 'Cables']} cols="1.4fr 4rem 1.6fr 4.5rem 6rem 4rem"
          rows={ROUTES.joints.map(j => [words(j.joint), `${j.range_deg}°`, KIND[j.kind] + (j.set_by === 'bend radius' ? ', wider for the bend' : ''), j.kind === 'twist' ? '–' : `${j.r_mm} mm`, j.kind === 'twist' ? `${j.free_mm} mm free of ${j.room_mm}` : `${j.slack_mm} mm`, j.cables])} />
      </Panel>

      <Panel className="space-y-5 p-6">
        <PanelTitle>Cables and clips to order</PanelTitle>
        <p className="text-sm text-muted-foreground">Counted from the routes above, with 10 % spare on every length. {BILL.rules}.</p>
        <Grid label="Wire to order" head={['Wire', 'Length to order']} cols="1fr 8rem"
          rows={Object.entries(BILL.wire_m).map(([w, m]) => [w === 'CAN pair' ? 'CAN, shielded twisted pair' : w === 'servo 3-core' ? 'Servo cable, 3 cores' : `${w}, fine-strand silicone`, `${m} m`])} />
        <Grid label="Clips to order" head={['Clip', 'How many']} cols="1fr 8rem"
          rows={[...Object.entries(BILL.pclips).map(([k, n]) => [`Nylon P-clip, ${k}, with an M3 screw`, n]), ['Cable ties, 2.5 mm wide', BILL.cable_ties], ['Y splices for the paired feeds (two crimps each)', BILL.y_splices]]} />
        <Grid label="Largest bundles" head={['Joint', 'Cables', 'Bundle', 'P-clip']} cols="1.4fr 4rem 5rem 5rem"
          rows={BILL.crossings.slice(0, 6).map(c => [words(c.joint), c.cables, `${c.bundle_mm} mm`, c.pclip_mm ? `${c.pclip_mm} mm` : 'split'])} />
        <Mark status="proposal" by="the clip rule and bundle sizes are ours; fit the clips on the first robot" />
      </Panel>

      <div id="wiring-proposal" className="scroll-mt-24">
        <div className="flex flex-wrap items-center gap-3">
          <h3 className="font-display text-xl font-semibold">Still open in the wiring</h3>
          <GlowPill tone="warn">Proposal, not checked</GlowPill>
        </div>
        <p className="mt-2 max-w-3xl text-sm text-muted-foreground">What is not settled yet, with our first answer to each. Nothing here is bought, built or tested. Check every number against the maker’s sheet before you order.</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {PROPOSALS.map((p, i) => (
          <Panel key={p.open} className="flex flex-col p-6">
            <div className="flex items-baseline gap-3">
              <span className="font-mono text-xs text-muted-foreground">{String(i + 1).padStart(2, '0')}</span>
              <h4 className="font-display text-base font-semibold">{p.title}</h4>
            </div>
            <p className="mt-1 flex gap-2 text-xs text-muted-foreground"><TriangleAlert className="mt-0.5 size-3.5 shrink-0 text-warn" />Open: {p.open}</p>
            <ul className="mt-4 space-y-2 text-sm">
              {p.points.map(t => <li key={t} className="flex gap-2.5"><span className="mt-2 size-1.5 shrink-0 rounded-full bg-teal" />{t}</li>)}
            </ul>
            <p className="mt-auto pt-4 text-sm"><span className="mr-1.5 font-display text-[11px] uppercase tracking-[0.12em] text-warn">Check</span><span className="text-muted-foreground">{p.check}</span></p>
          </Panel>
        ))}
      </div>
    </section>
  )
}
