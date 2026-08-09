import type { PerformanceInstance, Vec3 } from './performanceInteriorLayout'

export type SpatialLod = 'near' | 'far' | 'culled'

export interface SpatialPartition {
  key: string
  center: Vec3
  radiusM: number
  placements: PerformanceInstance[]
}

export interface SpatialLodPolicy {
  nearDistanceM: number
  cullDistanceM: number
  hysteresisM: number
}

export const DEFAULT_INTERIOR_LOD_POLICY: SpatialLodPolicy = {
  nearDistanceM: 10,
  cullDistanceM: 58,
  hysteresisM: 1.5,
}

/**
 * Keeps repeated room-distance furniture in independently cullable cells.
 * Twelve metres is large enough to preserve the low draw-call count while
 * preventing a whole-floor InstancedMesh bound from defeating the frustum.
 */
export const ROOM_DISTANCE_INSTANCE_CELL_SIZE_M = 12

function partitionKey(placement: PerformanceInstance, cellSizeM: number) {
  const cellX = Math.floor(placement.position[0] / cellSizeM)
  const cellZ = Math.floor(placement.position[2] / cellSizeM)
  return `${cellX}:${cellZ}`
}

/**
 * Splits a large instanced batch into stable world-space cells so Three can
 * frustum-cull each cell independently.  Input order is preserved inside each
 * cell and every placement is emitted exactly once.
 */
export function partitionInstances(
  placements: readonly PerformanceInstance[],
  cellSizeM = 10,
): SpatialPartition[] {
  if (!Number.isFinite(cellSizeM) || cellSizeM <= 0) {
    throw new Error('Spatial cell size must be a positive finite number')
  }

  const cells = new Map<string, PerformanceInstance[]>()
  placements.forEach((placement) => {
    const key = partitionKey(placement, cellSizeM)
    const cell = cells.get(key)
    if (cell) cell.push(placement)
    else cells.set(key, [placement])
  })

  return [...cells.entries()]
    .sort(([left], [right]) => left.localeCompare(right, 'en', { numeric: true }))
    .map(([key, cellPlacements]) => {
      const center: Vec3 = [
        cellPlacements.reduce((sum, placement) => sum + placement.position[0], 0) /
          cellPlacements.length,
        cellPlacements.reduce((sum, placement) => sum + placement.position[1], 0) /
          cellPlacements.length,
        cellPlacements.reduce((sum, placement) => sum + placement.position[2], 0) /
          cellPlacements.length,
      ]
      const radiusM = cellPlacements.reduce((radius, placement) => {
        const dx = placement.position[0] - center[0]
        const dy = placement.position[1] - center[1]
        const dz = placement.position[2] - center[2]
        const halfDiagonal =
          Math.hypot(placement.scale[0], placement.scale[1], placement.scale[2]) * 0.5
        return Math.max(radius, Math.hypot(dx, dy, dz) + halfDiagonal)
      }, 0)
      return { key, center, radiusM, placements: cellPlacements }
    })
}

export function distanceToPartition(point: Vec3, partition: SpatialPartition) {
  return Math.max(
    0,
    Math.hypot(
      point[0] - partition.center[0],
      point[1] - partition.center[1],
      point[2] - partition.center[2],
    ) - partition.radiusM,
  )
}

/** Resolves LOD with symmetric hysteresis to prevent camera-boundary flicker. */
export function resolveSpatialLod(
  distanceM: number,
  previous: SpatialLod | null,
  policy: SpatialLodPolicy = DEFAULT_INTERIOR_LOD_POLICY,
): SpatialLod {
  if (!Number.isFinite(distanceM) || distanceM < 0) {
    throw new Error('Spatial LOD distance must be a finite non-negative number')
  }
  if (
    policy.nearDistanceM <= 0 ||
    policy.cullDistanceM <= policy.nearDistanceM ||
    policy.hysteresisM < 0
  ) {
    throw new Error('Spatial LOD thresholds are invalid')
  }

  if (previous === 'near' && distanceM <= policy.nearDistanceM + policy.hysteresisM) {
    return 'near'
  }
  if (previous === 'culled' && distanceM >= policy.cullDistanceM - policy.hysteresisM) {
    return 'culled'
  }
  if (
    previous === 'far' &&
    distanceM > policy.nearDistanceM - policy.hysteresisM &&
    distanceM < policy.cullDistanceM + policy.hysteresisM
  ) {
    return 'far'
  }
  if (distanceM <= policy.nearDistanceM) return 'near'
  if (distanceM >= policy.cullDistanceM) return 'culled'
  return 'far'
}
