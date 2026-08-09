# Final QA Report · 2026-08-09

## Veredicto

**QA técnica: PASS. Aceptación visual/global: FAIL. Clasificación: DEMO / NO
VERIFICADO.**

La aplicación termina esta ronda con un único Canvas/world frame, navegación
reversible Torre ↔ Piso 16 ↔ Sala, movimiento libre, Editor 3D sobre la misma
representación y poblaciones exactas de `176` sillas, `130` monitores y `98`
pantallas horizontales. No se hizo commit, push ni deploy.

El resultado no se declara cinematográfico, fotorrealista ni listo para
producción: el exterior Control8 no pasa el contrato multivista y la silla I4
no pasa el gate de close-up. El lettering `YPF` es geometría DEMO propia, no un
logo oficial autorizado.

## Gates automatizados

| Control                | Resultado    | Evidencia                                                                                                            |
| ---------------------- | ------------ | -------------------------------------------------------------------------------------------------------------------- |
| TypeScript             | PASS         | `npm run typecheck`                                                                                                  |
| ESLint/Prettier        | PASS         | `npm run lint` y `npx prettier --check`                                                                              |
| Unit/integration       | PASS         | `39` archivos, `202` tests                                                                                           |
| Build Vite             | PASS         | build de producción local; warnings conocidos de imports dinámicos, sin error                                        |
| Auditoría de assets    | PASS         | `15` assets: `4` approved, `6` experimental, `5` quarantine; `0` errores, `12` warnings esperados de cuarentena/KTX2 |
| E2E Chromium           | PASS         | `11/11`, `0` unexpected/flaky/skipped, `795.317 ms` (`13:15,317`)                                                    |
| Captura navegador real | PASS técnico | WebM completo, siete PNG, `0` errores de consola y decodificación integral sin error                                 |

El E2E verifica apertura/clasificación, continuidad de cámara, reduced motion y
cancelación con Escape, fallback 2D/WebGL, PNG real, viewport móvil, Editor 3D
compartido, doble clic/caminata/retorno, presupuesto de las tres etapas,
preferencia nocturna, export/import/refresh y cinco recorridos completos.

## Presupuesto medido

Suite E2E completa, perfil `balanced`, viewport `1280×720`, DPR `1`,
Chromium WebGL2/SwiftShader:

| Escena estable | Calls |    Tris |
| -------------- | ----: | ------: |
| Exterior       |    81 | 103.850 |
| Piso 16        |   140 | 159.711 |
| Sala           |   100 | 108.467 |

En los cinco retornos comparables al exterior, los recursos quedan exactamente
en `65 calls / 26.890 tris / 144 geometrías / 35 texturas / 129 programas` en
cada ciclo. Los heaps usados fueron `43.372.620`, `43.697.600`, `43.873.288`,
`44.011.796` y `44.126.828 B`. El crecimiento post-warm-up es `429.228 B`; los
incrementos `175.688 / 138.508 / 115.032 B` son menores que `262.144 B` y
decrecientes. Esto prueba ausencia de crecimiento material bajo la ruta
controlada, no ausencia universal de fugas. No se informa FPS de SwiftShader.

El perfil `performance` a `800×600` y el diagnóstico del culling espacial están
documentados por separado en [PERFORMANCE_BASELINE.md](./PERFORMANCE_BASELINE.md).

## Video y capturas reales

Video:

- [recorrido completo WebM](../output/playwright/final-qa/vmc-spatial-real-browser-2026-08-09T11-59-15-766Z.webm)
- VP8/WebM, `960×540`, `25 fps`, `8:45,040`, `31.425.553 B`
- SHA-256 `d0c180d782402c7173559ad8731625c3dc00fdff7829fb57df31d5c669945f9d`
- recorrido: exterior día → Piso 16 → sala/isla → videowall → movimiento libre
  → noche → regreso a torre → Editor 3D → presentación
- validación: metadata legible, seekable, decodificación completa y cero
  errores de consola capturados

Capturas `960×540`:

| Checkpoint           | Archivo                                                                                              | SHA-256                                                            |
| -------------------- | ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| Exterior día         | [PNG](../output/playwright/final-qa/vmc-spatial-exterior-day-2026-08-09T11-59-15-766Z.png)           | `e7203c7be8a0832e594f847931aa7edf70aac80371dca3cc979027d3f5ebca88` |
| Piso 16              | [PNG](../output/playwright/final-qa/vmc-spatial-floor16-2026-08-09T11-59-15-766Z.png)                | `fbf976f867b7c354a08ee05cadb343da190fde2c892294d056d03b84f0102d05` |
| Isla interior        | [PNG](../output/playwright/final-qa/vmc-spatial-interior-island-day-2026-08-09T11-59-15-766Z.png)    | `267b110b9305b6b0f9ab7cda7984e2b2033efb87beef8841ebe915db866696aa` |
| Videowall            | [PNG](../output/playwright/final-qa/vmc-spatial-interior-videowall-day-2026-08-09T11-59-15-766Z.png) | `0d6bcb37d1fe23ddf348ae49c25a04367ded152ddf3319279a420ca1f1c92f0e` |
| Sala noche           | [PNG](../output/playwright/final-qa/vmc-spatial-interior-night-2026-08-09T11-59-15-766Z.png)         | `58c9763f658395fbc7d845d1b73141030334a867340ec7dfe1aa01f12328b30a` |
| Retorno exterior     | [PNG](../output/playwright/final-qa/vmc-spatial-exterior-return-2026-08-09T11-59-15-766Z.png)        | `095ee8501fb096f19685891156f8e711cb0c7adcfa84d4232f78a04790402b73` |
| Editor 3D compartido | [PNG](../output/playwright/final-qa/vmc-spatial-editor-3d-shared-world-2026-08-09T11-59-15-766Z.png) | `ae2c988821abb8c5084e702d867fb8aae4e99606fced9bca83aa840c482d3fe6` |

La inspección visual confirma Canvas no vacío, ausencia de cuadros negros y la
misma torre en presentación/Editor. También confirma el blocker: la torre sigue
siendo una reconstrucción conceptual y no alcanza el objetivo de realidad de
última generación.

## Gates visuales que siguen cerrados

- Exterior Control8: **FAIL terminal** en ciudad/río/oblicua/elevada. No hay
  Stage 2, PBR, GLB ni runtime promovido. No iniciar Control9 ni relajar
  `P95 <=3% / máximo <=6%`.
- Silla I4: **FAIL 3,63/5**, con diagonal de shading WebGL P1 y
  casters/mecánica insuficientes. Permanece offline y no distribuible.
- No existe validación arquitectónica/metricada del interior ni autorización
  de marca oficial.

Para reabrir el exterior hace falta CAD/BIM autorizado, survey/nube de puntos
que cubra la torre o un set formalmente recalibrado de cámaras y contornos. La
promoción a producción requiere además aceptación visual y confirmación
explícita de deploy.
