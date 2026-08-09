# Asset Pipeline

```text
referencia autorizada o asset licenciado
→ manifest de ingreso
→ blender/source (1 m, naming, transforms, normals, UV)
→ blender/previews (clay + PBR reales)
→ blender/exports (GLB fuente)
→ glTF Transform (dedupe/prune/compresión medida)
→ public/assets/approved
→ AssetRegistry
→ golden WebGL scene
→ benchmark + aprobación
```

Separar fuente, working, export y runtime. Fotos restringidas sólo en rutas privadas ignoradas. Cada golden asset debe pasar silueta/proporciones/material, preview Blender, carga/fallback WebGL, manifest, licencia, hash, tris, draw calls, textura/memoria y costo multiplicado antes de instanciarse.

Rutas operativas:

- `blender/source/`: fuente propia o licenciada con manifest completo;
- `blender/source_assets/private/quarantine/`: custodia local ignorada, nunca runtime;
- `blender/exports/*.working.glb`: export intermedio no aprobado;
- `blender/previews/`: clay/PBR de revisión sin fotografía privada incrustada;
- `assets/manifests/`: manifiestos validados contra el schema del repositorio;
- `public/assets/approved/`: único destino admitido para GLB distribuible.

Los scripts de Blender exportan por defecto a `blender/exports/`. La promoción a
`public/assets/approved/` es un paso distinto y deliberado; no se realiza desde
Blender ni desde el auditor.
