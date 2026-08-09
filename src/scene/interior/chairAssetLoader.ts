import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import type { Vec3 } from './performanceInteriorLayout'
import type { ChairI3AssetDefinition } from './chairAsset'

export const CHAIR_I3_LOD2_EXPECTED_LOCAL_BOUNDS = {
  min: [-0.333972, 0, -0.290557],
  max: [0.330898, 1.247834, 0.349227],
} as const satisfies { min: Vec3; max: Vec3 }

export const CHAIR_I3_LOD2_NODE_NAMES = {
  frame: 'VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD2_FRAME_POLYMER_Y',
  suspension: 'VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD2_SUSPENSION_MEMBRANE',
  metal: 'VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD2_MECHANICAL_METAL',
  rubber: 'VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD2_RUBBER',
} as const

export const CHAIR_I3_LOD2_MATERIAL_NAMES = {
  frame: 'MAT_VMC_CHAIR_I3_FRAME_POLYMER_Y',
  suspension: 'MAT_VMC_CHAIR_I3_SUSPENSION_WEAVE',
  metal: 'MAT_VMC_CHAIR_I3_MECHANICAL_METAL',
  rubber: 'MAT_VMC_CHAIR_I3_RUBBER',
} as const

export const CHAIR_I3_SUSPENSION_ROOM_OPACITY = 0.72

export type ChairI3AssetPartKey = keyof typeof CHAIR_I3_LOD2_NODE_NAMES

export interface ChairI3AssetPart {
  geometry: THREE.BufferGeometry
  material: THREE.Material
}

export type ChairI3AssetParts = Record<ChairI3AssetPartKey, ChairI3AssetPart>

interface ChairI3AssetBounds {
  min: Vec3
  max: Vec3
}

export function hasExpectedChairI3AssetBounds(
  bounds: ChairI3AssetBounds,
  toleranceM = 0.002,
): boolean {
  return (['min', 'max'] as const).every((edge) =>
    bounds[edge].every(
      (value, axis) =>
        Number.isFinite(value) &&
        Math.abs(value - CHAIR_I3_LOD2_EXPECTED_LOCAL_BOUNDS[edge][axis]!) <= toleranceM,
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

export function disposeChairI3AssetParts(parts: ChairI3AssetParts) {
  const textures = new Set<THREE.Texture>()
  Object.values(parts).forEach(({ geometry, material }) => {
    geometry.dispose()
    disposeMaterialTextures(material, textures)
    material.dispose()
  })
}

function disposeLoadedChairI3Scene(scene: THREE.Object3D) {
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

export function extractChairI3AssetParts(scene: THREE.Object3D): ChairI3AssetParts {
  scene.updateMatrixWorld(true)
  const sceneBox = new THREE.Box3().setFromObject(scene)
  const bounds: ChairI3AssetBounds = {
    min: [sceneBox.min.x, sceneBox.min.y, sceneBox.min.z],
    max: [sceneBox.max.x, sceneBox.max.y, sceneBox.max.z],
  }
  if (!hasExpectedChairI3AssetBounds(bounds)) {
    throw new Error('Chair I3 LOD2 bounds do not match the inspected candidate')
  }

  const meshes: THREE.Mesh[] = []
  scene.traverse((object) => {
    if (object instanceof THREE.Mesh) meshes.push(object)
  })
  if (meshes.length !== 4) {
    throw new Error('Chair I3 LOD2 must contain exactly four semantic meshes')
  }

  const clonePart = (key: ChairI3AssetPartKey): ChairI3AssetPart => {
    const mesh = meshes.find((candidate) => candidate.name === CHAIR_I3_LOD2_NODE_NAMES[key])
    if (!mesh || Array.isArray(mesh.material)) {
      throw new Error(`Chair I3 LOD2 is missing semantic mesh ${key}`)
    }
    if (mesh.material.name !== CHAIR_I3_LOD2_MATERIAL_NAMES[key]) {
      throw new Error(`Chair I3 LOD2 material does not match semantic mesh ${key}`)
    }
    const geometry = mesh.geometry.clone()
    geometry.applyMatrix4(mesh.matrixWorld)
    geometry.computeBoundingBox()
    geometry.computeBoundingSphere()
    const material = mesh.material.clone()
    if (key === 'suspension' && material instanceof THREE.MeshStandardMaterial) {
      // The authored binary weave mask aliases into bright stippling against
      // white desks after minification. At room distance the normal map keeps
      // the weave response while uniform transmission restores a continuous,
      // lightly see-through membrane instead of a leather-like opaque slab.
      material.map = null
      material.alphaMap = null
      material.alphaTest = 0
      material.transparent = true
      material.opacity = CHAIR_I3_SUSPENSION_ROOM_OPACITY
      material.depthWrite = true
      material.side = THREE.FrontSide
      material.needsUpdate = true
    }
    return { geometry, material }
  }

  return {
    frame: clonePart('frame'),
    suspension: clonePart('suspension'),
    metal: clonePart('metal'),
    rubber: clonePart('rubber'),
  }
}

export async function loadChairI3AssetParts(
  definition: ChairI3AssetDefinition,
): Promise<ChairI3AssetParts> {
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
  const gltf = await loader.loadAsync(definition.assetUrl)
  try {
    return extractChairI3AssetParts(gltf.scene)
  } finally {
    disposeLoadedChairI3Scene(gltf.scene)
  }
}
