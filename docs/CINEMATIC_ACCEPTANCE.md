# Cinematic Acceptance

La evaluación usa capturas reales y viewport/cámara reproducibles. Se puntúan
de 0 a 5: geometría/silueta, proporciones/escala, materiales, iluminación,
exposición, profundidad, cámara, composición, animación, interacción,
coherencia UI y ausencia de artifacts.

El gate visual exige promedio `>=4,2`, ninguna categoría crítica `<4`, cero
blockers de `docs/VISUAL_TARGET.md` y revisión independiente. Son críticas
geometría/silueta, proporciones/escala, materiales, iluminación, exposición,
cámara, interacción y ausencia de artifacts. El gate técnico exige
typecheck/lint/tests/build/E2E verdes, consola limpia, presupuesto medido y
cinco recorridos sin crecimiento material de recursos. Un GLB, build o
screenshot aislado no aprueba fidelidad ni producción.

## Estado integrado · 2026-08-09

Resultado global: **FAIL · DEMO / NO VERIFICADO**.

La experiencia técnica sí conserva un único Canvas y world frame, rutas
reversibles Torre ↔ Piso 16 ↔ Sala, navegación libre, Editor 3D sobre la
misma representación y poblaciones exactas de `176` sillas, `130` monitores y
`98` pantallas horizontales. El culling espacial deja las escenas estables por
debajo de `200 calls / 250.000 tris`. La validación final técnica quedó verde:
`39` archivos / `202` tests, build, auditoría de assets con `0` errores y `12`
warnings no bloqueantes, E2E `11/11` y captura real completa sin errores de
consola. El detalle y la evidencia están en
[`FINAL_QA_REPORT.md`](./FINAL_QA_REPORT.md).

Gates visuales vigentes:

- exterior Control7 y Control8: **FAIL terminal** en las cuatro vistas; no hay
  GLB/runtime/PBR promovido. Continuar requiere CAD/BIM autorizado,
  relevamiento que cubra la torre o recalibración formal de cámara/contornos;
- silla I3 LOD2: **PASS 4,32/5** exclusivamente a distancia de sala, con
  fallback procedural cercano;
- videowall LOD2: **PASS 4,54/5** exclusivamente a distancia de sala, con
  fallback procedural cercano;
- silla I4: **FAIL independiente 3,63/5**. La diagonal de shading WebGL es P1 y
  la mecánica/casters no alcanza close-up; permanece offline, sin `public/`,
  Registry, runtime ni distribución;
- monitor 03 LOD2: aprobado como default full-floor; planta LOD3: aprobada para
  los dos hero planters. Ningún asset habilita claim de SKU, fabricante o
  fidelidad física.

Blockers de aceptación:

- la silueta, curvaturas, coronamiento, jardín alto y base de la torre no pasan
  el contrato multivista `P95 <=3% / máximo <=6%`;
- no existe validación arquitectónica/metricada del interior;
- la silla de primer plano no pasa paridad Blender↔WebGL;
- el lettering `YPF` es geometría propia de demostración, no un logo oficial;
  marca y deploy requieren autorización explícita.

El checkpoint anterior de `3,46/5`, basado en Control3, queda sustituido y se
conserva sólo en el historial Git. No hay commit, push ni despliegue productivo
autorizado mientras este gate permanezca en FAIL.
