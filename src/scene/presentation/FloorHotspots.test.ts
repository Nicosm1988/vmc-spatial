import { VMC_PISO_16 } from '../../data/vmcPiso16'
import { resolveFloorHotspots } from './floorHotspotData'

describe('floor hotspot definitions', () => {
  it('anchors three honest callouts inside the authored floor coordinates', () => {
    const hotspots = resolveFloorHotspots(VMC_PISO_16)

    expect(hotspots.map((hotspot) => hotspot.id)).toEqual(['entry', 'videowall', 'tip-office'])
    expect(hotspots.find((hotspot) => hotspot.id === 'videowall')?.description).toContain('98')
    for (const hotspot of hotspots) {
      expect(hotspot.position.every(Number.isFinite)).toBe(true)
      expect(hotspot.position[0]).toBeGreaterThanOrEqual(0)
      expect(hotspot.position[0]).toBeLessThanOrEqual(VMC_PISO_16.ancho / 1000)
      expect(hotspot.position[2]).toBeGreaterThanOrEqual(0)
      expect(hotspot.position[2]).toBeLessThanOrEqual(VMC_PISO_16.alto / 1000)
      expect(`${hotspot.title} ${hotspot.description}`.toLowerCase()).not.toMatch(
        /validado|exacto|optimizado|aislado/,
      )
    }
  })
})
