import * as THREE from 'three'
import type { ResolvedQuality, StableSceneStage } from '../domain/experience'
import { QUALITY_PROFILES } from './qualityProfiles'

export type ToneMappingOwner = 'renderer' | 'composer'

export interface RenderPipelinePolicy {
  postprocessing: boolean
  toneMappingOwner: ToneMappingOwner
  rendererToneMapping: THREE.ToneMapping
  toneMappingExposure: number
  shadowMapEnabled: boolean
  exteriorShadows: boolean
  floorShadows: boolean
  interiorShadows: boolean
  contactShadows: boolean
  contactShadowFrames: 1
  contactShadowResolution: 256 | 512
  shadowMapSize: 512 | 1024 | 2048
  /** Captures use an explicit one-off render target. */
  preserveDrawingBuffer: false
}

interface RenderPipelineInput {
  quality: ResolvedQuality
  stage: StableSceneStage
  night: boolean
}

/**
 * Resolves the renderer/composer contract in one place.
 *
 * The renderer owns ACES when postprocessing is disabled. When the composer is
 * active it disables renderer tone mapping and owns the single ACES pass.
 */
export function resolveRenderPipeline({
  quality,
  stage,
  night,
}: RenderPipelineInput): RenderPipelinePolicy {
  const profile = QUALITY_PROFILES[quality]
  // The day panorama stays continuous through renderer-owned ACES. The
  // composer path posterized its smooth cloud gradients in balanced/cinematic
  // exterior views, while interior screens and night lighting still benefit
  // from the selective effects stack.
  const postprocessing = profile.postprocessing && (stage !== 'exterior' || night)
  const exteriorShadows = profile.shadows && stage === 'exterior'
  const floorShadows = profile.shadows && stage === 'floor16'
  const interiorShadows = profile.shadows && stage === 'interior'
  const toneMappingExposure = night
    ? stage === 'interior'
      ? 1.22
      : 1.16
    : stage === 'interior'
      ? 0.8
      : stage === 'floor16'
        ? 0.88
        : 0.95

  return {
    postprocessing,
    toneMappingOwner: postprocessing ? 'composer' : 'renderer',
    rendererToneMapping: postprocessing ? THREE.NoToneMapping : THREE.ACESFilmicToneMapping,
    toneMappingExposure,
    shadowMapEnabled: exteriorShadows || floorShadows || interiorShadows,
    exteriorShadows,
    floorShadows,
    interiorShadows,
    contactShadows: floorShadows || interiorShadows,
    contactShadowFrames: 1,
    contactShadowResolution: profile.shadowMapSize >= 2048 ? 512 : 256,
    shadowMapSize: profile.shadowMapSize,
    preserveDrawingBuffer: false,
  }
}
