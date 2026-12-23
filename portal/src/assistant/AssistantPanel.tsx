// The site assistant's panel: a question box (typed or spoken) and answers that are the site's own passages, each with
// a link to where it is. Loaded only when the assistant opens, with the passages and the search.
import { useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { ArrowRight, ExternalLink, Mic, MicOff, SendHorizontal, Square, Volume2 } from 'lucide-react'
import { cn } from '@/lib/utils'
import { CostNote } from '@/components/CostNote'
import { PASSAGES, type Passage } from './corpus'
import { SiteIndex, excerpt, words, type Hit } from './search'
import { canListen, canSpeak, listen, speak, stopSpeaking, type Recognition } from './speech'

export interface Turn { id: number; question: string; hits: Hit[]; byVoice: boolean }

const SUGGESTIONS = [
  'What does the streamlined humanoid cost?',
  'Which battery will it use?',
  'How fast can it walk?',
  'How does the emergency stop work?',
  'What does the arm cost?',
]

let index: SiteIndex | null = null
const getIndex = () => (index ??= new SiteIndex(PASSAGES))

/** The words of a passage to read aloud: where it is, then the excerpt shown. */
const spoken = (h: Hit) => `${h.passage.title}. ${excerpt(h.passage.text, h.terms)}`

function Marked({ text, terms }: { text: string; terms: string[] }) {
  const set = new Set(terms)
  const parts = text.split(/([A-Za-z0-9][A-Za-z0-9.·/]*[A-Za-z0-9]|[A-Za-z0-9])/)
  return <>{parts.map((p, i) => (i % 2 === 1 && set.has(words(p)[0] ?? '') ? <mark key={i} className="rounded bg-teal/20 px-0.5 text-foreground">{p}</mark> : p))}</>
}

function PassageCard({ hit, onGo }: { hit: Hit; onGo: (href: string, robot?: string) => void }) {
  const p: Passage = hit.passage
  const text = excerpt(p.text, hit.terms)
  return (
    <li className="rounded-xl border border-line bg-white/[0.02] p-3">
      <p className="text-[11px] uppercase tracking-[0.12em] text-teal/80">{p.place}</p>
      <p className="mt-1 font-display text-sm font-semibold">{p.title}</p>
      <p className="mt-1 text-sm leading-relaxed text-muted-foreground">
        <Marked text={text} terms={hit.terms} />
        {p.cost && <CostNote robot={p.cost.robot} example={p.cost.example} budget={p.cost.budget} />}
      </p>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs">
        {p.external
          ? <a href={p.href} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-teal hover:underline">Read it in {p.place.split(' · ')[1]} <ExternalLink className="size-3" /></a>
          : <button type="button" onClick={() => onGo(p.href, p.robot)} className="inline-flex items-center gap-1 text-teal hover:underline">Open it on the site <ArrowRight className="size-3" /></button>}
        {p.source && <a href={p.source.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-muted-foreground hover:text-teal hover:underline">Source: {p.source.label} <ExternalLink className="size-3" /></a>}
      </div>
    </li>
  )
}

function Answer({ turn, robotLabel, speaking, onSpeak, onGo }: { turn: Turn; robotLabel: string; speaking: boolean; onSpeak: () => void; onGo: (href: string, robot?: string) => void }) {
  return (
    <div className="flex flex-col gap-2">
      <p className="ml-auto max-w-[85%] rounded-2xl rounded-br-md bg-teal/15 px-3 py-2 text-sm">{turn.question}</p>
      {turn.hits.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          I found nothing on the site about that, so I won’t guess. Try other words, or ask about the {robotLabel}’s parts, cost, wiring, assembly or training.
        </p>
      ) : (
        <>
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs text-muted-foreground">{turn.hits.length === 1 ? 'The closest passage on the site:' : `The ${turn.hits.length} closest passages on the site:`}</p>
            {canSpeak() && (
              <button type="button" onClick={onSpeak} aria-pressed={speaking}
                className="inline-flex min-h-8 items-center gap-1.5 rounded-full border border-line px-2.5 text-xs text-muted-foreground hover:border-teal/50 hover:text-teal">
                {speaking ? <><Square className="size-3" /> Stop reading</> : <><Volume2 className="size-3.5" /> Read aloud</>}
              </button>
            )}
          </div>
          <ul className="flex flex-col gap-2">{turn.hits.map(h => <PassageCard key={h.passage.id} hit={h} onGo={onGo} />)}</ul>
        </>
      )}
    </div>
  )
}

export interface AssistantPanelProps {
  turns: Turn[]
  setTurns: (f: (t: Turn[]) => Turn[]) => void
  robot: string
  robotLabel: string
  onGo: (href: string, robot?: string) => void
}

export default function AssistantPanel({ turns, setTurns, robot, robotLabel, onGo }: AssistantPanelProps) {
  const [q, setQ] = useState('')
  const [listening, setListening] = useState(false)
  const [voiceNote, setVoiceNote] = useState('')
  const [speakingId, setSpeakingId] = useState<number | null>(null)
  const rec = useRef<Recognition | null>(null)
  const list = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLInputElement>(null)
  const size = useMemo(() => getIndex().size, [])
  // Checked when the panel opens.
  const [listenOk] = useState(canListen)
  const [speakOk] = useState(canSpeak)

  // Show a new answer from its start: the question, then the first passage.
  useEffect(() => { (list.current?.lastElementChild as HTMLElement | null)?.scrollIntoView({ block: 'start', behavior: 'smooth' }) }, [turns.length])
  useEffect(() => () => { rec.current?.abort(); stopSpeaking() }, [])

  const read = (t: Turn) => {
    if (speakingId === t.id) { stopSpeaking(); setSpeakingId(null); return }
    setSpeakingId(t.id)
    speak(t.hits.map(spoken).join(' … '), () => setSpeakingId(s => (s === t.id ? null : s)))
  }

  const ask = (question: string, byVoice = false) => {
    const text = question.trim()
    if (!text) return
    const turn: Turn = { id: Date.now(), question: text, hits: getIndex().search(text, { robot }), byVoice }
    setTurns(t => [...t, turn])
    setQ('')
    // Asked by voice: read the answer back.
    if (byVoice && speakOk) {
      setSpeakingId(turn.id)
      speak(turn.hits.length ? turn.hits.map(spoken).join(' … ') : 'I found nothing on the site about that.', () => setSpeakingId(s => (s === turn.id ? null : s)))
    }
  }

  const submit = (e: FormEvent) => { e.preventDefault(); ask(q) }

  const toggleMic = () => {
    if (listening) { rec.current?.stop(); return }
    stopSpeaking(); setSpeakingId(null)
    setVoiceNote('')
    rec.current = listen(
      t => setQ(t),
      t => { setListening(false); rec.current = null; if (t) ask(t, true) },
      m => setVoiceNote(m),
    )
    setListening(!!rec.current)
  }

  let voiceLine: ReactNode
  if (listening) voiceLine = <span className="text-teal">Listening… ask your question, then pause.</span>
  else if (voiceNote) voiceLine = <span className="text-warn">{voiceNote}</span>
  else if (!listenOk) voiceLine = <>Voice input isn’t available in this browser (Firefox, for one, has none): type your question.{speakOk ? ' Read-aloud works.' : ''}</>
  else voiceLine = <>Tap the mic to ask by voice. Your browser turns speech into text; some browsers send the audio to their maker’s servers for that. Nothing goes to Daedalus.</>

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="min-h-0 flex-1 overflow-y-auto px-4 py-4 sm:px-5" aria-live="polite">
        {turns.length === 0 ? (
          <div className="flex flex-col gap-3">
            <p className="text-sm text-muted-foreground">
              Ask about the robots on this site: parts, cost, wiring, assembly, training. Each answer is a passage from the site or its hand-off docs ({size} passages), with a link to where it is. Nothing is made up: if the site doesn’t say, neither do I.
            </p>
            <div className="flex flex-wrap gap-2">
              {SUGGESTIONS.map(s => (
                <button key={s} type="button" onClick={() => ask(s)} className="rounded-full border border-line px-3 py-1.5 text-left text-xs text-muted-foreground hover:border-teal/50 hover:text-teal">{s}</button>
              ))}
            </div>
          </div>
        ) : (
          <div ref={list} className="flex flex-col gap-6">
            {turns.map(t => <Answer key={t.id} turn={t} robotLabel={robotLabel} speaking={speakingId === t.id} onSpeak={() => read(t)} onGo={onGo} />)}
          </div>
        )}
      </div>
      <form onSubmit={submit} className="border-t border-line px-4 pb-4 pt-3 sm:px-5">
        <div className="flex items-center gap-2">
          <label htmlFor="assistant-q" className="sr-only">Your question</label>
          <input id="assistant-q" ref={input} value={q} onChange={e => setQ(e.target.value)} autoComplete="off" maxLength={300}
            placeholder={listening ? 'Listening…' : 'Ask a question'}
            className="h-10 min-w-0 flex-1 rounded-xl border border-line bg-white/[0.03] px-3 text-sm outline-none placeholder:text-muted-foreground focus-visible:border-teal/60 focus-visible:ring-2 focus-visible:ring-teal/30" />
          {listenOk && (
            <button type="button" onClick={toggleMic} aria-pressed={listening} aria-label={listening ? 'Stop listening' : 'Ask by voice'}
              className={cn('grid size-10 shrink-0 place-items-center rounded-xl border transition', listening ? 'animate-pulse border-teal bg-teal/20 text-teal' : 'border-line text-muted-foreground hover:border-teal/50 hover:text-teal')}>
              {listening ? <MicOff className="size-4" /> : <Mic className="size-4" />}
            </button>
          )}
          <button type="submit" aria-label="Ask" disabled={!q.trim()}
            className="grid size-10 shrink-0 place-items-center rounded-xl bg-gradient-to-r from-teal-deep to-teal text-ink transition disabled:opacity-40">
            <SendHorizontal className="size-4" />
          </button>
        </div>
        <p className="mt-2 text-[11px] leading-snug text-muted-foreground">{voiceLine}</p>
      </form>
    </div>
  )
}
