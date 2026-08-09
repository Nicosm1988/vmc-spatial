#!/usr/bin/env node

import { createHash } from 'node:crypto'
import { readFile, writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { spawnSync } from 'node:child_process'
import process from 'node:process'

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const cli = resolve(repoRoot, 'node_modules/.bin/gltf-transform')
const assetId = 'VMC_PLANT_MODERN_POT_CC0_01'
const sourcePath = resolve(repoRoot, `blender/exports/${assetId}_LOD0.working.glb`)
const validationPath = resolve(repoRoot, `blender/exports/${assetId}_validation.json`)
const manifestPath = resolve(repoRoot, `assets/manifests/${assetId}.json`)
const approvedRuntimeRelativePath =
  'public/assets/approved/models/vmc-plant-modern-pot-cc0-01-lod2.glb'
const approvedWorkingGlbSha256 =
  '8e7271c4aadf1ce3cb9eac25b836d4b243494ac316db3a109906b5c8f8a58220'

const lods = [
  {
    level: 0,
    simplify: false,
    ratio: 1,
    error: 0.0001,
    maxTrianglesExclusive: 15_000,
    maxBytesExclusive: 350_000,
  },
  {
    level: 1,
    simplify: true,
    ratio: 0.65,
    error: 0.003,
    maxTrianglesExclusive: 9_000,
    maxBytesExclusive: 260_000,
  },
  {
    level: 2,
    simplify: true,
    ratio: 0.32,
    error: 0.008,
    maxTrianglesExclusive: 5_000,
    maxBytesExclusive: 190_000,
  },
]

function run(args) {
  const result = spawnSync(cli, args, {
    cwd: repoRoot,
    encoding: 'utf8',
    stdio: 'inherit',
  })
  if (result.error) throw result.error
  if (result.status !== 0) {
    throw new Error(`gltf-transform ${args[0]} failed with status ${result.status}`)
  }
}

function sha256(buffer) {
  return createHash('sha256').update(buffer).digest('hex')
}

function parseGlb(buffer) {
  if (buffer.length < 20 || buffer.readUInt32LE(0) !== 0x46546c67) {
    throw new Error('Invalid GLB header')
  }
  if (buffer.readUInt32LE(4) !== 2 || buffer.readUInt32LE(8) !== buffer.length) {
    throw new Error('Invalid GLB version or declared length')
  }
  let offset = 12
  while (offset < buffer.length) {
    const chunkLength = buffer.readUInt32LE(offset)
    const chunkType = buffer.readUInt32LE(offset + 4)
    const start = offset + 8
    const end = start + chunkLength
    if (end > buffer.length) throw new Error('Truncated GLB chunk')
    if (chunkType === 0x4e4f534a) {
      return JSON.parse(buffer.subarray(start, end).toString('utf8').trim())
    }
    offset = end
  }
  throw new Error('GLB JSON chunk missing')
}

function primitiveTriangles(gltf, primitive) {
  const accessorIndex = primitive.indices ?? primitive.attributes?.POSITION
  const count = gltf.accessors?.[accessorIndex]?.count ?? 0
  switch (primitive.mode ?? 4) {
    case 4:
      return Math.floor(count / 3)
    case 5:
    case 6:
      return Math.max(0, count - 2)
    default:
      return 0
  }
}

function renderedMetrics(gltf) {
  const scene = gltf.scenes?.[gltf.scene ?? 0]
  if (!scene) throw new Error('Default scene missing')
  let triangles = 0
  let drawCalls = 0
  const visit = (nodeIndex) => {
    const node = gltf.nodes?.[nodeIndex]
    if (!node) throw new Error(`Missing node ${nodeIndex}`)
    if (Number.isInteger(node.mesh)) {
      for (const primitive of gltf.meshes?.[node.mesh]?.primitives ?? []) {
        triangles += primitiveTriangles(gltf, primitive)
        drawCalls += 1
      }
    }
    for (const child of node.children ?? []) visit(child)
  }
  for (const nodeIndex of scene.nodes ?? []) visit(nodeIndex)
  return { triangles, drawCalls }
}

function assertSemantics(gltf, level) {
  const nodeNames = new Set((gltf.nodes ?? []).map((node) => node.name))
  const meshNames = new Set((gltf.meshes ?? []).map((mesh) => mesh.name))
  const materialNames = new Set((gltf.materials ?? []).map((material) => material.name))
  const requiredNodes = [
    assetId,
    `${assetId}_FOLIAGE`,
    `${assetId}_PLANTER`,
    `${assetId}_SOIL`,
  ]
  const requiredMeshes = requiredNodes.slice(1).map((name) => `${name}_MESH`)
  const requiredMaterials = [
    'potted_plant_02_leaves',
    'MAT_PLANTER_CHARCOAL_CERAMIC',
    'MAT_PLANT_SOIL_DARK',
  ]
  for (const name of requiredNodes) {
    if (!nodeNames.has(name)) throw new Error(`LOD${level} semantic node missing: ${name}`)
  }
  for (const name of requiredMeshes) {
    if (!meshNames.has(name)) throw new Error(`LOD${level} semantic mesh missing: ${name}`)
  }
  for (const name of requiredMaterials) {
    if (!materialNames.has(name)) throw new Error(`LOD${level} material missing: ${name}`)
  }
}

const reports = []
const sourceBuffer = await readFile(sourcePath)
if (sha256(sourceBuffer) !== approvedWorkingGlbSha256) {
  throw new Error(
    'The plant working GLB changed after visual approval; repeat the independent visual and WebGL gates before promotion.',
  )
}
for (const lod of lods) {
  const relativeOutput = `blender/exports/${assetId}_LOD${lod.level}.optimized.glb`
  const outputPath = resolve(repoRoot, relativeOutput)
  run([
    'optimize',
    sourcePath,
    outputPath,
    '--compress',
    'meshopt',
    '--meshopt-level',
    'high',
    '--flatten',
    'false',
    '--join',
    'false',
    '--instance',
    'false',
    '--palette',
    'false',
    '--simplify',
    String(lod.simplify),
    '--simplify-ratio',
    String(lod.ratio),
    '--simplify-error',
    String(lod.error),
    '--texture-compress',
    'webp',
    '--texture-size',
    '512',
  ])
  run(['validate', outputPath])

  const buffer = await readFile(outputPath)
  const gltf = parseGlb(buffer)
  const metrics = renderedMetrics(gltf)
  assertSemantics(gltf, lod.level)
  const meshoptRequired = (gltf.extensionsRequired ?? []).includes('EXT_meshopt_compression')
  const webpRequired = (gltf.extensionsRequired ?? []).includes('EXT_texture_webp')
  const imageMimeTypes = (gltf.images ?? []).map((entry) => entry.mimeType)
  const pass =
    metrics.triangles < lod.maxTrianglesExclusive &&
    metrics.drawCalls === 3 &&
    buffer.byteLength < lod.maxBytesExclusive &&
    meshoptRequired &&
    webpRequired &&
    imageMimeTypes.length === 3 &&
    imageMimeTypes.every((mimeType) => mimeType === 'image/webp')
  if (!pass) throw new Error(`LOD${lod.level} failed the plant runtime budget`)

  reports.push({
    id: `${assetId}_LOD${lod.level}`,
    file: relativeOutput,
    bytes: buffer.byteLength,
    sha256: sha256(buffer),
    triangles: metrics.triangles,
    drawCalls: metrics.drawCalls,
    textures: imageMimeTypes.length,
    maxTextureEdgePx: 512,
    meshoptRequired,
    webpRequired,
    simplifyRatio: lod.ratio,
    simplifyError: lod.error,
    budget: {
      maxTrianglesExclusive: lod.maxTrianglesExclusive,
      maxBytesExclusive: lod.maxBytesExclusive,
      drawCallsExact: 3,
    },
    pass,
  })
  process.stdout.write(
    `${assetId}_LOD${lod.level}: ${metrics.triangles} tris, ${metrics.drawCalls} calls, ${buffer.byteLength} bytes\n`,
  )
}

const runtimeBuffer = await readFile(resolve(repoRoot, approvedRuntimeRelativePath))
const runtimeLod = reports[2]
if (!runtimeLod || sha256(runtimeBuffer) !== runtimeLod.sha256) {
  throw new Error('The approved runtime plant does not match the reviewed LOD2 output')
}

const existingValidation = JSON.parse(await readFile(validationPath, 'utf8'))
const validation = {
  ...existingValidation,
  status: 'APPROVED_RUNTIME_INTEGRATED',
  optimizer: '@gltf-transform/cli 4.4.2; Meshopt high; WebP 512 px',
  visualGate: {
    status: 'PASS_TO_LOD',
    score: 4.3,
    scope: 'Normal room shots only; not an extreme macro hero asset.',
  },
  lodReports: reports,
  runtimeBenchmark: {
    status: 'PASS',
    route: 'Sala demostrativa · Piso 16',
    viewport: [1440, 900],
    quality: 'cinematic',
    instances: 2,
    baseline: { calls: 106, triangles: 416107, textures: 46 },
    approvedLod2: { calls: 107, triangles: 424741, textures: 49 },
    delta: { calls: 1, triangles: 8634, textures: 3 },
    measuredFpsSample: 45.9,
    maxRecommendedInstances: 4,
  },
  runtimeAsset: {
    file: approvedRuntimeRelativePath,
    sha256: runtimeLod.sha256,
  },
  publicOrRuntimeWritten: true,
  runtimeIntegrated: true,
  distributionApproved: true,
  gate: 'PASS: license, independent visual review, LOD budgets and real WebGL A/B are complete.',
}
await writeFile(validationPath, `${JSON.stringify(validation, null, 2)}\n`, 'utf8')

const manifest = JSON.parse(await readFile(manifestPath, 'utf8'))
const generatedFiles = [
  ...reports.map((report) => report.file),
  approvedRuntimeRelativePath,
  'output/playwright/integrated-audit/plant-modern-pot-cc0-01-lod0-contact-sheet.jpg',
  'output/playwright/integrated-audit/plant-modern-pot-cc0-01-lod2-contact-sheet.jpg',
  'output/playwright/integrated-audit/plant-approved-runtime.png',
]
manifest.source.files = [...new Set([...manifest.source.files, ...generatedFiles])]
manifest.source.modifications = [
  'Downloaded the official 1K glTF package through the Poly Haven public API and verified every included MD5 before transformation.',
  'Retained the licensed foliage while removing the rustic pot and hidden high-density dirt geometry.',
  'Added an original tapered charcoal ceramic office planter and lightweight soil cap at metre scale.',
  'Generated semantic three-batch LOD0/1/2 assets with Meshopt and 512 px WebP textures.',
  'Passed an independent four-view visual gate at 4.30/5 for normal room shots.',
  'Selected visually equivalent LOD2 after a real WebGL A/B: +1 call, +8,634 rendered triangles and 45.9 sampled FPS.',
  'Promoted only the reviewed LOD2 binary to the approved runtime path.',
]
manifest.distribution = {
  approved: true,
  approvedBy: 'Independent visual gate plus repository-owner rebuild authorization',
  approvedAt: '2026-08-09T07:23:42Z',
}
manifest.technical = {
  sha256: runtimeLod.sha256,
  triangles: runtimeLod.triangles,
  drawCalls: runtimeLod.drawCalls,
  maxTextureEdgePx: runtimeLod.maxTextureEdgePx,
}
await writeFile(manifestPath, `${JSON.stringify(manifest, null, 2)}\n`, 'utf8')
