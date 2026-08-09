import {
  SCENE_LAYER_KEYS,
  type SceneLayerKey,
  type SceneVisibilityState,
} from '../scene/sceneVisibility'

interface SceneVisibilityControlsProps {
  state: SceneVisibilityState
  onToggleIsolate: () => void
  onToggleLayer: (layer: SceneLayerKey) => void
}

const LAYER_LABELS: Readonly<Record<SceneLayerKey, string>> = {
  architecture: 'Envolvente / arquitectura',
  equipment: 'Equipamiento',
  annotations: 'Anotaciones',
}

export default function SceneVisibilityControls({
  state,
  onToggleIsolate,
  onToggleLayer,
}: SceneVisibilityControlsProps) {
  const visibleLayerCount = SCENE_LAYER_KEYS.filter((layer) => state.layers[layer]).length

  return (
    <div className="scene-visibility-controls" aria-label="Visibilidad de escena">
      <button
        type="button"
        className={state.isolateFloor16 ? 'active' : ''}
        aria-label="Aislar el piso 16"
        aria-pressed={state.isolateFloor16}
        onClick={onToggleIsolate}
      >
        <span className="scene-visibility-controls__wide-label">Isolate </span>P16
      </button>
      <details className="scene-layer-menu">
        <summary aria-label={`Layers: ${visibleLayerCount} de 3 visibles`}>
          <span className="scene-visibility-controls__wide-label">Layers </span>
          {visibleLayerCount}/3
        </summary>
        <fieldset>
          <legend>Capas visibles</legend>
          {SCENE_LAYER_KEYS.map((layer) => (
            <label key={layer}>
              <input
                type="checkbox"
                checked={state.layers[layer]}
                onChange={() => onToggleLayer(layer)}
              />
              <span>{LAYER_LABELS[layer]}</span>
            </label>
          ))}
        </fieldset>
      </details>
    </div>
  )
}
