import type { ExteriorGardenModuleSpec } from '../../domain/exteriorSpec'

export interface PlanPoint {
  readonly x: number
  readonly y: number
}

export interface GardenBandBounds {
  readonly bottomMm: number
  readonly topMm: number
  readonly centerElevationMm: number
  readonly heightMm: number
  readonly widthMm: number
  readonly depthMm: number
  readonly centerMm: PlanPoint
  readonly rotationRad: number
  readonly levelCount: number
}

/**
 * A deliberately simplified triangular/convex footprint for the river prism.
 * Dimensions remain DEMO parameters; the unique east-facing tip is the only
 * architectural relationship encoded here.
 */
export function createRiverProwFootprint(widthMm: number, depthMm: number): readonly PlanPoint[] {
  if (!(widthMm > 0) || !(depthMm > 0)) {
    throw new Error('River prow dimensions must be greater than zero')
  }

  const halfWidth = widthMm / 2
  const halfDepth = depthMm / 2

  return [
    { x: halfWidth, y: 0 },
    { x: halfWidth * 0.2, y: halfDepth * 0.88 },
    { x: -halfWidth * 0.56, y: halfDepth },
    { x: -halfWidth, y: halfDepth * 0.46 },
    { x: -halfWidth, y: -halfDepth * 0.46 },
    { x: -halfWidth * 0.56, y: -halfDepth },
    { x: halfWidth * 0.2, y: -halfDepth * 0.88 },
  ]
}

/** Returns the local yaw whose +X axis points from a local origin to a world target. */
export function localYawTowardWorldTarget(
  parentYawRad: number,
  localOrigin: PlanPoint,
  worldTargetOffset: PlanPoint,
): number {
  const cosine = Math.cos(parentYawRad)
  const sine = Math.sin(parentYawRad)
  const originWorldX = localOrigin.x * cosine + localOrigin.y * sine
  const originWorldY = -localOrigin.x * sine + localOrigin.y * cosine
  const directionX = worldTargetOffset.x - originWorldX
  const directionY = worldTargetOffset.y - originWorldY
  const worldYaw = Math.atan2(-directionY, directionX)
  return worldYaw - parentYawRad
}

export function resolveGardenBandBounds(
  modules: readonly ExteriorGardenModuleSpec[],
): GardenBandBounds | null {
  const first = modules[0]
  if (!first) return null

  let bottomMm = Number.POSITIVE_INFINITY
  let topMm = Number.NEGATIVE_INFINITY
  let centerX = 0
  let centerY = 0
  let widthMm = 0
  let depthMm = 0

  for (const module of modules) {
    bottomMm = Math.min(bottomMm, module.positionMm.elevation - module.sizeMm.height / 2)
    topMm = Math.max(topMm, module.positionMm.elevation + module.sizeMm.height / 2)
    centerX += module.positionMm.x
    centerY += module.positionMm.y
    widthMm = Math.max(widthMm, module.sizeMm.width)
    depthMm = Math.max(depthMm, module.sizeMm.depth)
  }

  return {
    bottomMm,
    topMm,
    centerElevationMm: (bottomMm + topMm) / 2,
    heightMm: topMm - bottomMm,
    widthMm,
    depthMm,
    centerMm: { x: centerX / modules.length, y: centerY / modules.length },
    rotationRad: first.rotationRad,
    levelCount: modules.length,
  }
}
