import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import type { Vec3 } from './performanceInteriorLayout'

/**
 * This whole module is dynamically imported behind import.meta.env.DEV.
 * The unapproved working GLB path and its semantic contract must not appear in
 * a production chunk until distribution is explicitly approved.
 */
const LOCAL_REVIEW_CHAIR_URL =
  '/blender/exports/VMC_CHAIR_HIGH_BACK_DEMO_01_LOD2.working.glb'

export const CHAIR_ASSET_EXPECTED_LOCAL_BOUNDS = {
  min: [-0.3515, -0.49, -0.357713],
  max: [0.3515, 0.751, 0.308],
} as const satisfies { min: Vec3; max: Vec3 }

const CHAIR_ASSET_NODE_NAMES = {
  casters: 'VMC_CHAIR_HIGH_BACK_DEMO_01_LOD2_CHAIR_CASTER_RUBBER',
  metal: 'VMC_CHAIR_HIGH_BACK_DEMO_01_LOD2_CHAIR_DARK_METAL',
  frame: 'VMC_CHAIR_HIGH_BACK_DEMO_01_LOD2_CHAIR_FRAME_BLACK_POLYMER',
  suspension: 'VMC_CHAIR_HIGH_BACK_DEMO_01_LOD2_CHAIR_SUSPENSION_MESH',
} as const

const CHAIR_ASSET_MATERIAL_NAMES = {
  casters: 'MAT_CHAIR_CASTER_RUBBER',
  metal: 'MAT_CHAIR_DARK_METAL',
  frame: 'MAT_CHAIR_FRAME_BLACK_POLYMER',
  suspension: 'MAT_CHAIR_SUSPENSION_MESH',
} as const

type LocalReviewChairPartKey = keyof typeof CHAIR_ASSET_NODE_NAMES

export interface LocalReviewChairPart {
  geometry: THREE.BufferGeometry
  material: THREE.Material
}

export type LocalReviewChairParts = Record<LocalReviewChairPartKey, LocalReviewChairPart>

interface ChairAssetBounds {
  min: Vec3
  max: Vec3
}

export function hasExpectedChairAssetBounds(
  bounds: ChairAssetBounds,
  toleranceM = 0.002,
): boolean {
  return (['min', 'max'] as const).every((edge) =>
    bounds[edge].every(
      (value, axis) =>
        Number.isFinite(value) &&
        Math.abs(value - CHAIR_ASSET_EXPECTED_LOCAL_BOUNDS[edge][axis]!) <= toleranceM,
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

export function disposeLocalReviewChairParts(parts: LocalReviewChairParts) {
  const textures = new Set<THREE.Texture>()
  Object.values(parts).forEach(({ geometry, material }) => {
    geometry.dispose()
    disposeMaterialTextures(material, textures)
    material.dispose()
  })
}

function disposeLoadedChairScene(scene: THREE.Object3D) {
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

function extractLocalReviewChairParts(scene: THREE.Object3D): LocalReviewChairParts {
  scene.updateMatrixWorld(true)
  const sceneBox = new THREE.Box3().setFromObject(scene)
  const bounds: ChairAssetBounds = {
    min: [sceneBox.min.x, sceneBox.min.y, sceneBox.min.z],
    max: [sceneBox.max.x, sceneBox.max.y, sceneBox.max.z],
  }
  if (!hasExpectedChairAssetBounds(bounds)) {
    throw new Error('Local chair review GLB bounds do not match the inspected candidate')
  }

  const meshes: THREE.Mesh[] = []
  scene.traverse((object) => {
    if (object instanceof THREE.Mesh) meshes.push(object)
  })
  if (meshes.length !== 4) {
    throw new Error('Local chair review GLB must contain exactly four meshes')
  }

  const clonePart = (key: LocalReviewChairPartKey): LocalReviewChairPart => {
    const mesh = meshes.find((candidate) => candidate.name === CHAIR_ASSET_NODE_NAMES[key])
    if (!mesh || Array.isArray(mesh.material)) {
      throw new Error(`Local chair review GLB is missing semantic mesh ${key}`)
    }
    if (mesh.material.name !== CHAIR_ASSET_MATERIAL_NAMES[key]) {
      throw new Error(`Local chair review GLB material does not match semantic mesh ${key}`)
    }
    const geometry = mesh.geometry.clone()
    geometry.applyMatrix4(mesh.matrixWorld)
    geometry.computeBoundingBox()
    geometry.computeBoundingSphere()
    return { geometry, material: mesh.material.clone() }
  }

  return {
    casters: clonePart('casters'),
    metal: clonePart('metal'),
    frame: clonePart('frame'),
    suspension: clonePart('suspension'),
  }
}

export async function loadLocalReviewChairParts(): Promise<LocalReviewChairParts> {
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
  const gltf = await loader.loadAsync(LOCAL_REVIEW_CHAIR_URL)
  try {
    return extractLocalReviewChairParts(gltf.scene)
  } finally {
    disposeLoadedChairScene(gltf.scene)
  }
}
