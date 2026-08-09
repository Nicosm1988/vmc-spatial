import { ENTRY_CORE_EDGE_INDEX, VMC_PISO_16 } from '../../data/vmcPiso16'
import { wallGeom } from '../../lib/geometry'
import type { Zone } from '../../types'
import * as THREE from 'three'
import { GOLDEN_CHAIR_BOUNDS } from './proceduralFurniture'
import {
  buildPerformanceInteriorLayout,
  CORE_WALL_JOIN_OVERLAP_M,
  countPerformanceInstances,
  ENTRY_DOOR_POCKET_CLEARANCE_M,
  PRESENTATION_CEILING_ID,
  PRESENTATION_ENTRY_ID,
  PRESENTATION_ENVELOPE_ID,
  PRESENTATION_HERO_SCREEN_ID,
  resolveEntryDoorDimensions,
  resolveSlidingDoorLeafPosition,
  resolveVideoWallArchitecture,
  type PerformanceInstance,
} from './performanceInteriorLayout'

function worldFromZone(zone: Zone, localX: number, localZ: number) {
  const rotation = -(zone.rot ?? 0)
  const cosine = Math.cos(rotation)
  const sine = Math.sin(rotation)
  return [
    zone.cx / 1000 + localX * cosine + localZ * sine,
    zone.cy / 1000 - localX * sine + localZ * cosine,
  ] as const
}

function expectPosition(
  placement: PerformanceInstance | undefined,
  expected: readonly [number, number, number],
) {
  expect(placement).toBeDefined()
  placement?.position.forEach((value, index) => {
    expect(value).toBeCloseTo(expected[index]!, 6)
  })
}

function expectRotationEquivalent(placement: PerformanceInstance | undefined, rotationY: number) {
  expect(placement).toBeDefined()
  if (!placement) return
  const actual = new THREE.Quaternion().setFromEuler(new THREE.Euler(...placement.rotation))
  const expected = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, rotationY, 0))
  expect(Math.abs(actual.dot(expected))).toBeCloseTo(1, 8)
}

interface Footprint2D {
  center: THREE.Vector3
  xAxis: THREE.Vector3
  zAxis: THREE.Vector3
  halfWidth: number
  halfDepth: number
}

function footprint2D(placement: PerformanceInstance, width: number, depth: number): Footprint2D {
  const quaternion = new THREE.Quaternion().setFromEuler(new THREE.Euler(...placement.rotation))
  return {
    center: new THREE.Vector3(placement.position[0], 0, placement.position[2]),
    xAxis: new THREE.Vector3(1, 0, 0).applyQuaternion(quaternion).setY(0).normalize(),
    zAxis: new THREE.Vector3(0, 0, 1).applyQuaternion(quaternion).setY(0).normalize(),
    halfWidth: width / 2,
    halfDepth: depth / 2,
  }
}

function footprintPenetration(a: Footprint2D, b: Footprint2D) {
  const delta = b.center.clone().sub(a.center)
  let penetration = Number.POSITIVE_INFINITY
  for (const axis of [a.xAxis, a.zAxis, b.xAxis, b.zAxis]) {
    const centerDistance = Math.abs(delta.dot(axis))
    const aRadius =
      a.halfWidth * Math.abs(a.xAxis.dot(axis)) + a.halfDepth * Math.abs(a.zAxis.dot(axis))
    const bRadius =
      b.halfWidth * Math.abs(b.xAxis.dot(axis)) + b.halfDepth * Math.abs(b.zAxis.dot(axis))
    const axisPenetration = aRadius + bRadius - centerDistance
    if (axisPenetration <= 0) return 0
    penetration = Math.min(penetration, axisPenetration)
  }
  return penetration
}

function planarDirection(placement: PerformanceInstance, localDirection: THREE.Vector3) {
  const quaternion = new THREE.Quaternion().setFromEuler(new THREE.Euler(...placement.rotation))
  return localDirection.clone().applyQuaternion(quaternion).setY(0).normalize()
}

function segmentEndpoints(placement: PerformanceInstance) {
  const halfLength = placement.scale[0] / 2
  const tangentX = Math.cos(placement.rotation[1])
  const tangentZ = -Math.sin(placement.rotation[1])
  return [
    new THREE.Vector2(
      placement.position[0] - tangentX * halfLength,
      placement.position[2] - tangentZ * halfLength,
    ),
    new THREE.Vector2(
      placement.position[0] + tangentX * halfLength,
      placement.position[2] + tangentZ * halfLength,
    ),
  ] as const
}

describe('performance interior layout', () => {
  it('retains the detailed renderer inventory with stable source ownership', () => {
    const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
    const validOwners = new Set([
      ...VMC_PISO_16.zonas.map((zone) => zone.id),
      ...VMC_PISO_16.videoWalls.map((wall) => wall.id),
      PRESENTATION_ENVELOPE_ID,
      PRESENTATION_CEILING_ID,
      PRESENTATION_ENTRY_ID,
      PRESENTATION_HERO_SCREEN_ID,
    ])
    const benches = VMC_PISO_16.zonas.filter((zone) => zone.kind === 'bench')
    const roundTables = VMC_PISO_16.zonas.filter((zone) => zone.kind === 'circular')
    const diningTables = VMC_PISO_16.zonas.filter((zone) => zone.kind === 'comedor')
    const offices = VMC_PISO_16.zonas.filter((zone) => zone.kind === 'oficina')
    const workstationCount = benches.reduce((total, zone) => total + (zone.pairs ?? 3) * 2, 0)
    const meetingOffices = offices.filter(
      (zone) => (zone.w ?? 3800) >= 5000 && (zone.h ?? 2600) >= 4500,
    )
    const chairCount =
      workstationCount +
      roundTables.length * 5 +
      diningTables.length * 8 +
      meetingOffices.length * 8 +
      (offices.length - meetingOffices.length)
    const videoScreenCount = VMC_PISO_16.videoWalls.reduce(
      (total, wall) => total + wall.pantallas,
      0,
    )

    expect(workstationCount).toBe(130)
    expect(videoScreenCount).toBe(98)
    expect(chairCount).toBe(176)
    expect(layout.windowGlass).toHaveLength(30)
    expect(layout.windowShades).toHaveLength(30)
    expect(layout.windowShadeCassettes).toHaveLength(30)
    expect(layout.videoWallShells).toHaveLength(VMC_PISO_16.videoWalls.length)
    expect(layout.videoWallScreens).toHaveLength(videoScreenCount)
    expect(layout.videoWallBezels).toHaveLength(videoScreenCount)
    expect(layout.entryDoorFrames).toHaveLength(3)
    expect(layout.entryDoorLeaves).toHaveLength(2)
    expect(layout.entryDoorSensors).toHaveLength(1)
    expect(layout.heroScreenFrames).toHaveLength(1)
    expect(layout.heroScreens).toHaveLength(1)
    expect(layout.heroScreenBackdrops).toHaveLength(1)
    expect(layout.heroScreenPlinths).toHaveLength(0)
    expect(layout.heroPlanterPots).toHaveLength(2)
    expect(layout.heroPlantLeaves).toHaveLength(10)
    expect(layout.deskDividers).toHaveLength(benches.length)
    expect(layout.tableTops).toHaveLength(benches.length * 2 + diningTables.length + offices.length)
    expect(layout.tableBases).toHaveLength(benches.length * 2)
    expect(layout.storagePedestals).toHaveLength(workstationCount)
    expect(layout.storageDrawerFronts).toHaveLength(workstationCount * 3)
    expect(layout.keyboardBodies).toHaveLength(workstationCount)
    expect(layout.mouseBodies).toHaveLength(workstationCount)
    expect(layout.tableLegs).toHaveLength(diningTables.length * 4 + meetingOffices.length * 2)
    expect(layout.monitorFrames).toHaveLength(workstationCount)
    expect(layout.monitorScreens).toHaveLength(workstationCount)
    expect(layout.chairSeats).toHaveLength(chairCount)
    expect(layout.chairBackMesh).toHaveLength(chairCount)
    expect(layout.chairBackFrames).toHaveLength(chairCount * 7)
    expect(layout.chairArmrests).toHaveLength(chairCount * 4)
    expect(layout.chairSpokes).toHaveLength(chairCount * 5)
    expect(layout.chairCasters).toHaveLength(chairCount * 5)
    expect(layout.structuralColumns).toHaveLength(3)
    expect(layout.ceilingPanels.length).toBeGreaterThan(0)
    expect(layout.ceilingLights.length).toBeGreaterThan(0)
    expect(layout.ceilingVents.length).toBeGreaterThan(0)
    expect(
      layout.ceilingPanels.every(
        (panel) => panel.position[1] + panel.scale[1] / 2 < VMC_PISO_16.alturaLibre / 1000,
      ),
    ).toBe(true)
    expect(
      layout.ceilingLights.every((light) => {
        const matchingPanel = layout.ceilingPanels.find(
          (panel) =>
            panel.position[0] === light.position[0] && panel.position[2] === light.position[2],
        )
        return Boolean(
          matchingPanel &&
          light.position[1] + light.scale[1] / 2 <
            matchingPanel.position[1] - matchingPanel.scale[1] / 2,
        )
      }),
    ).toBe(true)
    expect(countPerformanceInstances(layout)).toBeGreaterThan(982)

    const ids = Object.values(layout).flatMap((placements) =>
      placements.map((placement: PerformanceInstance) => placement.id),
    )
    expect(new Set(ids).size).toBe(ids.length)

    for (const placements of Object.values(layout)) {
      for (const placement of placements) {
        expect(validOwners.has(placement.ownerId)).toBe(true)
        expect(placement.id.startsWith(`${placement.ownerId}:`)).toBe(true)
      }
    }
  })

  it('reproduces DeskBench side offsets and orientations from the detailed renderer', () => {
    const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
    const zone = VMC_PISO_16.zonas.find((candidate) => candidate.id === 'cl1')!
    const rotation = -(zone.rot ?? 0)
    const deskWidth =
      (VMC_PISO_16.relevamiento?.find((measurement) => measurement.element === 'desk-width')
        ?.valueMm ?? 1600) / 1000
    const deskDepth =
      (VMC_PISO_16.relevamiento?.find((measurement) => measurement.element === 'desk-depth')
        ?.valueMm ?? 860) / 1000
    const deskRowZ = deskDepth / 2 + 0.03
    const benchLength = (zone.pairs ?? 3) * deskWidth
    const firstX = -benchLength / 2 + deskWidth / 2
    const [negativeTopX, negativeTopZ] = worldFromZone(zone, 0, -deskRowZ)
    const [positiveTopX, positiveTopZ] = worldFromZone(zone, 0, deskRowZ)
    const negativeTop = layout.tableTops.find((item) => item.id === 'cl1:bench-top:0')
    const positiveTop = layout.tableTops.find((item) => item.id === 'cl1:bench-top:1')

    expectPosition(negativeTop, [negativeTopX, 0.74, negativeTopZ])
    expectPosition(positiveTop, [positiveTopX, 0.74, positiveTopZ])
    expect(negativeTop?.scale).toEqual([benchLength, 0.05, deskDepth])
    expect(negativeTop?.rotation[1]).toBeCloseTo(rotation, 8)

    const [negativeMonitorX, negativeMonitorZ] = worldFromZone(zone, firstX, -0.21)
    const [positiveMonitorX, positiveMonitorZ] = worldFromZone(zone, firstX, 0.21)
    const negativeMonitor = layout.monitorFrames.find((item) => item.id === 'cl1:monitor-frame:0')
    const positiveMonitor = layout.monitorFrames.find((item) => item.id === 'cl1:monitor-frame:1')
    expectPosition(negativeMonitor, [negativeMonitorX, 1.02, negativeMonitorZ])
    expectPosition(positiveMonitor, [positiveMonitorX, 1.02, positiveMonitorZ])
    expect(negativeMonitor?.rotation[1]).toBeCloseTo(rotation + Math.PI, 8)
    expect(positiveMonitor?.rotation[1]).toBeCloseTo(rotation, 8)

    // Seat centers include the chair-local z=0.02 offset after each side rotation.
    const chairSeatCenterZ = deskRowZ + deskDepth / 2 + 0.45 - 0.02
    const [negativeChairX, negativeChairZ] = worldFromZone(zone, firstX, -chairSeatCenterZ)
    const [positiveChairX, positiveChairZ] = worldFromZone(zone, firstX, chairSeatCenterZ)
    const negativeChair = layout.chairSeats.find((item) => item.id === 'cl1:chair-seat:0')
    const positiveChair = layout.chairSeats.find((item) => item.id === 'cl1:chair-seat:1')
    expectPosition(negativeChair, [negativeChairX, 0.49, negativeChairZ])
    expectPosition(positiveChair, [positiveChairX, 0.49, positiveChairZ])
    expectRotationEquivalent(negativeChair, rotation)
    expectRotationEquivalent(positiveChair, rotation + Math.PI)
  })

  it('keeps all bench seats facing their monitors without cross-island chair collisions', () => {
    const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
    const benchOwners = new Set(
      VMC_PISO_16.zonas.filter((zone) => zone.kind === 'bench').map((zone) => zone.id),
    )
    const chairs = layout.chairSeats.filter((chair) => benchOwners.has(chair.ownerId))
    const monitors = new Map(
      layout.monitorFrames.map((monitor) => [
        `${monitor.ownerId}:${monitor.id.split(':').at(-1)}`,
        monitor,
      ]),
    )

    expect(chairs).toHaveLength(130)
    expect(monitors.size).toBe(130)
    chairs.forEach((chair) => {
      const monitor = monitors.get(`${chair.ownerId}:${chair.id.split(':').at(-1)}`)
      expect(monitor).toBeDefined()
      if (!monitor) return
      const chairToMonitor = new THREE.Vector3(
        monitor.position[0] - chair.position[0],
        0,
        monitor.position[2] - chair.position[2],
      ).normalize()
      const monitorToChair = chairToMonitor.clone().multiplyScalar(-1)
      expect(
        planarDirection(chair, new THREE.Vector3(0, 0, 1)).dot(chairToMonitor),
      ).toBeGreaterThan(0.999)
      expect(
        planarDirection(monitor, new THREE.Vector3(0, 0, 1)).dot(monitorToChair),
      ).toBeGreaterThan(0.999)
    })

    const collisions: string[] = []
    for (let firstIndex = 0; firstIndex < chairs.length; firstIndex += 1) {
      const first = chairs[firstIndex]!
      const firstFootprint = footprint2D(
        first,
        GOLDEN_CHAIR_BOUNDS.width,
        GOLDEN_CHAIR_BOUNDS.depth,
      )
      for (let secondIndex = firstIndex + 1; secondIndex < chairs.length; secondIndex += 1) {
        const second = chairs[secondIndex]!
        if (first.ownerId === second.ownerId) continue
        const penetration = footprintPenetration(
          firstFootprint,
          footprint2D(second, GOLDEN_CHAIR_BOUNDS.width, GOLDEN_CHAIR_BOUNDS.depth),
        )
        if (penetration > 0) {
          collisions.push(`${first.id} <> ${second.id}: ${Math.round(penetration * 1000)}mm`)
        }
      }
    }
    expect(collisions).toEqual([])

    const cl11 = VMC_PISO_16.zonas.find((zone) => zone.id === 'cl11')!
    const cl11Pad = layout.accentPads.find((pad) => pad.ownerId === 'cl11')!
    expect(
      Math.hypot(cl11Pad.position[0] - cl11.cx / 1000, cl11Pad.position[2] - cl11.cy / 1000),
    ).toBeCloseTo(0.18, 8)
  })

  it('keeps opposing workstations consistently handed and pedestals clear of frame posts', () => {
    const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
    const benchOwners = new Set(
      VMC_PISO_16.zonas.filter((zone) => zone.kind === 'bench').map((zone) => zone.id),
    )
    const chairs = layout.chairSeats.filter((chair) => benchOwners.has(chair.ownerId))
    const mouseByStation = new Map(
      layout.mouseBodies.map((mouse) => [`${mouse.ownerId}:${mouse.id.split(':').at(-1)}`, mouse]),
    )
    const pedestalByStation = new Map(
      layout.storagePedestals.map((pedestal) => [
        `${pedestal.ownerId}:${pedestal.id.split(':').at(-1)}`,
        pedestal,
      ]),
    )

    chairs.forEach((chair) => {
      const stationKey = `${chair.ownerId}:${chair.id.split(':').at(-1)}`
      const mouse = mouseByStation.get(stationKey)
      const pedestal = pedestalByStation.get(stationKey)
      expect(mouse).toBeDefined()
      expect(pedestal).toBeDefined()
      if (!mouse || !pedestal) return
      const userRight = planarDirection(chair, new THREE.Vector3(1, 0, 0))
      const mouseOffset = new THREE.Vector3(
        mouse.position[0] - chair.position[0],
        0,
        mouse.position[2] - chair.position[2],
      )
      const pedestalOffset = new THREE.Vector3(
        pedestal.position[0] - chair.position[0],
        0,
        pedestal.position[2] - chair.position[2],
      )
      expect(mouseOffset.dot(userRight)).toBeGreaterThan(0.4)
      expect(pedestalOffset.dot(userRight)).toBeLessThan(-0.25)
    })

    const postXRatios = [-0.48, 0, 0.48] as const
    const clearances: number[] = []
    layout.storagePedestals.forEach((pedestal) => {
      const ownerBases = layout.tableBases.filter((base) => base.ownerId === pedestal.ownerId)
      const base = ownerBases.reduce((closest, candidate) => {
        const distance = Math.hypot(
          pedestal.position[0] - candidate.position[0],
          pedestal.position[2] - candidate.position[2],
        )
        const closestDistance = Math.hypot(
          pedestal.position[0] - closest.position[0],
          pedestal.position[2] - closest.position[2],
        )
        return distance < closestDistance ? candidate : closest
      })
      const inverseBaseRotation = new THREE.Quaternion()
        .setFromEuler(new THREE.Euler(...base.rotation))
        .invert()
      const pedestalInBase = new THREE.Vector3(
        pedestal.position[0] - base.position[0],
        0,
        pedestal.position[2] - base.position[2],
      ).applyQuaternion(inverseBaseRotation)
      const pedestalHalfWidth = pedestal.scale[0] / 2
      const postHalfWidth = (base.scale[0] * 0.016) / 2
      postXRatios.forEach((ratio) => {
        clearances.push(
          Math.abs(pedestalInBase.x - ratio * base.scale[0]) - pedestalHalfWidth - postHalfWidth,
        )
      })
    })
    expect(Math.min(...clearances)).toBeGreaterThan(0.02)
  })

  it('closes the four structural videowall edges and keeps every screen horizontal', () => {
    const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
    const edgeByWallId = new Map([
      ['vw-no', 0],
      ['vw-ne', 1],
      ['vw-se', 3],
      ['vw-so', 4],
    ])
    for (const wall of VMC_PISO_16.videoWalls) {
      const shell = layout.videoWallShells.find((item) => item.ownerId === wall.id)
      const edgeIndex = edgeByWallId.get(wall.id)
      expect(edgeIndex).toBeDefined()
      const start = VMC_PISO_16.core[edgeIndex!]
      const end = VMC_PISO_16.core[(edgeIndex! + 1) % VMC_PISO_16.core.length]
      expect(start).toBeDefined()
      expect(end).toBeDefined()
      expect([wall.x1, wall.y1, wall.x2, wall.y2]).toEqual([start!.x, start!.y, end!.x, end!.y])
      const expectedLength = Math.hypot(end!.x - start!.x, end!.y - start!.y) / 1000
      expect(shell?.position[0]).toBeCloseTo((start!.x + end!.x) / 2000, 8)
      expect(shell?.position[1]).toBe(1.55)
      expect(shell?.position[2]).toBeCloseTo((start!.y + end!.y) / 2000, 8)
      expect(shell?.scale[0]).toBeCloseTo(expectedLength + CORE_WALL_JOIN_OVERLAP_M, 8)
      const authored = wallGeom(wall)
      expect(shell?.position[0]).toBeCloseTo(authored.cx / 1000, 8)
      expect(shell?.position[2]).toBeCloseTo(authored.cy / 1000, 8)
      expect(shell?.scale[0]).toBeCloseTo(authored.len / 1000 + CORE_WALL_JOIN_OVERLAP_M, 8)
      expect(shell?.scale.slice(1)).toEqual([3.1, 0.14])
      const shellEndpoints = segmentEndpoints(shell!)
      ;[start!, end!].forEach((vertex) => {
        const coreVertex = new THREE.Vector2(vertex.x / 1000, vertex.y / 1000)
        const nearestEndpointDistance = Math.min(
          ...shellEndpoints.map((endpoint) => endpoint.distanceTo(coreVertex)),
        )
        expect(nearestEndpointDistance).toBeCloseTo(CORE_WALL_JOIN_OVERLAP_M / 2, 8)
      })
      const screens = layout.videoWallScreens.filter((item) => item.ownerId === wall.id)
      expect(screens).toHaveLength(wall.pantallas)
      expect(screens.every((screen) => screen.scale[0] > screen.scale[1])).toBe(true)
      screens.forEach((screen) => expect(screen.scale[0] / screen.scale[1]).toBeCloseTo(16 / 9, 8))
    }

    const architecture = resolveVideoWallArchitecture(VMC_PISO_16)
    expect(architecture.entry).not.toBeNull()
    const entryStart = VMC_PISO_16.core[ENTRY_CORE_EDGE_INDEX]!
    const entryEnd = VMC_PISO_16.core[(ENTRY_CORE_EDGE_INDEX + 1) % VMC_PISO_16.core.length]!
    expect(architecture.entry?.centerX).toBeCloseTo((entryStart.x + entryEnd.x) / 2000, 8)
    expect(architecture.entry?.centerZ).toBeCloseTo((entryStart.y + entryEnd.y) / 2000, 8)
    expect(architecture.entry?.length).toBeCloseTo(
      Math.hypot(entryEnd.x - entryStart.x, entryEnd.y - entryStart.y) / 1000,
      8,
    )
    architecture.walls.forEach((structure) => {
      const shell = layout.videoWallShells.find((item) => item.ownerId === structure.ownerId)
      expect(shell?.position).toEqual([structure.centerX, 1.55, structure.centerZ])
      expect(shell?.scale[0]).toBeCloseTo(structure.length + CORE_WALL_JOIN_OVERLAP_M, 8)
      expect(shell?.rotation[1]).toBe(structure.rotationY)
    })
  })

  it('uses the structural wall itself below each videowall without furniture blocks', () => {
    const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
    const wallOwners = new Set(VMC_PISO_16.videoWalls.map((wall) => wall.id))
    const equipmentCollections = [
      layout.tableTops,
      layout.tableBases,
      layout.tableLegs,
      layout.storagePedestals,
      layout.storageDrawerFronts,
      layout.roundTableTops,
      layout.roundPedestals,
      layout.chairSeats,
      layout.monitorFrames,
      layout.monitorScreens,
    ]

    expect(
      equipmentCollections.flat().every((placement) => !wallOwners.has(placement.ownerId)),
    ).toBe(true)
    layout.videoWallShells.forEach((shell) => {
      expect(shell.position[1] - shell.scale[1] / 2).toBeCloseTo(0, 8)
      const screens = layout.videoWallScreens.filter((screen) => screen.ownerId === shell.ownerId)
      expect(screens.length).toBeGreaterThan(0)
      expect(screens.every((screen) => screen.position[1] - screen.scale[1] / 2 > 0.6)).toBe(true)
    })
  })

  it('keeps migrated videowall displays on the room-facing side', () => {
    const migrated = {
      ...VMC_PISO_16,
      videoWalls: VMC_PISO_16.videoWalls.map((wall) => ({ ...wall, flip: true })),
    }
    const layout = buildPerformanceInteriorLayout(migrated, 'none')

    layout.videoWallShells.forEach((shell) => {
      const screen = layout.videoWallScreens.find((item) => item.ownerId === shell.ownerId)
      expect(screen).toBeDefined()
      const normalX = Math.sin(shell.rotation[1])
      const normalZ = Math.cos(shell.rotation[1])
      const signedOffset =
        (screen!.position[0] - shell.position[0]) * normalX +
        (screen!.position[2] - shell.position[2]) * normalZ
      expect(signedOffset).toBeGreaterThan(0.09)
    })
  })

  it('restores the two-leaf entrance, the facing hero display and the tip meeting office', () => {
    const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
    const office = VMC_PISO_16.zonas.find((zone) => zone.id === 'of-central')
    expect(office?.kind).toBe('oficina')
    expect(office?.w).toBe(5600)
    expect(office?.h).toBe(5200)
    expect(layout.entryDoorLeaves).toHaveLength(2)
    const closedLeafWidth = layout.entryDoorLeaves.reduce((sum, leaf) => sum + leaf.scale[0], 0)
    const entry = resolveVideoWallArchitecture(VMC_PISO_16).entry
    const door = resolveEntryDoorDimensions(entry!.length)
    expect(closedLeafWidth).toBeCloseTo(door.openingWidth, 8)
    const sideReturns = layout.entryDoorFrames.filter((item) =>
      item.id.includes('door-side-return'),
    )
    expect(sideReturns).toHaveLength(2)
    sideReturns.forEach((sideReturn) => {
      expect(sideReturn.scale[0] - door.leafWidth).toBeGreaterThanOrEqual(
        ENTRY_DOOR_POCKET_CLEARANCE_M - 1e-8,
      )
    })

    const tangent = new THREE.Vector2(Math.cos(entry!.rotationY), -Math.sin(entry!.rotationY))
    const projectOnEntry = (position: readonly [number, number, number]) =>
      new THREE.Vector2(position[0] - entry!.centerX, position[2] - entry!.centerZ).dot(tangent)
    const openLeaves = layout.entryDoorLeaves.map((leaf, index) =>
      resolveSlidingDoorLeafPosition(leaf, index === 0 ? -1 : 1, 1),
    )
    expect(projectOnEntry(openLeaves[0]!) + door.leafWidth / 2).toBeCloseTo(-door.leafWidth, 8)
    expect(projectOnEntry(openLeaves[1]!) - door.leafWidth / 2).toBeCloseTo(door.leafWidth, 8)
    expect(Math.abs(projectOnEntry(openLeaves[0]!)) + door.leafWidth / 2).toBeLessThanOrEqual(
      entry!.length / 2 - ENTRY_DOOR_POCKET_CLEARANCE_M + 1e-8,
    )
    expect(Math.abs(projectOnEntry(openLeaves[1]!)) + door.leafWidth / 2).toBeLessThanOrEqual(
      entry!.length / 2 - ENTRY_DOOR_POCKET_CLEARANCE_M + 1e-8,
    )

    const heroScreen = layout.heroScreens[0]
    expect(heroScreen).toBeDefined()
    expect(heroScreen!.scale[0] / heroScreen!.scale[1]).toBeCloseTo(16 / 9, 8)
    expect(heroScreen!.scale[0] * heroScreen!.scale[1]).toBeCloseTo(
      door.openingWidth * (door.doorHeight - 0.06),
      8,
    )
    const outward = new THREE.Vector2(Math.sin(entry!.rotationY), Math.cos(entry!.rotationY))
    const lateral = new THREE.Vector2(Math.cos(entry!.rotationY), -Math.sin(entry!.rotationY))
    const entryToScreen = new THREE.Vector2(
      heroScreen!.position[0] - entry!.centerX,
      heroScreen!.position[2] - entry!.centerZ,
    )
    expect(Math.abs(entryToScreen.dot(lateral))).toBeLessThan(1e-8)
    expect(entryToScreen.dot(outward)).toBeGreaterThan(7.8)
    const screenFacing = planarDirection(heroScreen!, new THREE.Vector3(0, 0, 1))
    const screenToEntry = new THREE.Vector3(
      entry!.centerX - heroScreen!.position[0],
      0,
      entry!.centerZ - heroScreen!.position[2],
    ).normalize()
    expect(screenFacing.dot(screenToEntry)).toBeGreaterThan(0.999)
    expect(layout.heroScreenBackdrops[0]!.scale[0]).toBeGreaterThan(heroScreen!.scale[0])
    expect(layout.heroScreenBackdrops[0]!.scale[1]).toBeGreaterThan(heroScreen!.scale[1])
    expect(
      layout.heroScreenBackdrops[0]!.position[1] - layout.heroScreenBackdrops[0]!.scale[1] / 2,
    ).toBeCloseTo(0, 8)
    expect(layout.heroScreenPlinths).toHaveLength(0)
    const meetingTable = layout.tableTops.find(
      (item) => item.id === 'of-central:office-meeting-table:0',
    )
    expect(meetingTable?.scale[0]).toBeGreaterThan(4)
    expect(meetingTable!.scale[0] / meetingTable!.scale[2]).toBeGreaterThan(3.5)
    expect(office!.cx).toBeGreaterThan(VMC_PISO_16.ancho * 0.8)
    expect(layout.chairSeats.filter((item) => item.ownerId === 'of-central')).toHaveLength(8)
    const officeGlass = layout.officeGlass.filter((item) => item.ownerId === 'of-central')
    expect(officeGlass).toHaveLength(5)
    expect(officeGlass.filter((item) => item.id.includes('office-glass-north-'))).toHaveLength(2)
  })

  it('keeps visibly mixed roller-shade drops around the perimeter', () => {
    const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
    const shadeHeights = new Set(layout.windowShades.map((shade) => shade.scale[1]))
    expect(shadeHeights.size).toBeGreaterThanOrEqual(4)
    expect(layout.windowShades.some((shade) => shade.scale[1] < 0.5)).toBe(true)
    expect(layout.windowShades.some((shade) => shade.scale[1] > 1 && shade.scale[1] < 2)).toBe(true)
    expect(layout.windowShades.some((shade) => shade.scale[1] > 2)).toBe(true)
  })

  it('produces finite metre transforms without mutating millimetre source data', () => {
    const before = JSON.stringify(VMC_PISO_16)
    const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'ocupacion')

    for (const placements of Object.values(layout)) {
      for (const placement of placements) {
        expect(
          [...placement.position, ...placement.rotation, ...placement.scale].every(Number.isFinite),
        ).toBe(true)
        expect(placement.scale.every((value: number) => value > 0)).toBe(true)
      }
    }
    expect(JSON.stringify(VMC_PISO_16)).toBe(before)
  })

  it('changes insight accents and screens without changing stable instance IDs', () => {
    const base = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
    const occupied = buildPerformanceInteriorLayout(VMC_PISO_16, 'ocupacion')

    expect(occupied.accentPads.map((placement) => placement.id)).toEqual(
      base.accentPads.map((placement) => placement.id),
    )
    expect(occupied.monitorScreens.map((placement) => placement.id)).toEqual(
      base.monitorScreens.map((placement) => placement.id),
    )
    expect(occupied.accentPads.map((placement) => placement.color)).not.toEqual(
      base.accentPads.map((placement) => placement.color),
    )
  })
})
