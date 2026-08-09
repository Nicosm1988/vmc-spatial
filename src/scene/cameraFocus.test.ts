import { describe, expect, it } from 'vitest'
import { FLOOR16_WORLD_FRAME, worldToFloorLocal } from './spatialFrame'
import { INTERIOR_FOCUS_POSES } from './cameraFocus'

describe('interior camera focus poses', () => {
  it('keeps the videowall camera inside the perimeter and on the wall centreline', () => {
    const pose = INTERIOR_FOCUS_POSES.videowall
    const position = worldToFloorLocal({
      x: FLOOR16_WORLD_FRAME.centerXM + pose.positionOffset[0],
      y: FLOOR16_WORLD_FRAME.elevationM + pose.positionOffset[1],
      z: FLOOR16_WORLD_FRAME.centerYM + pose.positionOffset[2],
    })
    const target = worldToFloorLocal({
      x: FLOOR16_WORLD_FRAME.centerXM + pose.targetOffset[0],
      y: FLOOR16_WORLD_FRAME.elevationM + pose.targetOffset[1],
      z: FLOOR16_WORLD_FRAME.centerYM + pose.targetOffset[2],
    })

    expect(position.x).toBeCloseTo(36.5, 3)
    expect(position.y).toBeCloseTo(8.5, 3)
    expect(target.x).toBeCloseTo(36.5, 3)
    expect(target.y).toBeCloseTo(16.115, 3)
    expect(target.y - position.y).toBeGreaterThan(7.5)
  })
})
