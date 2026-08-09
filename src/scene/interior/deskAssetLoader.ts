import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import {
  DESK_ASSET_EXCLUDED_MATERIAL_NAMES,
  DESK_ASSET_EXCLUDED_NODE_NAMES,
  type DeskAssetDefinition,
  type DeskAssetPartKey,
} from './deskAsset'
import type { Vec3 } from './performanceInteriorLayout'

export interface DeskAssetPart {
  geometry: THREE.BufferGeometry
  material: THREE.Material
}

export type DeskAssetParts = Record<DeskAssetPartKey, DeskAssetPart>

interface DeskAssetBounds {
  min: readonly [number, number, number]
  max: readonly [number, number, number]
}

export function hasExpectedDeskAssetBounds(
  bounds: DeskAssetBounds,
  expected: DeskAssetBounds,
  toleranceM = 0.002,
): boolean {
  return (['min', 'max'] as const).every((edge) =>
    bounds[edge].every(
      (value, axis) =>
        Number.isFinite(value) && Math.abs(value - expected[edge][axis]!) <= toleranceM,
    ),
  )
}

function disposeLoadedDeskScene(scene: THREE.Object3D) {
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

export function disposeDeskAssetParts(parts: DeskAssetParts) {
  Object.values(parts).forEach(({ geometry, material }) => {
    geometry.dispose()
    material.dispose()
  })
}

function extractDeskAssetParts(
  scene: THREE.Object3D,
  definition: DeskAssetDefinition,
): DeskAssetParts {
  scene.updateMatrixWorld(true)
  const sceneBox = new THREE.Box3().setFromObject(scene)
  const bounds: DeskAssetBounds = {
    min: sceneBox.min.toArray() as Vec3,
    max: sceneBox.max.toArray() as Vec3,
  }
  if (!hasExpectedDeskAssetBounds(bounds, definition.expectedBounds)) {
    throw new Error('Experimental desk GLB bounds do not match the inspected room-distance asset')
  }

  const meshes: THREE.Mesh[] = []
  scene.traverse((object) => {
    if (object instanceof THREE.Mesh) meshes.push(object)
  })
  if (meshes.length !== 4) {
    throw new Error('Experimental desk GLB must contain exactly four semantic meshes')
  }

  const expectedExport = {
    ...Object.fromEntries(
      Object.keys(definition.nodeNames).map((key) => [
        definition.nodeNames[key as DeskAssetPartKey],
        definition.materialNames[key as DeskAssetPartKey],
      ]),
    ),
    [DESK_ASSET_EXCLUDED_NODE_NAMES.divider]: DESK_ASSET_EXCLUDED_MATERIAL_NAMES.divider,
    [DESK_ASSET_EXCLUDED_NODE_NAMES.pedestal]: DESK_ASSET_EXCLUDED_MATERIAL_NAMES.pedestal,
  }

  for (const [nodeName, materialName] of Object.entries(expectedExport)) {
    const mesh = meshes.find((candidate) => candidate.name === nodeName)
    if (!mesh || Array.isArray(mesh.material) || mesh.material.name !== materialName) {
      throw new Error(`Experimental desk GLB semantic export mismatch: ${nodeName}`)
    }
  }

  const clonePart = (key: DeskAssetPartKey): DeskAssetPart => {
    const mesh = meshes.find((candidate) => candidate.name === definition.nodeNames[key])
    if (!mesh || Array.isArray(mesh.material)) {
      throw new Error(`Experimental desk GLB is missing runtime mesh ${key}`)
    }
    const geometry = mesh.geometry.clone()
    geometry.applyMatrix4(mesh.matrixWorld)
    geometry.computeBoundingBox()
    geometry.computeBoundingSphere()
    return { geometry, material: mesh.material.clone() }
  }

  return {
    frame: clonePart('frame'),
    laminate: clonePart('laminate'),
  }
}

export async function loadDeskAssetParts(
  definition: DeskAssetDefinition,
): Promise<DeskAssetParts> {
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
  const gltf = await loader.loadAsync(definition.assetUrl)
  try {
    return extractDeskAssetParts(gltf.scene, definition)
  } finally {
    disposeLoadedDeskScene(gltf.scene)
  }
}
