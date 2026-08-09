import { createGlobalSectionPlanes } from './sceneSection'

describe('global architectural sections', () => {
  const center = { x: 31, elevation: 64 }

  it('has no clipping in the default presentation', () => {
    expect(createGlobalSectionPlanes('none', center)).toEqual([])
  })

  it('keeps points below the horizontal floor ceiling', () => {
    const [plane] = createGlobalSectionPlanes('horizontal', center)
    expect(plane).toBeDefined()
    expect(plane!.distanceToPoint({ x: 31, y: 65.7, z: 20 } as never)).toBeGreaterThan(0)
    expect(plane!.distanceToPoint({ x: 31, y: 70, z: 20 } as never)).toBeLessThan(0)
  })

  it('opens one half of the shared world in vertical mode', () => {
    const [plane] = createGlobalSectionPlanes('vertical', center)
    expect(plane).toBeDefined()
    expect(plane!.distanceToPoint({ x: 40, y: 64, z: 20 } as never)).toBeGreaterThan(0)
    expect(plane!.distanceToPoint({ x: 20, y: 64, z: 20 } as never)).toBeLessThan(0)
  })
})
