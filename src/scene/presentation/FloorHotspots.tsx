import { useMemo, useState } from 'react'
import Hotspot from './Hotspot'
import type { VmcDocument } from '../../types'
import { resolveFloorHotspots } from './floorHotspotData'

export default function FloorHotspots({ doc }: { doc: VmcDocument }) {
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const hotspots = useMemo(() => resolveFloorHotspots(doc), [doc])

  return (
    <group name="floor-hotspots">
      {hotspots.map((hotspot) => (
        <Hotspot
          key={hotspot.id}
          {...hotspot}
          selected={selectedId === hotspot.id}
          onSelect={(id) => setSelectedId((current) => (current === id ? null : id))}
        />
      ))}
    </group>
  )
}
