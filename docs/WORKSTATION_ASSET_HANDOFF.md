# Workstation modular · handoff de asset

## Estado

`VMC_WORKSTATION_MODULAR_01` es un paquete propio y reproducible en estado
**DEMO / NO VERIFICADO**. No contiene silla, fotos, texturas de referencia ni
material externo. Los GLB fuente terminan en `.working.glb`. Los monitores LOD1
y LOD2 tienen copias inmutables registradas como candidatos runtime
experimentales. El A/B full-floor vigente se activa con
`?monitorAsset=curved-34-lod2`; no está aprobado para producción. El escritorio
y los otros LOD mantienen `distribution.approved = false`.

El A/B monitor-only LOD2 midió 93 calls / 231.195 tris y pasó el objetivo
geométrico local de 250.000 tris. El A/B combinado con la silla high-back LOD2
local, sin modificar layout ni conteos, midió 91 / 190.363 en la vista base y
84 / 190.019 en la isla central. Las dos últimas son métricas de escena completa
con 130 monitores, 176 sillas y 98 pantallas, no del monitor aislado. Ninguna
medición constituye aprobación visual o benchmark de hardware productivo.

La fuente reproducible es
`blender/scripts/generate_workstation_modular.py`. Produce:

- `blender/source/VMC_WORKSTATION_MODULAR_01.blend`;
- escritorio `1600 × 800 mm`, LOD0 y LOD1;
- monitor curvo ultrawide aproximado `811,4 × 360,7 mm`, `1800R`, LOD0, LOD1
  y LOD2 full-floor;
- previews Eevee PBR/clay del conjunto, frente/dorso general y
  frente/dorso/clay específicos de LOD2;
- manifests individuales y
  `blender/exports/VMC_WORKSTATION_MODULAR_01_validation.json`.

Regeneración:

```bash
blender --background --factory-startup \
  --python blender/scripts/generate_workstation_modular.py
```

## Contrato espacial

| Asset      | Pivote                                     | Frente Blender      | Frente GLB          | Anclaje esperado         |
| ---------- | ------------------------------------------ | ------------------- | ------------------- | ------------------------ |
| Escritorio | centro del footprint, sobre piso           | `-Y`                | `+Z`                | `y = 0`                  |
| Monitor    | centro de la base, contacto con escritorio | pantalla hacia `-Y` | pantalla hacia `+Z` | `y = 0,75 m` al montarlo |

La pantalla está centrada `0,270 m` sobre el pivote del monitor. Por eso un
anchor actual de pantalla a `y = 1,02 m` se convierte en raíz de monitor a
`y = 0,75 m` mediante un offset local fijo; no requiere mover el anchor.
Las patas en V se extienden hacia el mismo lado que la pantalla (`-Y` en
Blender, `+Z` en glTF), es decir, hacia la persona. El root de cada GLB exporta
`vmc_front` y `vmc_pivot`; el reporte valida esos extras y la normal media de la
pantalla. Las vistas `VMC_MONITOR_CURVED_34_01_FRONT.png` y
`VMC_MONITOR_CURVED_34_01_REAR.png` son la prueba visual real de orientación.

## Mapping exacto de meshes

`{N}` vale `0` o `1` para escritorio y `0`, `1` o `2` para monitor. Cada mesh
tiene una sola primitive y el material indicado; la sustitución LOD puede
resolverse por el sufijo semántico, sin depender del índice de nodo.

| Mesh glTF                                                     | Material                          |
| ------------------------------------------------------------- | --------------------------------- |
| `VMC_DESK_1600_MODULAR_01_LOD{N}_DESK_FRAME_POWDER_WHITE`     | `MAT_DESK_FRAME_POWDER_WHITE`     |
| `VMC_DESK_1600_MODULAR_01_LOD{N}_DESK_LAMINATE_WARM_WHITE`    | `MAT_DESK_LAMINATE_WARM_WHITE`    |
| `VMC_DESK_1600_MODULAR_01_LOD{N}_DIVIDER_ACOUSTIC_BEIGE`      | `MAT_DIVIDER_ACOUSTIC_BEIGE`      |
| `VMC_DESK_1600_MODULAR_01_LOD{N}_PEDESTAL_WARM_GREY`          | `MAT_PEDESTAL_WARM_GREY`          |
| `VMC_MONITOR_CURVED_34_01_LOD{N}_MONITOR_FRAME_BLACK_POLYMER` | `MAT_MONITOR_FRAME_BLACK_POLYMER` |
| `VMC_MONITOR_CURVED_34_01_LOD{N}_MONITOR_SCREEN_DARK_BLUE`    | `MAT_MONITOR_SCREEN_DARK_BLUE`    |
| `VMC_MONITOR_CURVED_34_01_LOD{N}_MONITOR_STAND_DARK_METAL`    | `MAT_MONITOR_STAND_DARK_METAL`    |

Sólo LOD0 agrega:

- `VMC_DESK_1600_MODULAR_01_LOD0_HARDWARE_BRUSHED_METAL` →
  `MAT_HARDWARE_BRUSHED_METAL`;
- `VMC_DESK_1600_MODULAR_01_LOD0_HARDWARE_RUBBER_BLACK` →
  `MAT_HARDWARE_RUBBER_BLACK`;
- `VMC_MONITOR_CURVED_34_01_LOD0_MONITOR_INDICATOR_CYAN` →
  `MAT_MONITOR_INDICATOR_CYAN`.

Los roots son `VMC_DESK_1600_MODULAR_01_LOD{N}_ROOT` y
`VMC_MONITOR_CURVED_34_01_LOD{N}_ROOT`. No hay texturas, animaciones ni cámaras
en los GLB.

LOD2 conserva exactamente tres meshes/materiales: frame, screen y stand. Su
copia de `public/assets/experimental/` está habilitada sólo para el A/B
full-floor; esto no constituye promoción ni aprobación de producción.

## Sustitución futura sin cambiar layout ni conteos

`performanceInteriorLayout.ts` sigue siendo la fuente única de posiciones,
rotaciones, owners y cantidades. La integración no debe reautorizar ni
recalcular esos arrays.

1. Cargar cada GLB una sola vez y extraer los meshes por nombre/material
   semántico; no clonar escenas completas por puesto.
2. Para los 130 monitores, usar exactamente los transforms de
   `layout.monitorFrames`. Aplicar sólo el offset rígido de pivote
   `screenCenter → base` (`-0,270 m` en Y local). La rotación existente de `0`
   o `π` orienta automáticamente el frente `+Z` hacia su silla.
3. Conservar los 130 anchors de workstation y pedestal. Las piezas de top,
   frame y pedestal pueden instanciarse desde el GLB sobre esos anchors sin
   alterar IDs, owners ni separación de islas.
4. No reemplazar a ciegas `deskDividers`: hoy representan tramos agregados por
   bench. Mantener sus transforms y cantidades, o crear un adapter que repita
   sólo el submesh semántico del divisor dentro de cada tramo; nunca duplicar
   dos divisores coincidentes entre puestos opuestos.
5. Mantener los asserts vigentes: 130 monitores, 130 pedestales y 390 frentes
   de cajón, además de la igualdad de IDs/centros del layout antes y después.
6. LOD0/LOD1/LOD2 deben compartir el mismo root y transform de instancia. El
   cambio de LOD sólo sustituye geometría; no puede cambiar posición, rotación,
   escala ni handedness.

Para conservar costo estable, cada LOD ya está consolidado por material. La
integración debe mantener instancing por submesh/material. Como los working GLB
usan `EXT_meshopt_compression`, el loader WebGL deberá configurar
`MeshoptDecoder` y probar fallback antes de cualquier promoción.

## Gates del candidato experimental

- Validar manifests contra `assets/manifests/asset-manifest.schema.json` y los
  GLB con glTF Transform.
- Comparar Blender frente/dorso contra un screenshot WebGL real con la misma
  orientación y escala.
- Medir el costo multiplicado de LOD0/LOD1 con los conteos completos.
- Para LOD2, validar `<=300` tris. El asset resultante tiene 184 tris y 3 calls;
  el A/B monitor-only quedó en 231.195 tris y el combinado bajó de 200.000 en
  las vistas interior medidas. El gate geométrico local está cumplido; falta
  repetir el benchmark en hardware objetivo.
- Ejecutar los tests de layout y demostrar que IDs, conteos y centros no
  cambiaron.
- La copia experimental del monitor tiene aprobación de distribución limitada
  al A/B solicitado por el dueño del repositorio y su hash está registrado.
- Promover a `public/assets/approved/` requiere todavía gate visual WebGL,
  benchmark multiplicado en hardware objetivo y aprobación de producción
  explícita.

Hasta completar esos gates, el candidato debe seguir opt-in con fallback
procedural local y no puede convertirse en el default.

LOD1 queda como evidencia del primer A/B. LOD2 es el candidato full-floor
actual y sigue sujeto al gate visual WebGL, al benchmark en hardware objetivo y
a la autorización explícita antes de cualquier publicación de producción.

La silla high-back LOD2 no forma parte de este paquete público: su adapter está
en un import dinámico protegido por `import.meta.env.DEV`. La verificación de
producción debe demostrar ausencia de `VMC_CHAIR_HIGH_BACK_DEMO`,
`chairAsset=` y `high-back-lod2` en los chunks generados.
