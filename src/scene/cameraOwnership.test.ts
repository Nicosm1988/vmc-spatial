import { describe, expect, it } from 'vitest'
import {
  canAutoOrbitCamera,
  resolveCameraConstraintStage,
  resolveCameraFrameOwner,
  type CameraFrameSignals,
} from './cameraOwnership'

const idleSignals: CameraFrameSignals = {
  guidedTransition: false,
  manualTween: false,
  controlsInteracting: false,
  keyboard: false,
  autoOrbit: false,
}

describe('camera frame ownership', () => {
  it.each([
    ['guidedTransition', 'guided-transition'],
    ['manualTween', 'manual-tween'],
    ['controlsInteracting', 'controls'],
    ['keyboard', 'keyboard'],
    ['autoOrbit', 'auto-orbit'],
  ] as const)('assigns %s to one frame writer', (signal, expectedOwner) => {
    expect(resolveCameraFrameOwner({ ...idleSignals, [signal]: true })).toBe(expectedOwner)
  })

  it('uses deterministic priority when multiple signals overlap', () => {
    expect(
      resolveCameraFrameOwner({
        guidedTransition: true,
        manualTween: true,
        controlsInteracting: true,
        keyboard: true,
        autoOrbit: true,
      }),
    ).toBe('guided-transition')

    expect(
      resolveCameraFrameOwner({
        ...idleSignals,
        controlsInteracting: true,
        keyboard: true,
        autoOrbit: true,
      }),
    ).toBe('controls')
  })

  it('remains idle when no writer has claimed the frame', () => {
    expect(resolveCameraFrameOwner(idleSignals)).toBe('idle')
  })
})

describe('floor presentation auto-orbit', () => {
  const ready = {
    stage: 'floor16',
    reducedMotion: false,
    transition: false,
    manualTween: false,
    controlsInteracting: false,
    keyboard: false,
    editing: false,
    controlsEnabled: true,
  } as const

  it('is available only for an idle floor presentation', () => {
    expect(canAutoOrbitCamera(ready)).toBe(true)
    expect(canAutoOrbitCamera({ ...ready, stage: 'interior' })).toBe(false)
    expect(canAutoOrbitCamera({ ...ready, transition: true })).toBe(false)
    expect(canAutoOrbitCamera({ ...ready, keyboard: true })).toBe(false)
  })

  it('never moves the camera while the shared 3D editor is active', () => {
    expect(canAutoOrbitCamera({ ...ready, editing: true })).toBe(false)
  })
})

describe('camera constraint ownership', () => {
  it('keeps source constraints before handoff and destination constraints afterwards', () => {
    expect(
      resolveCameraConstraintStage('interior', {
        from: 'interior',
        to: 'exterior',
        handedOff: false,
      }),
    ).toBe('interior')
    expect(
      resolveCameraConstraintStage('interior', {
        from: 'interior',
        to: 'exterior',
        handedOff: true,
      }),
    ).toBe('exterior')
  })

  it('uses the stable stage when no route owns the camera', () => {
    expect(resolveCameraConstraintStage('floor16', null)).toBe('floor16')
  })
})
