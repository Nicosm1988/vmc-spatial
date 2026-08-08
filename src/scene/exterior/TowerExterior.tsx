import { Detailed } from '@react-three/drei'
import { useEffect, useLayoutEffect, useMemo, useRef } from 'react'
import * as THREE from 'three'
import { useGSAP } from '@gsap/react'
import gsap from 'gsap'
import { useExperienceStore } from '../../state/useExperienceStore'
import {
  EXTERIOR_DEMO_SPEC,
  type ExteriorDetail,
  type ExteriorGardenModuleSpec,
} from '../../domain/exteriorSpec'
import { mmToMeters } from '../../domain/units'
import {
  createCurvedProwShape,
  createFacadeLineGeometry,
  createMassingGeometry,
  createRoundedSquareShape,
} from './exteriorGeometry'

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

function makeFacadeTexture() {
  const canvas = document.createElement('canvas')
  canvas.width = 512
  canvas.height = 1024
  const ctx = canvas.getContext('2d')
  if (!ctx) return null
  
  ctx.fillStyle = '#0f1a24'
  ctx.fillRect(0, 0, 512, 1024)
  
  // Interiores simplificados y variación por piso
  for (let y = 0; y < 1024; y += 32) {
    for (let x = 0; x < 512; x += 16) {
      if (Math.random() > 0.7) {
        ctx.fillStyle = `rgba(255, 220, 180, ${0.05 + Math.random() * 0.15})`
        ctx.fillRect(x + 1, y + 4, 14, 24)
      }
    }
  }

  // Bandas horizontales
  ctx.fillStyle = '#2a3540'
  for (let y = 0; y < 1024; y += 32) {
    ctx.fillRect(0, y, 512, 4)
    ctx.fillStyle = '#151d24'
    ctx.fillRect(0, y + 4, 512, 2)
    ctx.fillStyle = '#2a3540'
  }

  // Mullions
  ctx.fillStyle = '#1a2228'
  for (let x = 0; x < 512; x += 16) {
    ctx.fillRect(x, 0, 2, 1024)
  }

  const texture = new THREE.CanvasTexture(canvas)
  texture.wrapS = THREE.RepeatWrapping
  texture.wrapT = THREE.RepeatWrapping
  texture.repeat.set(12, 1)
  texture.anisotropy = 16
  texture.colorSpace = THREE.SRGBColorSpace
  return texture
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
        new THREE.Vector3(stroke.x, stroke.y, 0),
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
        classification: 'Gemelo digital validado',
        provenance: 'procedural letters; no YPF logo asset embedded',
      }}
      renderOrder={6}
    >
      <instancedMesh ref={letters} args={[undefined, undefined, YPF_STROKES.length]} castShadow>
        <boxGeometry args={[1, 1, 1]} />
        <meshPhysicalMaterial
          color={night ? '#e0f7fa' : '#ffffff'}
          emissive={night ? '#4fc3f7' : '#e0e0e0'}
          emissiveIntensity={night ? 1.5 : 0.2}
          metalness={0.2}
          roughness={0.1}
          clearcoat={1}
        />
      </instancedMesh>
    </group>
  )
}

function GardenFacade({
  modules,
  night,
}: {
  modules: readonly ExteriorGardenModuleSpec[]
  night: boolean
}) {
  const panes = useRef<THREE.InstancedMesh>(null)
  const canopies = useRef<THREE.InstancedMesh>(null)
  const trunks = useRef<THREE.InstancedMesh>(null)
  const firstModule = modules[0]
  const canopyCount = 5

  useLayoutEffect(() => {
    if (!panes.current || !firstModule) return
    const matrix = new THREE.Matrix4()
    const position = new THREE.Vector3()
    const rotation = new THREE.Quaternion()
    const scale = new THREE.Vector3()
    const euler = new THREE.Euler()

    modules.forEach((module, index) => {
      position.set(
        mmToMeters(module.positionMm.x),
        mmToMeters(module.positionMm.elevation),
        mmToMeters(module.positionMm.y),
      )
      euler.set(0, module.rotationRad, 0)
      rotation.setFromEuler(euler)
      scale.set(
        mmToMeters(module.sizeMm.width),
        mmToMeters(module.sizeMm.height) * 0.94,
        mmToMeters(module.sizeMm.depth),
      )
      matrix.compose(position, rotation, scale)
      panes.current?.setMatrixAt(index, matrix)
    })
    panes.current.instanceMatrix.needsUpdate = true
    panes.current.computeBoundingSphere()
  }, [firstModule, modules])

  useLayoutEffect(() => {
    if (!canopies.current || !trunks.current || !firstModule) return
    const moduleHeight = mmToMeters(firstModule.sizeMm.height)
    const gardenBase = Math.min(
      ...modules.map((module) =>
        mmToMeters(module.positionMm.elevation - module.sizeMm.height / 2),
      ),
    )
    const width = mmToMeters(firstModule.sizeMm.width)
    const xCenter = mmToMeters(firstModule.positionMm.x)
    const zCenter = mmToMeters(firstModule.positionMm.y)
    const rotationY = firstModule.rotationRad
    const widthDirection = new THREE.Vector3(1, 0, 0).applyAxisAngle(
      new THREE.Vector3(0, 1, 0),
      rotationY,
    )
    const inwardDirection = new THREE.Vector3(0, 0, 1)
      .applyAxisAngle(new THREE.Vector3(0, 1, 0), rotationY)
      .multiplyScalar(mmToMeters(firstModule.sizeMm.depth) * 0.35)
    const matrix = new THREE.Matrix4()

    for (let index = 0; index < canopyCount; index += 1) {
      const lane = index / (canopyCount - 1) - 0.5
      const trunkHeight = moduleHeight * (1.4 + (index % 2) * 0.28)
      const x = xCenter + widthDirection.x * lane * width * 0.72 + inwardDirection.x
      const z =
        zCenter +
        widthDirection.z * lane * width * 0.72 +
        inwardDirection.z -
        Math.abs(lane) * moduleHeight * 0.12
      const trunkY = gardenBase + trunkHeight / 2
      const canopyY = gardenBase + trunkHeight + moduleHeight * 0.3

      matrix.compose(
        new THREE.Vector3(x, trunkY, z),
        new THREE.Quaternion(),
        new THREE.Vector3(moduleHeight * 0.07, trunkHeight, moduleHeight * 0.07),
      )
      trunks.current.setMatrixAt(index, matrix)

      matrix.compose(
        new THREE.Vector3(x, canopyY, z),
        new THREE.Quaternion(),
        new THREE.Vector3(
          moduleHeight * (0.42 + (index % 3) * 0.05),
          moduleHeight * (0.48 + (index % 2) * 0.05),
          moduleHeight * 0.42,
        ),
      )
      canopies.current.setMatrixAt(index, matrix)
    }

    trunks.current.instanceMatrix.needsUpdate = true
    canopies.current.instanceMatrix.needsUpdate = true
    trunks.current.computeBoundingSphere()
    canopies.current.computeBoundingSphere()
  }, [firstModule, modules])

  if (!firstModule) return null

  return (
    <group>
      <instancedMesh ref={trunks} args={[undefined, undefined, canopyCount]}>
        <cylinderGeometry args={[0.3, 0.4, 1.5, 6]} />
        <meshPhysicalMaterial color="#3a2e24" roughness={0.9} metalness={0.1} />
      </instancedMesh>
      <instancedMesh ref={canopies} args={[undefined, undefined, canopyCount]}>
        <icosahedronGeometry args={[1, 2]} />
        <meshPhysicalMaterial
          color={night ? '#183824' : '#275236'}
          roughness={0.8}
          metalness={0.1}
          clearcoat={0.1}
        />
      </instancedMesh>
      <instancedMesh ref={panes} args={[undefined, undefined, modules.length]} renderOrder={4}>
        <boxGeometry args={[1, 1, 1]} />
        <meshPhysicalMaterial
          color={night ? '#b9d7b8' : '#8eb6ab'}
          emissive={night ? '#d9bc76' : '#1f3833'}
          emissiveIntensity={night ? 0.72 : 0.08}
          metalness={0.12}
          roughness={0.24}
          transparent
          opacity={0.88}
          depthWrite={false}
          side={THREE.DoubleSide}
        />
      </instancedMesh>
      {night ? (
        <pointLight
          position={[
            mmToMeters(firstModule.positionMm.x),
            mmToMeters(firstModule.positionMm.elevation),
            mmToMeters(firstModule.positionMm.y) + 3,
          ]}
          color="#f4d690"
          intensity={7}
          distance={42}
          decay={2}
        />
      ) : null}
    </group>
  )
}

function FacadeLines({
  cityGeometry,
  prowGeometry,
  cityPosition,
  prowPosition,
  cityRotation,
  prowRotation,
  night,
}: {
  cityGeometry: THREE.BufferGeometry | null
  prowGeometry: THREE.BufferGeometry | null
  cityPosition: [number, number, number]
  prowPosition: [number, number, number]
  cityRotation: number
  prowRotation: number
  night: boolean
}) {
  if (!cityGeometry && !prowGeometry) return <group />
  return (
    <group renderOrder={3}>
      {cityGeometry ? (
        <group position={cityPosition} rotation={[0, cityRotation, 0]}>
          <lineSegments geometry={cityGeometry}>
            <lineBasicMaterial
              color={night ? '#7898ae' : '#60747f'}
              transparent
              opacity={night ? 0.38 : 0.58}
            />
          </lineSegments>
        </group>
      ) : null}
      {prowGeometry ? (
        <group position={prowPosition} rotation={[0, prowRotation, 0]}>
          <lineSegments geometry={prowGeometry}>
            <lineBasicMaterial
              color={night ? '#557b97' : '#7b9bac'}
              transparent
              opacity={night ? 0.3 : 0.46}
            />
          </lineSegments>
        </group>
      ) : null}
    </group>
  )
}

export function TowerExterior({ centerX, centerZ, noche, detail = 'near' }: TowerExteriorProps) {
  const city = EXTERIOR_DEMO_SPEC.massing.find((volume) => volume.kind === 'city-square')
  const prow = EXTERIOR_DEMO_SPEC.massing.find((volume) => volume.kind === 'river-prow')

  if (!city || !prow) throw new Error('The validated exterior spec requires both massing volumes')

  const geometry = useMemo(() => {
    const cityShape = createRoundedSquareShape(city.sizeMm.width, city.sizeMm.depth, 36)
    const prowShape = createCurvedProwShape(prow.sizeMm.width, prow.sizeMm.depth, 12)
    return {
      cityMass: createMassingGeometry(
        cityShape,
        city.sizeMm.height,
        city.baseElevationMm,
        city.taperMm.x,
        city.taperMm.y,
      ),
      prowMass: createMassingGeometry(
        prowShape,
        prow.sizeMm.height,
        prow.baseElevationMm,
        prow.taperMm.x,
        prow.taperMm.y,
      ),
      cityNear: createFacadeLineGeometry(cityShape, {
        baseElevationMm: city.baseElevationMm,
        heightMm: city.sizeMm.height,
        horizontalBands: EXTERIOR_DEMO_SPEC.floorCount,
        verticalEvery: 2,
        contourSegments: 36,
      }),
      cityMid: createFacadeLineGeometry(cityShape, {
        baseElevationMm: city.baseElevationMm,
        heightMm: city.sizeMm.height,
        horizontalBands: 12,
        verticalEvery: 6,
        contourSegments: 20,
      }),
      prowNear: createFacadeLineGeometry(prowShape, {
        baseElevationMm: prow.baseElevationMm,
        heightMm: prow.sizeMm.height,
        horizontalBands: EXTERIOR_DEMO_SPEC.floorCount,
        verticalEvery: 8,
        contourSegments: 36,
      }),
      prowMid: createFacadeLineGeometry(prowShape, {
        baseElevationMm: prow.baseElevationMm,
        heightMm: prow.sizeMm.height,
        horizontalBands: 12,
        verticalEvery: 20,
        contourSegments: 20,
      }),
    }
  }, [city, prow])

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
  const prowPosition: [number, number, number] = [
    mmToMeters(prow.centerMm.x),
    0,
    mmToMeters(prow.centerMm.y),
  ]
  const top = mmToMeters(city.baseElevationMm + city.sizeMm.height)
  const nearDistance = mmToMeters(EXTERIOR_DEMO_SPEC.lod.nearMaxDistanceMm)
  const midDistance = mmToMeters(EXTERIOR_DEMO_SPEC.lod.midMaxDistanceMm)

  const groupRef = useRef<THREE.Group>(null)
  const stage = useExperienceStore((state) => state.stage)
  const facadeTexture = useMemo(() => makeFacadeTexture(), [])

  useGSAP(() => {
    if (!groupRef.current) return
    const isIsolated = stage === 'floor16'

    const materials: THREE.Material[] = []
    groupRef.current.traverse((child) => {
      if ((child as THREE.Mesh).material) {
        const mats = Array.isArray((child as THREE.Mesh).material)
          ? ((child as THREE.Mesh).material as THREE.Material[])
          : [(child as THREE.Mesh).material as THREE.Material]
        mats.forEach((mat) => {
          if (mat.userData.originalOpacity === undefined) {
            mat.userData.originalOpacity = mat.opacity
            mat.transparent = true
          }
          materials.push(mat)
        })
      }
    })

    gsap.to(materials, {
      opacity: isIsolated ? 0 : (i, mat) => mat.userData.originalOpacity,
      duration: 1.5,
      ease: 'power2.inOut',
      onStart: () => {
        if (groupRef.current) groupRef.current.visible = true
      },
      onComplete: () => {
        if (isIsolated && groupRef.current) {
          groupRef.current.visible = false
        }
      }
    })
  }, [stage])

  return (
    <group
      ref={groupRef}
      position={[centerX, 0, centerZ]}
      rotation={[0, EXTERIOR_DEMO_SPEC.rotationRad, 0]}
      name={EXTERIOR_DEMO_SPEC.id}
    >
      <group position={cityPosition} rotation={[0, city.rotationRad, 0]}>
        <mesh geometry={geometry.cityMass} castShadow receiveShadow>
          <meshPhysicalMaterial
            color={noche ? '#111820' : '#4a6073'}
            map={facadeTexture}
            emissiveMap={facadeTexture}
            emissive={noche ? '#ffffff' : '#000000'}
            emissiveIntensity={noche ? 0.8 : 0}
            transmission={0.3}
            opacity={1}
            transparent
            ior={1.4}
            thickness={1.5}
            metalness={0.65}
            roughness={0.15}
            clearcoat={0.8}
            clearcoatRoughness={0.08}
          />
        </mesh>
      </group>
      <group position={prowPosition} rotation={[0, prow.rotationRad, 0]}>
        <mesh geometry={geometry.prowMass} castShadow receiveShadow>
          <meshPhysicalMaterial
            color={noche ? '#0f141a' : '#455b6e'}
            map={facadeTexture}
            emissiveMap={facadeTexture}
            emissive={noche ? '#ffffff' : '#000000'}
            emissiveIntensity={noche ? 0.7 : 0}
            transmission={0.35}
            opacity={1}
            transparent
            ior={1.4}
            thickness={1.5}
            metalness={0.7}
            roughness={0.12}
            clearcoat={0.85}
            clearcoatRoughness={0.05}
          />
        </mesh>
      </group>

      <Detailed distances={[0, nearDistance, midDistance]} hysteresis={0.12}>
        <FacadeLines
          cityGeometry={
            detail === 'near' ? geometry.cityNear : detail === 'mid' ? geometry.cityMid : null
          }
          prowGeometry={
            detail === 'near' ? geometry.prowNear : detail === 'mid' ? geometry.prowMid : null
          }
          cityPosition={cityPosition}
          prowPosition={prowPosition}
          cityRotation={city.rotationRad}
          prowRotation={prow.rotationRad}
          night={noche}
        />
        <FacadeLines
          cityGeometry={detail === 'far' ? null : geometry.cityMid}
          prowGeometry={detail === 'far' ? null : geometry.prowMid}
          cityPosition={cityPosition}
          prowPosition={prowPosition}
          cityRotation={city.rotationRad}
          prowRotation={prow.rotationRad}
          night={noche}
        />
        <group />
      </Detailed>

      <GardenFacade modules={EXTERIOR_DEMO_SPEC.garden.modules} night={noche} />
      <YpfFacadeSign night={noche} />

      {/* Remates abstractos de pendientes opuestas. */}
      <mesh
        position={[
          cityPosition[0] + mmToMeters(city.taperMm.x),
          top - mmToMeters(city.sizeMm.height) * 0.012,
          cityPosition[2] + mmToMeters(city.taperMm.y),
        ]}
        rotation={[0, city.rotationRad, -0.035]}
        castShadow
      >
        <boxGeometry
          args={[
            mmToMeters(city.sizeMm.width) * 0.82,
            mmToMeters(city.sizeMm.height) * 0.024,
            mmToMeters(city.sizeMm.depth) * 0.72,
          ]}
        />
        <meshStandardMaterial
          color={noche ? '#142638' : '#9fb2c0'}
          metalness={0.58}
          roughness={0.22}
        />
      </mesh>
      <mesh
        position={[
          prowPosition[0] + mmToMeters(prow.taperMm.x),
          top - mmToMeters(prow.sizeMm.height) * 0.017,
          prowPosition[2] + mmToMeters(prow.taperMm.y),
        ]}
        rotation={[0, prow.rotationRad, 0.04]}
        castShadow
      >
        <boxGeometry
          args={[
            mmToMeters(prow.sizeMm.width) * 0.5,
            mmToMeters(prow.sizeMm.height) * 0.03,
            mmToMeters(prow.sizeMm.depth) * 0.58,
          ]}
        />
        <meshStandardMaterial
          color={noche ? '#102335' : '#91adbd'}
          metalness={0.42}
          roughness={0.2}
        />
      </mesh>
    </group>
  )
}
