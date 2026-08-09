#!/usr/bin/env node

import { createHash } from 'node:crypto'
import { copyFile, mkdir, readFile, writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'
import { NodeIO } from '@gltf-transform/core'
import { ALL_EXTENSIONS } from '@gltf-transform/extensions'
import { dedup, getBounds, meshopt, prune } from '@gltf-transform/functions'
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer'

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..')

const chair = {
  source: resolve(repoRoot, 'blender/exports/VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD2.working.glb'),
  runtime: resolve(
    repoRoot,
    'public/assets/approved/models/vmc-chair-hybrid-hardsurface-01-i3-lod2.glb',
  ),
  expectedSha256: 'dd5b998ae4643675e1c625066b456614fd887f7e3834474e4f8b0c259a3e2130',
}

const videowall = {
  source: resolve(repoRoot, 'blender/exports/VMC_VIDEOWALL_HORIZONTAL_55_01_LOD2.working.glb'),
  runtime: resolve(
    repoRoot,
    'public/assets/approved/models/vmc-videowall-horizontal-55-01-lod2-physical.glb',
  ),
  report: resolve(
    repoRoot,
    'blender/exports/VMC_VIDEOWALL_HORIZONTAL_55_01_LOD2_RUNTIME_PHYSICAL_validation.json',
  ),
  sourceSha256: '73ce5905cfe43f9850cc0b3cbf4dd16a745640ee2818503214192f00b177f51c',
  glassNode: 'VIDEOWALL_ACTIVE_GLASS',
  physicalNodes: [
    'VIDEOWALL_OUTER_CASING',
    'VIDEOWALL_REAR_SILHOUETTE',
    'VIDEOWALL_STATUS_INDICATOR',
    'VIDEOWALL_WALL_BRACKET_LOD2',
  ],
  physicalMaterials: [
    'MAT_VIDEOWALL_SHELL_BLACK_POLYMER',
    'MAT_VIDEOWALL_REAR_MATTE',
    'MAT_VIDEOWALL_INDICATOR',
    'MAT_VIDEOWALL_BRACKET_METAL',
  ],
}

function sha256(bytes) {
  return createHash('sha256').update(bytes).digest('hex')
}

function triangleCount(document) {
  return document
    .getRoot()
    .listMeshes()
    .flatMap((mesh) => mesh.listPrimitives())
    .reduce((total, primitive) => {
      const accessor = primitive.getIndices() ?? primitive.getAttribute('POSITION')
      return total + Math.floor((accessor?.getCount() ?? 0) / 3)
    }, 0)
}

function assertClose(actual, expected, tolerance, label) {
  if (
    actual.length !== expected.length ||
    actual.some((value, index) => Math.abs(value - expected[index]) > tolerance)
  ) {
    throw new Error(`${label} mismatch: ${JSON.stringify(actual)}`)
  }
}

async function promoteChair() {
  const sourceBytes = await readFile(chair.source)
  const sourceSha256 = sha256(sourceBytes)
  if (sourceSha256 !== chair.expectedSha256) {
    throw new Error(`Chair source hash mismatch: ${sourceSha256}`)
  }

  await mkdir(dirname(chair.runtime), { recursive: true })
  await copyFile(chair.source, chair.runtime)
  const runtimeSha256 = sha256(await readFile(chair.runtime))
  if (runtimeSha256 !== chair.expectedSha256) {
    throw new Error(`Chair runtime hash mismatch after copy: ${runtimeSha256}`)
  }
}

async function buildVideowallPhysicalDerivative() {
  const sourceBytes = await readFile(videowall.source)
  const sourceSha256 = sha256(sourceBytes)
  if (sourceSha256 !== videowall.sourceSha256) {
    throw new Error(`Videowall source hash mismatch: ${sourceSha256}`)
  }

  await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready])
  const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
    'meshopt.decoder': MeshoptDecoder,
    'meshopt.encoder': MeshoptEncoder,
  })
  const document = await io.read(videowall.source)
  const root = document.getRoot()
  const glassNodes = root
    .listNodes()
    .filter((node) => node.getName() === videowall.glassNode && node.getMesh())
  if (glassNodes.length !== 1) {
    throw new Error(`Expected one ${videowall.glassNode} node, found ${glassNodes.length}`)
  }
  glassNodes[0].dispose()

  await document.transform(
    dedup(),
    prune({ keepAttributes: false, keepExtras: false }),
    meshopt({ encoder: MeshoptEncoder, level: 'high' }),
  )

  const meshNodes = root.listNodes().filter((node) => node.getMesh())
  const nodeNames = meshNodes.map((node) => node.getName()).sort()
  const materialNames = root
    .listMaterials()
    .map((material) => material.getName())
    .sort()
  const triangles = triangleCount(document)
  const scene = root.listScenes()[0]
  if (!scene) throw new Error('Videowall derivative has no scene')
  const bounds = getBounds(scene)

  if (meshNodes.length !== 4 || root.listMeshes().length !== 4) {
    throw new Error('Videowall derivative must contain exactly four physical meshes')
  }
  if (triangles !== 72) {
    throw new Error(`Videowall derivative must contain exactly 72 triangles, found ${triangles}`)
  }
  if (root.listTextures().length !== 0 || root.listMaterials().length !== 4) {
    throw new Error('Videowall derivative must contain four untextured physical materials')
  }
  if (JSON.stringify(nodeNames) !== JSON.stringify([...videowall.physicalNodes].sort())) {
    throw new Error(`Videowall derivative semantic nodes drifted: ${JSON.stringify(nodeNames)}`)
  }
  if (JSON.stringify(materialNames) !== JSON.stringify([...videowall.physicalMaterials].sort())) {
    throw new Error(
      `Videowall derivative semantic materials drifted: ${JSON.stringify(materialNames)}`,
    )
  }
  assertClose(bounds.min, [-0.6075, -0.346, -0.05], 0.002, 'Videowall minimum bounds')
  assertClose(bounds.max, [0.6075, 0.346, 0.071], 0.002, 'Videowall maximum bounds')

  await mkdir(dirname(videowall.runtime), { recursive: true })
  await io.write(videowall.runtime, document)
  const runtimeBytes = await readFile(videowall.runtime)
  const runtimeSha256 = sha256(runtimeBytes)

  const verificationDocument = await io.read(videowall.runtime)
  const verificationRoot = verificationDocument.getRoot()
  const extensionsUsed = verificationRoot
    .listExtensionsUsed()
    .map((extension) => extension.extensionName)
  if (!extensionsUsed.includes('EXT_meshopt_compression')) {
    throw new Error('Videowall runtime derivative is missing EXT_meshopt_compression')
  }
  if (
    verificationRoot.listTextures().length !== 0 ||
    verificationRoot.listMeshes().length !== 4 ||
    triangleCount(verificationDocument) !== 72
  ) {
    throw new Error('Videowall runtime derivative failed its read-back invariants')
  }

  const report = {
    schemaVersion: 1,
    assetId: 'VMC_VIDEOWALL_HORIZONTAL_55_01_LOD2',
    classification: 'DEMO / NO VERIFICADO',
    derivative: 'runtime physical-only room-distance copy',
    builder: 'tools/build-room-distance-runtime-assets.mjs',
    source: {
      file: 'blender/exports/VMC_VIDEOWALL_HORIZONTAL_55_01_LOD2.working.glb',
      sha256: sourceSha256,
      meshes: 5,
      triangles: 84,
      images: 1,
    },
    runtime: {
      file: 'public/assets/approved/models/vmc-videowall-horizontal-55-01-lod2-physical.glb',
      sha256: runtimeSha256,
      bytes: runtimeBytes.byteLength,
      meshes: 4,
      triangles: 72,
      materials: 4,
      textures: 0,
      images: 0,
      nodeNames,
      materialNames,
      boundsM: { min: bounds.min, max: bounds.max },
      extensionsUsed: extensionsUsed.sort(),
    },
    removed: {
      node: videowall.glassNode,
      reason:
        'Runtime dashboard planes already supply one active surface per canonical display; removing glass prevents a coplanar duplicate and removes the unused atlas.',
    },
    compression: {
      geometry: 'EXT_meshopt_compression',
      texture: 'none',
      ktx2Decision: 'Not applicable: the physical derivative has zero textures and zero images.',
    },
    checks: {
      sourceHashLocked: true,
      physicalSemanticMeshesExactlyFour: true,
      trianglesExactly72: true,
      atlasAndImagesAbsent: true,
      meshoptPresent: true,
      wallContactBoundsPreserved: true,
    },
  }
  await writeFile(videowall.report, `${JSON.stringify(report, null, 2)}\n`, 'utf8')

  return runtimeSha256
}

await promoteChair()
const videowallSha256 = await buildVideowallPhysicalDerivative()
process.stdout.write(`Chair room-distance runtime: ${chair.expectedSha256}\n`)
process.stdout.write(`Videowall physical runtime: ${videowallSha256}\n`)
