# Performance Budget

- Draw calls estables: `< 200`.
- Triángulos visibles: objetivo inicial `< 250.000`.
- Frame time: ideal p95 `< 16,7 ms`; fallback p95 `< 33,3 ms` en laptop moderna.
- Texturas: 2K máximo por defecto, mipmaps y compresión cuando aporten.
- Instancing obligatorio para mobiliario recurrente; un asset que cumple solo puede exceder el presupuesto al multiplicarse.
- LOD/culling/lazy load para objetos complejos, lejanos o invisibles.
- Sombras de contacto finitas/horneadas; no renderizar pases auxiliares offscreen cada frame.
- Sin crecimiento monotónico de memoria en cinco recorridos.

Medir por etapa y perfil con `?diagnostics=1`, viewport, DPR, navegador, hardware, draw calls, tris, texturas, programas, frame time y consola. No inferir cumplimiento desde el tamaño del GLB o una captura.
