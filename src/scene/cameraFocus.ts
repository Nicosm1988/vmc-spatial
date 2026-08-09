import type { CameraFocusPreset } from './cameraTypes'

export interface InteriorFocusPose {
  readonly positionOffset: readonly [number, number, number]
  readonly targetOffset: readonly [number, number, number]
  readonly fovDeg: number
}

export const INTERIOR_FOCUS_POSES: Record<CameraFocusPreset, InteriorFocusPose> = {
  workstation: {
    positionOffset: [-7.527, 1.65, 7.929],
    targetOffset: [-7.113, 1.15, 15.317],
    fovDeg: 38,
  },
  videowall: {
    // Floor-local (36.5, 8.5): safely inside the perimeter glazing and aligned
    // with the centre of the north-east videowall at floor-local z=16.1155.
    positionOffset: [-4.24264, 1.65, -12.02082],
    targetOffset: [1.142, 1.45, -6.636],
    fovDeg: 40,
  },
}
