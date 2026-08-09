# VMC Spatial · Router de trabajo

## Misión

Evolucionar VMC hacia una experiencia arquitectónica 3D cinematográfica, medible y mantenible sin romper el editor, la fuente única de datos ni el mundo 3D compartido. Toda geometría actual continúa como `DEMO / NO VERIFICADO` hasta contar con evidencia aprobada.

## Límites que se preservan

- React + Vite + Three.js + React Three Fiber; no migrar a otro motor o framework.
- Un solo `Canvas`, `VmcDocument` en milímetros y adaptación mm→m en `scene/`.
- Torre e interior en un mismo world frame; presentación y editor comparten datos, renderer, materiales y assets.
- `CameraDirector`, rutas Hermite, reduced motion, perfiles de calidad, diagnósticos, import/export y editores 2D/3D.
- Ningún despliegue productivo sin confirmación explícita.

## Router

- Blender y GLB → `docs/BLENDER_ASSET_STANDARD.md`, `docs/ASSET_PIPELINE.md`
- Cámara y transiciones → `docs/CAMERA_STANDARD.md`
- Materiales, luz y color → `docs/MATERIAL_STANDARD.md`
- Rendimiento → `docs/PERFORMANCE_BUDGET.md`, `docs/PERFORMANCE_BASELINE.md`
- Arquitectura y crítica visual → `docs/VISUAL_TARGET.md`, `docs/CINEMATIC_ACCEPTANCE.md`
- Referencia pública de la torre → `docs/EXTERIOR_REFERENCE.md`
- Assets y licencias → `docs/ASSET_CATALOG.md`, `ASSET_POLICY.md`
- Estado vigente → `docs/CODEX_STATE.md`, `docs/DECISIONS.md`

## Seguridad y procedencia

- Fotos y mediciones interiores son evidencia restringida: sólo `references/private/`, nunca Git, `public/`, GLB, `dist/` o servicios externos.
- No usar un GLB en runtime sin fuente, licencia, hash, transformaciones y aprobación registradas.
- No copiar assets, marca, contenido ni código de Anatomy; extraer únicamente técnicas generales.
- No declarar fidelidad física, marca oficial o gemelo validado sin evidencia autorizada.

## Flujo de validación

1. Mirar y medir antes de modificar.
2. Aplicar un cambio visual acotado.
3. Ejecutar captura real en navegador o render real de Blender.
4. Comparar contra el baseline y conservar o revertir.
5. Antes de integrar: `npm run typecheck`, `npm run lint`, `npm run test`, `npm run build`, `npm run test:e2e`.
6. Exigir consola sin errores y presupuestos medidos; un build verde no aprueba calidad visual.

## Comandos base

```bash
npm ci
npm run check
npm run test:e2e
npm run dev -- --host 127.0.0.1 --port 4399 --strictPort
```
