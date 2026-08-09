import { describe, expect, it } from 'vitest'
import { createOpenBenchFrameGeometry } from './interiorGeometry'

describe('createOpenBenchFrameGeometry', () => {
  it('creates a lightweight open frame with full normalized bounds', () => {
    const geometry = createOpenBenchFrameGeometry()
    geometry.computeBoundingBox()
    const bounds = geometry.boundingBox

    expect(bounds).not.toBeNull()
    expect(bounds!.min.x).toBeLessThan(-0.47)
    expect(bounds!.max.x).toBeGreaterThan(0.47)
    expect(bounds!.min.y).toBeLessThan(-0.48)
    expect(bounds!.max.y).toBeGreaterThan(0.4)
    expect(bounds!.min.z).toBeLessThan(-0.44)
    expect(bounds!.max.z).toBeGreaterThan(0.44)
    expect(geometry.index?.count ?? geometry.getAttribute('position').count).toBeLessThan(500)

    geometry.dispose()
  })
})
