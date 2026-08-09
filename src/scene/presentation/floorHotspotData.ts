import type { VmcDocument } from '../../types'
import { resolveVideoWallArchitecture } from '../interior/performanceInteriorLayout'

export interface FloorHotspotDefinition {
  id: string
  position: [number, number, number]
  title: string
  description: string
}

export function resolveFloorHotspots(doc: VmcDocument): FloorHotspotDefinition[] {
  const architecture = resolveVideoWallArchitecture(doc)
  const entry = architecture.entry
  const primaryWall = [...doc.videoWalls].sort((left, right) => right.pantallas - left.pantallas)[0]
  const wallStructure = primaryWall
    ? architecture.walls.find((wall) => wall.ownerId === primaryWall.id)
    : undefined
  const office = doc.zonas.find((zone) => zone.id === 'of-central' && zone.kind === 'oficina')
  const definitions: FloorHotspotDefinition[] = []

  if (entry) {
    definitions.push({
      id: 'entry',
      position: [
        entry.centerX + Math.sin(entry.rotationY) * 2.1,
        2.15,
        entry.centerZ + Math.cos(entry.rotationY) * 2.1,
      ],
      title: 'Acceso central',
      description: 'Puerta corrediza de dos hojas en la geometría demostrativa del núcleo.',
    })
  }

  if (wallStructure && primaryWall) {
    definitions.push({
      id: 'videowall',
      position: [
        wallStructure.centerX + Math.sin(wallStructure.rotationY) * 1.6,
        2.35,
        wallStructure.centerZ + Math.cos(wallStructure.rotationY) * 1.6,
      ],
      title: 'Videowalls horizontales',
      description: `${doc.videoWalls.reduce((total, wall) => total + wall.pantallas, 0)} módulos en cuatro paredes continuas del layout demo.`,
    })
  }

  if (office) {
    definitions.push({
      id: 'tip-office',
      position: [office.cx / 1000, 2.2, office.cy / 1000],
      title: 'Oficina de punta',
      description: 'Mesa larga y ocho posiciones en una distribución conceptual editable.',
    })
  }

  return definitions
}
