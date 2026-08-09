import type { ChangeEventHandler, RefObject } from 'react'
import type { AppMode, ViewKind } from '../types'
import QualitySelector from './QualitySelector'
import type { SectionMode } from '../scene/sceneSection'
import type { SceneLayerKey, SceneVisibilityState } from '../scene/sceneVisibility'
import SceneVisibilityControls from './SceneVisibilityControls'
import { STAGE_LABELS } from '../domain/experience'
import { useExperienceStore } from '../state/useExperienceStore'

interface EditorShellProps {
  mode: AppMode
  view: ViewKind
  roof: boolean
  night: boolean
  sectionMode: SectionMode
  sceneVisibility: SceneVisibilityState
  fileRef: RefObject<HTMLInputElement>
  onSetMode: (mode: AppMode) => void
  onOpenPlan: () => void
  onToggleNight: () => void
  onToggleRoof: () => void
  onCycleSection: () => void
  onToggleFloorIsolation: () => void
  onToggleSceneLayer: (layer: SceneLayerKey) => void
  onExport: () => void
  onImport: ChangeEventHandler<HTMLInputElement>
  onReset: () => void
}

export default function EditorShell({
  mode,
  view,
  roof,
  night,
  sectionMode,
  sceneVisibility,
  fileRef,
  onSetMode,
  onOpenPlan,
  onToggleNight,
  onToggleRoof,
  onCycleSection,
  onToggleFloorIsolation,
  onToggleSceneLayer,
  onExport,
  onImport,
  onReset,
}: EditorShellProps) {
  const stage = useExperienceStore((state) => state.stage)

  return (
    <header className="topbar" data-shell="editor" data-stage={stage}>
      <div className="brand" aria-label="VMC Spatial Studio">
        <span className="brand-mark" aria-hidden="true">
          <i />
          <i />
        </span>
        <span className="brand-copy">
          <strong>VMC Spatial</strong>
          <small>
            Editor {view === '3d' ? '3D' : '2D'} · {STAGE_LABELS[stage]}
          </small>
        </span>
      </div>

      <div className="topbar__center">
        <div className="seg" aria-label="Modo de aplicación">
          {(['explorar', 'editar2d', 'editar3d'] as AppMode[]).map((item) => (
            <button
              key={item}
              type="button"
              className={mode === item ? 'active' : ''}
              onClick={() => onSetMode(item)}
            >
              {item === 'explorar'
                ? 'Presentación'
                : item === 'editar2d'
                  ? 'Editar 2D'
                  : 'Editar 3D'}
            </button>
          ))}
        </div>
        <div className="seg view-switch" aria-label="Selector de vista">
          <button type="button" className={view === '2d' ? 'active' : ''} onClick={onOpenPlan}>
            Plano
          </button>
          <button
            type="button"
            className={view === '3d' ? 'active' : ''}
            onClick={() => onSetMode('editar3d')}
          >
            Espacio 3D
          </button>
        </div>
      </div>

      <div className="topbar__actions">
        {view === '3d' ? (
          <SceneVisibilityControls
            state={sceneVisibility}
            onToggleIsolate={onToggleFloorIsolation}
            onToggleLayer={onToggleSceneLayer}
          />
        ) : null}
        {view === '3d' ? <QualitySelector /> : null}
        <button type="button" className="icon-action" onClick={onToggleNight}>
          {night ? 'Noche' : 'Día'}
        </button>
        {view === '3d' ? (
          <button type="button" className={roof ? 'active' : ''} onClick={onToggleRoof}>
            Techo
          </button>
        ) : null}
        {view === '3d' ? (
          <button type="button" onClick={onCycleSection}>
            Sección: {sectionMode === 'none' ? 'off' : sectionMode === 'horizontal' ? 'H' : 'V'}
          </button>
        ) : null}
        <details className="more-menu">
          <summary>Archivo</summary>
          <div>
            <button type="button" onClick={onExport}>
              Exportar JSON
            </button>
            <button type="button" onClick={() => fileRef.current?.click()}>
              Importar JSON
            </button>
            <button type="button" className="danger" onClick={onReset}>
              Restablecer
            </button>
          </div>
        </details>
        <input
          ref={fileRef}
          type="file"
          accept="application/json,.json"
          hidden
          onChange={onImport}
        />
      </div>
    </header>
  )
}
