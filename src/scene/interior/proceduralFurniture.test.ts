import * as THREE from 'three'
import { VMC_PISO_16 } from '../../data/vmcPiso16'
import { buildPerformanceInteriorLayout } from './performanceInteriorLayout'
import {
  circularSagitta,
  countGeometryTriangles,
  createProceduralFurnitureGeometries,
  deriveFurniturePlacements,
  disposeProceduralFurnitureGeometries,
  estimateFurnitureTriangles,
  GOLDEN_CHAIR_BOUNDS,
  GOLDEN_MONITOR_ACTIVE_AREA,
  GOLDEN_MONITOR_BOUNDS,
  MONITOR_CURVE_RADIUS,
  type ProceduralFurnitureGeometries,
} from './proceduralFurniture'

function withGeometries(assertion: (geometries: ProceduralFurnitureGeometries) => void) {
  const geometries = createProceduralFurnitureGeometries()
  try {
    assertion(geometries)
  } finally {
    disposeProceduralFurnitureGeometries(geometries)
  }
}

function recordBounds(record: object) {
  const bounds = new THREE.Box3()
  ;(Object.values(record) as THREE.BufferGeometry[]).forEach((geometry) => {
    geometry.computeBoundingBox()
    if (geometry.boundingBox) bounds.union(geometry.boundingBox)
  })
  return bounds
}

describe('golden procedural furniture', () => {
  it('keeps the authoritative chair and monitor anchors as single rigid poses', () => {
    const layout = buildPerformanceInteriorLayout(VMC_PISO_16, 'none')
    const chairs = deriveFurniturePlacements(layout.chairSeats, '#111111')
    const monitors = deriveFurniturePlacements(layout.monitorFrames, '#111111')

    expect(chairs).toHaveLength(176)
    expect(monitors).toHaveLength(130)

    ;[chairs, monitors].forEach((placements) => {
      placements.forEach((placement, index) => {
        const source =
          placements === chairs ? layout.chairSeats[index] : layout.monitorFrames[index]
        expect(source).toBeDefined()
        expect(placement.id).toBe(source?.id)
        expect(placement.ownerId).toBe(source?.ownerId)
        expect(placement.position).toEqual(source?.position)
        expect(placement.rotation).toEqual(source?.rotation)
        expect(placement.scale).toEqual([1, 1, 1])
      })
    })
  })

  it('stays inside the visible furniture triangle budget at full inventory', () => {
    withGeometries((geometries) => {
      const metrics = estimateFurnitureTriangles(geometries, 176, 130)
      expect(metrics).toEqual({
        chairPerInstance: 996,
        monitorPerInstance: 280,
        visibleTotal: 211_696,
      })
      expect(metrics.chairPerInstance).toBeLessThanOrEqual(1_000)
      expect(metrics.monitorPerInstance).toBeLessThanOrEqual(300)
      expect(metrics.visibleTotal).toBeLessThan(215_000)
      expect(
        Object.values(geometries.chair).every((geometry) => countGeometryTriangles(geometry) > 0),
      ).toBe(true)
    })
  })

  it('has plausible ergonomic bounds and a horizontal ultrawide display', () => {
    withGeometries((geometries) => {
      const chair = recordBounds(geometries.chair)
      const chairSize = chair.getSize(new THREE.Vector3())
      expect(chairSize.x).toBeGreaterThanOrEqual(0.58)
      expect(chairSize.x).toBeLessThanOrEqual(0.75)
      expect(chairSize.y).toBeGreaterThanOrEqual(1.18)
      expect(chairSize.y).toBeLessThanOrEqual(1.32)
      expect(chair.min.y).toBeGreaterThanOrEqual(-0.51)
      expect(chair.max.y + GOLDEN_CHAIR_BOUNDS.seatHeight).toBeCloseTo(
        GOLDEN_CHAIR_BOUNDS.heightFromFloor,
        1,
      )

      expect(geometries.chair.frame.name).toContain('curved-trapezoid')
      expect(geometries.chair.mesh.name).toContain('single-surface')
      expect(geometries.chair.arms.name).toContain('height-adjustable-arms')
      expect(geometries.chair.arms.name).toContain('tilt-shell')
      expect(geometries.chair.column.name).toContain('gas-lift')
      expect(geometries.chair.base.name).toContain('five-tapered-spoke')
      expect(geometries.chair.casters.name).toContain('dual-wheel')

      geometries.monitor.shell.computeBoundingBox()
      const shellSize = geometries.monitor.shell.boundingBox!.getSize(new THREE.Vector3())
      expect(shellSize.x / shellSize.y).toBeGreaterThan(2.2)
      expect(shellSize.x).toBeCloseTo(GOLDEN_MONITOR_BOUNDS.width, 5)
      expect(shellSize.y).toBeCloseTo(GOLDEN_MONITOR_BOUNDS.height, 5)
      expect(shellSize.z).toBeCloseTo(GOLDEN_MONITOR_BOUNDS.depth, 5)
      expect(geometries.monitor.shell.name).toContain('vesa-hub')

      geometries.chair.seat.computeBoundingBox()
      const seatFrameSize = geometries.chair.seat.boundingBox!.getSize(new THREE.Vector3())
      expect(seatFrameSize.y).toBeLessThan(0.1)
      expect(geometries.chair.mesh.name).toContain('seat-and-back-suspension')
    })
  })

  it('keeps a symmetric high-back chair with its seat front on local positive Z', () => {
    withGeometries((geometries) => {
      Object.values(geometries.chair).forEach((geometry) => {
        geometry.computeBoundingBox()
        expect(geometry.boundingBox!.getCenter(new THREE.Vector3()).x).toBeCloseTo(0, 3)
      })

      const positions = geometries.chair.mesh.getAttribute('position')
      const highBackZ: number[] = []
      const seatFrontZ: number[] = []
      for (let index = 0; index < positions.count; index += 1) {
        const y = positions.getY(index)
        const z = positions.getZ(index)
        if (y > 0.6) highBackZ.push(z)
        if (y < 0.05) seatFrontZ.push(z)
      }
      expect(highBackZ.length).toBeGreaterThan(0)
      expect(Math.max(...highBackZ)).toBeLessThan(-0.3)
      expect(seatFrontZ.length).toBeGreaterThan(0)
      expect(Math.max(...seatFrontZ)).toBeGreaterThan(0.25)
    })
  })

  it('orients the curved screen front and normals toward local positive Z', () => {
    withGeometries((geometries) => {
      const screen = geometries.monitor.screen
      const positions = screen.getAttribute('position')
      const normals = screen.getAttribute('normal')
      const uvs = screen.getAttribute('uv')
      let positiveFacingVertices = 0
      for (let index = 0; index < positions.count; index += 1) {
        if (normals.getZ(index) > 0.8) positiveFacingVertices += 1
        expect(uvs.getX(index)).toBeCloseTo(
          positions.getX(index) / GOLDEN_MONITOR_ACTIVE_AREA.width + 0.5,
          5,
        )
        expect(uvs.getY(index)).toBe(positions.getY(index) < 0 ? 0 : 1)
      }
      expect(positiveFacingVertices).toBe(positions.count)
      screen.computeBoundingBox()
      expect(screen.boundingBox!.min.z).toBeGreaterThan(0)
      expect(screen.boundingBox!.max.z).toBeGreaterThan(screen.boundingBox!.min.z)
      expect(screen.boundingBox!.max.z - screen.boundingBox!.min.z).toBeCloseTo(
        circularSagitta(GOLDEN_MONITOR_ACTIVE_AREA.width, MONITOR_CURVE_RADIUS),
        5,
      )

      const standPositions = geometries.monitor.stand.getAttribute('position')
      const upperStandZ: number[] = []
      for (let index = 0; index < standPositions.count; index += 1) {
        if (standPositions.getY(index) > -0.2) upperStandZ.push(standPositions.getZ(index))
      }
      expect(upperStandZ.length).toBeGreaterThan(0)
      expect(Math.max(...upperStandZ)).toBeLessThan(-0.03)
    })
  })

  it('derives the monitor bow from a true 1800R circular chord', () => {
    const sagitta = circularSagitta(GOLDEN_MONITOR_BOUNDS.width, MONITOR_CURVE_RADIUS)
    expect(sagitta).toBeCloseTo(0.0463, 3)
    const recoveredRadius = (GOLDEN_MONITOR_BOUNDS.width ** 2 / 4 + sagitta ** 2) / (2 * sagitta)
    expect(recoveredRadius).toBeCloseTo(1.8, 8)
  })

  it('disposes every shared geometry exactly once through the public disposer', () => {
    const geometries = createProceduralFurnitureGeometries()
    const allGeometries = [...Object.values(geometries.chair), ...Object.values(geometries.monitor)]
    let disposeEvents = 0
    allGeometries.forEach((geometry) => {
      geometry.addEventListener('dispose', () => {
        disposeEvents += 1
      })
    })
    disposeProceduralFurnitureGeometries(geometries)
    expect(disposeEvents).toBe(allGeometries.length)
  })
})
