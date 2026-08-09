export interface RoomDistanceLodPolicy {
  /** Leave LOD2 at or below this distance and return to the procedural fallback. */
  nearFallbackMaxM: number
  /** Enter LOD2 at or beyond this distance. The gap is the anti-thrashing deadband. */
  roomDistanceMinM: number
}

export type RoomDistanceLodState = 'near-fallback' | 'room-distance'

export interface RoomDistancePlacement {
  id: string
  position: readonly [number, number, number]
}

export interface RoomDistanceLodPartition<T extends RoomDistancePlacement> {
  nearFallback: T[]
  roomDistance: T[]
  roomDistanceIds: ReadonlySet<string>
}

export const CHAIR_I3_ROOM_DISTANCE_POLICY = {
  nearFallbackMaxM: 4.5,
  roomDistanceMinM: 5.5,
} as const satisfies RoomDistanceLodPolicy

export const VIDEOWALL_LOD2_ROOM_DISTANCE_POLICY = {
  nearFallbackMaxM: 3.5,
  roomDistanceMinM: 4.5,
} as const satisfies RoomDistanceLodPolicy

export function validateRoomDistanceLodPolicy(policy: RoomDistanceLodPolicy) {
  if (
    !Number.isFinite(policy.nearFallbackMaxM) ||
    !Number.isFinite(policy.roomDistanceMinM) ||
    policy.nearFallbackMaxM < 0 ||
    policy.roomDistanceMinM <= policy.nearFallbackMaxM
  ) {
    throw new RangeError(
      `Invalid room-distance LOD policy: ${policy.nearFallbackMaxM}/${policy.roomDistanceMinM}`,
    )
  }
}

/**
 * Resolves one placement with a one-way threshold on each side of a deadband.
 * Invalid distance data always fails closed to the procedural near renderer.
 */
export function resolveRoomDistanceLodState(
  distanceM: number,
  previous: RoomDistanceLodState,
  policy: RoomDistanceLodPolicy,
): RoomDistanceLodState {
  validateRoomDistanceLodPolicy(policy)
  if (!Number.isFinite(distanceM) || distanceM < 0) return 'near-fallback'

  if (previous === 'room-distance') {
    return distanceM <= policy.nearFallbackMaxM ? 'near-fallback' : 'room-distance'
  }
  return distanceM >= policy.roomDistanceMinM ? 'room-distance' : 'near-fallback'
}

/**
 * Produces an exact, disjoint population split in interior-local metres. The
 * previous room-distance IDs provide per-placement hysteresis across samples.
 */
export function partitionRoomDistanceLod<T extends RoomDistancePlacement>(
  placements: readonly T[],
  cameraLocalPosition: readonly [number, number, number],
  previousRoomDistanceIds: ReadonlySet<string>,
  policy: RoomDistanceLodPolicy,
): RoomDistanceLodPartition<T> {
  validateRoomDistanceLodPolicy(policy)
  const nearFallback: T[] = []
  const roomDistance: T[] = []
  const roomDistanceIds = new Set<string>()
  const seenIds = new Set<string>()

  for (const placement of placements) {
    if (seenIds.has(placement.id)) {
      throw new Error(`Duplicate room-distance placement id: ${placement.id}`)
    }
    seenIds.add(placement.id)

    const distanceM = Math.hypot(
      placement.position[0] - cameraLocalPosition[0],
      placement.position[1] - cameraLocalPosition[1],
      placement.position[2] - cameraLocalPosition[2],
    )
    const previous: RoomDistanceLodState = previousRoomDistanceIds.has(placement.id)
      ? 'room-distance'
      : 'near-fallback'
    const next = resolveRoomDistanceLodState(distanceM, previous, policy)
    if (next === 'room-distance') {
      roomDistance.push(placement)
      roomDistanceIds.add(placement.id)
    } else {
      nearFallback.push(placement)
    }
  }

  return { nearFallback, roomDistance, roomDistanceIds }
}
