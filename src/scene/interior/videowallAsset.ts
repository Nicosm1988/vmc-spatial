import type { PerformanceInstance, Vec3 } from './performanceInteriorLayout'
import { AssetRegistry, publicAssetUrl } from '../assets/AssetRegistry'

export const VIDEOWALL_ASSET_ID = 'VMC_VIDEOWALL_HORIZONTAL_55_01_LOD2'
export const VIDEOWALL_DASHBOARD_VARIANTS = 8
export const VIDEOWALL_ASSET_QUERY_PARAM = 'videowallAsset'
export const VIDEOWALL_ASSET_QUERY_VALUE = 'horizontal-55-01-lod2'
export const VIDEOWALL_ASSET_APPROVED_QUERY_VALUE = 'horizontal-55-01-lod2-approved'
export const VIDEOWALL_PROCEDURAL_QUERY_VALUE = 'procedural'

export type VideowallAssetVariant = 'horizontal-55-01-lod2-approved'

export interface VideowallAssetDefinition {
  variant: VideowallAssetVariant
  assetUrl: string
}

const videowallAsset = AssetRegistry.models.VMC_VIDEOWALL_HORIZONTAL_55_01_LOD2
if (!videowallAsset.enabled || videowallAsset.paths.runtime === null) {
  throw new Error('VMC_VIDEOWALL_HORIZONTAL_55_01_LOD2 must remain loadable for its A/B gate')
}

export const VIDEOWALL_ASSET_DEFINITION: VideowallAssetDefinition = {
  variant: VIDEOWALL_ASSET_APPROVED_QUERY_VALUE,
  assetUrl: publicAssetUrl(videowallAsset.paths.runtime),
}

/** Authored outer dimensions of the approved horizontal 55-inch module. */
export const VIDEOWALL_MODULE_WIDTH_M = 1.215
export const VIDEOWALL_MODULE_HEIGHT_M = 0.692
export const VIDEOWALL_ACTIVE_WIDTH_M = 1.196
export const VIDEOWALL_ACTIVE_HEIGHT_M = VIDEOWALL_ACTIVE_WIDTH_M * (9 / 16)
export const VIDEOWALL_RUNTIME_PHYSICAL_TRIANGLES = 72

/**
 * The GLB root is the wall-contact plane. The procedural bezel centre sits
 * 10 mm in front of the structural wall, so moving it back by this amount
 * keeps every module attached to the existing surveyed wall rather than
 * floating in front of it.
 */
export const VIDEOWALL_ROOT_BEHIND_BEZEL_CENTER_M = 0.01

/** Active-glass centre measured from the wall-contact glTF root. */
export const VIDEOWALL_ACTIVE_GLASS_CENTER_Z_M = 0.0655

export const VIDEOWALL_ASSET_NODE_NAMES = {
  casing: 'VIDEOWALL_OUTER_CASING',
  rear: 'VIDEOWALL_REAR_SILHOUETTE',
  indicator: 'VIDEOWALL_STATUS_INDICATOR',
  bracket: 'VIDEOWALL_WALL_BRACKET_LOD2',
} as const

export const VIDEOWALL_ASSET_MATERIAL_NAMES = {
  casing: 'MAT_VIDEOWALL_SHELL_BLACK_POLYMER',
  rear: 'MAT_VIDEOWALL_REAR_MATTE',
  indicator: 'MAT_VIDEOWALL_INDICATOR',
  bracket: 'MAT_VIDEOWALL_BRACKET_METAL',
} as const

export type VideowallAssetPartKey = keyof typeof VIDEOWALL_ASSET_NODE_NAMES

/**
 * The approved runtime derivative physically omits the active-glass mesh.
 * Runtime keeps one lightweight dashboard plane per display so all 98 screens
 * can use eight coordinated data variants without cloning the GLB material or
 * rendering two coplanar screen surfaces.
 */
export const VIDEOWALL_RUNTIME_PHYSICAL_PARTS = Object.keys(
  VIDEOWALL_ASSET_NODE_NAMES,
) as VideowallAssetPartKey[]

export function resolveVideowallAssetDefinition(search: string): VideowallAssetDefinition | null {
  const requested = new URLSearchParams(search).get(VIDEOWALL_ASSET_QUERY_PARAM)
  if (requested === VIDEOWALL_PROCEDURAL_QUERY_VALUE) return null
  if (
    requested !== null &&
    requested !== VIDEOWALL_ASSET_QUERY_VALUE &&
    requested !== VIDEOWALL_ASSET_APPROVED_QUERY_VALUE
  ) {
    return null
  }

  return VIDEOWALL_ASSET_DEFINITION
}

export function videowallWorldFront(placement: PerformanceInstance): Vec3 {
  const yaw = placement.rotation[1]
  return [Math.sin(yaw), 0, Math.cos(yaw)]
}

function moveAlongFront(position: Vec3, front: Vec3, distanceM: number): Vec3 {
  return [
    position[0] + front[0] * distanceM,
    position[1] + front[1] * distanceM,
    position[2] + front[2] * distanceM,
  ]
}

/**
 * Converts each authored bezel anchor into a wall-contact GLB root. Scale is
 * fitted independently on X/Y because the room allocation is exact 16:9 while
 * the manufactured outer casing includes a narrow asymmetric bezel.
 */
export function adaptVideowallAssetPlacements(
  bezels: readonly PerformanceInstance[],
): PerformanceInstance[] {
  return bezels.map((bezel) => {
    const front = videowallWorldFront(bezel)
    return {
      ...bezel,
      id: bezel.id.replace(':video-bezel:', ':videowall-asset:'),
      position: moveAlongFront(bezel.position, front, -VIDEOWALL_ROOT_BEHIND_BEZEL_CENTER_M),
      scale: [
        bezel.scale[0] / VIDEOWALL_MODULE_WIDTH_M,
        bezel.scale[1] / VIDEOWALL_MODULE_HEIGHT_M,
        1,
      ],
      color: '#ffffff',
    }
  })
}

/**
 * Aligns the retained runtime dashboard planes with the omitted GLB glass.
 * The input arrays are index-paired by the canonical layout builder.
 */
export function adaptVideowallDashboardPlacements(
  screens: readonly PerformanceInstance[],
  bezels: readonly PerformanceInstance[],
): PerformanceInstance[] {
  if (screens.length !== bezels.length) {
    throw new RangeError(
      `Videowall screen/bezel count mismatch: ${screens.length}/${bezels.length}`,
    )
  }

  return screens.map((screen, index) => {
    const bezel = bezels[index]!
    if (screen.ownerId !== bezel.ownerId) {
      throw new Error(
        `Videowall screen/bezel ownership mismatch at ${index}: ${screen.ownerId}/${bezel.ownerId}`,
      )
    }
    const front = videowallWorldFront(bezel)
    const root = moveAlongFront(bezel.position, front, -VIDEOWALL_ROOT_BEHIND_BEZEL_CENTER_M)
    const activeWidth = bezel.scale[0] * (VIDEOWALL_ACTIVE_WIDTH_M / VIDEOWALL_MODULE_WIDTH_M)

    return {
      ...screen,
      position: moveAlongFront(root, front, VIDEOWALL_ACTIVE_GLASS_CENTER_Z_M),
      rotation: [...bezel.rotation],
      // Z=1 is deliberate: runtime renders this placement with PlaneGeometry.
      scale: [activeWidth, activeWidth * (9 / 16), 1],
      color: '#ffffff',
    }
  })
}

export function videowallDashboardVariant(index: number): number {
  if (!Number.isInteger(index) || index < 0) {
    throw new RangeError(`Videowall dashboard index must be a non-negative integer: ${index}`)
  }
  return index % VIDEOWALL_DASHBOARD_VARIANTS
}
