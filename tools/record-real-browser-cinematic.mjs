import { mkdir } from 'node:fs/promises'
import path from 'node:path'
import process from 'node:process'
import { URL } from 'node:url'
import { chromium } from '@playwright/test'

const baseUrl = process.env.VMC_CAPTURE_URL ?? 'http://127.0.0.1:5173/'
const outputDirectory = path.resolve(process.env.VMC_CAPTURE_OUTPUT ?? 'output/playwright/final-qa')
const stamp = new Date().toISOString().replaceAll(':', '-').replaceAll('.', '-')
const outputPath = path.join(outputDirectory, `vmc-spatial-real-browser-${stamp}.webm`)
const screenshotPaths = []

await mkdir(outputDirectory, { recursive: true })

const browser = await chromium.launch({ headless: true })
const context = await browser.newContext({
  viewport: { width: 960, height: 540 },
  deviceScaleFactor: 1,
  reducedMotion: 'no-preference',
  recordVideo: {
    dir: outputDirectory,
    size: { width: 960, height: 540 },
  },
})
const page = await context.newPage()
const video = page.video()
const consoleErrors = []
const pageErrors = []
let captureError = null

page.setDefaultTimeout(90_000)
page.on('console', (message) => {
  if (message.type() === 'error') consoleErrors.push(message.text())
})
page.on('pageerror', (error) => pageErrors.push(error.message))

async function waitForStage(label, timeout = 180_000) {
  await page.waitForFunction(
    (expected) =>
      globalThis.document
        .querySelector('[data-testid="scene-stage"]')
        ?.textContent?.includes(expected),
    label,
    { timeout },
  )
}

async function hold(milliseconds) {
  await page.waitForTimeout(milliseconds)
}

async function captureStill(label) {
  const screenshotPath = path.join(outputDirectory, `vmc-spatial-${label}-${stamp}.png`)
  await page.screenshot({ path: screenshotPath })
  screenshotPaths.push(screenshotPath)
}

try {
  const captureUrl = new URL('/?diagnostics=1', baseUrl).href
  await page.goto(captureUrl, { waitUntil: 'domcontentloaded', timeout: 90_000 })
  const canvas = page.locator('canvas[data-scene-composition="unified-world"]')
  await canvas.waitFor({ state: 'visible', timeout: 45_000 })
  await page.locator('.scene-loading').waitFor({ state: 'detached', timeout: 45_000 })

  await page.getByLabel('Calidad gráfica').selectOption('performance')
  await hold(1_500)
  await captureStill('exterior-day')

  await page.getByRole('button', { name: /Ir al piso 16/ }).click({ force: true })
  await waitForStage('Fachada · Piso 16')
  await hold(1_800)
  await captureStill('floor16')

  await page.getByRole('button', { name: /Entrar a la sala/ }).click({ force: true })
  await waitForStage('Sala demostrativa · Piso 16')
  await page.waitForFunction(
    () => {
      const diagnostics = globalThis
      const chair = diagnostics.__VMC_CHAIR_I3_ASSET_DIAGNOSTICS__
      const videowall = diagnostics.__VMC_VIDEOWALL_ASSET_DIAGNOSTICS__
      return (
        (!chair || chair.loadState !== 'loading') &&
        (!videowall || videowall.loadState !== 'loading')
      )
    },
    undefined,
    { timeout: 60_000 },
  )

  await page.getByLabel('Calidad gráfica').selectOption('cinematic')
  await page.getByRole('button', { name: 'Controles' }).click({ force: true })
  await page.getByRole('button', { name: 'Enfocar isla de trabajo' }).click({ force: true })
  await hold(2_000)
  await captureStill('interior-island-day')
  await page.getByRole('button', { name: 'Enfocar videowall' }).click({ force: true })
  await hold(2_000)
  await captureStill('interior-videowall-day')

  await page.keyboard.down('w')
  await hold(700)
  await page.keyboard.up('w')
  await hold(1_000)

  await page.getByRole('button', { name: 'Alternar día y noche' }).click({ force: true })
  await hold(2_000)
  await captureStill('interior-night')

  await page.getByLabel('Calidad gráfica').selectOption('performance')
  await page.getByRole('button', { name: 'Volver a la torre completa' }).click({ force: true })
  // The return route traverses both interior and facade sections. Software
  // WebGL can render well below real time while the director intentionally
  // caps frame deltas, so this evidence runner allows the full route to finish.
  await waitForStage('Exterior · Puerto Madero', 360_000)
  await hold(1_500)
  await captureStill('exterior-return')

  await page.getByRole('button', { name: 'Editar 3D' }).click({ force: true })
  await page.locator('header[data-shell="editor"]').waitFor({ state: 'visible' })
  await hold(900)
  await captureStill('editor-3d-shared-world')
  await page.getByRole('button', { name: 'Presentación' }).click({ force: true })
  await hold(600)
} catch (error) {
  captureError = error
} finally {
  await page.close()
  if (video) await video.saveAs(outputPath)
  await context.close()
  await browser.close()
}

if (captureError) throw captureError
if (consoleErrors.length || pageErrors.length) {
  throw new Error(`Browser capture errors:\n${[...consoleErrors, ...pageErrors].join('\n')}`)
}

process.stdout.write(
  `${JSON.stringify(
    {
      classification: 'DEMO / NO VERIFICADO',
      source: new URL('/?diagnostics=1', baseUrl).href,
      viewport: [960, 540],
      format: 'WebM',
      realBrowserCanvas: true,
      outputPath,
      screenshotPaths,
      consoleErrors: 0,
    },
    null,
    2,
  )}\n`,
)
