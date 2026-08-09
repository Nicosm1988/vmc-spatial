import { describe, expect, it } from 'vitest'
import {
  createDefaultSceneVisibility,
  resolveSceneVisibility,
  toggleFloor16Isolation,
  toggleSceneLayer,
} from './sceneVisibility'

describe('scene visibility contract', () => {
  it('starts with every layer visible and isolation disabled', () => {
    const state = createDefaultSceneVisibility()

    expect(state).toEqual({
      isolateFloor16: false,
      layers: {
        architecture: true,
        equipment: true,
        annotations: true,
      },
    })
    expect(resolveSceneVisibility(state)).toEqual({
      exteriorArchitecture: true,
      floorArchitecture: true,
      floorEquipment: true,
      annotations: true,
      forceFloorVisible: false,
    })
  })

  it('isolates the existing floor without changing its layer choices', () => {
    const initial = createDefaultSceneVisibility()
    const isolated = toggleFloor16Isolation(initial)

    expect(initial.isolateFloor16).toBe(false)
    expect(isolated.layers).toBe(initial.layers)
    expect(resolveSceneVisibility(isolated)).toEqual({
      exteriorArchitecture: false,
      floorArchitecture: true,
      floorEquipment: true,
      annotations: true,
      forceFloorVisible: true,
    })
  })

  it.each(['architecture', 'equipment', 'annotations'] as const)(
    'toggles only the %s layer immutably',
    (layer) => {
      const initial = createDefaultSceneVisibility()
      const toggled = toggleSceneLayer(initial, layer)

      expect(toggled).not.toBe(initial)
      expect(toggled.layers).not.toBe(initial.layers)
      expect(toggled.layers[layer]).toBe(false)
      expect(
        Object.entries(toggled.layers).filter(([key, visible]) => key !== layer && visible),
      ).toHaveLength(2)
    },
  )

  it('keeps floor equipment independent from architecture and annotations', () => {
    let state = createDefaultSceneVisibility()
    state = toggleSceneLayer(state, 'architecture')
    state = toggleSceneLayer(state, 'annotations')

    expect(resolveSceneVisibility(state)).toEqual({
      exteriorArchitecture: false,
      floorArchitecture: false,
      floorEquipment: true,
      annotations: false,
      forceFloorVisible: false,
    })
  })
})
