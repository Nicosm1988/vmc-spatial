import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { resolveRenderPipeline } from './renderPipeline'

describe('resolveRenderPipeline', () => {
  it('keeps performance mode on renderer-owned ACES without shadow passes', () => {
    const policy = resolveRenderPipeline({
      quality: 'performance',
      stage: 'floor16',
      night: false,
    })

    expect(policy.postprocessing).toBe(false)
    expect(policy.toneMappingOwner).toBe('renderer')
    expect(policy.rendererToneMapping).toBe(THREE.ACESFilmicToneMapping)
    expect(policy.shadowMapEnabled).toBe(false)
    expect(policy.floorShadows).toBe(false)
    expect(policy.interiorShadows).toBe(false)
    expect(policy.contactShadows).toBe(false)
  })

  it('gives the composer exclusive ACES ownership when postprocessing is active', () => {
    const policy = resolveRenderPipeline({
      quality: 'balanced',
      stage: 'floor16',
      night: false,
    })

    expect(policy.postprocessing).toBe(true)
    expect(policy.toneMappingOwner).toBe('composer')
    expect(policy.rendererToneMapping).toBe(THREE.NoToneMapping)
  })

  it('keeps the smooth day panorama on renderer-owned ACES', () => {
    const policy = resolveRenderPipeline({
      quality: 'balanced',
      stage: 'exterior',
      night: false,
    })

    expect(policy.postprocessing).toBe(false)
    expect(policy.toneMappingOwner).toBe('renderer')
    expect(policy.rendererToneMapping).toBe(THREE.ACESFilmicToneMapping)
  })

  it('gates shadows by both stage and profile and keeps contact shadows finite', () => {
    const exterior = resolveRenderPipeline({
      quality: 'cinematic',
      stage: 'exterior',
      night: false,
    })
    const floor = resolveRenderPipeline({
      quality: 'cinematic',
      stage: 'floor16',
      night: false,
    })
    const interior = resolveRenderPipeline({
      quality: 'cinematic',
      stage: 'interior',
      night: false,
    })

    expect(exterior).toMatchObject({
      exteriorShadows: true,
      floorShadows: false,
      interiorShadows: false,
      contactShadows: false,
      shadowMapEnabled: true,
      shadowMapSize: 2048,
    })
    expect(floor).toMatchObject({
      exteriorShadows: false,
      floorShadows: true,
      interiorShadows: false,
      contactShadows: true,
      contactShadowFrames: 1,
      contactShadowResolution: 512,
      shadowMapEnabled: true,
      shadowMapSize: 2048,
    })
    expect(interior).toMatchObject({
      exteriorShadows: false,
      floorShadows: false,
      interiorShadows: true,
      contactShadows: true,
      contactShadowFrames: 1,
      contactShadowResolution: 512,
      shadowMapEnabled: true,
    })
  })

  it('keeps exposure explicit without retaining the live framebuffer', () => {
    const day = resolveRenderPipeline({ quality: 'balanced', stage: 'exterior', night: false })
    const night = resolveRenderPipeline({ quality: 'balanced', stage: 'exterior', night: true })
    const floor = resolveRenderPipeline({ quality: 'balanced', stage: 'floor16', night: false })
    const interior = resolveRenderPipeline({ quality: 'balanced', stage: 'interior', night: false })
    const interiorNight = resolveRenderPipeline({
      quality: 'balanced',
      stage: 'interior',
      night: true,
    })

    expect(day.toneMappingExposure).toBe(0.95)
    expect(night.toneMappingExposure).toBe(1.16)
    expect(floor.toneMappingExposure).toBe(0.88)
    expect(interior.toneMappingExposure).toBe(0.8)
    expect(interiorNight.toneMappingExposure).toBe(1.22)
    expect(day.preserveDrawingBuffer).toBe(false)
  })
})
