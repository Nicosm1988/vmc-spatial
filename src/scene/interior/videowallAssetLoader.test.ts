import { describe, expect, it } from 'vitest'
import {
  VIDEOWALL_ASSET_EXPECTED_LOCAL_BOUNDS,
  hasExpectedVideowallAssetBounds,
} from './videowallAssetLoader'
import {
  VIDEOWALL_RUNTIME_PHYSICAL_PARTS,
  VIDEOWALL_RUNTIME_PHYSICAL_TRIANGLES,
} from './videowallAsset'

describe('videowall asset loader contract', () => {
  it('accepts the inspected LOD2 envelope', () => {
    expect(hasExpectedVideowallAssetBounds(VIDEOWALL_ASSET_EXPECTED_LOCAL_BOUNDS)).toBe(true)
  })

  it('fails closed when the wall-contact depth or horizontal format drifts', () => {
    expect(
      hasExpectedVideowallAssetBounds({
        min: [-0.6075, -0.346, -0.05],
        max: [0.6075, 0.4, 0.071],
      }),
    ).toBe(false)
    expect(
      hasExpectedVideowallAssetBounds({
        min: [-0.6075, -0.346, -0.08],
        max: [0.6075, 0.346, 0.071],
      }),
    ).toBe(false)
  })

  it('locks the stripped physical runtime contract', () => {
    expect(VIDEOWALL_RUNTIME_PHYSICAL_PARTS).toEqual(['casing', 'rear', 'indicator', 'bracket'])
    expect(VIDEOWALL_RUNTIME_PHYSICAL_TRIANGLES).toBe(72)
  })
})
