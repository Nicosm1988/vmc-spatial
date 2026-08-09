export const RUNTIME_ASSET_BUDGET = {
  maxDrawCalls: 200,
  maxVisibleTriangles: 250_000,
  maxTextureEdgePx: 2_048,
  provisionalMaxModelFileBytes: 2 * 1_024 * 1_024,
} as const

export type AssetState = 'approved' | 'experimental' | 'quarantine'
export type AssetSensitivity = 'public' | 'restricted' | 'unclassified'
export type Sha256Hex = string

export interface ModelAssetBudget {
  /** Exclusive upper bound, matching the wording used by the asset standard. */
  maxTrianglesExclusive: number
  maxTextureEdgePx: number
  maxFileBytes: number
  triangleBasis: 'asset-standard' | 'phase-1-provisional'
}

export interface PendingAssetLicense {
  status: 'pending'
  spdx: null
  url: null
  attribution: null
  reason: string
}

export interface VerifiedAssetLicense {
  status: 'verified'
  spdx: string
  url: string
  attribution: string | null
}

export type AssetLicense = PendingAssetLicense | VerifiedAssetLicense

export interface IncompleteAssetProvenance {
  status: 'incomplete'
  sourceFiles: readonly string[]
  sourceUrl: string | null
  author: string | null
  acquiredAt: string | null
  modifications: readonly string[]
  sensitivity: AssetSensitivity
  distributionApproved: false
  approvedBy: null
  approvedAt: null
}

export interface VerifiedAssetProvenance {
  status: 'verified'
  sourceFiles: readonly string[]
  sourceUrl: string
  author: string
  acquiredAt: string
  modifications: readonly string[]
  sensitivity: 'public'
  distributionApproved: true
  approvedBy: string
  approvedAt: string
}

export type AssetProvenance = IncompleteAssetProvenance | VerifiedAssetProvenance

export interface TextureAssetRecord {
  id: string
  kind: 'texture'
  label: string
  state: 'approved'
  enabled: true
  path: `public/${string}`
  mediaType: 'image/webp'
  sha256: Sha256Hex
  maxTextureEdgePx: number
  license: VerifiedAssetLicense
  provenance: VerifiedAssetProvenance
}

export interface ProceduralAssetFallback {
  strategy: 'procedural'
  implementation: string
  description: string
}

export interface ModelAssetPaths {
  /** Only enabled approved or experimental records may expose a runtime path. */
  runtime: `public/${string}.glb` | null
  /** Ignored local custody path. It may be absent in a clean clone. */
  quarantine: `blender/source_assets/private/quarantine/${string}.glb` | null
  /** Historical path only; quarantine records must not be loaded from it at runtime. */
  previousRuntime: `public/models/${string}.glb` | null
}

interface ModelAssetBase {
  id: string
  kind: 'model'
  label: string
  paths: ModelAssetPaths
  sha256: Sha256Hex
  budget: ModelAssetBudget
  deliveryTarget: {
    container: 'glb'
    geometryCompression: 'meshopt-preferred'
    textureCompression: 'ktx2-if-textured-and-measured'
  }
  textureCompressionDecision?: {
    status: 'small-map-exception'
    maxTextureEdgePx: number
    reason: string
  }
  fallback: ProceduralAssetFallback
}

export type ModelAssetRecord =
  | (ModelAssetBase & {
      state: 'approved'
      enabled: true
      license: VerifiedAssetLicense
      provenance: VerifiedAssetProvenance
      quarantineReasons: readonly []
    })
  | (ModelAssetBase & {
      /** Runtime A/B candidate with legal provenance but pending visual acceptance. */
      state: 'experimental'
      enabled: true
      license: VerifiedAssetLicense
      provenance: VerifiedAssetProvenance
      reviewReasons: readonly [string, ...string[]]
      quarantineReasons: readonly []
    })
  | (ModelAssetBase & {
      state: 'quarantine'
      enabled: false
      license: AssetLicense
      provenance: AssetProvenance
      quarantineReasons: readonly [string, ...string[]]
    })

export interface AssetRegistryDefinition {
  schemaVersion: 1
  models: Record<string, ModelAssetRecord>
  materials: Record<string, never>
  textures: Record<string, TextureAssetRecord>
}

const pendingLicense: PendingAssetLicense = {
  status: 'pending',
  spdx: null,
  url: null,
  attribution: null,
  reason: 'No redistributable license or owner authorization is recorded.',
}

const quarantineReasons = [
  'Source, author, transformations and approval are incomplete.',
  'Redistribution license is pending.',
  'Optimized delivery and multiplied runtime cost have not been approved.',
] as const

const deliveryTarget = {
  container: 'glb',
  geometryCompression: 'meshopt-preferred',
  textureCompression: 'ktx2-if-textured-and-measured',
} as const

const defaultBudget = {
  maxTextureEdgePx: RUNTIME_ASSET_BUDGET.maxTextureEdgePx,
  maxFileBytes: RUNTIME_ASSET_BUDGET.provisionalMaxModelFileBytes,
} as const

const experimentalTowerLicense: VerifiedAssetLicense = {
  status: 'verified',
  spdx: 'LicenseRef-VMC-Spatial-Project-Authored',
  url: 'https://github.com/Nicosm1988/vmc-spatial/blob/main/ASSET_POLICY.md',
  attribution: null,
}

const experimentalTowerProvenance: VerifiedAssetProvenance = {
  status: 'verified',
  sourceFiles: [
    'blender/scripts/build_tower_exterior_golden.py',
    'blender/source/VMC_TOWER_EXTERIOR_GOLDEN_01.blend',
  ],
  sourceUrl: 'https://github.com/Nicosm1988/vmc-spatial',
  author: 'VMC Spatial project; reproducible Blender generation',
  acquiredAt: '2026-08-09T00:11:35Z',
  modifications: [
    'Authored from public textual facts already recorded in docs/EXTERIOR_REFERENCE.md; no reference image, official logo, CAD/BIM or restricted evidence was copied.',
    'Built in meters with a technical floor-16 datum at local elevation zero; horizontal geometry remains DEMO / NO VERIFICADO.',
    'Optimized with glTF Transform 4.4.2 and EXT_meshopt_compression while preserving semantic nodes for the shared-world reveal.',
  ],
  sensitivity: 'public',
  distributionApproved: true,
  approvedBy: 'Repository owner request for an experimental runtime A/B candidate',
  approvedAt: '2026-08-09T00:11:35Z',
}

const experimentalTowerFallback: ProceduralAssetFallback = {
  strategy: 'procedural',
  implementation: 'scene/exterior/TowerExterior:procedural-demo',
  description: 'Keep the current procedural exterior mounted during load failure and A/B review.',
}

const experimentalTowerReviewReasons = [
  'Visual A/B acceptance is pending; this candidate is not approved for production promotion.',
] as const

const experimentalMonitorProvenance: VerifiedAssetProvenance = {
  status: 'verified',
  sourceFiles: [
    'blender/scripts/generate_workstation_modular.py',
    'blender/source/VMC_WORKSTATION_MODULAR_01.blend',
    'blender/exports/VMC_MONITOR_CURVED_34_01_LOD1.working.glb',
    'public/assets/experimental/models/vmc-monitor-curved-34-01-lod1.experimental.glb',
  ],
  sourceUrl: 'https://github.com/Nicosm1988/vmc-spatial',
  author: 'VMC Spatial Studio; original reproducible Blender asset',
  acquiredAt: '2026-08-09T00:24:00Z',
  modifications: [
    'Original project-authored geometry at one Blender unit per metre; no photograph, external texture, logo or manufacturer model is embedded.',
    'Approximate observable proportions remain DEMO / NO VERIFICADO.',
    'LOD1 is consolidated into three semantic material batches and exported with applied transforms and EXT_meshopt_compression.',
    'Runtime use is opt-in for local visual and performance A/B review; this record does not approve production promotion.',
  ],
  sensitivity: 'public',
  distributionApproved: true,
  approvedBy: 'Repository owner request for an experimental runtime A/B candidate',
  approvedAt: '2026-08-09T00:24:00Z',
}

const experimentalMonitorLod2Provenance: VerifiedAssetProvenance = {
  status: 'verified',
  sourceFiles: [
    'blender/scripts/generate_workstation_modular.py',
    'blender/source/VMC_WORKSTATION_MODULAR_01.blend',
    'blender/exports/VMC_MONITOR_CURVED_34_01_LOD2.working.glb',
    'public/assets/experimental/models/vmc-monitor-curved-34-01-lod2.experimental.glb',
  ],
  sourceUrl: 'https://github.com/Nicosm1988/vmc-spatial',
  author: 'VMC Spatial Studio; original reproducible Blender asset',
  acquiredAt: '2026-08-09T01:08:00Z',
  modifications: [
    'Original project-authored geometry at one Blender unit per metre; no photograph, external texture, logo or manufacturer model is embedded.',
    'Approximate observable proportions remain DEMO / NO VERIFICADO.',
    'LOD2 keeps the inspected LOD1 root, bounds and three semantic material batches while reducing the full-floor multiplied cost.',
    'Runtime use is opt-in for local visual and performance A/B review; this record does not approve production promotion.',
  ],
  sensitivity: 'public',
  distributionApproved: true,
  approvedBy: 'Repository owner request for an experimental runtime A/B candidate',
  approvedAt: '2026-08-09T01:08:00Z',
}

const experimentalMonitorFallback: ProceduralAssetFallback = {
  strategy: 'procedural',
  implementation: 'performance-interior:monitor',
  description: 'Keep the current instanced procedural monitor during load failure and A/B review.',
}

const experimentalMonitorReviewReasons = [
  'WebGL visual A/B and multiplied full-floor performance acceptance are pending; this candidate is not approved for production promotion.',
] as const

const approvedMonitor03Lod2Provenance: VerifiedAssetProvenance = {
  status: 'verified',
  sourceFiles: [
    'blender/scripts/generate_monitor_curved_34_03.py',
    'blender/source/VMC_MONITOR_CURVED_34_03.blend',
    'blender/exports/VMC_MONITOR_CURVED_34_03_LOD2.working.glb',
    'blender/exports/VMC_MONITOR_CURVED_34_03_validation.json',
    'blender/exports/VMC_MONITOR_CURVED_34_03_LOD2_full_floor_ab.json',
    'blender/exports/VMC_MONITOR_CURVED_34_03_LOD2_default_runtime_verification.json',
    'public/assets/experimental/models/vmc-monitor-curved-34-03-lod2.experimental.glb',
    'public/assets/approved/models/vmc-monitor-curved-34-03-lod2.glb',
    'output/playwright/integrated-audit/monitor-curved-34-03-full-floor-ab.jpg',
    'output/playwright/integrated-audit/monitor03-approved-default-balanced.png',
  ],
  sourceUrl: 'https://github.com/Nicosm1988/vmc-spatial',
  author: 'VMC Spatial Studio; original reproducible Blender asset',
  acquiredAt: '2026-08-09T08:37:00Z',
  modifications: [
    'Original project-authored geometry at one Blender unit per metre; no manufacturer mesh, logo, external texture or restricted photograph is embedded.',
    'Iteration 03 corrects the generic class envelope to 811.4 x 360.7 mm, a 21:9 active area, 1800R curvature and a desk-contact root with +Z glTF front.',
    'LOD2 preserves the four semantic material batches and inspected bounds at 256 triangles for the 130-placement full-floor A/B.',
    'The offline class-based visual gate passed at 4.44/5 and the independent real-WebGL full-floor critique passed at 4.57/5.',
    'The real opt-in WebGL A/B measured 62 calls and 248,784 triangles versus 61 calls and 251,904 triangles for the procedural fallback, with a clean browser console.',
    'Approved as the default only at room distance; the procedural monitor remains the explicit-query and load-failure fallback.',
    'The approved default re-check with plant LOD3 measured 95 calls and 246,215 visible triangles at balanced quality with a clean browser console.',
    'Exact SKU, close-up fidelity and production deployment are outside this approval.',
  ],
  sensitivity: 'public',
  distributionApproved: true,
  approvedBy:
    'Independent WebGL full-floor visual gate plus repository-owner rebuild authorization',
  approvedAt: '2026-08-09T09:02:18Z',
}

const experimentalDesk02Lod2Provenance: VerifiedAssetProvenance = {
  status: 'verified',
  sourceFiles: [
    'blender/scripts/build_desk_1600_modular_02.py',
    'blender/scripts/build_desk_1600_modular_02_lod2.py',
    'blender/source/VMC_DESK_1600_MODULAR_02_I1.blend',
    'blender/source/VMC_DESK_1600_MODULAR_02_LOD2.blend',
    'blender/exports/VMC_DESK_1600_MODULAR_02_LOD2.working.glb',
    'blender/exports/VMC_DESK_1600_MODULAR_02_LOD2_validation.json',
    'blender/exports/VMC_DESK_1600_MODULAR_02_room_webgl_gate.json',
    'blender/exports/VMC_DESK_1600_MODULAR_02_LOD2_full_floor_ab.json',
    'public/assets/experimental/models/vmc-desk-1600-modular-02-lod2.experimental.glb',
    'output/playwright/integrated-audit/desk-lod2-room-golden-webgl.png',
    'output/playwright/integrated-audit/desk02-fallback-full-floor-default-monitor.png',
    'output/playwright/integrated-audit/desk02-lod2-full-floor-default-monitor.png',
  ],
  sourceUrl: 'https://github.com/Nicosm1988/vmc-spatial',
  author: 'VMC Spatial Studio; original reproducible Blender asset',
  acquiredAt: '2026-08-09T09:01:02Z',
  modifications: [
    'Original project-authored geometry at one Blender unit per metre; no external mesh, photograph, logo or manufacturer texture is embedded.',
    'LOD2 preserves the exact 1.6 x 0.8 metre floor-centred envelope in four semantic batches at 204 triangles.',
    'An equal-camera real-WebGL six-instance gate passed with independent room-distance review at 4.48/5.',
    'Runtime extraction is limited to frame and laminate; canonical shared dividers, handed pedestals and drawer fronts stay external.',
    'The full-floor A/B loaded all 130 roots but reached 258,887 visible triangles, 8,887 over budget.',
    'Runtime use remains exact-query evidence only; global default promotion failed.',
  ],
  sensitivity: 'public',
  distributionApproved: true,
  approvedBy: 'Repository owner request for an experimental runtime A/B candidate',
  approvedAt: '2026-08-09T09:01:02Z',
}

const experimentalDeskFallback: ProceduralAssetFallback = {
  strategy: 'procedural',
  implementation: 'performance-interior:desk-and-table-tops/open-workstation-frames',
  description: 'Keep the approved procedural workstation tops and frames during load failure.',
}

const experimentalDeskReviewReasons = [
  'The global 130-root WebGL A/B failed the visible-triangle budget by 8,887 triangles.',
  'LOD2 is room-distance only; LOD0 is required for close inspection.',
  'This candidate is not approved for production or default promotion.',
] as const

const approvedVideowallLod2Provenance: VerifiedAssetProvenance = {
  status: 'verified',
  sourceFiles: [
    'blender/scripts/build_videowall_horizontal_55_01.py',
    'blender/scripts/build_videowall_horizontal_55_01_lods.py',
    'blender/source/VMC_VIDEOWALL_HORIZONTAL_55_01_LOD2.blend',
    'blender/exports/VMC_VIDEOWALL_HORIZONTAL_55_01_LOD2.working.glb',
    'blender/exports/VMC_VIDEOWALL_HORIZONTAL_55_01_lods_validation.json',
    'tools/build-room-distance-runtime-assets.mjs',
    'blender/exports/VMC_VIDEOWALL_HORIZONTAL_55_01_LOD2_RUNTIME_PHYSICAL_validation.json',
    'blender/exports/VMC_VIDEOWALL_HORIZONTAL_55_01_LOD2_integrated_ab.json',
    'public/assets/approved/models/vmc-videowall-horizontal-55-01-lod2-physical.glb',
    'output/playwright/integrated-audit/videowall-horizontal-55-01-golden-webgl-ab.png',
  ],
  sourceUrl: 'https://github.com/Nicosm1988/vmc-spatial',
  author: 'VMC Spatial Studio; original reproducible Blender asset',
  acquiredAt: '2026-08-09T09:27:51Z',
  modifications: [
    'Original project-authored horizontal 55-inch class geometry; no manufacturer mesh, logo, external photograph or restricted reference is embedded.',
    'The reproducible runtime derivative preserves the 1.215 x 0.692 metre envelope, wall-contact pivot and four physical semantic batches at 72 triangles.',
    'The runtime derivative removes the glass mesh and atlas; eight generated dashboard planes remain one active surface each across all 98 canonical displays.',
    'The independent integrated room-distance review passed at 4.54/5 with a 4.2 minimum category; equal-camera A/B measured 116 calls and 247,699 visible triangles with the procedural chair.',
    'Runtime policy enters this LOD2 at 4.5 metres and returns to the procedural module at 3.5 metres, retaining a one-metre hysteresis deadband.',
    'KTX2 is not applicable to the physical derivative because it contains zero textures and zero images.',
  ],
  sensitivity: 'public',
  distributionApproved: true,
  approvedBy:
    'Independent integrated 98-module room-distance review plus repository-owner rebuild authorization',
  approvedAt: '2026-08-09T10:30:00Z',
}

const approvedVideowallFallback: ProceduralAssetFallback = {
  strategy: 'procedural',
  implementation: 'performance-interior:video-wall-bezels',
  description:
    'Keep canonical procedural bezels and dashboard planes near the camera or on load failure.',
}

const approvedChairI3Lod2Provenance: VerifiedAssetProvenance = {
  status: 'verified',
  sourceFiles: [
    'blender/scripts/build_chair_hybrid_hardsurface_01_i3_pbr_lods.py',
    'blender/source/VMC_CHAIR_HYBRID_HARDSURFACE_01_I3.blend',
    'blender/source/VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_PBR_LODS.blend',
    'blender/exports/VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD2.working.glb',
    'blender/exports/VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_pbr_lods_validation.json',
    'blender/exports/VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_webgl_gate.json',
    'blender/exports/VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD2_integrated_ab.json',
    'tools/build-room-distance-runtime-assets.mjs',
    'public/assets/approved/models/vmc-chair-hybrid-hardsurface-01-i3-lod2.glb',
    'output/playwright/integrated-audit/chair-hybrid-i3-webgl-field-lod2.png',
  ],
  sourceUrl: 'https://github.com/Nicosm1988/vmc-spatial',
  author: 'VMC Spatial Studio; original reproducible Blender asset',
  acquiredAt: '2026-08-09T09:34:27Z',
  modifications: [
    'Original project-authored generic high-back suspension chair; no manufacturer model, logo, external texture or restricted photograph is embedded.',
    'LOD2 preserves four semantic batches, a floor-contact +Z root and twin-caster field silhouette at 894 triangles.',
    'The independent integrated room-distance review passed at 4.32/5 with a 4.0 minimum category for the exact 176-chair field.',
    'Equal-camera A/B measured 84 calls and 222,263 visible triangles, improving by three calls and 17,952 triangles over the procedural field.',
    'Runtime policy enters this LOD2 at 5.5 metres and returns to the procedural chair at 4.5 metres, retaining a one-metre hysteresis deadband.',
    'The three original procedural maps are at most 256 px; KTX2 is intentionally omitted because measured size and compatibility cost outweighs value at this tiny edge size.',
  ],
  sensitivity: 'public',
  distributionApproved: true,
  approvedBy:
    'Independent integrated 176-chair room-distance review plus repository-owner rebuild authorization',
  approvedAt: '2026-08-09T10:30:00Z',
}

const approvedChairI3Fallback: ProceduralAssetFallback = {
  strategy: 'procedural',
  implementation: 'performance-interior:golden-procedural-chair',
  description:
    'Keep canonical procedural chairs near the camera or during validation/load failure.',
}

const approvedPlantLicense: VerifiedAssetLicense = {
  status: 'verified',
  spdx: 'CC0-1.0',
  url: 'https://polyhaven.com/license',
  attribution:
    'Potted Plant 02 by Rico Cilliers / Poly Haven, CC0 1.0; planter geometry by VMC Spatial Studio.',
}

const approvedPlantProvenance: VerifiedAssetProvenance = {
  status: 'verified',
  sourceFiles: [
    'blender/source_assets/external/polyhaven/potted_plant_02/potted_plant_02_1k.gltf',
    'blender/scripts/build_plant_modern_pot_cc0_01.py',
    'tools/optimize-plant-modern-pot-cc0-01.mjs',
    'blender/source/VMC_PLANT_MODERN_POT_CC0_01.blend',
    'blender/exports/VMC_PLANT_MODERN_POT_CC0_01_LOD2.optimized.glb',
    'blender/exports/VMC_PLANT_MODERN_POT_CC0_01_LOD3.room-candidate.glb',
    'blender/exports/VMC_PLANT_MODERN_POT_CC0_01_LOD3_room_candidate_validation.json',
    'blender/exports/VMC_PLANT_MODERN_POT_CC0_01_LOD3_room_webgl_gate.json',
    'public/assets/approved/models/vmc-plant-modern-pot-cc0-01-lod3.glb',
    'output/playwright/integrated-audit/plant-lod2-vs-lod3-room-compare.jpg',
    'output/playwright/integrated-audit/plant-lod2-vs-lod3-webgl-diff.png',
  ],
  sourceUrl: 'https://polyhaven.com/a/potted_plant_02',
  author: 'Rico Cilliers / Poly Haven; transformed by VMC Spatial Studio',
  acquiredAt: '2026-08-09T06:47:57Z',
  modifications: [
    'Verified the official Poly Haven 1K glTF package and every included MD5 before transformation.',
    'Retained the CC0 foliage while replacing the rustic pot and hidden dense soil with original lightweight office-planter geometry.',
    'Retained the approved 4,463-triangle LOD2 as closer-view evidence and derived a room-distance-only 2,976-triangle LOD3.',
    'LOD3 retains three material batches, Meshopt geometry and 512 px WebP textures.',
    'Passed independent room-distance review at 4.8/5 and an equal-camera WebGL comparison with normalized RMSE 0.00543189.',
  ],
  sensitivity: 'public',
  distributionApproved: true,
  approvedBy: 'Independent visual gate plus repository-owner rebuild authorization',
  approvedAt: '2026-08-09T08:32:42Z',
}

const approvedPlantFallback: ProceduralAssetFallback = {
  strategy: 'procedural',
  implementation: 'performance-interior:hero-planters',
  description: 'Keep the two lightweight procedural hero planters during load failure.',
}

export const AssetRegistry = {
  schemaVersion: 1,
  models: {
    VMC_TOWER_EXTERIOR_GOLDEN_01_LOD0: {
      id: 'VMC_TOWER_EXTERIOR_GOLDEN_01_LOD0',
      kind: 'model',
      label: 'Torre exterior golden 01 · LOD0 · experimental',
      state: 'experimental',
      enabled: true,
      paths: {
        runtime:
          'public/assets/experimental/models/vmc-tower-exterior-golden-01-lod0.experimental.glb',
        quarantine: null,
        previousRuntime: null,
      },
      sha256: '06f2872b0959cb7adbfe69da149758d4a0d8ac66647db457362205e7e27aafb4',
      license: experimentalTowerLicense,
      provenance: experimentalTowerProvenance,
      budget: {
        ...defaultBudget,
        maxTrianglesExclusive: 90_000,
        triangleBasis: 'phase-1-provisional',
      },
      deliveryTarget,
      fallback: experimentalTowerFallback,
      reviewReasons: experimentalTowerReviewReasons,
      quarantineReasons: [],
    },
    VMC_TOWER_EXTERIOR_GOLDEN_01_LOD1: {
      id: 'VMC_TOWER_EXTERIOR_GOLDEN_01_LOD1',
      kind: 'model',
      label: 'Torre exterior golden 01 · LOD1 · experimental',
      state: 'experimental',
      enabled: true,
      paths: {
        runtime:
          'public/assets/experimental/models/vmc-tower-exterior-golden-01-lod1.experimental.glb',
        quarantine: null,
        previousRuntime: null,
      },
      sha256: 'f856d64ccb6a91bbd44df5bcd9191783fb521cd5bd96a11d6d176d5645166d9b',
      license: experimentalTowerLicense,
      provenance: experimentalTowerProvenance,
      budget: {
        ...defaultBudget,
        maxTrianglesExclusive: 30_000,
        triangleBasis: 'phase-1-provisional',
      },
      deliveryTarget,
      fallback: experimentalTowerFallback,
      reviewReasons: experimentalTowerReviewReasons,
      quarantineReasons: [],
    },
    VMC_TOWER_EXTERIOR_GOLDEN_01_LOD2: {
      id: 'VMC_TOWER_EXTERIOR_GOLDEN_01_LOD2',
      kind: 'model',
      label: 'Torre exterior golden 01 · LOD2 · experimental',
      state: 'experimental',
      enabled: true,
      paths: {
        runtime:
          'public/assets/experimental/models/vmc-tower-exterior-golden-01-lod2.experimental.glb',
        quarantine: null,
        previousRuntime: null,
      },
      sha256: '19331087710cc799a4c169053723d4d94a63c40aad538735f3f9797b22a03ffd',
      license: experimentalTowerLicense,
      provenance: experimentalTowerProvenance,
      budget: {
        ...defaultBudget,
        maxTrianglesExclusive: 6_000,
        triangleBasis: 'phase-1-provisional',
      },
      deliveryTarget,
      fallback: experimentalTowerFallback,
      reviewReasons: experimentalTowerReviewReasons,
      quarantineReasons: [],
    },
    VMC_MONITOR_CURVED_34_01_LOD1: {
      id: 'VMC_MONITOR_CURVED_34_01_LOD1',
      kind: 'model',
      label: 'Curved monitor 34 01 · LOD1 · experimental',
      state: 'experimental',
      enabled: true,
      paths: {
        runtime: 'public/assets/experimental/models/vmc-monitor-curved-34-01-lod1.experimental.glb',
        quarantine: null,
        previousRuntime: null,
      },
      sha256: 'a79989763967ab3bc54cc49b1665c4961f022cd910ec9faaf3673b5556fe24ec',
      license: experimentalTowerLicense,
      provenance: experimentalMonitorProvenance,
      budget: {
        ...defaultBudget,
        maxTrianglesExclusive: 8_000,
        triangleBasis: 'asset-standard',
      },
      deliveryTarget,
      fallback: experimentalMonitorFallback,
      reviewReasons: experimentalMonitorReviewReasons,
      quarantineReasons: [],
    },
    VMC_MONITOR_CURVED_34_01_LOD2: {
      id: 'VMC_MONITOR_CURVED_34_01_LOD2',
      kind: 'model',
      label: 'Curved monitor 34 01 · LOD2 · experimental full-floor',
      state: 'experimental',
      enabled: true,
      paths: {
        runtime: 'public/assets/experimental/models/vmc-monitor-curved-34-01-lod2.experimental.glb',
        quarantine: null,
        previousRuntime: null,
      },
      sha256: 'db4a51d0929da3d7c1baf58f676439a87930988a4531b454fe0d3db94c675190',
      license: experimentalTowerLicense,
      provenance: experimentalMonitorLod2Provenance,
      budget: {
        ...defaultBudget,
        maxTrianglesExclusive: 301,
        triangleBasis: 'asset-standard',
      },
      deliveryTarget,
      fallback: experimentalMonitorFallback,
      reviewReasons: experimentalMonitorReviewReasons,
      quarantineReasons: [],
    },
    VMC_MONITOR_CURVED_34_03_LOD2: {
      id: 'VMC_MONITOR_CURVED_34_03_LOD2',
      kind: 'model',
      label: 'Curved monitor 34 03 · LOD2 · approved room distance',
      state: 'approved',
      enabled: true,
      paths: {
        runtime: 'public/assets/approved/models/vmc-monitor-curved-34-03-lod2.glb',
        quarantine: null,
        previousRuntime: null,
      },
      sha256: '8ea7fa9481ac782bef8e9fd5d66fab5120d9cc101ec95df6fc6c7fa67a3db045',
      license: experimentalTowerLicense,
      provenance: approvedMonitor03Lod2Provenance,
      budget: {
        ...defaultBudget,
        maxTrianglesExclusive: 301,
        triangleBasis: 'asset-standard',
      },
      deliveryTarget,
      fallback: experimentalMonitorFallback,
      quarantineReasons: [],
    },
    VMC_DESK_1600_MODULAR_02_LOD2: {
      id: 'VMC_DESK_1600_MODULAR_02_LOD2',
      kind: 'model',
      label: 'Modular workstation desk 02 · LOD2 · experimental full-floor A/B',
      state: 'experimental',
      enabled: true,
      paths: {
        runtime: 'public/assets/experimental/models/vmc-desk-1600-modular-02-lod2.experimental.glb',
        quarantine: null,
        previousRuntime: null,
      },
      sha256: '3c9b04b16aaad12877d7cdf53bfb78ac8a892a9e7d1f6f0c207e932bd83ae8d1',
      license: experimentalTowerLicense,
      provenance: experimentalDesk02Lod2Provenance,
      budget: {
        maxTrianglesExclusive: 240,
        maxTextureEdgePx: 0,
        maxFileBytes: 20_000,
        triangleBasis: 'asset-standard',
      },
      deliveryTarget,
      fallback: experimentalDeskFallback,
      reviewReasons: experimentalDeskReviewReasons,
      quarantineReasons: [],
    },
    VMC_VIDEOWALL_HORIZONTAL_55_01_LOD2: {
      id: 'VMC_VIDEOWALL_HORIZONTAL_55_01_LOD2',
      kind: 'model',
      label: 'Horizontal videowall module 55 01 · LOD2 · approved room distance',
      state: 'approved',
      enabled: true,
      paths: {
        runtime: 'public/assets/approved/models/vmc-videowall-horizontal-55-01-lod2-physical.glb',
        quarantine: null,
        previousRuntime: null,
      },
      sha256: '3e1b98cf75c2bc9c2612b53c601a642e1732c4eedb5ffd0def37f6b2a4505607',
      license: experimentalTowerLicense,
      provenance: approvedVideowallLod2Provenance,
      budget: {
        maxTrianglesExclusive: 73,
        maxTextureEdgePx: 0,
        maxFileBytes: 12_000,
        triangleBasis: 'asset-standard',
      },
      deliveryTarget,
      fallback: approvedVideowallFallback,
      quarantineReasons: [],
    },
    VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD2: {
      id: 'VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD2',
      kind: 'model',
      label: 'Hybrid high-back chair I3 · LOD2 · approved room distance',
      state: 'approved',
      enabled: true,
      paths: {
        runtime: 'public/assets/approved/models/vmc-chair-hybrid-hardsurface-01-i3-lod2.glb',
        quarantine: null,
        previousRuntime: null,
      },
      sha256: 'dd5b998ae4643675e1c625066b456614fd887f7e3834474e4f8b0c259a3e2130',
      license: experimentalTowerLicense,
      provenance: approvedChairI3Lod2Provenance,
      budget: {
        maxTrianglesExclusive: 901,
        maxTextureEdgePx: 256,
        maxFileBytes: 90_000,
        triangleBasis: 'asset-standard',
      },
      deliveryTarget,
      textureCompressionDecision: {
        status: 'small-map-exception',
        maxTextureEdgePx: 256,
        reason:
          'Three original procedural PNG maps are only 128–256 px; retaining them avoids unnecessary transcode and compatibility cost for this room-distance asset.',
      },
      fallback: approvedChairI3Fallback,
      quarantineReasons: [],
    },
    VMC_PLANT_MODERN_POT_CC0_01_LOD3: {
      id: 'VMC_PLANT_MODERN_POT_CC0_01_LOD3',
      kind: 'model',
      label: 'Modern office plant in charcoal planter · LOD3 · room distance',
      state: 'approved',
      enabled: true,
      paths: {
        runtime: 'public/assets/approved/models/vmc-plant-modern-pot-cc0-01-lod3.glb',
        quarantine: null,
        previousRuntime: null,
      },
      sha256: '5c264214bb9b4195a154407944b2e38b7b54d7c7861e6d2b6fb080163175f955',
      license: approvedPlantLicense,
      provenance: approvedPlantProvenance,
      budget: {
        maxTrianglesExclusive: 3_200,
        maxTextureEdgePx: 512,
        maxFileBytes: 130_000,
        triangleBasis: 'asset-standard',
      },
      deliveryTarget,
      fallback: approvedPlantFallback,
      quarantineReasons: [],
    },
    VMC_CHAIR_ERGO_01: {
      id: 'VMC_CHAIR_ERGO_01',
      kind: 'model',
      label: 'Ergonomic chair 01',
      state: 'quarantine',
      enabled: false,
      paths: {
        runtime: null,
        quarantine: 'blender/source_assets/private/quarantine/VMC_CHAIR_ERGO_01.glb',
        previousRuntime: 'public/models/VMC_CHAIR_ERGO_01.glb',
      },
      sha256: '41b0c1c3ce0a6e432a9faf5838e3a4bad0a0733be744e668663f179495a412d2',
      license: pendingLicense,
      provenance: {
        status: 'incomplete',
        sourceFiles: ['blender/source_assets/private/quarantine/VMC_CHAIR_ERGO_01.blend'],
        sourceUrl: null,
        author: null,
        acquiredAt: null,
        modifications: [],
        sensitivity: 'unclassified',
        distributionApproved: false,
        approvedBy: null,
        approvedAt: null,
      },
      budget: {
        ...defaultBudget,
        maxTrianglesExclusive: 15_000,
        triangleBasis: 'asset-standard',
      },
      deliveryTarget,
      fallback: {
        strategy: 'procedural',
        implementation: 'performance-interior:chair',
        description: 'Render the instanced parametric chair owned by the interior renderer.',
      },
      quarantineReasons,
    },
    VMC_DESK_1600_01: {
      id: 'VMC_DESK_1600_01',
      kind: 'model',
      label: 'Desk 1600 01',
      state: 'quarantine',
      enabled: false,
      paths: {
        runtime: null,
        quarantine: 'blender/source_assets/private/quarantine/VMC_DESK_1600_01.glb',
        previousRuntime: 'public/models/VMC_DESK_1600_01.glb',
      },
      sha256: '2afbcfa6a713c7e41fadeff9de7ed6778282a74727662780669fed9f30f902b2',
      license: pendingLicense,
      provenance: {
        status: 'incomplete',
        sourceFiles: ['blender/scripts/benchmark_assets.py'],
        sourceUrl: null,
        author: null,
        acquiredAt: null,
        modifications: [],
        sensitivity: 'unclassified',
        distributionApproved: false,
        approvedBy: null,
        approvedAt: null,
      },
      budget: {
        ...defaultBudget,
        maxTrianglesExclusive: 10_000,
        triangleBasis: 'asset-standard',
      },
      deliveryTarget,
      fallback: {
        strategy: 'procedural',
        implementation: 'performance-interior:desk',
        description: 'Render the instanced parametric desk owned by the interior renderer.',
      },
      quarantineReasons,
    },
    VMC_MONITOR_34_01: {
      id: 'VMC_MONITOR_34_01',
      kind: 'model',
      label: 'Curved monitor 34 01',
      state: 'quarantine',
      enabled: false,
      paths: {
        runtime: null,
        quarantine: 'blender/source_assets/private/quarantine/VMC_MONITOR_34_01.glb',
        previousRuntime: 'public/models/VMC_MONITOR_34_01.glb',
      },
      sha256: '2a18d012d08604870332d19e4713255f230acc2336075d9dc8a67af5f62839c8',
      license: pendingLicense,
      provenance: {
        status: 'incomplete',
        sourceFiles: ['blender/scripts/benchmark_assets.py'],
        sourceUrl: null,
        author: null,
        acquiredAt: null,
        modifications: [],
        sensitivity: 'unclassified',
        distributionApproved: false,
        approvedBy: null,
        approvedAt: null,
      },
      budget: {
        ...defaultBudget,
        maxTrianglesExclusive: 8_000,
        triangleBasis: 'asset-standard',
      },
      deliveryTarget,
      fallback: {
        strategy: 'procedural',
        implementation: 'performance-interior:monitor',
        description: 'Render the instanced parametric monitor owned by the interior renderer.',
      },
      quarantineReasons,
    },
    VMC_LINEAR_LIGHT_01: {
      id: 'VMC_LINEAR_LIGHT_01',
      kind: 'model',
      label: 'Linear light 01',
      state: 'quarantine',
      enabled: false,
      paths: {
        runtime: null,
        quarantine: 'blender/source_assets/private/quarantine/VMC_LINEAR_LIGHT_01.glb',
        previousRuntime: 'public/models/VMC_LINEAR_LIGHT_01.glb',
      },
      sha256: '24674405d4ba348a18929164c5b559c819b1c6cfdf517f3b4d9f9c7b3e222eda',
      license: pendingLicense,
      provenance: {
        status: 'incomplete',
        sourceFiles: ['blender/scripts/benchmark_assets.py'],
        sourceUrl: null,
        author: null,
        acquiredAt: null,
        modifications: [],
        sensitivity: 'unclassified',
        distributionApproved: false,
        approvedBy: null,
        approvedAt: null,
      },
      budget: {
        ...defaultBudget,
        maxTrianglesExclusive: 5_000,
        triangleBasis: 'phase-1-provisional',
      },
      deliveryTarget,
      fallback: {
        strategy: 'procedural',
        implementation: 'performance-interior:linear-light',
        description: 'Render the existing parametric ceiling luminaires.',
      },
      quarantineReasons,
    },
    VMC_VIDEOWALL_MODULE_01: {
      id: 'VMC_VIDEOWALL_MODULE_01',
      kind: 'model',
      label: 'Videowall module 01',
      state: 'quarantine',
      enabled: false,
      paths: {
        runtime: null,
        quarantine: 'blender/source_assets/private/quarantine/VMC_VIDEOWALL_MODULE_01.glb',
        previousRuntime: 'public/models/VMC_VIDEOWALL_MODULE_01.glb',
      },
      sha256: '0db71fadfae71cc9c43dca69c7b5b3e2fc0d41373ae9c2d0e595f8ab403bac89',
      license: pendingLicense,
      provenance: {
        status: 'incomplete',
        sourceFiles: ['blender/scripts/benchmark_assets.py'],
        sourceUrl: null,
        author: null,
        acquiredAt: null,
        modifications: [],
        sensitivity: 'unclassified',
        distributionApproved: false,
        approvedBy: null,
        approvedAt: null,
      },
      budget: {
        ...defaultBudget,
        maxTrianglesExclusive: 5_000,
        triangleBasis: 'phase-1-provisional',
      },
      deliveryTarget,
      fallback: {
        strategy: 'procedural',
        implementation: 'performance-interior:videowall',
        description: 'Render the existing parametric videowall shell, bezels and screens.',
      },
      quarantineReasons,
    },
  },
  materials: {},
  textures: {
    VMC_RIVER_TREE_A_V1: {
      id: 'VMC_RIVER_TREE_A_V1',
      kind: 'texture',
      label: 'Horse chestnut alpha billboard',
      state: 'approved',
      enabled: true,
      path: 'public/assets/approved/vegetation/vmc-river-tree-a-v1.webp',
      mediaType: 'image/webp',
      sha256: '1884846a760ff7117882a14e27571dfaeaf59adaa2db75eb0ce6a71832af72ad',
      maxTextureEdgePx: 1024,
      license: {
        status: 'verified',
        spdx: 'CC0-1.0',
        url: 'https://creativecommons.org/publicdomain/zero/1.0/',
        attribution: 'Onsemeliot',
      },
      provenance: {
        status: 'verified',
        sourceFiles: ['public/assets/approved/vegetation/vmc-river-tree-a-v1.webp'],
        sourceUrl: 'https://opengameart.org/content/horse-chestnut-tree',
        author: 'Onsemeliot',
        acquiredAt: '2026-08-08T22:17:29Z',
        modifications: [
          'Downloaded the transparent source PNG published under CC0.',
          'Resized from 2944 x 3832 to 787 x 1024, stripped and encoded as alpha WebP quality 88.',
          'Rendered as instanced crossed alpha-tested billboards.',
        ],
        sensitivity: 'public',
        distributionApproved: true,
        approvedBy: 'Repository owner request for this VMC Spatial rebuild',
        approvedAt: '2026-08-08T22:17:29Z',
      },
    },
    VMC_CURTAIN_WALL_PANEL_V1: {
      id: 'VMC_CURTAIN_WALL_PANEL_V1',
      kind: 'texture',
      label: 'Architectural curtain-wall bay albedo',
      state: 'approved',
      enabled: true,
      path: 'public/assets/approved/materials/vmc-curtain-wall-panel-v1.webp',
      mediaType: 'image/webp',
      sha256: '103375d3d228a64e490dd1c01d85deeeeb1f80fc2d86682694861780e062c836',
      maxTextureEdgePx: 1024,
      license: {
        status: 'verified',
        spdx: 'LicenseRef-OpenAI-Generated-Output',
        url: 'https://openai.com/policies/terms-of-use/',
        attribution: null,
      },
      provenance: {
        status: 'verified',
        sourceFiles: ['public/assets/approved/materials/vmc-curtain-wall-panel-v1.webp'],
        sourceUrl: 'https://openai.com/',
        author: 'OpenAI image generation; directed and selected for VMC Spatial',
        acquiredAt: '2026-08-08T21:24:00Z',
        modifications: [
          'Text-only generation; no restricted photograph was uploaded. The selected variant removes low-frequency sky shapes so repetition remains credible.',
          'Resized to 1024 px, metadata stripped and encoded as WebP quality 92.',
        ],
        sensitivity: 'public',
        distributionApproved: true,
        approvedBy: 'Repository owner request for this VMC Spatial rebuild',
        approvedAt: '2026-08-08T21:24:00Z',
      },
    },
    VMC_CARPET_WARM_GREY_V1: {
      id: 'VMC_CARPET_WARM_GREY_V1',
      kind: 'texture',
      label: 'Warm grey commercial carpet albedo',
      state: 'approved',
      enabled: true,
      path: 'public/assets/approved/materials/vmc-carpet-warm-grey-v1.webp',
      mediaType: 'image/webp',
      sha256: 'e3c4cf75fd6dc46efa2905f6abbc33cb58f73c6a9036940f6071f33508646b35',
      maxTextureEdgePx: 1024,
      license: {
        status: 'verified',
        spdx: 'LicenseRef-OpenAI-Generated-Output',
        url: 'https://openai.com/policies/terms-of-use/',
        attribution: null,
      },
      provenance: {
        status: 'verified',
        sourceFiles: ['public/assets/approved/materials/vmc-carpet-warm-grey-v1.webp'],
        sourceUrl: 'https://openai.com/',
        author: 'OpenAI image generation; directed and selected for VMC Spatial',
        acquiredAt: '2026-08-08T18:50:00Z',
        modifications: [
          'Text-only generation; no restricted photograph was uploaded.',
          'Center-cropped, resized to 1024 px, metadata stripped and encoded as WebP quality 84.',
        ],
        sensitivity: 'public',
        distributionApproved: true,
        approvedBy: 'Repository owner request for this VMC Spatial rebuild',
        approvedAt: '2026-08-08T18:50:00Z',
      },
    },
    VMC_CARPET_WARM_GREY_HEIGHT_V1: {
      id: 'VMC_CARPET_WARM_GREY_HEIGHT_V1',
      kind: 'texture',
      label: 'Warm grey commercial carpet height map',
      state: 'approved',
      enabled: true,
      path: 'public/assets/approved/materials/vmc-carpet-warm-grey-height-v1.webp',
      mediaType: 'image/webp',
      sha256: '50fc63ea2c35edb3646ab81ff656e269a312d2607a317cca1bc0176710200b62',
      maxTextureEdgePx: 1024,
      license: {
        status: 'verified',
        spdx: 'LicenseRef-OpenAI-Generated-Output',
        url: 'https://openai.com/policies/terms-of-use/',
        attribution: null,
      },
      provenance: {
        status: 'verified',
        sourceFiles: ['public/assets/approved/materials/vmc-carpet-warm-grey-v1.webp'],
        sourceUrl: 'https://openai.com/',
        author: 'OpenAI image generation; directed and selected for VMC Spatial',
        acquiredAt: '2026-08-08T18:50:00Z',
        modifications: [
          'Derived locally from the approved generated albedo; no restricted photograph was uploaded.',
          'Converted to grayscale, lightly blurred, contrast-stretched, stripped and encoded as WebP quality 82.',
        ],
        sensitivity: 'public',
        distributionApproved: true,
        approvedBy: 'Repository owner request for this VMC Spatial rebuild',
        approvedAt: '2026-08-08T18:50:00Z',
      },
    },
    VMC_DIVIDER_FABRIC_GREY_ALBEDO_V1: {
      id: 'VMC_DIVIDER_FABRIC_GREY_ALBEDO_V1',
      kind: 'texture',
      label: 'Woven acoustic divider fabric albedo',
      state: 'approved',
      enabled: true,
      path: 'public/assets/approved/materials/vmc-divider-fabric-grey-albedo-v1.webp',
      mediaType: 'image/webp',
      sha256: '063b0fa57956ce6a0310323544237ab525fafbf850ff206f7c94952b5caa3f22',
      maxTextureEdgePx: 1024,
      license: {
        status: 'verified',
        spdx: 'CC0-1.0',
        url: 'https://ambientcg.com/view?id=Fabric036',
        attribution: 'Fabric 036 by ambientCG, CC0 1.0',
      },
      provenance: {
        status: 'verified',
        sourceFiles: ['Fabric036_1K-JPG_Color.jpg'],
        sourceUrl: 'https://ambientcg.com/view?id=Fabric036',
        author: 'ambientCG',
        acquiredAt: '2026-08-09T06:06:23Z',
        modifications: [
          'Downloaded from the official ambientCG 1K-JPG package.',
          'Contrast compressed in linear RGB so the weave resolves only at close range; metadata stripped and encoded as WebP quality 86.',
        ],
        sensitivity: 'public',
        distributionApproved: true,
        approvedBy: 'CC0-1.0 license and repository owner rebuild request',
        approvedAt: '2026-08-09T06:06:23Z',
      },
    },
    VMC_DIVIDER_FABRIC_GREY_NORMAL_V1: {
      id: 'VMC_DIVIDER_FABRIC_GREY_NORMAL_V1',
      kind: 'texture',
      label: 'Woven acoustic divider fabric OpenGL normal',
      state: 'approved',
      enabled: true,
      path: 'public/assets/approved/materials/vmc-divider-fabric-grey-normal-v1.webp',
      mediaType: 'image/webp',
      sha256: 'e180eb07c8e00e8ce9806bf09716d2e504faa126127ef5e4a51dc8a983e96991',
      maxTextureEdgePx: 1024,
      license: {
        status: 'verified',
        spdx: 'CC0-1.0',
        url: 'https://ambientcg.com/view?id=Fabric036',
        attribution: 'Fabric 036 by ambientCG, CC0 1.0',
      },
      provenance: {
        status: 'verified',
        sourceFiles: ['Fabric036_1K-JPG_NormalGL.jpg'],
        sourceUrl: 'https://ambientcg.com/view?id=Fabric036',
        author: 'ambientCG',
        acquiredAt: '2026-08-09T06:06:23Z',
        modifications: [
          'Downloaded from the official ambientCG 1K-JPG package.',
          'Metadata stripped and encoded as WebP quality 92; no restricted reference was used.',
        ],
        sensitivity: 'public',
        distributionApproved: true,
        approvedBy: 'CC0-1.0 license and repository owner rebuild request',
        approvedAt: '2026-08-09T06:06:23Z',
      },
    },
    VMC_RIO_HORIZON_DAY_V1: {
      id: 'VMC_RIO_HORIZON_DAY_V1',
      kind: 'texture',
      label: 'Río de la Plata atmospheric horizon — day',
      state: 'approved',
      enabled: true,
      path: 'public/assets/approved/environments/vmc-rio-horizon-day-v1.webp',
      mediaType: 'image/webp',
      sha256: '101b9c4239a3a90337554bd423745a2f2976daccc445f87b4e7fb4ed70a72a65',
      maxTextureEdgePx: 1774,
      license: {
        status: 'verified',
        spdx: 'LicenseRef-OpenAI-Generated-Output',
        url: 'https://openai.com/policies/terms-of-use/',
        attribution: null,
      },
      provenance: {
        status: 'verified',
        sourceFiles: ['public/assets/approved/environments/vmc-rio-horizon-day-v1.webp'],
        sourceUrl: 'https://openai.com/',
        author: 'OpenAI image generation; directed and selected for VMC Spatial',
        acquiredAt: '2026-08-08T20:31:05Z',
        modifications: [
          'Text-only generation; no restricted photograph was uploaded.',
          'Metadata stripped and encoded as WebP quality 95 at the generated 1774 × 887 resolution.',
        ],
        sensitivity: 'public',
        distributionApproved: true,
        approvedBy: 'Repository owner request for this VMC Spatial rebuild',
        approvedAt: '2026-08-08T20:31:05Z',
      },
    },
    VMC_RIO_HORIZON_NIGHT_V1: {
      id: 'VMC_RIO_HORIZON_NIGHT_V1',
      kind: 'texture',
      label: 'Río de la Plata atmospheric horizon — blue hour',
      state: 'approved',
      enabled: true,
      path: 'public/assets/approved/environments/vmc-rio-horizon-night-v1.webp',
      mediaType: 'image/webp',
      sha256: 'ccfb97b07435b0c03e317ffd648359d0e4170f59170588642164a70fdeb581f2',
      maxTextureEdgePx: 1774,
      license: {
        status: 'verified',
        spdx: 'LicenseRef-OpenAI-Generated-Output',
        url: 'https://openai.com/policies/terms-of-use/',
        attribution: null,
      },
      provenance: {
        status: 'verified',
        sourceFiles: ['public/assets/approved/environments/vmc-rio-horizon-night-v1.webp'],
        sourceUrl: 'https://openai.com/',
        author: 'OpenAI image generation; directed and selected for VMC Spatial',
        acquiredAt: '2026-08-08T20:31:05Z',
        modifications: [
          'Generated as a blue-hour transformation of the approved original day panorama.',
          'No restricted photograph was uploaded; metadata was stripped and the result encoded as WebP quality 95.',
        ],
        sensitivity: 'public',
        distributionApproved: true,
        approvedBy: 'Repository owner request for this VMC Spatial rebuild',
        approvedAt: '2026-08-08T20:31:05Z',
      },
    },
  },
} as const satisfies AssetRegistryDefinition

export type ModelAssetId = keyof typeof AssetRegistry.models
export type TextureAssetId = keyof typeof AssetRegistry.textures

export function publicAssetUrl(path: `public/${string}`) {
  return path.slice('public'.length)
}
