# Control6 B-rep gate

Control6 cambia el método después del cierre fallido de Control5. Reutiliza
únicamente datum, cámaras, referencias públicas, máscaras y tolerancias ya
registradas. La geometría se reconstruye como dos B-reps poligonales cerrados,
no como patches, superficies armónicas, ajustes cuadráticos ni splines.

Clasificación obligatoria:

`GCBA-derived camera-matched B-rep / DEMO / NO VERIFICADO`.

## Contrato de geometría

- huellas GCBA conservadas como límites de planta;
- interfaz canónica de nueve vértices, con gap planar `0` hasta `142,6 m`;
- dos sólidos soportados: ciudad hasta `159,5 m` y río hasta `142,6 m`;
- secciones poligonales discretas unidas sólo por caras rectas;
- coronas definidas mediante loops, aristas y caps coplanares explícitos;
- proa río DEMO de `3,0/37,6 m` muestreada en 17 puntos, sin curva analítica;
- dos aletas urbanas bilaterales DEMO;
- `0` canopy, intradós, cusp, overhang o masa flotante;
- un material clay compartido, sin fachada, jardín, base, PBR ni marca.

La discrepancia nominal entre los dos features GCBA permanece registrada como
evidencia: RMS `0,023108 m`, máximo `0,050626 m`. No se ajusta ni se oculta.

## Iteración 01

`VMC_TOWER_CONTROL6_BREP_01` contiene exclusivamente la envolvente B-rep:

- ciudad: `362` vértices, `400` polígonos, `720` triángulos, un componente,
  volumen cerrado positivo `175.295,995 m³`;
- río: `282` vértices, `320` polígonos, `560` triángulos, un componente,
  volumen cerrado positivo `154.362,154 m³`;
- ambos: `0` aristas non-manifold y `0` caras degeneradas;
- bounds: `58,694 × 45,395 × 159,150 m`, datum inferior `0,35 m`;
- el archivo fuente no contiene librerías enlazadas ni imágenes externas.

Se generaron cuatro `CLEAN`, cuatro máscaras y cuatro overlays registrados. El
contorno exterior/corona es puntuable, pero el gate completo no lo es todavía:
`envelope_metrics_scoreable = true` y
`full_control4_gate_scoreable = false`.

| Vista | P95 | Máximo | Gate P95 ≤ 3% y máximo ≤ 6% |
| --- | ---: | ---: | --- |
| Ciudad | `6,385%` | `8,436%` | FAIL |
| Río | `10,999%` | `11,177%` | FAIL |
| Oblicua | `5,269%` | `7,809%` | FAIL |
| Elevada | `4,639%` | `8,104%` | FAIL |

Promedio P95: `6,823%`. La vista río es la restricción dominante. Las cuatro
vistas fallan, por lo que la revisión visual independiente (`≥4` por vista y
promedio `≥4,2`) queda bloqueada y no puede producir un PASS.

La lectura visual confirma el diagnóstico métrico: la masa alta es demasiado
angosta en ciudad, demasiado ancha y centrada en río, y la relación entre
hombros y coronas todavía se lee como un escalonamiento ortogonal genérico.
En oblicua/elevada persisten desvíos de ancho y posición en el techo. La base
inferior facetada también queda demasiado expuesta en algunas vistas.

Decisión:

`ITERATION01_FAIL_RECALIBRATE_BREP_WITHIN_TWO_REMAINING_ITERATIONS`.

## Próxima hipótesis acotada

## Iteración 02

`VMC_TOWER_CONTROL6_BREP_02` congela el cuerpo de I1 y cambia sólo el loop de
corona ciudad y su loft recto:

- los primeros `280` vértices del sólido ciudad —los siete loops de cuerpo—
  tienen delta máximo `0 m` contra I1;
- todos los vértices del sólido río tienen delta máximo `0 m` contra I1;
- huellas, nueve pares de interfaz, gap `0`, cotas, proa y aletas permanecen
  idénticos;
- la corona nueva usa seis esquinas explícitas, remuestreadas en `40` puntos
  sólo sobre segmentos rectos;
- arranca en `143,2 m`, queda contenida por el loop soporte de `142,6 m` y
  cierra con cap coplanar a `159,5 m`;
- no tiene vuelo, intradós, cusp ni piezas flotantes;
- conserva `644` vértices, `1.280` triángulos, dos componentes cerrados,
  `0` non-manifold y `0` degeneradas.

Las cuatro vistas se reprodujeron con `CLEAN`, máscara y overlay. I2 no alcanza
el gate obligatorio:

| Vista | P95 | Máximo | Gate P95 ≤ 3% y máximo ≤ 6% |
| --- | ---: | ---: | --- |
| Ciudad | `5,181%` | `5,828%` | FAIL |
| Río | `10,526%` | `11,270%` | FAIL |
| Oblicua | `5,631%` | `9,252%` | FAIL |
| Elevada | `4,504%` | `8,899%` | FAIL |

Promedio P95: `6,461%`. La revisión visual independiente sigue bloqueada.

El registro regional sí demuestra que la intervención produjo una señal útil:
`crown_high`, medida referencia→modelo, cumple P95 `≤3%` y máximo `≤6%` en las
cuatro vistas: ciudad `2,594/3,422%`, río `2,885/2,963%`, oblicua
`2,291/3,031%` y elevada `1,763/2,178%`. Esa corona queda congelada.

El error restante se localiza así:

- ciudad: ambos contornos exteriores;
- río: contorno derecho y `crown_low`;
- oblicua: ambos contornos y `crown_low`;
- elevada: contorno derecho y `crown_low`.

Existe además una restricción de medición comprobable: `crown_low` es una
arista semántica/interior de techo en las anotaciones públicas, mientras la
fuente modelo del métrico actual es exclusivamente el borde exterior de una
máscara alfa. Esa máscara no puede contener la arista interior. Deformar la
envolvente para convertirla artificialmente en silueta introduciría alas,
canopies o muescas que el contrato prohíbe.

Decisión:

`ITERATION02_FAIL_RESERVE_I3_LOW_ROOF_EDGE_AND_SHOULDER_LOOPS_ONLY`.

La única hipótesis reservada para I3 es congelar huellas, interfaz, alturas,
proa, aletas y la corona alta I2; recalibrar sólo loops discretos de hombros y
techo bajo; y agregar un pase semántico por face set `RIVER_LOW_ROOF` para
comparar `crown_low`. `outer_left`, `outer_right` y `crown_high` continúan
usando la máscara alfa exterior. Así I3 puede distinguir error geométrico de
una incompatibilidad fuente/semántica sin fabricar geometría falsa.

No se habilitan Stage 2, revisión estética final, PBR, GLB, runtime,
distribución, logo ni deploy hasta que cada vista cumpla ambos límites y luego
apruebe el gate visual independiente.

## Iteración 03 final

`VMC_TOWER_CONTROL6_BREP_03` ejecuta la única I3 autorizada y cierra Control6.
No modifica CITY ni la corona aprobada regionalmente en I2:

- delta máximo de todos los loops CITY contra I2: `0 m`;
- delta máximo de los primeros `280` vértices CITY: `0 m`;
- delta máximo de la corona CITY I2: `0 m`;
- delta máximo de la huella RIVER: `0 m`;
- delta máximo de interfaz, proa de 17 muestras y guías tangentes: `0 m`;
- sólo cambian los índices de hombro RIVER `1..6` y `26..31`, por offsets
  explícitos máximos de `9 m` y únicamente por encima de la huella exacta;
- los siete loops RIVER registran `0` autointersecciones;
- ambos sólidos conservan un componente, volumen positivo, `0` aristas
  non-manifold y `0` caras degeneradas;
- se conservan `644` vértices y `1.280` triángulos.

El pase `crown_low` deriva de las `40` caras reales del face set
`RIVER_LOW_ROOF`. Para renderizarlo se crea una copia transitoria sin espesor,
que se elimina antes de guardar el `.blend`; el asset final conserva sólo los
dos B-reps y no agrega volumen ni geometría runtime. `outer_left`,
`outer_right` y `crown_high` continúan usando el borde alfa exterior simétrico.
La traza pública dispersa `crown_low` se mide referencia→face set para no
penalizar ni inventar lados ocultos no anotados.

Resultado final compuesto:

| Vista | P95 | Máximo | Gate P95 ≤ 3% y máximo ≤ 6% |
| --- | ---: | ---: | --- |
| Ciudad | `5,157%` | `5,828%` | FAIL |
| Río | `6,402%` | `10,774%` | FAIL |
| Oblicua | `5,888%` | `7,481%` | FAIL |
| Elevada | `4,424%` | `8,974%` | FAIL |

Promedio P95: `5,468%`. Las cuatro vistas fallan. El desglose confirma que
`crown_high` sigue dentro de `3/6%` en todas las vistas, pero los contornos
exteriores y la arista de techo bajo no convergen simultáneamente. Alcanzar el
umbral con los grados de libertad restantes exigiría extender los hombros fuera
de una envolvente arquitectónica defendible; eso fabricaría volumen para
optimizar la métrica y viola el contrato de I3.

Decisión terminal:

`FINAL_ITERATION_FAIL_CLOSE_CONTROL6_NO_STAGE2_PBR_GLB_RUNTIME`.

No quedan iteraciones geométricas Control6 autorizadas. La revisión visual
independiente no se abre; Stage 2, PBR, LOD, GLB, runtime, distribución, marca y
deploy permanecen bloqueados. Cualquier continuación requiere una decisión de
método nueva o calibración/evidencia pública adicional, no otra deformación de
estos B-reps.
