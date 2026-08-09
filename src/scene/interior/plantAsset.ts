import type { PerformanceInstance } from './performanceInteriorLayout'

/**
 * The reviewed GLB is floor-pivoted. The procedural layout stores the centre
 * of its former pot primitive, so only the horizontal anchor and yaw survive.
 */
export function adaptPlantAssetPlacements(
  placements: readonly PerformanceInstance[],
): PerformanceInstance[] {
  return placements.map((placement, index) => ({
    ...placement,
    position: [placement.position[0], 0.018, placement.position[2]],
    rotation: [0, placement.rotation[1] + (index % 2 === 0 ? -0.22 : 0.31), 0],
    scale: [1.12, 1.12, 1.12],
    color: '#ffffff',
  }))
}
