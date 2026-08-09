import type { ExteriorDetail } from '../../domain/exteriorSpec'
import { AssetRegistry, publicAssetUrl } from '../assets/AssetRegistry'

export const GOLDEN_TOWER_QUERY_PARAM = 'towerExterior'
export const GOLDEN_TOWER_QUERY_VALUE = 'golden-01'
export const CONTROL3_TOWER_QUERY_VALUE = import.meta.env.DEV ? 'gcba-control3' : ''

export type TowerExteriorVariant =
  | 'procedural-demo'
  | 'golden-01-experimental'
  | 'gcba-control3-local-review'

const GOLDEN_TOWER_ASSET_BY_DETAIL = {
  near: 'VMC_TOWER_EXTERIOR_GOLDEN_01_LOD0',
  mid: 'VMC_TOWER_EXTERIOR_GOLDEN_01_LOD1',
  far: 'VMC_TOWER_EXTERIOR_GOLDEN_01_LOD2',
} as const satisfies Record<ExteriorDetail, keyof typeof AssetRegistry.models>

export function resolveTowerExteriorVariant(
  search: string,
  development = import.meta.env.DEV,
): TowerExteriorVariant {
  const requestedVariant = new URLSearchParams(search).get(GOLDEN_TOWER_QUERY_PARAM)
  if (development && requestedVariant === CONTROL3_TOWER_QUERY_VALUE) {
    return 'gcba-control3-local-review'
  }
  return requestedVariant === GOLDEN_TOWER_QUERY_VALUE
    ? 'golden-01-experimental'
    : 'procedural-demo'
}

const CONTROL3_TOWER_ASSET_BY_DETAIL = import.meta.env.DEV
  ? {
      near: {
        id: 'VMC_TOWER_GCBA_PBR_CONTROL3_01_LOD0',
        url: '/blender/exports/VMC_TOWER_GCBA_PBR_CONTROL3_01_LOD0.working.glb',
      },
      mid: {
        id: 'VMC_TOWER_GCBA_PBR_CONTROL3_01_LOD1',
        url: '/blender/exports/VMC_TOWER_GCBA_PBR_CONTROL3_01_LOD1.working.glb',
      },
      far: {
        id: 'VMC_TOWER_GCBA_PBR_CONTROL3_01_LOD2',
        url: '/blender/exports/VMC_TOWER_GCBA_PBR_CONTROL3_01_LOD2.working.glb',
      },
    }
  : null

export function resolveGoldenTowerAsset(detail: ExteriorDetail) {
  const id = GOLDEN_TOWER_ASSET_BY_DETAIL[detail]
  const asset = AssetRegistry.models[id]

  if (asset.state !== 'experimental' || !asset.enabled || asset.paths.runtime === null) {
    throw new Error(`${id} must remain an enabled experimental runtime candidate`)
  }

  return {
    id,
    state: asset.state,
    url: publicAssetUrl(asset.paths.runtime),
  } as const
}

export function resolveControl3TowerAsset(detail: ExteriorDetail) {
  const asset = CONTROL3_TOWER_ASSET_BY_DETAIL?.[detail]
  if (!asset) {
    throw new Error('The GCBA Control 3 tower is available only for local visual review')
  }

  return {
    ...asset,
    state: 'local-review',
  } as const
}
