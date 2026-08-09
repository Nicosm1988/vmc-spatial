export const SCENE_LAYER_KEYS = ['architecture', 'equipment', 'annotations'] as const

export type SceneLayerKey = (typeof SCENE_LAYER_KEYS)[number]

export type SceneLayerVisibility = Readonly<Record<SceneLayerKey, boolean>>

export interface SceneVisibilityState {
  readonly isolateFloor16: boolean
  readonly layers: SceneLayerVisibility
}

export interface ResolvedSceneVisibility {
  readonly exteriorArchitecture: boolean
  readonly floorArchitecture: boolean
  readonly floorEquipment: boolean
  readonly annotations: boolean
  readonly forceFloorVisible: boolean
}

export function createDefaultSceneVisibility(): SceneVisibilityState {
  return {
    isolateFloor16: false,
    layers: {
      architecture: true,
      equipment: true,
      annotations: true,
    },
  }
}

export function toggleFloor16Isolation(state: SceneVisibilityState): SceneVisibilityState {
  return { ...state, isolateFloor16: !state.isolateFloor16 }
}

export function toggleSceneLayer(
  state: SceneVisibilityState,
  layer: SceneLayerKey,
): SceneVisibilityState {
  return {
    ...state,
    layers: {
      ...state.layers,
      [layer]: !state.layers[layer],
    },
  }
}

export function resolveSceneVisibility(state: SceneVisibilityState): ResolvedSceneVisibility {
  return {
    exteriorArchitecture: state.layers.architecture && !state.isolateFloor16,
    floorArchitecture: state.layers.architecture,
    floorEquipment: state.layers.equipment,
    annotations: state.layers.annotations,
    forceFloorVisible: state.isolateFloor16,
  }
}
