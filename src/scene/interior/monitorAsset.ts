import * as THREE from 'three'
import { AssetRegistry, publicAssetUrl } from '../assets/AssetRegistry'
import type { PerformanceInstance, Vec3 } from './performanceInteriorLayout'

export const EXPERIMENTAL_MONITOR_QUERY_PARAM = 'monitorAsset'
export const EXPERIMENTAL_MONITOR_QUERY_VALUE = 'curved-34-lod2'
export const EXPERIMENTAL_MONITOR_03_QUERY_VALUE = 'curved-34-03-lod2'
export const PROCEDURAL_MONITOR_QUERY_VALUE = 'procedural'
const experimentalMonitorAsset = AssetRegistry.models.VMC_MONITOR_CURVED_34_01_LOD2
const approvedMonitor03Asset = AssetRegistry.models.VMC_MONITOR_CURVED_34_03_LOD2
if (
  experimentalMonitorAsset.state !== 'experimental' ||
  !experimentalMonitorAsset.enabled ||
  experimentalMonitorAsset.paths.runtime === null
) {
  throw new Error('VMC_MONITOR_CURVED_34_01_LOD2 must remain an enabled experimental candidate')
}
if (
  approvedMonitor03Asset.state !== 'approved' ||
  !approvedMonitor03Asset.enabled ||
  approvedMonitor03Asset.paths.runtime === null
) {
  throw new Error('VMC_MONITOR_CURVED_34_03_LOD2 must remain an enabled approved asset')
}
export const EXPERIMENTAL_MONITOR_ASSET_URL = publicAssetUrl(
  experimentalMonitorAsset.paths.runtime,
)
export const APPROVED_MONITOR_03_ASSET_URL = publicAssetUrl(
  approvedMonitor03Asset.paths.runtime,
)

export type MonitorAssetVariant =
  | 'procedural-demo'
  | 'curved-34-lod2-experimental'
  | 'curved-34-03-lod2-approved'
export type MonitorGlbAssetVariant = Exclude<MonitorAssetVariant, 'procedural-demo'>
export type MonitorAssetPartKey = 'frame' | 'screen' | 'stand' | 'detail'

export interface MonitorAssetBounds {
  min: Vec3
  max: Vec3
}

export interface MonitorAssetDefinition {
  variant: MonitorGlbAssetVariant
  assetUrl: string
  expectedBounds: MonitorAssetBounds
  nodeNames: Record<'frame' | 'screen' | 'stand', string> & Partial<Record<'detail', string>>
  materialNames: Record<'frame' | 'screen' | 'stand', string> &
    Partial<Record<'detail', string>>
}

/**
 * The authored layout stores the monitor root at the centre of the active
 * display (Y=1.02 m). The GLB root is instead the desk-contact pivot, 270 mm
 * below that datum. X/Z, yaw and authored ownership stay untouched.
 */
export const MONITOR_ASSET_ROOT_OFFSET_Y_M = -0.27

/** Blender/glTF inspection baseline shared by the inspected LOD1/LOD2 roots. */
export const MONITOR_ASSET_EXPECTED_LOCAL_BOUNDS = {
  min: [-0.40576, 0.00195, -0.08002],
  max: [0.40576, 0.45044, 0.10608],
} as const satisfies { min: Vec3; max: Vec3 }

/** Iteration 03 LOD2 bounds inspected from the desk-contact glTF root. */
export const MONITOR_03_ASSET_EXPECTED_LOCAL_BOUNDS = {
  min: [-0.4057, 0, -0.1375],
  max: [0.4057, 0.45035, 0.0945],
} as const satisfies { min: Vec3; max: Vec3 }

export const MONITOR_ASSET_NODE_NAMES = {
  frame: 'VMC_MONITOR_CURVED_34_01_LOD2_MONITOR_FRAME_BLACK_POLYMER',
  screen: 'VMC_MONITOR_CURVED_34_01_LOD2_MONITOR_SCREEN_DARK_BLUE',
  stand: 'VMC_MONITOR_CURVED_34_01_LOD2_MONITOR_STAND_DARK_METAL',
} as const

export const MONITOR_ASSET_MATERIAL_NAMES = {
  frame: 'MAT_MONITOR_FRAME_BLACK_POLYMER',
  screen: 'MAT_MONITOR_SCREEN_DARK_BLUE',
  stand: 'MAT_MONITOR_STAND_DARK_METAL',
} as const

export const MONITOR_03_ASSET_NODE_NAMES = {
  frame: 'VMC_MONITOR_CURVED_34_03_LOD2_MONITOR_FRAME_BLACK_POLYMER',
  screen: 'VMC_MONITOR_CURVED_34_03_LOD2_MONITOR_SCREEN_DARK_BLUE',
  stand: 'VMC_MONITOR_CURVED_34_03_LOD2_MONITOR_STAND_DARK_METAL',
  detail: 'VMC_MONITOR_CURVED_34_03_LOD2_MONITOR_DETAIL_RUBBER',
} as const

export const MONITOR_03_ASSET_MATERIAL_NAMES = {
  frame: 'MAT_MONITOR_FRAME_BLACK_POLYMER',
  screen: 'MAT_MONITOR_SCREEN_DARK_BLUE',
  stand: 'MAT_MONITOR_STAND_DARK_METAL',
  detail: 'MAT_MONITOR_DETAIL_RUBBER',
} as const

export const MONITOR_ASSET_DEFINITIONS = {
  'curved-34-lod2-experimental': {
    variant: 'curved-34-lod2-experimental',
    assetUrl: EXPERIMENTAL_MONITOR_ASSET_URL,
    expectedBounds: MONITOR_ASSET_EXPECTED_LOCAL_BOUNDS,
    nodeNames: MONITOR_ASSET_NODE_NAMES,
    materialNames: MONITOR_ASSET_MATERIAL_NAMES,
  },
  'curved-34-03-lod2-approved': {
    variant: 'curved-34-03-lod2-approved',
    assetUrl: APPROVED_MONITOR_03_ASSET_URL,
    expectedBounds: MONITOR_03_ASSET_EXPECTED_LOCAL_BOUNDS,
    nodeNames: MONITOR_03_ASSET_NODE_NAMES,
    materialNames: MONITOR_03_ASSET_MATERIAL_NAMES,
  },
} as const satisfies Record<MonitorGlbAssetVariant, MonitorAssetDefinition>

export function resolveMonitorAssetVariant(search: string): MonitorAssetVariant {
  const requested = new URLSearchParams(search).get(EXPERIMENTAL_MONITOR_QUERY_PARAM)
  if (requested === PROCEDURAL_MONITOR_QUERY_VALUE) return 'procedural-demo'
  if (requested === EXPERIMENTAL_MONITOR_QUERY_VALUE) return 'curved-34-lod2-experimental'
  // Keep the reviewed query as a stable alias, but the approved room-distance
  // asset is now also the default. Unknown values fail to this safe default.
  if (requested === EXPERIMENTAL_MONITOR_03_QUERY_VALUE || requested === null) {
    return 'curved-34-03-lod2-approved'
  }
  return 'curved-34-03-lod2-approved'
}

export function resolveMonitorAssetDefinition(search: string): MonitorAssetDefinition | null {
  const variant = resolveMonitorAssetVariant(search)
  if (variant === 'procedural-demo') return null
  return MONITOR_ASSET_DEFINITIONS[variant]
}

/** Pure root adapter shared by every instanced semantic GLB batch. */
export function adaptMonitorAssetPlacements(
  placements: readonly PerformanceInstance[],
): PerformanceInstance[] {
  return placements.map((placement) => ({
    ...placement,
    position: [
      placement.position[0],
      placement.position[1] + MONITOR_ASSET_ROOT_OFFSET_Y_M,
      placement.position[2],
    ],
    rotation: [...placement.rotation],
    scale: [...placement.scale],
    // Instanced colors multiply the imported material. White preserves the
    // authored GLB materials without introducing a per-instance tint.
    color: '#ffffff',
  }))
}

/** The GLB declares +Z as its front; this converts it to world space. */
export function monitorAssetWorldFront(placement: PerformanceInstance): Vec3 {
  const quaternion = new THREE.Quaternion().setFromEuler(new THREE.Euler(...placement.rotation))
  const front = new THREE.Vector3(0, 0, 1).applyQuaternion(quaternion).normalize()
  return [front.x, front.y, front.z]
}

/** Pure bounds calculation for the known local asset box under all roots. */
export function measureMonitorAssetWorldBounds(
  placements: readonly PerformanceInstance[],
  localBounds: MonitorAssetBounds = MONITOR_ASSET_EXPECTED_LOCAL_BOUNDS,
): MonitorAssetBounds {
  if (placements.length === 0) {
    throw new RangeError('At least one monitor placement is required to measure bounds')
  }

  const localBox = new THREE.Box3(
    new THREE.Vector3(...localBounds.min),
    new THREE.Vector3(...localBounds.max),
  )
  const worldBox = new THREE.Box3()
  const matrix = new THREE.Matrix4()
  const position = new THREE.Vector3()
  const quaternion = new THREE.Quaternion()
  const rotation = new THREE.Euler()
  const scale = new THREE.Vector3()

  placements.forEach((placement) => {
    position.fromArray(placement.position)
    rotation.set(...placement.rotation)
    quaternion.setFromEuler(rotation)
    scale.fromArray(placement.scale)
    matrix.compose(position, quaternion, scale)
    worldBox.union(localBox.clone().applyMatrix4(matrix))
  })

  return {
    min: worldBox.min.toArray() as Vec3,
    max: worldBox.max.toArray() as Vec3,
  }
}

export function hasExpectedMonitorAssetBounds(
  bounds: MonitorAssetBounds,
  toleranceM = 0.002,
  expectedBounds: MonitorAssetBounds = MONITOR_ASSET_EXPECTED_LOCAL_BOUNDS,
): boolean {
  return (['min', 'max'] as const).every((edge) =>
    bounds[edge].every(
      (value, axis) =>
        Number.isFinite(value) &&
        Math.abs(value - expectedBounds[edge][axis]!) <= toleranceM,
    ),
  )
}
