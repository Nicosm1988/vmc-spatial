import * as THREE from 'three'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'

interface BoxPart {
  readonly size: readonly [number, number, number]
  readonly position: readonly [number, number, number]
}

const OPEN_BENCH_FRAME_PARTS: readonly BoxPart[] = [
  // Three narrow goal-post frames keep a long six-person bench visually
  // supported without turning its underside into a solid cabinet block.
  ...[-0.48, 0, 0.48].flatMap((x) => [
    { size: [0.016, 0.86, 0.12] as const, position: [x, -0.02, -0.38] as const },
    { size: [0.016, 0.86, 0.12] as const, position: [x, -0.02, 0.38] as const },
    { size: [0.036, 0.08, 0.9] as const, position: [x, -0.45, 0] as const },
  ]),
  { size: [0.96, 0.08, 0.1], position: [0, 0.39, -0.38] },
  { size: [0.96, 0.08, 0.1], position: [0, 0.39, 0.38] },
  { size: [0.96, 0.06, 0.08], position: [0, 0.31, 0] },
]

export function createOpenBenchFrameGeometry(): THREE.BufferGeometry {
  const parts = OPEN_BENCH_FRAME_PARTS.map(({ size, position }) => {
    const geometry = new THREE.BoxGeometry(size[0], size[1], size[2])
    geometry.translate(position[0], position[1], position[2])
    return geometry
  })
  const merged = mergeGeometries(parts, false)
  parts.forEach((geometry) => geometry.dispose())
  if (!merged) throw new Error('Unable to merge open workstation frame geometry')
  merged.name = 'VMC_OPEN_WORKSTATION_FRAME'
  merged.computeBoundingBox()
  merged.computeBoundingSphere()
  return merged
}
