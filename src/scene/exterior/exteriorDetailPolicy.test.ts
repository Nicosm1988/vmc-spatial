import { describe, expect, it } from 'vitest'
import type { ActiveScene, StableSceneStage } from '../../domain/experience'
import { resolveExteriorDetailPolicy, type ExteriorDetailTransition } from './exteriorDetailPolicy'

const PROFILE_DETAIL = 'near' as const

function transition(
  from: StableSceneStage,
  to: StableSceneStage,
  handedOff: boolean,
): ExteriorDetailTransition {
  return { from, to, handedOff }
}

function resolve(
  stage: StableSceneStage,
  activeScene: ActiveScene,
  currentTransition: ExteriorDetailTransition | null,
) {
  return resolveExteriorDetailPolicy({
    stage,
    activeScene,
    transition: currentTransition,
    profileDetail: PROFILE_DETAIL,
  })
}

describe('exterior detail policy', () => {
  it.each([
    ['exterior', 'exterior', { towerDetail: 'near', contextDetail: 'near' }],
    ['floor16', 'exterior', { towerDetail: 'mid', contextDetail: 'mid' }],
    ['interior', 'interior', { towerDetail: 'mid', contextDetail: 'far' }],
  ] as const)('resolves the stable %s scene', (stage, activeScene, expected) => {
    expect(resolve(stage, activeScene, null)).toEqual(expected)
  })

  it.each([
    [
      'exterior to floor before handoff',
      'exterior',
      'exterior',
      transition('exterior', 'floor16', false),
      { towerDetail: 'near', contextDetail: 'near' },
    ],
    [
      'exterior to floor after handoff',
      'exterior',
      'exterior',
      transition('exterior', 'floor16', true),
      { towerDetail: 'near', contextDetail: 'near' },
    ],
    [
      'floor to exterior before handoff',
      'floor16',
      'exterior',
      transition('floor16', 'exterior', false),
      { towerDetail: 'near', contextDetail: 'near' },
    ],
    [
      'floor to exterior after handoff',
      'floor16',
      'exterior',
      transition('floor16', 'exterior', true),
      { towerDetail: 'near', contextDetail: 'near' },
    ],
    [
      'exterior to interior before handoff',
      'exterior',
      'exterior',
      transition('exterior', 'interior', false),
      { towerDetail: 'near', contextDetail: 'near' },
    ],
    [
      'exterior to interior after handoff',
      'exterior',
      'interior',
      transition('exterior', 'interior', true),
      { towerDetail: 'mid', contextDetail: 'far' },
    ],
    [
      'interior to exterior before handoff',
      'interior',
      'interior',
      transition('interior', 'exterior', false),
      { towerDetail: 'near', contextDetail: 'near' },
    ],
    [
      'interior to exterior after handoff',
      'interior',
      'exterior',
      transition('interior', 'exterior', true),
      { towerDetail: 'near', contextDetail: 'near' },
    ],
  ] as const)(
    'keeps profile detail for routes connected to exterior: %s',
    (_label, stage, activeScene, currentTransition, expected) => {
      expect(resolve(stage, activeScene, currentTransition)).toEqual(expected)
    },
  )

  it.each([
    [
      'floor to interior before handoff',
      'floor16',
      'exterior',
      transition('floor16', 'interior', false),
      { towerDetail: 'mid', contextDetail: 'mid' },
    ],
    [
      'floor to interior after handoff',
      'floor16',
      'interior',
      transition('floor16', 'interior', true),
      { towerDetail: 'mid', contextDetail: 'far' },
    ],
    [
      'interior to floor before handoff',
      'interior',
      'interior',
      transition('interior', 'floor16', false),
      { towerDetail: 'mid', contextDetail: 'far' },
    ],
    [
      'interior to floor after handoff',
      'interior',
      'exterior',
      transition('interior', 'floor16', true),
      { towerDetail: 'mid', contextDetail: 'mid' },
    ],
  ] as const)(
    'keeps floor/interior routes on mid tower detail: %s',
    (_label, stage, activeScene, currentTransition, expected) => {
      expect(resolve(stage, activeScene, currentTransition)).toEqual(expected)
    },
  )

  it('preserves a performance profile without promoting it to near', () => {
    expect(
      resolveExteriorDetailPolicy({
        stage: 'interior',
        activeScene: 'interior',
        transition: transition('interior', 'exterior', false),
        profileDetail: 'mid',
      }),
    ).toEqual({ towerDetail: 'mid', contextDetail: 'mid' })
  })
})
