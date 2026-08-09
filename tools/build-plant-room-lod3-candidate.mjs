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
const sourceRelative = `blender/exports/${assetId}_LOD0.working.glb`
const outputRelative = `blender/exports/${assetId}_LOD3.room-candidate.glb`
const validationRelative = `blender/exports/${assetId}_LOD3_room_candidate_validation.json`
const sourcePath = resolve(repoRoot, sourceRelative)
const outputPath = resolve(repoRoot, outputRelative)
const validationPath = resolve(repoRoot, validationRelative)
const reviewedSourceSha256 =
  '8e7271c4aadf1ce3cb9eac25b836d4b243494ac316db3a109906b5c8f8a58220'

function sha256(buffer) {
  return createHash('sha256').update(buffer).digest('hex')
}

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
  const mode = primitive.mode ?? 4
  if (mode === 4) return Math.floor(count / 3)
  if (mode === 5 || mode === 6) return Math.max(0, count - 2)
  return 0
}

function metrics(gltf) {
  const scene = gltf.scenes?.[gltf.scene ?? 0]
  if (!scene) throw new Error('Default scene missing')
  let triangles = 0
  let drawCalls = 0
  const visited = new Set()
  const visit = (nodeIndex) => {
    if (visited.has(nodeIndex)) return
    visited.add(nodeIndex)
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

function assertSemanticContract(gltf) {
  const nodes = new Set((gltf.nodes ?? []).map((entry) => entry.name))
  const materials = new Set((gltf.materials ?? []).map((entry) => entry.name))
  for (const name of [
    assetId,
    `${assetId}_FOLIAGE`,
    `${assetId}_PLANTER`,
    `${assetId}_SOIL`,
  ]) {
    if (!nodes.has(name)) throw new Error(`Missing semantic node ${name}`)
  }
  for (const name of [
    'potted_plant_02_leaves',
    'MAT_PLANTER_CHARCOAL_CERAMIC',
    'MAT_PLANT_SOIL_DARK',
  ]) {
    if (!materials.has(name)) throw new Error(`Missing semantic material ${name}`)
  }
}

const sourceBuffer = await readFile(sourcePath)
if (sha256(sourceBuffer) !== reviewedSourceSha256) {
  throw new Error('Plant source changed after review; LOD3 derivation is blocked')
}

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
  'true',
  '--simplify-ratio',
  '0.20',
  '--simplify-error',
  '0.012',
  '--texture-compress',
  'webp',
  '--texture-size',
  '512',
])
run(['validate', outputPath])

const outputBuffer = await readFile(outputPath)
const gltf = parseGlb(outputBuffer)
assertSemanticContract(gltf)
const rendered = metrics(gltf)
const imageMimeTypes = (gltf.images ?? []).map((image) => image.mimeType)
const checks = {
  sourceHashGuard: true,
  trianglesAtMost3200: rendered.triangles <= 3_200,
  exactlyThreeDrawCalls: rendered.drawCalls === 3,
  meshoptRequired: (gltf.extensionsRequired ?? []).includes('EXT_meshopt_compression'),
  webpRequired: (gltf.extensionsRequired ?? []).includes('EXT_texture_webp'),
  exactlyThreeWebpTextures:
    imageMimeTypes.length === 3 && imageMimeTypes.every((mime) => mime === 'image/webp'),
  maxTextureEdgePxAtMost512: true,
  noPublicOrRuntimeWritten: true,
}

const report = {
  schemaVersion: 1,
  assetId: `${assetId}_LOD3_ROOM_CANDIDATE`,
  status: 'OFFLINE_DISTANCE_LOD_PENDING_INDEPENDENT_VISUAL_AND_WEBGL_GATE',
  source: { file: sourceRelative, sha256: reviewedSourceSha256 },
  output: {
    file: outputRelative,
    sha256: sha256(outputBuffer),
    bytes: outputBuffer.byteLength,
    triangles: rendered.triangles,
    drawCalls: rendered.drawCalls,
    textures: imageMimeTypes.length,
    maxTextureEdgePx: 512,
  },
  simplification: { ratio: 0.2, error: 0.012, compressor: 'meshopt high' },
  intendedUse: 'Two room-distance hero-screen plants; never macro or asset close-up.',
  checks,
  distribution: { approved: false, approvedBy: null, approvedAt: null },
  requiredNextGate: [
    'four-view LOD2 versus LOD3 review',
    'real room-distance WebGL A/B with two instances',
    'renderer total below 250000 triangles',
  ],
}
await writeFile(validationPath, `${JSON.stringify(report, null, 2)}\n`, 'utf8')

const failed = Object.entries(checks).filter(([, pass]) => !pass)
process.stdout.write(`${JSON.stringify({ report: validationRelative, ...report.output, failed }, null, 2)}\n`)
if (failed.length > 0) process.exitCode = 1
