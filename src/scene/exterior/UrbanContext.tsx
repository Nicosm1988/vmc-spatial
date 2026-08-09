import { useFrame, useThree } from '@react-three/fiber'
import { useTexture } from '@react-three/drei'
import { useEffect, useLayoutEffect, useMemo, useRef } from 'react'
import * as THREE from 'three'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import {
  EXTERIOR_DEMO_SPEC,
  type ExteriorDetail,
  type ExteriorSiteElementSpec,
} from '../../domain/exteriorSpec'
import { mmToMeters } from '../../domain/units'
import { AssetRegistry, publicAssetUrl } from '../assets/AssetRegistry'

export interface UrbanContextProps {
  centerX: number
  centerZ: number
  noche: boolean
  detail?: ExteriorDetail
}

type Rgb = readonly [number, number, number]

const RIVER_TREE_SPRITE_URL = publicAssetUrl(AssetRegistry.textures.VMC_RIVER_TREE_A_V1.path)

const ATMOSPHERE = {
  day: {
    zenith: [49, 96, 139],
    horizon: [180, 201, 208],
    low: [126, 148, 156],
  },
  dusk: {
    zenith: [27, 40, 69],
    horizon: [202, 108, 64],
    low: [70, 54, 57],
  },
  night: {
    zenith: [3, 10, 22],
    horizon: [15, 36, 55],
    low: [7, 20, 31],
  },
} as const

function smoothstep(edge0: number, edge1: number, value: number) {
  const progress = THREE.MathUtils.clamp((value - edge0) / (edge1 - edge0), 0, 1)
  return progress * progress * (3 - 2 * progress)
}

function lerpRgb(left: Rgb, right: Rgb, amount: number): Rgb {
  return [
    THREE.MathUtils.lerp(left[0], right[0], amount),
    THREE.MathUtils.lerp(left[1], right[1], amount),
    THREE.MathUtils.lerp(left[2], right[2], amount),
  ]
}

function stagedRgb(channel: 'zenith' | 'horizon' | 'low', phase: number) {
  const duskMix = smoothstep(0, 0.62, phase)
  const nightMix = smoothstep(0.55, 1, phase)
  return lerpRgb(
    lerpRgb(ATMOSPHERE.day[channel], ATMOSPHERE.dusk[channel], duskMix),
    ATMOSPHERE.night[channel],
    nightMix,
  )
}

function setAtmosphereColor(color: THREE.Color, phase: number) {
  const zenith = stagedRgb('zenith', phase)
  const horizon = stagedRgb('horizon', phase)
  const sky = lerpRgb(zenith, horizon, 0.22)
  color.setRGB(sky[0] / 255, sky[1] / 255, sky[2] / 255, THREE.SRGBColorSpace)
}

function requireSiteElement(kind: ExteriorSiteElementSpec['kind']) {
  const element = EXTERIOR_DEMO_SPEC.site.elements.find((candidate) => candidate.kind === kind)
  if (!element) throw new Error(`The exterior demo spec requires a ${kind} site element`)
  return element
}

function seededRandom(seed: number) {
  let state = seed >>> 0
  return () => {
    state += 0x6d2b79f5
    let value = state
    value = Math.imul(value ^ (value >>> 15), value | 1)
    value ^= value + Math.imul(value ^ (value >>> 7), value | 61)
    return ((value ^ (value >>> 14)) >>> 0) / 4_294_967_296
  }
}

function makePlazaTexture() {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 512
  const context = canvas.getContext('2d')
  if (!context) return null

  context.fillStyle = '#8b918f'
  context.fillRect(0, 0, canvas.width, canvas.height)
  const random = seededRandom(0x504c415a)
  for (let index = 0; index < 2_600; index += 1) {
    const value = 118 + Math.round(random() * 24)
    context.fillStyle = `rgba(${value}, ${value + 2}, ${value + 1}, 0.12)`
    context.fillRect(random() * 512, random() * 512, 1.25, 1.25)
  }

  context.strokeStyle = 'rgba(55, 63, 64, 0.2)'
  context.lineWidth = 1
  for (let x = 0; x <= 512; x += 72) {
    context.beginPath()
    context.moveTo(x, 0)
    context.lineTo(x, 512)
    context.stroke()
  }
  for (let y = 0; y <= 512; y += 56) {
    context.beginPath()
    context.moveTo(0, y)
    context.lineTo(512, y)
    context.stroke()
  }

  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.wrapS = THREE.RepeatWrapping
  texture.wrapT = THREE.RepeatWrapping
  texture.repeat.set(3.2, 2.4)
  texture.anisotropy = 8
  return texture
}

function makeWaterTexture() {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 512
  const context = canvas.getContext('2d')
  if (!context) return null

  // Keep the repeated tile tonally continuous. A vertical gradient produces
  // visible horizontal bands once the texture repeats toward the horizon.
  context.fillStyle = '#416f7e'
  context.fillRect(0, 0, canvas.width, canvas.height)

  const random = seededRandom(0x52495645)
  for (let line = 0; line < 92; line += 1) {
    const y = random() * canvas.height
    const length = 18 + random() * 96
    const x = random() * (canvas.width - length)
    const alpha = 0.025 + random() * 0.08
    context.strokeStyle = `rgba(219, 235, 238, ${alpha})`
    context.lineWidth = 0.6 + random() * 1.2
    context.beginPath()
    context.moveTo(x, y)
    context.bezierCurveTo(
      x + length * 0.33,
      y - 2 + random() * 4,
      x + length * 0.66,
      y + 2 - random() * 4,
      x + length,
      y,
    )
    context.stroke()
  }

  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.wrapS = THREE.RepeatWrapping
  texture.wrapT = THREE.RepeatWrapping
  texture.repeat.set(7, 12)
  texture.anisotropy = 8
  return texture
}

function makeRoundedPlazaShape(width: number, depth: number, radius: number) {
  const halfWidth = width / 2
  const halfDepth = depth / 2
  const shape = new THREE.Shape()
  shape.moveTo(-halfWidth + radius, -halfDepth)
  shape.lineTo(halfWidth - radius, -halfDepth)
  shape.quadraticCurveTo(halfWidth, -halfDepth, halfWidth, -halfDepth + radius)
  shape.lineTo(halfWidth, halfDepth - radius)
  shape.quadraticCurveTo(halfWidth, halfDepth, halfWidth - radius, halfDepth)
  shape.lineTo(-halfWidth + radius, halfDepth)
  shape.quadraticCurveTo(-halfWidth, halfDepth, -halfWidth, halfDepth - radius)
  shape.lineTo(-halfWidth, -halfDepth + radius)
  shape.quadraticCurveTo(-halfWidth, -halfDepth, -halfWidth + radius, -halfDepth)
  return shape
}

const SITE_TREES = [
  [-74, -68, 7.2, 3.6],
  [-50, -78, 6.4, 3.2],
  [-24, -73, 7.8, 3.8],
  [26, -75, 6.8, 3.3],
  [54, -66, 8.2, 4.1],
  [75, -48, 7.4, 3.6],
  [78, -18, 6.2, 3.1],
  [76, 36, 7.8, 3.8],
  [58, 66, 6.9, 3.5],
  [28, 75, 8.1, 4],
  [-18, 76, 6.5, 3.2],
  [-52, 69, 7.6, 3.7],
  [-76, 46, 6.8, 3.4],
  [-80, 12, 7.5, 3.6],
] as const

function makeCrossedTreeGeometry() {
  const front = new THREE.PlaneGeometry(1, 1)
  front.translate(0, 0.5, 0)
  const side = front.clone()
  side.rotateY(Math.PI / 2)
  const geometry = mergeGeometries([front, side], false)
  front.dispose()
  side.dispose()
  if (!geometry) throw new Error('Unable to create crossed vegetation billboard geometry')
  geometry.computeBoundingBox()
  geometry.computeBoundingSphere()
  return geometry
}

const GREEN_PATCHES = [
  [-47, 28, 35, 17, -0.22],
  [43, 34, 29, 14, 0.18],
  [51, -39, 24, 12, -0.36],
  [-33, -45, 27, 13, 0.26],
] as const

const SITE_LIGHTS = [
  [89, -90],
  [89, -62],
  [89, -34],
  [89, -6],
  [89, 22],
  [89, 50],
  [89, 78],
  [-62, -54],
  [-62, -18],
  [-62, 18],
  [-62, 54],
] as const

function SiteLandscape({
  centerX,
  centerZ,
  elevation,
  night,
  detail,
  treeTexture,
}: {
  centerX: number
  centerZ: number
  elevation: number
  night: boolean
  detail: ExteriorDetail
  treeTexture: THREE.Texture
}) {
  const canopies = useRef<THREE.InstancedMesh>(null)
  const lightPosts = useRef<THREE.InstancedMesh>(null)
  const lightHeads = useRef<THREE.InstancedMesh>(null)
  const canopyGeometry = useMemo(() => makeCrossedTreeGeometry(), [])

  useEffect(() => () => canopyGeometry.dispose(), [canopyGeometry])

  useLayoutEffect(() => {
    const matrix = new THREE.Matrix4()
    const quaternion = new THREE.Quaternion()
    SITE_TREES.forEach(([offsetX, offsetZ, height, radius], index) => {
      const treeHeight = height + radius * 1.1
      matrix.compose(
        new THREE.Vector3(centerX + offsetX, elevation, centerZ + offsetZ),
        new THREE.Quaternion().setFromEuler(new THREE.Euler(0, index * 0.47, 0)),
        new THREE.Vector3(treeHeight * 0.76, treeHeight, treeHeight * 0.76),
      )
      canopies.current?.setMatrixAt(index, matrix)
      const palette = night
        ? ['#33483c', '#293d32', '#3b5042']
        : ['#53624b', '#485a43', '#5e684f']
      canopies.current?.setColorAt(index, new THREE.Color(palette[index % palette.length]))
    })
    if (canopies.current) {
      canopies.current.instanceMatrix.needsUpdate = true
      if (canopies.current.instanceColor) canopies.current.instanceColor.needsUpdate = true
      canopies.current.computeBoundingSphere()
    }

    SITE_LIGHTS.forEach(([offsetX, offsetZ], index) => {
      matrix.compose(
        new THREE.Vector3(centerX + offsetX, elevation + 2.8, centerZ + offsetZ),
        quaternion,
        new THREE.Vector3(0.09, 5.6, 0.09),
      )
      lightPosts.current?.setMatrixAt(index, matrix)
      matrix.compose(
        new THREE.Vector3(centerX + offsetX, elevation + 5.7, centerZ + offsetZ),
        quaternion,
        new THREE.Vector3(0.28, 0.16, 0.65),
      )
      lightHeads.current?.setMatrixAt(index, matrix)
    })
    if (lightPosts.current) {
      lightPosts.current.instanceMatrix.needsUpdate = true
      lightPosts.current.computeBoundingSphere()
    }
    if (lightHeads.current) {
      lightHeads.current.instanceMatrix.needsUpdate = true
      lightHeads.current.computeBoundingSphere()
    }
  }, [centerX, centerZ, elevation, night])

  return (
    <group name="site-landscape-scale-cues">
      <instancedMesh
        ref={canopies}
        args={[undefined, undefined, SITE_TREES.length]}
        castShadow={detail === 'near'}
      >
        <primitive attach="geometry" object={canopyGeometry} />
        <meshStandardMaterial
          map={treeTexture}
          alphaTest={0.34}
          side={THREE.DoubleSide}
          color="#ffffff"
          metalness={0}
          roughness={0.96}
        />
      </instancedMesh>
      <instancedMesh ref={lightPosts} args={[undefined, undefined, SITE_LIGHTS.length]}>
        <cylinderGeometry args={[1, 1, 1, 8]} />
        <meshStandardMaterial color={night ? '#39474d' : '#4f5a5d'} metalness={0.7} roughness={0.32} />
      </instancedMesh>
      <instancedMesh ref={lightHeads} args={[undefined, undefined, SITE_LIGHTS.length]}>
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial
          color={night ? '#ffe1a5' : '#839092'}
          emissive={night ? '#ffb04c' : '#000000'}
          emissiveIntensity={night ? 2.4 : 0}
          toneMapped={!night}
          metalness={0.12}
          roughness={0.38}
        />
      </instancedMesh>
    </group>
  )
}

const DISTANT_CANOPY_COUNT = 104

function DistantVegetationBelt({
  centerX,
  centerZ,
  elevation,
  night,
  detail,
  treeTexture,
}: {
  centerX: number
  centerZ: number
  elevation: number
  night: boolean
  detail: ExteriorDetail
  treeTexture: THREE.Texture
}) {
  const canopies = useRef<THREE.InstancedMesh>(null)
  const visibleCount = detail === 'far' ? 52 : DISTANT_CANOPY_COUNT
  const geometry = useMemo(() => makeCrossedTreeGeometry(), [])
  const instances = useMemo(() => {
    const random = seededRandom(0x464f5245)
    return Array.from({ length: DISTANT_CANOPY_COUNT }, () => ({
      x: 930 + random() * 185,
      z: -520 + random() * 1_040,
      radius: 5.5 + random() * 7.5,
      yaw: random() * Math.PI * 2,
      stretch: 0.66 + random() * 0.28,
    }))
  }, [])

  useEffect(() => () => geometry.dispose(), [geometry])

  useLayoutEffect(() => {
    if (!canopies.current) return
    const matrix = new THREE.Matrix4()
    const palette = night
      ? ['#2d4135', '#25392e', '#35493b']
      : ['#4c5d47', '#58664e', '#455941', '#606c53']
    instances.slice(0, visibleCount).forEach((instance, index) => {
      const treeHeight = instance.radius * (1.45 + instance.stretch * 0.38)
      matrix.compose(
        new THREE.Vector3(
          centerX + instance.x,
          elevation,
          centerZ + instance.z,
        ),
        new THREE.Quaternion().setFromEuler(new THREE.Euler(0, instance.yaw, 0)),
        new THREE.Vector3(
          treeHeight * (0.64 + (index % 5) * 0.025),
          treeHeight,
          treeHeight * (0.64 + (index % 5) * 0.025),
        ),
      )
      canopies.current?.setMatrixAt(index, matrix)
      canopies.current?.setColorAt(index, new THREE.Color(palette[index % palette.length]))
    })
    canopies.current.instanceMatrix.needsUpdate = true
    if (canopies.current.instanceColor) canopies.current.instanceColor.needsUpdate = true
    canopies.current.computeBoundingSphere()
  }, [centerX, centerZ, elevation, instances, night, visibleCount])

  return (
    <instancedMesh
      ref={canopies}
      args={[undefined, undefined, visibleCount]}
      name="distant-ecological-reserve-vegetation"
      frustumCulled={false}
    >
      <primitive attach="geometry" object={geometry} />
      <meshStandardMaterial
        map={treeTexture}
        alphaTest={0.38}
        side={THREE.DoubleSide}
        color="#ffffff"
        metalness={0}
        roughness={1}
      />
    </instancedMesh>
  )
}

const PROMENADE_POSTS = 33

function PromenadeRail({
  centerX,
  centerZ,
  elevation,
  night,
}: {
  centerX: number
  centerZ: number
  elevation: number
  night: boolean
}) {
  const posts = useRef<THREE.InstancedMesh>(null)

  useLayoutEffect(() => {
    if (!posts.current) return
    const matrix = new THREE.Matrix4()
    const quaternion = new THREE.Quaternion()
    for (let index = 0; index < PROMENADE_POSTS; index += 1) {
      const progress = index / (PROMENADE_POSTS - 1)
      matrix.compose(
        new THREE.Vector3(centerX + 104.25, elevation + 0.68, centerZ - 370 + progress * 740),
        quaternion,
        new THREE.Vector3(0.08, 1.36, 0.08),
      )
      posts.current.setMatrixAt(index, matrix)
    }
    posts.current.instanceMatrix.needsUpdate = true
    posts.current.computeBoundingSphere()
  }, [centerX, centerZ, elevation])

  return (
    <group name="river-promenade-guardrail">
      <instancedMesh ref={posts} args={[undefined, undefined, PROMENADE_POSTS]}>
        <cylinderGeometry args={[1, 1, 1, 8]} />
        <meshStandardMaterial
          color={night ? '#76868b' : '#aeb8b7'}
          metalness={0.78}
          roughness={0.27}
        />
      </instancedMesh>
      {[0.52, 1.2].map((height) => (
        <mesh key={height} position={[centerX + 104.25, elevation + height, centerZ]}>
          <boxGeometry args={[0.07, 0.07, 740]} />
          <meshStandardMaterial
            color={night ? '#76868b' : '#aeb8b7'}
            metalness={0.78}
            roughness={0.27}
          />
        </mesh>
      ))}
    </group>
  )
}

function AtmosphericBackdrop({ night }: { night: boolean }) {
  const { scene } = useThree()
  const sceneRef = useRef(scene)
  const initialPhase = night ? 1 : 0
  const phase = useRef(initialPhase)
  const lastPhase = useRef(Number.NaN)
  const color = useMemo(() => new THREE.Color(), [])

  useEffect(() => {
    const targetScene = sceneRef.current
    const previousBackground = targetScene.background
    setAtmosphereColor(color, phase.current)
    targetScene.background = color
    return () => {
      if (targetScene.background === color) targetScene.background = previousBackground
    }
  }, [color])

  useFrame((_, delta) => {
    phase.current = THREE.MathUtils.damp(
      phase.current,
      night ? 1 : 0,
      0.52,
      Math.min(delta, 0.1),
    )
    if (Math.abs(lastPhase.current - phase.current) > 0.002) {
      setAtmosphereColor(color, phase.current)
      lastPhase.current = phase.current
    }
    if (sceneRef.current.background !== color) {
      sceneRef.current.background = color
    }
  })

  return null
}

function RiversideGround({
  centerX,
  centerZ,
  elevation,
  night,
  detail,
}: {
  centerX: number
  centerZ: number
  elevation: number
  night: boolean
  detail: ExteriorDetail
}) {
  const plazaShape = useMemo(() => makeRoundedPlazaShape(132, 96, 7), [])
  const texture = useMemo(() => makePlazaTexture(), [])

  useEffect(() => () => texture?.dispose(), [texture])

  return (
    <group name="continuous-riverside-ground">
      <mesh
        position={[centerX - 60, elevation - 0.045, centerZ]}
        rotation={[-Math.PI / 2, 0, 0]}
        receiveShadow={false}
      >
        <planeGeometry args={[920, 980]} />
        <meshStandardMaterial
          color={night ? '#1d292d' : '#68716e'}
          metalness={0}
          roughness={0.96}
          envMapIntensity={0.16}
        />
      </mesh>

      {GREEN_PATCHES.map(([offsetX, offsetZ, radiusX, radiusZ, yaw], index) => (
        <mesh
          key={`${offsetX}-${offsetZ}`}
          name={index === 0 ? 'landscape-green-patches' : undefined}
          position={[centerX + offsetX, elevation + 0.008, centerZ + offsetZ]}
          rotation={[-Math.PI / 2, 0, yaw]}
          scale={[radiusX, radiusZ, 1]}
          receiveShadow
        >
          <circleGeometry args={[1, detail === 'far' ? 24 : 48]} />
          <meshStandardMaterial
            color={night ? '#1a3027' : '#3f6146'}
            metalness={0}
            roughness={0.98}
          />
        </mesh>
      ))}

      <mesh
        position={[centerX - 3, elevation + 0.026, centerZ - 1]}
        rotation={[-Math.PI / 2, 0, 0]}
        receiveShadow
      >
        <shapeGeometry args={[plazaShape, detail === 'far' ? 8 : 20]} />
        <meshStandardMaterial
          map={texture}
          color={night ? '#424c4e' : '#929997'}
          metalness={0}
          roughness={0.88}
          envMapIntensity={0.28}
        />
      </mesh>

      <mesh
        name="arrival-reflecting-pool"
        position={[centerX - 22, elevation + 0.058, centerZ - 39]}
        rotation={[-Math.PI / 2, 0, -0.22]}
        scale={[25, 8.5, 1]}
      >
        <circleGeometry args={[1, detail === 'far' ? 24 : 48]} />
        <meshPhysicalMaterial
          color={night ? '#102c3b' : '#426d78'}
          metalness={0}
          roughness={0.24}
          clearcoat={0.36}
          clearcoatRoughness={0.2}
        />
      </mesh>
      <mesh
        name="arrival-walk"
        position={[centerX - 50, elevation + 0.072, centerZ - 54]}
        rotation={[0, -0.63, 0]}
      >
        <boxGeometry args={[11, 0.07, 65]} />
        <meshBasicMaterial color={night ? '#4d585b' : '#778280'} toneMapped />
      </mesh>

      <mesh
        name="juana-manso-conceptual-street"
        position={[centerX - 92, elevation + 0.038, centerZ]}
        rotation={[-Math.PI / 2, 0, 0]}
      >
        <planeGeometry args={[25, 760]} />
        <meshStandardMaterial color={night ? '#11191d' : '#303738'} roughness={0.93} />
      </mesh>
      <mesh
        name="macacha-guemes-conceptual-street"
        position={[centerX - 10, elevation + 0.042, centerZ - 103]}
        rotation={[-Math.PI / 2, 0, 0]}
      >
        <planeGeometry args={[360, 23]} />
        <meshStandardMaterial color={night ? '#11191d' : '#303738'} roughness={0.93} />
      </mesh>
      <mesh
        name="river-promenade"
        position={[centerX + 96, elevation + 0.052, centerZ]}
        rotation={[-Math.PI / 2, 0, 0]}
        receiveShadow
      >
        <planeGeometry args={[17, 760]} />
        <meshStandardMaterial
          color={night ? '#465256' : '#9ba3a0'}
          metalness={0}
          roughness={0.82}
        />
      </mesh>
      {[-97, -87].map((offsetX) => (
        <mesh
          key={offsetX}
          position={[centerX + offsetX, elevation + 0.066, centerZ]}
        >
          <boxGeometry args={[0.12, 0.02, 710]} />
          <meshBasicMaterial color={night ? '#a99865' : '#d1c394'} toneMapped />
        </mesh>
      ))}
    </group>
  )
}

function RiverSurface({
  centerX,
  centerZ,
  elevation,
  night,
}: {
  centerX: number
  centerZ: number
  elevation: number
  night: boolean
}) {
  const texture = useMemo(() => makeWaterTexture(), [])

  useEffect(() => () => texture?.dispose(), [texture])

  return (
    <mesh
      name="continuous-river-water"
      position={[centerX + 558, elevation, centerZ + 8]}
      rotation={[-Math.PI / 2, 0, 0]}
      receiveShadow={false}
    >
      <planeGeometry args={[900, 1_500]} />
      <meshPhysicalMaterial
        map={texture}
        color={night ? '#17394c' : '#5d8996'}
        metalness={0}
        roughness={night ? 0.34 : 0.3}
        ior={1.333}
        specularIntensity={0.8}
        clearcoat={0.38}
        clearcoatRoughness={0.26}
        envMapIntensity={0.82}
      />
    </mesh>
  )
}

export function UrbanContext({ centerX, centerZ, noche, detail = 'near' }: UrbanContextProps) {
  const ground = requireSiteElement('ground')
  const water = requireSiteElement('water')
  const treeTextureSource = useTexture(RIVER_TREE_SPRITE_URL)
  const treeTexture = useMemo(() => {
    const texture = treeTextureSource.clone()
    texture.colorSpace = THREE.SRGBColorSpace
    texture.wrapS = THREE.ClampToEdgeWrapping
    texture.wrapT = THREE.ClampToEdgeWrapping
    texture.anisotropy = 8
    texture.minFilter = THREE.LinearMipmapLinearFilter
    texture.magFilter = THREE.LinearFilter
    texture.needsUpdate = true
    return texture
  }, [treeTextureSource])
  const groundElevation = mmToMeters(ground.elevationMm)
  const waterElevation = mmToMeters(water.elevationMm)
  const riverEdgeX = centerX + 105

  useEffect(() => () => treeTexture.dispose(), [treeTexture])

  return (
    <group
      name={EXTERIOR_DEMO_SPEC.site.id}
      userData={{ classification: 'CONCEPTUAL / DEMO / NO VERIFICADO' }}
    >
      <AtmosphericBackdrop night={noche} />
      <RiversideGround
        centerX={centerX}
        centerZ={centerZ}
        elevation={groundElevation}
        night={noche}
        detail={detail}
      />
      <RiverSurface
        centerX={centerX}
        centerZ={centerZ}
        elevation={waterElevation}
        night={noche}
      />
      <SiteLandscape
        centerX={centerX}
        centerZ={centerZ}
        elevation={groundElevation}
        night={noche}
        detail={detail}
        treeTexture={treeTexture}
      />
      <DistantVegetationBelt
        centerX={centerX}
        centerZ={centerZ}
        elevation={groundElevation}
        night={noche}
        detail={detail}
        treeTexture={treeTexture}
      />
      <PromenadeRail
        centerX={centerX}
        centerZ={centerZ}
        elevation={groundElevation}
        night={noche}
      />

      <mesh name="river-edge-curb" position={[riverEdgeX, groundElevation + 0.28, centerZ]}>
        <boxGeometry args={[1.1, 0.56, 760]} />
        <meshStandardMaterial
          color={noche ? '#3d4b51' : '#8d9694'}
          metalness={0.12}
          roughness={0.72}
        />
      </mesh>
    </group>
  )
}

useTexture.preload(RIVER_TREE_SPRITE_URL)
