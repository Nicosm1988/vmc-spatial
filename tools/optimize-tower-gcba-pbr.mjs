#!/usr/bin/env node

import { createHash } from 'node:crypto'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'
import { spawnSync } from 'node:child_process'

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const cli = resolve(repoRoot, 'node_modules/.bin/gltf-transform')
const rawDir = resolve(
  process.env.VMC_GCBA_PBR_RAW_DIR ?? '/tmp/vmc-tower-gcba-pbr-raw',
)
const outputDir = resolve(repoRoot, 'blender/exports')
const assetStem = 'VMC_TOWER_GCBA_PBR_01'
const reportPath = resolve(outputDir, `${assetStem}_validation.json`)
const budgets = {
  0: { trianglesExclusive: 80_000, drawCallsExclusive: 32, bytesExclusive: 4_000_000 },
  1: { trianglesExclusive: 40_000, drawCallsExclusive: 32, bytesExclusive: 2_000_000 },
  2: { trianglesExclusive: 18_000, drawCallsExclusive: 32, bytesExclusive: 1_000_000 },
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
        drawCalls += 1
        triangles += primitiveTriangles(gltf, primitive)
      }
    }
    for (const child of node.children ?? []) visit(child)
  }
  for (const nodeIndex of scene.nodes ?? []) visit(nodeIndex)
  return { triangles, drawCalls }
}

function assertSemanticNodes(gltf, lod) {
  const names = new Set((gltf.nodes ?? []).map((node) => node.name))
  for (const expected of [
    `${assetStem}_LOD${lod}`,
    `VMC_TOWER_OFFICIAL_GCBA_ENVELOPES_LOD${lod}`,
    `VMC_TOWER_GARDEN_26_31_DEMO_LOD${lod}`,
    `VMC_TOWER_SIGN_YPF_DEMO_LOD${lod}`,
  ]) {
    if (!names.has(expected)) throw new Error(`Semantic node missing: ${expected}`)
  }
  if ([...names].some((name) => /SURROUND|NEIGHBOR/iu.test(name ?? ''))) {
    throw new Error(`LOD${lod} contains forbidden surrounding-building nodes`)
  }
}

await mkdir(outputDir, { recursive: true })
const reports = []

for (const lod of [0, 1, 2]) {
  const input = resolve(rawDir, `${assetStem}_LOD${lod}.raw.glb`)
  const output = resolve(outputDir, `${assetStem}_LOD${lod}.working.glb`)

  run([
    'optimize',
    input,
    output,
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
    'false',
    '--texture-compress',
    'false',
    '--texture-size',
    '2048',
  ])
  run(['validate', output])

  const buffer = await readFile(output)
  const gltf = parseGlb(buffer)
  const metrics = renderedMetrics(gltf)
  assertSemanticNodes(gltf, lod)
  if ((gltf.images ?? []).length !== 0 || (gltf.textures ?? []).length !== 0) {
    throw new Error(`LOD${lod} unexpectedly embeds textures`)
  }
  const budget = budgets[lod]
  const pass =
    metrics.triangles < budget.trianglesExclusive &&
    metrics.drawCalls < budget.drawCallsExclusive &&
    buffer.byteLength < budget.bytesExclusive
  if (!pass) throw new Error(`LOD${lod} exceeds its offline review budget`)

  const sha256 = createHash('sha256').update(buffer).digest('hex')
  reports.push({
    id: `${assetStem}_LOD${lod}`,
    file: `blender/exports/${assetStem}_LOD${lod}.working.glb`,
    bytes: buffer.byteLength,
    sha256,
    triangles: metrics.triangles,
    drawCalls: metrics.drawCalls,
    maxTextureEdgePx: 0,
    meshoptRequired: (gltf.extensionsRequired ?? []).includes('EXT_meshopt_compression'),
    semanticNodesVerified: true,
    noSurroundingBuildings: true,
    visualApproved: false,
    budget,
    pass,
  })
  process.stdout.write(
    `${assetStem}_LOD${lod}: ${metrics.triangles} tris, ${metrics.drawCalls} calls, ${buffer.byteLength} bytes, sha256=${sha256}\n`,
  )
}

await writeFile(
  reportPath,
  `${JSON.stringify(
    {
      assetFamily: assetStem,
      classification: 'GCBA SOURCE + DEMO / NO VERIFICADO PBR ADAPTATION',
      generatedAt: new Date().toISOString(),
      optimizer: '@gltf-transform/cli 4.4.2; Meshopt high',
      runtimeIntegrated: false,
      visualGate: {
        status: 'PENDING / FAIL',
        golden: false,
        reasons: [
          'Public references do not verify horizontal dimensions, facade modulation, crowns, garden placement or signage dimensions.',
          'Generic YPF block lettering is project-authored DEMO geometry, not an official or approved identity asset.',
          'No WebGL integration, runtime benchmark or independent cinematic acceptance review has been performed.',
        ],
      },
      reports,
    },
    null,
    2,
  )}\n`,
  'utf8',
)

process.stdout.write(
  `Offline working GLBs optimized and validated; report: ${reportPath}\n`,
)
