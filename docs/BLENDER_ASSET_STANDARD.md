# Blender Asset Standard

- Unidades: 1 unidad = 1 metro; transforms aplicados y origen semántico.
- Naming: `VMC_[TIPO]_[VAR]_[XX]`.
- Target por asset: silla `<15k`, escritorio `<10k`, monitor `<8k` tris; validar además el costo multiplicado.
- Silueta, proporciones, espesores, bevels, smooth shading, normals, UV y materiales diferenciados antes de exportar.
- Texturas 2K máximo; PBR y compresión KTX2 sólo con benchmark/fallback.
- Formato runtime: GLB optimizado y validado con glTF Transform; preferir Meshopt cuando sea compatible y medido.
- Fuente `.blend`, preview Blender real, GLB optimizado, manifiesto y prueba WebGL son artefactos distintos.
