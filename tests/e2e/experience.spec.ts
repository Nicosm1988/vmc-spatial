import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

type StableStage = 'exterior' | 'floor16' | 'interior'

interface SceneMetrics {
  calls: number
  triangles: number
  lines: number
  points: number
  geometries: number
  textures: number
  programs: number
  stage: string
  quality: string
  dpr: number
  viewport: { width: number; height: number }
  frame: number
  timestamp: number
}

interface CameraDiagnosticsSample {
  transitionId: number | null
  routeId: string | null
  phase: string
  progress: number
  activeScene: 'exterior' | 'interior'
  stage: StableStage
  reducedMotion: boolean
  position: readonly [number, number, number]
  target: readonly [number, number, number]
  fovDeg: number
  timestamp: number
}

interface BrowserErrors {
  console: string[]
  page: string[]
}

const errorsByPage = new WeakMap<Page, BrowserErrors>()

async function startCameraSampling(page: Page) {
  await page.evaluate(() => {
    const diagnosticsWindow = window as Window & {
      __VMC_CAMERA_DIAGNOSTICS__?: CameraDiagnosticsSample
      __VMC_E2E_CAMERA_SAMPLES__?: CameraDiagnosticsSample[]
      __VMC_E2E_CAMERA_LAST_TIMESTAMP__?: number
      __VMC_E2E_CAMERA_HANDLER__?: EventListener
    }

    if (diagnosticsWindow.__VMC_E2E_CAMERA_HANDLER__) {
      window.removeEventListener(
        'vmc-camera-diagnostics',
        diagnosticsWindow.__VMC_E2E_CAMERA_HANDLER__,
      )
    }

    diagnosticsWindow.__VMC_E2E_CAMERA_SAMPLES__ = []
    diagnosticsWindow.__VMC_E2E_CAMERA_LAST_TIMESTAMP__ = -1

    const capture = (current: CameraDiagnosticsSample | undefined) => {
      if (!current || current.timestamp === diagnosticsWindow.__VMC_E2E_CAMERA_LAST_TIMESTAMP__) {
        return
      }

      diagnosticsWindow.__VMC_E2E_CAMERA_LAST_TIMESTAMP__ = current.timestamp
      diagnosticsWindow.__VMC_E2E_CAMERA_SAMPLES__?.push({
        ...current,
        position: [current.position[0], current.position[1], current.position[2]],
        target: [current.target[0], current.target[1], current.target[2]],
      })
    }

    capture(diagnosticsWindow.__VMC_CAMERA_DIAGNOSTICS__)
    const handler: EventListener = (event) => {
      capture((event as CustomEvent<CameraDiagnosticsSample>).detail)
    }
    diagnosticsWindow.__VMC_E2E_CAMERA_HANDLER__ = handler
    window.addEventListener('vmc-camera-diagnostics', handler)
  })
}

async function stopCameraSampling(page: Page) {
  return page.evaluate(() => {
    const diagnosticsWindow = window as Window & {
      __VMC_CAMERA_DIAGNOSTICS__?: CameraDiagnosticsSample
      __VMC_E2E_CAMERA_SAMPLES__?: CameraDiagnosticsSample[]
      __VMC_E2E_CAMERA_LAST_TIMESTAMP__?: number
      __VMC_E2E_CAMERA_HANDLER__?: EventListener
    }

    if (diagnosticsWindow.__VMC_E2E_CAMERA_HANDLER__) {
      window.removeEventListener(
        'vmc-camera-diagnostics',
        diagnosticsWindow.__VMC_E2E_CAMERA_HANDLER__,
      )
      delete diagnosticsWindow.__VMC_E2E_CAMERA_HANDLER__
    }

    const current = diagnosticsWindow.__VMC_CAMERA_DIAGNOSTICS__
    if (current && current.timestamp !== diagnosticsWindow.__VMC_E2E_CAMERA_LAST_TIMESTAMP__) {
      diagnosticsWindow.__VMC_E2E_CAMERA_SAMPLES__?.push({
        ...current,
        position: [current.position[0], current.position[1], current.position[2]],
        target: [current.target[0], current.target[1], current.target[2]],
      })
    }

    return diagnosticsWindow.__VMC_E2E_CAMERA_SAMPLES__ ?? []
  })
}

async function readMetrics(page: Page, stage: StableStage) {
  await expect
    .poll(
      () =>
        page.evaluate((expectedStage) => {
          const metrics = (
            window as Window & {
              __VMC_SCENE_METRICS__?: SceneMetrics
            }
          ).__VMC_SCENE_METRICS__

          if (!metrics || metrics.stage !== expectedStage) return null

          const values = [
            metrics.calls,
            metrics.triangles,
            metrics.lines,
            metrics.points,
            metrics.geometries,
            metrics.textures,
            metrics.programs,
            metrics.dpr,
            metrics.viewport.width,
            metrics.viewport.height,
            metrics.frame,
            metrics.timestamp,
          ]

          return values.every((value) => Number.isFinite(value)) && metrics.frame > 0
            ? expectedStage
            : null
        }, stage),
      { message: `métricas WebGL observables para ${stage}`, timeout: 15_000 },
    )
    .toBe(stage)

  const metrics = await page.evaluate(
    () =>
      (
        window as Window & {
          __VMC_SCENE_METRICS__?: SceneMetrics
        }
      ).__VMC_SCENE_METRICS__,
  )

  expect(metrics, `métricas disponibles para ${stage}`).toBeDefined()
  expect(metrics?.stage).toBe(stage)
  expect(metrics?.calls).toBeLessThan(200)
  expect(metrics?.triangles).toBeLessThan(250_000)
  return metrics as SceneMetrics
}

async function waitForUnifiedScene(page: Page) {
  const canvas = page.locator('canvas[data-scene-composition="unified-world"]')
  await expect(canvas).toBeVisible({ timeout: 30_000 })
  await expect(canvas).toHaveAttribute('data-interior-renderer', 'shared')
  await expect(page.locator('.scene-loading')).toHaveCount(0, { timeout: 30_000 })
  await page.evaluate(() => {
    delete (
      window as Window & {
        __VMC_E2E_SCENE_READY_SINCE__?: number
      }
    ).__VMC_E2E_SCENE_READY_SINCE__
  })
  await page.waitForFunction(
    () => {
      const diagnosticsWindow = window as Window & {
        __VMC_E2E_SCENE_READY_SINCE__?: number
      }
      const ready =
        document.querySelector('.scene-loading') === null &&
        document.querySelector('canvas[data-scene-composition="unified-world"]') !== null

      if (!ready) {
        delete diagnosticsWindow.__VMC_E2E_SCENE_READY_SINCE__
        return false
      }

      diagnosticsWindow.__VMC_E2E_SCENE_READY_SINCE__ ??= performance.now()
      return performance.now() - diagnosticsWindow.__VMC_E2E_SCENE_READY_SINCE__ >= 250
    },
    undefined,
    { timeout: 30_000 },
  )
  return canvas
}

async function selectQualityAndWait(page: Page, quality: 'performance' | 'balanced' | 'cinematic') {
  const selector = page.getByLabel('Calidad gráfica')
  await selector.selectOption(quality, { force: true })
  await expect(selector).toHaveValue(quality)
  await waitForUnifiedScene(page)
  return selector
}

async function readStableCameraPose(page: Page, expectedStage: StableStage) {
  await expect
    .poll(
      () =>
        page.evaluate(
          () =>
            (
              window as Window & {
                __VMC_CAMERA_DIAGNOSTICS__?: CameraDiagnosticsSample
              }
            ).__VMC_CAMERA_DIAGNOSTICS__?.stage ?? null,
        ),
      { message: 'pose estable publicada por la cámara', timeout: 15_000 },
    )
    .toBe(expectedStage)

  return page.evaluate(() => {
    const sample = (
      window as Window & {
        __VMC_CAMERA_DIAGNOSTICS__?: CameraDiagnosticsSample
      }
    ).__VMC_CAMERA_DIAGNOSTICS__
    if (!sample) return null
    return {
      position: [...sample.position],
      target: [...sample.target],
      fovDeg: sample.fovDeg,
      stage: sample.stage,
      activeScene: sample.activeScene,
    }
  })
}

test.describe('VMC Spatial experience', () => {
  // The real-motion case owns a WebGL canvas for the whole cinematic route. Running
  // the suite serially avoids GPU contention with the diagnostics measurements.
  test.describe.configure({ mode: 'serial' })

  test.beforeEach(async ({ page }) => {
    const errors: BrowserErrors = { console: [], page: [] }
    errorsByPage.set(page, errors)

    page.on('console', (message) => {
      if (message.type() === 'error') errors.console.push(message.text())
    })
    page.on('pageerror', (error) => errors.page.push(error.message))
  })

  test.afterEach(async ({ page }) => {
    const errors = errorsByPage.get(page)
    expect(errors?.console ?? [], `console.error: ${errors?.console.join('\n') ?? ''}`).toEqual([])
    expect(errors?.page ?? [], `pageerror: ${errors?.page.join('\n') ?? ''}`).toEqual([])
  })

  test('opens on the conceptual exterior experience with its demo classification', async ({
    page,
  }) => {
    await page.goto('/')

    await expect(page.getByLabel('VMC Spatial Studio')).toBeVisible()
    await expect(page.getByTestId('scene-stage')).toContainText('Exterior · Puerto Madero')
    await expect(page.getByLabel('Clasificación de la escena')).toContainText(
      'DEMO · NO VERIFICADO',
    )
    await expect(page.locator('.scene-disclaimer')).toContainText('Datos no validados')
    await waitForUnifiedScene(page)
  })

  test('keeps one continuous camera pose from the exterior into the interior', async ({ page }) => {
    // Software WebGL can render well below real time in CI. The camera director
    // deliberately caps frame deltas at 100 ms to preserve every visible section.
    test.setTimeout(220_000)

    await page.setViewportSize({ width: 800, height: 600 })
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto('/?diagnostics=1')
    await waitForUnifiedScene(page)

    await selectQualityAndWait(page, 'performance')
    await expect
      .poll(() =>
        page.evaluate(
          () =>
            (
              window as Window & {
                __VMC_SCENE_METRICS__?: SceneMetrics
              }
            ).__VMC_SCENE_METRICS__?.quality,
        ),
      )
      .toBe('performance')

    const stage = page.getByTestId('scene-stage')
    const transition = page.getByLabel('Estado del recorrido cinematográfico')
    const removedHandoff = page.getByTestId('cinematic-handoff')

    await page.getByRole('button', { name: /Ir al piso 16/ }).click({ force: true })
    await expect(stage).toContainText('Fachada · Piso 16')
    await expect(transition).toHaveCount(0)

    await page.emulateMedia({ reducedMotion: 'no-preference' })
    await expect
      .poll(() => page.evaluate(() => matchMedia('(prefers-reduced-motion: reduce)').matches))
      .toBe(false)
    await expect
      .poll(() =>
        page.evaluate(
          () =>
            (
              window as Window & {
                __VMC_CAMERA_DIAGNOSTICS__?: CameraDiagnosticsSample
              }
            ).__VMC_CAMERA_DIAGNOSTICS__?.reducedMotion,
        ),
      )
      .toBe(false)

    await startCameraSampling(page)
    await page.getByRole('button', { name: /Entrar a la sala/ }).click({ force: true })

    await expect(transition).toBeVisible()
    await expect(transition).toHaveAttribute('data-transition-style', 'continuous')
    await expect(transition.getByRole('progressbar')).toBeVisible()
    await expect(stage).toContainText('Fachada · Piso 16')
    await expect(removedHandoff).toHaveCount(0)

    await expect
      .poll(
        () =>
          page.evaluate(
            () =>
              (
                window as Window & {
                  __VMC_CAMERA_DIAGNOSTICS__?: CameraDiagnosticsSample
                }
              ).__VMC_CAMERA_DIAGNOSTICS__?.activeScene,
          ),
        {
          message: 'activeScene cambia a interior durante el plano secuencia',
          timeout: 90_000,
        },
      )
      .toBe('interior')

    const samples = await stopCameraSampling(page)
    const entrySamples = samples.filter(
      (sample) => sample.transitionId !== null && sample.routeId?.includes('floor16-interior'),
    )
    const firstInteriorIndex = entrySamples.findIndex((sample) => sample.activeScene === 'interior')
    const beforeHandoff = entrySamples
      .slice(0, firstInteriorIndex)
      .reverse()
      .find((sample) => sample.activeScene === 'exterior')
    const afterHandoff = entrySamples[firstInteriorIndex]

    expect(entrySamples.length, 'muestras diagnósticas durante el ingreso').toBeGreaterThan(2)
    expect(firstInteriorIndex, 'muestra interior posterior al handoff de estado').toBeGreaterThan(0)

    if (!beforeHandoff || !afterHandoff) {
      throw new Error('No se pudo aislar el par de cámara alrededor del cambio de activeScene')
    }

    const handoffDistance = Math.hypot(
      afterHandoff.position[0] - beforeHandoff.position[0],
      afterHandoff.position[1] - beforeHandoff.position[1],
      afterHandoff.position[2] - beforeHandoff.position[2],
    )

    // Opt-in diagnostics publish every rendered frame. The route caps frame
    // deltas at 100 ms, so 0.75 m leaves sampling tolerance while still
    // rejecting the former scene-to-scene camera teleport.
    expect(
      handoffDistance,
      `salto de cámara alrededor del handoff: ${handoffDistance.toFixed(3)} m`,
    ).toBeLessThan(0.75)

    // The continuity assertion is complete at the real handoff. Finish the
    // post-handoff route with the accessibility path so SwiftShader does not
    // need to rasterize every remaining frame just to verify the stable UI.
    await page.keyboard.press('Escape')
    await expect(transition).toHaveCount(0)
    await expect(stage).toContainText('Fachada · Piso 16')

    await page.emulateMedia({ reducedMotion: 'reduce' })
    await expect
      .poll(() =>
        page.evaluate(
          () =>
            (
              window as Window & {
                __VMC_CAMERA_DIAGNOSTICS__?: CameraDiagnosticsSample
              }
            ).__VMC_CAMERA_DIAGNOSTICS__?.reducedMotion,
        ),
      )
      .toBe(true)

    await page.getByRole('button', { name: /Entrar a la sala/ }).click({ force: true })
    await expect(stage).toContainText('Sala demostrativa · Piso 16')
    await expect(transition).toHaveCount(0)
    await expect(page.getByRole('button', { name: 'Techo' })).toBeVisible()
    await expect(removedHandoff).toHaveCount(0)
  })

  test('honors reduced motion and Escape cancels without a late floor callback', async ({
    page,
  }) => {
    test.setTimeout(160_000)

    await page.goto('/')
    await waitForUnifiedScene(page)
    await selectQualityAndWait(page, 'performance')

    const stage = page.getByTestId('scene-stage')
    const transition = page.getByLabel('Estado del recorrido cinematográfico')
    const progress = transition.getByRole('progressbar')
    const flightStartedAt = await page.evaluate(() => performance.now())

    await page.getByRole('button', { name: /Ir al piso 16/ }).click({ force: true })
    await expect(transition).toBeVisible()
    await expect
      .poll(async () => Number(await progress.getAttribute('value')), {
        message: 'el vuelo comenzó antes de cancelarlo',
      })
      .toBeGreaterThan(0)

    await page.keyboard.press('Escape')
    await expect(transition).toHaveCount(0)
    await expect(stage).toContainText('Exterior · Puerto Madero')

    // Read the DOM after the original route would have completed. A stale camera
    // callback used to move the store to floor16 after cancellation.
    await expect
      .poll(
        async () => {
          const now = await page.evaluate(() => performance.now())
          return now - flightStartedAt >= 8_000 ? await stage.textContent() : null
        },
        {
          message: 'el exterior permanece estable tras cancelar',
          timeout: 12_000,
          intervals: [250],
        },
      )
      .toContain('Exterior · Puerto Madero')
    await expect(transition).toHaveCount(0)

    await page.emulateMedia({ reducedMotion: 'reduce' })
    await expect
      .poll(() => page.evaluate(() => matchMedia('(prefers-reduced-motion: reduce)').matches))
      .toBe(true)

    await page.getByRole('button', { name: /Ir al piso 16/ }).click({ force: true })
    await expect(stage).toContainText('Fachada · Piso 16')
    await expect(transition).toHaveCount(0)

    await page.getByRole('button', { name: /Entrar a la sala/ }).click({ force: true })
    await expect(stage).toContainText('Sala demostrativa · Piso 16')
    await expect(transition).toHaveCount(0)
    await expect(page.getByRole('button', { name: 'Techo' })).toBeVisible()
  })

  test('opening the plan cancels a route and the forced WebGL fallback remains editable', async ({
    page,
  }) => {
    test.setTimeout(60_000)

    await page.goto('/')
    await waitForUnifiedScene(page)

    const transition = page.getByLabel('Estado del recorrido cinematográfico')
    await page.getByRole('button', { name: /Ir al piso 16/ }).click({ force: true })
    await expect(transition).toBeVisible()

    await page.getByRole('button', { name: 'Plano' }).click({ force: true })

    await expect(transition).toHaveCount(0)
    await expect(page.locator('svg.plan-svg')).toBeVisible()
    await expect(page.getByRole('button', { name: 'Plano' })).toHaveClass(/active/)

    await page.goto('/?fallback=1')

    const fallback = page.getByRole('alert')
    await expect(fallback).toContainText('Tu dispositivo no pudo iniciar la escena 3D')
    await expect(page.locator('canvas')).toHaveCount(0)

    await page.getByRole('button', { name: 'Abrir plano 2D' }).click({ force: true })

    await expect(fallback).toHaveCount(0)
    await expect(page.locator('svg.plan-svg')).toBeVisible()
    await expect(page.getByRole('button', { name: 'Plano' })).toHaveClass(/active/)
  })

  test('exports a real non-empty PNG without retaining the live framebuffer', async ({ page }) => {
    test.setTimeout(60_000)

    await page.setViewportSize({ width: 800, height: 600 })
    await page.goto('/')
    const canvas = await waitForUnifiedScene(page)
    await selectQualityAndWait(page, 'balanced')
    await page.getByRole('button', { name: 'Controles' }).click({ force: true })

    const downloadPromise = page.waitForEvent('download')
    await page.getByRole('button', { name: 'Capturar escena' }).click({ force: true })
    const download = await downloadPromise
    const stream = await download.createReadStream()
    const chunks: Uint8Array[] = []
    for await (const chunk of stream) chunks.push(new Uint8Array(chunk))
    const byteLength = chunks.reduce((total, chunk) => total + chunk.byteLength, 0)
    const png = new Uint8Array(byteLength)
    let offset = 0
    chunks.forEach((chunk) => {
      png.set(chunk, offset)
      offset += chunk.byteLength
    })
    const pngData = new DataView(png.buffer, png.byteOffset, png.byteLength)

    expect(download.suggestedFilename()).toMatch(/^vmc-spatial-.*\.png$/)
    expect([...png.subarray(0, 8)]).toEqual([137, 80, 78, 71, 13, 10, 26, 10])
    expect(pngData.getUint32(16)).toBe(
      await canvas.evaluate((element) => (element as HTMLCanvasElement).width),
    )
    expect(pngData.getUint32(20)).toBe(
      await canvas.evaluate((element) => (element as HTMLCanvasElement).height),
    )
    expect(png.byteLength).toBeGreaterThan(10_000)
  })

  test('keeps the exterior-to-interior controls usable on a mobile viewport', async ({ page }) => {
    test.setTimeout(120_000)

    await page.setViewportSize({ width: 390, height: 844 })
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto('/')
    const canvas = await waitForUnifiedScene(page)
    await selectQualityAndWait(page, 'performance')
    await canvas.evaluate((element) => {
      element.dataset.e2eRendererIdentity = 'mobile-presentation-editor-shared'
    })

    const stage = page.getByTestId('scene-stage')
    const floor16Button = page.getByRole('button', { name: /Ir al piso 16/ })

    await expect(page.locator('canvas')).toBeVisible()
    await expect(floor16Button).toBeVisible()
    await floor16Button.click({ force: true })
    await expect(stage).toContainText('Fachada · Piso 16')
    await page.getByRole('button', { name: 'Volver a la torre completa' }).click({ force: true })
    await expect(stage).toContainText('Exterior · Puerto Madero')

    const enterButton = page.getByRole('button', { name: /Entrar a la sala/ })
    await expect(enterButton).toBeVisible()
    await enterButton.click({ force: true })

    await expect(stage).toContainText('Sala demostrativa · Piso 16')
    await page.getByRole('button', { name: 'Volver a la torre completa' }).click({ force: true })
    await expect(stage).toContainText('Exterior · Puerto Madero')
    await page.getByRole('button', { name: 'Editar 3D' }).click({ force: true })
    await expect(page.locator('header[data-shell="editor"]')).toHaveAttribute(
      'data-stage',
      'exterior',
    )
    await expect(page.locator('canvas')).toHaveCount(1)
    await expect(canvas).toHaveAttribute(
      'data-e2e-renderer-identity',
      'mobile-presentation-editor-shared',
    )
    await expect(page.getByRole('button', { name: 'Techo' })).toBeVisible()
    await expect(page.getByTestId('cinematic-handoff')).toHaveCount(0)
  })

  test('keeps the same unified render and framing in Editor 3D and returns explicitly to Torre', async ({
    page,
  }) => {
    test.setTimeout(180_000)

    await page.setViewportSize({ width: 1280, height: 720 })
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto('/?diagnostics=1')
    const canvas = await waitForUnifiedScene(page)
    await selectQualityAndWait(page, 'performance')
    const stage = page.getByTestId('scene-stage')

    await canvas.evaluate((element) => {
      element.dataset.e2eRendererIdentity = 'presentation-editor-shared'
    })

    const exteriorPose = await readStableCameraPose(page, 'exterior')
    await page.getByRole('button', { name: 'Editar 3D' }).click({ force: true })

    await expect(page.locator('header[data-shell="editor"]')).toHaveAttribute(
      'data-stage',
      'exterior',
    )
    await expect(stage).toContainText('Exterior · Puerto Madero')
    await expect(page.locator('canvas')).toHaveCount(1)
    await expect(canvas).toHaveAttribute('data-e2e-renderer-identity', 'presentation-editor-shared')
    expect(await readStableCameraPose(page, 'exterior')).toEqual(exteriorPose)

    await page.getByRole('button', { name: 'Presentación' }).click({ force: true })
    await expect(page.locator('.presentation-shell')).toBeVisible()
    await page.getByRole('button', { name: 'Ir al piso 16' }).click({ force: true })
    await expect(stage).toContainText('Fachada · Piso 16')

    await page.getByRole('button', { name: 'Editar 3D' }).click({ force: true })
    await expect(page.locator('header[data-shell="editor"]')).toHaveAttribute(
      'data-stage',
      'floor16',
    )
    await expect(stage).toContainText('Fachada · Piso 16')
    await expect(canvas).toHaveAttribute('data-e2e-renderer-identity', 'presentation-editor-shared')

    await page.getByRole('button', { name: 'Volver a la torre completa' }).click({ force: true })
    await expect(stage).toContainText('Exterior · Puerto Madero')

    await page.getByRole('button', { name: 'Presentación' }).click({ force: true })
    await expect(page.locator('.presentation-shell')).toBeVisible()
    await page.getByRole('button', { name: 'Entrar a la sala' }).click({ force: true })
    await expect(stage).toContainText('Sala demostrativa · Piso 16')

    await page.getByRole('button', { name: 'Editar 3D' }).click({ force: true })
    await expect(page.locator('header[data-shell="editor"]')).toHaveAttribute(
      'data-stage',
      'interior',
    )
    await expect(stage).toContainText('Sala demostrativa · Piso 16')
    await expect(canvas).toHaveAttribute('data-e2e-renderer-identity', 'presentation-editor-shared')

    await page.getByRole('button', { name: 'Volver a la torre completa' }).click({ force: true })
    await expect(stage).toContainText('Exterior · Puerto Madero')
    await expect(page.locator('canvas')).toHaveCount(1)
    await expect(canvas).toHaveAttribute('data-scene-composition', 'unified-world')
    await expect(canvas).toHaveAttribute('data-interior-renderer', 'shared')
  })

  test('keeps one world while walking and returning from the room to the tower', async ({
    page,
  }) => {
    test.setTimeout(190_000)

    await page.setViewportSize({ width: 800, height: 600 })
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto('/?diagnostics=1')

    const canvas = await waitForUnifiedScene(page)
    // This scenario exercises interaction/state continuity, not visual quality.
    // Keep SwiftShader work bounded so the complete round trip does not consume
    // the test timeout before the final editor assertions.
    await selectQualityAndWait(page, 'performance')
    await expect(page.getByLabel('Calidad gráfica')).toHaveValue('performance')

    await page.getByRole('button', { name: /Entrar a la sala/ }).click({ force: true })
    await expect(page.getByTestId('scene-stage')).toContainText('Sala demostrativa · Piso 16')

    // Regression: Drei's blending occlusion used to rewrite the canvas to
    // z-index 50 / pointer-events none after this exact round trip, hiding all UI.
    await page.getByRole('button', { name: /Ir al piso 16/ }).click({ force: true })
    await expect(page.getByTestId('scene-stage')).toContainText('Fachada · Piso 16')
    await page.getByRole('button', { name: /Entrar a la sala/ }).click({ force: true })
    await expect(page.getByTestId('scene-stage')).toContainText('Sala demostrativa · Piso 16')
    await expect(page.getByLabel('VMC Spatial Studio')).toBeVisible()
    const canvasStacking = await canvas.evaluate((element) => ({
      pointerEvents: getComputedStyle(element).pointerEvents,
      zIndex: getComputedStyle(element).zIndex,
    }))
    expect(canvasStacking.pointerEvents).not.toBe('none')
    expect(canvasStacking.zIndex).not.toBe('50')

    const before = await page.evaluate(
      () =>
        (
          window as Window & {
            __VMC_CAMERA_DIAGNOSTICS__?: CameraDiagnosticsSample
          }
        ).__VMC_CAMERA_DIAGNOSTICS__?.position,
    )
    expect(before).toBeDefined()

    const box = await canvas.boundingBox()
    expect(box).not.toBeNull()
    if (!box || !before) return
    await page.mouse.dblclick(box.x + box.width * 0.72, box.y + box.height * 0.72)

    await expect
      .poll(
        () =>
          page.evaluate((origin) => {
            const current = (
              window as Window & {
                __VMC_CAMERA_DIAGNOSTICS__?: CameraDiagnosticsSample
              }
            ).__VMC_CAMERA_DIAGNOSTICS__?.position
            if (!current) return 0
            return Math.hypot(
              current[0] - origin[0],
              current[1] - origin[1],
              current[2] - origin[2],
            )
          }, before),
        { message: 'el doble clic desplaza la cámara en escala humana' },
      )
      .toBeGreaterThan(0.4)

    await page.getByRole('button', { name: 'Volver a la torre completa' }).click({ force: true })
    await expect(page.getByTestId('scene-stage')).toContainText('Exterior · Puerto Madero')
    await expect(canvas).toHaveCount(1)
    await expect(canvas).toHaveAttribute('data-scene-composition', 'unified-world')

    const exteriorStablePosition = [-299, -42, 20] as const
    await expect
      .poll(
        () =>
          page.evaluate((expected) => {
            const current = (
              window as Window & {
                __VMC_CAMERA_DIAGNOSTICS__?: CameraDiagnosticsSample
              }
            ).__VMC_CAMERA_DIAGNOSTICS__?.position
            if (!current) return Number.POSITIVE_INFINITY
            return Math.hypot(
              current[0] - expected[0],
              current[1] - expected[1],
              current[2] - expected[2],
            )
          }, exteriorStablePosition),
        { message: 'volver a la torre restaura la pose exterior estable' },
      )
      .toBeLessThan(0.05)

    const returnedPosition = await page.evaluate(
      () =>
        (
          window as Window & {
            __VMC_CAMERA_DIAGNOSTICS__?: CameraDiagnosticsSample
          }
        ).__VMC_CAMERA_DIAGNOSTICS__?.position,
    )
    expect(returnedPosition).toBeDefined()
    expect(returnedPosition?.[0]).toBeCloseTo(exteriorStablePosition[0], 1)
    expect(returnedPosition?.[1]).toBeCloseTo(exteriorStablePosition[1], 1)
    expect(returnedPosition?.[2]).toBeCloseTo(exteriorStablePosition[2], 1)

    const sectionButton = page.getByRole('button', { name: 'Sección off' })
    await expect(canvas).toHaveAttribute('data-section-mode', 'none')
    await sectionButton.click({ force: true })
    await expect(canvas).toHaveAttribute('data-section-mode', 'horizontal')
    await page.getByRole('button', { name: 'Sección H' }).click({ force: true })
    await expect(canvas).toHaveAttribute('data-section-mode', 'vertical')
    await page.getByRole('button', { name: 'Sección V' }).click({ force: true })
    await expect(canvas).toHaveAttribute('data-section-mode', 'none')

    await page.getByRole('button', { name: 'Controles' }).click({ force: true })
    await page.getByRole('button', { name: 'Cenital' }).click({ force: true })
    await expect
      .poll(() =>
        page.evaluate(
          () =>
            (
              window as Window & {
                __VMC_CAMERA_DIAGNOSTICS__?: CameraDiagnosticsSample
              }
            ).__VMC_CAMERA_DIAGNOSTICS__?.position[1],
        ),
      )
      .toBeCloseTo(105, 1)

    // The active destination doubles as a reframe action after free navigation.
    await page.getByRole('button', { name: 'Volver a la torre completa' }).click({ force: true })
    await expect
      .poll(() =>
        page.evaluate(
          () =>
            (
              window as Window & {
                __VMC_CAMERA_DIAGNOSTICS__?: CameraDiagnosticsSample
              }
            ).__VMC_CAMERA_DIAGNOSTICS__?.position[1],
        ),
      )
      .toBeCloseTo(exteriorStablePosition[1], 1)

    // The inspector intentionally collapses at the compact breakpoint. Restore
    // the desktop viewport before validating the editor's object list/details.
    await page.setViewportSize({ width: 1280, height: 720 })
    await page.getByRole('button', { name: 'Editar 3D' }).click({ force: true })
    await expect(page.locator('.editing-hud')).toBeVisible()
    await expect(canvas).toHaveAttribute('data-interior-renderer', 'shared')
    await expect(page.getByRole('button', { name: 'Pared de monitores' })).toHaveCount(0)
    await page.locator('.zitem').filter({ hasText: 'Pared Frente-Norte' }).click({ force: true })
    await expect(page.locator('aside.side--right')).toContainText('Estructura fija del núcleo')
    await expect(page.locator('aside.side--right')).toContainText('12537 mm')
    await expect(page.locator('.edittoolbar')).toHaveCount(0)
  })

  test('measures every stable scene under budget and persists the night preference', async ({
    page,
  }, testInfo) => {
    test.setTimeout(160_000)

    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto('/?diagnostics=1')
    await waitForUnifiedScene(page)

    const disclaimer = page.getByLabel('Clasificación de la escena')
    await expect(disclaimer).toContainText('DEMO · NO VERIFICADO')

    const metrics: Record<StableStage, SceneMetrics> = {
      exterior: await readMetrics(page, 'exterior'),
      floor16: {} as SceneMetrics,
      interior: {} as SceneMetrics,
    }

    const dayNight = page.getByRole('button', { name: 'Alternar día y noche' })
    await expect(dayNight).toHaveText('Día')
    await dayNight.click({ force: true })
    await expect(dayNight).toHaveText('Noche')

    await page.reload()
    await waitForUnifiedScene(page)
    await expect(dayNight).toHaveText('Noche')

    await page.getByRole('button', { name: /Ir al piso 16/ }).click({ force: true })
    await expect(page.getByTestId('scene-stage')).toContainText('Fachada · Piso 16')
    metrics.floor16 = await readMetrics(page, 'floor16')

    await page.getByRole('button', { name: /Entrar a la sala/ }).click({ force: true })
    await expect(page.getByTestId('scene-stage')).toContainText('Sala demostrativa · Piso 16')
    metrics.interior = await readMetrics(page, 'interior')

    await testInfo.attach('phase-3-scene-metrics', {
      body: JSON.stringify(metrics, null, 2),
      contentType: 'application/json',
    })
  })

  test('round-trips the editable document through the real JSON controls and refresh', async ({
    page,
  }) => {
    test.setTimeout(90_000)

    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto('/')
    await waitForUnifiedScene(page)
    await page.getByRole('button', { name: 'Editar 3D' }).click({ force: true })

    await page.getByText('Archivo', { exact: true }).click({ force: true })
    const downloadPromise = page.waitForEvent('download')
    await page.getByRole('button', { name: 'Exportar JSON' }).click({ force: true })
    const download = await downloadPromise
    const stream = await download.createReadStream()
    const chunks: Uint8Array[] = []
    for await (const chunk of stream) chunks.push(new Uint8Array(chunk))
    const exportedBytes = new Uint8Array(
      chunks.reduce((total, chunk) => total + chunk.byteLength, 0),
    )
    let offset = 0
    chunks.forEach((chunk) => {
      exportedBytes.set(chunk, offset)
      offset += chunk.byteLength
    })
    const exportedText = new TextDecoder().decode(exportedBytes)
    const exported = JSON.parse(exportedText) as { schema?: string }

    expect(download.suggestedFilename()).toMatch(/^vmc-piso16-\d+\.json$/)
    expect(exported.schema).toBe('vmc-spatial/6')

    await page.locator('input[type="file"]').setInputFiles({
      name: 'vmc-piso16-round-trip.json',
      mimeType: 'application/json',
      buffer: Buffer.from(exportedText),
    })
    await expect(page.locator('.toast')).toHaveText('Configuración importada')

    await expect
      .poll(() =>
        page.evaluate(() => {
          const persisted = localStorage.getItem('vmc-spatial:doc:v15')
          return persisted ? (JSON.parse(persisted) as { schema?: string }).schema : null
        }),
      )
      .toBe('vmc-spatial/6')

    await page.reload()
    await waitForUnifiedScene(page)
    await page.getByRole('button', { name: 'Editar 3D' }).click({ force: true })
    await expect(page.locator('header[data-shell="editor"]')).toBeVisible()
    await expect(page.locator('canvas[data-scene-composition="unified-world"]')).toHaveCount(1)
  })

  test('completes five round trips without material renderer or retained heap growth', async ({
    page,
  }, testInfo) => {
    test.setTimeout(360_000)

    await page.setViewportSize({ width: 800, height: 600 })
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto('/?diagnostics=1')
    await waitForUnifiedScene(page)
    await selectQualityAndWait(page, 'performance')

    const cdp = await page.context().newCDPSession(page)
    const samples: Array<{
      cycle: number
      renderer: Pick<SceneMetrics, 'calls' | 'triangles' | 'geometries' | 'textures' | 'programs'>
      jsHeapUsedBytes: number
      jsHeapTotalBytes: number
    }> = []

    for (let cycle = 1; cycle <= 5; cycle += 1) {
      await page.getByRole('button', { name: /Ir al piso 16/ }).click({ force: true })
      await expect(page.getByTestId('scene-stage')).toContainText('Fachada · Piso 16')
      await readMetrics(page, 'floor16')

      await page.getByRole('button', { name: /Entrar a la sala/ }).click({ force: true })
      await expect(page.getByTestId('scene-stage')).toContainText('Sala demostrativa · Piso 16')
      await readMetrics(page, 'interior')

      await page.getByRole('button', { name: /Ir al piso 16/ }).click({ force: true })
      await expect(page.getByTestId('scene-stage')).toContainText('Fachada · Piso 16')

      await page.getByRole('button', { name: 'Volver a la torre completa' }).click({ force: true })
      await expect(page.getByTestId('scene-stage')).toContainText('Exterior · Puerto Madero')
      const renderer = await readMetrics(page, 'exterior')

      // Force a collection between like-for-like stable exterior samples. This
      // makes retained heap growth observable without confusing normal GC timing
      // with a leak. Renderer resource counts remain the primary WebGL signal.
      await cdp.send('HeapProfiler.collectGarbage')
      const heap = await cdp.send('Runtime.getHeapUsage')
      samples.push({
        cycle,
        renderer: {
          calls: renderer.calls,
          triangles: renderer.triangles,
          geometries: renderer.geometries,
          textures: renderer.textures,
          programs: renderer.programs,
        },
        jsHeapUsedBytes: heap.usedSize,
        jsHeapTotalBytes: heap.totalSize,
      })
    }

    const postWarmup = samples.slice(1)
    const retainedHeapStepThresholdBytes = 256 * 1024
    const retainedHeapAllowanceBytes = 4 * 1024 * 1024
    await testInfo.attach('five-round-trip-memory', {
      body: JSON.stringify(
        {
          rendererResourcePolicy: 'exactly stable after first loading cycle',
          retainedHeapStepThresholdBytes,
          retainedHeapAllowanceBytes,
          samples,
        },
        null,
        2,
      ),
      contentType: 'application/json',
    })

    for (const key of ['geometries', 'textures', 'programs'] as const) {
      const values = postWarmup.map((sample) => sample.renderer[key])
      expect(
        Math.max(...values) - Math.min(...values),
        `${key} WebGL no crece después del primer recorrido de carga`,
      ).toBe(0)
    }

    const retainedHeap = postWarmup.map((sample) => sample.jsHeapUsedBytes)
    const retainedHeapDeltas = retainedHeap
      .slice(1)
      .map((value, index) => value - retainedHeap[index]!)
    // Chromium, React and the Playwright injected world retain small bounded
    // caches while warming up. A leak must therefore show material growth on
    // every post-warm-up leg, not sub-megabyte GC/caching noise alone.
    const materiallyIncreasing = retainedHeapDeltas.every(
      (delta) => delta > retainedHeapStepThresholdBytes,
    )
    expect(
      materiallyIncreasing,
      `crecimiento material por recorrido: ${retainedHeapDeltas.join(', ')}`,
    ).toBe(false)

    const heapGrowthAfterWarmup = retainedHeap.at(-1)! - retainedHeap[0]!
    expect(
      heapGrowthAfterWarmup,
      `crecimiento retenido tras warm-up: ${heapGrowthAfterWarmup} bytes`,
    ).toBeLessThan(retainedHeapAllowanceBytes)
  })
})
