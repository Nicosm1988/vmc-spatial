import { describe, expect, it } from 'vitest'
import {
  resolveControl3TowerAsset,
  resolveGoldenTowerAsset,
  resolveTowerExteriorVariant,
} from './towerExteriorAsset'

describe('experimental tower exterior selection', () => {
  it('keeps the procedural exterior as the default and requires an explicit A/B query', () => {
    expect(resolveTowerExteriorVariant('')).toBe('procedural-demo')
    expect(resolveTowerExteriorVariant('?towerExterior=procedural')).toBe('procedural-demo')
    expect(resolveTowerExteriorVariant('?towerExterior=golden-01')).toBe('golden-01-experimental')
    expect(resolveTowerExteriorVariant('?towerExterior=gcba-control3', true)).toBe(
      'gcba-control3-local-review',
    )
    expect(resolveTowerExteriorVariant('?towerExterior=gcba-control3', false)).toBe(
      'procedural-demo',
    )
  })

  it.each([
    ['near', 'lod0'],
    ['mid', 'lod1'],
    ['far', 'lod2'],
  ] as const)('maps %s detail to the experimental %s file', (detail, lod) => {
    const asset = resolveGoldenTowerAsset(detail)

    expect(asset.state).toBe('experimental')
    expect(asset.url).toBe(
      `/assets/experimental/models/vmc-tower-exterior-golden-01-${lod}.experimental.glb`,
    )
  })

  it.each([
    ['near', 'LOD0'],
    ['mid', 'LOD1'],
    ['far', 'LOD2'],
  ] as const)('maps %s detail to the local Control 3 %s working file', (detail, lod) => {
    const asset = resolveControl3TowerAsset(detail)

    expect(asset.state).toBe('local-review')
    expect(asset.id).toContain(lod)
    expect(asset.url).toBe(
      `/blender/exports/VMC_TOWER_GCBA_PBR_CONTROL3_01_${lod}.working.glb`,
    )
  })
})
