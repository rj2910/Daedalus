// What the Design checkpoint says about cost, per robot. Each figure comes from the same parts list its Build page shows.
import { HARDWARE_TOTAL } from '@/data/project'
import { KNOWN_TOTAL, money } from '@/data/humanoidParts'

/** The Design checkpoint sentence for one robot, with that robot's own cost or a plain note that it has none yet. */
export function designCheckpoint(robotName: string, robotId: string | undefined): string {
  const review = (what: string) => `Review the ${robotName}, ${what}, then approve to generate the print kit.`
  if (robotId === 'arm') return review(`the motors and the $${HARDWARE_TOTAL} hardware estimate`)
  if (robotId === 'humanoid_streamlined')
    return review(`the motors and the ${money(KNOWN_TOTAL)} of known part prices (not the full cost: machined parts and electronics are not priced yet)`)
  return `Review the ${robotName} and its motors, then approve to generate the print kit. This robot has no hardware estimate yet.`
}
