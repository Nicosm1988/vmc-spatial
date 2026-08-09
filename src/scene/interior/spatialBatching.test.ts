import { describe, expect, it } from 'vitest'
import { VMC_PISO_16 } from '../../data/vmcPiso16'
import { adaptChairI3AssetPlacements } from './chairAsset'
import { buildPerformanceInteriorLayout } from './performanceInteriorLayout'
import type { PerformanceInstance } from './performanceInteriorLayout'
import {
  distanceToPartition,
  partitionInstances,
  resolveSpatialLod,
  ROOM_DISTANCE_INSTANCE_CELL_SIZE_M,
  type SpatialLodPolicy,
} from './spatialBatching'

function placement(id: string, x: number, z: number): PerformanceInstance {
  return {
    id,
    ownerId: 'test',
    position: [x, 0.75, z],
    rotation: [0, 0, 0],
    scale: [1.6, 0.8, 0.8],
    color: '#ffffff',
  }
}

describe('interior spatial batching', () => {
  it('emits every placement once in stable world-space cells', () => {
    const source = [
      placement('c', 11, 1),
      placement('a', -1, -1),
      placement('b', 1, 1),
      placement('d', 11, 12),
    ]
    const partitions = partitionInstances(source, 10)

    expect(partitions.map((partition) => partition.key)).toEqual(['-1:-1', '0:0', '1:0', '1:1'])
    expect(
      partitions.flatMap((partition) => partition.placements.map(({ id }) => id)).sort(),
    ).toEqual(source.map(({ id }) => id).sort())
    expect(new Set(partitions.flatMap((partition) => partition.placements)).size).toBe(
      source.length,
    )
    expect(partitions.every((partition) => partition.radiusM > 0)).toBe(true)
  })

  it('measures distance to the conservative partition bound', () => {
    const [partition] = partitionInstances([placement('a', 0, 0)], 10)
    expect(partition).toBeDefined()
    if (!partition) return
    expect(distanceToPartition([0, 0.75, 0], partition)).toBe(0)
    expect(distanceToPartition([20, 0.75, 0], partition)).toBeCloseTo(20 - partition.radiusM, 6)
  })

  it('keeps all 176 canonical I3 chairs while making the field independently cullable', () => {
    const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
    const chairs = adaptChairI3AssetPlacements(layout.chairSeats)
    const partitions = partitionInstances(chairs, ROOM_DISTANCE_INSTANCE_CELL_SIZE_M)
    const partitionedChairs = partitions.flatMap((partition) => partition.placements)

    expect(chairs).toHaveLength(176)
    expect(partitionedChairs).toHaveLength(176)
    expect(new Set(partitionedChairs.map(({ id }) => id)).size).toBe(176)
    expect(partitions.length).toBeGreaterThan(1)
    expect(Math.max(...partitions.map(({ placements }) => placements.length))).toBeLessThan(176)
  })

  it('uses hysteresis at the near and cull boundaries', () => {
    const policy: SpatialLodPolicy = {
      nearDistanceM: 10,
      cullDistanceM: 30,
      hysteresisM: 2,
    }

    expect(resolveSpatialLod(9, null, policy)).toBe('near')
    expect(resolveSpatialLod(11.5, 'near', policy)).toBe('near')
    expect(resolveSpatialLod(12.1, 'near', policy)).toBe('far')
    expect(resolveSpatialLod(9, 'far', policy)).toBe('far')
    expect(resolveSpatialLod(7.9, 'far', policy)).toBe('near')
    expect(resolveSpatialLod(30.5, 'far', policy)).toBe('far')
    expect(resolveSpatialLod(32.1, 'far', policy)).toBe('culled')
    expect(resolveSpatialLod(28.5, 'culled', policy)).toBe('culled')
    expect(resolveSpatialLod(27.9, 'culled', policy)).toBe('far')
  })

  it('rejects invalid cells, distances and policies', () => {
    expect(() => partitionInstances([], 0)).toThrow(/cell size/i)
    expect(() => resolveSpatialLod(Number.NaN, null)).toThrow(/distance/i)
    expect(() =>
      resolveSpatialLod(4, null, { nearDistanceM: 8, cullDistanceM: 7, hysteresisM: 1 }),
    ).toThrow(/thresholds/i)
  })
})
