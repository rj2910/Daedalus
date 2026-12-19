import { palette as brand } from '@/lib/palette'
import type { ModelLayerId, RobotSpec } from '@/data/robots'

// Swatch colours per contract layer. Structure/links/actuators/gripper match the part colours in cad/arm.py.
export const LAYER_COLORS: Record<ModelLayerId, string> = {
  structure: '#1C2429',
  links: '#DCE6EA',
  actuators: '#2BA9BF',
  gripper: '#A8EDE4',
  electronics: '#7C8CF0',
  sensors: '#F08CC8',
  fasteners: '#9AA6AE',
  skin: '#E8C9B8',
}

export type OverlayId = 'reach' | 'waypoints' | 'grid'
export type LayerId = ModelLayerId | OverlayId

export interface LayerDef {
  id: LayerId
  name: string
  kind: 'model' | 'overlay'
  color: string
  description: string
}

const MODEL_LAYERS: { id: ModelLayerId; name: string }[] = [
  { id: 'structure', name: 'Structure' },
  { id: 'links', name: 'Links' },
  { id: 'actuators', name: 'Actuators' },
  { id: 'gripper', name: 'Gripper' },
  { id: 'electronics', name: 'Electronics' },
  { id: 'sensors', name: 'Sensors' },
  { id: 'fasteners', name: 'Fasteners' },
  { id: 'skin', name: 'Skin' },
]

const OVERLAYS: (LayerDef & { arm?: boolean })[] = [
  { id: 'reach', name: 'Reach envelope', kind: 'overlay', color: brand.tealPale, description: 'Where the gripper can get to', arm: true },
  { id: 'waypoints', name: 'Waypoints from video', kind: 'overlay', color: brand.warn, description: 'Motion extracted from your video', arm: true },
  { id: 'grid', name: 'Workspace grid', kind: 'overlay', color: '#3A4A52', description: '20 mm cells, 100 mm sections' },
]

/** The layers a robot has: model layers present in its spec (contract order), then the overlays that apply. */
export function layerDefsFor(spec: RobotSpec | null): LayerDef[] {
  const present = new Set(spec?.parts.map(p => p.layer) ?? [])
  const model: LayerDef[] = MODEL_LAYERS.filter(l => present.has(l.id)).map(l => {
    const parts = spec!.parts.filter(p => p.layer === l.id)
    const names = parts.slice(0, 3).map(p => p.name ?? p.label).join(', ')
    return {
      id: l.id, name: l.id === 'skin' && parts.every(p => p.label.startsWith('cover_')) ? 'Covers' : l.name, kind: 'model', color: LAYER_COLORS[l.id],
      description: `${parts.length} part${parts.length === 1 ? '' : 's'} · ${names}${parts.length > 3 ? '…' : ''}`,
    }
  })
  const overlays = OVERLAYS.filter(o => !o.arm || spec?.morphology === 'arm').map(({ arm: _arm, ...o }) => o)
  return [...model, ...overlays]
}

export interface LayerState { visible: boolean; opacity: number }
export type LayerStates = Record<LayerId, LayerState>

export const initialLayerStates = (): LayerStates =>
  Object.fromEntries([...MODEL_LAYERS.map(l => l.id), ...OVERLAYS.map(o => o.id)].map(id => [id, { visible: true, opacity: 1 }])) as LayerStates
