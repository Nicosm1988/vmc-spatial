import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { useFrame, useThree } from '@react-three/fiber'
import { useTexture } from '@react-three/drei'
import * as THREE from 'three'
import { mmToMeters } from '../../domain/units'
import type { InsightKey, Point, VmcDocument } from '../../types'
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js'
import {
  buildPerformanceInteriorLayout,
  resolveSlidingDoorLeafPosition,
  type PerformanceInstance,
} from './performanceInteriorLayout'
import * as PBR from './pbrMaterials'
import {
  createProceduralFurnitureGeometries,
  deriveFurniturePlacements,
  disposeProceduralFurnitureGeometries,
} from './proceduralFurniture'
import { createOpenBenchFrameGeometry } from './interiorGeometry'
import { AssetRegistry, publicAssetUrl } from '../assets/AssetRegistry'
import {
  adaptMonitorAssetPlacements,
  hasExpectedMonitorAssetBounds,
  resolveMonitorAssetDefinition,
  type MonitorAssetDefinition,
  type MonitorAssetBounds,
  type MonitorAssetPartKey,
} from './monitorAsset'
import {
  adaptChairAssetPlacements,
  adaptChairI3AssetPlacements,
  resolveChairAssetVariant,
  resolveChairI3AssetDefinition,
  type ChairI3AssetDefinition,
} from './chairAsset'
import type { LocalReviewChairParts } from './chairAssetLocalReview'
import type { ChairI3AssetParts } from './chairAssetLoader'
import { adaptPlantAssetPlacements } from './plantAsset'
import {
  disposeApprovedPlantParts,
  loadApprovedPlantParts,
  type ApprovedPlantParts,
} from './approvedPlantAsset'
import {
  adaptDeskAssetPlacements,
  resolveDeskAssetDefinition,
  type DeskAssetDefinition,
} from './deskAsset'
import type { DeskAssetParts } from './deskAssetLoader'
import {
  adaptVideowallAssetPlacements,
  adaptVideowallDashboardPlacements,
  resolveVideowallAssetDefinition,
  VIDEOWALL_DASHBOARD_VARIANTS,
  type VideowallAssetDefinition,
} from './videowallAsset'
import type { VideowallAssetParts } from './videowallAssetLoader'
import {
  CHAIR_I3_ROOM_DISTANCE_POLICY,
  partitionRoomDistanceLod,
  type RoomDistanceLodPolicy,
  VIDEOWALL_LOD2_ROOM_DISTANCE_POLICY,
} from './roomDistanceLod'
import { partitionInstances, ROOM_DISTANCE_INSTANCE_CELL_SIZE_M } from './spatialBatching'

export interface PerformanceInteriorProps {
  doc: VmcDocument
  night: boolean
  insight: InsightKey
  roof?: boolean
  furnitureDetail?: 'mid' | 'full'
  castFurnitureShadows?: boolean
  architectureVisible?: boolean
  equipmentVisible?: boolean
  annotationsVisible?: boolean
}

interface MonitorAssetDiagnosticsSnapshot {
  requestedVariant: 'procedural-demo' | MonitorAssetDefinition['variant']
  activeVariant: 'procedural-demo' | MonitorAssetDefinition['variant']
  loadState: 'default' | 'fallback-loading-or-failed' | 'loaded'
  placements: number
  semanticBatches: number
  instancing: 'one InstancedMesh per semantic batch'
  pivot: 'desk-contact centre of stand base'
  gltfFront: '+Z'
  assetUrl: string | null
}

interface MonitorAssetDiagnosticsWindow extends Window {
  __VMC_MONITOR_ASSET_DIAGNOSTICS__?: MonitorAssetDiagnosticsSnapshot
}

interface DeskAssetDiagnosticsSnapshot {
  requestedVariant: 'procedural-demo' | DeskAssetDefinition['variant']
  activeVariant: 'procedural-demo' | DeskAssetDefinition['variant']
  loadState: 'default' | 'fallback-loading-or-failed' | 'loaded'
  placements: number
  semanticBatches: 2
  excludedOwnership: 'canonical divider/pedestal/drawer layout'
  assetUrl: string | null
}

interface DeskAssetDiagnosticsWindow extends Window {
  __VMC_DESK_ASSET_DIAGNOSTICS__?: DeskAssetDiagnosticsSnapshot
}

interface VideowallAssetDiagnosticsSnapshot {
  requestedVariant: 'procedural-demo' | VideowallAssetDefinition['variant']
  activeVariant: 'procedural-demo' | VideowallAssetDefinition['variant']
  loadState: 'default' | 'fallback-loading-or-failed' | 'loaded'
  placements: number
  nearFallbackPlacements: number
  roomDistancePlacements: number
  distancePolicy: RoomDistanceLodPolicy
  populationInvariant: '98 exact canonical roots'
  physicalSemanticBatches: 4
  nearDashboardVariants: 4
  roomDashboardVariants: number
  exportedGlassRendered: false
  assetUrl: string | null
}

interface VideowallAssetDiagnosticsWindow extends Window {
  __VMC_VIDEOWALL_ASSET_DIAGNOSTICS__?: VideowallAssetDiagnosticsSnapshot
  __VMC_VIDEOWALL_ASSET_LOAD_ERROR__?: string
}

interface ChairI3AssetDiagnosticsSnapshot {
  requestedVariant: 'procedural-demo' | ChairI3AssetDefinition['variant']
  activeVariant: 'procedural-demo' | ChairI3AssetDefinition['variant']
  loadState: 'default' | 'fallback-loading-or-failed' | 'loaded'
  placements: number
  nearFallbackPlacements: number
  roomDistancePlacements: number
  distancePolicy: RoomDistanceLodPolicy
  populationInvariant: '176 exact canonical roots'
  semanticBatches: 4
  pivot: 'floor projection of gas-column centre'
  gltfFront: '+Z'
  approvalScope: 'room-distance-only'
  assetUrl: string | null
}

interface ChairI3AssetDiagnosticsWindow extends Window {
  __VMC_CHAIR_I3_ASSET_DIAGNOSTICS__?: ChairI3AssetDiagnosticsSnapshot
  __VMC_CHAIR_I3_ASSET_LOAD_ERROR__?: string
}

type PrimitiveKind = 'box' | 'cylinder' | 'plane' | 'sphere'

const CARPET_TEXTURE_URL = publicAssetUrl(AssetRegistry.textures.VMC_CARPET_WARM_GREY_V1.path)
const CARPET_HEIGHT_TEXTURE_URL = publicAssetUrl(
  AssetRegistry.textures.VMC_CARPET_WARM_GREY_HEIGHT_V1.path,
)
const DIVIDER_FABRIC_NORMAL_URL = publicAssetUrl(
  AssetRegistry.textures.VMC_DIVIDER_FABRIC_GREY_NORMAL_V1.path,
)

interface InstanceBatchProps {
  placements: PerformanceInstance[]
  name: string
  primitive?: PrimitiveKind
  geometry?: THREE.BufferGeometry
  material?: THREE.Material
  transparent?: boolean
  opacity?: number
  emissive?: string
  emissiveIntensity?: number
  metalness?: number
  roughness?: number
  renderOrder?: number
  depthWrite?: boolean
  side?: THREE.Side
  alphaMap?: THREE.Texture
  alphaTest?: number
  map?: THREE.Texture
  normalMap?: THREE.Texture
  normalScale?: THREE.Vector2
  bumpMap?: THREE.Texture
  bumpScale?: number
  emissiveMap?: THREE.Texture
  toneMapped?: boolean
  castShadow?: boolean
  receiveShadow?: boolean
  /** MeshPhysicalMaterial PBR extensions (F-037, D-024) */
  clearcoat?: number
  clearcoatRoughness?: number
  sheen?: number
  sheenRoughness?: number
  sheenColor?: string
  ior?: number
  transmission?: number
  thickness?: number
  envMapIntensity?: number
  forceSinglePass?: boolean
}

function horizontalShape(points: readonly Point[]) {
  const shape = new THREE.Shape()
  points.forEach((point, index) => {
    const x = mmToMeters(point.x)
    const z = mmToMeters(point.y)
    if (index === 0) shape.moveTo(x, z)
    else shape.lineTo(x, z)
  })
  shape.closePath()
  return shape
}

/** Matches the original renderer: the extrusion extends below its local origin. */
function horizontalExtrusion(points: readonly Point[], depth: number) {
  const geometry = new THREE.ExtrudeGeometry(horizontalShape(points), {
    depth,
    bevelEnabled: false,
  })
  geometry.rotateX(Math.PI / 2)
  return geometry
}

function coreCarpetRing(core: readonly Point[]) {
  const centerX = core.reduce((sum, point) => sum + point.x, 0) / core.length
  const centerY = core.reduce((sum, point) => sum + point.y, 0) / core.length
  const outer = core.map((point) => ({
    x: Math.round(centerX + (point.x - centerX) * 1.55),
    y: Math.round(centerY + (point.y - centerY) * 1.55),
  }))
  const shape = horizontalShape(outer)
  const hole = new THREE.Path()
  core.forEach((point, index) => {
    const x = mmToMeters(point.x)
    const z = mmToMeters(point.y)
    if (index === 0) hole.moveTo(x, z)
    else hole.lineTo(x, z)
  })
  hole.closePath()
  shape.holes.push(hole)
  const geometry = new THREE.ExtrudeGeometry(shape, { depth: 0.02, bevelEnabled: false })
  geometry.rotateX(Math.PI / 2)
  return geometry
}

function makeDashboardTexture(variant = 0) {
  const canvas = document.createElement('canvas')
  canvas.width = 1024
  canvas.height = 576
  const context = canvas.getContext('2d')
  if (!context) return new THREE.CanvasTexture(canvas)

  const gradient = context.createLinearGradient(0, 0, canvas.width, canvas.height)
  gradient.addColorStop(0, '#030c22')
  gradient.addColorStop(0.5, '#06265b')
  gradient.addColorStop(1, '#02091a')
  context.fillStyle = gradient
  context.fillRect(0, 0, canvas.width, canvas.height)

  context.strokeStyle = 'rgba(80, 180, 255, 0.08)'
  context.lineWidth = 1
  for (let x = 0; x <= canvas.width; x += 32) {
    context.beginPath()
    context.moveTo(x, 0)
    context.lineTo(x, canvas.height)
    context.stroke()
  }
  for (let y = 0; y <= canvas.height; y += 24) {
    context.beginPath()
    context.moveTo(0, y)
    context.lineTo(canvas.width, y)
    context.stroke()
  }

  const cyan = '#36e5ee'
  const blue = '#49a8ff'
  const muted = 'rgba(178, 224, 255, 0.68)'
  const panelColors = ['rgba(9, 54, 119, 0.96)', 'rgba(7, 39, 88, 0.96)', 'rgba(8, 67, 138, 0.92)']
  const labels = ['GESTIÓN', 'OPERACIÓN', 'EFICIENCIA', 'DEMANDA', 'ALERTAS', 'TENDENCIA']

  context.fillStyle = 'rgba(4, 17, 43, 0.96)'
  context.fillRect(0, 0, canvas.width, 46)
  context.fillStyle = cyan
  context.fillRect(0, 44, canvas.width, 2)
  context.font = '600 16px system-ui, sans-serif'
  context.fillStyle = '#d9f6ff'
  context.fillText(`VMC · CENTRO DE OPERACIONES 0${variant + 1}`, 24, 29)
  context.font = '500 11px system-ui, sans-serif'
  context.fillStyle = muted
  context.fillText('ESTADO GENERAL  ·  DATOS DE DEMOSTRACIÓN', 702, 28)

  const panelWidth = 238
  const panelHeight = 156
  const gap = 12
  const originY = 57
  for (let row = 0; row < 3; row += 1) {
    for (let column = 0; column < 4; column += 1) {
      const panel = row * 4 + column
      const x = 18 + column * (panelWidth + gap)
      const y = originY + row * (panelHeight + gap)
      context.fillStyle = panelColors[(row + column + variant) % panelColors.length]!
      context.fillRect(x, y, panelWidth, panelHeight)
      context.strokeStyle = 'rgba(119, 198, 255, 0.28)'
      context.strokeRect(x + 0.5, y + 0.5, panelWidth - 1, panelHeight - 1)
      context.fillStyle = (panel + variant) % 3 === 0 ? cyan : blue
      context.fillRect(x, y, panelWidth, 7)

      context.font = '600 10px system-ui, sans-serif'
      context.fillStyle = '#d6f2ff'
      context.fillText(labels[(panel + variant) % labels.length]!, x + 12, y + 25)
      context.font = '700 19px system-ui, sans-serif'
      context.fillStyle = '#f1fbff'
      context.fillText(`${82 + ((panel * 13 + variant * 7) % 917)}`, x + 12, y + 51)
      context.font = '500 9px system-ui, sans-serif'
      context.fillStyle = muted
      context.fillText(panel % 2 === 0 ? 'ACTUALIZADO AHORA' : 'DIFERENCIA +2.4%', x + 12, y + 66)

      if (panel % 3 === 0) {
        const centerX = x + 188
        const centerY = y + 52
        context.lineWidth = 8
        context.strokeStyle = 'rgba(30, 116, 191, 0.65)'
        context.beginPath()
        context.arc(centerX, centerY, 27, 0, Math.PI * 2)
        context.stroke()
        context.strokeStyle = cyan
        context.beginPath()
        context.arc(
          centerX,
          centerY,
          27,
          -Math.PI / 2,
          -Math.PI / 2 + Math.PI * (0.9 + ((panel + variant) % 7) / 6),
        )
        context.stroke()
        context.font = '700 11px system-ui, sans-serif'
        context.fillStyle = '#e6fbff'
        context.textAlign = 'center'
        context.fillText(`${71 + ((panel + variant) % 23)}%`, centerX, centerY + 4)
        context.textAlign = 'start'
      } else {
        for (let bar = 0; bar < 5; bar += 1) {
          const barHeight = 7 + ((panel * 17 + bar * 23 + variant * 11) % 46)
          context.fillStyle = bar % 2 === 0 ? cyan : blue
          context.globalAlpha = 0.62 + bar * 0.06
          context.fillRect(x + 164 + bar * 12, y + 74 - barHeight, 7, barHeight)
        }
        context.globalAlpha = 1
      }

      context.strokeStyle = panel % 2 === 0 ? cyan : blue
      context.lineWidth = 3
      context.beginPath()
      for (let point = 0; point <= 17; point += 1) {
        const px = x + 12 + point * 12.4
        const py =
          y +
          125 -
          Math.sin(point * 0.7 + row + column + variant * 0.55) * 15 -
          Math.cos(point * 0.23 + panel) * 8
        if (point === 0) context.moveTo(px, py)
        else context.lineTo(px, py)
      }
      context.stroke()
      context.strokeStyle = 'rgba(136, 214, 255, 0.18)'
      context.lineWidth = 1
      for (let line = 0; line < 3; line += 1) {
        const lineY = y + 92 + line * 20
        context.beginPath()
        context.moveTo(x + 10, lineY)
        context.lineTo(x + panelWidth - 10, lineY)
        context.stroke()
      }
      context.fillStyle = 'rgba(184, 230, 255, 0.62)'
      for (let line = 0; line < 3; line += 1) {
        const lineWidth = 32 + ((panel * 29 + line * 41 + variant * 17) % 82)
        context.fillRect(x + 12, y + 137 + line * 5, lineWidth, 2)
      }
    }
  }

  const glass = context.createLinearGradient(0, 0, canvas.width, canvas.height)
  glass.addColorStop(0, 'rgba(255,255,255,0.075)')
  glass.addColorStop(0.32, 'rgba(255,255,255,0)')
  glass.addColorStop(0.72, 'rgba(255,255,255,0.018)')
  glass.addColorStop(1, 'rgba(255,255,255,0.055)')
  context.fillStyle = glass
  context.fillRect(0, 0, canvas.width, canvas.height)

  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.anisotropy = 8
  texture.minFilter = THREE.LinearMipmapLinearFilter
  texture.magFilter = THREE.LinearFilter
  texture.needsUpdate = true
  return texture
}

function configureSurfaceTexture(canvas: HTMLCanvasElement, repeatX = 1, repeatY = 1) {
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.wrapS = THREE.RepeatWrapping
  texture.wrapT = THREE.RepeatWrapping
  texture.repeat.set(repeatX, repeatY)
  texture.anisotropy = 8
  texture.minFilter = THREE.LinearMipmapLinearFilter
  texture.magFilter = THREE.LinearFilter
  return texture
}

function configureLoadedSurfaceTexture(
  source: THREE.Texture,
  repeatX: number,
  repeatY: number,
  colorSpace: THREE.ColorSpace = THREE.SRGBColorSpace,
) {
  const texture = source.clone()
  texture.colorSpace = colorSpace
  texture.wrapS = THREE.RepeatWrapping
  texture.wrapT = THREE.RepeatWrapping
  texture.repeat.set(repeatX, repeatY)
  texture.anisotropy = 8
  texture.minFilter = THREE.LinearMipmapLinearFilter
  texture.magFilter = THREE.LinearFilter
  texture.needsUpdate = true
  return texture
}

function makeDesktopTexture() {
  const canvas = document.createElement('canvas')
  canvas.width = 512
  canvas.height = 288
  const context = canvas.getContext('2d')!
  const gradient = context.createLinearGradient(0, 0, 512, 288)
  gradient.addColorStop(0, '#020407')
  gradient.addColorStop(0.62, '#07101a')
  gradient.addColorStop(1, '#101a23')
  context.fillStyle = gradient
  context.fillRect(0, 0, 512, 288)
  context.fillStyle = 'rgba(84, 146, 188, 0.14)'
  context.fillRect(34, 36, 276, 174)
  context.fillStyle = 'rgba(86, 194, 224, 0.22)'
  context.fillRect(34, 36, 276, 7)
  context.strokeStyle = 'rgba(77, 170, 214, 0.32)'
  context.lineWidth = 2
  context.beginPath()
  for (let point = 0; point <= 12; point += 1) {
    const x = 48 + point * 20
    const y = 171 - Math.sin(point * 0.72) * 24 - point * 2
    if (point === 0) context.moveTo(x, y)
    else context.lineTo(x, y)
  }
  context.stroke()
  context.fillStyle = 'rgba(170, 211, 232, 0.22)'
  for (let line = 0; line < 8; line += 1) {
    context.fillRect(340, 50 + line * 20, 90 + (line % 3) * 16, 2)
  }
  const reflection = context.createLinearGradient(0, 0, 512, 288)
  reflection.addColorStop(0, 'rgba(255,255,255,0.08)')
  reflection.addColorStop(0.32, 'rgba(255,255,255,0)')
  reflection.addColorStop(1, 'rgba(255,255,255,0.035)')
  context.fillStyle = reflection
  context.fillRect(0, 0, 512, 288)
  return configureSurfaceTexture(canvas)
}

function makeLaminateTexture() {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 256
  const context = canvas.getContext('2d')!
  context.fillStyle = PBR.DESK_COLOR
  context.fillRect(0, 0, 256, 256)
  for (let index = 0; index < 180; index += 1) {
    const x = (index * 73) % 256
    const y = (index * 151) % 256
    context.fillStyle = index % 3 === 0 ? 'rgba(91,86,78,0.045)' : 'rgba(255,255,255,0.12)'
    context.fillRect(x, y, 1 + (index % 5), 1)
  }
  context.strokeStyle = 'rgba(112,106,96,0.035)'
  context.lineWidth = 1
  for (let y = 12; y < 256; y += 31) {
    context.beginPath()
    context.moveTo(0, y)
    context.lineTo(256, y + 3)
    context.stroke()
  }
  return configureSurfaceTexture(canvas, 4, 2)
}

function makeRibbedPanelTexture() {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 256
  const context = canvas.getContext('2d')!
  context.fillStyle = '#e8e3dc'
  context.fillRect(0, 0, 256, 256)
  for (let x = 0; x < 256; x += 8) {
    context.fillStyle = 'rgba(75,65,54,0.16)'
    context.fillRect(x, 0, 1, 256)
    context.fillStyle = 'rgba(255,255,255,0.22)'
    context.fillRect(x + 1, 0, 1, 256)
  }
  return configureSurfaceTexture(canvas, 2, 1)
}

function makeCeilingTileTexture() {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 256
  const context = canvas.getContext('2d')!
  context.fillStyle = PBR.CEILING_COLOR
  context.fillRect(0, 0, 256, 256)
  context.fillStyle = 'rgba(66,70,73,0.045)'
  for (let index = 0; index < 120; index += 1) {
    const x = (index * 47) % 256
    const y = (index * 89) % 256
    context.fillRect(x, y, 1, 1)
  }
  return configureSurfaceTexture(canvas)
}

function makeContactShadowTexture() {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 128
  const context = canvas.getContext('2d')!
  const gradient = context.createRadialGradient(64, 64, 3, 64, 64, 62)
  gradient.addColorStop(0, 'rgba(255,255,255,0.86)')
  gradient.addColorStop(0.42, 'rgba(255,255,255,0.5)')
  gradient.addColorStop(0.78, 'rgba(255,255,255,0.12)')
  gradient.addColorStop(1, 'rgba(255,255,255,0)')
  context.fillStyle = gradient
  context.fillRect(0, 0, 128, 128)
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.NoColorSpace
  texture.minFilter = THREE.LinearFilter
  texture.magFilter = THREE.LinearFilter
  return texture
}

function useInstances(
  ref: React.RefObject<THREE.InstancedMesh>,
  placements: PerformanceInstance[],
) {
  useLayoutEffect(() => {
    const mesh = ref.current
    if (!mesh) return
    const matrix = new THREE.Matrix4()
    const position = new THREE.Vector3()
    const quaternion = new THREE.Quaternion()
    const rotation = new THREE.Euler()
    const scale = new THREE.Vector3()
    const color = new THREE.Color()

    mesh.count = placements.length
    mesh.instanceMatrix.setUsage(THREE.StaticDrawUsage)
    placements.forEach((placement, index) => {
      position.fromArray(placement.position)
      rotation.set(...placement.rotation)
      quaternion.setFromEuler(rotation)
      scale.fromArray(placement.scale)
      matrix.compose(position, quaternion, scale)
      mesh.setMatrixAt(index, matrix)
      color.set(placement.color)
      mesh.setColorAt(index, color)
    })
    mesh.instanceMatrix.needsUpdate = true
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true
    mesh.computeBoundingSphere()
  }, [placements, ref])
}

function PrimitiveGeometry({ kind }: { kind: PrimitiveKind }) {
  if (kind === 'cylinder') return <cylinderGeometry args={[0.5, 0.5, 1, 12]} />
  if (kind === 'plane') return <planeGeometry args={[1, 1]} />
  if (kind === 'sphere') return <icosahedronGeometry args={[0.5, 0]} />
  return <boxGeometry args={[1, 1, 1]} />
}

function InstanceBatch({
  placements,
  name,
  primitive = 'box',
  geometry,
  material,
  transparent = false,
  opacity = 1,
  emissive = '#000000',
  emissiveIntensity = 0,
  metalness = 0,
  roughness = 0.7,
  renderOrder,
  depthWrite = true,
  side = THREE.FrontSide,
  alphaMap,
  alphaTest = 0,
  map,
  normalMap,
  normalScale,
  bumpMap,
  bumpScale = 0.01,
  emissiveMap,
  toneMapped = true,
  castShadow = false,
  receiveShadow = !transparent && emissiveIntensity === 0,
  clearcoat = 0,
  clearcoatRoughness = 0,
  sheen = 0,
  sheenRoughness = 0,
  sheenColor,
  ior,
  transmission,
  thickness,
  envMapIntensity = 0.38,
  forceSinglePass = false,
}: InstanceBatchProps) {
  const ref = useRef<THREE.InstancedMesh>(null)
  useInstances(ref, placements)

  if (placements.length === 0) return null

  return (
    <instancedMesh
      ref={ref}
      args={[undefined, undefined, placements.length]}
      geometry={geometry}
      material={material}
      name={name}
      renderOrder={renderOrder}
      castShadow={castShadow && !transparent}
      receiveShadow={receiveShadow}
    >
      {geometry ? null : <PrimitiveGeometry kind={primitive} />}
      {material ? null : (
        <meshPhysicalMaterial
          color="#ffffff"
          emissive={emissive}
          emissiveIntensity={emissiveIntensity}
          metalness={metalness}
          roughness={roughness}
          transparent={transparent}
          opacity={opacity}
          depthWrite={depthWrite}
          side={side}
          alphaMap={alphaMap}
          alphaTest={alphaTest}
          map={map}
          normalMap={normalMap}
          normalScale={normalScale}
          bumpMap={bumpMap}
          bumpScale={bumpScale}
          emissiveMap={emissiveMap}
          toneMapped={toneMapped}
          clearcoat={clearcoat}
          clearcoatRoughness={clearcoatRoughness}
          sheen={sheen}
          sheenRoughness={sheenRoughness}
          sheenColor={sheenColor}
          ior={ior}
          transmission={transmission}
          thickness={thickness}
          envMapIntensity={envMapIntensity}
          forceSinglePass={forceSinglePass}
        />
      )}
    </instancedMesh>
  )
}

/**
 * Splits one semantic instanced batch into stable floor cells. Every authored
 * placement remains mounted; Three can simply reject cells outside the camera
 * frustum instead of drawing the bounding sphere of the entire floor.
 */
function SpatialInstanceBatch({ placements, name, ...props }: InstanceBatchProps) {
  const partitions = useMemo(
    () => partitionInstances(placements, ROOM_DISTANCE_INSTANCE_CELL_SIZE_M),
    [placements],
  )

  return (
    <>
      {partitions.map((partition) => (
        <InstanceBatch
          key={partition.key}
          {...props}
          placements={partition.placements}
          name={`${name}:${partition.key}`}
        />
      ))}
    </>
  )
}

interface MonitorAssetPart {
  geometry: THREE.BufferGeometry
  material: THREE.Material
}

type ExperimentalMonitorAssetParts = Record<
  Exclude<MonitorAssetPartKey, 'detail'>,
  MonitorAssetPart
> &
  Partial<Record<'detail', MonitorAssetPart>>

function disposeMonitorAssetParts(parts: ExperimentalMonitorAssetParts) {
  Object.values(parts).forEach((part) => {
    if (!part) return
    const { geometry, material } = part
    geometry.dispose()
    material.dispose()
  })
}

function disposeLoadedMonitorScene(scene: THREE.Object3D) {
  const geometries = new Set<THREE.BufferGeometry>()
  const materials = new Set<THREE.Material>()
  scene.traverse((object) => {
    if (!(object instanceof THREE.Mesh)) return
    geometries.add(object.geometry)
    const meshMaterials = Array.isArray(object.material) ? object.material : [object.material]
    meshMaterials.forEach((material) => materials.add(material))
  })
  geometries.forEach((geometry) => geometry.dispose())
  materials.forEach((material) => material.dispose())
}

function extractMonitorAssetParts(
  scene: THREE.Object3D,
  definition: MonitorAssetDefinition,
): ExperimentalMonitorAssetParts {
  scene.updateMatrixWorld(true)
  const sceneBox = new THREE.Box3().setFromObject(scene)
  const bounds: MonitorAssetBounds = {
    min: [sceneBox.min.x, sceneBox.min.y, sceneBox.min.z],
    max: [sceneBox.max.x, sceneBox.max.y, sceneBox.max.z],
  }
  if (!hasExpectedMonitorAssetBounds(bounds, 0.002, definition.expectedBounds)) {
    throw new Error('Experimental monitor GLB bounds do not match the inspected candidate')
  }

  const meshes: THREE.Mesh[] = []
  scene.traverse((object) => {
    if (object instanceof THREE.Mesh) meshes.push(object)
  })
  const partKeys = Object.keys(definition.nodeNames) as MonitorAssetPartKey[]
  if (meshes.length !== partKeys.length) {
    throw new Error(
      `Experimental monitor GLB must contain exactly ${partKeys.length} semantic meshes`,
    )
  }

  const clonePart = (key: MonitorAssetPartKey): MonitorAssetPart => {
    const nodeName = definition.nodeNames[key]
    const materialName = definition.materialNames[key]
    if (!nodeName || !materialName) {
      throw new Error(`Experimental monitor definition is missing semantic part ${key}`)
    }
    const mesh = meshes.find((candidate) => candidate.name === nodeName)
    if (!mesh || Array.isArray(mesh.material)) {
      throw new Error(`Experimental monitor GLB is missing semantic mesh ${key}`)
    }
    if (mesh.material.name !== materialName) {
      throw new Error(`Experimental monitor GLB material does not match semantic mesh ${key}`)
    }
    const geometry = mesh.geometry.clone()
    geometry.applyMatrix4(mesh.matrixWorld)
    geometry.computeBoundingBox()
    geometry.computeBoundingSphere()
    return { geometry, material: mesh.material.clone() }
  }

  const requiredParts: ExperimentalMonitorAssetParts = {
    frame: clonePart('frame'),
    screen: clonePart('screen'),
    stand: clonePart('stand'),
  }
  if (definition.nodeNames.detail) requiredParts.detail = clonePart('detail')
  return requiredParts
}

function useExperimentalMonitorAsset(definition: MonitorAssetDefinition | null) {
  const [loadedAsset, setLoadedAsset] = useState<{
    variant: MonitorAssetDefinition['variant']
    parts: ExperimentalMonitorAssetParts
  } | null>(null)

  useEffect(() => {
    if (!definition) return
    let cancelled = false
    let ownedParts: ExperimentalMonitorAssetParts | null = null

    const loadCandidate = async () => {
      // Keep the GLTF/Meshopt code path out of the default procedural route.
      const [{ GLTFLoader }, { MeshoptDecoder }] = await Promise.all([
        import('three/examples/jsm/loaders/GLTFLoader.js'),
        import('three/examples/jsm/libs/meshopt_decoder.module.js'),
      ])
      if (cancelled) return
      const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
      const gltf = await loader.loadAsync(definition.assetUrl)
      if (cancelled) {
        disposeLoadedMonitorScene(gltf.scene)
        return
      }

      let candidate: ExperimentalMonitorAssetParts
      try {
        candidate = extractMonitorAssetParts(gltf.scene, definition)
      } finally {
        disposeLoadedMonitorScene(gltf.scene)
      }
      if (cancelled) {
        disposeMonitorAssetParts(candidate)
        return
      }
      ownedParts = candidate
      setLoadedAsset({ variant: definition.variant, parts: candidate })
    }

    void loadCandidate().catch(() => undefined)

    return () => {
      cancelled = true
      if (ownedParts) disposeMonitorAssetParts(ownedParts)
    }
  }, [definition])

  return definition && loadedAsset?.variant === definition.variant ? loadedAsset.parts : null
}

function useExperimentalDeskAsset(definition: DeskAssetDefinition | null) {
  const [loadedAsset, setLoadedAsset] = useState<{
    variant: DeskAssetDefinition['variant']
    parts: DeskAssetParts
  } | null>(null)

  useEffect(() => {
    if (!definition) return
    let cancelled = false
    let ownedParts: DeskAssetParts | null = null
    let disposeOwnedParts: ((parts: DeskAssetParts) => void) | null = null

    void import('./deskAssetLoader')
      .then(async (loader) => {
        const candidate = await loader.loadDeskAssetParts(definition)
        disposeOwnedParts = loader.disposeDeskAssetParts
        if (cancelled) {
          loader.disposeDeskAssetParts(candidate)
          return
        }
        ownedParts = candidate
        setLoadedAsset({ variant: definition.variant, parts: candidate })
      })
      // A validation or load failure leaves the procedural approved fallback.
      .catch(() => undefined)

    return () => {
      cancelled = true
      if (ownedParts && disposeOwnedParts) disposeOwnedParts(ownedParts)
    }
  }, [definition])

  return definition && loadedAsset?.variant === definition.variant ? loadedAsset.parts : null
}

function useVideowallRoomDistanceAsset(definition: VideowallAssetDefinition | null) {
  const [loadedAsset, setLoadedAsset] = useState<{
    variant: VideowallAssetDefinition['variant']
    parts: VideowallAssetParts
  } | null>(null)

  useEffect(() => {
    if (!definition) return
    let cancelled = false
    let ownedParts: VideowallAssetParts | null = null
    let disposeOwnedParts: ((parts: VideowallAssetParts) => void) | null = null

    void import('./videowallAssetLoader')
      .then(async (loader) => {
        const candidate = await loader.loadVideowallAssetParts(definition)
        disposeOwnedParts = loader.disposeVideowallAssetParts
        if (cancelled) {
          loader.disposeVideowallAssetParts(candidate)
          return
        }
        ownedParts = candidate
        setLoadedAsset({ variant: definition.variant, parts: candidate })
      })
      // A validation or load failure leaves the canonical procedural wall.
      .catch((error: unknown) => {
        ;(window as VideowallAssetDiagnosticsWindow).__VMC_VIDEOWALL_ASSET_LOAD_ERROR__ =
          error instanceof Error ? error.message : String(error)
      })

    return () => {
      cancelled = true
      if (ownedParts && disposeOwnedParts) disposeOwnedParts(ownedParts)
    }
  }, [definition])

  return definition && loadedAsset?.variant === definition.variant ? loadedAsset.parts : null
}

function useChairI3RoomDistanceAsset(definition: ChairI3AssetDefinition | null) {
  const [loadedAsset, setLoadedAsset] = useState<{
    variant: ChairI3AssetDefinition['variant']
    parts: ChairI3AssetParts
  } | null>(null)

  useEffect(() => {
    if (!definition) return
    let cancelled = false
    let ownedParts: ChairI3AssetParts | null = null
    let disposeOwnedParts: ((parts: ChairI3AssetParts) => void) | null = null

    void import('./chairAssetLoader')
      .then(async (loader) => {
        const candidate = await loader.loadChairI3AssetParts(definition)
        disposeOwnedParts = loader.disposeChairI3AssetParts
        if (cancelled) {
          loader.disposeChairI3AssetParts(candidate)
          return
        }
        ownedParts = candidate
        setLoadedAsset({ variant: definition.variant, parts: candidate })
      })
      // A validation or load failure keeps the procedural default mounted.
      .catch((error: unknown) => {
        ;(window as ChairI3AssetDiagnosticsWindow).__VMC_CHAIR_I3_ASSET_LOAD_ERROR__ =
          error instanceof Error ? error.message : String(error)
      })

    return () => {
      cancelled = true
      if (ownedParts && disposeOwnedParts) disposeOwnedParts(ownedParts)
    }
  }, [definition])

  return definition && loadedAsset?.variant === definition.variant ? loadedAsset.parts : null
}

function useExperimentalChairAsset(enabled: boolean) {
  const [parts, setParts] = useState<LocalReviewChairParts | null>(null)

  useEffect(() => {
    if (!import.meta.env.DEV || !enabled) return
    let cancelled = false
    let ownedParts: LocalReviewChairParts | null = null
    let disposeOwnedParts: ((parts: LocalReviewChairParts) => void) | null = null

    void import('./chairAssetLocalReview')
      .then(async (localReview) => {
        const candidate = await localReview.loadLocalReviewChairParts()
        disposeOwnedParts = localReview.disposeLocalReviewChairParts
        if (cancelled) {
          localReview.disposeLocalReviewChairParts(candidate)
          return
        }
        ownedParts = candidate
        setParts(candidate)
      })
      // This route exists only on the Vite development server. A load or
      // validation failure keeps the approved procedural fallback mounted.
      .catch(() => undefined)

    return () => {
      cancelled = true
      if (ownedParts && disposeOwnedParts) disposeOwnedParts(ownedParts)
    }
  }, [enabled])

  return parts
}

function useApprovedPlantAsset() {
  const [parts, setParts] = useState<ApprovedPlantParts | null>(null)

  useEffect(() => {
    let cancelled = false
    let ownedParts: ApprovedPlantParts | null = null

    void loadApprovedPlantParts()
      .then((candidate) => {
        if (cancelled) {
          disposeApprovedPlantParts(candidate)
          return
        }
        ownedParts = candidate
        setParts(candidate)
      })
      .catch(() => undefined)

    return () => {
      cancelled = true
      if (ownedParts) disposeApprovedPlantParts(ownedParts)
    }
  }, [])

  return parts
}

const EMPTY_ROOM_DISTANCE_IDS: ReadonlySet<string> = new Set()
const ROOM_DISTANCE_SAMPLE_INTERVAL_SECONDS = 0.1

interface RoomDistanceSnapshot {
  source: readonly PerformanceInstance[]
  roomDistanceIds: ReadonlySet<string>
}

interface RuntimeRoomDistancePartition {
  nearFallback: PerformanceInstance[]
  roomDistance: PerformanceInstance[]
  roomDistanceIds: ReadonlySet<string>
}

function samePlacementIds(left: ReadonlySet<string>, right: ReadonlySet<string>) {
  if (left.size !== right.size) return false
  for (const id of left) {
    if (!right.has(id)) return false
  }
  return true
}

/**
 * Samples camera distance at 10 Hz, but only re-renders when a placement
 * crosses the policy's one-metre hysteresis band. Until the asset is loaded,
 * every root remains in the procedural near partition.
 */
function useRuntimeRoomDistancePartition(
  rootRef: React.RefObject<THREE.Group>,
  placements: readonly PerformanceInstance[],
  enabled: boolean,
  policy: RoomDistanceLodPolicy,
): RuntimeRoomDistancePartition {
  const { camera } = useThree()
  const elapsedRef = useRef(0)
  const cameraWorldRef = useRef(new THREE.Vector3())
  const cameraLocalRef = useRef(new THREE.Vector3())
  const [snapshot, setSnapshot] = useState<RoomDistanceSnapshot>(() => ({
    source: placements,
    roomDistanceIds: EMPTY_ROOM_DISTANCE_IDS,
  }))
  const currentRoomDistanceIds =
    enabled && snapshot.source === placements ? snapshot.roomDistanceIds : EMPTY_ROOM_DISTANCE_IDS

  useFrame((_, delta) => {
    if (!enabled || !rootRef.current) return
    elapsedRef.current += delta
    if (elapsedRef.current < ROOM_DISTANCE_SAMPLE_INTERVAL_SECONDS) return
    elapsedRef.current %= ROOM_DISTANCE_SAMPLE_INTERVAL_SECONDS

    const root = rootRef.current
    root.updateWorldMatrix(true, false)
    camera.getWorldPosition(cameraWorldRef.current)
    cameraLocalRef.current.copy(cameraWorldRef.current)
    root.worldToLocal(cameraLocalRef.current)
    const cameraLocal = cameraLocalRef.current
    const next = partitionRoomDistanceLod(
      placements,
      [cameraLocal.x, cameraLocal.y, cameraLocal.z],
      currentRoomDistanceIds,
      policy,
    )

    if (
      snapshot.source === placements &&
      samePlacementIds(currentRoomDistanceIds, next.roomDistanceIds)
    ) {
      return
    }
    setSnapshot((current) => {
      const currentIds =
        current.source === placements ? current.roomDistanceIds : EMPTY_ROOM_DISTANCE_IDS
      if (current.source === placements && samePlacementIds(currentIds, next.roomDistanceIds)) {
        return current
      }
      return { source: placements, roomDistanceIds: next.roomDistanceIds }
    })
  })

  return useMemo(() => {
    const nearFallback: PerformanceInstance[] = []
    const roomDistance: PerformanceInstance[] = []
    placements.forEach((placement) => {
      if (currentRoomDistanceIds.has(placement.id)) roomDistance.push(placement)
      else nearFallback.push(placement)
    })
    return {
      nearFallback,
      roomDistance,
      roomDistanceIds: currentRoomDistanceIds,
    }
  }, [currentRoomDistanceIds, placements])
}

function SlidingEntryDoor({ leaves }: { leaves: readonly PerformanceInstance[] }) {
  const group = useRef<THREE.Group>(null)
  const refs = useRef<Array<THREE.Group | null>>([])
  const openness = useRef(0)
  const localCenter = useMemo(() => {
    const center = new THREE.Vector3()
    leaves.forEach((leaf) => center.add(new THREE.Vector3(...leaf.position)))
    return center.multiplyScalar(1 / Math.max(1, leaves.length))
  }, [leaves])
  const worldCenter = useRef(new THREE.Vector3())
  const { camera } = useThree()

  useFrame((_, delta) => {
    if (leaves.length !== 2 || !group.current) return
    worldCenter.current.copy(localCenter)
    group.current.localToWorld(worldCenter.current)
    // Keep the leaves visible during the approach, then open them as the
    // camera reaches the sensor zone. Opening at transition start made the
    // doorway disappear long before it entered the frame.
    const shouldOpen = camera.position.distanceToSquared(worldCenter.current) < 12.25
    openness.current = THREE.MathUtils.damp(openness.current, shouldOpen ? 1 : 0, 7.5, delta)

    leaves.forEach((leaf, index) => {
      const mesh = refs.current[index]
      if (!mesh) return
      const side = index === 0 ? -1 : 1
      mesh.position.fromArray(resolveSlidingDoorLeafPosition(leaf, side, openness.current))
      mesh.rotation.set(...leaf.rotation)
      mesh.scale.set(...leaf.scale)
    })
  })

  return (
    <group ref={group} name="double-sliding-entry-door">
      {leaves.map((leaf, index) => (
        <group
          key={leaf.id}
          ref={(leafGroup) => {
            refs.current[index] = leafGroup
          }}
          position={leaf.position}
          rotation={leaf.rotation}
          scale={leaf.scale}
          renderOrder={5}
        >
          <mesh renderOrder={5}>
            <boxGeometry args={[0.94, 0.96, 0.62]} />
            <meshPhysicalMaterial
              color="#111923"
              transparent
              opacity={0.9}
              metalness={0.08}
              roughness={0.16}
              clearcoat={0.5}
              clearcoatRoughness={0.16}
              depthWrite={false}
              side={THREE.DoubleSide}
            />
          </mesh>
          {[-0.48, 0.48].map((x) => (
            <mesh key={`vertical-${x}`} position={[x, 0, 0]} castShadow>
              <boxGeometry args={[0.045, 1, 1.04]} />
              <meshStandardMaterial color="#8c969e" metalness={0.72} roughness={0.28} />
            </mesh>
          ))}
          {[-0.48, 0.48].map((y) => (
            <mesh key={`horizontal-${y}`} position={[0, y, 0]} castShadow>
              <boxGeometry args={[1, 0.045, 1.04]} />
              <meshStandardMaterial color="#8c969e" metalness={0.72} roughness={0.28} />
            </mesh>
          ))}
          <mesh position={[index === 0 ? 0.39 : -0.39, 0, -0.58]} castShadow>
            <boxGeometry args={[0.035, 0.22, 0.42]} />
            <meshStandardMaterial color="#c3c9ce" metalness={0.82} roughness={0.22} />
          </mesh>
        </group>
      ))}
    </group>
  )
}

/**
 * Shared presentation/edit renderer with a batched visual vocabulary. Edit
 * mode adds interaction proxies without replacing this geometry. Everything
 * shown here remains DEMO / NO VERIFICADA.
 */
export default function PerformanceInterior({
  doc,
  night,
  insight,
  roof = false,
  furnitureDetail = 'full',
  castFurnitureShadows = false,
  architectureVisible = true,
  equipmentVisible = true,
  annotationsVisible = true,
}: PerformanceInteriorProps) {
  const layout = useMemo(() => buildPerformanceInteriorLayout(doc, insight), [doc, insight])
  const interiorRootRef = useRef<THREE.Group>(null)
  const locationSearch = typeof window === 'undefined' ? '' : window.location.search
  const monitorAssetDefinition = resolveMonitorAssetDefinition(locationSearch)
  const experimentalMonitorParts = useExperimentalMonitorAsset(monitorAssetDefinition)
  const deskAssetDefinition = resolveDeskAssetDefinition(locationSearch)
  const experimentalDeskParts = useExperimentalDeskAsset(deskAssetDefinition)
  const videowallAssetDefinition = resolveVideowallAssetDefinition(locationSearch)
  const videowallRoomDistanceParts = useVideowallRoomDistanceAsset(videowallAssetDefinition)
  const monitorAssetDiagnosticsEnabled =
    new URLSearchParams(locationSearch).get('diagnostics') === '1'
  const chairI3AssetDefinition = resolveChairI3AssetDefinition(locationSearch)
  const chairI3RoomDistanceParts = useChairI3RoomDistanceAsset(chairI3AssetDefinition)
  const chairAssetEnabled = import.meta.env.DEV
    ? resolveChairAssetVariant(
        typeof window === 'undefined' ? '' : window.location.search,
        true,
      ) === 'high-back-lod2-local-review'
    : false
  const experimentalChairParts = useExperimentalChairAsset(chairAssetEnabled)
  const chairLodPartition = useRuntimeRoomDistancePartition(
    interiorRootRef,
    layout.chairSeats,
    Boolean(chairI3AssetDefinition && chairI3RoomDistanceParts),
    CHAIR_I3_ROOM_DISTANCE_POLICY,
  )
  const videowallLodPartition = useRuntimeRoomDistancePartition(
    interiorRootRef,
    layout.videoWallBezels,
    Boolean(videowallAssetDefinition && videowallRoomDistanceParts),
    VIDEOWALL_LOD2_ROOM_DISTANCE_POLICY,
  )
  const approvedPlantParts = useApprovedPlantAsset()
  const floorGeometry = useMemo(() => horizontalExtrusion(doc.plate, 0.3), [doc.plate])
  const roofGeometry = useMemo(() => horizontalExtrusion(doc.plate, 0.08), [doc.plate])
  const coreGeometry = useMemo(() => horizontalExtrusion(doc.core, 0.14), [doc.core])
  const ringGeometry = useMemo(() => coreCarpetRing(doc.core), [doc.core])
  const furnitureGeometries = useMemo(() => createProceduralFurnitureGeometries(), [])
  const tableTopGeometry = useMemo(() => new RoundedBoxGeometry(1, 1, 1, 1, 0.035), [])
  const ceilingPanelGeometry = useMemo(() => {
    const geometry = new THREE.PlaneGeometry(1, 1)
    geometry.rotateX(Math.PI / 2)
    return geometry
  }, [])
  const contactShadowGeometry = useMemo(() => {
    const geometry = new THREE.PlaneGeometry(1, 1)
    geometry.rotateX(Math.PI / 2)
    return geometry
  }, [])
  const openBenchFrameGeometry = useMemo(() => createOpenBenchFrameGeometry(), [])
  const carpetSource = useTexture(CARPET_TEXTURE_URL)
  const carpetHeightSource = useTexture(CARPET_HEIGHT_TEXTURE_URL)
  const dividerFabricNormalSource = useTexture(DIVIDER_FABRIC_NORMAL_URL)
  // ExtrudeGeometry's top face uses metre-scale world UVs. Repeating 52×34
  // multiplied that scale again and collapsed the carpet into a flat mip.
  const carpet = useMemo(
    () => configureLoadedSurfaceTexture(carpetSource, 0.8, 0.8),
    [carpetSource],
  )
  const carpetDark = useMemo(
    () => configureLoadedSurfaceTexture(carpetSource, 0.8, 0.8),
    [carpetSource],
  )
  const carpetHeight = useMemo(
    () => configureLoadedSurfaceTexture(carpetHeightSource, 0.8, 0.8, THREE.NoColorSpace),
    [carpetHeightSource],
  )
  const carpetHeightDark = useMemo(
    () => configureLoadedSurfaceTexture(carpetHeightSource, 0.8, 0.8, THREE.NoColorSpace),
    [carpetHeightSource],
  )
  const dividerFabricNormal = useMemo(
    () => configureLoadedSurfaceTexture(dividerFabricNormalSource, 2.4, 1.35, THREE.NoColorSpace),
    [dividerFabricNormalSource],
  )
  const dividerFabricNormalScale = useMemo(() => new THREE.Vector2(0.08, 0.08), [])
  const windowGlassPlacements = useMemo(
    () => layout.windowGlass.map((placement) => ({ ...placement, color: PBR.GLASS_COLOR })),
    [layout.windowGlass],
  )
  const officeGlassPlacements = useMemo(
    () => layout.officeGlass.map((placement) => ({ ...placement, color: '#f0f4f5' })),
    [layout.officeGlass],
  )
  const dividerPlacements = useMemo(
    () =>
      layout.deskDividers.map((placement) => ({
        ...placement,
        color:
          placement.color.toLowerCase() === '#9ca17c'
            ? PBR.DIVIDER_GREEN_COLOR
            : PBR.DIVIDER_YELLOW_COLOR,
      })),
    [layout.deskDividers],
  )
  const deskTopPlacements = useMemo(
    () =>
      layout.tableTops
        .filter((placement) => !experimentalDeskParts || !placement.id.includes(':bench-top:'))
        .map((placement) => ({ ...placement, color: '#ffffff' })),
    [experimentalDeskParts, layout.tableTops],
  )
  const openFramePlacements = useMemo(
    () =>
      experimentalDeskParts
        ? []
        : layout.tableBases.map((placement) => ({
            ...placement,
            color: PBR.PEDESTAL_COLOR,
          })),
    [experimentalDeskParts, layout.tableBases],
  )
  const pedestalPlacements = useMemo(
    () =>
      layout.storagePedestals.map((placement) => ({
        ...placement,
        color: PBR.PEDESTAL_COLOR,
      })),
    [layout.storagePedestals],
  )
  const drawerFrontPlacements = useMemo(
    () =>
      layout.storageDrawerFronts.map((placement) => ({
        ...placement,
        color: '#e4e2dd',
      })),
    [layout.storageDrawerFronts],
  )
  const ceilingPanelPlacements = useMemo(
    () => layout.ceilingPanels.map((placement) => ({ ...placement, color: '#ffffff' })),
    [layout.ceilingPanels],
  )
  const chairPolymerPlacements = useMemo(
    () => deriveFurniturePlacements(chairLodPartition.nearFallback, PBR.CHAIR_ARMREST_COLOR),
    [chairLodPartition.nearFallback],
  )
  const chairMeshPlacements = useMemo(
    () => deriveFurniturePlacements(chairLodPartition.nearFallback, PBR.CHAIR_MESH_COLOR),
    [chairLodPartition.nearFallback],
  )
  const chairMetalPlacements = useMemo(
    () => deriveFurniturePlacements(chairLodPartition.nearFallback, PBR.CHAIR_BASE_COLOR),
    [chairLodPartition.nearFallback],
  )
  const chairCasterPlacements = useMemo(
    () => deriveFurniturePlacements(chairLodPartition.nearFallback, '#08090b'),
    [chairLodPartition.nearFallback],
  )
  const experimentalChairPlacements = useMemo(
    () => adaptChairAssetPlacements(layout.chairSeats),
    [layout.chairSeats],
  )
  const chairI3RoomDistancePlacements = useMemo(
    () => adaptChairI3AssetPlacements(chairLodPartition.roomDistance),
    [chairLodPartition.roomDistance],
  )
  const approvedPlantPlacements = useMemo(
    () => adaptPlantAssetPlacements(layout.heroPlanterPots),
    [layout.heroPlanterPots],
  )
  const contactShadowPlacements = useMemo(
    () => [
      ...layout.chairSeats.map((placement) => ({
        ...placement,
        id: `${placement.id}:contact-shadow`,
        position: [placement.position[0], 0.028, placement.position[2]] as [number, number, number],
        rotation: [0, placement.rotation[1], 0] as [number, number, number],
        scale: [0.84, 1, 0.78] as [number, number, number],
        color: night ? '#07090b' : '#343638',
      })),
      ...layout.storagePedestals.map((placement) => ({
        ...placement,
        id: `${placement.id}:contact-shadow`,
        position: [placement.position[0], 0.027, placement.position[2]] as [number, number, number],
        rotation: [0, placement.rotation[1], 0] as [number, number, number],
        scale: [placement.scale[0] * 1.16, 1, placement.scale[2] * 1.12] as [
          number,
          number,
          number,
        ],
        color: night ? '#07090b' : '#343638',
      })),
      ...layout.heroPlanterPots.map((placement) => ({
        ...placement,
        id: `${placement.id}:contact-shadow`,
        position: [placement.position[0], 0.026, placement.position[2]] as [number, number, number],
        rotation: [0, placement.rotation[1], 0] as [number, number, number],
        scale: [0.56, 1, 0.5] as [number, number, number],
        color: night ? '#07090b' : '#343638',
      })),
    ],
    [layout.chairSeats, layout.heroPlanterPots, layout.storagePedestals, night],
  )
  const monitorShellPlacements = useMemo(
    () => deriveFurniturePlacements(layout.monitorFrames, PBR.MONITOR_FRAME_COLOR),
    [layout.monitorFrames],
  )
  const monitorScreenPlacements = useMemo(
    () => deriveFurniturePlacements(layout.monitorScreens, '#ffffff'),
    [layout.monitorScreens],
  )
  const monitorStandPlacements = useMemo(
    () => deriveFurniturePlacements(layout.monitorFrames, PBR.MONITOR_STAND_COLOR),
    [layout.monitorFrames],
  )
  const experimentalMonitorPlacements = useMemo(
    () => adaptMonitorAssetPlacements(layout.monitorFrames),
    [layout.monitorFrames],
  )
  const experimentalDeskPlacements = useMemo(
    () => adaptDeskAssetPlacements(layout.monitorFrames),
    [layout.monitorFrames],
  )
  const videowallRuntimePlacements = useMemo(() => {
    const nearBezels: PerformanceInstance[] = []
    const nearScreens: PerformanceInstance[] = []
    const nearIndices: number[] = []
    const roomBezels: PerformanceInstance[] = []
    const roomScreens: PerformanceInstance[] = []
    const roomIndices: number[] = []

    layout.videoWallBezels.forEach((bezel, index) => {
      const screen = layout.videoWallScreens[index]
      if (!screen) throw new Error(`Missing canonical videowall screen at ${index}`)
      if (videowallLodPartition.roomDistanceIds.has(bezel.id)) {
        roomBezels.push(bezel)
        roomScreens.push(screen)
        roomIndices.push(index)
      } else {
        nearBezels.push(bezel)
        nearScreens.push(screen)
        nearIndices.push(index)
      }
    })

    const roomRoots = adaptVideowallAssetPlacements(roomBezels)
    const roomDashboards = adaptVideowallDashboardPlacements(roomScreens, roomBezels)
    const nearScreenGroups = Array.from({ length: 4 }, () => [] as PerformanceInstance[])
    const roomScreenGroups = Array.from(
      { length: VIDEOWALL_DASHBOARD_VARIANTS },
      () => [] as PerformanceInstance[],
    )
    nearScreens.forEach((screen, index) => {
      nearScreenGroups[nearIndices[index]! % nearScreenGroups.length]!.push(screen)
    })
    roomDashboards.forEach((screen, index) => {
      roomScreenGroups[roomIndices[index]! % roomScreenGroups.length]!.push(screen)
    })

    return { nearBezels, nearScreenGroups, roomRoots, roomScreenGroups }
  }, [layout.videoWallBezels, layout.videoWallScreens, videowallLodPartition.roomDistanceIds])
  useEffect(() => {
    if (!monitorAssetDiagnosticsEnabled) return
    const diagnosticsWindow = window as MonitorAssetDiagnosticsWindow
    const snapshot: MonitorAssetDiagnosticsSnapshot = {
      requestedVariant: monitorAssetDefinition?.variant ?? 'procedural-demo',
      activeVariant:
        monitorAssetDefinition && experimentalMonitorParts
          ? monitorAssetDefinition.variant
          : 'procedural-demo',
      loadState: monitorAssetDefinition
        ? experimentalMonitorParts
          ? 'loaded'
          : 'fallback-loading-or-failed'
        : 'default',
      placements: experimentalMonitorPlacements.length,
      semanticBatches: experimentalMonitorParts ? Object.keys(experimentalMonitorParts).length : 3,
      instancing: 'one InstancedMesh per semantic batch',
      pivot: 'desk-contact centre of stand base',
      gltfFront: '+Z',
      assetUrl: monitorAssetDefinition?.assetUrl ?? null,
    }
    diagnosticsWindow.__VMC_MONITOR_ASSET_DIAGNOSTICS__ = snapshot
    return () => {
      if (diagnosticsWindow.__VMC_MONITOR_ASSET_DIAGNOSTICS__ === snapshot) {
        delete diagnosticsWindow.__VMC_MONITOR_ASSET_DIAGNOSTICS__
      }
    }
  }, [
    experimentalMonitorParts,
    experimentalMonitorPlacements.length,
    monitorAssetDefinition,
    monitorAssetDiagnosticsEnabled,
  ])
  useEffect(() => {
    if (!monitorAssetDiagnosticsEnabled) return
    const diagnosticsWindow = window as DeskAssetDiagnosticsWindow
    const snapshot: DeskAssetDiagnosticsSnapshot = {
      requestedVariant: deskAssetDefinition?.variant ?? 'procedural-demo',
      activeVariant:
        deskAssetDefinition && experimentalDeskParts
          ? deskAssetDefinition.variant
          : 'procedural-demo',
      loadState: deskAssetDefinition
        ? experimentalDeskParts
          ? 'loaded'
          : 'fallback-loading-or-failed'
        : 'default',
      placements: experimentalDeskPlacements.length,
      semanticBatches: 2,
      excludedOwnership: 'canonical divider/pedestal/drawer layout',
      assetUrl: deskAssetDefinition?.assetUrl ?? null,
    }
    diagnosticsWindow.__VMC_DESK_ASSET_DIAGNOSTICS__ = snapshot
    return () => {
      if (diagnosticsWindow.__VMC_DESK_ASSET_DIAGNOSTICS__ === snapshot) {
        delete diagnosticsWindow.__VMC_DESK_ASSET_DIAGNOSTICS__
      }
    }
  }, [
    deskAssetDefinition,
    experimentalDeskParts,
    experimentalDeskPlacements.length,
    monitorAssetDiagnosticsEnabled,
  ])
  useEffect(() => {
    if (!monitorAssetDiagnosticsEnabled) return
    const diagnosticsWindow = window as VideowallAssetDiagnosticsWindow
    const snapshot: VideowallAssetDiagnosticsSnapshot = {
      requestedVariant: videowallAssetDefinition?.variant ?? 'procedural-demo',
      activeVariant:
        videowallAssetDefinition && videowallRoomDistanceParts
          ? videowallAssetDefinition.variant
          : 'procedural-demo',
      loadState: videowallAssetDefinition
        ? videowallRoomDistanceParts
          ? 'loaded'
          : 'fallback-loading-or-failed'
        : 'default',
      placements: layout.videoWallBezels.length,
      nearFallbackPlacements: videowallRuntimePlacements.nearBezels.length,
      roomDistancePlacements: videowallRuntimePlacements.roomRoots.length,
      distancePolicy: VIDEOWALL_LOD2_ROOM_DISTANCE_POLICY,
      populationInvariant: '98 exact canonical roots',
      physicalSemanticBatches: 4,
      nearDashboardVariants: 4,
      roomDashboardVariants: VIDEOWALL_DASHBOARD_VARIANTS,
      exportedGlassRendered: false,
      assetUrl: videowallAssetDefinition?.assetUrl ?? null,
    }
    diagnosticsWindow.__VMC_VIDEOWALL_ASSET_DIAGNOSTICS__ = snapshot
    return () => {
      if (diagnosticsWindow.__VMC_VIDEOWALL_ASSET_DIAGNOSTICS__ === snapshot) {
        delete diagnosticsWindow.__VMC_VIDEOWALL_ASSET_DIAGNOSTICS__
      }
    }
  }, [
    layout.videoWallBezels.length,
    monitorAssetDiagnosticsEnabled,
    videowallAssetDefinition,
    videowallRoomDistanceParts,
    videowallRuntimePlacements.nearBezels.length,
    videowallRuntimePlacements.roomRoots.length,
  ])
  useEffect(() => {
    if (!monitorAssetDiagnosticsEnabled) return
    const diagnosticsWindow = window as ChairI3AssetDiagnosticsWindow
    const snapshot: ChairI3AssetDiagnosticsSnapshot = {
      requestedVariant: chairI3AssetDefinition?.variant ?? 'procedural-demo',
      activeVariant:
        chairI3AssetDefinition && chairI3RoomDistanceParts
          ? chairI3AssetDefinition.variant
          : 'procedural-demo',
      loadState: chairI3AssetDefinition
        ? chairI3RoomDistanceParts
          ? 'loaded'
          : 'fallback-loading-or-failed'
        : 'default',
      placements: layout.chairSeats.length,
      nearFallbackPlacements: chairLodPartition.nearFallback.length,
      roomDistancePlacements: chairI3RoomDistancePlacements.length,
      distancePolicy: CHAIR_I3_ROOM_DISTANCE_POLICY,
      populationInvariant: '176 exact canonical roots',
      semanticBatches: 4,
      pivot: 'floor projection of gas-column centre',
      gltfFront: '+Z',
      approvalScope: 'room-distance-only',
      assetUrl: chairI3AssetDefinition?.assetUrl ?? null,
    }
    diagnosticsWindow.__VMC_CHAIR_I3_ASSET_DIAGNOSTICS__ = snapshot
    return () => {
      if (diagnosticsWindow.__VMC_CHAIR_I3_ASSET_DIAGNOSTICS__ === snapshot) {
        delete diagnosticsWindow.__VMC_CHAIR_I3_ASSET_DIAGNOSTICS__
      }
    }
  }, [
    chairI3AssetDefinition,
    chairI3RoomDistanceParts,
    chairI3RoomDistancePlacements.length,
    chairLodPartition.nearFallback.length,
    layout.chairSeats.length,
    monitorAssetDiagnosticsEnabled,
  ])
  const dashboardTextures = useMemo(
    () =>
      Array.from({ length: VIDEOWALL_DASHBOARD_VARIANTS }, (_, variant) =>
        makeDashboardTexture(variant),
      ),
    [],
  )
  const desktopTexture = useMemo(() => makeDesktopTexture(), [])
  const laminateTexture = useMemo(() => makeLaminateTexture(), [])
  const ribbedPanelTexture = useMemo(() => makeRibbedPanelTexture(), [])
  const ceilingTileTexture = useMemo(() => makeCeilingTileTexture(), [])
  const contactShadowTexture = useMemo(() => makeContactShadowTexture(), [])
  useEffect(
    () => () => {
      floorGeometry.dispose()
      roofGeometry.dispose()
      coreGeometry.dispose()
      ringGeometry.dispose()
      disposeProceduralFurnitureGeometries(furnitureGeometries)
      carpet.dispose()
      carpetDark.dispose()
      carpetHeight.dispose()
      carpetHeightDark.dispose()
      dividerFabricNormal.dispose()
      tableTopGeometry.dispose()
      ceilingPanelGeometry.dispose()
      contactShadowGeometry.dispose()
      openBenchFrameGeometry.dispose()
      dashboardTextures.forEach((texture) => texture.dispose())
      desktopTexture.dispose()
      laminateTexture.dispose()
      ribbedPanelTexture.dispose()
      ceilingTileTexture.dispose()
      contactShadowTexture.dispose()
    },
    [
      carpet,
      carpetDark,
      carpetHeight,
      carpetHeightDark,
      ceilingPanelGeometry,
      ceilingTileTexture,
      contactShadowGeometry,
      contactShadowTexture,
      coreGeometry,
      dashboardTextures,
      desktopTexture,
      dividerFabricNormal,
      floorGeometry,
      furnitureGeometries,
      laminateTexture,
      openBenchFrameGeometry,
      ribbedPanelTexture,
      ringGeometry,
      roofGeometry,
      tableTopGeometry,
    ],
  )

  return (
    <group
      ref={interiorRootRef}
      name="performance-interior"
      userData={{
        classification: 'DEMO / NO VERIFICADO',
        renderer: 'procedural-presentation',
      }}
    >
      <group name="interior-architecture-base-layer" visible={architectureVisible}>
        <mesh
          geometry={floorGeometry}
          position={[0, -0.02, 0]}
          receiveShadow
          name="presentation-carpet-floor"
        >
          <meshPhysicalMaterial
            map={carpet}
            bumpMap={carpetHeight}
            bumpScale={0.003}
            color={night ? '#8f8a84' : '#e1ddd7'}
            roughness={PBR.CARPET_ROUGHNESS}
            metalness={PBR.CARPET_METALNESS}
            sheen={0.18}
            sheenRoughness={0.9}
            sheenColor={night ? '#4b4742' : '#8e877d'}
            envMapIntensity={0.22}
          />
        </mesh>
        <mesh geometry={ringGeometry} position={[0, 0.015, 0]} receiveShadow>
          <meshPhysicalMaterial
            map={carpetDark}
            bumpMap={carpetHeightDark}
            bumpScale={0.0025}
            color={night ? '#77736f' : PBR.CARPET_DARK_COLOR}
            roughness={PBR.CARPET_ROUGHNESS}
            metalness={PBR.CARPET_METALNESS}
            sheen={0.14}
            sheenRoughness={0.92}
            sheenColor={night ? '#4d4a47' : '#8b857d'}
            envMapIntensity={0.2}
          />
        </mesh>
        <mesh geometry={coreGeometry} position={[0, 0.07, 0]} castShadow receiveShadow>
          <meshPhysicalMaterial
            color={PBR.CORE_COLOR}
            roughness={PBR.CORE_ROUGHNESS}
            metalness={PBR.CORE_METALNESS}
          />
        </mesh>
      </group>

      <group name="interior-annotation-layer" visible={annotationsVisible}>
        <InstanceBatch
          placements={layout.accentPads}
          transparent
          opacity={0.13}
          roughness={0.62}
          depthWrite={false}
          renderOrder={1}
          name="zone-accents"
        />
      </group>

      <group name="interior-architecture-envelope-layer" visible={architectureVisible}>
        <InstanceBatch
          placements={windowGlassPlacements}
          transparent
          opacity={night ? 0.14 : 0.075}
          metalness={PBR.GLASS_METALNESS}
          roughness={PBR.GLASS_ROUGHNESS}
          depthWrite={false}
          side={THREE.FrontSide}
          renderOrder={2}
          clearcoat={0.72}
          clearcoatRoughness={0.16}
          ior={PBR.GLASS_IOR}
          envMapIntensity={0.78}
          name="floor-to-ceiling-glass"
        />
        <InstanceBatch
          placements={layout.windowFrames}
          metalness={PBR.WINDOW_FRAME_METALNESS}
          roughness={PBR.WINDOW_FRAME_ROUGHNESS}
          name="window-mullions-and-rails"
        />
        <InstanceBatch
          placements={layout.windowShades}
          transparent
          opacity={night ? 0.56 : 0.34}
          roughness={PBR.SHADE_FABRIC_ROUGHNESS}
          depthWrite={false}
          side={THREE.DoubleSide}
          renderOrder={3}
          name="roller-shades"
        />
        <InstanceBatch
          placements={layout.windowShadeCassettes}
          metalness={PBR.SHADE_CASSETTE_METALNESS}
          roughness={PBR.SHADE_CASSETTE_ROUGHNESS}
          name="roller-shade-cassettes"
        />

        <InstanceBatch
          placements={layout.structuralColumns}
          primitive="cylinder"
          metalness={0.03}
          roughness={0.92}
          castShadow
          name="exposed-round-structural-columns"
        />

        <InstanceBatch
          placements={officeGlassPlacements}
          transparent
          opacity={night ? 0.22 : 0.14}
          metalness={0}
          roughness={0.18}
          depthWrite={false}
          side={THREE.DoubleSide}
          renderOrder={2}
          clearcoat={0.58}
          clearcoatRoughness={0.2}
          ior={PBR.GLASS_IOR}
          envMapIntensity={0.7}
          name="office-glass"
        />

        <InstanceBatch
          placements={layout.videoWallShells}
          map={ribbedPanelTexture}
          bumpMap={ribbedPanelTexture}
          bumpScale={0.018}
          roughness={PBR.VIDEOWALL_PANEL_ROUGHNESS}
          metalness={PBR.VIDEOWALL_PANEL_METALNESS}
          castShadow
          name="video-wall-shells"
        />
        <InstanceBatch
          placements={layout.videoWallTrims}
          roughness={0.65}
          metalness={0.15}
          name="video-wall-trims"
        />
        <InstanceBatch
          placements={layout.entryDoorFrames}
          map={ribbedPanelTexture}
          bumpMap={ribbedPanelTexture}
          bumpScale={0.018}
          metalness={0}
          roughness={0.82}
          castShadow
          name="core-entry-frame"
        />
        <SlidingEntryDoor leaves={layout.entryDoorLeaves} />
        <InstanceBatch
          placements={layout.entryDoorSensors}
          metalness={0.72}
          roughness={0.3}
          name="sliding-door-presence-sensor"
        />
        {videowallRoomDistanceParts ? (
          <>
            <InstanceBatch
              placements={videowallRuntimePlacements.roomRoots}
              geometry={videowallRoomDistanceParts.casing.geometry}
              material={videowallRoomDistanceParts.casing.material}
              name="approved-room-distance-videowall-casings"
            />
            <InstanceBatch
              placements={videowallRuntimePlacements.roomRoots}
              geometry={videowallRoomDistanceParts.rear.geometry}
              material={videowallRoomDistanceParts.rear.material}
              name="approved-room-distance-videowall-rear-service-volumes"
            />
            <InstanceBatch
              placements={videowallRuntimePlacements.roomRoots}
              geometry={videowallRoomDistanceParts.bracket.geometry}
              material={videowallRoomDistanceParts.bracket.material}
              name="approved-room-distance-videowall-wall-brackets"
            />
            <InstanceBatch
              placements={videowallRuntimePlacements.roomRoots}
              geometry={videowallRoomDistanceParts.indicator.geometry}
              material={videowallRoomDistanceParts.indicator.material}
              name="approved-room-distance-videowall-status-indicators"
            />
          </>
        ) : null}
        <InstanceBatch
          placements={videowallRuntimePlacements.nearBezels}
          metalness={0.22}
          roughness={0.34}
          name="near-procedural-video-wall-bezels"
        />
        {videowallRuntimePlacements.nearScreenGroups.map((placements, variant) => {
          const texture = dashboardTextures[variant]
          if (!texture) return null
          return (
            <InstanceBatch
              key={`near-video-wall-screen-variant-${variant}`}
              placements={placements}
              primitive="box"
              map={texture}
              emissiveMap={texture}
              emissive={night ? '#69b7ff' : '#398fd0'}
              emissiveIntensity={night ? 0.58 : 0.2}
              metalness={0}
              roughness={0.36}
              name={`near-procedural-video-wall-screens-${variant}`}
            />
          )
        })}
        {videowallRuntimePlacements.roomScreenGroups.map((placements, variant) => {
          const texture = dashboardTextures[variant]
          if (!texture) return null
          return (
            <InstanceBatch
              key={`room-video-wall-screen-variant-${variant}`}
              placements={placements}
              primitive="plane"
              map={texture}
              emissiveMap={texture}
              emissive={night ? '#69b7ff' : '#398fd0'}
              emissiveIntensity={night ? 0.58 : 0.2}
              metalness={0}
              roughness={0.36}
              name={`approved-room-distance-video-wall-screens-${variant}`}
            />
          )
        })}
        <InstanceBatch
          placements={layout.heroScreenBackdrops}
          metalness={0.08}
          roughness={0.76}
          castShadow
          name="entry-hero-screen-architectural-backdrop"
        />
        <InstanceBatch
          placements={layout.heroScreenPlinths}
          metalness={0.18}
          roughness={0.58}
          name="entry-hero-screen-plinth"
        />
        <InstanceBatch
          placements={layout.heroScreenFrames}
          metalness={0.12}
          roughness={0.34}
          castShadow
          name="entry-hero-screen-frame"
        />
        <InstanceBatch
          placements={layout.heroScreens}
          map={dashboardTextures[0]}
          emissiveMap={dashboardTextures[0]}
          emissive={night ? '#69b7ff' : '#398fd0'}
          emissiveIntensity={night ? 0.62 : 0.22}
          metalness={0}
          roughness={0.38}
          name="entry-hero-screen"
        />
        {approvedPlantParts ? (
          <>
            <InstanceBatch
              placements={approvedPlantPlacements}
              geometry={approvedPlantParts.foliage.geometry}
              material={approvedPlantParts.foliage.material}
              name="approved-modern-office-plant-foliage"
            />
            <InstanceBatch
              placements={approvedPlantPlacements}
              geometry={approvedPlantParts.planter.geometry}
              material={approvedPlantParts.planter.material}
              name="approved-modern-office-plant-planters"
            />
            <InstanceBatch
              placements={approvedPlantPlacements}
              geometry={approvedPlantParts.soil.geometry}
              material={approvedPlantParts.soil.material}
              name="approved-modern-office-plant-soil"
            />
          </>
        ) : (
          <>
            <InstanceBatch
              placements={layout.heroPlanterPots}
              primitive="cylinder"
              metalness={0.12}
              roughness={0.72}
              name="entry-hero-screen-planters"
            />
            <InstanceBatch
              placements={layout.heroPlantLeaves}
              primitive="sphere"
              metalness={0}
              roughness={0.86}
              name="entry-hero-screen-plant-leaves"
            />
          </>
        )}
      </group>

      <group name="interior-equipment-layer" visible={equipmentVisible}>
        <InstanceBatch
          placements={dividerPlacements}
          normalMap={dividerFabricNormal}
          normalScale={dividerFabricNormalScale}
          roughness={PBR.DIVIDER_ROUGHNESS}
          metalness={PBR.DIVIDER_METALNESS}
          sheen={0.14}
          sheenRoughness={0.9}
          sheenColor="#c5c4a8"
          envMapIntensity={0.28}
          castShadow={castFurnitureShadows}
          name="workstation-acoustic-dividers"
        />
        <InstanceBatch
          placements={deskTopPlacements}
          geometry={tableTopGeometry}
          map={laminateTexture}
          bumpMap={laminateTexture}
          bumpScale={0.006}
          metalness={PBR.DESK_METALNESS}
          roughness={PBR.DESK_ROUGHNESS}
          clearcoat={PBR.DESK_CLEARCOAT}
          clearcoatRoughness={PBR.DESK_CLEARCOAT_ROUGHNESS}
          envMapIntensity={0.34}
          castShadow={castFurnitureShadows}
          name="desk-and-table-tops"
        />
        <InstanceBatch
          placements={openFramePlacements}
          geometry={openBenchFrameGeometry}
          metalness={PBR.PEDESTAL_METALNESS}
          roughness={PBR.PEDESTAL_ROUGHNESS}
          clearcoat={PBR.PEDESTAL_CLEARCOAT}
          clearcoatRoughness={PBR.PEDESTAL_CLEARCOAT_ROUGHNESS}
          envMapIntensity={0.32}
          castShadow={castFurnitureShadows}
          name="open-workstation-frames"
        />
        {experimentalDeskParts ? (
          <>
            <InstanceBatch
              placements={experimentalDeskPlacements}
              geometry={experimentalDeskParts.frame.geometry}
              material={experimentalDeskParts.frame.material}
              castShadow={castFurnitureShadows}
              name="experimental-modular-desk-frames"
            />
            <InstanceBatch
              placements={experimentalDeskPlacements}
              geometry={experimentalDeskParts.laminate.geometry}
              material={experimentalDeskParts.laminate.material}
              castShadow={castFurnitureShadows}
              name="experimental-modular-desk-laminate-tops"
            />
          </>
        ) : null}
        <InstanceBatch
          placements={pedestalPlacements}
          map={laminateTexture}
          bumpMap={laminateTexture}
          bumpScale={0.003}
          metalness={PBR.PEDESTAL_METALNESS}
          roughness={PBR.PEDESTAL_ROUGHNESS}
          clearcoat={PBR.PEDESTAL_CLEARCOAT}
          clearcoatRoughness={PBR.PEDESTAL_CLEARCOAT_ROUGHNESS}
          envMapIntensity={0.3}
          castShadow={castFurnitureShadows}
          name="workstation-storage-pedestals"
        />
        <InstanceBatch
          placements={drawerFrontPlacements}
          roughness={0.46}
          metalness={0}
          clearcoat={0.16}
          clearcoatRoughness={0.42}
          envMapIntensity={0.28}
          name="workstation-storage-drawer-fronts"
        />
        <InstanceBatch
          placements={layout.keyboardBodies}
          roughness={0.62}
          metalness={0.02}
          name="workstation-keyboards"
        />
        <InstanceBatch
          placements={layout.mouseBodies}
          primitive="sphere"
          roughness={0.58}
          metalness={0.02}
          name="workstation-mice"
        />
        <InstanceBatch
          placements={layout.tableLegs}
          primitive="cylinder"
          metalness={0.22}
          roughness={0.5}
          castShadow={castFurnitureShadows}
          name="dining-table-legs"
        />
        <InstanceBatch
          placements={layout.roundTableTops}
          primitive="cylinder"
          metalness={0.15}
          roughness={0.4}
          castShadow={castFurnitureShadows}
          name="round-table-tops"
        />
        <InstanceBatch
          placements={layout.roundPedestals}
          primitive="cylinder"
          metalness={0.4}
          roughness={0.5}
          name="round-table-pedestals"
        />

        {chairI3RoomDistanceParts ? (
          <>
            <SpatialInstanceBatch
              placements={chairI3RoomDistancePlacements}
              geometry={chairI3RoomDistanceParts.frame.geometry}
              material={chairI3RoomDistanceParts.frame.material}
              castShadow={castFurnitureShadows}
              name="approved-room-distance-chair-i3-frames-and-y-spines"
            />
            <SpatialInstanceBatch
              placements={chairI3RoomDistancePlacements}
              geometry={chairI3RoomDistanceParts.suspension.geometry}
              material={chairI3RoomDistanceParts.suspension.material}
              castShadow={castFurnitureShadows}
              name="approved-room-distance-chair-i3-suspension"
            />
            <SpatialInstanceBatch
              placements={chairI3RoomDistancePlacements}
              geometry={chairI3RoomDistanceParts.metal.geometry}
              material={chairI3RoomDistanceParts.metal.material}
              castShadow={castFurnitureShadows}
              name="approved-room-distance-chair-i3-mechanical-metal"
            />
            <SpatialInstanceBatch
              placements={chairI3RoomDistancePlacements}
              geometry={chairI3RoomDistanceParts.rubber.geometry}
              material={chairI3RoomDistanceParts.rubber.material}
              name="approved-room-distance-chair-i3-rubber-and-casters"
            />
          </>
        ) : null}

        {experimentalChairParts ? (
          <>
            <InstanceBatch
              placements={experimentalChairPlacements}
              geometry={experimentalChairParts.frame.geometry}
              material={experimentalChairParts.frame.material}
              castShadow={castFurnitureShadows}
              name="local-review-high-back-chair-frames"
            />
            <InstanceBatch
              placements={experimentalChairPlacements}
              geometry={experimentalChairParts.suspension.geometry}
              material={experimentalChairParts.suspension.material}
              castShadow={castFurnitureShadows}
              name="local-review-high-back-chair-suspension"
            />
            <InstanceBatch
              placements={experimentalChairPlacements}
              geometry={experimentalChairParts.metal.geometry}
              material={experimentalChairParts.metal.material}
              castShadow={castFurnitureShadows}
              name="local-review-high-back-chair-metal"
            />
            <InstanceBatch
              placements={experimentalChairPlacements}
              geometry={experimentalChairParts.casters.geometry}
              material={experimentalChairParts.casters.material}
              name="local-review-high-back-chair-casters"
            />
          </>
        ) : (
          <>
            <InstanceBatch
              placements={chairPolymerPlacements}
              geometry={furnitureGeometries.chair.seat}
              metalness={PBR.CHAIR_ARMREST_METALNESS}
              roughness={PBR.CHAIR_ARMREST_ROUGHNESS}
              clearcoat={0.28}
              clearcoatRoughness={0.38}
              envMapIntensity={0.34}
              castShadow={castFurnitureShadows}
              name="ergonomic-chair-suspension-seat-frames"
            />
            <InstanceBatch
              placements={chairPolymerPlacements}
              geometry={furnitureGeometries.chair.frame}
              metalness={PBR.CHAIR_ARMREST_METALNESS}
              roughness={PBR.CHAIR_ARMREST_ROUGHNESS}
              clearcoat={0.22}
              clearcoatRoughness={0.42}
              envMapIntensity={0.32}
              castShadow={castFurnitureShadows}
              name="ergonomic-chair-back-frames"
            />
            <InstanceBatch
              placements={chairMeshPlacements}
              geometry={furnitureGeometries.chair.mesh}
              depthWrite
              side={THREE.DoubleSide}
              forceSinglePass
              roughness={PBR.CHAIR_MESH_ROUGHNESS}
              sheen={0.08}
              sheenRoughness={0.92}
              sheenColor="#454b52"
              envMapIntensity={0.14}
              castShadow={castFurnitureShadows}
              name="continuous-chair-seat-and-back-mesh"
            />
            <InstanceBatch
              placements={chairPolymerPlacements}
              geometry={furnitureGeometries.chair.arms}
              metalness={PBR.CHAIR_ARMREST_METALNESS}
              roughness={PBR.CHAIR_ARMREST_ROUGHNESS}
              clearcoat={0.26}
              clearcoatRoughness={0.38}
              envMapIntensity={0.34}
              castShadow={castFurnitureShadows}
              name="ergonomic-chair-armrests"
            />
            <InstanceBatch
              placements={chairMetalPlacements}
              geometry={furnitureGeometries.chair.column}
              metalness={PBR.CHAIR_BASE_METALNESS}
              roughness={PBR.CHAIR_BASE_ROUGHNESS}
              envMapIntensity={0.22}
              name="chair-stems"
            />
            <InstanceBatch
              placements={chairMetalPlacements}
              geometry={furnitureGeometries.chair.base}
              metalness={PBR.CHAIR_BASE_METALNESS}
              roughness={PBR.CHAIR_BASE_ROUGHNESS}
              envMapIntensity={0.22}
              castShadow={castFurnitureShadows}
              name="five-spoke-chair-bases"
            />
            {furnitureDetail === 'full' ? (
              <InstanceBatch
                placements={chairCasterPlacements}
                geometry={furnitureGeometries.chair.casters}
                metalness={0}
                roughness={0.72}
                name="chair-casters"
              />
            ) : null}
          </>
        )}

        {experimentalMonitorParts ? (
          <>
            <InstanceBatch
              placements={experimentalMonitorPlacements}
              geometry={experimentalMonitorParts.frame.geometry}
              material={experimentalMonitorParts.frame.material}
              castShadow={castFurnitureShadows}
              name="experimental-curved-monitor-frames"
            />
            <InstanceBatch
              placements={experimentalMonitorPlacements}
              geometry={experimentalMonitorParts.screen.geometry}
              material={experimentalMonitorParts.screen.material}
              name="experimental-curved-monitor-screens"
            />
            <InstanceBatch
              placements={experimentalMonitorPlacements}
              geometry={experimentalMonitorParts.stand.geometry}
              material={experimentalMonitorParts.stand.material}
              castShadow={castFurnitureShadows}
              name="experimental-monitor-support-and-bases"
            />
            {experimentalMonitorParts.detail ? (
              <InstanceBatch
                placements={experimentalMonitorPlacements}
                geometry={experimentalMonitorParts.detail.geometry}
                material={experimentalMonitorParts.detail.material}
                name="experimental-monitor-rubber-details"
              />
            ) : null}
          </>
        ) : (
          <>
            <InstanceBatch
              placements={monitorShellPlacements}
              geometry={furnitureGeometries.monitor.shell}
              metalness={PBR.MONITOR_FRAME_METALNESS}
              roughness={PBR.MONITOR_FRAME_ROUGHNESS}
              clearcoat={0.34}
              clearcoatRoughness={0.24}
              envMapIntensity={0.82}
              castShadow={castFurnitureShadows}
              name="curved-monitor-frames"
            />
            <InstanceBatch
              placements={monitorScreenPlacements}
              geometry={furnitureGeometries.monitor.screen}
              side={THREE.FrontSide}
              map={desktopTexture}
              emissiveMap={desktopTexture}
              emissive={night ? '#76a9c7' : '#31566c'}
              emissiveIntensity={night ? 0.3 : 0.13}
              metalness={0}
              roughness={0.16}
              clearcoat={0.26}
              clearcoatRoughness={0.14}
              envMapIntensity={0.52}
              name="curved-ultrawide-screens"
            />
            <InstanceBatch
              placements={monitorStandPlacements}
              geometry={furnitureGeometries.monitor.stand}
              metalness={PBR.MONITOR_STAND_METALNESS}
              roughness={PBR.MONITOR_STAND_ROUGHNESS}
              envMapIntensity={0.92}
              castShadow={castFurnitureShadows}
              name="monitor-support-and-bases"
            />
          </>
        )}

        <InstanceBatch
          placements={contactShadowPlacements}
          geometry={contactShadowGeometry}
          alphaMap={contactShadowTexture}
          transparent
          opacity={night ? 0.54 : 0.46}
          depthWrite={false}
          side={THREE.DoubleSide}
          forceSinglePass
          receiveShadow={false}
          renderOrder={1}
          roughness={1}
          name="instanced-furniture-contact-shadows"
        />
      </group>

      {roof ? (
        <group name="technical-ceiling" visible={architectureVisible}>
          <mesh geometry={roofGeometry} position={[0, mmToMeters(doc.alturaLibre) + 0.1, 0]}>
            <meshPhysicalMaterial
              color={night ? PBR.CEILING_RECESS_NIGHT : PBR.CEILING_RECESS_DAY}
              roughness={PBR.CEILING_ROUGHNESS}
              metalness={PBR.CEILING_METALNESS}
              envMapIntensity={0.12}
              side={THREE.DoubleSide}
            />
          </mesh>
          <InstanceBatch
            placements={ceilingPanelPlacements}
            geometry={ceilingPanelGeometry}
            map={ceilingTileTexture}
            metalness={PBR.CEILING_METALNESS}
            roughness={PBR.CEILING_ROUGHNESS}
            envMapIntensity={0.14}
            name="technical-ceiling-panels"
          />
          <InstanceBatch
            placements={layout.ceilingLights}
            emissive={night ? PBR.LUMINAIRE_EMISSIVE_NIGHT : PBR.LUMINAIRE_EMISSIVE_DAY}
            emissiveIntensity={night ? PBR.LUMINAIRE_INTENSITY_NIGHT : PBR.LUMINAIRE_INTENSITY_DAY}
            roughness={0.2}
            name="technical-ceiling-luminaires"
          />
          <InstanceBatch
            placements={layout.ceilingVents}
            metalness={0.24}
            roughness={0.7}
            name="technical-ceiling-return-air-vents"
          />
        </group>
      ) : null}
    </group>
  )
}
