import * as THREE from 'three'

export type SectionMode = 'none' | 'horizontal' | 'vertical'

export interface SectionCenter {
  x: number
  elevation: number
}

/**
 * Global renderer planes keep editing and presentation on the same scene graph.
 * Horizontal removes geometry above the floor ceiling; vertical opens the west
 * half of the shared tower/floor world for an architectural section.
 */
export function createGlobalSectionPlanes(mode: SectionMode, center: SectionCenter): THREE.Plane[] {
  if (mode === 'horizontal') {
    return [new THREE.Plane(new THREE.Vector3(0, -1, 0), center.elevation + 3.15)]
  }
  if (mode === 'vertical') {
    return [new THREE.Plane(new THREE.Vector3(1, 0, 0), -center.x)]
  }
  return []
}
