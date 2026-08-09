# Control8 · optimización numérica multivista terminal

Control8 fue un método nuevo e independiente de Control7. No agregó una cuarta
deformación manual: propuso simultáneamente una envolvente acotada mediante un
prefit numérico determinista de cuatro vistas, y dejó la decisión únicamente a
renders reales de Blender bajo el contrato métrico congelado.

Clasificación obligatoria:

`GCBA-derived numerically camera-matched study / DEMO / NO VERIFICADO`.

No se modificaron Control6/7, datum, cámaras, trazas, exclusiones, runtime,
`public/`, `AssetRegistry`, marca ni despliegue.

## Método

- una sola envolvente manifold: superelipse urbana + volumen río convexo +
  proa triangular, loft por niveles sobre la huella GCBA exacta en `z=0,35 m`;
- máximos oficiales separados `159,5/142,6 m` y cubierta alta soportada;
- jardín físico de seis niveles, deck río físico y dos reveals físicos;
- prefit `192 px / 48` muestras de contorno → `384 px / 96` muestras;
- exploración Halton acotada y determinista, seguida por pattern search;
- objetivo dominado por la peor cola: penalización cuadrática de
  `P95 > 3%` y `máximo > 6%`, más un peso menor del promedio multivista;
- máximo estricto de tres candidatos Blender;
- decisión final sólo con `1600×1600`, CLEAN y los cuatro pases
  `EXTERIOR_ALPHA`, `RIVER_ROOF`, `MASS_JOINT`, `GARDEN` reales.

El proxy numérico fue sólo un generador de hipótesis. Sus valores no se usaron
para aceptar ningún candidato.

## Resultados Blender reales

Umbral innegociable en **cada** vista: P95 `≤3%` y máximo `≤6%` de la altura
pública registrada. Los pares de la tabla son `P95 / máximo`.

| Iteración | Ciudad | Río | Oblicua | Elevada | Resultado |
| --- | ---: | ---: | ---: | ---: | --- |
| 01 | `5,394792 / 8,100198%` | `3,664192 / 10,363487%` | `6,288595 / 8,530121%` | `3,992077 / 8,752841%` | FAIL |
| 02 | `5,442989 / 8,213563%` | `3,664418 / 10,293439%` | `6,409326 / 8,975922%` | `4,601950 / 8,604040%` | FAIL |
| 03 | `5,275164 / 8,213563%` | `3,664418 / 10,293439%` | `8,148252 / 8,975922%` | `4,612903 / 8,604040%` | FAIL |

I1 fue el mejor diagnóstico global, no un asset aprobado. Frente a Control7 I3
redujo varias colas de río, oblicua y elevada, pero perdió ciudad y no cumplió
ninguna de las cuatro vistas. I2 e I3 confirmaron que las variaciones numéricas
vecinas no resolvían la incompatibilidad; I3 consumió el límite terminal.

La topología fue válida en los tres casos. I1, por ejemplo, tiene `1.257`
vértices, `2.510` triángulos, `1` componente, `0` aristas non-manifold y `0`
caras degeneradas; conserva el jardín físico de seis niveles, deck y reveals.
La limpieza geométrica no reemplaza el gate de silueta/proporción.

## Decisión

`FINAL_ITERATION_FAIL_CLOSE_CONTROL8_REQUIRE_CAD_BIM_SURVEY_NO_STAGE2_PBR_GLB_RUNTIME`

Quedan bloqueados revisión visual aprobatoria, Stage 2, fachada/PBR, GLB/LOD,
runtime, distribución, marca y deploy. No corresponde deformar la masa, agregar
hombros/canopies falsos ni relajar el contrato para fabricar un PASS.

La siguiente continuación defendible requiere evidencia nueva y autorizada:

- CAD/BIM arquitectónico con alcance de uso y redistribución explícito; o
- relevamiento/nube de puntos autorizada que realmente alcance la torre y
  resuelva planta/cubiertas ocultas;
- junto con metadatos de cámara calibrados o una revisión formal y pública de
  compatibilidad de las trazas semánticas.

## Reproducción

```bash
python3 blender/scripts/optimize_tower_control8_multiview.py \
  --low-samples 120 --semantic-samples 60

for i in 1 2 3; do
  blender --background --factory-startup \
    --python blender/scripts/build_tower_control8_optimized.py -- \
    --iteration "$i"
  python3 blender/scripts/score_tower_control8_candidate.py --iteration "$i"
done

python3 blender/scripts/summarize_tower_control8.py
python3 -m unittest \
  blender.tests.test_control7_metric_preflight \
  blender.tests.test_control7_analytic_gate \
  blender.tests.test_control8_numerical_gate
```

Artefactos canónicos:

- `blender/exports/VMC_TOWER_CONTROL8_NUMERICAL_PREFIT.json`;
- `blender/source/VMC_TOWER_CONTROL8_OPTIMIZED_01–03.blend`;
- validación y score por iteración bajo `blender/exports/`;
- cuatro CLEAN, dieciséis máscaras y cuatro overlays por iteración bajo
  `blender/previews/`;
- `blender/exports/VMC_TOWER_CONTROL8_FINAL_REPORT.json`.
