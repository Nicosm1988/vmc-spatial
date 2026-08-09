# Control7 · gate analítico terminal

Control7 abre un método nuevo después del cierre de Control6, pero no cambia
el contrato métrico congelado por
`docs/CONTROL7_METRIC_PREFLIGHT.md`. La clasificación obligatoria de sus tres
iteraciones es:

`GCBA-derived analytic camera-matched study / DEMO / NO VERIFICADO`.

No se modificó ningún artefacto histórico Control6, cámara contractual,
referencia pública, datum, logo, runtime, `public/` ni `AssetRegistry`.

## Método

- límite exterior GCBA retenido en la cota base `0,35 m`, con todos sus
  vértices fuente y la discrepancia nominal de interfaz sin ocultar;
- transición `smoothstep` a través del lobby hacia una sola piel soportada;
- cuerpo original analítico compuesto por una superelipse urbana redondeada y
  un volumen río convexo/proa curva, unidos en una envolvente star-shaped;
- una sola envolvente cerrada, `1` componente, `0` aristas non-manifold y `0`
  caras degeneradas;
- máximos oficiales separados `159,5/142,6 m` y dos techos conectados;
- cavidad física de jardín de seis niveles entre `115,9–139,666667 m`, con
  fondo, piso, cielo y jambas pertenecientes a la misma malla exterior;
- deck físico de techo río en la cota `142,6 m`;
- dos juntas/reveals físicos de fachada;
- pases dedicados `EXTERIOR_ALPHA`, `RIVER_ROOF`, `MASS_JOINT` y `GARDEN`
  derivados de geometría real o de una copia transitoria de un face set real;
- un solo material clay para el gate; sin fachada, PBR, texturas, marca o GLB.

Las fotos públicas se usaron únicamente como evidencia de contraste y trazas
registradas. Ninguna imagen, CAD o modelo externo se cargó o embebió en
Blender.

## Iteración 01

Hipótesis: cuerpos alineados en X, unión analítica continua, techo alto/bajo
con transición suave, una junta física y jardín oeste.

| Vista | P95 | Máximo | Resultado |
| --- | ---: | ---: | --- |
| Ciudad | `4,469618%` | `5,808358%` | FAIL |
| Río | `10,623634%` | `11,995038%` | FAIL |
| Oblicua | `14,144960%` | `14,241279%` | FAIL |
| Elevada | `16,994598%` | `18,203284%` | FAIL |

El techo bajo ya cumplía en elevada y oblicua, pero la envolvente y los pases
de junta/jardín demostraron que el eje de composición era incorrecto.

## Iteración 02

Hipótesis acotada: masas desplazadas NW↔SE, dos juntas físicas, techo alto
soportado y deck río físico. El resultado registrado de I2 fue:

| Vista | P95 | Máximo | Resultado |
| --- | ---: | ---: | --- |
| Ciudad | `8,315197%` | `9,116429%` | FAIL |
| Río | `7,326592%` | `10,458143%` | FAIL |
| Oblicua | `6,252051%` | `10,137403%` | FAIL |
| Elevada | `6,308002%` | `8,893781%` | FAIL |

La geometría cerró con `2.516` triángulos. Las señales regionales útiles fueron
`crown_low` elevada `0,979119/1,211367%`, `mass_joint` ciudad
`1,320436/1,702242%` y `mass_joint` río `1,019330/1,019376%`.

## Iteración 03 terminal

I3 no agrega deformaciones regionales ni volumen para perseguir la métrica.
Conserva las dos masas analíticas y cambia sólo:

- presión suave del cuerpo inferior sobre el eje NW–SE, desvanecida antes del
  jardín;
- jardín de `28,116997 m` de frente y `9,5 m` de profundidad, dentro de la
  distancia pública núcleo–piel usada como límite defendible;
- `RIVER_ROOF` medido con el deck real y la cara real de interfaz;
- reveals embebidos, sin permitir que alteren `EXTERIOR_ALPHA`.

Geometría final:

- envolvente: `1.260` vértices, `1.327` polígonos, `2.516` triángulos;
- volumen cerrado: `412.331,222463 m³`;
- `1` componente, `0` non-manifold, `0` degeneradas;
- bounds: `65,484390 × 61,084627 × 159,15 m`;
- jardín: `18` tramos por fondo/piso/cielo y `2` jambas;
- deck río: `508` triángulos, cerrado y manifold;
- dos reveals: `24` triángulos totales.

Resultado compuesto con peso igual de `1.200` muestras por fuente:

| Vista | P95 ≤ 3% | Máximo ≤ 6% | Resultado |
| --- | ---: | ---: | --- |
| Ciudad | `3,791227%` | `8,084493%` | FAIL |
| Río | `6,821519%` | `10,352007%` | FAIL |
| Oblicua | `8,605158%` | `10,088025%` | FAIL |
| Elevada | `5,552671%` | `8,398147%` | FAIL |

Las cuatro vistas fallan al menos un límite. La revisión visual independiente
permanece bloqueada porque el gate cuantitativo es previo. No se habilitan
Stage 2, fachada, PBR, GLB/LODs, runtime, distribución, marca ni despliegue.

Decisión terminal:

`FINAL_ITERATION_FAIL_CLOSE_CONTROL7_NO_STAGE2_PBR_GLB_RUNTIME`.

La siguiente continuación válida requiere nueva evidencia/calibración pública
o revisar formalmente la compatibilidad de las trazas semánticas; no autoriza
una cuarta deformación Control7.

## Reproducción

```bash
blender --background --factory-startup \
  --python blender/scripts/build_tower_control7_analytic.py -- --iteration 3
python3 blender/scripts/score_tower_control7_candidate.py --iteration 3
python3 -m unittest blender.tests.test_control7_metric_preflight \
  blender.tests.test_control7_analytic_gate
```

Artefactos canónicos:

- `blender/source/VMC_TOWER_CONTROL7_ANALYTIC_03.blend`;
- `blender/exports/VMC_TOWER_CONTROL7_ANALYTIC_03_validation.json`;
- `blender/exports/VMC_TOWER_CONTROL7_ANALYTIC_03_metric_score.json`;
- cuatro `CLEAN`, cuatro overlays registrados y dieciséis máscaras semánticas
  bajo `blender/previews/`.
