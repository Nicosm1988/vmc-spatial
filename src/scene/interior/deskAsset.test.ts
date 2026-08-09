import { describe, expect, it } from 'vitest'
import { VMC_PISO_16 } from '../../data/vmcPiso16'
import { buildPerformanceInteriorLayout } from './performanceInteriorLayout'
import {
  adaptDeskAssetPlacements,
  DESK_ASSET_EXPECTED_BOUNDS,
  DESK_ASSET_EXCLUDED_MATERIAL_NAMES,
  DESK_ASSET_EXCLUDED_NODE_NAMES,
  DESK_ASSET_MATERIAL_NAMES,
  DESK_ASSET_MONITOR_REAR_OFFSET_M,
  DESK_ASSET_NODE_NAMES,
  resolveDeskAssetDefinition,
} from './deskAsset'

function workstationKey(id: string) {
  return id.split(':').at(-1)
}

describe('reviewed modular desk adapter', () => {
  const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
  const placements = adaptDeskAssetPlacements(layout.monitorFrames)

  it('preserves exactly one floor-centred desk root per authored workstation', () => {
    expect(layout.monitorFrames).toHaveLength(130)
    expect(placements).toHaveLength(130)
    expect(new Set(placements.map(({ id }) => id)).size).toBe(130)
    expect(placements.every(({ position, scale }) => position[1] === 0 && scale.every((v) => v === 1))).toBe(
      true,
    )
  })

  it('keeps each monitor 250 mm behind the desk root in asset-local space', () => {
    placements.forEach((desk, index) => {
      const monitor = layout.monitorFrames[index]
      expect(monitor).toBeDefined()
      if (!monitor) return
      expect(desk.rotation).toEqual(monitor.rotation)
      const dx = monitor.position[0] - desk.position[0]
      const dz = monitor.position[2] - desk.position[2]
      const yaw = desk.rotation[1]
      const localX = Math.cos(yaw) * dx - Math.sin(yaw) * dz
      const localZ = Math.sin(yaw) * dx + Math.cos(yaw) * dz
      expect(localX).toBeCloseTo(0, 6)
      expect(localZ).toBeCloseTo(-DESK_ASSET_MONITOR_REAR_OFFSET_M, 6)
    })
  })

  it('keeps pedestal ownership external so the authored handedness cannot be overwritten', () => {
    const deskKeys = placements.map((desk) => `${desk.ownerId}:${workstationKey(desk.id)}`).sort()
    const pedestalKeys = layout.storagePedestals
      .map((pedestal) => `${pedestal.ownerId}:${workstationKey(pedestal.id)}`)
      .sort()

    expect(deskKeys).toEqual(pedestalKeys)
    expect(layout.storagePedestals).toHaveLength(130)
    expect(layout.storageDrawerFronts).toHaveLength(390)
  })

  it('allows only frame and laminate batches to replace procedural desk geometry', () => {
    expect(Object.keys(DESK_ASSET_NODE_NAMES)).toEqual(['frame', 'laminate'])
    expect(Object.values(DESK_ASSET_NODE_NAMES).join(' ')).not.toMatch(/divider|pedestal/i)
    expect(Object.values(DESK_ASSET_MATERIAL_NAMES).join(' ')).not.toMatch(/divider|pedestal/i)
    expect(Object.keys(DESK_ASSET_EXCLUDED_NODE_NAMES)).toEqual(['divider', 'pedestal'])
    expect(Object.keys(DESK_ASSET_EXCLUDED_MATERIAL_NAMES)).toEqual(['divider', 'pedestal'])
    expect(DESK_ASSET_EXPECTED_BOUNDS).toEqual({
      min: [-0.8, 0, -0.4],
      max: [0.8, 1.06, 0.4],
    })
  })

  it('keeps the full-floor candidate behind one exact query value', () => {
    expect(resolveDeskAssetDefinition('')).toBeNull()
    expect(resolveDeskAssetDefinition('?deskAsset=modular-02-lod2-extra')).toBeNull()
    const definition = resolveDeskAssetDefinition('?deskAsset=modular-02-lod2')
    expect(definition?.variant).toBe('modular-02-lod2-experimental')
    expect(definition?.assetUrl).toBe(
      '/assets/experimental/models/vmc-desk-1600-modular-02-lod2.experimental.glb',
    )
  })
})
