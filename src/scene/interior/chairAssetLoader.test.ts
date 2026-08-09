import { describe, expect, it } from 'vitest'
import {
  CHAIR_I3_LOD2_EXPECTED_LOCAL_BOUNDS,
  CHAIR_I3_LOD2_MATERIAL_NAMES,
  CHAIR_I3_LOD2_NODE_NAMES,
  CHAIR_I3_SUSPENSION_ROOM_OPACITY,
  hasExpectedChairI3AssetBounds,
} from './chairAssetLoader'

describe('chair I3 LOD2 loader contract', () => {
  it('locks the inspected floor-pivoted envelope', () => {
    expect(hasExpectedChairI3AssetBounds(CHAIR_I3_LOD2_EXPECTED_LOCAL_BOUNDS)).toBe(true)
    expect(CHAIR_I3_LOD2_EXPECTED_LOCAL_BOUNDS.min[1]).toBe(0)
    expect(CHAIR_I3_LOD2_EXPECTED_LOCAL_BOUNDS.max[1]).toBeCloseTo(1.247834, 6)
  })

  it('fails closed on scale or pivot drift', () => {
    expect(
      hasExpectedChairI3AssetBounds({
        min: [-0.333972, 0.03, -0.290557],
        max: [0.330898, 1.247834, 0.349227],
      }),
    ).toBe(false)
  })

  it('declares exactly four matching semantic batches', () => {
    expect(Object.keys(CHAIR_I3_LOD2_NODE_NAMES)).toEqual([
      'frame',
      'suspension',
      'metal',
      'rubber',
    ])
    expect(Object.keys(CHAIR_I3_LOD2_MATERIAL_NAMES)).toEqual(
      Object.keys(CHAIR_I3_LOD2_NODE_NAMES),
    )
  })

  it('uses a bounded room-distance opacity instead of the aliased binary mask', () => {
    expect(CHAIR_I3_SUSPENSION_ROOM_OPACITY).toBe(0.72)
    expect(CHAIR_I3_SUSPENSION_ROOM_OPACITY).toBeGreaterThan(0.5)
    expect(CHAIR_I3_SUSPENSION_ROOM_OPACITY).toBeLessThan(1)
  })
})
