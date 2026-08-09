import { describe, expect, it } from 'vitest'
import { AssetRegistry, publicAssetUrl, RUNTIME_ASSET_BUDGET } from './AssetRegistry'

const QUARANTINED_MODEL_IDS = [
  'VMC_CHAIR_ERGO_01',
  'VMC_DESK_1600_01',
  'VMC_LINEAR_LIGHT_01',
  'VMC_MONITOR_34_01',
  'VMC_VIDEOWALL_MODULE_01',
] as const

const EXPERIMENTAL_TOWER_MODEL_IDS = [
  'VMC_TOWER_EXTERIOR_GOLDEN_01_LOD0',
  'VMC_TOWER_EXTERIOR_GOLDEN_01_LOD1',
  'VMC_TOWER_EXTERIOR_GOLDEN_01_LOD2',
] as const

const EXPERIMENTAL_MONITOR_MODEL_IDS = [
  'VMC_MONITOR_CURVED_34_01_LOD1',
  'VMC_MONITOR_CURVED_34_01_LOD2',
] as const

const EXPERIMENTAL_DESK_MODEL_IDS = ['VMC_DESK_1600_MODULAR_02_LOD2'] as const

const EXPERIMENTAL_MODEL_IDS = [
  ...EXPERIMENTAL_TOWER_MODEL_IDS,
  ...EXPERIMENTAL_MONITOR_MODEL_IDS,
  ...EXPERIMENTAL_DESK_MODEL_IDS,
] as const

const APPROVED_MODEL_IDS = [
  'VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD2',
  'VMC_MONITOR_CURVED_34_03_LOD2',
  'VMC_PLANT_MODERN_POT_CC0_01_LOD3',
  'VMC_VIDEOWALL_HORIZONTAL_55_01_LOD2',
] as const

const EXPECTED_MODEL_IDS = [
  ...QUARANTINED_MODEL_IDS,
  ...EXPERIMENTAL_MODEL_IDS,
  ...APPROVED_MODEL_IDS,
].sort()

describe('asset registry', () => {
  it('keeps the five unapproved GLBs quarantined and disabled', () => {
    expect(Object.keys(AssetRegistry.models).sort()).toEqual(EXPECTED_MODEL_IDS)

    for (const id of QUARANTINED_MODEL_IDS) {
      const asset = AssetRegistry.models[id]
      expect(asset.state).toBe('quarantine')
      expect(asset.enabled).toBe(false)
      expect(asset.paths.runtime).toBeNull()
      expect(asset.paths.quarantine).toMatch(
        /^blender\/source_assets\/private\/quarantine\/VMC_[A-Z0-9_]+\.glb$/,
      )
      expect(asset.paths.previousRuntime).toMatch(/^public\/models\/VMC_[A-Z0-9_]+\.glb$/)
      expect(asset.sha256).toMatch(/^[a-f0-9]{64}$/)
      expect(asset.license.status).toBe('pending')
      expect(asset.provenance.status).toBe('incomplete')
      expect(asset.provenance.distributionApproved).toBe(false)
      expect(asset.quarantineReasons.length).toBeGreaterThan(0)
    }
  })

  it('keeps the exterior golden LODs explicitly experimental with verified provenance', () => {
    for (const id of EXPERIMENTAL_TOWER_MODEL_IDS) {
      const asset = AssetRegistry.models[id]

      expect(asset.state).toBe('experimental')
      expect(asset.enabled).toBe(true)
      expect(asset.paths.runtime).toMatch(
        /^public\/assets\/experimental\/models\/vmc-tower-exterior-golden-01-lod[0-2]\.experimental\.glb$/,
      )
      expect(asset.paths.quarantine).toBeNull()
      expect(asset.paths.previousRuntime).toBeNull()
      expect(asset.sha256).toMatch(/^[a-f0-9]{64}$/)
      expect(asset.license.status).toBe('verified')
      expect(asset.provenance.status).toBe('verified')
      expect(asset.provenance.distributionApproved).toBe(true)
      expect(asset.reviewReasons.join(' ')).toMatch(/not approved for production/i)
      expect(publicAssetUrl(asset.paths.runtime)).toMatch(
        /^\/assets\/experimental\/models\/vmc-tower-exterior-golden-01-lod[0-2]\.experimental\.glb$/,
      )
    }
  })

  it('keeps all curved monitor candidates explicitly experimental and opt-in', () => {
    const expected = {
      VMC_MONITOR_CURVED_34_01_LOD1: {
        path: 'public/assets/experimental/models/vmc-monitor-curved-34-01-lod1.experimental.glb',
        sha256: 'a79989763967ab3bc54cc49b1665c4961f022cd910ec9faaf3673b5556fe24ec',
      },
      VMC_MONITOR_CURVED_34_01_LOD2: {
        path: 'public/assets/experimental/models/vmc-monitor-curved-34-01-lod2.experimental.glb',
        sha256: 'db4a51d0929da3d7c1baf58f676439a87930988a4531b454fe0d3db94c675190',
      },
    } as const

    for (const id of EXPERIMENTAL_MONITOR_MODEL_IDS) {
      const asset = AssetRegistry.models[id]
      expect(asset.state).toBe('experimental')
      expect(asset.enabled).toBe(true)
      expect(asset.paths.runtime).toBe(expected[id].path)
      expect(asset.paths.quarantine).toBeNull()
      expect(asset.paths.previousRuntime).toBeNull()
      expect(asset.sha256).toBe(expected[id].sha256)
      expect(asset.license.status).toBe('verified')
      expect(asset.provenance.status).toBe('verified')
      expect(asset.provenance.distributionApproved).toBe(true)
      expect(asset.reviewReasons.join(' ')).toMatch(/not approved for production/i)
      expect(publicAssetUrl(asset.paths.runtime)).toBe(expected[id].path.replace(/^public/, ''))
    }
  })

  it('keeps desk02 LOD2 experimental after its global 130-root budget failure', () => {
    const desk = AssetRegistry.models.VMC_DESK_1600_MODULAR_02_LOD2

    expect(desk.state).toBe('experimental')
    expect(desk.enabled).toBe(true)
    expect(desk.paths.runtime).toBe(
      'public/assets/experimental/models/vmc-desk-1600-modular-02-lod2.experimental.glb',
    )
    expect(desk.sha256).toBe('3c9b04b16aaad12877d7cdf53bfb78ac8a892a9e7d1f6f0c207e932bd83ae8d1')
    expect(desk.budget.maxTrianglesExclusive).toBe(240)
    expect(desk.provenance.modifications.join(' ')).toMatch(/frame and laminate/i)
    expect(desk.reviewReasons.join(' ')).toMatch(/8,887 triangles/i)
    expect(desk.reviewReasons.join(' ')).toMatch(/not approved for production or default/i)
  })

  it('registers the stripped videowall LOD2 derivative for room distance', () => {
    const videowall = AssetRegistry.models.VMC_VIDEOWALL_HORIZONTAL_55_01_LOD2

    expect(videowall.state).toBe('approved')
    expect(videowall.enabled).toBe(true)
    expect(videowall.paths.runtime).toBe(
      'public/assets/approved/models/vmc-videowall-horizontal-55-01-lod2-physical.glb',
    )
    expect(videowall.sha256).toBe(
      '3e1b98cf75c2bc9c2612b53c601a642e1732c4eedb5ffd0def37f6b2a4505607',
    )
    expect(videowall.budget.maxTrianglesExclusive).toBe(73)
    expect(videowall.budget.maxTextureEdgePx).toBe(0)
    expect(videowall.provenance.modifications.join(' ')).toMatch(/4\.54\/5/i)
    expect(videowall.provenance.modifications.join(' ')).toMatch(/zero textures/i)
  })

  it('registers chair I3 LOD2 for room distance with a procedural near fallback', () => {
    const chair = AssetRegistry.models.VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD2

    expect(chair.state).toBe('approved')
    expect(chair.enabled).toBe(true)
    expect(chair.paths.runtime).toBe(
      'public/assets/approved/models/vmc-chair-hybrid-hardsurface-01-i3-lod2.glb',
    )
    expect(chair.sha256).toBe('dd5b998ae4643675e1c625066b456614fd887f7e3834474e4f8b0c259a3e2130')
    expect(chair.budget.maxTrianglesExclusive).toBe(901)
    expect(chair.provenance.modifications.join(' ')).toMatch(/4\.32\/5/i)
    expect(chair.provenance.modifications.join(' ')).toMatch(/256 px/i)
    expect(chair.fallback.description).toMatch(/near the camera/i)
    expect(chair.textureCompressionDecision).toEqual({
      status: 'small-map-exception',
      maxTextureEdgePx: 256,
      reason: expect.stringMatching(/128–256 px/i),
    })
  })

  it('registers monitor03 as the independently approved room-distance default', () => {
    const monitor03 = AssetRegistry.models.VMC_MONITOR_CURVED_34_03_LOD2

    expect(monitor03.state).toBe('approved')
    expect(monitor03.enabled).toBe(true)
    expect(monitor03.paths.runtime).toBe(
      'public/assets/approved/models/vmc-monitor-curved-34-03-lod2.glb',
    )
    expect(monitor03.sha256).toBe(
      '8ea7fa9481ac782bef8e9fd5d66fab5120d9cc101ec95df6fc6c7fa67a3db045',
    )
    expect(monitor03.provenance.modifications.join(' ')).toMatch(/4\.57\/5/i)
    expect(monitor03.provenance.modifications.join(' ')).toMatch(/room distance/i)
    expect(publicAssetUrl(monitor03.paths.runtime)).toBe(
      '/assets/approved/models/vmc-monitor-curved-34-03-lod2.glb',
    )
  })

  it('declares an explicit procedural fallback and measurable delivery budget for every model', () => {
    for (const asset of Object.values(AssetRegistry.models)) {
      expect(asset.fallback.strategy).toBe('procedural')
      expect(asset.fallback.implementation.length).toBeGreaterThan(0)
      expect(asset.budget.maxFileBytes).toBeGreaterThan(0)
      expect(asset.budget.maxTrianglesExclusive).toBeGreaterThan(0)
      expect(asset.budget.maxTextureEdgePx).toBeLessThanOrEqual(
        RUNTIME_ASSET_BUDGET.maxTextureEdgePx,
      )
      expect(asset.deliveryTarget.container).toBe('glb')
    }
  })

  it('keeps registry IDs and paths unique', () => {
    const assets = Object.values(AssetRegistry.models)
    expect(new Set(assets.map((asset) => asset.id)).size).toBe(assets.length)
    const runtimePaths = assets.map((asset) => asset.paths.runtime).filter(Boolean)
    const quarantinePaths = assets.map((asset) => asset.paths.quarantine).filter(Boolean)
    const historicalPaths = assets.map((asset) => asset.paths.previousRuntime).filter(Boolean)
    expect(new Set(runtimePaths).size).toBe(runtimePaths.length)
    expect(new Set(quarantinePaths).size).toBe(quarantinePaths.length)
    expect(new Set(historicalPaths).size).toBe(historicalPaths.length)
  })

  it('registers the independently reviewed CC0 office plant as an approved model', () => {
    const plant = AssetRegistry.models.VMC_PLANT_MODERN_POT_CC0_01_LOD3

    expect(plant.state).toBe('approved')
    expect(plant.enabled).toBe(true)
    expect(plant.sha256).toBe('5c264214bb9b4195a154407944b2e38b7b54d7c7861e6d2b6fb080163175f955')
    expect(plant.license.spdx).toBe('CC0-1.0')
    expect(plant.provenance.distributionApproved).toBe(true)
    expect(plant.budget.maxTrianglesExclusive).toBe(3_200)
    expect(plant.paths.runtime).not.toBeNull()
    if (plant.paths.runtime) {
      expect(publicAssetUrl(plant.paths.runtime)).toBe(
        '/assets/approved/models/vmc-plant-modern-pot-cc0-01-lod3.glb',
      )
    }
  })

  it('registers the approved public carpet texture with verified provenance', () => {
    const carpet = AssetRegistry.textures.VMC_CARPET_WARM_GREY_V1
    const carpetHeight = AssetRegistry.textures.VMC_CARPET_WARM_GREY_HEIGHT_V1

    expect(carpet.state).toBe('approved')
    expect(carpet.enabled).toBe(true)
    expect(carpet.maxTextureEdgePx).toBeLessThanOrEqual(RUNTIME_ASSET_BUDGET.maxTextureEdgePx)
    expect(carpet.sha256).toMatch(/^[a-f0-9]{64}$/)
    expect(carpet.license.status).toBe('verified')
    expect(carpet.provenance.status).toBe('verified')
    expect(carpet.provenance.distributionApproved).toBe(true)
    expect(publicAssetUrl(carpet.path)).toBe(
      '/assets/approved/materials/vmc-carpet-warm-grey-v1.webp',
    )
    expect(carpetHeight.state).toBe('approved')
    expect(carpetHeight.sha256).toMatch(/^[a-f0-9]{64}$/)
    expect(carpetHeight.provenance.sourceFiles).toContain(carpet.path)
    expect(publicAssetUrl(carpetHeight.path)).toBe(
      '/assets/approved/materials/vmc-carpet-warm-grey-height-v1.webp',
    )
  })

  it('registers the generated curtain-wall bay as an approved public texture', () => {
    const facade = AssetRegistry.textures.VMC_CURTAIN_WALL_PANEL_V1

    expect(facade.state).toBe('approved')
    expect(facade.enabled).toBe(true)
    expect(facade.maxTextureEdgePx).toBeLessThanOrEqual(RUNTIME_ASSET_BUDGET.maxTextureEdgePx)
    expect(facade.sha256).toBe('103375d3d228a64e490dd1c01d85deeeeb1f80fc2d86682694861780e062c836')
    expect(facade.license.status).toBe('verified')
    expect(facade.provenance.status).toBe('verified')
    expect(facade.provenance.distributionApproved).toBe(true)
    expect(publicAssetUrl(facade.path)).toBe(
      '/assets/approved/materials/vmc-curtain-wall-panel-v1.webp',
    )
  })

  it('registers the CC0 vegetation billboard with public provenance', () => {
    const tree = AssetRegistry.textures.VMC_RIVER_TREE_A_V1

    expect(tree.state).toBe('approved')
    expect(tree.enabled).toBe(true)
    expect(tree.sha256).toBe('1884846a760ff7117882a14e27571dfaeaf59adaa2db75eb0ce6a71832af72ad')
    expect(tree.license.spdx).toBe('CC0-1.0')
    expect(tree.provenance.author).toBe('Onsemeliot')
    expect(publicAssetUrl(tree.path)).toBe('/assets/approved/vegetation/vmc-river-tree-a-v1.webp')
  })

  it('registers the original day and night atmospheric panoramas as public assets', () => {
    const day = AssetRegistry.textures.VMC_RIO_HORIZON_DAY_V1
    const night = AssetRegistry.textures.VMC_RIO_HORIZON_NIGHT_V1

    for (const panorama of [day, night]) {
      expect(panorama.state).toBe('approved')
      expect(panorama.enabled).toBe(true)
      expect(panorama.maxTextureEdgePx).toBeLessThanOrEqual(RUNTIME_ASSET_BUDGET.maxTextureEdgePx)
      expect(panorama.sha256).toMatch(/^[a-f0-9]{64}$/)
      expect(panorama.license.status).toBe('verified')
      expect(panorama.provenance.status).toBe('verified')
      expect(panorama.provenance.distributionApproved).toBe(true)
    }

    expect(publicAssetUrl(day.path)).toBe(
      '/assets/approved/environments/vmc-rio-horizon-day-v1.webp',
    )
    expect(publicAssetUrl(night.path)).toBe(
      '/assets/approved/environments/vmc-rio-horizon-night-v1.webp',
    )
  })
})
