import { VMC_PISO_16 } from '../../data/vmcPiso16'
import { buildPerformanceInteriorLayout } from './performanceInteriorLayout'
import {
  adaptChairAssetPlacements,
  adaptChairI3AssetPlacements,
  chairAssetWorldFront,
  resolveChairI3AssetDefinition,
  resolveChairAssetVariant,
} from './chairAsset'
import {
  CHAIR_ASSET_EXPECTED_LOCAL_BOUNDS,
  hasExpectedChairAssetBounds,
} from './chairAssetLocalReview'

describe('development-only high-back chair asset adapter', () => {
  it('cannot opt in outside development and preserves all 176 authored roots locally', () => {
    expect(resolveChairAssetVariant('?chairAsset=high-back-lod2')).toBe('procedural-demo')
    expect(resolveChairAssetVariant('?chairAsset=high-back-lod2', true)).toBe(
      'high-back-lod2-local-review',
    )
    expect(resolveChairAssetVariant('', true)).toBe('procedural-demo')

    const source = buildPerformanceInteriorLayout(VMC_PISO_16, 'none').chairSeats
    const adapted = adaptChairAssetPlacements(source)
    expect(source).toHaveLength(176)
    expect(adapted).toHaveLength(176)
    adapted.forEach((placement, index) => {
      const original = source[index]!
      expect(placement.id).toBe(original.id)
      expect(placement.ownerId).toBe(original.ownerId)
      expect(placement.position).toEqual(original.position)
      expect(placement.rotation).toEqual(original.rotation)
      expect(original.scale).toEqual([0.5, 0.09, 0.48])
      expect(placement.scale).toEqual([1, 1, 1])
    })
  })

  it('keeps the +Z chair front aligned with the paired monitor direction', () => {
    const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
    const chairs = adaptChairAssetPlacements(layout.chairSeats)
    const monitors = new Map(
      layout.monitorFrames.map((monitor) => [
        `${monitor.ownerId}:${monitor.id.split(':').at(-1)}`,
        monitor,
      ]),
    )

    chairs.forEach((chair) => {
      const monitor = monitors.get(`${chair.ownerId}:${chair.id.split(':').at(-1)}`)
      if (!monitor) return
      const dx = monitor.position[0] - chair.position[0]
      const dz = monitor.position[2] - chair.position[2]
      const length = Math.hypot(dx, dz)
      const front = chairAssetWorldFront(chair)
      expect(front[0] * (dx / length) + front[2] * (dz / length)).toBeGreaterThan(0.999)
    })
  })

  it('uses approved I3 LOD2 by default with explicit procedural and DEV fallbacks', () => {
    expect(resolveChairI3AssetDefinition('')).toEqual({
      variant: 'hybrid-i3-lod2-approved',
      assetUrl: '/assets/approved/models/vmc-chair-hybrid-hardsurface-01-i3-lod2.glb',
    })
    expect(resolveChairI3AssetDefinition('?chairAsset=procedural')).toBeNull()
    expect(resolveChairI3AssetDefinition('?chairAsset=high-back-lod2')).toBeNull()
    expect(resolveChairI3AssetDefinition('?chairAsset=hybrid-i3-lod2-extra')).toBeNull()
    expect(resolveChairI3AssetDefinition('?chairAsset=hybrid-i3-lod2')).toEqual({
      variant: 'hybrid-i3-lod2-approved',
      assetUrl: '/assets/approved/models/vmc-chair-hybrid-hardsurface-01-i3-lod2.glb',
    })
  })

  it('moves all 176 floor-pivoted I3 roots from the seat datum onto the carpet', () => {
    const source = buildPerformanceInteriorLayout(VMC_PISO_16, 'none').chairSeats
    const adapted = adaptChairI3AssetPlacements(source)

    expect(adapted).toHaveLength(176)
    adapted.forEach((placement, index) => {
      const original = source[index]!
      expect(placement.ownerId).toBe(original.ownerId)
      expect(placement.position).toEqual([original.position[0], 0.018, original.position[2]])
      expect(placement.rotation).toEqual(original.rotation)
      expect(placement.scale).toEqual([1, 1, 1])
      expect(chairAssetWorldFront(placement)).toEqual(chairAssetWorldFront(original))
    })
  })

  it('locks the inspected seat-anchor bounds', () => {
    expect(hasExpectedChairAssetBounds(CHAIR_ASSET_EXPECTED_LOCAL_BOUNDS)).toBe(true)
    expect(
      hasExpectedChairAssetBounds({
        min: [...CHAIR_ASSET_EXPECTED_LOCAL_BOUNDS.min],
        max: [0.5, 1, 0.5],
      }),
    ).toBe(false)
    expect(CHAIR_ASSET_EXPECTED_LOCAL_BOUNDS.min[1]).toBe(-0.49)
    expect(CHAIR_ASSET_EXPECTED_LOCAL_BOUNDS.max[1]).toBe(0.751)
  })
})
