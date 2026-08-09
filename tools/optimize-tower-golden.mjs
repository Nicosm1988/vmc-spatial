#!/usr/bin/env node

import { createHash } from 'node:crypto'
import { mkdir, readFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { spawnSync } from 'node:child_process'
import process from 'node:process'

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const cli = resolve(repoRoot, 'node_modules/.bin/gltf-transform')
const sourceDir = resolve(repoRoot, 'blender/exports')
const runtimeDir = resolve(repoRoot, 'public/assets/experimental/models')
const assetStem = 'VMC_TOWER_EXTERIOR_GOLDEN_01'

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

await mkdir(runtimeDir, { recursive: true })

for (const lod of [0, 1, 2]) {
  const input = resolve(sourceDir, `${assetStem}_LOD${lod}.working.glb`)
  const output = resolve(
    runtimeDir,
    `vmc-tower-exterior-golden-01-lod${lod}.experimental.glb`,
  )

  // Keep named semantic nodes and extras intact: runtime uses those groups to
  // fade shell/core independently at the shared floor-16 datum.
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
  const sha256 = createHash('sha256').update(buffer).digest('hex')
  process.stdout.write(
    `${assetStem}_LOD${lod} ${buffer.byteLength} bytes sha256=${sha256}\n`,
  )
}

process.stdout.write(
  'Experimental GLBs built and validated. Visual approval and production promotion remain separate.\n',
)
