import { createContext, useContext, useMemo, useState, type ReactNode } from 'react'
import { DEFAULT_ROBOT } from './robotEntries'
import { GROUPS, STAGES, INITIAL_SPEC, INITIAL_CHAT, type GroupId, type StageStatus, type SpecField, type ChatMessage } from './project'

interface ProjectState {
  approved: Record<GroupId, boolean>
  approve: (g: GroupId) => void
  stageStatus: (stageId: string) => StageStatus
  groupStatus: (g: GroupId) => StageStatus
  progress: number // 0..1 share of stages done
  spec: SpecField[]
  setSpec: (s: SpecField[]) => void
  chat: ChatMessage[]
  setChat: (c: ChatMessage[]) => void
  video: { name: string; url: string } | null
  setVideo: (v: { name: string; url: string } | null) => void
  /** The robot picked on Design (a picker key from data/robotEntries.ts), so every page talks about the same robot. */
  robot: string
  setRobot: (r: string) => void
}

const Ctx = createContext<ProjectState | null>(null)

const ORDER: GroupId[] = GROUPS.map(g => g.id)

export function ProjectProvider({ children }: { children: ReactNode }) {
  // Demo starts with the spec confirmed and the design waiting for review.
  const [approved, setApproved] = useState<Record<GroupId, boolean>>({ understand: true, design: false, build: false, train: false })
  const [spec, setSpec] = useState(INITIAL_SPEC)
  const [chat, setChat] = useState(INITIAL_CHAT)
  const [video, setVideo] = useState<{ name: string; url: string } | null>(null)
  const [robot, setRobot] = useState(() => new URLSearchParams(window.location.search).get('robot') ?? DEFAULT_ROBOT)

  const value = useMemo<ProjectState>(() => {
    const firstOpen = ORDER.find(g => !approved[g])
    const groupStatus = (g: GroupId): StageStatus =>
      approved[g] ? 'done' : g === firstOpen ? 'active' : 'pending'
    const stageStatus = (id: string) => groupStatus(STAGES.find(s => s.id === id)!.group)
    const done = STAGES.filter(s => approved[s.group]).length
    return {
      approved,
      approve: g => setApproved(a => ({ ...a, [g]: true })),
      stageStatus,
      groupStatus,
      progress: done / STAGES.length,
      spec, setSpec, chat, setChat, video, setVideo, robot, setRobot,
    }
  }, [approved, spec, chat, video, robot])

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useProject() {
  const v = useContext(Ctx)
  if (!v) throw new Error('useProject must be used inside ProjectProvider')
  return v
}
