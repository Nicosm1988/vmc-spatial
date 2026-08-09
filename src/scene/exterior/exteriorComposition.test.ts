import { describe, expect, it } from 'vitest'
import { EXTERIOR_DEMO_SPEC } from '../../domain/exteriorSpec'
import {
  createRiverProwFootprint,
  localYawTowardWorldTarget,
  resolveGardenBandBounds,
} from './exteriorComposition'

describe('exterior visual composition', () => {
  it('creates a symmetric river prism with one unambiguous prow tip', () => {
    const footprint = createRiverProwFootprint(57_600, 49_600)
    const maximumX = Math.max(...footprint.map((point) => point.x))
    const tips = footprint.filter((point) => point.x === maximumX)

    expect(tips).toEqual([{ x: 28_800, y: 0 }])
    expect(Math.min(...footprint.map((point) => point.x))).toBe(-28_800)
    expect(Math.max(...footprint.map((point) => point.y))).toBe(24_800)
    expect(Math.min(...footprint.map((point) => point.y))).toBe(-24_800)
  })

  it('orients the prow axis toward the conceptual river after the 45 degree parent rotation', () => {
    const prow = EXTERIOR_DEMO_SPEC.massing.find((volume) => volume.kind === 'river-prow')
    const water = EXTERIOR_DEMO_SPEC.site.elements.find((element) => element.kind === 'water')
    expect(prow).toBeDefined()
    expect(water).toBeDefined()
    if (!prow || !water) return

    const localYaw = localYawTowardWorldTarget(
      EXTERIOR_DEMO_SPEC.rotationRad,
      prow.centerMm,
      water.centerMm,
    )
    const worldYaw = localYaw + EXTERIOR_DEMO_SPEC.rotationRad

    expect(Math.cos(worldYaw)).toBeCloseTo(1, 6)
    expect(Math.sin(worldYaw)).toBeCloseTo(0, 6)
  })

  it('resolves the six-module garden as one continuous high-rise void', () => {
    const bounds = resolveGardenBandBounds(EXTERIOR_DEMO_SPEC.garden.modules)

    expect(bounds).toMatchObject({
      bottomMm: 50_000,
      topMm: 76_400,
      centerElevationMm: 63_200,
      heightMm: 26_400,
      widthMm: 30_000,
      levelCount: 6,
    })
  })
})
