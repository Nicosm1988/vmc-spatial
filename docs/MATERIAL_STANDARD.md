# Material Standard

- PBR plausible: base color, normal, roughness, metalness, AO/lightmap y emissive sólo cuando correspondan.
- Dieléctricos (vidrio, tela, plástico, madera, alfombra, hormigón) usan `metalness = 0`; los metales expuestos pueden usar valores altos.
- Vidrio arquitectónico: IOR y espesor plausibles, roughness controlada, reflejos legibles y transmission sólo en perfiles que lo soporten.
- Diferenciar perceptualmente malla, polímero, metal, madera, alfombra, vidrio, panel acústico, goma, pantalla y cielorraso.
- AO/lightmaps horneados sólo si mejoran evidencia visual y costo medido.
- Un solo owner aplica tone mapping. ACES y exposición deben quedar explícitos por pipeline/perfil; no duplicar curva en renderer y composer.
- Anisotropía, mipmaps y resolución se limitan por capacidad del renderer y densidad de texel.
