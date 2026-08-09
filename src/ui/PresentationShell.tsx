import { STAGE_LABELS, type StableSceneStage } from '../domain/experience'
import { useExperienceStore } from '../state/useExperienceStore'
import QualitySelector from './QualitySelector'
import type { SectionMode } from '../scene/sceneSection'
import type { SceneLayerKey, SceneVisibilityState } from '../scene/sceneVisibility'
import SceneVisibilityControls from './SceneVisibilityControls'

interface PresentationShellProps {
  onEnterEditor: () => void
  onOpenPlan: () => void
  onReframe: () => void
  roof: boolean
  onToggleRoof: () => void
  sectionMode: SectionMode
  onCycleSection: () => void
  cameraControlsOpen: boolean
  onToggleCameraControls: () => void
  sceneVisibility: SceneVisibilityState
  onToggleFloorIsolation: () => void
  onToggleSceneLayer: (layer: SceneLayerKey) => void
}

const STAGES: Array<{ id: StableSceneStage; index: string; label: string }> = [
  { id: 'exterior', index: '01', label: 'Torre' },
  { id: 'floor16', index: '02', label: 'Piso 16' },
  { id: 'interior', index: '03', label: 'Sala' },
]

const STAGE_ARIA_LABELS: Record<StableSceneStage, string> = {
  exterior: 'Volver a la torre completa',
  floor16: 'Ir al piso 16',
  interior: 'Entrar a la sala',
}

const STAGE_HINTS: Record<StableSceneStage, string> = {
  exterior: 'Arrastrá para orbitar · rueda para acercarte al piso',
  floor16: 'Doble clic para avanzar · Shift + doble clic para volver',
  interior: 'WASD para caminar · arrastrá para mirar alrededor',
}

export default function PresentationShell({
  onEnterEditor,
  onOpenPlan,
  onReframe,
  roof,
  onToggleRoof,
  sectionMode,
  onCycleSection,
  cameraControlsOpen,
  onToggleCameraControls,
  sceneVisibility,
  onToggleFloorIsolation,
  onToggleSceneLayer,
}: PresentationShellProps) {
  const stage = useExperienceStore((state) => state.stage)
  const navigate = useExperienceStore((state) => state.navigate)
  const transition = useExperienceStore((state) => state.transition)
  const night = useExperienceStore((state) => state.night)
  const toggleNight = useExperienceStore((state) => state.toggleNight)
  const reducedMotion = useExperienceStore((state) => state.reducedMotion)

  const isTransitioning = transition !== null

  function goTo(target: StableSceneStage) {
    if (isTransitioning) return
    if (stage === target) {
      onReframe()
      return
    }
    navigate(target)
  }

  return (
    <div className="presentation-shell" data-stage={stage}>
      <header className="presentation-header">
        <div className="presentation-brand" aria-label="VMC Spatial Studio">
          <span className="presentation-brand__mark" aria-hidden="true" />
          <span>
            <strong>VMC Spatial</strong>
            <small>Recorrido arquitectónico · Demo</small>
          </span>
        </div>

        <nav className="presentation-route" aria-label="Recorrido principal">
          {STAGES.map((item) => (
            <button
              key={item.id}
              type="button"
              className={stage === item.id ? 'active' : ''}
              aria-label={STAGE_ARIA_LABELS[item.id]}
              aria-current={stage === item.id ? 'step' : undefined}
              disabled={isTransitioning}
              onClick={() => goTo(item.id)}
            >
              <span>{item.index}</span>
              {item.label}
            </button>
          ))}
        </nav>

        <div className="presentation-actions">
          <SceneVisibilityControls
            state={sceneVisibility}
            onToggleIsolate={onToggleFloorIsolation}
            onToggleLayer={onToggleSceneLayer}
          />
          <QualitySelector />
          <button type="button" onClick={onOpenPlan}>
            Plano
          </button>
          <button
            type="button"
            onClick={toggleNight}
            aria-label="Alternar día y noche"
            aria-pressed={night}
          >
            {night ? 'Noche' : 'Día'}
          </button>
          <button
            type="button"
            className={`presentation-actions__roof${roof ? ' active' : ''}`}
            aria-pressed={roof}
            onClick={onToggleRoof}
          >
            Techo
          </button>
          <button type="button" onClick={onCycleSection}>
            Sección {sectionMode === 'none' ? 'off' : sectionMode === 'horizontal' ? 'H' : 'V'}
          </button>
          <button
            type="button"
            className={cameraControlsOpen ? 'active' : ''}
            aria-pressed={cameraControlsOpen}
            onClick={onToggleCameraControls}
          >
            Controles
          </button>
          <button
            type="button"
            className="presentation-actions__editor"
            aria-label="Editar 3D"
            onClick={onEnterEditor}
          >
            Editor
          </button>
        </div>
      </header>

      <footer className="presentation-context">
        <div>
          <span className="presentation-context__eyebrow">Vista actual</span>
          <strong data-testid="scene-stage">{STAGE_LABELS[stage]}</strong>
        </div>
        <p>{STAGE_HINTS[stage]}</p>
        <div className="presentation-context__meta">
          <span>{reducedMotion ? 'Movimiento reducido' : 'Plano secuencia activo'}</span>
          <span>Reconstrucción conceptual</span>
        </div>
      </footer>
    </div>
  )
}
