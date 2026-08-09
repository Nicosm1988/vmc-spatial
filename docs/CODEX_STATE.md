# Codex State

Fecha de corte: 2026-08-09.

- Estado global: rebuild técnico integrado; **gate visual FAIL** y clasificación
  `DEMO / NO VERIFICADO`. No hay aprobación de fidelidad ni producción.
- Recuperación: `recovery/antigravity-20260808` @ `2591ae8`; trabajo actual en
  `codex/vmc-cinematic-rebuild`, sin commit/push/deploy.
- Mundo continuo: torre, piso 16 y sala comparten un Canvas/world frame. Las
  rutas son reversibles y no intercambian escenas ni usan portal opaco.
- Cámara: ownership único, MapControls, doble clic, teclado, raycast/clearance,
  Escape, reduced motion y retorno explícito a Torre. Editor 3D usa el mismo
  renderer y encuadre; no auto-orbita.
- Interior: representación única para presentación/edición; `176` sillas,
  `130` monitores y `98` pantallas horizontales exactas. Conserva puerta
  corrediza doble, hero screen, paredes continuas, persianas y oficina de punta.
- Runtime interior: monitor 03 LOD2 default y planta LOD3 aprobada para los dos hero planters; silla
  I3 LOD2 y videowall LOD2 se usan sólo a distancia con fallback procedural
  cercano e histéresis. Las sillas I3 se dividen en celdas de `12 m` para
  frustum culling sin alterar layout ni conteos.
- Silla I4: técnica offline verde, visual independiente **FAIL 3,63/5** por una
  diagonal P1 en WebGL y mecánica/casters insuficientes. No está en `public/`,
  Registry, runtime ni distribución; no habilita SKU/fabricante.
- Exterior: Control7 y Control8 cerraron en FAIL multivista. Control8 I1 fue el
  mejor diagnóstico, pero falló ciudad/río/oblicua/elevada. No se inicia
  Control9 ni se relaja `P95 <=3% / máximo <=6%`; continuar requiere CAD/BIM,
  survey autorizado que cubra la torre o recalibración formal.
- Marca: el lettering `YPF` es geometría DEMO propia, no logo oficial. No se
  publica como marca oficial ni se despliega sin autorización.
- Privacidad: referencias restringidas permanecen bajo rutas ignoradas, fuera
  de Git actual, `public/`, bundle, video y servicios externos.
- Rendimiento: Piso 16 `119 calls / 153.214 tris`; Interior `67 / 108.062`;
  exterior de cinco ciclos `65 / 26.890`. Recursos WebGL post-warm-up estables;
  heap retenido `+438.000 B`, con incrementos decrecientes bajo `262.144 B`.
- QA final: typecheck, lint, `39` archivos / `202` tests y build verdes;
  auditoría de assets con `0` errores / `12` warnings no bloqueantes; E2E
  Chromium `11/11`. La captura real completa dura `8:45,040`, incluye siete
  checkpoints y cerró con cero errores de consola. Evidencia, hashes y límites
  en [`FINAL_QA_REPORT.md`](./FINAL_QA_REPORT.md).

Siguiente acción exterior: obtener CAD/BIM autorizado, un relevamiento que
cubra la torre o metadatos de cámara/contornos formalmente compatibles. No
deformar otra masa ni declarar calidad cinematográfica con el gate actual.
