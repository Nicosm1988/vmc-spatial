# Control4 clay gate

Gate binario de geometría previo a materiales. Usa exclusivamente el datum GCBA
y las referencias públicas licenciadas de
`references/public/torre-ypf/control4/`. Ninguna foto privada participa del
control y ninguna dimensión oculta se deduce desde una sola perspectiva.

## Contrato de captura

- origen de control `O = (31, -60, 20) m`;
- altura máxima `H = 159,5 m`;
- `+X` hacia el río, `-X` hacia la ciudad, `+Y` arriba y `+Z` longitudinal;
- piso 16 conserva `worldY = 0`;
- LOD0 sin logo, entorno, vegetación, UI, DOF ni postproceso;
- clay gris, fondo neutro, luz uniforme;
- `1600×1600`, `near = 0,1`, `far = 2000`, `up = (0, 1, 0)`, roll cero;
- los FOV de esta tabla son verticales y exclusivos de QA.

| ID            | Posición world m          | Target world m   | FOV | Evidencia principal                 |
| ------------- | ------------------------- | ---------------- | --: | ----------------------------------- |
| `C4_CITY`     | `(-543,2, -31,3, 36,0)`   | `(31, 19,8, 20)` | 28° | refs `01`, `02`: ciudad y jardín    |
| `C4_RIVER`    | `(541,4, -31,3, 4,1)`     | `(31, 19,8, 20)` | 28° | refs `06`, `07`, `09`: proa y curva |
| `C4_OBLIQUE`  | `(-311,9, -50,4, -322,9)` | `(31, 16,6, 20)` | 32° | refs `03`, `04`, `05`: masa y base  |
| `C4_ELEVATED` | `(-367,8, 139,4, 339,0)`  | `(31, 24,5, 20)` | 30° | ref `08`: masas y cubiertas         |

Cada cámara produce una captura limpia y otra con contorno superpuesto.
`C4_CITY` agrega crop de jardín/corona; `C4_OBLIQUE`, crop de lobby/pérgola.

## Landmarks obligatorios

- Dos máximos geométricos `159,5 ±0,1 m` y `142,6 ±0,1 m`; diferencia
  `16,9 ±0,2 m`.
- Las dos masas aportan al menos 15% del ancho proyectado en `C4_OBLIQUE` y
  `C4_ELEVATED`, sin ranura de cielo entre ellas.
- Contacto volumétrico continuo desde lobby hasta coronamiento; no son dos
  torres apoyadas lateralmente.
- La proa muestra una sagitta de 3–8% del ancho de cuerda a media altura, con
  continuidad tangencial y sin facetas visibles.

Nota de hipótesis Control 5: `CAGE_01` usó `2,0 m / 37,6 m = 5,32%`, dentro de
la banda numérica pero insuficiente en la captura contractual `C4_RIVER`; se
leyó plana y con hombros achaflanados. `CAGE_02` ensaya
`3,0 m / 37,6 m = 7,98%` para recuperar lectura a cámara. Ambos valores son
`DEMO / NO VERIFICADO`: el segundo es un ajuste camera-matched, no una
medición, survey ni extensión del datum GCBA.

`Control5 CAGE_03` conserva esa proa y cierra el estudio de cage con una sola
piel manifold: frente ciudad continuo, dos setbacks laterales de `1,45 m` y
bandas visibles de `8%` por lado, más una cubierta única `25×25` con meseta alta,
transición C1 y meseta baja. Esas dimensiones también son hipótesis
camera-matched `DEMO / NO VERIFICADO`. Las cuatro capturas CLEAN y los overlays
contra `01/07/03/08` se serializan como `vmc.control4.registration.v1`, pero son
`DIAGNOSTIC_COMPLETE_NOT_SCOREABLE`: no se calculan P95/P99 mientras falten el
vacío físico del jardín y los bordes semánticos de fachada/base. Por eso la
integridad técnica del cage no modifica el `FAIL` visual ni habilita PBR.
- En `C4_CITY` aparecen dos alas laterales urbanas de aproximadamente 4–10% del
  ancho total cada una.
- Los coronamientos tienen alturas e inclinaciones opuestas y producen la
  lectura de abrazo; no son remates rectangulares genéricos.
- El jardín es un vacío de 5,5–6,5 pisos, 15–19% de la altura y 45–60% del ancho
  de la cara urbana; deja 4–6 pisos hasta la corona.
- Jambas, losas interrumpidas y fondo dan profundidad al jardín; no puede ser un
  plano negro, textura ni hueco superficial.
- Hay 36 bandas; el pitch ordinario varía como máximo 5%, salvo lobby, jardín y
  coronamiento.
- La piel río tiene modulación horizontal continua y la piel ciudad una grilla
  de vanos mayores; una retícula uniforme para ambas no cumple.
- La base unifica el lobby durante 1,5–2,5 pitches y apoya ambas masas en planta
  baja.
- La pérgola contiene vigas paralelas repetidas, soportes cilíndricos, proyección
  exterior y conexiones perceptibles.

## Tolerancias de contorno

Después de registrar cada referencia:

- error P95 del borde principal `≤3%` de la altura proyectada;
- error local máximo `≤6%`;
- jardín y extremos de corona dentro de `±1 pitch`;
- ninguna cámara recorta base o coronamiento.

Las referencias son previews y no conservan una calibración completa; estas
tolerancias son intencionalmente más amplias que las de un relevamiento
fotogramétrico.

### Protocolo de registro reproducible

- `C4_CITY` usa `01-city-garden-full.jpg`; `C4_RIVER`,
  `07-river-side.jpg`; `C4_OBLIQUE`, `03-city-oblique.jpg`; y `C4_ELEVATED`,
  `08-aerial-oblique.jpg`. Las demás fotos públicas sólo corroboran landmarks.
- El ajuste puntuable es una similitud 2D robusta: traslación, escala uniforme y
  roll. No admite escala independiente por eje, shear, corrección de lente ni
  crop deformante.
- Una homografía puede diagnosticar diferencia de cámara sobre una única cara
  aproximadamente plana, pero no participa del gate ni puede aplicarse al
  contorno, la proa o los coronamientos.
- Cada vista declara landmarks normalizados, polilíneas semánticas
  (`outer_left`, `outer_right`, `crown_high`, `crown_low`, `mass_joint` y
  `garden`) y polígonos de exclusión con motivo. Un punto oculto se registra
  como `null`; no se extrapola.
- El error usa distancia simétrica entre segmentos del mismo ID, con igual peso
  referencia→modelo y modelo→referencia. Se reportan P95, P99 y máximo como
  porcentaje de la altura renderizada.
- Si la homografía reduce al menos 40% el P95 de su ROI y la discrepancia entre
  ambos registros supera 2% de la altura, la vista queda
  `BLOCKED_CAMERA_MISMATCH`: no absuelve el asset, pero tampoco se convierte en
  un P0 geométrico artificial.
- Cada overlay puntuable muestra contorno del render en cian, referencia en
  magenta, exclusiones en amarillo y residuales por umbral. El overlay de
  homografía se rotula `NO GATE`.

El registro se serializa como `vmc.control4.registration.v1`, incluyendo hashes
de fuentes, matrices, anotaciones, exclusiones y métricas por vista. Una cifra
sin esos insumos no es evidencia válida.

## Bloqueos P0

- datum, piso 16, orientación río/ciudad o alturas contractuales alterados;
- una sola masa, masas separadas o interpenetración falsa;
- fachada río plana, prismática o visiblemente facetada;
- coronamientos iguales, invertidos, planos o sustituidos por un cartel;
- jardín ausente, en la cara incorrecta, menor a cinco pisos o resuelto como
  textura;
- error P95 `>5%` en dos cámaras o máximo `>8%` en cualquiera;
- geometría no manifold, auto-intersecciones, caras coplanares visibles o piezas
  flotantes.

## Bloqueos P1

- error P95 entre 3–5% en una cámara;
- alas, curvatura o proporciones del jardín fuera de banda;
- ritmo de pisos inconsistente;
- misma modulación aplicada a ambas pieles;
- lobby o pérgola incompletos;
- cantos sin espesor, faceting o quiebres accidentales;
- captura no reproducible con los transforms fijados.

Condición de salida: cuatro capturas y crops presentes, doce landmarks
aprobados, `0 P0`, `0 P1` y revisión independiente. Recién entonces se habilita
lookdev PBR.
