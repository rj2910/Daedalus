// What the site assistant can answer from: passages built at build time from the same data the pages show, plus the
// streamlined humanoid's hand-off docs (handoff/streamlined/*.md, read through the `?handoff` loader in vite.config.ts). Nothing is written here by hand, so the assistant
// cannot drift from the pages. Loaded only when the assistant is opened.
import { ROBOT_ENTRIES, DEFAULT_ROBOT, robotKey } from '@/data/robotEntries'
import { GROUPS as PART_GROUPS, NOT_CHOSEN, basket, money } from '@/data/humanoidParts'
import { HARDWARE, INITIAL_SPEC, WIRING_STEPS } from '@/data/project'
import { budgetAssumptions, budgetFor, costFor, ROUGH_ROWS, usd } from '@/data/costs'
import { BUS, POWER, PROPOSALS, ROUTE_FACTS, RULES, STOP, type Fact } from '@/data/humanoidWiring'
import { GUIDE, SCREWS, SCREW_TOTAL } from '@/data/assembly'
import { RUNTIME_LINES, S3A_LINES } from '@/data/training'
import { summaryOf } from '@/data/specText'
import { summary as streamlinedSummary, requirements as streamlinedReq, estimates as streamlinedEst } from '../../../spec/examples/humanoid_streamlined.robot.json'

export interface Passage {
  id: string
  /** What the passage is about, e.g. a part's name or a doc section's heading. */
  title: string
  /** Where it is on the site or in the docs, e.g. "Build · Parts to buy". */
  place: string
  text: string
  /** A page of the site (router path, may end in #section), or a URL. */
  href: string
  external?: boolean
  /** The document behind a page line, when the page links one. */
  source?: { label: string; url: string }
  /** The robot it is about. */
  robot?: string
  /** It states a price: show the cost `*`, filled from this robot's cost entry when the price is one of its parts. */
  cost?: { robot?: string; example?: boolean; budget?: boolean }
}

const STREAMLINED = 'humanoid_streamlined'
const withRobot = (path: string, robot: string, hash = '') => `${path}${robot === DEFAULT_ROBOT ? '' : `?robot=${robot}`}${hash}`
const clean = (s: string) => s.replace(/\s+/g, ' ').trim()

function robots(): Passage[] {
  return ROBOT_ENTRIES.map(e => ({
    id: `robot:${robotKey(e)}`, title: e.label, place: 'Design · Robots', text: `${e.label}: ${e.blurb}. Status: ${e.pending}.`,
    href: withRobot('/design', robotKey(e)), robot: robotKey(e),
  }))
}

function specs(): Passage[] {
  const r = streamlinedReq
  return [
    {
      id: 'spec:streamlined', title: 'Streamlined humanoid: its spec, height and mass', place: 'Understand · Spec', robot: STREAMLINED, href: '/describe',
      text: clean(`${summaryOf({ summary: streamlinedSummary, estimates: streamlinedEst })} Task: ${r.task}. Standing height ${r.height_mm} mm. Payload ${r.payload_kg} kg. Estimated mass ${streamlinedEst.total_mass_kg} kg (motors ${streamlinedEst.actuator_mass_kg} kg), against a mass target of ${r.mass_budget_kg} kg${streamlinedEst.total_mass_kg > r.mass_budget_kg ? ' (not met)' : ''}. Torque margin target ${r.torque_margin_target}×.`),
    },
    {
      id: 'spec:streamlined-budget', title: 'Streamlined humanoid: rough budget and how it splits', place: 'Build · Rough budget', robot: STREAMLINED, href: '/build#budget',
      text: `Rough budget: about ${usd(budgetFor(STREAMLINED)!.usd)} for one hobbyist build. ${budgetAssumptions(STREAMLINED).join(' ')} Rough estimates: ${ROUGH_ROWS[STREAMLINED].map(r => `${r.item} ${usd(r.usd)}`).join('; ')}.`,
      cost: { robot: STREAMLINED, budget: true },
    },
    {
      id: 'spec:arm', title: 'Bench sorting arm: its spec (scripted demo)', place: 'Understand · Spec', robot: 'arm', href: withRobot('/describe', 'arm'),
      text: INITIAL_SPEC.map(f => `${f.label}: ${f.value}.`).join(' ') + ' This is the scripted demo spec for the bench arm.',
      cost: { robot: 'arm', budget: true },
    },
  ]
}

function costs(): Passage[] {
  return [STREAMLINED, 'arm'].flatMap(id => {
    const c = costFor(id)
    if (!c) return []
    const name = id === 'arm' ? 'bench arm' : 'streamlined humanoid'
    return [{
      id: `cost:${id}`, title: `What the ${name} costs`, place: 'Build · Parts to buy', robot: id, href: withRobot('/build', id, id === 'arm' ? '' : '#parts'),
      text: clean(`${usd(c.total)}: ${c.what}${c.complete ? '' : ', not the full cost'}. ${c.missing ? `${c.complete ? 'Also not counted' : 'Not priced yet'}: ${c.missing}` : ''} ${c.source}`),
      cost: { robot: id },
    }]
  })
}

function streamlinedParts(): Passage[] {
  const out: Passage[] = []
  for (const g of PART_GROUPS) {
    if (g.intro) out.push({ id: `parts:${g.name}`, title: g.name, place: 'Build · Parts to buy', text: g.intro, href: '/build#parts', robot: STREAMLINED })
    for (const p of g.parts) {
      const b = basket(p.qty, p.price)
      const each = p.price?.each !== undefined ? `${money(p.price.each)} each` : p.price?.pack ? `${money(p.price.pack.price)} for ${p.price.pack.n}` : ''
      const price = b ? ` Price: ${each}; ${money(b.sum)} for ${p.qty}.` : ' No price yet.'
      out.push({
        id: `part:${g.name}:${p.name}`, title: p.name, place: `Build · Parts to buy · ${g.name}`, robot: STREAMLINED, href: '/build#parts',
        text: clean(`${p.name} (${p.where}): ${[p.maker, p.model].filter(Boolean).join(' ')}, ${p.qty} needed.${price} ${p.note ?? ''}`),
        source: p.links[0], cost: b ? { robot: STREAMLINED } : undefined,
      })
    }
  }
  for (const p of NOT_CHOSEN) {
    out.push({
      id: `open:${p.name}`, title: `${p.name} (not chosen yet)`, place: 'Build · Parts to buy · Not chosen yet', robot: STREAMLINED, href: '/build#parts',
      text: clean(`${p.need} ${p.example ? `Example: ${p.example}.` : ''} ${p.price ? `Example price: ${p.price} (not in the total).` : ''}`),
      source: p.links?.[0], cost: p.price ? { robot: STREAMLINED, example: true } : undefined,
    })
  }
  return out
}

function armBuild(): Passage[] {
  return [
    ...HARDWARE.map(h => ({
      id: `arm:${h.item}`, title: h.item, place: 'Build · Bench arm · Parts to buy', robot: 'arm', href: withRobot('/build', 'arm'),
      text: `${h.item}: ${h.qty} needed, ${usd(h.unitUsd)} each (illustrative), ${usd(h.qty * h.unitUsd)} in all.`, cost: { robot: 'arm' },
    })),
    { id: 'arm:wiring', title: 'Bench arm wiring', place: 'Build · Bench arm · Wiring', robot: 'arm', href: withRobot('/build', 'arm'), text: WIRING_STEPS.join('. ') + '.' },
  ]
}

function wiring(): Passage[] {
  const facts = (list: Fact[], section: string) => list.map((f, i) => ({
    id: `wiring:${section}:${i}`, title: `Wiring · ${section}`, place: 'Build · Wiring', robot: STREAMLINED, href: '/build#wiring',
    text: clean(`${f.text} (${f.status === 'checked' ? `Checked against: ${f.by}` : 'Our proposal, not built or tested'}.)`),
  }))
  return [
    ...facts(RULES, 'Motor rules from the makers’ sheets'), ...facts(BUS, 'Motor bus (CAN)'), ...facts(POWER, 'Power from the battery'),
    ...facts(STOP, 'Emergency stop'), ...facts(ROUTE_FACTS, 'Cable routes through the joints'),
    ...PROPOSALS.map((p, i) => ({
      id: `wiring:proposal:${i}`, title: p.title, place: 'Build · Wiring · Proposals', robot: STREAMLINED, href: '/build#wiring-proposal',
      text: clean(`Open item: ${p.open}. ${p.points.join(' ')} To check: ${p.check} (Proposal: nothing here is bought, built or tested.)`),
    })),
  ]
}

function assembly(): Passage[] {
  const screws: Passage = {
    id: 'screws', title: 'Screws for the assembly', place: 'Build · Assembly', robot: STREAMLINED, href: '/build#steps',
    text: `${SCREW_TOTAL} screws in all, over ${GUIDE.steps.length} steps: ${SCREWS.map(r => `${r.count} × ${r.size} ${r.head}`).join(', ')}.`,
  }
  return [screws, ...GUIDE.steps.map((s, i) => ({
    id: `step:${i}`, title: `Step ${i + 1}: ${s.title}`, place: `Build · Assembly · ${s.chapter}`, robot: STREAMLINED, href: '/build#steps',
    text: clean(`${s.text} Check: ${s.check}${s.times > 1 ? ` Do this ${s.times} times.` : ''} ${s.screws.map(q => `${q.count} × ${q.size} ${q.head}, ${q.torque} N·m`).join('; ')} ${s.note ?? ''}`),
  }))]
}

function training(): Passage[] {
  return [...S3A_LINES, ...RUNTIME_LINES].map(l => ({
    id: `train:${l.what}`, title: `Walking policy S3a · ${l.what}`, place: 'Train & deploy · Walking policy S3a (simulation, not yet on hardware)', robot: STREAMLINED,
    href: '/train', text: l.detail, source: l.src.url.startsWith('http') ? l.src : undefined,
  }))
}

// ---- hand-off docs ------------------------------------------------------------------------------------------------

const DOCS = import.meta.glob<string>('../../../handoff/streamlined/*.md', { query: '?handoff', import: 'default', eager: true })
const DOC_URL = 'https://github.com/rj2910/Daedalus/blob/main/handoff/streamlined/'

/** GitHub's heading anchor: lower case, punctuation dropped, spaces to hyphens. */
export const githubSlug = (heading: string) =>
  heading.toLowerCase().replace(/[^\p{L}\p{N}\s_-]/gu, '').trim().replace(/\s/g, '-')

/** Markdown to plain text: links keep their words, tables become "a · b" lines, emphasis and code marks go. */
export function plain(md: string) {
  return md
    .split('\n')
    .filter(l => !/^\s*\|?\s*:?-{3,}/.test(l))
    .map(l => (/^\s*\|/.test(l) ? l.replace(/^\s*\||\|\s*$/g, '').split('|').map(c => c.trim()).filter(Boolean).join(' · ') + '.' : l))
    .join('\n')
    .replace(/!\[[^\]]*\]\([^)]*\)/g, '')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/<!--[\s\S]*?-->/g, '')
    .replace(/`([^`\n]+)`/g, '$1')
    .replace(/\*\*([^*\n]+)\*\*/g, '$1')
    .replace(/(^|[\s(])[*_]([^*_\s][^*_\n]*?)[*_](?=[\s).,;:!?]|$)/gm, '$1$2')
    .replace(/^\s*[-*+]\s+/gm, '')
    .replace(/^\s*\d+\.\s+/gm, '')
}

/** Split a doc into passages: one per heading, long sections cut into blocks of about 700 characters at line ends. */
function docPassages(file: string, md: string): Passage[] {
  const name = file.split('/').pop()!
  const out: Passage[] = []
  let docTitle = name
  let heading = ''
  let lines: string[] = []
  const flush = () => {
    const blocks: string[] = []
    let cur = ''
    for (const l of plain(lines.join('\n')).split('\n').map(clean).filter(Boolean)) {
      if (cur && cur.length + l.length > 700) { blocks.push(cur); cur = '' }
      cur = cur ? `${cur} ${l}` : l
    }
    if (cur) blocks.push(cur)
    blocks.forEach((text, i) => out.push({
      id: `doc:${name}:${heading}:${i}`, title: heading || docTitle, place: `Hand-off docs · ${name}${heading ? ` · ${heading}` : ''}`,
      text, href: `${DOC_URL}${name}${heading ? `#${githubSlug(heading)}` : ''}`, external: true, robot: STREAMLINED,
    }))
    lines = []
  }
  for (const line of md.split('\n')) {
    const h = /^(#{1,4})\s+(.*)$/.exec(line)
    if (h) {
      flush()
      if (h[1].length === 1) { docTitle = plain(h[2]).trim(); heading = '' } else heading = plain(h[2]).trim()
    } else lines.push(line)
  }
  flush()
  return out
}

function docs(): Passage[] {
  return Object.entries(DOCS).sort(([a], [b]) => a.localeCompare(b)).flatMap(([file, md]) => docPassages(file, md))
}

/** A dollar figure anywhere in the text: such a passage always carries the cost `*`. */
const PRICE = /(US)?\$\s?\d|\d\s?USD\b/

export const PASSAGES: Passage[] = [
  ...robots(), ...specs(), ...costs(), ...streamlinedParts(), ...armBuild(), ...wiring(), ...assembly(), ...training(), ...docs(),
].map(p => (p.cost || !PRICE.test(p.text) ? p : { ...p, cost: {} }))
