# Control7 · preflight métrico

Control7 no abre una nueva iteración geométrica. Este preflight corrige y
congela primero el contrato de medición, usando únicamente evidencia pública y
artefactos ya registrados de Control6 I3.

## Registro congelado

La similitud 2D se obtiene al proyectar con cada cámara contractual el eje
Blender local `(0, 0)` entre las cotas congeladas `0,35–159,5 m`, y al llevar
ese eje al par de anchors públicos de la misma vista. La cota superior está en
el datum GCBA revisado; la inferior y las cuatro cámaras están serializadas en
la validación Control6. El `bbox`, el eje extraído de la silueta y el `fit` del
candidato no participan, tampoco se recorta el score por el `bbox` de la
referencia: sólo se aplican los polígonos públicos de oclusión. Cualquier
cambio de hash, datum, cámara, FOV,
resolución o target impide puntuar y falla cerrado.

El test de exclusiones usa ray casting con el denominador firmado `y1-y0`.
Esto corrige las aristas descendentes, que el `max(y1-y0, epsilon)` anterior
clasificaba de forma incorrecta.

## Política semántica

- `outer_left`, `outer_right` y `crown_high`: borde `EXTERIOR_ALPHA`, simétrico.
- `crown_low`: pase propio canónico `RIVER_ROOF`; la evidencia existente
  `RIVER_LOW_ROOF` es su alias admitido, con dirección traza pública→pase.
- `mass_joint`: exige pase propio `MASS_JOINT`; nunca se reemplaza por alfa.
- `garden`: exige pase propio `GARDEN`; nunca se reemplaza por alfa.

Control6 I3 permite re-puntuar alfa exterior y `crown_low`. No permite puntuar
el gate completo: hay trazas públicas `mass_joint` en las cuatro vistas pero no
existe un pase raster propio; `SHARED_INTERFACE_SIDE` sólo prueba topología.
También hay trazas públicas de jardín en ciudad, elevada y oblicua, mientras la
validación declara `garden_built=false` y no aporta pase `GARDEN`.

El preflight del contrato pasa porque datum y cámaras sí pueden congelarse. El
re-score retrospectivo completo de Control6 I3, en cambio, falla cerrado con
`CONTROL6_I3_FULL_RESCORE_FAIL_CLOSED_MISSING_DEDICATED_MASS_JOINT_AND_GARDEN_EVIDENCE`.
Un futuro candidato Control7 deberá aportar esos pases para ser puntuable. Los
valores parciales nuevos son comparables únicamente con futuros candidatos que
usen exactamente este contrato. No son numéricamente comparables con los
P95/máximos históricos de Control6 porque cambian el registro, el polígono de
exclusión y el peso por fuente. Los umbrales conservan las mismas unidades: P95
`≤3%` y máximo `≤6%` de la altura del eje público, ambos inclusivos.

Artefacto reproducible:
`blender/exports/VMC_TOWER_CONTROL7_METRIC_PREFLIGHT.json`.
