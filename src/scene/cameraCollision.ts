export const HUMAN_COLLISION_CLEARANCE_M = 0.55

/**
 * Returns a non-negative translation that stops the eye before a raycast hit.
 * Keeping this arithmetic pure makes the browser-specific raycast policy easy
 * to regression-test without creating a WebGL context.
 */
export function resolveWalkTravelDistance(
  requestedDistanceM: number,
  nearestHitDistanceM: number | null,
  clearanceM = HUMAN_COLLISION_CLEARANCE_M,
) {
  if (!Number.isFinite(requestedDistanceM) || requestedDistanceM <= 0) return 0
  if (
    nearestHitDistanceM === null ||
    !Number.isFinite(nearestHitDistanceM) ||
    nearestHitDistanceM > requestedDistanceM + clearanceM
  ) {
    return requestedDistanceM
  }
  return Math.max(0, Math.min(requestedDistanceM, nearestHitDistanceM - clearanceM))
}
