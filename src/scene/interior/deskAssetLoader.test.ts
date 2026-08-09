import { DESK_ASSET_EXPECTED_BOUNDS } from './deskAsset'
import { hasExpectedDeskAssetBounds } from './deskAssetLoader'

describe('desk asset loader contract', () => {
  it('accepts only finite bounds within the two-millimetre inspection tolerance', () => {
    expect(hasExpectedDeskAssetBounds(DESK_ASSET_EXPECTED_BOUNDS, DESK_ASSET_EXPECTED_BOUNDS)).toBe(
      true,
    )
    expect(
      hasExpectedDeskAssetBounds(
        { min: [-0.8, 0, -0.4], max: [0.8, 1.065, 0.4] },
        DESK_ASSET_EXPECTED_BOUNDS,
      ),
    ).toBe(false)
    expect(
      hasExpectedDeskAssetBounds(
        { min: [-0.8, Number.NaN, -0.4], max: [0.8, 1.06, 0.4] },
        DESK_ASSET_EXPECTED_BOUNDS,
      ),
    ).toBe(false)
  })
})
