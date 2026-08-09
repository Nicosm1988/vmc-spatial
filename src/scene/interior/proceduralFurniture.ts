import * as THREE from 'three'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import type { PerformanceInstance, Vec3 } from './performanceInteriorLayout'

/**
 * Golden procedural furniture used by both the shared interior renderer and
 * the isolated chair study. Dimensions are in metres and remain
 * DEMO / NO VERIFICADAS until a measured survey is approved.
 */

export const GOLDEN_CHAIR_BOUNDS = {
  width: 0.7366,
  depth: 0.67945,
  heightFromFloor: 1.30175,
  seatHeight: 0.49,
} as const

export const GOLDEN_MONITOR_BOUNDS = {
  width: 0.8114,
  height: 0.3607,
  depth: 0.1245,
} as const

export const GOLDEN_MONITOR_ACTIVE_AREA = {
  width: 0.79722,
  height: 0.33372,
} as const

export const MONITOR_CURVE_RADIUS = 1.8

/** Exact circular-arc sagitta for a chord and radius, in metres. */
export function circularSagitta(chord: number, radius: number) {
  const halfChord = chord * 0.5
  if (chord <= 0 || radius <= 0 || halfChord >= radius) {
    throw new RangeError('A circular monitor chord must be positive and smaller than its diameter')
  }
  return radius - Math.sqrt(radius * radius - halfChord * halfChord)
}

export const GOLDEN_MONITOR_SAGITTA = circularSagitta(
  GOLDEN_MONITOR_BOUNDS.width,
  MONITOR_CURVE_RADIUS,
)

export interface GoldenChairGeometries {
  seat: THREE.BufferGeometry
  frame: THREE.BufferGeometry
  mesh: THREE.BufferGeometry
  arms: THREE.BufferGeometry
  column: THREE.BufferGeometry
  base: THREE.BufferGeometry
  casters: THREE.BufferGeometry
}

export interface GoldenMonitorGeometries {
  shell: THREE.BufferGeometry
  screen: THREE.BufferGeometry
  stand: THREE.BufferGeometry
}

export interface ProceduralFurnitureGeometries {
  chair: GoldenChairGeometries
  monitor: GoldenMonitorGeometries
}

export interface FurnitureTriangleMetrics {
  chairPerInstance: number
  monitorPerInstance: number
  visibleTotal: number
}

function named<T extends THREE.BufferGeometry>(geometry: T, name: string): T {
  geometry.name = name
  geometry.computeBoundingBox()
  geometry.computeBoundingSphere()
  return geometry
}

function mergeNamed(name: string, geometries: THREE.BufferGeometry[]) {
  const merged = mergeGeometries(geometries, false)
  geometries.forEach((geometry) => geometry.dispose())
  if (!merged) throw new Error(`Unable to merge procedural geometry: ${name}`)
  return named(merged, name)
}

function transformed<T extends THREE.BufferGeometry>(geometry: T, matrix: THREE.Matrix4): T {
  geometry.applyMatrix4(matrix)
  return geometry
}

function boxAt(size: Vec3, position: Vec3, rotationY = 0) {
  const geometry = new THREE.BoxGeometry(...size)
  const matrix = new THREE.Matrix4().compose(
    new THREE.Vector3(...position),
    new THREE.Quaternion().setFromEuler(new THREE.Euler(0, rotationY, 0)),
    new THREE.Vector3(1, 1, 1),
  )
  return transformed(geometry, matrix)
}

function tubeAlong(
  points: readonly Vec3[],
  tubularSegments: number,
  radius: number,
  radialSegments: number,
  closed = false,
) {
  const curve = new THREE.CatmullRomCurve3(
    points.map((point) => new THREE.Vector3(...point)),
    closed,
    'centripetal',
  )
  return new THREE.TubeGeometry(curve, tubularSegments, radius, radialSegments, closed)
}

function taperedRodBetween(
  start: Vec3,
  end: Vec3,
  startRadius: number,
  endRadius: number,
  radialSegments = 5,
) {
  const from = new THREE.Vector3(...start)
  const to = new THREE.Vector3(...end)
  const direction = to.clone().sub(from)
  const geometry = new THREE.CylinderGeometry(
    endRadius,
    startRadius,
    direction.length(),
    radialSegments,
    1,
    true,
  )
  const quaternion = new THREE.Quaternion().setFromUnitVectors(
    new THREE.Vector3(0, 1, 0),
    direction.normalize(),
  )
  return transformed(
    geometry,
    new THREE.Matrix4().compose(
      from.add(to).multiplyScalar(0.5),
      quaternion,
      new THREE.Vector3(1, 1, 1),
    ),
  )
}

function polygonPrismXZ(
  outline: readonly (readonly [number, number])[],
  thickness: number,
  position: Vec3,
) {
  const halfThickness = thickness * 0.5
  const positions: number[] = []
  const indices: number[] = []
  outline.forEach(([x, z]) => positions.push(x, -halfThickness, z))
  outline.forEach(([x, z]) => positions.push(x, halfThickness, z))
  const topOffset = outline.length

  for (let index = 0; index < outline.length; index += 1) {
    const next = (index + 1) % outline.length
    indices.push(index, next, topOffset + next, index, topOffset + next, topOffset + index)
  }
  for (let index = 1; index < outline.length - 1; index += 1) {
    indices.push(0, index + 1, index)
    indices.push(topOffset, topOffset + index, topOffset + index + 1)
  }

  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  geometry.setAttribute(
    'uv',
    new THREE.Float32BufferAttribute(new Array(outline.length * 4).fill(0), 2),
  )
  geometry.setIndex(indices)
  geometry.computeVertexNormals()
  geometry.translate(...position)
  return geometry
}

function taperedSpoke(angle: number) {
  const innerZ = 0.055
  const outerZ = 0.305
  const innerHalfWidth = 0.043
  const outerHalfWidth = 0.024
  const topInner = -0.414
  const topOuter = -0.442
  const thickness = 0.026
  const positions = [
    -innerHalfWidth,
    topInner,
    innerZ,
    innerHalfWidth,
    topInner,
    innerZ,
    outerHalfWidth,
    topOuter,
    outerZ,
    -outerHalfWidth,
    topOuter,
    outerZ,
    -innerHalfWidth,
    topInner - thickness,
    innerZ,
    innerHalfWidth,
    topInner - thickness,
    innerZ,
    outerHalfWidth,
    topOuter - thickness,
    outerZ,
    -outerHalfWidth,
    topOuter - thickness,
    outerZ,
  ]
  const indices = [
    0, 1, 2, 0, 2, 3, 4, 6, 5, 4, 7, 6, 0, 4, 5, 0, 5, 1, 1, 5, 6, 1, 6, 2, 2, 6, 7, 2, 7, 3, 3, 7,
    4, 3, 4, 0,
  ]
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(new Array(16).fill(0), 2))
  geometry.setIndex(indices)
  geometry.computeVertexNormals()
  geometry.rotateY(angle)
  geometry.translate(0, 0, -0.015)
  return geometry
}

function createChairFrameGeometry() {
  return mergeNamed('golden-chair-curved-trapezoid-frame-and-y-spine', [
    tubeAlong(
      [
        [-0.245, 0.035, -0.22],
        [-0.258, 0.22, -0.275],
        [-0.25, 0.47, -0.325],
        [-0.225, 0.69, -0.355],
        [-0.205, 0.765, -0.335],
        [0.205, 0.765, -0.335],
        [0.225, 0.69, -0.355],
        [0.25, 0.47, -0.325],
        [0.258, 0.22, -0.275],
        [0.245, 0.035, -0.22],
      ],
      20,
      0.017,
      6,
    ),
    tubeAlong(
      [
        [0, 0.015, -0.225],
        [0, 0.18, -0.285],
        [0, 0.375, -0.327],
      ],
      2,
      0.018,
      6,
    ),
    tubeAlong(
      [
        [0, 0.375, -0.327],
        [-0.075, 0.445, -0.34],
        [-0.235, 0.57, -0.34],
      ],
      2,
      0.015,
      6,
    ),
    tubeAlong(
      [
        [0, 0.375, -0.327],
        [0.075, 0.445, -0.34],
        [0.235, 0.57, -0.34],
      ],
      2,
      0.015,
      6,
    ),
  ])
}

function createChairSeatFrameGeometry() {
  return named(
    tubeAlong(
      [
        [-0.235, 0.018, -0.215],
        [-0.278, 0.008, -0.12],
        [-0.286, -0.004, 0.14],
        [-0.255, -0.025, 0.245],
        [-0.15, -0.034, 0.278],
        [0.15, -0.034, 0.278],
        [0.255, -0.025, 0.245],
        [0.286, -0.004, 0.14],
        [0.278, 0.008, -0.12],
        [0.235, 0.018, -0.215],
      ],
      12,
      0.019,
      6,
      true,
    ),
    'golden-chair-continuous-suspension-seat-frame',
  )
}

const CHAIR_SUSPENSION_ROWS = [
  { width: 0.48, y: -0.026, z: 0.265 },
  { width: 0.515, y: 0.002, z: 0.225 },
  { width: 0.535, y: 0.018, z: 0.145 },
  { width: 0.545, y: 0.022, z: 0.055 },
  { width: 0.54, y: 0.02, z: -0.035 },
  { width: 0.52, y: 0.018, z: -0.125 },
  { width: 0.48, y: 0.04, z: -0.21 },
  { width: 0.455, y: 0.135, z: -0.25 },
  { width: 0.445, y: 0.265, z: -0.282 },
  { width: 0.45, y: 0.405, z: -0.312 },
  { width: 0.445, y: 0.55, z: -0.342 },
  { width: 0.435, y: 0.665, z: -0.355 },
  { width: 0.405, y: 0.755, z: -0.333 },
] as const

function createChairSuspensionGeometry(columns = 4) {
  const positions: number[] = []
  const uvs: number[] = []
  const indices: number[] = []

  CHAIR_SUSPENSION_ROWS.forEach((row, rowIndex) => {
    const v = rowIndex / (CHAIR_SUSPENSION_ROWS.length - 1)
    for (let column = 0; column <= columns; column += 1) {
      const u = column / columns
      const normalizedX = u * 2 - 1
      const crossProfile = 1 - normalizedX * normalizedX
      const seatDish = rowIndex <= 6 ? crossProfile * 0.012 : 0
      const backBow = rowIndex >= 7 ? crossProfile * 0.014 : 0
      positions.push(normalizedX * row.width * 0.5, row.y - seatDish, row.z + backBow)
      uvs.push(u * 4, v * 8)
    }
  })

  for (let row = 0; row < CHAIR_SUSPENSION_ROWS.length - 1; row += 1) {
    for (let column = 0; column < columns; column += 1) {
      const lowerLeft = row * (columns + 1) + column
      const lowerRight = lowerLeft + 1
      const upperLeft = lowerLeft + columns + 1
      const upperRight = upperLeft + 1
      indices.push(lowerLeft, lowerRight, upperRight, lowerLeft, upperRight, upperLeft)
    }
  }

  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2))
  geometry.setIndex(indices)
  geometry.computeVertexNormals()
  return named(geometry, 'golden-chair-single-surface-seat-and-back-suspension')
}

function createChairArmsGeometry() {
  const padOutline: ReadonlyArray<readonly [number, number]> = [
    [-0.04, -0.132],
    [0.04, -0.132],
    [0.058, -0.105],
    [0.055, 0.105],
    [0.038, 0.132],
    [-0.038, 0.132],
    [-0.055, 0.105],
    [-0.058, -0.105],
  ]
  return mergeNamed('golden-chair-height-adjustable-arms-and-polymer-tilt-shell', [
    polygonPrismXZ(padOutline, 0.042, [-0.312, 0.275, 0.025]),
    polygonPrismXZ(padOutline, 0.042, [0.312, 0.275, 0.025]),
    taperedRodBetween([-0.275, 0.005, -0.02], [-0.312, 0.25, 0.025], 0.022, 0.014),
    taperedRodBetween([0.275, 0.005, -0.02], [0.312, 0.25, 0.025], 0.022, 0.014),
    polygonPrismXZ(
      [
        [-0.14, -0.1],
        [0.14, -0.1],
        [0.16, -0.04],
        [0.13, 0.1],
        [0.07, 0.13],
        [-0.07, 0.13],
        [-0.13, 0.1],
        [-0.16, -0.04],
      ],
      0.09,
      [0, -0.07, -0.005],
    ),
  ])
}

function createChairColumnGeometry() {
  const stem = transformed(
    new THREE.CylinderGeometry(0.03, 0.04, 0.29, 6),
    new THREE.Matrix4().makeTranslation(0, -0.275, -0.015),
  )
  const tiltSpring = transformed(
    new THREE.CylinderGeometry(0.026, 0.026, 0.11, 6),
    new THREE.Matrix4()
      .makeRotationZ(Math.PI / 2)
      .premultiply(new THREE.Matrix4().makeTranslation(0, -0.115, -0.12)),
  )
  return mergeNamed('golden-chair-gas-lift-and-tilt-spring', [stem, tiltSpring])
}

function createChairBaseGeometry() {
  const pieces: THREE.BufferGeometry[] = [
    transformed(
      new THREE.CylinderGeometry(0.055, 0.064, 0.064, 8),
      new THREE.Matrix4().makeTranslation(0, -0.425, -0.015),
    ),
  ]
  for (let index = 0; index < 5; index += 1) {
    const angle = (index / 5) * Math.PI * 2
    pieces.push(taperedSpoke(angle))
  }
  return mergeNamed('golden-chair-five-tapered-spoke-base', pieces)
}

function createChairCasterGeometry() {
  const pieces: THREE.BufferGeometry[] = []
  for (let index = 0; index < 5; index += 1) {
    const angle = (index / 5) * Math.PI * 2
    const radial = new THREE.Vector3(Math.sin(angle), 0, Math.cos(angle))
    const tangent = new THREE.Vector3(Math.cos(angle), 0, -Math.sin(angle))
    const quaternion = new THREE.Quaternion().setFromUnitVectors(
      new THREE.Vector3(0, 1, 0),
      tangent,
    )
    for (const offset of [-0.015, 0.015]) {
      const position = radial.clone().multiplyScalar(0.31).addScaledVector(tangent, offset)
      position.y = -0.46
      position.z -= 0.015
      const matrix = new THREE.Matrix4().compose(position, quaternion, new THREE.Vector3(1, 1, 1))
      pieces.push(transformed(new THREE.CylinderGeometry(0.03, 0.03, 0.018, 5), matrix))
    }
  }
  return mergeNamed('golden-chair-five-dual-wheel-casters', pieces)
}

export function createGoldenChairGeometries(): GoldenChairGeometries {
  return {
    seat: createChairSeatFrameGeometry(),
    frame: createChairFrameGeometry(),
    mesh: createChairSuspensionGeometry(),
    arms: createChairArmsGeometry(),
    column: createChairColumnGeometry(),
    base: createChairBaseGeometry(),
    casters: createChairCasterGeometry(),
  }
}

function createCurvedPanelGeometry(
  width: number,
  height: number,
  thickness: number,
  radius: number,
  segments = 12,
) {
  const positions: number[] = []
  const uvs: number[] = []
  const indices: number[] = []

  for (let segment = 0; segment <= segments; segment += 1) {
    const u = segment / segments
    const x = (u - 0.5) * width
    const curveZ = radius - Math.sqrt(radius * radius - x * x)
    const frontZ = thickness * 0.5 + curveZ
    const backZ = -thickness * 0.5 + curveZ
    positions.push(
      x,
      -height * 0.5,
      frontZ,
      x,
      height * 0.5,
      frontZ,
      x,
      -height * 0.5,
      backZ,
      x,
      height * 0.5,
      backZ,
    )
    uvs.push(u, 0, u, 1, u, 0, u, 1)
  }

  for (let segment = 0; segment < segments; segment += 1) {
    const left = segment * 4
    const right = (segment + 1) * 4
    indices.push(
      left,
      right,
      right + 1,
      left,
      right + 1,
      left + 1,
      left + 2,
      left + 3,
      right + 3,
      left + 2,
      right + 3,
      right + 2,
      left + 1,
      right + 1,
      right + 3,
      left + 1,
      right + 3,
      left + 3,
      left,
      left + 2,
      right + 2,
      left,
      right + 2,
      right,
    )
  }
  const last = segments * 4
  indices.push(0, 1, 3, 0, 3, 2, last, last + 2, last + 3, last, last + 3, last + 1)

  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2))
  geometry.setIndex(indices)
  geometry.computeVertexNormals()
  return geometry
}

function createCurvedScreenGeometry(
  width: number,
  height: number,
  centerZ: number,
  radius: number,
  segments = 12,
) {
  const positions: number[] = []
  const uvs: number[] = []
  const indices: number[] = []
  for (let segment = 0; segment <= segments; segment += 1) {
    const u = segment / segments
    const x = (u - 0.5) * width
    const z = centerZ + radius - Math.sqrt(radius * radius - x * x)
    positions.push(x, -height * 0.5, z, x, height * 0.5, z)
    uvs.push(u, 0, u, 1)
  }
  for (let segment = 0; segment < segments; segment += 1) {
    const lowerLeft = segment * 2
    const upperLeft = lowerLeft + 1
    const lowerRight = lowerLeft + 2
    const upperRight = lowerLeft + 3
    indices.push(lowerLeft, lowerRight, upperRight, lowerLeft, upperRight, upperLeft)
  }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2))
  geometry.setIndex(indices)
  geometry.computeVertexNormals()
  return named(geometry, 'golden-monitor-front-positive-z-screen')
}

function createMonitorStandGeometry() {
  const mount = transformed(
    new THREE.CylinderGeometry(0.075, 0.075, 0.045, 10),
    new THREE.Matrix4()
      .makeRotationX(Math.PI / 2)
      .premultiply(new THREE.Matrix4().makeTranslation(0, -0.08, -0.055)),
  )
  return mergeNamed('golden-monitor-support-and-base', [
    boxAt([0.052, 0.22, 0.052], [0, -0.17, -0.09]),
    boxAt([0.3, 0.025, 0.065], [0, -0.275, -0.095]),
    boxAt([0.04, 0.025, 0.2], [-0.1, -0.275, 0.005], -0.32),
    boxAt([0.04, 0.025, 0.2], [0.1, -0.275, 0.005], 0.32),
    mount,
  ])
}

function createMonitorShellGeometry() {
  const shellThickness = 0.036
  const frontExtent = shellThickness * 0.5 + GOLDEN_MONITOR_SAGITTA
  const rearExtent = frontExtent - GOLDEN_MONITOR_BOUNDS.depth
  const hubDepth = 0.035
  const hubCenterZ = rearExtent + 0.009 + hubDepth * 0.5
  const vesaPlateDepth = 0.012
  const vesaPlateCenterZ = rearExtent + vesaPlateDepth * 0.5
  const hub = transformed(
    new THREE.CylinderGeometry(0.092, 0.092, hubDepth, 12),
    new THREE.Matrix4()
      .makeRotationX(Math.PI / 2)
      .premultiply(new THREE.Matrix4().makeTranslation(0, -0.012, hubCenterZ)),
  )
  return mergeNamed('golden-monitor-curved-shell-neutral-vesa-hub', [
    createCurvedPanelGeometry(
      GOLDEN_MONITOR_BOUNDS.width,
      GOLDEN_MONITOR_BOUNDS.height,
      shellThickness,
      MONITOR_CURVE_RADIUS,
    ),
    hub,
    boxAt([0.12, 0.12, vesaPlateDepth], [0, -0.012, vesaPlateCenterZ]),
  ])
}

export function createGoldenMonitorGeometries(): GoldenMonitorGeometries {
  return {
    shell: createMonitorShellGeometry(),
    screen: createCurvedScreenGeometry(
      GOLDEN_MONITOR_ACTIVE_AREA.width,
      GOLDEN_MONITOR_ACTIVE_AREA.height,
      0.02,
      MONITOR_CURVE_RADIUS,
      16,
    ),
    stand: createMonitorStandGeometry(),
  }
}

export function createProceduralFurnitureGeometries(): ProceduralFurnitureGeometries {
  return {
    chair: createGoldenChairGeometries(),
    monitor: createGoldenMonitorGeometries(),
  }
}

export function disposeGeometryRecord<T extends object>(record: T) {
  ;(Object.values(record) as THREE.BufferGeometry[]).forEach((geometry) => geometry.dispose())
}

export function disposeProceduralFurnitureGeometries(geometries: ProceduralFurnitureGeometries) {
  disposeGeometryRecord(geometries.chair)
  disposeGeometryRecord(geometries.monitor)
}

export function createChairMeshAlphaTexture(size = 128) {
  const data = new Uint8Array(size * size * 4)
  for (let y = 0; y < size; y += 1) {
    for (let x = 0; x < size; x += 1) {
      const index = (y * size + x) * 4
      const weaveX = x % 8
      const weaveY = y % 8
      // Cosm's suspension reads as a dense translucent textile at room scale.
      // Keep the contrast deliberately soft so mipmapping does not turn the
      // repeated weave into high-frequency moire across the full chair field.
      const value = weaveX <= 1 || weaveY <= 1 ? 210 : 154
      data[index] = value
      data[index + 1] = value
      data[index + 2] = value
      data[index + 3] = 255
    }
  }
  const texture = new THREE.DataTexture(data, size, size, THREE.RGBAFormat)
  texture.wrapS = THREE.RepeatWrapping
  texture.wrapT = THREE.RepeatWrapping
  texture.magFilter = THREE.LinearFilter
  texture.minFilter = THREE.LinearMipmapLinearFilter
  texture.needsUpdate = true
  return texture
}

/**
 * Reuses the layout anchor pose while replacing the old part scale with the
 * metre-scale geometry baked into the golden asset. This keeps every part of
 * a chair/monitor under one shared rigid transform.
 */
export function deriveFurniturePlacements(
  anchors: readonly PerformanceInstance[],
  color: string,
): PerformanceInstance[] {
  return anchors.map((anchor) => ({
    id: anchor.id,
    ownerId: anchor.ownerId,
    position: [...anchor.position],
    rotation: [...anchor.rotation],
    scale: [1, 1, 1],
    color,
  }))
}

export function countGeometryTriangles(geometry: THREE.BufferGeometry) {
  const index = geometry.getIndex()
  return index ? index.count / 3 : (geometry.getAttribute('position')?.count ?? 0) / 3
}

function countGeometryRecordTriangles<T extends object>(record: T) {
  return (Object.values(record) as THREE.BufferGeometry[]).reduce(
    (total, geometry) => total + countGeometryTriangles(geometry),
    0,
  )
}

export function estimateFurnitureTriangles(
  geometries: ProceduralFurnitureGeometries,
  chairCount: number,
  monitorCount: number,
): FurnitureTriangleMetrics {
  const chairPerInstance = countGeometryRecordTriangles(geometries.chair)
  const monitorPerInstance = countGeometryRecordTriangles(geometries.monitor)
  return {
    chairPerInstance,
    monitorPerInstance,
    visibleTotal: chairPerInstance * chairCount + monitorPerInstance * monitorCount,
  }
}
