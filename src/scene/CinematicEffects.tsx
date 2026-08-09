import {
  Bloom,
  EffectComposer,
  FXAA,
  HueSaturation,
  ToneMapping,
  Vignette,
} from '@react-three/postprocessing'
import { BlendFunction, ToneMappingMode } from 'postprocessing'

/**
 * Post-processing pipeline for the cinematic quality profile (F-038).
 * Uses WebGL via @react-three/postprocessing — no WebGPU dependency.
 *
 * Effects:
 * - Bloom: subtle glow on emissive surfaces (screens, luminaires)
 * - Tone mapping: the single ACES owner while the composer is mounted
 * - Color grading: subtle warmth for architectural realism
 * - Vignette: gentle darkening at edges for cinematic framing
 * - FXAA: depth-independent anti-aliasing
 *
 * SSAO is intentionally disabled in Phase 1. The previous effect expected a
 * NormalPass that was not available and broke the entire composed frame. SMAA
 * is also avoided here because this postprocessing release requests a depth
 * blit for it even in color-edge mode, which is unstable on some WebGL2 paths.
 */
export default function CinematicEffects({ night }: { night: boolean }) {
  return (
    <EffectComposer multisampling={0} enableNormalPass={false}>
      <Bloom
        intensity={night ? 0.42 : 0.16}
        luminanceThreshold={night ? 0.76 : 0.9}
        luminanceSmoothing={0.12}
        mipmapBlur
      />
      <ToneMapping mode={ToneMappingMode.ACES_FILMIC} />
      <HueSaturation
        blendFunction={BlendFunction.NORMAL}
        hue={0}
        saturation={night ? 0.03 : 0.015}
      />
      <Vignette eskil={false} offset={0.18} darkness={night ? 0.16 : 0.1} />
      <FXAA />
    </EffectComposer>
  )
}
