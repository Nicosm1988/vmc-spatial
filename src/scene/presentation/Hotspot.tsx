import { Html } from '@react-three/drei'
import { useExperienceStore } from '../../state/useExperienceStore'

interface HotspotProps {
  id: string
  position: [number, number, number]
  title: string
  description: string
  selected: boolean
  onSelect: (id: string) => void
}

export default function Hotspot({
  id,
  position,
  title,
  description,
  selected,
  onSelect,
}: HotspotProps) {
  const stage = useExperienceStore((state) => state.stage)
  const isTransitioning = useExperienceStore((state) => state.transition !== null)

  if (stage !== 'floor16' || isTransitioning) return null

  return (
    <group position={position}>
      <Html center zIndexRange={[20, 0]} occlude>
        <div className={`hotspot-anchor${selected ? ' hotspot-anchor--selected' : ''}`}>
          <button
            type="button"
            className="hotspot-marker"
            aria-label={`${selected ? 'Cerrar' : 'Abrir'} detalle: ${title}`}
            aria-expanded={selected}
            onClick={(event) => {
              event.stopPropagation()
              onSelect(id)
            }}
          >
            <span aria-hidden="true" />
          </button>
          {selected ? (
            <article className="hotspot-callout" aria-live="polite">
              <span>Detalle espacial</span>
              <h3>{title}</h3>
              <p>{description}</p>
            </article>
          ) : null}
        </div>
      </Html>
    </group>
  )
}
