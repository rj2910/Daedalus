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

/** "38 kg target", with "(not met: estimate 44.9 kg)" when the estimate is over it. */
export function massBudgetText(spec: MassFields): string | undefined {
  const budget = spec.requirements.mass_budget_kg
  if (budget === undefined) return undefined
  const est = spec.estimates?.total_mass_kg
  return est !== undefined && est > budget ? `${budget} kg target (not met: estimate ${est} kg)` : `${budget} kg target`
}
