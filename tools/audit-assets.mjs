#!/usr/bin/env node

import { Buffer } from 'node:buffer'
import { Console } from 'node:console'
import { createHash } from 'node:crypto'
import { readFile, stat } from 'node:fs/promises'
import { dirname, extname, isAbsolute, relative, resolve } from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'
import ts from 'typescript'

const output = new Console({ stdout: process.stdout, stderr: process.stderr })
const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const registryPath = resolve(repoRoot, 'src/scene/assets/AssetRegistry.ts')
const args = new Set(process.argv.slice(2))
const allowedArgs = new Set(['--help', '--json', '--strict'])
const unknownArgs = [...args].filter((arg) => !allowedArgs.has(arg))

if (args.has('--help')) {
  output.log(`Usage: npm run audit:assets -- [--json] [--strict]

Audits only GLB paths declared by AssetRegistry.ts. Quarantine files may be absent
from a clean clone; approved/experimental enabled files may not. --strict also fails on warnings.`)
  process.exit(0)
}

if (unknownArgs.length > 0) {
  output.error(`Unknown argument(s): ${unknownArgs.join(', ')}`)
  process.exit(2)
}

function safeAssetPath(relativePath) {
  if (typeof relativePath !== 'string' || extname(relativePath).toLowerCase() !== '.glb') {
    throw new Error(`Registry path must point to a GLB: ${String(relativePath)}`)
  }

  const absolutePath = resolve(repoRoot, relativePath)
  const fromRoot = relative(repoRoot, absolutePath)
  if (fromRoot.startsWith('..') || isAbsolute(fromRoot)) {
    throw new Error(`Registry path escapes the repository: ${relativePath}`)
  }

  return absolutePath
}

async function loadRegistry() {
  const source = await readFile(registryPath, 'utf8')
  const transpiled = ts.transpileModule(source, {
    compilerOptions: {
      module: ts.ModuleKind.ESNext,
      target: ts.ScriptTarget.ES2022,
    },
    fileName: registryPath,
    reportDiagnostics: true,
  })
  const errors = (transpiled.diagnostics ?? []).filter(
    (diagnostic) => diagnostic.category === ts.DiagnosticCategory.Error,
  )

  if (errors.length > 0) {
    throw new Error(
      ts.formatDiagnostics(errors, {
        getCanonicalFileName: (fileName) => fileName,
        getCurrentDirectory: () => repoRoot,
        getNewLine: () => '\n',
      }),
    )
  }

  const moduleUrl = `data:text/javascript;base64,${Buffer.from(transpiled.outputText).toString('base64')}`
  const module = await import(moduleUrl)
  return module.AssetRegistry
}

async function fileStatus(relativePath) {
  if (!relativePath) return null
  const absolutePath = safeAssetPath(relativePath)

  try {
    const details = await stat(absolutePath)
    return details.isFile() ? { relativePath, absolutePath, size: details.size } : null
  } catch (error) {
    if (error && typeof error === 'object' && 'code' in error && error.code === 'ENOENT') {
      return null
    }
    throw error
  }
}

function parseGlb(buffer) {
  const GLB_MAGIC = 0x46546c67
  const JSON_CHUNK = 0x4e4f534a
  const BIN_CHUNK = 0x004e4942

  if (buffer.length < 20 || buffer.readUInt32LE(0) !== GLB_MAGIC) {
    throw new Error('Invalid GLB header')
  }

  const containerVersion = buffer.readUInt32LE(4)
  const declaredLength = buffer.readUInt32LE(8)
  if (containerVersion !== 2)
    throw new Error(`Unsupported GLB container version ${containerVersion}`)
  if (declaredLength !== buffer.length) {
    throw new Error(`GLB length mismatch: header=${declaredLength}, file=${buffer.length}`)
  }

  let offset = 12
  let json = null
  let binary = null
  while (offset < buffer.length) {
    if (offset + 8 > buffer.length) throw new Error('Truncated GLB chunk header')
    const chunkLength = buffer.readUInt32LE(offset)
    const chunkType = buffer.readUInt32LE(offset + 4)
    const start = offset + 8
    const end = start + chunkLength
    if (end > buffer.length) throw new Error('Truncated GLB chunk body')

    if (chunkType === JSON_CHUNK && json === null) {
      const text = buffer.subarray(start, end).toString('utf8').replace(/\0+$/u, '').trim()
      json = JSON.parse(text)
    } else if (chunkType === BIN_CHUNK && binary === null) {
      binary = buffer.subarray(start, end)
    }
    offset = end
  }

  if (!json) throw new Error('GLB does not contain a JSON chunk')
  return { json, binary }
}

function primitiveTriangleCount(gltf, primitive) {
  const accessorIndex = primitive.indices ?? primitive.attributes?.POSITION
  const elementCount = gltf.accessors?.[accessorIndex]?.count
  if (!Number.isInteger(elementCount) || elementCount < 0) return 0

  switch (primitive.mode ?? 4) {
    case 4:
      return Math.floor(elementCount / 3)
    case 5:
    case 6:
      return Math.max(0, elementCount - 2)
    default:
      return 0
  }
}

function meshMetrics(gltf, meshIndex) {
  const primitives = gltf.meshes?.[meshIndex]?.primitives ?? []
  return {
    primitives: primitives.length,
    triangles: primitives.reduce(
      (total, primitive) => total + primitiveTriangleCount(gltf, primitive),
      0,
    ),
  }
}

function renderedSceneMetrics(gltf) {
  const defaultScene = gltf.scenes?.[gltf.scene ?? 0]
  if (!defaultScene) {
    return (gltf.meshes ?? []).reduce(
      (total, _mesh, meshIndex) => {
        const metrics = meshMetrics(gltf, meshIndex)
        total.primitives += metrics.primitives
        total.triangles += metrics.triangles
        return total
      },
      { primitives: 0, triangles: 0 },
    )
  }

  const totals = { primitives: 0, triangles: 0 }
  const visiting = new Set()
  const visitNode = (nodeIndex) => {
    if (visiting.has(nodeIndex)) throw new Error(`Cycle detected at glTF node ${nodeIndex}`)
    const node = gltf.nodes?.[nodeIndex]
    if (!node) return
    visiting.add(nodeIndex)
    if (Number.isInteger(node.mesh)) {
      const metrics = meshMetrics(gltf, node.mesh)
      totals.primitives += metrics.primitives
      totals.triangles += metrics.triangles
    }
    for (const childIndex of node.children ?? []) visitNode(childIndex)
    visiting.delete(nodeIndex)
  }

  for (const nodeIndex of defaultScene.nodes ?? []) visitNode(nodeIndex)
  return totals
}

function pngDimensions(data) {
  const signature = '89504e470d0a1a0a'
  if (data.length < 24 || data.subarray(0, 8).toString('hex') !== signature) return null
  return { width: data.readUInt32BE(16), height: data.readUInt32BE(20) }
}

function jpegDimensions(data) {
  if (data.length < 4 || data[0] !== 0xff || data[1] !== 0xd8) return null
  const startOfFrame = new Set([
    0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf,
  ])
  let offset = 2

  while (offset + 3 < data.length) {
    if (data[offset] !== 0xff) {
      offset += 1
      continue
    }
    const marker = data[offset + 1]
    offset += 2
    if (marker === 0xd8 || marker === 0xd9 || marker === 0x01) continue
    if (offset + 2 > data.length) return null
    const segmentLength = data.readUInt16BE(offset)
    if (segmentLength < 2 || offset + segmentLength > data.length) return null
    if (startOfFrame.has(marker) && segmentLength >= 7) {
      return { width: data.readUInt16BE(offset + 5), height: data.readUInt16BE(offset + 3) }
    }
    offset += segmentLength
  }

  return null
}

function ktx2Dimensions(data) {
  const signature = 'ab4b5458203230bb0d0a1a0a'
  if (data.length < 28 || data.subarray(0, 12).toString('hex') !== signature) return null
  return { width: data.readUInt32LE(20), height: data.readUInt32LE(24) }
}

function webpDimensions(data) {
  if (
    data.length < 30 ||
    data.subarray(0, 4).toString('ascii') !== 'RIFF' ||
    data.subarray(8, 12).toString('ascii') !== 'WEBP'
  ) {
    return null
  }

  let offset = 12
  while (offset + 8 <= data.length) {
    const chunkType = data.subarray(offset, offset + 4).toString('ascii')
    const chunkLength = data.readUInt32LE(offset + 4)
    const payload = offset + 8
    if (payload + chunkLength > data.length) return null

    if (chunkType === 'VP8X' && chunkLength >= 10) {
      const width = 1 + data.readUIntLE(payload + 4, 3)
      const height = 1 + data.readUIntLE(payload + 7, 3)
      return { width, height }
    }
    if (chunkType === 'VP8 ' && chunkLength >= 10) {
      if (data.subarray(payload + 3, payload + 6).toString('hex') !== '9d012a') return null
      return {
        width: data.readUInt16LE(payload + 6) & 0x3fff,
        height: data.readUInt16LE(payload + 8) & 0x3fff,
      }
    }
    if (chunkType === 'VP8L' && chunkLength >= 5 && data[payload] === 0x2f) {
      const byte1 = data[payload + 1]
      const byte2 = data[payload + 2]
      const byte3 = data[payload + 3]
      const byte4 = data[payload + 4]
      return {
        width: 1 + byte1 + ((byte2 & 0x3f) << 8),
        height: 1 + (byte2 >> 6) + (byte3 << 2) + ((byte4 & 0x0f) << 10),
      }
    }

    offset = payload + chunkLength + (chunkLength % 2)
  }

  return null
}

function imageBytes(gltf, binary, image) {
  if (Number.isInteger(image.bufferView) && binary) {
    const view = gltf.bufferViews?.[image.bufferView]
    if (!view || (view.buffer ?? 0) !== 0) return null
    const start = view.byteOffset ?? 0
    return binary.subarray(start, start + view.byteLength)
  }

  if (typeof image.uri === 'string' && image.uri.startsWith('data:')) {
    const separator = image.uri.indexOf(',')
    if (separator === -1) return null
    const metadata = image.uri.slice(0, separator)
    const payload = image.uri.slice(separator + 1)
    return metadata.endsWith(';base64')
      ? Buffer.from(payload, 'base64')
      : Buffer.from(decodeURIComponent(payload))
  }

  return null
}

function textureMetrics(gltf, binary) {
  let maxTextureEdgePx = 0
  const mimeTypes = new Set()
  let unknownDimensions = 0

  for (const image of gltf.images ?? []) {
    if (image.mimeType) mimeTypes.add(image.mimeType)
    const data = imageBytes(gltf, binary, image)
    const dimensions = data
      ? (pngDimensions(data) ??
        jpegDimensions(data) ??
        webpDimensions(data) ??
        ktx2Dimensions(data))
      : null
    if (!dimensions) {
      unknownDimensions += 1
      continue
    }
    maxTextureEdgePx = Math.max(maxTextureEdgePx, dimensions.width, dimensions.height)
  }

  return { maxTextureEdgePx, mimeTypes: [...mimeTypes].sort(), unknownDimensions }
}

function glbMetadata(buffer) {
  const { json: gltf, binary } = parseGlb(buffer)
  const scene = renderedSceneMetrics(gltf)
  const textures = textureMetrics(gltf, binary)
  const extensionsUsed = [...(gltf.extensionsUsed ?? [])].sort()
  const geometryCompression = extensionsUsed.includes('EXT_meshopt_compression')
    ? 'meshopt'
    : extensionsUsed.includes('KHR_draco_mesh_compression')
      ? 'draco'
      : 'none'

  return {
    gltfVersion: gltf.asset?.version ?? null,
    generator: gltf.asset?.generator ?? null,
    copyright: gltf.asset?.copyright ?? null,
    extensionsUsed,
    extensionsRequired: [...(gltf.extensionsRequired ?? [])].sort(),
    geometryCompression,
    textureCompression: extensionsUsed.includes('KHR_texture_basisu')
      ? 'ktx2'
      : extensionsUsed.includes('EXT_texture_webp')
        ? 'webp'
        : 'none',
    scenes: gltf.scenes?.length ?? 0,
    nodes: gltf.nodes?.length ?? 0,
    meshes: gltf.meshes?.length ?? 0,
    primitives: scene.primitives,
    triangles: scene.triangles,
    materials: gltf.materials?.length ?? 0,
    textures: gltf.textures?.length ?? 0,
    images: gltf.images?.length ?? 0,
    maxTextureEdgePx: textures.maxTextureEdgePx,
    imageMimeTypes: textures.mimeTypes,
    imagesWithUnknownDimensions: textures.unknownDimensions,
  }
}

function addIssue(report, severity, code, message) {
  report.issues.push({ severity, code, message })
}

function promotionSeverity(asset) {
  return asset.state !== 'quarantine' || asset.enabled ? 'error' : 'warning'
}

function validateRegistryRecord(asset, report) {
  if (!/^[a-f0-9]{64}$/u.test(asset.sha256)) {
    addIssue(report, 'error', 'INVALID_HASH', 'sha256 must be 64 lowercase hexadecimal characters')
  }

  if (asset.state === 'quarantine') {
    if (asset.enabled) {
      addIssue(report, 'error', 'QUARANTINE_ENABLED', 'quarantine assets must be disabled')
    }
    if (asset.paths.runtime !== null) {
      addIssue(
        report,
        'error',
        'QUARANTINE_RUNTIME_PATH',
        'quarantine assets cannot expose a runtime path',
      )
    }
    addIssue(report, 'warning', 'QUARANTINED', asset.quarantineReasons.join(' '))
    return
  }

  if (!asset.enabled)
    addIssue(report, 'error', 'RUNTIME_DISABLED', `${asset.state} runtime assets must be enabled`)
  if (!asset.paths.runtime) {
    addIssue(report, 'error', 'RUNTIME_PATH_MISSING', `${asset.state} assets need a runtime path`)
  }
  if (asset.license.status !== 'verified') {
    addIssue(report, 'error', 'LICENSE_PENDING', 'runtime assets need a verified license')
  }
  if (asset.provenance.status !== 'verified' || !asset.provenance.distributionApproved) {
    addIssue(report, 'error', 'PROVENANCE_INCOMPLETE', 'runtime assets need verified provenance')
  }
  if (
    asset.state === 'experimental' &&
    asset.paths.runtime &&
    (!asset.paths.runtime.includes('/experimental/') || asset.paths.runtime.includes('/approved/'))
  ) {
    addIssue(
      report,
      'error',
      'EXPERIMENTAL_PATH_INVALID',
      'experimental assets must stay under a clearly separated experimental path',
    )
  }
  if (
    asset.state === 'approved' &&
    asset.paths.runtime &&
    !asset.paths.runtime.includes('/approved/')
  ) {
    addIssue(
      report,
      'error',
      'APPROVED_PATH_INVALID',
      'approved assets must use the approved runtime path',
    )
  }
}

async function locateAsset(asset, report) {
  const pathOrder =
    asset.state === 'quarantine'
      ? [asset.paths.quarantine, asset.paths.previousRuntime]
      : [asset.paths.runtime]
  const candidates = await Promise.all(pathOrder.filter(Boolean).map(fileStatus))
  const files = candidates.filter(Boolean)

  if (files.length === 0) {
    addIssue(
      report,
      promotionSeverity(asset),
      asset.state === 'quarantine' ? 'QUARANTINE_FILE_ABSENT' : 'ASSET_FILE_ABSENT',
      asset.state === 'quarantine'
        ? 'No local quarantine copy is present; this is expected in a clean clone.'
        : 'The approved runtime file is missing.',
    )
    return null
  }

  if (files.length > 1) {
    addIssue(
      report,
      'warning',
      'DUPLICATE_COPIES',
      `Multiple registered copies exist: ${files.map((file) => file.relativePath).join(', ')}`,
    )
  }

  const selected = files[0]
  if (asset.state === 'quarantine' && selected.relativePath === asset.paths.previousRuntime) {
    addIssue(
      report,
      'warning',
      'QUARANTINE_STILL_PUBLIC',
      `Disabled asset still exists at its previous runtime path: ${selected.relativePath}`,
    )
  }
  return selected
}

function validateMetadata(asset, report) {
  const { metadata, file } = report
  const severity = promotionSeverity(asset)

  if (file.size > asset.budget.maxFileBytes) {
    addIssue(
      report,
      severity,
      'FILE_BUDGET_EXCEEDED',
      `${file.size} bytes exceeds ${asset.budget.maxFileBytes}`,
    )
  }
  if (metadata.triangles >= asset.budget.maxTrianglesExclusive) {
    addIssue(
      report,
      severity,
      'TRIANGLE_BUDGET_EXCEEDED',
      `${metadata.triangles} tris does not satisfy < ${asset.budget.maxTrianglesExclusive}`,
    )
  }
  if (metadata.maxTextureEdgePx > asset.budget.maxTextureEdgePx) {
    addIssue(
      report,
      severity,
      'TEXTURE_BUDGET_EXCEEDED',
      `${metadata.maxTextureEdgePx}px exceeds ${asset.budget.maxTextureEdgePx}px`,
    )
  }
  if (metadata.imagesWithUnknownDimensions > 0) {
    addIssue(
      report,
      severity,
      'TEXTURE_DIMENSIONS_UNKNOWN',
      `${metadata.imagesWithUnknownDimensions} embedded/external image(s) could not be measured`,
    )
  }
  if (metadata.geometryCompression !== 'meshopt') {
    addIssue(
      report,
      'warning',
      'MESHOPT_NOT_PRESENT',
      `delivery target is Meshopt-preferred; detected ${metadata.geometryCompression}`,
    )
  }
  const textureDecision = asset.textureCompressionDecision
  const hasBoundedSmallMapDecision =
    textureDecision?.status === 'small-map-exception' &&
    Number.isInteger(textureDecision.maxTextureEdgePx) &&
    metadata.maxTextureEdgePx <= textureDecision.maxTextureEdgePx &&
    typeof textureDecision.reason === 'string' &&
    textureDecision.reason.length > 0
  if (
    metadata.images > 0 &&
    metadata.textureCompression !== 'ktx2' &&
    !hasBoundedSmallMapDecision
  ) {
    addIssue(
      report,
      'warning',
      'KTX2_NOT_PRESENT',
      'textured asset does not use KTX2; promotion requires a measured compatibility decision',
    )
  }
}

async function auditAsset(asset) {
  const report = {
    id: asset.id,
    state: asset.state,
    enabled: asset.enabled,
    fallback: asset.fallback,
    file: null,
    hash: null,
    metadata: null,
    issues: [],
  }

  validateRegistryRecord(asset, report)
  const selected = await locateAsset(asset, report)
  if (!selected) return report
  report.file = { path: selected.relativePath, size: selected.size }

  try {
    const buffer = await readFile(selected.absolutePath)
    report.hash = createHash('sha256').update(buffer).digest('hex')
    if (report.hash !== asset.sha256) {
      addIssue(
        report,
        'error',
        'HASH_MISMATCH',
        `expected ${asset.sha256}, received ${report.hash}`,
      )
    }
    report.metadata = glbMetadata(buffer)
    validateMetadata(asset, report)
  } catch (error) {
    addIssue(
      report,
      'error',
      'GLB_READ_FAILED',
      error instanceof Error ? error.message : String(error),
    )
  }

  return report
}

function summarize(reports) {
  return {
    assets: reports.length,
    approved: reports.filter((report) => report.state === 'approved').length,
    experimental: reports.filter((report) => report.state === 'experimental').length,
    quarantined: reports.filter((report) => report.state === 'quarantine').length,
    filesFound: reports.filter((report) => report.file !== null).length,
    filesAbsent: reports.filter((report) => report.file === null).length,
    errors: reports.flatMap((report) => report.issues).filter((issue) => issue.severity === 'error')
      .length,
    warnings: reports
      .flatMap((report) => report.issues)
      .filter((issue) => issue.severity === 'warning').length,
  }
}

function printHuman(registry, reports, summary) {
  output.log(`Asset audit · registry schema ${registry.schemaVersion}`)
  for (const report of reports) {
    const hasErrors = report.issues.some((issue) => issue.severity === 'error')
    const hasWarnings = report.issues.some((issue) => issue.severity === 'warning')
    const badge = hasErrors ? 'FAIL' : hasWarnings ? 'WARN' : 'PASS'
    output.log(`\n${badge} ${report.id} · ${report.state} · enabled=${report.enabled}`)
    output.log(`  fallback: ${report.fallback.strategy} (${report.fallback.implementation})`)
    if (report.file) output.log(`  file: ${report.file.path} · ${report.file.size} bytes`)
    else output.log('  file: absent')
    if (report.metadata) {
      const meta = report.metadata
      output.log(
        `  GLB: ${meta.triangles} tris · ${meta.primitives} primitives · ${meta.meshes} meshes · ${meta.images} images`,
      )
      output.log(
        `  metadata: ${meta.generator ?? 'unknown generator'} · geometry=${meta.geometryCompression} · textures=${meta.textureCompression}`,
      )
    }
    for (const issue of report.issues) {
      output.log(`  ${issue.severity.toUpperCase()} ${issue.code}: ${issue.message}`)
    }
  }

  output.log(
    `\nSummary: ${summary.assets} assets · ${summary.approved} approved · ${summary.experimental} experimental · ${summary.quarantined} quarantined · ${summary.filesFound} files found · ${summary.filesAbsent} absent · ${summary.errors} errors · ${summary.warnings} warnings`,
  )
}

try {
  const registry = await loadRegistry()
  const reports = await Promise.all(Object.values(registry.models).map(auditAsset))
  const summary = summarize(reports)

  if (args.has('--json'))
    output.log(JSON.stringify({ schemaVersion: 1, summary, assets: reports }, null, 2))
  else printHuman(registry, reports, summary)

  if (summary.errors > 0 || (args.has('--strict') && summary.warnings > 0)) {
    process.exitCode = 1
  }
} catch (error) {
  output.error(error instanceof Error ? error.stack : String(error))
  process.exitCode = 1
}
