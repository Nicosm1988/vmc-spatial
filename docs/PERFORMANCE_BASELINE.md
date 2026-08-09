# Performance Baseline · 2026-08-09

Entorno de control: Chromium Playwright, WebGL2/SwiftShader, DPR `1`, perfil
`performance`, branch `codex/vmc-cinematic-rebuild`. Estas cifras verifican
presupuesto geométrico y estabilidad de recursos; no representan FPS de una GPU
objetivo ni habilitan un claim de producción.

## Corte integrado actual

| Escena estable               | Viewport  | Calls |    Tris | Alcance                |
| ---------------------------- | --------- | ----: | ------: | ---------------------- |
| Exterior, fin de cada vuelta | `800x600` |    65 |  26.890 | cinco ciclos, exacto   |
| Piso 16, después de culling  | `800x600` |   119 | 153.214 | medición real post-fix |
| Interior, después de culling | `800x600` |    67 | 108.062 | medición real post-fix |

Antes de particionar las cuatro partes semánticas de silla I3 en celdas de
`12 m`, Piso 16 procesaba `256.818` tris e Interior `225.581`: el bounding
sphere del único lote de 176 instancias derrotaba el frustum culling. La
partición no elimina, duplica ni mueve objetos; conserva `176/130/98` y sólo
permite descartar celdas fuera de cámara.

## Cinco recorridos completos

Ruta: Torre → Piso 16 → Sala → Piso 16 → Torre, cinco veces,
con movimiento reducido y recolección explícita entre muestras exteriores
comparables.

| Ciclo | Calls |   Tris | Geometrías | Texturas | Programas |   Heap usado |
| ----: | ----: | -----: | ---------: | -------: | --------: | -----------: |
|     1 |    65 | 26.890 |        144 |       35 |       129 | 43.327.584 B |
|     2 |    65 | 26.890 |        144 |       35 |       129 | 43.698.504 B |
|     3 |    65 | 26.890 |        144 |       35 |       129 | 43.877.272 B |
|     4 |    65 | 26.890 |        144 |       35 |       129 | 44.034.596 B |
|     5 |    65 | 26.890 |        144 |       35 |       129 | 44.136.504 B |

Geometrías, texturas y programas son exactamente estables después del primer
ciclo. El crecimiento retenido post-warm-up es `438.000 B`; sus incrementos
`178.768 / 157.324 / 101.908 B` son decrecientes y menores que el umbral
material de `262.144 B` por tramo. Esto demuestra ausencia de crecimiento
material bajo esta ruta controlada, no “cero bytes” ni ausencia universal de
fugas.

## Assets repetidos vigentes

- monitor 03 LOD2: runtime default full-floor, `256 tris / 4 calls` semánticas;
- planta LOD3: runtime aprobado para dos hero planters, `2.976 tris / 3 calls`;
- silla I3 LOD2: aprobada sólo room-distance, `894 tris / 4 calls`, procedural
  `<=4,5 m`, entra desde `>=5,5 m`;
- videowall LOD2 físico: aprobado sólo room-distance, `72 tris / 4 calls`,
  procedural `<=3,5 m`, entra desde `>=4,5 m`.

La histéresis de `1 m` evita alternancia en los límites y cualquier dato o carga
inválida falla cerrado al procedural. A/B integrados previos: silla I3
`84 calls / 222.263 tris` frente a `87 / 240.215`; silla+videowall aprobados
`113 / 229.747`.

## Límites de interpretación

- no se publica FPS/frame-time de SwiftShader;
- la silla I4 queda fuera del runtime: su mezcla `1 LOD0 + 3 LOD1 + 172 I3`
  fue sólo una proyección de `242.815 tris / 92 calls` y falló el gate visual;
- el exterior Control7/8 no fue promovido y no participa como GLB de runtime;
- el baseline de 17,29 M tris de `phase3-balanced-2026-08-04.json` queda sólo
  como historia de la composición sustituida.
