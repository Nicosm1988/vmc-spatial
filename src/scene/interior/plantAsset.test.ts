import { VMC_PISO_16 } from '../../data/vmcPiso16'
import { buildPerformanceInteriorLayout } from './performanceInteriorLayout'
import { adaptPlantAssetPlacements } from './plantAsset'
import {
  hasExpectedPlantAssetBounds,
  PLANT_ASSET_EXPECTED_BOUNDS,
} from './approvedPlantAsset'

describe('approved modern plant asset adapter', () => {
  it('preserves both authored anchors while replacing the procedural primitives', () => {
    const source = buildPerformanceInteriorLayout(VMC_PISO_16, 'none').heroPlanterPots
    const adapted = adaptPlantAssetPlacements(source)
    expect(source).toHaveLength(2)
    expect(adapted).toHaveLength(2)
    adapted.forEach((placement, index) => {
      const original = source[index]!
      expect(placement.id).toBe(original.id)
      expect(placement.ownerId).toBe(original.ownerId)
      expect(placement.position[0]).toBe(original.position[0])
      expect(placement.position[1]).toBe(0.018)
      expect(placement.position[2]).toBe(original.position[2])
      expect(placement.scale).toEqual([1.12, 1.12, 1.12])
      expect(placement.color).toBe('#ffffff')
    })
  })

  it('locks the inspected floor-pivoted bounds', () => {
    expect(hasExpectedPlantAssetBounds(PLANT_ASSET_EXPECTED_BOUNDS)).toBe(true)
    expect(
      hasExpectedPlantAssetBounds({
        min: [...PLANT_ASSET_EXPECTED_BOUNDS.min],
        max: [0.4, 1, 0.4],
      }),
    ).toBe(false)
  })
})
