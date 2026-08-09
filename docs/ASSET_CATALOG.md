# Asset Catalog

`src/scene/assets/AssetRegistry.ts` es el punto de verdad de runtime. Ningún registro habilita distribución sin fuente, licencia y aprobación verificables.

| ID                        | Copia local de custodia                                                | SHA-256                                                            |   Tris | Estado                                          |
| ------------------------- | ---------------------------------------------------------------------- | ------------------------------------------------------------------ | -----: | ----------------------------------------------- |
| `VMC_CHAIR_ERGO_01`       | `blender/source_assets/private/quarantine/VMC_CHAIR_ERGO_01.glb`       | `41b0c1c3ce0a6e432a9faf5838e3a4bad0a0733be744e668663f179495a412d2` | 13.476 | cuarentena: sin procedencia/licencia/aprobación |
| `VMC_DESK_1600_01`        | `blender/source_assets/private/quarantine/VMC_DESK_1600_01.glb`        | `2afbcfa6a713c7e41fadeff9de7ed6778282a74727662780669fed9f30f902b2` |    436 | cuarentena: sin procedencia/licencia/aprobación |
| `VMC_MONITOR_34_01`       | `blender/source_assets/private/quarantine/VMC_MONITOR_34_01.glb`       | `2a18d012d08604870332d19e4713255f230acc2336075d9dc8a67af5f62839c8` |    244 | cuarentena: sin procedencia/licencia/aprobación |
| `VMC_LINEAR_LIGHT_01`     | `blender/source_assets/private/quarantine/VMC_LINEAR_LIGHT_01.glb`     | `24674405d4ba348a18929164c5b559c819b1c6cfdf517f3b4d9f9c7b3e222eda` |    260 | cuarentena: sin procedencia/licencia/aprobación |
| `VMC_VIDEOWALL_MODULE_01` | `blender/source_assets/private/quarantine/VMC_VIDEOWALL_MODULE_01.glb` | `0db71fadfae71cc9c43dca69c7b5b3e2fc0d41373ae9c2d0e595f8ab403bac89` |    108 | cuarentena: sin procedencia/licencia/aprobación |

La silla tiene 24 primitives y 13.476 tris; repetida 176 veces puede superar 2,37 M tris aun antes del resto de la sala. No puede escalarse como golden asset sin LOD/instancing por submesh y aprobación visual/legal.

Campos obligatorios del manifiesto: ID, archivo, fuente, autor, licencia y URL, fecha, hash, modificaciones, sensibilidad, permiso de distribución, aprobador por rol/ticket y fecha.

Las rutas `public/models/` de la tabla son históricas. Los cinco registros en
cuarentena de la tabla precedente tienen `runtime: null`, apuntan a una copia
local opcional bajo `blender/source_assets/private/quarantine/` y declaran
fallback procedural. Esa ruta privada está ignorada y puede no existir en un
clone limpio.

Ejecutar `npm run audit:assets` para verificar registro, existencia, hash, tamaño, metadata GLB, triángulos y texturas. La ausencia de un archivo deshabilitado en cuarentena es una advertencia; para promoción/CI se puede usar `npm run audit:assets -- --strict`.

## Runtime aprobado y fallback cercano

La sala combina geometría procedural propia con GLB aprobados y manifestados.
La carga y la partición fallan cerrado al procedural; ninguna variante cambia
los anchors ni las poblaciones exactas `176 sillas / 130 monitores / 98
pantallas horizontales`, distribuidas en cuatro paredes de videowall.

| ID / LOD                                  | Runtime                                                                          | SHA-256                                                            |  Tris | Calls | Alcance aprobado                |
| ----------------------------------------- | -------------------------------------------------------------------------------- | ------------------------------------------------------------------ | ----: | ----: | ------------------------------- |
| `VMC_MONITOR_CURVED_34_03_LOD2`           | `public/assets/approved/models/vmc-monitor-curved-34-03-lod2.glb`                | `8ea7fa9481ac782bef8e9fd5d66fab5120d9cc101ec95df6fc6c7fa67a3db045` |   256 |     4 | default full-floor, DEMO        |
| `VMC_PLANT_MODERN_POT_CC0_01_LOD3`        | `public/assets/approved/models/vmc-plant-modern-pot-cc0-01-lod3.glb`             | `5c264214bb9b4195a154407944b2e38b7b54d7c7861e6d2b6fb080163175f955` | 2.976 |     3 | dos hero planters, CC0 derivado |
| `VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD2` | `public/assets/approved/models/vmc-chair-hybrid-hardsurface-01-i3-lod2.glb`      | `dd5b998ae4643675e1c625066b456614fd887f7e3834474e4f8b0c259a3e2130` |   894 |     4 | sólo room-distance              |
| `VMC_VIDEOWALL_HORIZONTAL_55_01_LOD2`     | `public/assets/approved/models/vmc-videowall-horizontal-55-01-lod2-physical.glb` | `3e1b98cf75c2bc9c2612b53c601a642e1732c4eedb5ffd0def37f6b2a4505607` |    72 |     4 | sólo room-distance              |

Política dinámica:

- silla: procedural hasta `4,5 m`; I3 entra desde `5,5 m`;
- videowall: procedural hasta `3,5 m`; LOD2 entra desde `4,5 m`;
- la banda de `1 m` conserva el estado previo para evitar thrashing;
- las cuatro partes I3 se agrupan además en celdas de `12 m` para frustum
  culling. No se quita, mueve ni duplica ninguna silla.

Estos estados aprueban sólo el uso técnico/visual documentado. No prueban SKU,
fabricante, fidelidad física del espacio, marca ni producción.

## Candidatos e historia de revisión

Los siguientes assets son experimentos o evidencia histórica; no autorizan
producción:

| ID / LOD                              | Ubicación                                                                              | SHA-256                                                            |   Tris | Calls | Estado de integración                                                                         |
| ------------------------------------- | -------------------------------------------------------------------------------------- | ------------------------------------------------------------------ | -----: | ----: | --------------------------------------------------------------------------------------------- |
| `VMC_TOWER_EXTERIOR_GOLDEN_01_LOD0`   | `public/assets/experimental/models/vmc-tower-exterior-golden-01-lod0.experimental.glb` | `06f2872b0959cb7adbfe69da149758d4a0d8ac66647db457362205e7e27aafb4` | 35.524 |    23 | experimental público; opt-in `golden-01`, no default/productivo                               |
| `VMC_TOWER_EXTERIOR_GOLDEN_01_LOD1`   | `public/assets/experimental/models/vmc-tower-exterior-golden-01-lod1.experimental.glb` | `f856d64ccb6a91bbd44df5bcd9191783fb521cd5bd96a11d6d176d5645166d9b` | 11.156 |    23 | experimental público; opt-in `golden-01`, no default/productivo                               |
| `VMC_TOWER_EXTERIOR_GOLDEN_01_LOD2`   | `public/assets/experimental/models/vmc-tower-exterior-golden-01-lod2.experimental.glb` | `19331087710cc799a4c169053723d4d94a63c40aad538735f3f9797b22a03ffd` |  2.916 |    17 | experimental público; opt-in `golden-01`, no default/productivo                               |
| `VMC_MONITOR_CURVED_34_01_LOD1`       | `public/assets/experimental/models/vmc-monitor-curved-34-01-lod1.experimental.glb`     | `a79989763967ab3bc54cc49b1665c4961f022cd910ec9faaf3673b5556fe24ec` |    412 |     3 | experimental público; evidencia del primer A/B, no promovido                                  |
| `VMC_MONITOR_CURVED_34_01_LOD2`       | `public/assets/experimental/models/vmc-monitor-curved-34-01-lod2.experimental.glb`     | `db4a51d0929da3d7c1baf58f676439a87930988a4531b454fe0d3db94c675190` |    184 |     3 | A/B opt-in `?monitorAsset=curved-34-lod2`; distribución limitada al experimento, no promovido |
| `VMC_CHAIR_HIGH_BACK_DEMO_01_LOD0`    | `blender/exports/VMC_CHAIR_HIGH_BACK_DEMO_01_LOD0.working.glb`                         | `2db37669cf865cf6c1fd9dd2557073853dc9edd1df5f7be6c4d19ca096eb0d5d` |  2.208 |     4 | offline/local                                                                                 |
| `VMC_CHAIR_HIGH_BACK_DEMO_01_LOD1`    | `blender/exports/VMC_CHAIR_HIGH_BACK_DEMO_01_LOD1.working.glb`                         | `e78a4a8cd9cc52c1fa9eae18706f6f5a1f831542a4e75423ba4d2bdb9535495c` |  1.304 |     4 | offline/local                                                                                 |
| `VMC_CHAIR_HIGH_BACK_DEMO_01_LOD2`    | `blender/exports/VMC_CHAIR_HIGH_BACK_DEMO_01_LOD2.working.glb`                         | `08570662d0af714dbdabb7a1404add8cac566c7a1ca118391764f70c6dec9a67` |    640 |     4 | import dinámico DEV con `?chairAsset=high-back-lod2`; excluido del bundle productivo          |
| `VMC_TOWER_GCBA_PBR_CONTROL3_01_LOD0` | `blender/exports/VMC_TOWER_GCBA_PBR_CONTROL3_01_LOD0.working.glb`                      | `e9e3bbd9e45b3627c14019918e7e67f5e44b057fe619fcd910217f15f329fffd` | 14.064 |    15 | revisión local; gate visual FAIL                                                              |
| `VMC_TOWER_GCBA_PBR_CONTROL3_01_LOD1` | `blender/exports/VMC_TOWER_GCBA_PBR_CONTROL3_01_LOD1.working.glb`                      | `9437b18c12f41ac1839b4e7617a6934f24f5f6d5fb313042c6c70e9264e2fa87` |  7.428 |    15 | revisión local; gate visual FAIL                                                              |
| `VMC_TOWER_GCBA_PBR_CONTROL3_01_LOD2` | `blender/exports/VMC_TOWER_GCBA_PBR_CONTROL3_01_LOD2.working.glb`                      | `22495ced7d6e0d33983b15e78f11b62917390f63f7d888d7cc994fafdd11b0e2` |  4.392 |    15 | revisión local; gate visual FAIL                                                              |

La silla high-back es geometría original genérica, sin branding ni geometría de
fabricante. Su LOD2 reutiliza exactamente los 176 anchors/rotaciones del layout
con escala raíz `[1,1,1]`. La torre Control 3 conserva vértices y máximos del
extracto GCBA, pero no tiene UV ni evidencia suficiente para validar fachada,
coronamiento o jardín. El adapter WebGL usa proyección espacial sólo para el A/B
local; no cambia su estado legal o visual.

### Silla I4 rechazada

`VMC_CHAIR_HYBRID_HARDSURFACE_01_I4` permanece offline: LOD0 `12.368 tris / 4
calls`, LOD1 `3.920 / 4`, Meshopt/tangentes/PBR y contratos dimensionales
correctos. La revisión visual independiente fue **FAIL 3,63/5** por una diagonal
P1 de shading en WebGL y mecánica/casters insuficientes para close-up. Su
proyección `1 LOD0 + 3 LOD1 + 172 I3` no sustituye una medición integrada.
`distribution.approved=false`; no hay copia en `public/`, Registry ni runtime.

## Referencia oficial privada de silla

`VMC_CHAIR_COSM_OFFICIAL_REFERENCE` es un GLB obtenido del configurador oficial
para la configuración High Back con brazos regulables. Se conserva sólo en una
ruta privada ignorada: 360.933 tris, 34 objetos/draw calls de referencia,
texturas de hasta 1024 px y licencia de redistribución pendiente. No puede
cargarse en runtime, copiarse a `public/` ni publicarse; orienta únicamente la
silueta y las proporciones del modelo original DEMO.

## Calibración privada restringida

Las fotografías restringidas no se subieron a buscadores ni proveedores. La
comparación visual local sólo orienta morfología y dimensiones públicas; no
prueba SKU, marca ni autorización de uso:

- silla: familia probable **Herman Miller Cosm High Back**, confianza 0,78;
  dimensiones y opciones públicas en la [ficha oficial](https://www.hermanmiller.com/es_lac/products/seating/office-chairs/cosm-chairs/product-details/)
  y CAD de planificación en [recursos profesionales](https://www.hermanmiller.com/en_mx/products/seating/office-chairs/cosm-chairs/pro-resources/);
- monitor: familia probable **Samsung CH89 / C34H890**, confianza 0,72 para la
  familia y 0,45 para el SKU; especificaciones en [Samsung Business](https://www.samsung.com/us/business/support/owners/product/ch890-series-c34h890wgn/)
  y [Samsung Latinoamérica](https://www.samsung.com/latin/support/model.LC34H890WJLXZP/).

El configurador oficial permite descargar un GLB para planificación, pero los
[términos de MillerKnoll](https://www.millerknoll.com/legal/terms-of-use) no
otorgan de forma inequívoca redistribución comercial del modelo dentro de esta
app. Por eso la copia descargada permanece restringida y fuera del runtime.
Samsung no publica allí un CAD reutilizable y sus
[términos](https://www.samsung.com/us/common/legal/) tampoco habilitan copiar o
publicar contenido de marca. Ambos quedan `BLOCK` como imports y
`PROCEDURAL APPROX` como estrategia runtime sin logos.

Correcciones dimensionales derivadas de datos oficiales y permitidas para el
procedural: monitor aproximado `0,81 × 0,36 m`, curvatura `1800R`, VESA
`100 × 100 mm`. La identificación debe confirmarse con inventario, etiqueta o
documentación de compra antes de cambiar el estado a verificado.

## Material original aprobado

`VMC_CURTAIN_WALL_PANEL_V1` es el albedo WebP original de un módulo de curtain
wall corporativo. Se generó desde una especificación textual —sin cargar las
fotografías de referencia— y aporta vidrio, reflejo nuboso, persianas interiores
y perfilería de acero repetible a la envolvente 3D. Su manifiesto registra prompt,
transformación, hash y permiso de distribución.

`VMC_CARPET_WARM_GREY_V1` es un albedo WebP original de 1024 px generado desde
una especificación textual, sin subir fotografías restringidas. Está aprobado
para este runtime; el prompt, las transformaciones y el hash quedan registrados
en `assets/manifests/VMC_CARPET_WARM_GREY_V1.json`.

`VMC_CARPET_WARM_GREY_HEIGHT_V1` es su mapa de altura derivado localmente. Evita
reutilizar el albedo de color como bump y conserva provenance/hash independiente
en `assets/manifests/VMC_CARPET_WARM_GREY_HEIGHT_V1.json`.

## Horizonte atmosférico original

`VMC_RIO_HORIZON_DAY_V1` y `VMC_RIO_HORIZON_NIGHT_V1` forman el panorama
lejano compartido por exterior y piso 16. Ambos son originales, sin marcas ni
edificios vecinos, y se generaron sin subir fotografías restringidas. La versión
nocturna conserva el horizonte y la geometría óptica de la diurna para permitir
una transición estable; los manifiestos registran prompts, transformaciones,
hashes y autorización de distribución.

El panorama sólo representa cielo, río y costa distante. No sustituye la
geometría 3D de la torre, el emplazamiento, la fachada ni el interior y permanece
clasificado como fondo conceptual.

## Vegetación pública aprobada

`VMC_RIVER_TREE_A_V1` deriva del sprite fotográfico transparente “Horse Chestnut
Tree” publicado por Onsemeliot bajo CC0. El runtime usa una versión WebP de 1024
px como billboard cruzado instanciado para sustituir las copas esféricas del
emplazamiento y la reserva distante. Fuente, transformación, licencia y hash
están registrados en `assets/manifests/VMC_RIVER_TREE_A_V1.json`.
