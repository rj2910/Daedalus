// What the site says about a spec's mass, worked out from the spec's own fields so no page repeats a figure that
// has since changed. A spec's `summary` is prose written once; its `estimates.total_mass_kg` is what the latest
// sizing found. Where the two disagree, the estimate wins.
import type { RobotSpec } from './robots'

type MassFields = Pick<RobotSpec, 'summary' | 'estimates'> & { requirements: { mass_budget_kg?: number } }

/** The spec's summary with its mass ("46 kg") replaced by the current estimate. */
export function summaryOf(spec: Pick<RobotSpec, 'summary' | 'estimates'>): string | undefined {
  const est = spec.estimates?.total_mass_kg
  if (!spec.summary || est === undefined) return spec.summary
  return spec.summary.replace(/\b\d+(?:\.\d+)?\s?kg\b/, `${est} kg`)
}

/** "44.9 kg estimate (target 38 kg, not met)", or whichever of the two the spec has. */
export function massText(spec: MassFields): string | undefined {
  const target = spec.requirements.mass_budget_kg
  const est = spec.estimates?.total_mass_kg
  if (est === undefined) return target !== undefined ? `${target} kg target` : undefined
  if (target === undefined) return `${est} kg estimate`
  return `${est} kg estimate (target ${target} kg, ${est > target ? 'not met' : 'met'})`
}
