import * as THREE from 'three'
import * as PBR from './pbrMaterials'

function luminance(color: string) {
  const linear = new THREE.Color(color)
  return linear.r * 0.2126 + linear.g * 0.7152 + linear.b * 0.0722
}

describe('interior PBR material contract', () => {
  it('keeps coated, fabric and polymer surfaces dielectric', () => {
    const dielectricMetalness = [
      PBR.CARPET_METALNESS,
      PBR.DESK_METALNESS,
      PBR.PEDESTAL_METALNESS,
      PBR.CHAIR_MESH_METALNESS,
      PBR.CHAIR_SEAT_METALNESS,
      PBR.CHAIR_ARMREST_METALNESS,
      PBR.VIDEOWALL_PANEL_METALNESS,
      PBR.DIVIDER_METALNESS,
      PBR.WALL_WOOD_METALNESS,
      PBR.CEILING_METALNESS,
      PBR.MONITOR_FRAME_METALNESS,
      PBR.CONCRETE_METALNESS,
      PBR.CORE_METALNESS,
      PBR.GLASS_METALNESS,
      PBR.SHADE_CASSETTE_METALNESS,
      PBR.SHADE_FABRIC_METALNESS,
      PBR.ENTRY_FRAME_METALNESS,
    ]

    expect(dielectricMetalness.every((value) => value === 0)).toBe(true)
  })

  it('keeps every calibrated response inside physical shader bounds', () => {
    const boundedValues = [
      PBR.CARPET_ROUGHNESS,
      PBR.DESK_ROUGHNESS,
      PBR.DESK_CLEARCOAT,
      PBR.DESK_CLEARCOAT_ROUGHNESS,
      PBR.PEDESTAL_ROUGHNESS,
      PBR.PEDESTAL_CLEARCOAT,
      PBR.PEDESTAL_CLEARCOAT_ROUGHNESS,
      PBR.CHAIR_MESH_ROUGHNESS,
      PBR.CHAIR_BASE_ROUGHNESS,
      PBR.CHAIR_BASE_METALNESS,
      PBR.CHAIR_SEAT_ROUGHNESS,
      PBR.CHAIR_ARMREST_ROUGHNESS,
      PBR.VIDEOWALL_PANEL_ROUGHNESS,
      PBR.DIVIDER_ROUGHNESS,
      PBR.WALL_WOOD_ROUGHNESS,
      PBR.CEILING_ROUGHNESS,
      PBR.MONITOR_FRAME_ROUGHNESS,
      PBR.MONITOR_STAND_ROUGHNESS,
      PBR.MONITOR_STAND_METALNESS,
      PBR.CONCRETE_ROUGHNESS,
      PBR.CORE_ROUGHNESS,
      PBR.WINDOW_FRAME_ROUGHNESS,
      PBR.WINDOW_FRAME_METALNESS,
      PBR.GLASS_ROUGHNESS,
      PBR.GLASS_TRANSMISSION,
      PBR.SHADE_CASSETTE_ROUGHNESS,
      PBR.SHADE_FABRIC_ROUGHNESS,
      PBR.ENTRY_FRAME_ROUGHNESS,
    ]

    boundedValues.forEach((value) => {
      expect(value).toBeGreaterThanOrEqual(0)
      expect(value).toBeLessThanOrEqual(1)
    })
    expect(PBR.GLASS_IOR).toBeGreaterThanOrEqual(1.3)
    expect(PBR.GLASS_IOR).toBeLessThanOrEqual(1.7)
  })

  it('preserves the photographed light-dark hierarchy without tinting the glazing blue', () => {
    expect(luminance(PBR.DESK_COLOR)).toBeGreaterThan(luminance(PBR.CARPET_COLOR) * 1.8)
    expect(luminance(PBR.CARPET_COLOR)).toBeGreaterThan(luminance(PBR.DIVIDER_GREEN_COLOR))
    expect(luminance(PBR.CHAIR_MESH_COLOR)).toBeLessThan(0.02)
    expect(luminance(PBR.MONITOR_FRAME_COLOR)).toBeLessThan(0.01)
    expect(luminance(PBR.DESK_COLOR)).toBeLessThan(0.75)
    expect(luminance(PBR.CEILING_COLOR)).toBeLessThan(0.7)

    const glass = new THREE.Color(PBR.GLASS_COLOR)
    const channels = [glass.r, glass.g, glass.b]
    expect(Math.max(...channels) - Math.min(...channels)).toBeLessThan(0.1)
  })
})
