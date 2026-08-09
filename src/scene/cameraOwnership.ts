import type { StableSceneStage } from '../domain/experience'

export type CameraFrameOwner =
  'guided-transition' | 'manual-tween' | 'controls' | 'keyboard' | 'auto-orbit' | 'idle'

export interface CameraFrameSignals {
  guidedTransition: boolean
  manualTween: boolean
  controlsInteracting: boolean
  keyboard: boolean
  autoOrbit: boolean
}

export interface CameraAutoOrbitSignals {
  stage: StableSceneStage
  reducedMotion: boolean
  transition: boolean
  manualTween: boolean
  controlsInteracting: boolean
  keyboard: boolean
  editing: boolean
  controlsEnabled: boolean
}

export function canAutoOrbitCamera(signals: CameraAutoOrbitSignals): boolean {
  return (
    signals.stage === 'floor16' &&
    !signals.reducedMotion &&
    !signals.transition &&
    !signals.manualTween &&
    !signals.controlsInteracting &&
    !signals.keyboard &&
    !signals.editing &&
    signals.controlsEnabled
  )
}

/**
 * Resolves exactly one writer for a rendered frame. The priority is deliberate:
 * guided and manual motion lock controls, while a live controls gesture wins
 * over keyboard and presentation motion.
 */
export function resolveCameraFrameOwner(signals: CameraFrameSignals): CameraFrameOwner {
  if (signals.guidedTransition) return 'guided-transition'
  if (signals.manualTween) return 'manual-tween'
  if (signals.controlsInteracting) return 'controls'
  if (signals.keyboard) return 'keyboard'
  if (signals.autoOrbit) return 'auto-orbit'
  return 'idle'
}

export interface CameraConstraintTransition {
  readonly from: StableSceneStage
  readonly to: StableSceneStage
  readonly handedOff: boolean
}

/**
 * MapControls adopts destination limits at the same semantic handoff as the
 * render tree. Otherwise it can clamp the last guided pose and visibly jump
 * when control is returned to the user.
 */
export function resolveCameraConstraintStage(
  stage: StableSceneStage,
  transition: CameraConstraintTransition | null,
): StableSceneStage {
  if (!transition) return stage
  return transition.handedOff ? transition.to : transition.from
}
