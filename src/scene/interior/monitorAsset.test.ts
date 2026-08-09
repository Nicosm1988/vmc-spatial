import { VMC_PISO_16 } from '../../data/vmcPiso16'
import { buildPerformanceInteriorLayout } from './performanceInteriorLayout'
import {
  adaptMonitorAssetPlacements,
  hasExpectedMonitorAssetBounds,
  measureMonitorAssetWorldBounds,
  MONITOR_03_ASSET_EXPECTED_LOCAL_BOUNDS,
  MONITOR_03_ASSET_MATERIAL_NAMES,
  MONITOR_03_ASSET_NODE_NAMES,
  MONITOR_ASSET_EXPECTED_LOCAL_BOUNDS,
  MONITOR_ASSET_ROOT_OFFSET_Y_M,
  monitorAssetWorldFront,
  resolveMonitorAssetDefinition,
  resolveMonitorAssetVariant,
} from './monitorAsset'

describe('curved monitor asset adapter', () => {
  it('uses reviewed monitor03 by default and preserves all 130 authored roots and rotations', () => {
    expect(resolveMonitorAssetVariant('')).toBe('curved-34-03-lod2-approved')
    expect(resolveMonitorAssetVariant('?monitorAsset=procedural')).toBe('procedural-demo')
    expect(resolveMonitorAssetVariant('?monitorAsset=curved-34-lod2')).toBe(
      'curved-34-lod2-experimental',
    )
    expect(resolveMonitorAssetVariant('?monitorAsset=curved-34-03-lod2')).toBe(
      'curved-34-03-lod2-approved',
    )
    expect(resolveMonitorAssetVariant('?monitorAsset=curved-34-03-lod2-extra')).toBe(
      'curved-34-03-lod2-approved',
    )

    const source = buildPerformanceInteriorLayout(VMC_PISO_16, 'none').monitorFrames
    const adapted = adaptMonitorAssetPlacements(source)
    expect(source).toHaveLength(130)
    expect(adapted).toHaveLength(130)

    adapted.forEach((placement, index) => {
      const original = source[index]!
      expect(placement.id).toBe(original.id)
      expect(placement.ownerId).toBe(original.ownerId)
      expect(placement.position[0]).toBe(original.position[0])
      expect(placement.position[1]).toBeCloseTo(
        original.position[1] + MONITOR_ASSET_ROOT_OFFSET_Y_M,
        10,
      )
      expect(placement.position[2]).toBe(original.position[2])
      expect(placement.rotation).toEqual(original.rotation)
      expect(placement.scale).toEqual(original.scale)
    })
  })

  it('declares the monitor03 LOD2 as exactly four semantic material batches', () => {
    const definition = resolveMonitorAssetDefinition('')
    expect(definition?.variant).toBe('curved-34-03-lod2-approved')
    expect(definition?.nodeNames).toEqual(MONITOR_03_ASSET_NODE_NAMES)
    expect(definition?.materialNames).toEqual(MONITOR_03_ASSET_MATERIAL_NAMES)
    expect(Object.keys(definition?.nodeNames ?? {})).toHaveLength(4)
    expect(new Set(Object.values(definition?.materialNames ?? {}))).toEqual(
      new Set([
        'MAT_MONITOR_FRAME_BLACK_POLYMER',
        'MAT_MONITOR_SCREEN_DARK_BLUE',
        'MAT_MONITOR_STAND_DARK_METAL',
        'MAT_MONITOR_DETAIL_RUBBER',
      ]),
    )
  })

  it('keeps the declared +Z asset front facing each matching chair', () => {
    const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
    const adapted = adaptMonitorAssetPlacements(layout.monitorFrames)
    const chairs = new Map(
      layout.chairSeats.map((chair) => [`${chair.ownerId}:${chair.id.split(':').at(-1)}`, chair]),
    )

    adapted.forEach((monitor) => {
      const chair = chairs.get(`${monitor.ownerId}:${monitor.id.split(':').at(-1)}`)
      expect(chair).toBeDefined()
      if (!chair) return
      const dx = chair.position[0] - monitor.position[0]
      const dz = chair.position[2] - monitor.position[2]
      const length = Math.hypot(dx, dz)
      const front = monitorAssetWorldFront(monitor)
      expect(front[0] * (dx / length) + front[2] * (dz / length)).toBeGreaterThan(0.999)
    })
  })

  it('keeps the inspected GLB bounds on the desk-contact pivot', () => {
    expect(hasExpectedMonitorAssetBounds(MONITOR_ASSET_EXPECTED_LOCAL_BOUNDS)).toBe(true)
    expect(
      hasExpectedMonitorAssetBounds({
        min: [...MONITOR_ASSET_EXPECTED_LOCAL_BOUNDS.min],
        max: [0.6, 0.6, 0.2],
      }),
    ).toBe(false)

    const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
    const bounds = measureMonitorAssetWorldBounds(adaptMonitorAssetPlacements(layout.monitorFrames))
    expect(bounds.min[1]).toBeCloseTo(0.75195, 5)
    expect(bounds.max[1]).toBeCloseTo(1.20044, 5)
    expect(bounds.min.every(Number.isFinite)).toBe(true)
    expect(bounds.max.every(Number.isFinite)).toBe(true)
  })

  it('keeps monitor03 bounds and all 130 roots on the same desk-contact contract', () => {
    expect(
      hasExpectedMonitorAssetBounds(
        MONITOR_03_ASSET_EXPECTED_LOCAL_BOUNDS,
        0.002,
        MONITOR_03_ASSET_EXPECTED_LOCAL_BOUNDS,
      ),
    ).toBe(true)

    const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
    const adapted = adaptMonitorAssetPlacements(layout.monitorFrames)
    const bounds = measureMonitorAssetWorldBounds(adapted, MONITOR_03_ASSET_EXPECTED_LOCAL_BOUNDS)
    expect(adapted).toHaveLength(130)
    expect(bounds.min[1]).toBeCloseTo(0.75, 5)
    expect(bounds.max[1]).toBeCloseTo(1.20035, 5)

    adapted.forEach((monitor) => {
      const front = monitorAssetWorldFront(monitor)
      expect(Math.hypot(front[0], front[1], front[2])).toBeCloseTo(1, 10)
    })
  })
})
