import { describe, expect, it } from 'vitest'
import { HUMAN_COLLISION_CLEARANCE_M, resolveWalkTravelDistance } from './cameraCollision'

describe('human-scale camera collision clearance', () => {
  it('keeps an unobstructed translation unchanged', () => {
    expect(resolveWalkTravelDistance(4, null)).toBe(4)
    expect(resolveWalkTravelDistance(4, 8)).toBe(4)
  })

  it('stops before nearby architecture or furniture', () => {
    expect(resolveWalkTravelDistance(4, 2)).toBeCloseTo(2 - HUMAN_COLLISION_CLEARANCE_M, 8)
    expect(resolveWalkTravelDistance(0.2, 0.4)).toBe(0)
  })

  it('rejects invalid or backwards requested lengths', () => {
    expect(resolveWalkTravelDistance(0, 1)).toBe(0)
    expect(resolveWalkTravelDistance(-1, 1)).toBe(0)
    expect(resolveWalkTravelDistance(Number.NaN, 1)).toBe(0)
  })
})
