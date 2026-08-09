import type { PerformanceInstance } from './performanceInteriorLayout'
import { AssetRegistry, publicAssetUrl } from '../assets/AssetRegistry'

export const DESK_ASSET_ID = 'VMC_DESK_1600_MODULAR_02_LOD2'
export const EXPERIMENTAL_DESK_QUERY_PARAM = 'deskAsset'
export const EXPERIMENTAL_DESK_QUERY_VALUE = 'modular-02-lod2'

const experimentalDeskAsset = AssetRegistry.models.VMC_DESK_1600_MODULAR_02_LOD2
if (
  experimentalDeskAsset.state !== 'experimental' ||
  !experimentalDeskAsset.enabled ||
  experimentalDeskAsset.paths.runtime === null
) {
  throw new Error('VMC_DESK_1600_MODULAR_02_LOD2 must remain an enabled experimental candidate')
}

export const EXPERIMENTAL_DESK_ASSET_URL = publicAssetUrl(
  experimentalDeskAsset.paths.runtime,
)
export const DESK_ASSET_EXPECTED_BOUNDS = {
  min: [-0.8, 0, -0.4],
  max: [0.8, 1.06, 0.4],
} as const

/**
 * Only these two batches replace procedural geometry. The exported divider
 * and pedestal stay deliberately excluded because the canonical room layout
 * owns shared divider spans and handed storage for all 130 workstations.
 */
export const DESK_ASSET_NODE_NAMES = {
  frame: 'VMC_DESK_1600_MODULAR_02_LOD2_DESK02_FRAME_POWDER_WHITE',
  laminate: 'VMC_DESK_1600_MODULAR_02_LOD2_DESK02_LAMINATE_WARM_WHITE',
} as const

export const DESK_ASSET_MATERIAL_NAMES = {
  frame: 'MAT_DESK02_FRAME_POWDER_WHITE',
  laminate: 'MAT_DESK02_LAMINATE_WARM_WHITE',
} as const

export const DESK_ASSET_EXCLUDED_NODE_NAMES = {
  divider: 'VMC_DESK_1600_MODULAR_02_LOD2_DESK02_DIVIDER_PALE_OLIVE_FABRIC',
  pedestal: 'VMC_DESK_1600_MODULAR_02_LOD2_DESK02_PEDESTAL_LIGHT_GREY',
} as const

export const DESK_ASSET_EXCLUDED_MATERIAL_NAMES = {
  divider: 'MAT_DESK02_DIVIDER_PALE_OLIVE_FABRIC',
  pedestal: 'MAT_DESK02_PEDESTAL_LIGHT_GREY',
} as const

export type DeskAssetPartKey = keyof typeof DESK_ASSET_NODE_NAMES

export interface DeskAssetDefinition {
  variant: 'modular-02-lod2-experimental'
  assetUrl: string
  expectedBounds: typeof DESK_ASSET_EXPECTED_BOUNDS
  nodeNames: typeof DESK_ASSET_NODE_NAMES
  materialNames: typeof DESK_ASSET_MATERIAL_NAMES
}

export function resolveDeskAssetDefinition(search: string): DeskAssetDefinition | null {
  const requested = new URLSearchParams(search).get(EXPERIMENTAL_DESK_QUERY_PARAM)
  if (requested !== EXPERIMENTAL_DESK_QUERY_VALUE) return null
  return {
    variant: 'modular-02-lod2-experimental',
    assetUrl: EXPERIMENTAL_DESK_ASSET_URL,
    expectedBounds: DESK_ASSET_EXPECTED_BOUNDS,
    nodeNames: DESK_ASSET_NODE_NAMES,
    materialNames: DESK_ASSET_MATERIAL_NAMES,
  }
}

/** Distance from a workstation centre to its monitor anchor, toward the divider. */
export const DESK_ASSET_MONITOR_REAR_OFFSET_M = 0.25

/**
 * Reuses the 130 authored monitor anchors as workstation roots.  The desk
 * asset's +Z front and floor-centre pivot then face the same seated user as the
 * paired monitor. Runtime integration must use this root only for the frame,
 * top and cable-path batches; the authored shared dividers, pedestals and
 * drawer fronts remain separate so their handedness and counts cannot change.
 */
export function adaptDeskAssetPlacements(
  monitorFrames: readonly PerformanceInstance[],
): PerformanceInstance[] {
  return monitorFrames.map((monitor) => {
    const yaw = monitor.rotation[1]
    return {
      ...monitor,
      id: monitor.id.replace(':monitor-frame:', ':desk-asset:'),
      position: [
        monitor.position[0] + Math.sin(yaw) * DESK_ASSET_MONITOR_REAR_OFFSET_M,
        0,
        monitor.position[2] + Math.cos(yaw) * DESK_ASSET_MONITOR_REAR_OFFSET_M,
      ],
      scale: [1, 1, 1],
      color: '#ffffff',
    }
  })
}
