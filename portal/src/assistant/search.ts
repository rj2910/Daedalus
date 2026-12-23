// Search for the site assistant: BM25 over the passages in corpus.ts, run in the browser. No model, no server: it
// finds the site's own passages and shows them as they are, so it cannot invent a figure.
import type { Passage } from './corpus'

const STOP = new Set(('a an and are as at be but by can do does for from has have how i if in into is it its me my of on or ' +
  'so than that the their them then there these they this to was we what when where which who why will with you your about ' +
  'tell show give need much many any some here should would could get got go goe through take did use used will its').split(' '))

// A few everyday words the pages say differently. Each query word also searches for these.
const ALSO: Record<string, string[]> = {
  cost: ['price', 'usd', 'total'], price: ['cost', 'usd'], expensive: ['price', 'cost'], cheap: ['price', 'cost'], buy: ['order', 'price', 'shop'],
  heavy: ['mass', 'kg', 'weight'], long: ['min', 'minutes', 'hours', 'time'], time: ['min', 'minutes', 'hours'], weigh: ['mass', 'kg', 'weight'], weight: ['mass', 'kg'], tall: ['height', 'mm'], big: ['size', 'height'],
  fast: ['speed', 'm/s'], speed: ['m/s'], quick: ['speed'], walk: ['walking', 'gait'], battery: ['cell', 'cells', '12s'],
  computer: ['jetson'], brain: ['computer', 'jetson'], motor: ['actuator', 'motors'], actuator: ['motor'], emergency: ['stop'], kill: ['stop'],
  stop: ['relay', 'button'], wire: ['wiring', 'cable'], cable: ['wiring', 'wire'], screw: ['screws'], torque: ['n·m', 'margin'],
  train: ['training', 'policy'], training: ['policy', 's3a'], simulation: ['sim', 'mujoco'], sim: ['simulation'], hardware: ['built', 'robot'],
  assemble: ['assembly', 'step'], build: ['assembly', 'parts'], arm: ['arm'],
}

const VAGUE = new Set(['heavy', 'weigh', 'tall', 'big', 'fast', 'quick', 'long', 'cheap', 'expensive'])

/** Words: lower case, split on anything but letters, digits, dots, slashes and the N·m dot; a light English stem. */
export function words(text: string): string[] {
  return text
    .toLowerCase()
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .split(/[^a-z0-9./·]+/)
    .map(w => w.replace(/^[./]+|[./]+$/g, ''))
    .filter(w => w.length > 1 || /\d/.test(w))
    .filter(w => !STOP.has(w))
    .map(stem)
}

function stem(w: string) {
  if (/\d/.test(w) || w.length < 4) return w
  if (w.endsWith('ies') && w.length > 4) return `${w.slice(0, -3)}y`
  if (/(ss|us|is)$/.test(w)) return w
  if (/(sses|shes|ches|xes)$/.test(w)) return w.slice(0, -2)
  if (w.endsWith('s')) return w.slice(0, -1)
  if (w.endsWith('ing') && w.length > 5) return w.slice(0, -3)
  if (w.endsWith('ed') && w.length > 4) return w.slice(0, -2)
  return w
}

interface Doc { p: Passage; tf: Map<string, number>; len: number }

export interface Hit { passage: Passage; score: number; terms: string[] }

export class SiteIndex {
  private docs: Doc[]
  private df = new Map<string, number>()
  private avg: number

  constructor(passages: Passage[]) {
    this.docs = passages.map(p => {
      const tf = new Map<string, number>()
      // The title counts three times, where the passage is once: a part's own name should beat a passing mention.
      const all = [...words(p.title), ...words(p.title), ...words(p.title), ...words(p.place), ...words(p.text)]
      for (const w of all) tf.set(w, (tf.get(w) ?? 0) + 1)
      return { p, tf, len: all.length }
    })
    for (const d of this.docs) for (const w of d.tf.keys()) this.df.set(w, (this.df.get(w) ?? 0) + 1)
    this.avg = this.docs.reduce((s, d) => s + d.len, 0) / Math.max(1, this.docs.length)
  }

  get size() { return this.docs.length }

  /** The best passages for a question, best first. `robot` lifts passages about the robot picked on the site. */
  search(question: string, { limit = 3, robot }: { limit?: number; robot?: string } = {}): Hit[] {
    const asked = [...new Set(words(question))]
    if (!asked.length) return []
    // Each search word, its weight, and the question word it stands for (a synonym stands for the word it came from).
    const weights = new Map<string, { weight: number; from: string }>()
    // A vague word ("heavy", "fast") is weak on its own: the site says "mass" and "m/s", and uses "heavy" in other senses.
    for (const w of asked) weights.set(w, { weight: VAGUE.has(w) ? 0.5 : 1, from: w })
    for (const w of asked) for (const a of ALSO[w] ?? []) for (const s of words(a)) if (!weights.has(s)) weights.set(s, { weight: VAGUE.has(w) ? 1 : 0.7, from: w })
    // Short questions need every word; longer ones at least half of them. Otherwise "the meaning of life" finds "life".
    const needed = asked.length <= 2 ? asked.length : Math.ceil(asked.length / 2)
    const N = this.docs.length, k1 = 1.2, b = 0.75
    const hits: Hit[] = []
    for (const d of this.docs) {
      let score = 0
      const found: string[] = []
      const covered = new Set<string>()
      for (const [w, { weight, from }] of weights) {
        const f = d.tf.get(w)
        if (!f) continue
        const n = this.df.get(w) ?? 0
        const idf = Math.log(1 + (N - n + 0.5) / (n + 0.5))
        score += weight * idf * (f * (k1 + 1)) / (f + k1 * (1 - b + b * d.len / this.avg))
        found.push(w)
        covered.add(from)
      }
      if (!score || covered.size < needed) continue
      // Passages that hold more of the question's words come first.
      score *= 0.5 + covered.size / asked.length
      if (robot && d.p.robot === robot) score *= 1.25
      hits.push({ passage: d.p, score, terms: found })
    }
    hits.sort((a, b) => b.score - a.score)
    const top = hits[0]?.score ?? 0
    // A weak best match is not an answer; keep only passages near the best one.
    if (top < 2) return []
    // One passage per section: a long doc section is cut in blocks, and two blocks of it say less than two sections.
    const seen = new Set<string>()
    return hits.filter(h => {
      const key = `${h.passage.place}|${h.passage.title}`
      if (seen.has(key)) return false
      seen.add(key)
      return h.score >= top * 0.45
    }).slice(0, limit)
  }
}

/** The sentences of a passage that answer the question best, in their own order, with the words to mark. */
export function excerpt(text: string, terms: string[], max = 360): string {
  if (text.length <= max) return text
  // A sentence ends at . ! or ? followed by a space, so "$16,880.06" and "1.42 m/s" stay whole.
  const sentences = text.split(/(?<=[.!?])\s+/).map(s => s.trim()).filter(Boolean)
  // A sentence with a price always stays: it is what the cost `*` after the passage is about.
  const scored = sentences.map((s, i) => ({ s, i, n: words(s).filter(w => terms.includes(w)).length + (/\$\s?\d/.test(s) ? 100 : 0) }))
  const picked = [...scored].sort((a, b) => b.n - a.n || a.i - b.i)
  const keep: typeof scored = []
  let len = 0
  for (const x of picked) {
    if (keep.length && len + x.s.length > max) continue
    keep.push(x)
    len += x.s.length
    if (len > max * 0.7) break
  }
  keep.sort((a, b) => a.i - b.i)
  return keep.map((x, j) => (j > 0 && x.i !== keep[j - 1].i + 1 ? `… ${x.s}` : x.s)).join(' ') + (keep[keep.length - 1].i < sentences.length - 1 ? ' …' : '')
}
