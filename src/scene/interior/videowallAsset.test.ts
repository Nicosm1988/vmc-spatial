import { VMC_PISO_16 } from '../../data/vmcPiso16'
import { buildPerformanceInteriorLayout } from './performanceInteriorLayout'
import {
  adaptVideowallAssetPlacements,
  adaptVideowallDashboardPlacements,
  VIDEOWALL_ACTIVE_GLASS_CENTER_Z_M,
  VIDEOWALL_ACTIVE_WIDTH_M,
  VIDEOWALL_ASSET_NODE_NAMES,
  VIDEOWALL_DASHBOARD_VARIANTS,
  VIDEOWALL_MODULE_HEIGHT_M,
  VIDEOWALL_MODULE_WIDTH_M,
  VIDEOWALL_ROOT_BEHIND_BEZEL_CENTER_M,
  VIDEOWALL_RUNTIME_PHYSICAL_PARTS,
  resolveVideowallAssetDefinition,
  videowallDashboardVariant,
  videowallWorldFront,
} from './videowallAsset'

function dot(a: readonly number[], b: readonly number[]) {
  return a.reduce((sum, value, index) => sum + value * b[index]!, 0)
}

describe('horizontal videowall asset adapter', () => {
  const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')

  it('uses the stripped approved derivative by default with a procedural escape hatch', () => {
    expect(resolveVideowallAssetDefinition('')).toEqual({
      variant: 'horizontal-55-01-lod2-approved',
      assetUrl: '/assets/approved/models/vmc-videowall-horizontal-55-01-lod2-physical.glb',
    })
    expect(resolveVideowallAssetDefinition('?videowallAsset=procedural')).toBeNull()
    expect(
      resolveVideowallAssetDefinition('?videowallAsset=horizontal-55-01-lod2-extra'),
    ).toBeNull()
    expect(resolveVideowallAssetDefinition('?videowallAsset=horizontal-55-01-lod2')).toEqual({
      variant: 'horizontal-55-01-lod2-approved',
      assetUrl: '/assets/approved/models/vmc-videowall-horizontal-55-01-lod2-physical.glb',
    })
  })

  it('keeps all 98 modules horizontal, wall-attached and room-facing', () => {
    const roots = adaptVideowallAssetPlacements(layout.videoWallBezels)

    expect(roots).toHaveLength(98)
    roots.forEach((root, index) => {
      const bezel = layout.videoWallBezels[index]!
      const front = videowallWorldFront(bezel)
      const displacement = root.position.map((value, axis) => value - bezel.position[axis]!)

      expect(root.ownerId).toBe(bezel.ownerId)
      expect(root.id).toContain(':videowall-asset:')
      expect(dot(displacement, front)).toBeCloseTo(-VIDEOWALL_ROOT_BEHIND_BEZEL_CENTER_M, 8)
      expect(root.scale[0] * VIDEOWALL_MODULE_WIDTH_M).toBeCloseTo(bezel.scale[0], 8)
      expect(root.scale[1] * VIDEOWALL_MODULE_HEIGHT_M).toBeCloseTo(bezel.scale[1], 8)
      expect(bezel.scale[0] / bezel.scale[1]).toBeCloseTo(16 / 9, 8)
      expect(front[1]).toBe(0)
    })
  })

  it('aligns one runtime dashboard plane to each asset glass centre', () => {
    const roots = adaptVideowallAssetPlacements(layout.videoWallBezels)
    const dashboards = adaptVideowallDashboardPlacements(
      layout.videoWallScreens,
      layout.videoWallBezels,
    )

    expect(dashboards).toHaveLength(98)
    dashboards.forEach((dashboard, index) => {
      const bezel = layout.videoWallBezels[index]!
      const root = roots[index]!
      const front = videowallWorldFront(bezel)
      const displacement = dashboard.position.map((value, axis) => value - root.position[axis]!)

      expect(dashboard.ownerId).toBe(bezel.ownerId)
      expect(dot(displacement, front)).toBeCloseTo(VIDEOWALL_ACTIVE_GLASS_CENTER_Z_M, 8)
      expect(dashboard.scale[0]).toBeCloseTo(
        bezel.scale[0] * (VIDEOWALL_ACTIVE_WIDTH_M / VIDEOWALL_MODULE_WIDTH_M),
        8,
      )
      expect(dashboard.scale[0] / dashboard.scale[1]).toBeCloseTo(16 / 9, 8)
      expect(dashboard.scale[2]).toBe(1)
    })
  })

  it('excludes the exported glass and distributes eight coordinated variants', () => {
    expect(VIDEOWALL_RUNTIME_PHYSICAL_PARTS).toEqual(['casing', 'rear', 'indicator', 'bracket'])
    expect(Object.values(VIDEOWALL_ASSET_NODE_NAMES)).not.toContain('VIDEOWALL_ACTIVE_GLASS')
    expect(Array.from({ length: 16 }, (_, index) => videowallDashboardVariant(index))).toEqual([
      0, 1, 2, 3, 4, 5, 6, 7, 0, 1, 2, 3, 4, 5, 6, 7,
    ])
    expect(VIDEOWALL_DASHBOARD_VARIANTS).toBe(8)
  })

  it('fails closed if the canonical screen and bezel populations diverge', () => {
    expect(() =>
      adaptVideowallDashboardPlacements(layout.videoWallScreens.slice(1), layout.videoWallBezels),
    ).toThrow(/count mismatch/i)
  })
})
