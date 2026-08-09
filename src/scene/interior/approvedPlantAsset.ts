import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import type { Vec3 } from './performanceInteriorLayout'
import { AssetRegistry, publicAssetUrl } from '../assets/AssetRegistry'

const approvedPlantAsset = AssetRegistry.models.VMC_PLANT_MODERN_POT_CC0_01_LOD3
if (
  approvedPlantAsset.state !== 'approved' ||
  !approvedPlantAsset.enabled ||
  approvedPlantAsset.paths.runtime === null
) {
  throw new Error('VMC_PLANT_MODERN_POT_CC0_01_LOD3 must remain an enabled approved asset')
}
const APPROVED_PLANT_URL = publicAssetUrl(approvedPlantAsset.paths.runtime)

export const PLANT_ASSET_EXPECTED_BOUNDS = {
  min: [-0.39666, 0, -0.420313],
  max: [0.304497, 0.841232, 0.223658],
} as const satisfies { min: Vec3; max: Vec3 }

const PLANT_ASSET_NODE_NAMES = {
  foliage: 'VMC_PLANT_MODERN_POT_CC0_01_FOLIAGE',
  planter: 'VMC_PLANT_MODERN_POT_CC0_01_PLANTER',
  soil: 'VMC_PLANT_MODERN_POT_CC0_01_SOIL',
} as const

const PLANT_ASSET_MATERIAL_NAMES = {
  foliage: 'potted_plant_02_leaves',
  planter: 'MAT_PLANTER_CHARCOAL_CERAMIC',
  soil: 'MAT_PLANT_SOIL_DARK',
} as const

type ApprovedPlantPartKey = keyof typeof PLANT_ASSET_NODE_NAMES

export interface ApprovedPlantPart {
  geometry: THREE.BufferGeometry
  material: THREE.Material
}

export type ApprovedPlantParts = Record<ApprovedPlantPartKey, ApprovedPlantPart>

interface PlantAssetBounds {
  min: Vec3
  max: Vec3
}

export function hasExpectedPlantAssetBounds(
  bounds: PlantAssetBounds,
  toleranceM = 0.002,
): boolean {
  return (['min', 'max'] as const).every((edge) =>
    bounds[edge].every(
      (value, axis) =>
        Number.isFinite(value) &&
        Math.abs(value - PLANT_ASSET_EXPECTED_BOUNDS[edge][axis]!) <= toleranceM,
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

function cloneMaterialWithTextures(material: THREE.Material) {
  const clone = material.clone()
  Object.entries(material).forEach(([key, value]) => {
    if (value instanceof THREE.Texture) {
      Object.assign(clone, { [key]: value.clone() })
    }
  })
  clone.needsUpdate = true
  return clone
}

export function disposeApprovedPlantParts(parts: ApprovedPlantParts) {
  const textures = new Set<THREE.Texture>()
  Object.values(parts).forEach(({ geometry, material }) => {
    geometry.dispose()
    disposeMaterialTextures(material, textures)
    material.dispose()
  })
}

function disposeLoadedPlantScene(scene: THREE.Object3D) {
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

function extractApprovedPlantParts(scene: THREE.Object3D): ApprovedPlantParts {
  scene.updateMatrixWorld(true)
  const sceneBox = new THREE.Box3().setFromObject(scene)
  const bounds: PlantAssetBounds = {
    min: [sceneBox.min.x, sceneBox.min.y, sceneBox.min.z],
    max: [sceneBox.max.x, sceneBox.max.y, sceneBox.max.z],
  }
  if (!hasExpectedPlantAssetBounds(bounds)) {
    throw new Error('Approved plant GLB bounds do not match its reviewed runtime contract')
  }

  const meshes: THREE.Mesh[] = []
  scene.traverse((object) => {
    if (object instanceof THREE.Mesh) meshes.push(object)
  })
  if (meshes.length !== 3) {
    throw new Error('Approved plant GLB must contain exactly three semantic meshes')
  }

  const clonePart = (key: ApprovedPlantPartKey): ApprovedPlantPart => {
    const mesh = meshes.find((candidate) => candidate.name === PLANT_ASSET_NODE_NAMES[key])
    if (!mesh || Array.isArray(mesh.material)) {
      throw new Error(`Approved plant GLB is missing semantic mesh ${key}`)
    }
    if (mesh.material.name !== PLANT_ASSET_MATERIAL_NAMES[key]) {
      throw new Error(`Approved plant GLB material does not match semantic mesh ${key}`)
    }
    const geometry = mesh.geometry.clone()
    geometry.applyMatrix4(mesh.matrixWorld)
    geometry.computeBoundingBox()
    geometry.computeBoundingSphere()
    return { geometry, material: cloneMaterialWithTextures(mesh.material) }
  }

  return {
    foliage: clonePart('foliage'),
    planter: clonePart('planter'),
    soil: clonePart('soil'),
  }
}

export async function loadApprovedPlantParts(): Promise<ApprovedPlantParts> {
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
  const gltf = await loader.loadAsync(APPROVED_PLANT_URL)
  try {
    return extractApprovedPlantParts(gltf.scene)
  } finally {
    disposeLoadedPlantScene(gltf.scene)
  }
}
