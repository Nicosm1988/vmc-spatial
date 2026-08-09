import * as THREE from 'three'

export function flipRgbaRows(
  source: Uint8Array,
  width: number,
  height: number,
): Uint8ClampedArray<ArrayBuffer> {
  if (width <= 0 || height <= 0 || source.length !== width * height * 4) {
    throw new RangeError('RGBA buffer dimensions do not match its byte length')
  }

  const output = new Uint8ClampedArray(source.length)
  const rowBytes = width * 4

  for (let sourceRow = 0; sourceRow < height; sourceRow += 1) {
    const targetRow = height - sourceRow - 1
    output.set(
      source.subarray(sourceRow * rowBytes, (sourceRow + 1) * rowBytes),
      targetRow * rowBytes,
    )
  }

  return output
}

/**
 * Produces a one-off full-resolution capture without retaining the default
 * framebuffer on every frame. The live renderer is restored before returning.
 */
export function renderSceneToCanvas(
  renderer: THREE.WebGLRenderer,
  scene: THREE.Scene,
  camera: THREE.Camera,
): HTMLCanvasElement {
  const source = renderer.domElement
  const width = Math.max(1, source.width)
  const height = Math.max(1, source.height)
  const target = new THREE.WebGLRenderTarget(width, height, {
    depthBuffer: true,
    stencilBuffer: false,
  })
  target.texture.colorSpace = THREE.SRGBColorSpace

  const previousTarget = renderer.getRenderTarget()
  const previousToneMapping = renderer.toneMapping
  const previousXrEnabled = renderer.xr.enabled

  try {
    // Postprocessing owns ACES during normal balanced/cinematic frames. This
    // direct render intentionally applies the same transform exactly once.
    if (previousToneMapping === THREE.NoToneMapping) {
      renderer.toneMapping = THREE.ACESFilmicToneMapping
    }
    renderer.xr.enabled = false
    renderer.setRenderTarget(target)
    renderer.clear()
    renderer.render(scene, camera)

    const pixels = new Uint8Array(width * height * 4)
    renderer.readRenderTargetPixels(target, 0, 0, width, height, pixels)

    const canvas = document.createElement('canvas')
    canvas.width = width
    canvas.height = height
    const context = canvas.getContext('2d')
    if (!context) throw new Error('2D canvas context is unavailable')
    context.putImageData(new ImageData(flipRgbaRows(pixels, width, height), width, height), 0, 0)
    return canvas
  } finally {
    renderer.setRenderTarget(previousTarget)
    renderer.toneMapping = previousToneMapping
    renderer.xr.enabled = previousXrEnabled
    target.dispose()
  }
}
