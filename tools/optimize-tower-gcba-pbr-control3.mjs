#!/usr/bin/env node

import { createHash } from 'node:crypto'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'
import { spawnSync } from 'node:child_process'

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const cli = resolve(repoRoot, 'node_modules/.bin/gltf-transform')
const rawDir = resolve(process.env.VMC_GCBA_CONTROL3_RAW_DIR ?? '/tmp/vmc-tower-gcba-control3-raw')
const outputDir = resolve(repoRoot, 'blender/exports')
const manifestDir = resolve(repoRoot, 'assets/manifests')
const assetStem = 'VMC_TOWER_GCBA_PBR_CONTROL3_01'
const reportPath = resolve(outputDir, `${assetStem}_validation.json`)
const sourceExtractSha256 = '4cde999474319fd7bd1efddaf76c1a8abe3adb52b2bd20b822ac98657b9ae80a'
const budgets = {
  0: {
    trianglesExclusive: 80_000,
    drawCallsExclusive: 32,
    bytesExclusive: 4_000_000,
  },
  1: {
    trianglesExclusive: 40_000,
    drawCallsExclusive: 32,
    bytesExclusive: 2_000_000,
  },
  2: {
    trianglesExclusive: 18_000,
    drawCallsExclusive: 32,
    bytesExclusive: 1_000_000,
  },
}

const sha256 = (buffer) => createHash('sha256').update(buffer).digest('hex')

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

function assertSemantics(gltf, lod) {
  const nodes = gltf.nodes ?? []
  const names = new Set(nodes.map((node) => node.name))
  for (const expected of [
    `${assetStem}_LOD${lod}`,
    `${assetStem}_CONTINUOUS_ENVELOPES_LOD${lod}`,
    `${assetStem}_CURTAIN_WALL_SYSTEMS_LOD${lod}`,
    `${assetStem}_CENTRAL_CONTINUITY_BRIDGE_LOD${lod}`,
    `${assetStem}_GARDEN_REAL_FACE_DEMO_LOD${lod}`,
    `${assetStem}_CITY_UPPER_CONTINUITY_RETURN_LOD${lod}`,
  ]) {
    if (!names.has(expected)) throw new Error(`Semantic node missing: ${expected}`)
  }

  const banned = /(?:SIGN|YPF|LETTER|LOGO|SURROUND|NEIGHBOR)/iu
  const forbidden = [...names].filter((name) => banned.test(name ?? ''))
  if (forbidden.length > 0) {
    throw new Error(`Forbidden semantic nodes in LOD${lod}: ${forbidden.join(', ')}`)
  }

  const root = nodes.find((node) => node.name === `${assetStem}_LOD${lod}`)
  const extras = root?.extras ?? {}
  if (extras.source_extract_sha256 !== sourceExtractSha256) {
    throw new Error(`LOD${lod} source extract hash metadata is missing or changed`)
  }
  if (
    extras.gcba_feature_1841514_height_m !== 142.6 ||
    extras.gcba_feature_1841515_height_m !== 159.5
  ) {
    throw new Error(`LOD${lod} official height metadata is missing or changed`)
  }
  if (
    extras.runtime_approved !== false ||
    extras.distribution_approved !== false ||
    extras.visual_gate !== 'FAIL' ||
    extras.lettering_embedded !== false ||
    extras.official_logo_embedded !== false
  ) {
    throw new Error(`LOD${lod} gate or distribution metadata is invalid`)
  }
}

function assertNoEmbeddedImages(gltf, lod) {
  if ((gltf.images ?? []).length !== 0 || (gltf.textures ?? []).length !== 0) {
    throw new Error(`LOD${lod} unexpectedly embeds images or textures`)
  }
  for (const material of gltf.materials ?? []) {
    const pbr = material.pbrMetallicRoughness
    if (!pbr) throw new Error(`LOD${lod} material lacks metallic-roughness PBR`)
    if (pbr.baseColorTexture || pbr.metallicRoughnessTexture) {
      throw new Error(`LOD${lod} contains an unexpected material texture`)
    }
  }
}

async function fileRecord(relativePath) {
  const buffer = await readFile(resolve(repoRoot, relativePath))
  return {
    file: relativePath,
    bytes: buffer.byteLength,
    sha256: sha256(buffer),
  }
}

await mkdir(outputDir, { recursive: true })
await mkdir(manifestDir, { recursive: true })

const reports = []
for (const lod of [0, 1, 2]) {
  const input = resolve(rawDir, `${assetStem}_LOD${lod}.raw.glb`)
  const relativeOutput = `blender/exports/${assetStem}_LOD${lod}.working.glb`
  const output = resolve(repoRoot, relativeOutput)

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
  assertSemantics(gltf, lod)
  assertNoEmbeddedImages(gltf, lod)
  const budget = budgets[lod]
  const pass =
    metrics.triangles < budget.trianglesExclusive &&
    metrics.drawCalls < budget.drawCallsExclusive &&
    buffer.byteLength < budget.bytesExclusive
  if (!pass) throw new Error(`LOD${lod} exceeds its offline working budget`)

  const report = {
    id: `${assetStem}_LOD${lod}`,
    file: relativeOutput,
    bytes: buffer.byteLength,
    sha256: sha256(buffer),
    triangles: metrics.triangles,
    drawCalls: metrics.drawCalls,
    maxTextureEdgePx: 0,
    meshoptRequired: (gltf.extensionsRequired ?? []).includes('EXT_meshopt_compression'),
    semanticNodesVerified: true,
    exactGcbaFootprintAndHeightMetadataVerified: true,
    noLetteringOrLogo: true,
    noSurroundingBuildings: true,
    topologyGate: 'PASS LIMITED / LOCAL A-B ONLY',
    visualGate: 'FAIL',
    distributionApproved: false,
    runtimeIntegrated: false,
    budget,
    pass,
  }
  reports.push(report)
  process.stdout.write(
    `${report.id}: ${report.triangles} tris, ${report.drawCalls} calls, ` +
      `${report.bytes} bytes, sha256=${report.sha256}\n`,
  )
}

const sourceBlend = await fileRecord(`blender/source/${assetStem}.blend`)
const sourceScripts = await Promise.all([
  fileRecord('blender/scripts/build_tower_gcba_pbr_control3.py'),
  fileRecord('blender/scripts/build_tower_gcba_pbr_control3_asset.py'),
  fileRecord('tools/optimize-tower-gcba-pbr-control3.mjs'),
])
const previews = await Promise.all([
  fileRecord('blender/previews/VMC_TOWER_GCBA_PBR_CONTROL3_LOD0_PBR_CITY.png'),
  fileRecord('blender/previews/VMC_TOWER_GCBA_PBR_CONTROL3_LOD0_PBR_RIVER.png'),
  fileRecord('blender/previews/VMC_TOWER_GCBA_PBR_CONTROL3_LOD0_PBR_PERSPECTIVE.png'),
  fileRecord('blender/previews/VMC_TOWER_GCBA_PBR_CONTROL3_LOD0_CLAY_CONTROL.png'),
])
const generatedAt = new Date().toISOString()

const validation = {
  assetFamily: assetStem,
  classification: 'GCBA SOURCE + CONTROL 3 TOPOLOGY / DEMO / NO VERIFICADO',
  generatedAt,
  optimizer: '@gltf-transform/cli 4.4.2; Meshopt high',
  sourceExtract: {
    file: 'references/public/gcba/tejido-urbano-torre-extract-epsg32721.geojson',
    sha256: sourceExtractSha256,
    verifiedFacts: [
      'Feature 1841514 / SMP 98-005L-001 / maximum height 142.6 m',
      'Feature 1841515 / SMP 98-005L-002 / maximum height 159.5 m',
    ],
  },
  sourceBlend,
  sourceScripts,
  previews,
  topologyGate: {
    status: 'PASS LIMITED / LOCAL A-B ONLY',
    scope: [
      'CITY and RIVER read as closed masses.',
      'PERSPECTIVE no longer contains the impossible severed/open-leaf cut.',
      'Both LOD masses preserve the Control 3 geometry and exact reviewed GCBA source vertices and maxima.',
    ],
  },
  visualGate: {
    status: 'FAIL',
    golden: false,
    reasons: [
      'Material, curtain-wall shader, texture, crown realism and surrounding environment remain unresolved.',
      'Public references do not verify horizontal dimensions, facade modulation, crown construction or garden placement.',
      'No WebGL A/B, runtime benchmark or cinematic acceptance review has been performed.',
    ],
    nextStage:
      'Shader, texture and environment iteration in WebGL using this frozen mass; do not change topology.',
  },
  letteringOrLogoEmbedded: false,
  surroundingBuildingsEmbedded: false,
  publicOrRuntimeWritten: false,
  runtimeIntegrated: false,
  distributionApproved: false,
  reports,
}

await writeFile(reportPath, `${JSON.stringify(validation, null, 2)}\n`, 'utf8')

const commonFiles = [
  'references/public/gcba/tejido-urbano-torre-extract-epsg32721.geojson',
  'references/public/gcba/README.md',
  'blender/scripts/build_tower_gcba_silhouette.py',
  'blender/scripts/build_tower_gcba_pbr.py',
  'blender/scripts/build_tower_gcba_pbr_control3.py',
  'blender/scripts/build_tower_gcba_pbr_control3_asset.py',
  'tools/optimize-tower-gcba-pbr-control3.mjs',
  `blender/source/${assetStem}.blend`,
  `blender/exports/${assetStem}_validation.json`,
]
const previewFiles = previews.map(({ file }) => file)

for (const report of reports) {
  const lod = Number(report.id.slice(-1))
  const manifest = {
    $schema: './asset-manifest.schema.json',
    schemaVersion: 1,
    id: report.id,
    source: {
      author:
        'DG Antropología Urbana · Subsecretaría de Planeamiento · Ministerio de Infraestructura · Gobierno de la Ciudad Autónoma de Buenos Aires; Control 3 topology adaptation by VMC Spatial',
      url: 'https://data.buenosaires.gob.ar/es/dataset/tejido-urbano',
      acquiredAt: generatedAt,
      files: [...commonFiles, report.file, ...(lod === 0 ? previewFiles : [])],
      modifications: [
        `Preserved every reviewed GCBA footprint vertex and the official maxima 142.6 m / 159.5 m from source extract SHA-256 ${sourceExtractSha256}.`,
        'Froze the Control 3 closed-mass topology: continuous city/river returns, an internal central bridge, compact DEMO crowns and a garden opening restricted to the selected real city-facing source edges. No Boolean modifier is required.',
        `Derived LOD${lod} from the same mass as LOD0; only secondary facade-grid sampling and vegetation proxy density change by LOD.`,
        'Contains zero sign, lettering, YPF logo, official identity asset, photograph, private reference, texture, CAD/BIM, copied public-reference asset or surrounding building.',
        'The topology gate passed only for a local A/B. Material, crown and overall realism remain FAIL; distribution, public copy, AssetRegistry registration and runtime integration are blocked.',
        'The next stage is shader, texture and environment work in WebGL against this frozen mass, not another topology change.',
        `Source Blend SHA-256 ${sourceBlend.sha256}.`,
      ],
    },
    license: {
      status: 'verified',
      spdx: 'CC-BY-2.5-AR',
      url: 'https://creativecommons.org/licenses/by/2.5/ar/',
      attribution:
        'Geometría base de huella y altura derivada de “Tejido Urbano”, DG Antropología Urbana · Subsecretaría de Planeamiento · Ministerio de Infraestructura, Gobierno de la Ciudad Autónoma de Buenos Aires, CC BY 2.5 AR. Recortada, reproyectada y adaptada por VMC Spatial. Sin respaldo ni aprobación de GCBA, YPF, CRIBA, Pelli Clarke & Partners ni titulares de las referencias públicas.',
    },
    sensitivity: 'public',
    distribution: {
      approved: false,
      approvedBy: null,
      approvedAt: null,
    },
    technical: {
      sha256: report.sha256,
      triangles: report.triangles,
      drawCalls: report.drawCalls,
      maxTextureEdgePx: report.maxTextureEdgePx,
    },
  }
  await writeFile(
    resolve(manifestDir, `${report.id}.json`),
    `${JSON.stringify(manifest, null, 2)}\n`,
    'utf8',
  )
}

process.stdout.write(
  `Working GLBs, validation and non-approved manifests written. ` +
    `Promotion remains blocked; report: ${reportPath}\n`,
)
