# Control5 cage gate

Cambio de método posterior a tres iteraciones fallidas de Control4. Reutiliza
las cámaras, referencias públicas, tolerancias y protocolo de registro de
`docs/CONTROL4_CLAY_GATE.md`, pero prohíbe dos envolventes completas solapadas.

## Hipótesis

Una única piel exterior manifold debe producir el contorno combinado de Torre
YPF. La cara urbana plana, la proa convexa, los hombros y los coronamientos son
face sets de la misma envolvente. La dualidad de masas aparece en el split
superior y, más adelante, en dos sistemas de fachada; no mediante una costura
entre slabs independientes.

Clasificación obligatoria:

`GCBA-derived camera-matched envelope / DEMO / NO VERIFICADO`.

## Entrega CAGE_01

- un solo `C5_ENVELOPE` watertight con loops correspondientes;
- cara `URBAN_FLAT` de `39–43 m` en `C4_CITY`, sin punta ni gable;
- face set `RIVER_BOW` con cuerda `37,6 m`, sagitta DEMO `2,0 m` y continuidad
  tangencial;
- `SHOULDERS` continuos, sin ranura, seam exterior ni caras coplanares;
- techo ciudad con máximo exacto `159,5 m`;
- techo río con máximo exacto `142,6 m`;
- `CROWN_RISER` compartido y cerrado entre ambos patches;
- cuatro renders `CLEAN` en las cámaras contractuales;
- JSON con alturas, ancho urbano proyectado, sagitta, face sets, topología,
  bounds, transform de cámara y clasificación;
- `visual_gate = FAIL_PENDING_INDEPENDENT_REVIEW`.

En este corte no entran jardín, decks, base, pérgola, modulación, PBR, GLB ni
runtime. Puede existir una guía no renderizable para los landmarks del jardín.

## Cierre del cage

`CAGE_01` falló visualmente por pared/riser central, proa insuficiente y lectura
de dos placas. `CAGE_02` recuperó una piel C1 y proa `3,0/37,6 m`, pero su frente
plano y cap monótono todavía parecían un prisma genérico. `CAGE_03` es la última
iteración de este método:

- una sola envolvente manifold, un componente y un material clay;
- frente ciudad continuo, sin C/herradura, con setbacks DEMO laterales de
  `1,45 m` y bandas visibles de aleta del `8%` por lado;
- proa convexa C1 con sagitta DEMO `3,0 m` (`7,98%` de cuerda);
- cap único `25×25`, con meseta alta hasta `u=0,47–0,59`, transición C1 y
  meseta baja desde `u=0,79–0,89`; picos opuestos y sin V/riser;
- cotas GCBA exactas `159,5/142,6 m`, `0` non-manifold y `0` degeneradas;
- cuatro CLEAN y cuatro overlays diagnósticos registrados a `01/07/03/08`.

El cierre posterior reabrió sólo la coronación, sin autorizar Stage 2:

- `CAGE_04` iteración 01 probó dos patches explícitos y un step dentro de una
  única malla, pero ajustó la frontera GCBA mediante una cuadrática con
  residual RMS `2,196 m`; produjo un canopy/hook ancho y quedó `FAIL`.
- `CAGE_04` iteración 02 usa directamente los nueve pares de vértices de la
  frontera compartida GCBA. El desacuerdo nominal entre features es sólo
  centimétrico (RMS `0,023 m`, máximo `0,051 m`) y se conserva en el registro;
  el gap planar entre dominios es `0`, sin curve fit.
- la iteración 02 conserva una sola malla/material/componente, cotas exactas,
  `0` non-manifold, `0` degeneradas, proa `3,0/37,6 m`, dos aletas reforzadas y
  un step vertical cerrado sin vuelo ni intradós;
- los humps se reemplazaron por facets mono-slope con aristas controladas. La
  masa alta quedó más angosta desde río, pero la frontera real expone una
  coronación demasiado facetada en oblicua/elevada.

Las métricas del contorno de envolvente sí son puntuables y quedan separadas
del gate completo: `envelope_metrics_scoreable = true` y
`full_control4_gate_scoreable = false`. P95 por vista: ciudad `4,996%`, río
`10,277%`, oblicua `9,166%`, elevada `4,456%`; río tiene máximo `10,592%`.
Como dos vistas superan P95 `5%`, se activa la regla de corte:
`FREEZE_ITERATION02_RECOMMEND_BREP`. No se habilitan Stage 2, PBR, GLB,
runtime ni distribución.

## P0 del cage

- más de una envolvente exterior completa;
- costura vertical que divida la torre en dos placas;
- silueta `C`, herradura, dos rectángulos o dos torres laterales;
- cara ciudad vista de canto, punta, gable o ancho fuera de banda;
- proa plana, semicilíndrica o facetada;
- coronas como fan, domo, canopy, valle abierto o cuñas superpuestas;
- máximos, datum, orientación o cámaras alterados;
- non-manifold, degeneradas, piezas flotantes o solapes coplanares.

## Orden de promoción

1. Congelar `VMC_TOWER_CONTROL5_CAGE_04_02` como evidencia fallida reproducible.
2. Si se autoriza otra línea de trabajo, formular un B-rep de dos features que
   conserve la frontera GCBA compartida y los datos de altura, sin deformar
   nuevamente este cage.
3. Aprobar envolvente y abrazo en las cuatro vistas antes de Stage 2.
4. Recién después abrir jardín/base/pérgola y aplicar modulación diferenciada.
5. Ejecutar gate completo y revisión independiente con `0 P0/P1` antes de PBR,
   GLB o runtime.

Un PASS técnico no sustituye el gate visual.
