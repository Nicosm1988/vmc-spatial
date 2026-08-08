import React from 'react'
import Hotspot from './Hotspot'
import { mmToMeters } from '../../domain/units'

export default function FloorHotspots() {
  return (
    <group name="floor-hotspots">
      <Hotspot 
        position={[mmToMeters(14000), 2.5, mmToMeters(-5000)]} 
        title="Open Workspace" 
        description="Área colaborativa con luz natural optimizada." 
      />
      <Hotspot 
        position={[mmToMeters(3000), 2.5, mmToMeters(3000)]} 
        title="Núcleo de Circulación" 
        description="Acceso principal y servicios centrales." 
      />
      <Hotspot 
        position={[mmToMeters(-10000), 2.5, mmToMeters(-8000)]} 
        title="Salas de Reunión" 
        description="Espacios acústicamente aislados." 
      />
    </group>
  )
}
