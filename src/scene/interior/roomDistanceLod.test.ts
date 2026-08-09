import { VMC_PISO_16 } from '../../data/vmcPiso16'
import { buildPerformanceInteriorLayout } from './performanceInteriorLayout'
import {
  CHAIR_I3_ROOM_DISTANCE_POLICY,
  partitionRoomDistanceLod,
  resolveRoomDistanceLodState,
  validateRoomDistanceLodPolicy,
  VIDEOWALL_LOD2_ROOM_DISTANCE_POLICY,
} from './roomDistanceLod'

describe('room-distance LOD policy', () => {
  it('uses a one-metre hysteresis band and fails invalid samples closed', () => {
    expect(CHAIR_I3_ROOM_DISTANCE_POLICY).toEqual({
      nearFallbackMaxM: 4.5,
      roomDistanceMinM: 5.5,
    })
    expect(VIDEOWALL_LOD2_ROOM_DISTANCE_POLICY).toEqual({
      nearFallbackMaxM: 3.5,
      roomDistanceMinM: 4.5,
    })
    expect(resolveRoomDistanceLodState(5.4, 'near-fallback', CHAIR_I3_ROOM_DISTANCE_POLICY)).toBe(
      'near-fallback',
    )
    expect(resolveRoomDistanceLodState(5.5, 'near-fallback', CHAIR_I3_ROOM_DISTANCE_POLICY)).toBe(
      'room-distance',
    )
    expect(resolveRoomDistanceLodState(4.6, 'room-distance', CHAIR_I3_ROOM_DISTANCE_POLICY)).toBe(
      'room-distance',
    )
    expect(resolveRoomDistanceLodState(4.5, 'room-distance', CHAIR_I3_ROOM_DISTANCE_POLICY)).toBe(
      'near-fallback',
    )
    expect(
      resolveRoomDistanceLodState(Number.NaN, 'room-distance', CHAIR_I3_ROOM_DISTANCE_POLICY),
    ).toBe('near-fallback')
  })

  it('rejects policies without a positive deadband', () => {
    expect(() =>
      validateRoomDistanceLodPolicy({ nearFallbackMaxM: 5, roomDistanceMinM: 5 }),
    ).toThrow(/invalid room-distance/i)
    expect(() =>
      validateRoomDistanceLodPolicy({ nearFallbackMaxM: -1, roomDistanceMinM: 5 }),
    ).toThrow(/invalid room-distance/i)
  })

  it('preserves exact chair, videowall and monitor populations', () => {
    const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
    const camera = [0, 1.65, 0] as const
    const chairs = partitionRoomDistanceLod(
      layout.chairSeats,
      camera,
      new Set(),
      CHAIR_I3_ROOM_DISTANCE_POLICY,
    )
    const videowalls = partitionRoomDistanceLod(
      layout.videoWallBezels,
      camera,
      new Set(),
      VIDEOWALL_LOD2_ROOM_DISTANCE_POLICY,
    )

    expect(layout.chairSeats).toHaveLength(176)
    expect(chairs.nearFallback.length + chairs.roomDistance.length).toBe(176)
    expect(new Set([...chairs.nearFallback, ...chairs.roomDistance].map(({ id }) => id)).size).toBe(
      176,
    )
    expect(layout.videoWallScreens).toHaveLength(98)
    expect(videowalls.nearFallback.length + videowalls.roomDistance.length).toBe(98)
    expect(
      new Set([...videowalls.nearFallback, ...videowalls.roomDistance].map(({ id }) => id)).size,
    ).toBe(98)
    expect(layout.monitorFrames).toHaveLength(130)
  })

  it('keeps a placement stable inside the deadband and rejects duplicate roots', () => {
    const placement = { id: 'chair:1', position: [5, 0, 0] as const }
    const retained = partitionRoomDistanceLod(
      [placement],
      [0, 0, 0],
      new Set(['chair:1']),
      CHAIR_I3_ROOM_DISTANCE_POLICY,
    )
    const notEntered = partitionRoomDistanceLod(
      [placement],
      [0, 0, 0],
      new Set(),
      CHAIR_I3_ROOM_DISTANCE_POLICY,
    )

    expect(retained.roomDistance).toEqual([placement])
    expect(notEntered.nearFallback).toEqual([placement])
    expect(() =>
      partitionRoomDistanceLod(
        [placement, placement],
        [0, 0, 0],
        new Set(),
        CHAIR_I3_ROOM_DISTANCE_POLICY,
      ),
    ).toThrow(/duplicate/i)
  })
})
