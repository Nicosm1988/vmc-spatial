import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import type { Vec3 } from './performanceInteriorLayout'
import {
  VIDEOWALL_ASSET_MATERIAL_NAMES,
  VIDEOWALL_ASSET_NODE_NAMES,
  VIDEOWALL_RUNTIME_PHYSICAL_PARTS,
  VIDEOWALL_RUNTIME_PHYSICAL_TRIANGLES,
  type VideowallAssetDefinition,
  type VideowallAssetPartKey,
} from './videowallAsset'

export const VIDEOWALL_ASSET_EXPECTED_LOCAL_BOUNDS = {
  min: [-0.6075, -0.346, -0.05],
  max: [0.6075, 0.346, 0.071],
} as const satisfies { min: Vec3; max: Vec3 }

export interface VideowallAssetPart {
  geometry: THREE.BufferGeometry
  material: THREE.Material
}

export type VideowallAssetParts = Record<VideowallAssetPartKey, VideowallAssetPart>

interface VideowallAssetBounds {
  min: Vec3
  max: Vec3
}

export function hasExpectedVideowallAssetBounds(
  bounds: VideowallAssetBounds,
  toleranceM = 0.002,
): boolean {
  return (['min', 'max'] as const).every((edge) =>
    bounds[edge].every(
      (value, axis) =>
        Number.isFinite(value) &&
        Math.abs(value - VIDEOWALL_ASSET_EXPECTED_LOCAL_BOUNDS[edge][axis]!) <= toleranceM,
    ),
  )
}

function disposeMaterialTextures(material: THREE.Material, disposed: Set<THREE.Texture>) {
  Object.values(material).forEach((value) => {
    if (!(value instanceof THREE.Texture) || disposed.has(value)) return
    disposed.add(value)
    value.dispose()
  })
}

export function disposeVideowallAssetParts(parts: VideowallAssetParts) {
  const textures = new Set<THREE.Texture>()
  Object.values(parts).forEach(({ geometry, material }) => {
    geometry.dispose()
    disposeMaterialTextures(material, textures)
    material.dispose()
  })
}

function disposeLoadedVideowallScene(scene: THREE.Object3D) {
  const geometries = new Set<THREE.BufferGeometry>()
  const materials = new Set<THREE.Material>()
  const textures = new Set<THREE.Texture>()

  scene.traverse((object) => {
    if (!(object instanceof THREE.Mesh)) return
    geometries.add(object.geometry)
    const meshMaterials = Array.isArray(object.material) ? object.material : [object.material]
    meshMaterials.forEach((material) => materials.add(material))
  })

  geometries.forEach((geometry) => geometry.dispose())
  materials.forEach((material) => {
    disposeMaterialTextures(material, textures)
    material.dispose()
  })
}

export function extractVideowallAssetParts(scene: THREE.Object3D): VideowallAssetParts {
  scene.updateMatrixWorld(true)
  const sceneBox = new THREE.Box3().setFromObject(scene)
  const bounds: VideowallAssetBounds = {
    min: [sceneBox.min.x, sceneBox.min.y, sceneBox.min.z],
    max: [sceneBox.max.x, sceneBox.max.y, sceneBox.max.z],
  }
  if (!hasExpectedVideowallAssetBounds(bounds)) {
    throw new Error('Videowall LOD2 bounds do not match the inspected candidate')
  }

  const meshes: THREE.Mesh[] = []
  scene.traverse((object) => {
    if (object instanceof THREE.Mesh) meshes.push(object)
  })
  if (meshes.length !== 4) {
    throw new Error('Videowall runtime LOD2 must contain exactly four physical meshes')
  }
  const triangles = meshes.reduce((total, mesh) => {
    const elements =
      mesh.geometry.index?.count ?? mesh.geometry.getAttribute('position')?.count ?? 0
    return total + Math.floor(elements / 3)
  }, 0)
  if (triangles !== VIDEOWALL_RUNTIME_PHYSICAL_TRIANGLES) {
    throw new Error(
      `Videowall runtime LOD2 must contain exactly ${VIDEOWALL_RUNTIME_PHYSICAL_TRIANGLES} triangles`,
    )
  }
  if (
    meshes.some((mesh) => {
      const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material]
      return materials.some((material) =>
        Object.values(material).some((value) => value instanceof THREE.Texture),
      )
    })
  ) {
    throw new Error('Videowall runtime LOD2 physical derivative must remain texture-free')
  }

  const clonePart = (key: VideowallAssetPartKey): VideowallAssetPart => {
    const mesh = meshes.find((candidate) => candidate.name === VIDEOWALL_ASSET_NODE_NAMES[key])
    if (!mesh || Array.isArray(mesh.material)) {
      throw new Error(`Videowall LOD2 is missing semantic mesh ${key}`)
    }
    if (mesh.material.name !== VIDEOWALL_ASSET_MATERIAL_NAMES[key]) {
      throw new Error(`Videowall LOD2 material does not match semantic mesh ${key}`)
    }
    const geometry = mesh.geometry.clone()
    geometry.applyMatrix4(mesh.matrixWorld)
    geometry.computeBoundingBox()
    geometry.computeBoundingSphere()
    return { geometry, material: mesh.material.clone() }
  }

  return Object.fromEntries(
    VIDEOWALL_RUNTIME_PHYSICAL_PARTS.map((key) => [key, clonePart(key)]),
  ) as VideowallAssetParts
}

export async function loadVideowallAssetParts(
  definition: VideowallAssetDefinition,
): Promise<VideowallAssetParts> {
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
  const gltf = await loader.loadAsync(definition.assetUrl)
  try {
    return extractVideowallAssetParts(gltf.scene)
  } finally {
    disposeLoadedVideowallScene(gltf.scene)
  }
}
