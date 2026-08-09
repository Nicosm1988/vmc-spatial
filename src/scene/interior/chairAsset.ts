import * as THREE from 'three'
import { AssetRegistry, publicAssetUrl } from '../assets/AssetRegistry'
import type { PerformanceInstance, Vec3 } from './performanceInteriorLayout'

export const EXPERIMENTAL_CHAIR_QUERY_PARAM = import.meta.env.DEV ? 'chairAsset' : ''
export const EXPERIMENTAL_CHAIR_QUERY_VALUE = import.meta.env.DEV ? 'high-back-lod2' : ''
export const CHAIR_ASSET_QUERY_PARAM = 'chairAsset'
export const CHAIR_PROCEDURAL_QUERY_VALUE = 'procedural'
export const CHAIR_I3_QUERY_VALUE = 'hybrid-i3-lod2'
export const CHAIR_I3_APPROVED_QUERY_VALUE = 'hybrid-i3-lod2-approved'

export interface ChairI3AssetDefinition {
  variant: 'hybrid-i3-lod2-approved'
  assetUrl: string
}

const chairI3Asset = AssetRegistry.models.VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD2
if (!chairI3Asset.enabled || chairI3Asset.paths.runtime === null) {
  throw new Error('VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD2 must remain loadable')
}

export const CHAIR_I3_ASSET_DEFINITION: ChairI3AssetDefinition = {
  variant: 'hybrid-i3-lod2-approved',
  assetUrl: publicAssetUrl(chairI3Asset.paths.runtime),
}

export type ChairAssetVariant = 'procedural-demo' | 'high-back-lod2-local-review'

export function resolveChairAssetVariant(search: string, development = false): ChairAssetVariant {
  if (!development) return 'procedural-demo'
  const requested = new URLSearchParams(search).get(EXPERIMENTAL_CHAIR_QUERY_PARAM)
  return requested === EXPERIMENTAL_CHAIR_QUERY_VALUE
    ? 'high-back-lod2-local-review'
    : 'procedural-demo'
}

export function resolveChairI3AssetDefinition(search: string): ChairI3AssetDefinition | null {
  const requested = new URLSearchParams(search).get(CHAIR_ASSET_QUERY_PARAM)
  if (requested === CHAIR_PROCEDURAL_QUERY_VALUE || requested === EXPERIMENTAL_CHAIR_QUERY_VALUE) {
    return null
  }
  if (
    requested !== null &&
    requested !== CHAIR_I3_QUERY_VALUE &&
    requested !== CHAIR_I3_APPROVED_QUERY_VALUE
  ) {
    return null
  }

  return CHAIR_I3_ASSET_DEFINITION
}

/**
 * The Blender/glTF root uses the same seat anchor as the authored layout:
 * Y=0 is 490 mm above caster contact and +Z is the user-facing direction.
 * chairSeats.scale still carries the legacy procedural seat-box dimensions,
 * so the metre-scale GLB must replace that part scale with one rigid root.
 */
export function adaptChairAssetPlacements(
  placements: readonly PerformanceInstance[],
): PerformanceInstance[] {
  return placements.map((placement) => ({
    ...placement,
    position: [...placement.position],
    rotation: [...placement.rotation],
    scale: [1, 1, 1],
    color: '#ffffff',
  }))
}

/**
 * I3 is floor-pivoted at the gas-column centre, whereas the canonical layout
 * stores the procedural seat datum at Y=490 mm. Keep authored X/Z/yaw and
 * ownership, but place the imported root just above the carpet.
 */
export function adaptChairI3AssetPlacements(
  placements: readonly PerformanceInstance[],
): PerformanceInstance[] {
  return placements.map((placement) => ({
    ...placement,
    position: [placement.position[0], 0.018, placement.position[2]],
    rotation: [...placement.rotation],
    scale: [1, 1, 1],
    color: '#ffffff',
  }))
}

export function chairAssetWorldFront(placement: PerformanceInstance): Vec3 {
  const quaternion = new THREE.Quaternion().setFromEuler(new THREE.Euler(...placement.rotation))
  const front = new THREE.Vector3(0, 0, 1).applyQuaternion(quaternion).normalize()
  return [front.x, front.y, front.z]
}
