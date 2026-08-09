import {
  Component,
  Suspense,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  type ReactNode,
} from 'react'
import { useGLTF, useTexture } from '@react-three/drei'
import * as THREE from 'three'
import { useExperienceStore } from '../../state/useExperienceStore'
import {
  EXTERIOR_DEMO_SPEC,
  type ExteriorDetail,
  type ExteriorGardenModuleSpec,
} from '../../domain/exteriorSpec'
import { mmToMeters } from '../../domain/units'
import { createMassingGeometry } from './exteriorGeometry'
import { localYawTowardWorldTarget, resolveGardenBandBounds } from './exteriorComposition'
import {
  resolveControl3TowerAsset,
  resolveGoldenTowerAsset,
  resolveTowerExteriorVariant,
  type TowerExteriorVariant,
} from './towerExteriorAsset'

const CURTAIN_WALL_PANEL_URL = '/assets/approved/materials/vmc-curtain-wall-panel-v1.webp'
const CITY_CROWN_HEIGHT_MM = 8_000
const PROW_CROWN_HEIGHT_MM = 12_000
const PROW_REVEAL_OFFSET_WORLD_Z_M = 14
const GARDEN_CAVITY_DEPTH_M = 5.2
const GARDEN_FRONT_Z_M = -0.66

export interface TowerExteriorProps {
  centerX: number
  centerZ: number
  noche: boolean
  detail?: ExteriorDetail
}

const YPF_STROKES = [
  // Y
  { x: -5.95, y: 1.22, width: 0.62, height: 2.55, rotationZ: 0.52 },
  { x: -4.72, y: 1.22, width: 0.62, height: 2.55, rotationZ: -0.52 },
  { x: -5.34, y: -1.05, width: 0.68, height: 2.65, rotationZ: 0 },
  // P
  { x: -0.82, y: 0, width: 0.68, height: 4.75, rotationZ: 0 },
  { x: 0.48, y: 2.04, width: 3.25, height: 0.64, rotationZ: 0 },
  { x: 0.34, y: 0.15, width: 2.95, height: 0.64, rotationZ: 0 },
  { x: 1.72, y: 1.1, width: 0.64, height: 2.5, rotationZ: 0 },
  // F
  { x: 4.62, y: 0, width: 0.68, height: 4.75, rotationZ: 0 },
  { x: 5.98, y: 2.04, width: 3.4, height: 0.64, rotationZ: 0 },
  { x: 5.72, y: 0.15, width: 2.9, height: 0.64, rotationZ: 0 },
] as const

const YPF_STROKE_DESIGN_WIDTH_M = 14.53
const YPF_STROKE_DESIGN_HEIGHT_M = 4.86

function createChamferedRectangleShape(widthMm: number, depthMm: number) {
  const halfWidth = mmToMeters(widthMm) / 2
  const halfDepth = mmToMeters(depthMm) / 2
  const chamfer = Math.min(halfWidth, halfDepth) * 0.085
  return new THREE.Shape([
    new THREE.Vector2(-halfWidth + chamfer, -halfDepth),
    new THREE.Vector2(halfWidth - chamfer, -halfDepth),
    new THREE.Vector2(halfWidth, -halfDepth + chamfer),
    new THREE.Vector2(halfWidth, halfDepth - chamfer),
    new THREE.Vector2(halfWidth - chamfer, halfDepth),
    new THREE.Vector2(-halfWidth + chamfer, halfDepth),
    new THREE.Vector2(-halfWidth, halfDepth - chamfer),
    new THREE.Vector2(-halfWidth, -halfDepth + chamfer),
  ])
}

function createArchitecturalProwShape(widthMm: number, depthMm: number) {
  const halfWidth = mmToMeters(widthMm) / 2
  const halfDepth = mmToMeters(depthMm) / 2
  const shape = new THREE.Shape()
  shape.moveTo(halfWidth, 0)
  shape.quadraticCurveTo(halfWidth * 0.5, halfDepth * 0.68, halfWidth * 0.08, halfDepth * 0.94)
  shape.lineTo(-halfWidth * 0.62, halfDepth)
  shape.lineTo(-halfWidth, halfDepth * 0.46)
  shape.lineTo(-halfWidth, -halfDepth * 0.46)
  shape.lineTo(-halfWidth * 0.62, -halfDepth)
  shape.lineTo(halfWidth * 0.08, -halfDepth * 0.94)
  shape.quadraticCurveTo(halfWidth * 0.5, -halfDepth * 0.68, halfWidth, 0)
  shape.closePath()
  return shape
}

function createOpposingCrownGeometry(
  shape: THREE.Shape,
  lowHeight: number,
  highHeight: number,
  highAtPositiveX: boolean,
) {
  const geometry = createMassingGeometry(shape, highHeight * 1_000, 0)
  geometry.computeBoundingBox()
  const positions = geometry.getAttribute('position')
  const bounds = geometry.boundingBox
  const minX = bounds?.min.x ?? -1
  const maxX = bounds?.max.x ?? 1
  const spanX = Math.max(0.001, maxX - minX)

  for (let index = 0; index < positions.count; index += 1) {
    if (positions.getY(index) < highHeight * 0.5) continue
    const progress = THREE.MathUtils.clamp((positions.getX(index) - minX) / spanX, 0, 1)
    const crownProgress = highAtPositiveX ? progress : 1 - progress
    positions.setY(index, THREE.MathUtils.lerp(lowHeight, highHeight, crownProgress))
  }

  positions.needsUpdate = true
  geometry.computeVertexNormals()
  geometry.computeBoundingBox()
  geometry.computeBoundingSphere()
  return geometry
}

function YpfFacadeSign({ night }: { night: boolean }) {
  const signage = EXTERIOR_DEMO_SPEC.signage
  const letters = useRef<THREE.InstancedMesh>(null)

  useLayoutEffect(() => {
    if (!letters.current) return
    const matrix = new THREE.Matrix4()
    const quaternion = new THREE.Quaternion()
    YPF_STROKES.forEach((stroke, index) => {
      quaternion.setFromEuler(new THREE.Euler(0, 0, stroke.rotationZ))
      matrix.compose(
        new THREE.Vector3(stroke.x, stroke.y, 0.78),
        quaternion,
        new THREE.Vector3(stroke.width, stroke.height, 0.22),
      )
      letters.current?.setMatrixAt(index, matrix)
    })
    letters.current.instanceMatrix.needsUpdate = true
    letters.current.computeBoundingSphere()
  }, [])

  return (
    <group
      name="ypf-facade-sign"
      position={[
        mmToMeters(signage.positionMm.x),
        mmToMeters(signage.positionMm.elevation),
        mmToMeters(signage.positionMm.y),
      ]}
      rotation={[0, signage.rotationRad, 0]}
      scale={[
        mmToMeters(signage.widthMm) / YPF_STROKE_DESIGN_WIDTH_M,
        mmToMeters(signage.heightMm) / YPF_STROKE_DESIGN_HEIGHT_M,
        1,
      ]}
      userData={{
        classification: 'DEMO / NO VERIFICADO',
        provenance: 'procedural letters; no YPF logo asset embedded',
      }}
      renderOrder={6}
    >
      <mesh position={[0, -0.08, 0.52]} renderOrder={5}>
        <boxGeometry args={[16.4, 6.6, 0.3]} />
        <meshBasicMaterial color={night ? '#02070b' : '#16242a'} toneMapped />
      </mesh>
      <instancedMesh
        ref={letters}
        args={[undefined, undefined, YPF_STROKES.length]}
        frustumCulled={false}
      >
        <boxGeometry args={[1, 1, 1]} />
        <meshPhysicalMaterial
          color={night ? '#e0f7fa' : '#ffffff'}
          emissive={night ? '#4fc3f7' : '#e0e0e0'}
          emissiveIntensity={night ? 1.25 : 0.08}
          metalness={0}
          roughness={0.3}
          clearcoat={0.35}
        />
      </instancedMesh>
    </group>
  )
}

const ATRIUM_SLABS = [
  { x: 0, y: -0.41, z: 0.72, width: 0.92, depth: 0.76 },
  { x: 0.02, y: -0.21, z: 0.68, width: 0.86, depth: 0.7 },
  { x: -0.01, y: 0, z: 0.7, width: 0.9, depth: 0.74 },
  { x: 0.03, y: 0.21, z: 0.66, width: 0.84, depth: 0.68 },
  { x: 0, y: 0.41, z: 0.72, width: 0.92, depth: 0.76 },
] as const

const ATRIUM_PLANTS = [
  { x: -0.27, y: -0.18, z: 0.46, width: 0.25, height: 0.34, depth: 0.22, yaw: -0.12 },
  { x: 0.03, y: 0.04, z: 0.7, width: 0.28, height: 0.36, depth: 0.21, yaw: 0.08 },
  { x: 0.29, y: -0.1, z: 0.48, width: 0.23, height: 0.32, depth: 0.2, yaw: 0.16 },
  { x: -0.13, y: 0.2, z: 0.58, width: 0.24, height: 0.29, depth: 0.21, yaw: -0.05 },
  { x: 0.25, y: 0.3, z: 0.72, width: 0.22, height: 0.27, depth: 0.2, yaw: 0.12 },
  { x: -0.34, y: 0.31, z: 0.68, width: 0.2, height: 0.25, depth: 0.19, yaw: -0.18 },
] as const

const ATRIUM_TRUNKS = [
  { x: -0.27, y: -0.12, z: 0.46, height: 0.62 },
  { x: 0.02, y: -0.08, z: 0.7, height: 0.72 },
  { x: 0.28, y: -0.14, z: 0.48, height: 0.58 },
  { x: -0.12, y: 0.02, z: 0.58, height: 0.48 },
  { x: 0.25, y: 0.06, z: 0.72, height: 0.44 },
] as const

const CANOPY_CLUSTER_VARIANTS = [
  { width: 0.24, height: 0.27, depth: 0.24, x: -0.54, y: -0.06, z: -0.16 },
  { width: 0.22, height: 0.24, depth: 0.22, x: -0.24, y: 0.18, z: 0.08 },
  { width: 0.25, height: 0.28, depth: 0.23, x: 0.04, y: 0.3, z: -0.04 },
  { width: 0.23, height: 0.25, depth: 0.21, x: 0.31, y: 0.12, z: 0.14 },
  { width: 0.2, height: 0.23, depth: 0.2, x: 0.57, y: -0.08, z: -0.1 },
  { width: 0.19, height: 0.21, depth: 0.18, x: -0.06, y: -0.24, z: 0.22 },
  { width: 0.18, height: 0.2, depth: 0.18, x: 0.34, y: -0.27, z: 0.3 },
] as const

function makeSoftCanopyGeometry() {
  const geometry = new THREE.SphereGeometry(1, 12, 8)
  const position = geometry.getAttribute('position')
  const vertex = new THREE.Vector3()
  for (let index = 0; index < position.count; index += 1) {
    vertex.fromBufferAttribute(position, index)
    const hash = Math.sin(vertex.x * 17.13 + vertex.y * 37.71 + vertex.z * 61.19) * 43_758.5453
    const variation = 0.88 + (hash - Math.floor(hash)) * 0.18
    vertex.multiplyScalar(variation)
    position.setXYZ(index, vertex.x, vertex.y * 0.78, vertex.z * 0.92)
  }
  position.needsUpdate = true
  geometry.computeVertexNormals()
  return geometry
}

function GardenFacade({
  modules,
  night,
}: {
  modules: readonly ExteriorGardenModuleSpec[]
  night: boolean
}) {
  const canopies = useRef<THREE.InstancedMesh>(null)
  const trunks = useRef<THREE.InstancedMesh>(null)
  const slabs = useRef<THREE.InstancedMesh>(null)
  const planters = useRef<THREE.InstancedMesh>(null)
  const cavityFrame = useRef<THREE.InstancedMesh>(null)
  const columns = useRef<THREE.InstancedMesh>(null)
  const lightBars = useRef<THREE.InstancedMesh>(null)
  const band = useMemo(() => resolveGardenBandBounds(modules), [modules])
  const canopyGeometry = useMemo(() => makeSoftCanopyGeometry(), [])
  const canopyCount = ATRIUM_PLANTS.length * CANOPY_CLUSTER_VARIANTS.length

  useEffect(() => () => canopyGeometry.dispose(), [canopyGeometry])

  useLayoutEffect(() => {
    if (!band || !canopies.current || !trunks.current) return
    const matrix = new THREE.Matrix4()
    const gardenHeight = mmToMeters(band.heightMm)
    const gardenWidth = mmToMeters(band.widthMm)
    const cavityDepth = Math.max(mmToMeters(band.depthMm) * 5.2, GARDEN_CAVITY_DEPTH_M)
    const frontZ = GARDEN_FRONT_Z_M
    const backZ = frontZ + cavityDepth
    const cavityCenterZ = (frontZ + backZ) / 2
    const dayFoliage = ['#173d2c', '#2f5b3d', '#123426', '#496c48']
    const nightFoliage = ['#10291f', '#21432d', '#0c2019', '#315138']

    ATRIUM_PLANTS.forEach((plant, index) => {
      CANOPY_CLUSTER_VARIANTS.forEach((variant, cluster) => {
        const clusterIndex = index * CANOPY_CLUSTER_VARIANTS.length + cluster
        const width = plant.width * gardenWidth * variant.width * 1.26
        const height = plant.height * gardenHeight * variant.height * 1.22
        const depth = plant.depth * cavityDepth * variant.depth * 1.18
        matrix.compose(
          new THREE.Vector3(
            plant.x * gardenWidth + width * variant.x,
            plant.y * gardenHeight + height * variant.y,
            frontZ + plant.z * cavityDepth + depth * variant.z,
          ),
          new THREE.Quaternion().setFromEuler(
            new THREE.Euler(0.05 * ((index % 3) - 1), plant.yaw + cluster * 0.19, 0),
          ),
          new THREE.Vector3(width, height, depth),
        )
        canopies.current?.setMatrixAt(clusterIndex, matrix)
        const palette = night ? nightFoliage : dayFoliage
        canopies.current?.setColorAt(clusterIndex, new THREE.Color(palette[clusterIndex % 4]))
      })
    })

    canopies.current.instanceMatrix.needsUpdate = true
    if (canopies.current.instanceColor) canopies.current.instanceColor.needsUpdate = true
    canopies.current.computeBoundingSphere()

    ATRIUM_TRUNKS.forEach((trunk, index) => {
      const height = trunk.height * gardenHeight
      matrix.compose(
        new THREE.Vector3(
          trunk.x * gardenWidth,
          trunk.y * gardenHeight,
          frontZ + trunk.z * cavityDepth,
        ),
        new THREE.Quaternion(),
        new THREE.Vector3(0.14, height, 0.14),
      )
      trunks.current?.setMatrixAt(index, matrix)
    })
    trunks.current.instanceMatrix.needsUpdate = true
    trunks.current.computeBoundingSphere()

    if (slabs.current) {
      ATRIUM_SLABS.forEach((slab, index) => {
        matrix.compose(
          new THREE.Vector3(
            slab.x * gardenWidth,
            slab.y * gardenHeight,
            frontZ + slab.z * cavityDepth,
          ),
          new THREE.Quaternion(),
          new THREE.Vector3(slab.width * gardenWidth, 0.18, slab.depth * cavityDepth),
        )
        slabs.current?.setMatrixAt(index, matrix)
      })
      slabs.current.instanceMatrix.needsUpdate = true
      slabs.current.computeBoundingSphere()
    }

    if (planters.current) {
      ATRIUM_SLABS.forEach((slab, index) => {
        matrix.compose(
          new THREE.Vector3(
            slab.x * gardenWidth,
            slab.y * gardenHeight + 0.34,
            frontZ + cavityDepth * 0.38,
          ),
          new THREE.Quaternion(),
          new THREE.Vector3(slab.width * gardenWidth * 0.74, 0.52, 0.68),
        )
        planters.current?.setMatrixAt(index, matrix)
      })
      planters.current.instanceMatrix.needsUpdate = true
      planters.current.computeBoundingSphere()
    }

    if (cavityFrame.current) {
      const frameTransforms = [
        { x: -gardenWidth / 2, y: 0, width: 0.5, height: gardenHeight + 0.8, depth: cavityDepth },
        { x: gardenWidth / 2, y: 0, width: 0.5, height: gardenHeight + 0.8, depth: cavityDepth },
        { x: 0, y: -gardenHeight / 2, width: gardenWidth, height: 0.5, depth: cavityDepth },
        { x: 0, y: gardenHeight / 2, width: gardenWidth, height: 0.5, depth: cavityDepth },
      ]
      frameTransforms.forEach((frame, index) => {
        matrix.compose(
          new THREE.Vector3(frame.x, frame.y, cavityCenterZ),
          new THREE.Quaternion(),
          new THREE.Vector3(frame.width, frame.height, frame.depth),
        )
        cavityFrame.current?.setMatrixAt(index, matrix)
      })
      cavityFrame.current.instanceMatrix.needsUpdate = true
      cavityFrame.current.computeBoundingSphere()
    }

    if (columns.current) {
      const columnXs = [-0.32, 0, 0.32]
      columnXs.forEach((x, index) => {
        matrix.compose(
          new THREE.Vector3(x * gardenWidth, 0, backZ - 0.55),
          new THREE.Quaternion(),
          new THREE.Vector3(0.18, gardenHeight * 0.94, 0.22),
        )
        columns.current?.setMatrixAt(index, matrix)
      })
      columns.current.instanceMatrix.needsUpdate = true
      columns.current.computeBoundingSphere()
    }

    if (lightBars.current) {
      ATRIUM_SLABS.forEach((slab, index) => {
        matrix.compose(
          new THREE.Vector3(
            slab.x * gardenWidth,
            slab.y * gardenHeight - 0.2,
            frontZ + (slab.z - slab.depth * 0.34) * cavityDepth,
          ),
          new THREE.Quaternion(),
          new THREE.Vector3(slab.width * gardenWidth * 0.42, 0.07, 0.09),
        )
        lightBars.current?.setMatrixAt(index, matrix)
      })
      lightBars.current.instanceMatrix.needsUpdate = true
      lightBars.current.computeBoundingSphere()
    }
  }, [band, night])

  if (!band) return null

  const gardenWidth = mmToMeters(band.widthMm)
  const gardenHeight = mmToMeters(band.heightMm)
  const cavityDepth = Math.max(mmToMeters(band.depthMm) * 5.2, GARDEN_CAVITY_DEPTH_M)
  const frontZ = GARDEN_FRONT_Z_M
  const backZ = frontZ + cavityDepth

  return (
    <group
      name="winter-garden-demo-floors-26-31"
      position={[
        mmToMeters(band.centerMm.x),
        mmToMeters(band.centerElevationMm),
        mmToMeters(band.centerMm.y),
      ]}
      rotation={[0, band.rotationRad, 0]}
      userData={{
        classification: 'DEMO / NO VERIFICADO',
        reference: 'continuous six-level high garden; public sources report floors 26–31',
      }}
    >
      <mesh name="winter-garden-back-wall" position={[0, 0, backZ]} renderOrder={5}>
        <boxGeometry args={[gardenWidth * 0.92, gardenHeight * 0.94, 0.3]} />
        <meshStandardMaterial
          color={night ? '#11191a' : '#445153'}
          emissive={night ? '#111b1b' : '#000000'}
          emissiveIntensity={night ? 0.24 : 0}
          metalness={0}
          roughness={0.76}
        />
      </mesh>
      <instancedMesh ref={cavityFrame} args={[undefined, undefined, 4]} renderOrder={6}>
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial
          color={night ? '#394b4d' : '#718083'}
          metalness={0.62}
          roughness={0.4}
        />
      </instancedMesh>
      <instancedMesh ref={slabs} args={[undefined, undefined, ATRIUM_SLABS.length]} renderOrder={7}>
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial
          color={night ? '#56504a' : '#aaa69e'}
          metalness={0}
          roughness={0.74}
        />
      </instancedMesh>
      <instancedMesh
        ref={planters}
        args={[undefined, undefined, ATRIUM_SLABS.length]}
        renderOrder={7}
      >
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial
          color={night ? '#3d4540' : '#6e7771'}
          metalness={0.14}
          roughness={0.72}
        />
      </instancedMesh>
      <instancedMesh ref={columns} args={[undefined, undefined, 3]} renderOrder={7}>
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial
          color={night ? '#385158' : '#55696f'}
          metalness={0.82}
          roughness={0.26}
        />
      </instancedMesh>
      <instancedMesh
        ref={trunks}
        args={[undefined, undefined, ATRIUM_TRUNKS.length]}
        renderOrder={8}
      >
        <cylinderGeometry args={[1, 1.15, 1, 10]} />
        <meshStandardMaterial
          color={night ? '#72543b' : '#66513d'}
          metalness={0}
          roughness={0.96}
        />
      </instancedMesh>
      <instancedMesh ref={canopies} args={[undefined, undefined, canopyCount]} renderOrder={8}>
        <primitive attach="geometry" object={canopyGeometry} />
        <meshStandardMaterial color="#ffffff" roughness={0.88} metalness={0} />
      </instancedMesh>
      <instancedMesh
        ref={lightBars}
        args={[undefined, undefined, ATRIUM_SLABS.length]}
        renderOrder={9}
      >
        <boxGeometry args={[1, 1, 1]} />
        <meshBasicMaterial
          color={night ? '#d0a06d' : '#68777b'}
          transparent
          opacity={night ? 0.95 : 0.18}
          toneMapped={false}
          depthWrite={false}
        />
      </instancedMesh>
      <mesh position={[0, 0, frontZ - 0.16]} renderOrder={10}>
        <planeGeometry args={[gardenWidth, gardenHeight]} />
        <meshPhysicalMaterial
          color={night ? '#152d37' : '#294952'}
          metalness={0}
          roughness={night ? 0.28 : 0.32}
          ior={1.46}
          clearcoat={0.34}
          clearcoatRoughness={0.26}
          envMapIntensity={1.2}
          transparent
          opacity={night ? 0.12 : 0.055}
          depthWrite={false}
          side={THREE.DoubleSide}
        />
      </mesh>
      {night ? (
        <>
          <pointLight
            position={[-gardenWidth * 0.22, -gardenHeight * 0.18, frontZ + cavityDepth * 0.56]}
            color="#d5a16b"
            intensity={4.2}
            distance={28}
            decay={2}
          />
          <pointLight
            position={[gardenWidth * 0.24, gardenHeight * 0.25, frontZ + cavityDepth * 0.62]}
            color="#8eabb0"
            intensity={2.1}
            distance={24}
            decay={2}
          />
        </>
      ) : null}
    </group>
  )
}

interface CurtainWallDepthProps {
  shape: THREE.Shape
  position: [number, number, number]
  rotationY: number
  baseElevationMm: number
  heightMm: number
  night: boolean
  detail: ExteriorDetail
  skin: 'city' | 'river'
  surfaceOpacity: number
  topShiftXMm: number
  topShiftZMm: number
}

function CurtainWallDepth({
  shape,
  position,
  rotationY,
  baseElevationMm,
  heightMm,
  night,
  detail,
  skin,
  surfaceOpacity,
  topShiftXMm,
  topShiftZMm,
}: CurtainWallDepthProps) {
  const facadeTexture = useTexture(CURTAIN_WALL_PANEL_URL)
  const facadeTextureRef = useRef(facadeTexture)
  const panels = useRef<THREE.InstancedMesh>(null)
  const mullions = useRef<THREE.InstancedMesh>(null)
  const nightLights = useRef<THREE.InstancedMesh>(null)
  const contourSegments =
    detail === 'near'
      ? skin === 'city'
        ? 32
        : 30
      : detail === 'mid'
        ? skin === 'city'
          ? 24
          : 22
        : skin === 'city'
          ? 14
          : 12
  const floorBands = detail === 'near' ? 36 : detail === 'mid' ? 18 : 9
  const horizontalBands = floorBands
  const verticalEvery = detail === 'near' ? 1 : detail === 'mid' ? 2 : 3
  const contour = useMemo(() => {
    const points = shape.getSpacedPoints(contourSegments)
    const first = points[0]
    const last = points[points.length - 1]
    return first && last && first.distanceTo(last) < 0.0001 ? points.slice(0, -1) : points
  }, [contourSegments, shape])
  const contourCenter = useMemo(
    () =>
      contour
        .reduce((center, point) => center.add(point), new THREE.Vector2())
        .multiplyScalar(1 / Math.max(1, contour.length)),
    [contour],
  )
  const segments = useMemo(
    () =>
      contour.map((point, index) => {
        const next = contour[(index + 1) % contour.length] ?? point
        const deltaX = next.x - point.x
        const deltaY = next.y - point.y
        const length = Math.hypot(deltaX, deltaY)
        let normalX = length > 0 ? deltaY / length : 0
        let normalZ = length > 0 ? deltaX / length : 1
        const midpointX = (point.x + next.x) / 2
        const midpointZ = -(point.y + next.y) / 2
        const radialX = midpointX - contourCenter.x
        const radialZ = midpointZ + contourCenter.y
        if (normalX * radialX + normalZ * radialZ < 0) {
          normalX *= -1
          normalZ *= -1
        }
        return {
          x: midpointX,
          z: midpointZ,
          length,
          yaw: Math.atan2(deltaY, deltaX),
          normalX,
          normalZ,
        }
      }),
    [contour, contourCenter],
  )
  const verticalPoints = useMemo(
    () =>
      contour.flatMap((point, index) => {
        if (index % verticalEvery !== 0) return []
        const previous = segments[(index - 1 + segments.length) % segments.length]
        const next = segments[index]
        const normal = new THREE.Vector2(
          (previous?.normalX ?? 0) + (next?.normalX ?? 0),
          (previous?.normalZ ?? 0) + (next?.normalZ ?? 0),
        )
        if (normal.lengthSq() < 0.0001) normal.set(next?.normalX ?? 0, next?.normalZ ?? 1)
        normal.normalize()
        return [{ point, normalX: normal.x, normalZ: normal.y, segment: next }]
      }),
    [contour, segments, verticalEvery],
  )
  const mullionCount = segments.length * (horizontalBands + 1) + verticalPoints.length * floorBands
  const panelCount = segments.length * floorBands
  const gardenBand = useMemo(
    () => (skin === 'city' ? resolveGardenBandBounds(EXTERIOR_DEMO_SPEC.garden.modules) : null),
    [skin],
  )
  const panelInstanceColor = useMemo(() => {
    const dayPalette =
      skin === 'city'
        ? ['#68777a', '#879496', '#748286', '#9ca5a4', '#5e7075', '#858b87']
        : ['#909b9b', '#b1b7b4', '#7b898c', '#a2abaa', '#89918d', '#687d82']
    const nightPalette =
      skin === 'city'
        ? ['#8ca3a7', '#6f8990', '#a4b5b7', '#78949a']
        : ['#708e94', '#8ba4a8', '#637f86', '#9bafb2']
    const palette = night ? nightPalette : dayPalette
    const colors = new Float32Array(panelCount * 3)
    let index = 0
    for (let floor = 0; floor < floorBands; floor += 1) {
      segments.forEach((_, segmentIndex) => {
        const variation = (floor * 11 + segmentIndex * 7 + (skin === 'city' ? 3 : 1)) % 23
        new THREE.Color(palette[variation % palette.length] ?? palette[0]).toArray(
          colors,
          index * 3,
        )
        index += 1
      })
    }
    return new THREE.InstancedBufferAttribute(colors, 3)
  }, [floorBands, night, panelCount, segments, skin])
  const nightInstanceColor = useMemo(
    () => new THREE.InstancedBufferAttribute(new Float32Array(panelCount * 3).fill(1), 3),
    [panelCount],
  )

  useLayoutEffect(() => {
    facadeTextureRef.current = facadeTexture
    const texture = facadeTextureRef.current
    texture.colorSpace = THREE.SRGBColorSpace
    texture.wrapS = THREE.ClampToEdgeWrapping
    texture.wrapT = THREE.ClampToEdgeWrapping
    texture.anisotropy = 8
    texture.needsUpdate = true
  }, [facadeTexture])

  useLayoutEffect(() => {
    if (!panels.current || !mullions.current || !nightLights.current || segments.length === 0) {
      return
    }
    const base = mmToMeters(baseElevationMm)
    const height = mmToMeters(heightMm)
    const topShiftX = mmToMeters(topShiftXMm)
    const topShiftZ = mmToMeters(topShiftZMm)
    const floorHeight = height / floorBands
    const matrix = new THREE.Matrix4()
    const positionVector = new THREE.Vector3()
    const lightPositionVector = new THREE.Vector3()
    const lightScale = new THREE.Vector3()
    const quaternion = new THREE.Quaternion()
    const scale = new THREE.Vector3()
    const euler = new THREE.Euler()
    let cursor = 0

    for (let band = 0; band <= horizontalBands; band += 1) {
      const progress = band / horizontalBands
      const y = base + progress * height
      for (const segment of segments) {
        euler.set(0, segment.yaw, 0)
        quaternion.setFromEuler(euler)
        positionVector.set(
          segment.x + segment.normalX * 0.42 + topShiftX * progress,
          y,
          segment.z + segment.normalZ * 0.42 + topShiftZ * progress,
        )
        scale.set(segment.length * 1.025, detail === 'near' ? 0.055 : 0.075, 0.12)
        matrix.compose(positionVector, quaternion, scale)
        mullions.current.setMatrixAt(cursor, matrix)
        cursor += 1
      }
    }

    verticalPoints.forEach(({ point, normalX, normalZ, segment }) => {
      euler.set(0, segment?.yaw ?? 0, 0)
      quaternion.setFromEuler(euler)
      for (let floor = 0; floor < floorBands; floor += 1) {
        const progress = (floor + 0.5) / floorBands
        positionVector.set(
          point.x + normalX * 0.44 + topShiftX * progress,
          base + progress * height,
          -point.y + normalZ * 0.44 + topShiftZ * progress,
        )
        scale.set(detail === 'near' ? 0.065 : 0.09, floorHeight, 0.13)
        matrix.compose(positionVector, quaternion, scale)
        mullions.current?.setMatrixAt(cursor, matrix)
        cursor += 1
      }
    })
    mullions.current.instanceMatrix.needsUpdate = true
    mullions.current.computeBoundingSphere()

    const litPalette = night
      ? ['#e8b76d', '#ffd99a', '#a7c3ca', '#d59b5e']
      : ['#a9bec1', '#d7c7a8', '#859ea3', '#bdc9c8']
    cursor = 0
    let lightCursor = 0
    for (let floor = 0; floor < floorBands; floor += 1) {
      const y = base + (floor + 0.5) * floorHeight
      const progress = (floor + 0.5) / floorBands
      segments.forEach((segment, segmentIndex) => {
        euler.set(0, segment.yaw, 0)
        quaternion.setFromEuler(euler)
        positionVector.set(
          segment.x + segment.normalX * 0.24 + topShiftX * progress,
          y,
          segment.z + segment.normalZ * 0.24 + topShiftZ * progress,
        )
        const isGardenOpening = Boolean(
          gardenBand &&
          y >= mmToMeters(gardenBand.bottomMm) &&
          y <= mmToMeters(gardenBand.topMm) &&
          segment.x < -18 &&
          Math.abs(segment.z) <= mmToMeters(gardenBand.widthMm) * 0.54,
        )
        scale.set(
          isGardenOpening ? 0.0001 : segment.length * (detail === 'near' ? 0.995 : 0.96),
          isGardenOpening ? 0.0001 : floorHeight * (detail === 'near' ? 0.992 : 0.94),
          isGardenOpening ? 0.0001 : 0.052,
        )
        matrix.compose(positionVector, quaternion, scale)
        panels.current?.setMatrixAt(cursor, matrix)
        const variation = (floor * 11 + segmentIndex * 7 + (skin === 'city' ? 3 : 1)) % 23
        const isLit =
          !isGardenOpening &&
          floor > 1 &&
          (night ? variation < 5 : variation === 0 || variation === 7)
        if (isLit) {
          lightPositionVector.set(
            positionVector.x + segment.normalX * 0.14,
            positionVector.y,
            positionVector.z + segment.normalZ * 0.14,
          )
          lightScale.copy(scale)
          lightScale.z = 0.012
          matrix.compose(lightPositionVector, quaternion, lightScale)
          nightLights.current?.setMatrixAt(lightCursor, matrix)
          nightLights.current?.setColorAt(
            lightCursor,
            new THREE.Color(
              litPalette[(floor + segmentIndex) % litPalette.length] ?? litPalette[0],
            ),
          )
          lightCursor += 1
        }
        cursor += 1
      })
    }
    panels.current.instanceMatrix.needsUpdate = true
    panels.current.computeBoundingSphere()
    nightLights.current.count = lightCursor
    nightLights.current.instanceMatrix.needsUpdate = true
    if (nightLights.current.instanceColor) nightLights.current.instanceColor.needsUpdate = true
    nightLights.current.computeBoundingSphere()
  }, [
    baseElevationMm,
    contour,
    detail,
    floorBands,
    gardenBand,
    heightMm,
    horizontalBands,
    night,
    segments,
    skin,
    topShiftXMm,
    topShiftZMm,
    verticalEvery,
    verticalPoints,
  ])

  return (
    <group
      position={position}
      rotation={[0, rotationY, 0]}
      name={`${skin}-curtain-wall-depth`}
      userData={{ classification: 'PROCEDURAL DEMO / NO VERIFICADO' }}
    >
      <instancedMesh
        ref={panels}
        args={[undefined, undefined, panelCount]}
        instanceColor={panelInstanceColor}
        renderOrder={3}
      >
        <boxGeometry args={[1, 1, 1]} />
        <meshPhysicalMaterial
          color="#ffffff"
          map={facadeTexture}
          emissive={night ? '#173b48' : '#000000'}
          emissiveMap={night ? facadeTexture : undefined}
          emissiveIntensity={night ? 0.52 : 0}
          side={THREE.DoubleSide}
          metalness={0}
          roughness={night ? 0.3 : 0.31}
          specularIntensity={0.72}
          clearcoat={0.34}
          clearcoatRoughness={0.28}
          envMapIntensity={night ? 1.22 : 1.34}
          transparent={surfaceOpacity < 1}
          opacity={surfaceOpacity}
          depthWrite={surfaceOpacity === 1}
        />
      </instancedMesh>
      <instancedMesh
        ref={nightLights}
        args={[undefined, undefined, panelCount]}
        instanceColor={nightInstanceColor}
        renderOrder={4}
      >
        <boxGeometry args={[1, 1, 1]} />
        <meshBasicMaterial
          vertexColors
          transparent
          opacity={surfaceOpacity * (night ? 0.92 : 0.18)}
          depthWrite={false}
          toneMapped={false}
        />
      </instancedMesh>
      <instancedMesh
        ref={mullions}
        args={[undefined, undefined, mullionCount]}
        renderOrder={5}
        visible={detail === 'near'}
      >
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial
          color={night ? '#34454a' : skin === 'city' ? '#566468' : '#657173'}
          emissive={night ? '#10232c' : '#000000'}
          emissiveIntensity={night ? 0.18 : 0}
          metalness={0.62}
          roughness={skin === 'city' ? 0.4 : 0.36}
          transparent={surfaceOpacity < 1}
          opacity={surfaceOpacity}
          depthWrite={surfaceOpacity === 1}
        />
      </instancedMesh>
    </group>
  )
}

useTexture.preload(CURTAIN_WALL_PANEL_URL)

const BASE_COLUMN_COUNT = 12
const BASE_PERGOLA_SLAT_COUNT = 11
const BASE_PERGOLA_MEMBER_COUNT = BASE_PERGOLA_SLAT_COUNT + 4

function ArchitecturalBase({ night, baseElevation }: { night: boolean; baseElevation: number }) {
  const columns = useRef<THREE.InstancedMesh>(null)
  const pergolaMembers = useRef<THREE.InstancedMesh>(null)

  useLayoutEffect(() => {
    if (!columns.current) return
    const matrix = new THREE.Matrix4()
    const quaternion = new THREE.Quaternion()
    for (let index = 0; index < BASE_COLUMN_COUNT; index += 1) {
      const angle = (index / BASE_COLUMN_COUNT) * Math.PI * 2
      matrix.compose(
        new THREE.Vector3(Math.cos(angle) * 38.2, 4.4, Math.sin(angle) * 28.2),
        quaternion,
        new THREE.Vector3(0.38, 8.8, 0.38),
      )
      columns.current.setMatrixAt(index, matrix)
    }
    columns.current.instanceMatrix.needsUpdate = true
    columns.current.computeBoundingSphere()

    if (pergolaMembers.current) {
      for (let index = 0; index < BASE_PERGOLA_SLAT_COUNT; index += 1) {
        matrix.compose(
          new THREE.Vector3(-12 + index * 2.4, 8.22, -36.5),
          quaternion,
          new THREE.Vector3(0.26, 0.24, 12.4),
        )
        pergolaMembers.current.setMatrixAt(index, matrix)
      }
      const canopyColumns = [
        [-11.6, 3.8, -41.8],
        [11.6, 3.8, -41.8],
        [-11.6, 3.8, -31.2],
        [11.6, 3.8, -31.2],
      ] as const
      canopyColumns.forEach((position, index) => {
        matrix.compose(
          new THREE.Vector3(...position),
          quaternion,
          new THREE.Vector3(0.34, 7.6, 0.34),
        )
        pergolaMembers.current?.setMatrixAt(BASE_PERGOLA_SLAT_COUNT + index, matrix)
      })
      pergolaMembers.current.instanceMatrix.needsUpdate = true
      pergolaMembers.current.computeBoundingSphere()
    }
  }, [])

  return (
    <group
      name="tower-atrium-and-arrival"
      position={[0, baseElevation, 0]}
      userData={{ classification: 'CONCEPTUAL / DEMO / NO VERIFICADO' }}
    >
      <mesh position={[0, 4.2, 0]} scale={[35.2, 1, 25.8]} renderOrder={2}>
        <cylinderGeometry args={[1, 1, 8.4, 32, 1, true]} />
        <meshPhysicalMaterial
          color={night ? '#203339' : '#7f9192'}
          metalness={0}
          roughness={0.32}
          ior={1.48}
          clearcoat={0.3}
          clearcoatRoughness={0.3}
          envMapIntensity={1.24}
          transparent
          opacity={night ? 0.48 : 0.34}
          depthWrite={false}
        />
      </mesh>
      <mesh position={[0, 4.15, 0]} scale={[32.4, 1, 22.8]}>
        <cylinderGeometry args={[1, 1, 7.8, 32]} />
        <meshStandardMaterial
          color={night ? '#33271f' : '#73736d'}
          emissive={night ? '#b8783d' : '#5d574a'}
          emissiveIntensity={night ? 0.5 : 0.06}
          metalness={0}
          roughness={0.72}
        />
      </mesh>
      <mesh
        position={[0, 8.75, 0]}
        rotation={[-Math.PI / 2, 0, 0]}
        scale={[1.22, 0.92, 1]}
        receiveShadow
      >
        <ringGeometry args={[21.8, 31.4, 64]} />
        <meshStandardMaterial
          color={night ? '#798b91' : '#c3c8c6'}
          metalness={0.62}
          roughness={0.3}
          side={THREE.DoubleSide}
        />
      </mesh>
      {[21.8, 31.4].map((radius) => (
        <mesh
          key={`arrival-canopy-rim-${radius}`}
          position={[0, 8.73, 0]}
          rotation={[Math.PI / 2, 0, 0]}
          scale={[1.22, 0.92, 1]}
          castShadow
        >
          <torusGeometry args={[radius, radius === 31.4 ? 0.24 : 0.16, 8, 64]} />
          <meshStandardMaterial
            color={night ? '#7c9096' : '#d2d7d4'}
            metalness={0.68}
            roughness={0.28}
          />
        </mesh>
      ))}
      <instancedMesh ref={columns} args={[undefined, undefined, BASE_COLUMN_COUNT]} castShadow>
        <cylinderGeometry args={[1, 1, 1, 12]} />
        <meshStandardMaterial
          color={night ? '#71858c' : '#aeb7b7'}
          metalness={0.75}
          roughness={0.26}
        />
      </instancedMesh>
      <mesh position={[0, 7.85, -36.5]} castShadow>
        <boxGeometry args={[28, 0.52, 13.2]} />
        <meshStandardMaterial
          color={night ? '#61736c' : '#aeb7ac'}
          metalness={0.32}
          roughness={0.46}
        />
      </mesh>
      <instancedMesh
        ref={pergolaMembers}
        args={[undefined, undefined, BASE_PERGOLA_MEMBER_COUNT]}
        castShadow
      >
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial
          color={night ? '#395144' : '#4f6d5a'}
          metalness={0.16}
          roughness={0.58}
        />
      </instancedMesh>
      <mesh position={[0, 3.6, -29.2]}>
        <boxGeometry args={[25, 8.8, 0.52]} />
        <meshStandardMaterial
          color={night ? '#13252d' : '#344b54'}
          metalness={0.12}
          roughness={0.34}
          emissive={night ? '#4c2d13' : '#000000'}
          emissiveIntensity={night ? 0.32 : 0}
        />
      </mesh>
      <mesh position={[0, 3.6, -29.49]}>
        <planeGeometry args={[22.8, 7.2]} />
        <meshPhysicalMaterial
          color={night ? '#765334' : '#6c8b94'}
          metalness={0}
          roughness={0.14}
          clearcoat={0.38}
          clearcoatRoughness={0.16}
          envMapIntensity={1.4}
          transparent
          opacity={0.72}
          depthWrite={false}
        />
      </mesh>
      {[-9, -4.5, 0, 4.5, 9].map((x) => (
        <mesh key={x} position={[x, 3.6, -29.67]}>
          <boxGeometry args={[0.14, 7.2, 0.16]} />
          <meshStandardMaterial
            color={night ? '#7b8d92' : '#b4bdbc'}
            metalness={0.72}
            roughness={0.28}
          />
        </mesh>
      ))}
      <mesh position={[0, 7.2, -29.67]}>
        <boxGeometry args={[22.8, 0.16, 0.16]} />
        <meshStandardMaterial
          color={night ? '#7b8d92' : '#b4bdbc'}
          metalness={0.72}
          roughness={0.28}
        />
      </mesh>
      {night ? (
        <pointLight
          position={[0, 4.4, -32.5]}
          color="#e9a35b"
          intensity={2.2}
          distance={28}
          decay={2}
        />
      ) : null}
    </group>
  )
}

function ProceduralTowerExterior({ centerX, centerZ, noche, detail = 'near' }: TowerExteriorProps) {
  const city = EXTERIOR_DEMO_SPEC.massing.find((volume) => volume.kind === 'city-square')
  const prow = EXTERIOR_DEMO_SPEC.massing.find((volume) => volume.kind === 'river-prow')
  const water = EXTERIOR_DEMO_SPEC.site.elements.find((element) => element.kind === 'water')

  if (!city || !prow || !water) {
    throw new Error('The exterior demo spec requires both massing volumes and the river edge')
  }

  const prowRotation = localYawTowardWorldTarget(
    EXTERIOR_DEMO_SPEC.rotationRad,
    prow.centerMm,
    water.centerMm,
  )

  const shapes = useMemo(() => {
    const cityShape = createChamferedRectangleShape(city.sizeMm.width, city.sizeMm.depth)
    const prowShape = createArchitecturalProwShape(
      prow.sizeMm.width * 0.92,
      prow.sizeMm.depth * 0.94,
    )
    return { cityShape, prowShape }
  }, [city, prow])

  const geometry = useMemo(() => {
    const { cityShape, prowShape } = shapes
    return {
      cityMass: createMassingGeometry(
        cityShape,
        city.sizeMm.height - CITY_CROWN_HEIGHT_MM,
        city.baseElevationMm,
        city.taperMm.x,
        city.taperMm.y,
      ),
      prowMass: createMassingGeometry(
        prowShape,
        prow.sizeMm.height - PROW_CROWN_HEIGHT_MM,
        prow.baseElevationMm,
        prow.taperMm.x,
        prow.taperMm.y,
      ),
      cityPlinth: createMassingGeometry(cityShape, 1_200, city.baseElevationMm),
      prowPlinth: createMassingGeometry(prowShape, 1_200, prow.baseElevationMm),
      cityCrown: createOpposingCrownGeometry(
        cityShape,
        0.75,
        mmToMeters(CITY_CROWN_HEIGHT_MM) + 0.35,
        false,
      ),
      prowCrown: createOpposingCrownGeometry(
        prowShape,
        5.6,
        mmToMeters(PROW_CROWN_HEIGHT_MM) + 0.4,
        true,
      ),
    }
  }, [city, prow, shapes])

  useEffect(
    () => () => {
      Object.values(geometry).forEach((item) => item.dispose())
    },
    [geometry],
  )

  const cityPosition: [number, number, number] = [
    mmToMeters(city.centerMm.x),
    0,
    mmToMeters(city.centerMm.y),
  ]
  const revealOffsetLocal = PROW_REVEAL_OFFSET_WORLD_Z_M / Math.sqrt(2)
  const prowPosition: [number, number, number] = [
    mmToMeters(prow.centerMm.x) - revealOffsetLocal,
    0,
    mmToMeters(prow.centerMm.y) + revealOffsetLocal,
  ]
  const top = mmToMeters(city.baseElevationMm + city.sizeMm.height)
  const prowSkinWidth = mmToMeters(prow.sizeMm.width * 0.92)
  const stage = useExperienceStore((state) => state.stage)
  const shellOpacity = stage === 'floor16' ? 0.18 : 1
  const coreOpacity = stage === 'floor16' ? 0.1 : 1
  const facadeOverlayOpacity = stage === 'floor16' ? 0.035 : 0.065

  return (
    <group
      position={[centerX, 0, centerZ]}
      rotation={[0, EXTERIOR_DEMO_SPEC.rotationRad, 0]}
      name={EXTERIOR_DEMO_SPEC.id}
      userData={{
        classification: 'DEMO / NO VERIFICADO',
        presentationNote:
          'river prism receives a small lateral reveal offset for dual-shell legibility',
      }}
    >
      <group position={cityPosition} rotation={[0, city.rotationRad, 0]}>
        <mesh geometry={geometry.cityMass} scale={[0.82, 1, 0.82]} castShadow receiveShadow>
          <meshStandardMaterial
            color={noche ? '#111b1f' : '#303d40'}
            metalness={0}
            roughness={0.46}
            envMapIntensity={1.12}
            transparent={coreOpacity < 1}
            opacity={coreOpacity}
            depthWrite={coreOpacity === 1}
          />
        </mesh>
        <mesh geometry={geometry.cityMass} castShadow receiveShadow renderOrder={4}>
          <meshPhysicalMaterial
            color={noche ? '#34474c' : '#9ba5a5'}
            transmission={0}
            opacity={facadeOverlayOpacity * 0.74}
            transparent
            depthWrite={false}
            ior={1.5}
            thickness={0.08}
            metalness={0}
            roughness={noche ? 0.3 : 0.34}
            specularIntensity={0.68}
            clearcoat={0.28}
            clearcoatRoughness={0.3}
            envMapIntensity={1.2}
          />
        </mesh>
        <mesh geometry={geometry.cityPlinth} scale={[1.08, 1, 1.08]} receiveShadow>
          <meshStandardMaterial
            color={noche ? '#34464d' : '#747e7d'}
            metalness={0.18}
            roughness={0.68}
          />
        </mesh>
      </group>
      <group position={prowPosition} rotation={[0, prowRotation, 0]}>
        <mesh geometry={geometry.prowMass} scale={[0.82, 1, 0.82]} castShadow receiveShadow>
          <meshStandardMaterial
            color={noche ? '#121d21' : '#394749'}
            metalness={0}
            roughness={0.44}
            envMapIntensity={1.16}
            transparent={coreOpacity < 1}
            opacity={coreOpacity}
            depthWrite={coreOpacity === 1}
          />
        </mesh>
        <mesh geometry={geometry.prowMass} castShadow receiveShadow renderOrder={4}>
          <meshPhysicalMaterial
            color={noche ? '#354b50' : '#a7b0ae'}
            transmission={0}
            opacity={facadeOverlayOpacity * 0.74}
            transparent
            depthWrite={false}
            ior={1.5}
            thickness={0.08}
            metalness={0}
            roughness={noche ? 0.3 : 0.32}
            specularIntensity={0.7}
            clearcoat={0.3}
            clearcoatRoughness={0.28}
            envMapIntensity={1.26}
          />
        </mesh>
        {[-1, 1].map((side) => (
          <mesh
            key={`river-prism-edge-fin-${side}`}
            position={[
              side * (prowSkinWidth / 2 + 0.16),
              mmToMeters(prow.baseElevationMm) + mmToMeters(prow.sizeMm.height) / 2,
              0,
            ]}
            castShadow
          >
            <boxGeometry args={[0.42, mmToMeters(prow.sizeMm.height), 0.72]} />
            <meshStandardMaterial
              color={noche ? '#6f8c98' : '#d5dddd'}
              metalness={0.78}
              roughness={0.24}
            />
          </mesh>
        ))}
        <mesh geometry={geometry.prowPlinth} scale={[1.08, 1, 1.08]} receiveShadow>
          <meshStandardMaterial
            color={noche ? '#30464f' : '#6d7c7d'}
            metalness={0.18}
            roughness={0.66}
          />
        </mesh>
      </group>

      <CurtainWallDepth
        shape={shapes.cityShape}
        position={cityPosition}
        rotationY={city.rotationRad}
        baseElevationMm={city.baseElevationMm}
        heightMm={city.sizeMm.height - CITY_CROWN_HEIGHT_MM}
        night={noche}
        detail={detail}
        skin="city"
        surfaceOpacity={shellOpacity}
        topShiftXMm={city.taperMm.x}
        topShiftZMm={city.taperMm.y}
      />
      <CurtainWallDepth
        shape={shapes.prowShape}
        position={prowPosition}
        rotationY={prowRotation}
        baseElevationMm={prow.baseElevationMm}
        heightMm={prow.sizeMm.height - PROW_CROWN_HEIGHT_MM}
        night={noche}
        detail={detail}
        skin="river"
        surfaceOpacity={shellOpacity}
        topShiftXMm={prow.taperMm.x}
        topShiftZMm={prow.taperMm.y}
      />

      <GardenFacade modules={EXTERIOR_DEMO_SPEC.garden.modules} night={noche} />
      <YpfFacadeSign night={noche} />
      <ArchitecturalBase night={noche} baseElevation={mmToMeters(city.baseElevationMm)} />

      <mesh
        geometry={geometry.cityCrown}
        position={[
          cityPosition[0] + mmToMeters(city.taperMm.x),
          top - mmToMeters(CITY_CROWN_HEIGHT_MM),
          cityPosition[2] + mmToMeters(city.taperMm.y),
        ]}
        rotation={[0, city.rotationRad, 0]}
        castShadow
      >
        <meshPhysicalMaterial
          color={noche ? '#33464a' : '#718082'}
          metalness={0}
          roughness={noche ? 0.36 : 0.34}
          clearcoat={0.26}
          clearcoatRoughness={0.3}
          envMapIntensity={1.18}
        />
      </mesh>
      <mesh
        geometry={geometry.prowCrown}
        position={[
          prowPosition[0] + mmToMeters(prow.taperMm.x),
          top - mmToMeters(PROW_CROWN_HEIGHT_MM),
          prowPosition[2] + mmToMeters(prow.taperMm.y),
        ]}
        rotation={[0, prowRotation, 0]}
        castShadow
      >
        <meshPhysicalMaterial
          color={noche ? '#596b70' : '#a7afad'}
          metalness={0.52}
          roughness={noche ? 0.34 : 0.3}
          clearcoat={0.2}
          clearcoatRoughness={0.32}
          envMapIntensity={1.3}
        />
      </mesh>
    </group>
  )
}

interface TowerAssetBoundaryProps {
  children: ReactNode
  fallback: ReactNode
  resetKey: string
}

interface TowerAssetBoundaryState {
  failed: boolean
}

class TowerAssetBoundary extends Component<TowerAssetBoundaryProps, TowerAssetBoundaryState> {
  state: TowerAssetBoundaryState = { failed: false }

  static getDerivedStateFromError(): TowerAssetBoundaryState {
    return { failed: true }
  }

  componentDidUpdate(previousProps: TowerAssetBoundaryProps) {
    if (previousProps.resetKey !== this.props.resetKey && this.state.failed) {
      this.setState({ failed: false })
    }
  }

  render() {
    return this.state.failed ? this.props.fallback : this.props.children
  }
}

interface ExperimentalMaterialDefaults {
  color: string
  emissive: string
  emissiveIntensity: number
  opacity: number
  transparent: boolean
  depthWrite: boolean
  metalness: number
  roughness: number
  envMapIntensity: number
  clearcoat: number
  clearcoatRoughness: number
}

const experimentalMaterialDefaults = new WeakMap<
  THREE.MeshStandardMaterial,
  ExperimentalMaterialDefaults
>()

function cloneExperimentalTower(source: THREE.Group) {
  const clone = source.clone(true)

  clone.traverse((object) => {
    if (!(object instanceof THREE.Mesh)) return

    const sourceMaterials = Array.isArray(object.material) ? object.material : [object.material]
    const materials = sourceMaterials.map((material) => material.clone())
    object.material = Array.isArray(object.material) ? materials : materials[0]
    object.castShadow = true
    object.receiveShadow = true

    for (const material of materials) {
      if (!(material instanceof THREE.MeshStandardMaterial)) continue
      experimentalMaterialDefaults.set(material, {
        color: material.color.getHexString(),
        emissive: material.emissive.getHexString(),
        emissiveIntensity: material.emissiveIntensity,
        opacity: material.opacity,
        transparent: material.transparent,
        depthWrite: material.depthWrite,
        metalness: material.metalness,
        roughness: material.roughness,
        envMapIntensity: material.envMapIntensity,
        clearcoat: material instanceof THREE.MeshPhysicalMaterial ? material.clearcoat : 0,
        clearcoatRoughness:
          material instanceof THREE.MeshPhysicalMaterial ? material.clearcoatRoughness : 0,
      })
    }
  })

  return clone
}

function installControl3FacadeProjection(material: THREE.MeshStandardMaterial, night: boolean) {
  material.customProgramCacheKey = () => `vmc-control3-facade-projection-v1:${night ? 'night' : 'day'}`
  material.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        `#include <common>
varying vec3 vVmcControl3WorldPosition;
varying vec3 vVmcControl3WorldNormal;`,
      )
      .replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>
vVmcControl3WorldPosition = (modelMatrix * vec4(transformed, 1.0)).xyz;
vVmcControl3WorldNormal = normalize(mat3(modelMatrix) * normal);`,
      )

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
varying vec3 vVmcControl3WorldPosition;
varying vec3 vVmcControl3WorldNormal;`,
      )
      .replace(
        '#include <color_fragment>',
        `#include <color_fragment>
float vmcControl3Horizontal = abs(vVmcControl3WorldNormal.x) > abs(vVmcControl3WorldNormal.z)
  ? vVmcControl3WorldPosition.z
  : vVmcControl3WorldPosition.x;
float vmcControl3U = fract(vmcControl3Horizontal / 1.62);
float vmcControl3V = fract((vVmcControl3WorldPosition.y + 60.0) / 3.96);
float vmcControl3EdgeU = min(vmcControl3U, 1.0 - vmcControl3U);
float vmcControl3EdgeV = min(vmcControl3V, 1.0 - vmcControl3V);
float vmcControl3Grid = 1.0 - smoothstep(0.014, 0.048, min(vmcControl3EdgeU, vmcControl3EdgeV));
float vmcControl3Floor = floor((vVmcControl3WorldPosition.y + 60.0) / 3.96);
float vmcControl3Bay = floor(vmcControl3Horizontal / 1.62);
float vmcControl3Random = fract(sin(vmcControl3Floor * 12.9898 + vmcControl3Bay * 78.233) * 43758.5453);
diffuseColor.rgb *= mix(0.91, 1.055, vmcControl3Random);
diffuseColor.rgb = mix(diffuseColor.rgb, vec3(${night ? '0.14, 0.20, 0.23' : '0.20, 0.28, 0.31'}), vmcControl3Grid * 0.46);
${
  night
    ? `float vmcControl3Lit = step(0.87, vmcControl3Random) * (1.0 - vmcControl3Grid);
diffuseColor.rgb += vec3(0.32, 0.19, 0.08) * vmcControl3Lit;`
    : ''
}`,
      )
  }
}

function updateExperimentalTowerMaterials(
  scene: THREE.Group,
  night: boolean,
  revealFloor16: boolean,
  variant: Exclude<TowerExteriorVariant, 'procedural-demo'>,
) {
  scene.traverse((object) => {
    if (!(object instanceof THREE.Mesh)) return

    if (variant === 'gcba-control3-local-review') {
      object.visible = !(
        object.name.includes('_CITY_GRID_') ||
        object.name.includes('_RIVER_BANDS_') ||
        object.name.includes('_CITY_UPPER_CONTINUITY_RETURN_')
      )
    }

    const surface = object.userData.vmc_surface as string | undefined
    const materials = Array.isArray(object.material) ? object.material : [object.material]

    for (const material of materials) {
      if (!(material instanceof THREE.MeshStandardMaterial)) continue
      const defaults = experimentalMaterialDefaults.get(material)
      if (!defaults) continue

      material.color.set(`#${defaults.color}`)
      material.emissive.set(`#${defaults.emissive}`)
      material.emissiveIntensity = defaults.emissiveIntensity
      material.opacity = defaults.opacity
      material.transparent = defaults.transparent
      material.depthWrite = defaults.depthWrite
      material.metalness = defaults.metalness
      material.roughness = defaults.roughness
      material.envMapIntensity = defaults.envMapIntensity
      if (material instanceof THREE.MeshPhysicalMaterial) {
        material.clearcoat = defaults.clearcoat
        material.clearcoatRoughness = defaults.clearcoatRoughness
      }

      if (variant === 'gcba-control3-local-review') {
        const isCurtainWall = material.name.includes('CURTAIN_WALL')
        const isCityCurtainWall = material.name.includes('CITY_CURTAIN_WALL')
        const isMetalGrid =
          material.name.includes('STAINLESS_GRID') || material.name.includes('ALUMINUM_BANDS')
        const isBridge = material.name.includes('CENTRAL_BRIDGE')
        const isGarden = material.name.includes('GARDEN_')

        if (isCurtainWall) {
          material.color.set(
            night ? '#06131b' : isCityCurtainWall ? '#0a2631' : '#082d3e',
          )
          material.emissive.set(night ? '#071d2a' : '#000000')
          material.emissiveIntensity = night ? 0.34 : 0
          material.metalness = 0
          material.roughness = isCityCurtainWall ? 0.19 : 0.12
          material.envMapIntensity = night ? 1.22 : 1.48
          if (material instanceof THREE.MeshPhysicalMaterial) {
            material.clearcoat = isCityCurtainWall ? 0.42 : 0.62
            material.clearcoatRoughness = isCityCurtainWall ? 0.09 : 0.055
          }
          installControl3FacadeProjection(material, night)
        } else if (isMetalGrid) {
          material.color.set(night ? '#263a43' : '#3b5058')
          material.metalness = 0.62
          material.roughness = material.name.includes('ALUMINUM') ? 0.38 : 0.36
          material.envMapIntensity = night ? 0.62 : 0.72
        } else if (isBridge) {
          material.color.set(night ? '#101c22' : '#293941')
          material.envMapIntensity = 0.8
        } else if (isGarden) {
          material.envMapIntensity = 0.42
          if (night && material.name.includes('FOLIAGE')) material.color.multiplyScalar(0.66)
        } else {
          material.envMapIntensity = 0.8
        }
      }

      if (night && material.name.includes('GLASS')) {
        material.color.multiplyScalar(0.46)
      }
      if (night && material.name.includes('CORE')) {
        material.color.multiplyScalar(0.58)
      }
      if (night && material.name.includes('INTERIOR_LIGHT')) {
        material.color.set('#ffe0aa')
        material.emissive.set('#ffc36a')
        material.emissiveIntensity = Math.max(2, defaults.emissiveIntensity)
      }

      if (revealFloor16 && (surface === 'facade' || surface === 'core')) {
        const revealOpacity = surface === 'core' ? 0.1 : 0.18
        material.opacity = Math.min(defaults.opacity, revealOpacity)
        material.transparent = true
        material.depthWrite = false
      }

      if (
        revealFloor16 &&
        variant === 'gcba-control3-local-review' &&
        (surface === 'control3-exact-gcba-envelope-with-local-real-face-opening' ||
          surface === 'control3-central-continuity-inside-union')
      ) {
        const revealOpacity = surface.includes('central-continuity') ? 0.1 : 0.18
        material.opacity = Math.min(defaults.opacity, revealOpacity)
        material.transparent = true
        material.depthWrite = false
      }

      material.needsUpdate = true
    }
  })
}

function ExperimentalTowerExterior({
  centerX,
  centerZ,
  noche,
  detail = 'near',
  variant,
}: TowerExteriorProps & {
  variant: Exclude<TowerExteriorVariant, 'procedural-demo'>
}) {
  const stage = useExperienceStore((state) => state.stage)
  const asset =
    variant === 'gcba-control3-local-review'
      ? resolveControl3TowerAsset(detail)
      : resolveGoldenTowerAsset(detail)
  const { scene } = useGLTF(asset.url, false, true)
  const experimentalScene = useMemo(() => cloneExperimentalTower(scene), [scene])

  useLayoutEffect(() => {
    updateExperimentalTowerMaterials(experimentalScene, noche, stage === 'floor16', variant)
  }, [experimentalScene, noche, stage, variant])

  useEffect(
    () => () => {
      experimentalScene.traverse((object) => {
        if (!(object instanceof THREE.Mesh)) return
        const materials = Array.isArray(object.material) ? object.material : [object.material]
        materials.forEach((material) => material.dispose())
      })
    },
    [experimentalScene],
  )

  return (
    <group
      position={[centerX, variant === 'gcba-control3-local-review' ? -60 : 0, centerZ]}
      rotation={[0, EXTERIOR_DEMO_SPEC.rotationRad, 0]}
      name={EXTERIOR_DEMO_SPEC.id}
      userData={{
        assetId: asset.id,
        assetState: asset.state,
        classification: 'EXPERIMENTAL / DEMO / NO VERIFICADO',
        floor16DatumM: 0,
        fallback: 'procedural-demo',
      }}
    >
      <primitive object={experimentalScene} />
      {variant === 'gcba-control3-local-review' ? (
        <group position={[0, 60, 0]}>
          <YpfFacadeSign night={noche} />
        </group>
      ) : null}
    </group>
  )
}

export function TowerExterior(props: TowerExteriorProps) {
  const detail = props.detail ?? 'near'
  const search = typeof window === 'undefined' ? '' : window.location.search
  const variant = resolveTowerExteriorVariant(search)

  if (variant === 'procedural-demo') {
    return <ProceduralTowerExterior {...props} detail={detail} />
  }

  const fallback = <ProceduralTowerExterior {...props} detail={detail} />
  const asset =
    variant === 'gcba-control3-local-review'
      ? resolveControl3TowerAsset(detail)
      : resolveGoldenTowerAsset(detail)

  return (
    <TowerAssetBoundary fallback={fallback} resetKey={asset.url}>
      <Suspense fallback={fallback}>
        <ExperimentalTowerExterior {...props} detail={detail} variant={variant} />
      </Suspense>
    </TowerAssetBoundary>
  )
}
