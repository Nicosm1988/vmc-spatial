import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { VMC_PISO_16 } from '../data/vmcPiso16'
import { CINEMATIC_ACCESS_ROUTES, getCinematicRoute } from '../domain/cinematicAccess'
import { pointInPolygon } from '../lib/plate'
import { clampCameraFrameDeltaMs, resolveCameraRoute, sampleCameraRoute } from './cameraPath'
import { worldToFloorLocal } from './spatialFrame'

describe('cinematic camera path adapter', () => {
  it('keeps low-FPS progress while capping long background resumes', () => {
    expect(clampCameraFrameDeltaMs(1 / 60)).toBeCloseTo(16.67, 1)
    expect(clampCameraFrameDeltaMs(0.4)).toBe(100)
    expect(clampCameraFrameDeltaMs(8)).toBe(100)
    expect(clampCameraFrameDeltaMs(Number.NaN)).toBe(0)
  })

  it('converts domain millimeters to scene meters around the runtime center', () => {
    const route = getCinematicRoute('exterior', 'floor16')
    expect(route).not.toBeNull()
    if (!route) return

    const [first] = resolveCameraRoute(route, [31, 0, 20])
    expect(first?.position.toArray()).toEqual([-299, -42, 20])
    expect(first?.lookAt.toArray()).toEqual([31, 10, 20])
  })

  it('uses the live camera pose as the departure without mutating the domain route', () => {
    const route = getCinematicRoute('exterior', 'floor16')
    expect(route).not.toBeNull()
    if (!route) return

    const originalX = route.waypoints[0]?.positionMm.x
    const current = {
      position: new THREE.Vector3(1, 2, 3),
      lookAt: new THREE.Vector3(4, 5, 6),
      fovDeg: 51,
    }
    const [first] = resolveCameraRoute(route, [31, 0, 20], current)

    expect(first?.position.toArray()).toEqual([1, 2, 3])
    expect(first?.lookAt.toArray()).toEqual([4, 5, 6])
    expect(first?.fovDeg).toBe(51)
    expect(route.waypoints[0]?.positionMm.x).toBe(originalX)
  })

  it('keeps a continuous pose and tangent while crossing the sliding door', () => {
    const route = getCinematicRoute('floor16', 'interior')
    expect(route).not.toBeNull()
    if (!route) return

    const waypoints = resolveCameraRoute(route, [31, 0, 20])
    const epsilon = 0.001
    const before = sampleCameraRoute(waypoints, route.handoffProgress - epsilon)
    const atHandoff = sampleCameraRoute(waypoints, route.handoffProgress)
    const after = sampleCameraRoute(waypoints, route.handoffProgress + epsilon)

    expect(atHandoff?.position.toArray()).toEqual([38.92, 1.7, 12.08])
    expect(atHandoff?.lookAt.toArray()).toEqual([43.728, 1.55, 7.272])
    expect(before?.position.distanceTo(after?.position ?? new THREE.Vector3())).toBeLessThan(0.2)

    const incoming = atHandoff?.position.clone().sub(before?.position ?? new THREE.Vector3())
    const outgoing = after?.position.clone().sub(atHandoff?.position ?? new THREE.Vector3())
    expect(incoming?.length()).toBeGreaterThan(0)
    expect(outgoing?.length()).toBeGreaterThan(0)
    expect(incoming?.angleTo(outgoing ?? new THREE.Vector3())).toBeLessThan(0.02)

    const oneFrame = 1000 / 60 / route.durationMs
    const previousFrame = sampleCameraRoute(waypoints, route.handoffProgress - oneFrame)
    const nextFrame = sampleCameraRoute(waypoints, route.handoffProgress + oneFrame)
    expect(
      previousFrame?.position.distanceTo(atHandoff?.position ?? new THREE.Vector3()),
    ).toBeLessThan(0.5)
    expect(atHandoff?.position.distanceTo(nextFrame?.position ?? new THREE.Vector3())).toBeLessThan(
      0.5,
    )
  })

  it('finishes the interior reveal off-axis so the hero screen cannot consume the frame', () => {
    const route = getCinematicRoute('floor16', 'interior')
    expect(route).not.toBeNull()
    if (!route) return

    const endpoint = resolveCameraRoute(route, [31, 0, 20]).at(-1)
    const position = endpoint?.position.toArray() ?? []
    const target = endpoint?.lookAt.toArray() ?? []
    ;[43.021, 1.65, 12.222].forEach((value, index) =>
      expect(position[index]).toBeCloseTo(value, 8),
    )
    ;[44.789, 1.45, 6.211].forEach((value, index) => expect(target[index]).toBeCloseTo(value, 8))
    expect(endpoint?.fovDeg).toBe(38)
  })

  it('lands the interior reveal in circulation rather than inside authored furniture or the core', () => {
    const route = getCinematicRoute('floor16', 'interior')
    const endpoint = route ? resolveCameraRoute(route, [31, 0, 20]).at(-1) : undefined
    expect(endpoint).toBeDefined()
    if (!endpoint) return

    const floorPoint = worldToFloorLocal({
      x: endpoint.position.x,
      y: endpoint.position.y,
      z: endpoint.position.z,
    })
    expect(pointInPolygon(floorPoint.x * 1000, floorPoint.y * 1000, VMC_PISO_16.core)).toBe(false)

    const clearance = 0.55
    const blockers = VMC_PISO_16.zonas.flatMap((zone) => {
      if (zone.kind === 'nucleo') return []
      const dx = floorPoint.x - zone.cx / 1000
      const dz = floorPoint.y - zone.cy / 1000
      const rotation = zone.rot ?? 0
      const localX = dx * Math.cos(rotation) - dz * Math.sin(rotation)
      const localZ = dx * Math.sin(rotation) + dz * Math.cos(rotation)

      if (zone.kind === 'circular') {
        return Math.hypot(dx, dz) < (zone.r ?? 1650) / 1000 + clearance ? [zone.id] : []
      }

      const width =
        zone.kind === 'bench'
          ? (zone.pairs ?? 3) * 1.6 + 0.6
          : zone.kind === 'comedor'
            ? (zone.w ?? 3600) / 1000 + 0.5
            : (zone.w ?? 3800) / 1000
      const depth =
        zone.kind === 'bench'
          ? 3.3
          : zone.kind === 'comedor'
            ? 2.5
            : (zone.h ?? 2600) / 1000
      return Math.abs(localX) < width / 2 + clearance && Math.abs(localZ) < depth / 2 + clearance
        ? [zone.id]
        : []
    })
    expect(blockers).toEqual([])
  })

  it('returns finite curved samples with exact scene endpoints', () => {
    const route = getCinematicRoute('exterior', 'floor16')
    expect(route).not.toBeNull()
    if (!route) return

    const waypoints = resolveCameraRoute(route, [31, 0, 20])
    const samples = Array.from({ length: 101 }, (_, index) =>
      sampleCameraRoute(waypoints, index / 100),
    )

    expect(samples.every(Boolean)).toBe(true)
    expect(
      samples.every((sample) =>
        [
          ...(sample?.position.toArray() ?? []),
          ...(sample?.lookAt.toArray() ?? []),
          sample?.fovDeg,
        ].every((value) => Number.isFinite(value)),
      ),
    ).toBe(true)
    expect(samples[0]?.position.toArray()).toEqual([-299, -42, 20])
    expect(samples.at(-1)?.position.toArray()).toEqual([35.95, 1.7, 15.05])
  })

  it('does not overshoot the documented global FOV envelope along any route', () => {
    for (const route of CINEMATIC_ACCESS_ROUTES) {
      const waypoints = resolveCameraRoute(route, [31, 0, 20])
      for (let index = 0; index <= 1_000; index += 1) {
        const sample = sampleCameraRoute(waypoints, index / 1_000)
        expect(sample?.fovDeg, `${route.id}:${index}`).toBeGreaterThanOrEqual(28)
        expect(sample?.fovDeg, `${route.id}:${index}`).toBeLessThanOrEqual(42)
      }
    }
  })

  it('keeps the exterior pose and first flight frame inside the MapControls polar limit', () => {
    const route = getCinematicRoute('exterior', 'floor16')
    expect(route).not.toBeNull()
    if (!route) return

    const waypoints = resolveCameraRoute(route, [31, 0, 20])
    const firstFrameProgress = 1000 / 60 / route.durationMs
    for (const progress of [0, firstFrameProgress]) {
      const sample = sampleCameraRoute(waypoints, progress)
      const offset = sample?.position.clone().sub(sample.lookAt)
      expect(new THREE.Spherical().setFromVector3(offset ?? new THREE.Vector3()).phi).toBeLessThan(
        Math.PI * 0.62,
      )
    }
  })

  it('moves through internal waypoints without the per-segment stop from eased lerps', () => {
    const route = getCinematicRoute('exterior', 'interior')
    expect(route).not.toBeNull()
    if (!route) return

    const waypoints = resolveCameraRoute(route, [31, 0, 20])
    const internal = route.waypoints.slice(1, -1)

    for (const waypoint of internal) {
      const before = sampleCameraRoute(waypoints, waypoint.progress - 0.0005)
      const atWaypoint = sampleCameraRoute(waypoints, waypoint.progress)
      const after = sampleCameraRoute(waypoints, waypoint.progress + 0.0005)
      expect(before).not.toBeNull()
      expect(atWaypoint).not.toBeNull()
      expect(after).not.toBeNull()
      expect(
        before?.position.distanceTo(atWaypoint?.position ?? new THREE.Vector3()),
      ).toBeGreaterThan(0)
      expect(
        atWaypoint?.position.distanceTo(after?.position ?? new THREE.Vector3()),
      ).toBeGreaterThan(0)
    }
  })

  it('paces every guided route without multi-meter jumps at 60 Hz', () => {
    for (const route of CINEMATIC_ACCESS_ROUTES) {
      const waypoints = resolveCameraRoute(route, [31, 0, 20])
      const frameCount = Math.ceil((route.durationMs / 1_000) * 60)
      let previous = sampleCameraRoute(waypoints, 0)
      let maxStep = 0

      for (let frame = 1; frame <= frameCount; frame += 1) {
        const current = sampleCameraRoute(waypoints, frame / frameCount)
        maxStep = Math.max(
          maxStep,
          previous?.position.distanceTo(current?.position ?? new THREE.Vector3()) ?? 0,
        )
        previous = current
      }

      expect(maxStep, route.id).toBeLessThan(0.75)
    }
  })

  it('limits every cross-scene handoff to less than half a meter per 60 Hz frame', () => {
    const crossingRoutes = CINEMATIC_ACCESS_ROUTES.filter(
      (route) => route.fromActiveScene !== route.toActiveScene,
    )

    for (const route of crossingRoutes) {
      const waypoints = resolveCameraRoute(route, [31, 0, 20])
      const oneFrame = 1000 / 60 / route.durationMs
      const before = sampleCameraRoute(waypoints, route.handoffProgress - oneFrame)
      const atHandoff = sampleCameraRoute(waypoints, route.handoffProgress)
      const after = sampleCameraRoute(waypoints, route.handoffProgress + oneFrame)

      expect(
        before?.position.distanceTo(atHandoff?.position ?? new THREE.Vector3()),
        `${route.id} before handoff`,
      ).toBeLessThan(0.5)
      expect(
        atHandoff?.position.distanceTo(after?.position ?? new THREE.Vector3()),
        `${route.id} after handoff`,
      ).toBeLessThan(0.5)
    }
  })
})
