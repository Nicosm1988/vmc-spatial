import type { ExteriorDetail } from '../../domain/exteriorSpec'
import type { ActiveScene, StableSceneStage } from '../../domain/experience'

export interface ExteriorDetailTransition {
  readonly from: StableSceneStage
  readonly to: StableSceneStage
  readonly handedOff: boolean
}

interface ExteriorDetailPolicyInput {
  readonly stage: StableSceneStage
  readonly activeScene: ActiveScene
  readonly transition: ExteriorDetailTransition | null
  readonly profileDetail: ExteriorDetail
}

export interface ExteriorDetailPolicy {
  readonly towerDetail: ExteriorDetail
  readonly contextDetail: ExteriorDetail
}

/**
 * Keeps the exterior LOD ready before a semantic handoff while avoiding a
 * high-detail hidden tower in the stable floor and interior scenes.
 */
export function resolveExteriorDetailPolicy({
  stage,
  activeScene,
  transition,
  profileDetail,
}: ExteriorDetailPolicyInput): ExteriorDetailPolicy {
  const stableExterior = transition === null && stage === 'exterior'
  const transitionTouchesExterior = transition?.from === 'exterior' || transition?.to === 'exterior'
  const exteriorDetailNeededDuringTransition = Boolean(
    transition &&
    transitionTouchesExterior &&
    (!transition.handedOff || transition.to === 'exterior' || activeScene === 'exterior'),
  )
  const towerDetail = stableExterior || exteriorDetailNeededDuringTransition ? profileDetail : 'mid'
  const contextDetail =
    activeScene === 'interior' && transition?.to !== 'exterior' ? 'far' : towerDetail

  return { towerDetail, contextDetail }
}
