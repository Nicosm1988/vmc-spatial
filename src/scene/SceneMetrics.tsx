import { useEffect, useRef } from 'react'
import { addAfterEffect, addEffect, useThree } from '@react-three/fiber'
import { summarizeFrameTimes } from './sceneMetricsTiming'

interface SceneMetricsProps {
  stage: string
  quality: string
}

export interface SceneMetricsSnapshot {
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
  viewport: {
    width: number
    height: number
  }
  frame: number
  timestamp: number
  frameTimeMs: number | null
  frameTimeP95Ms: number | null
  fps: number | null
  frameSamples: number
}

interface MetricsWindow extends Window {
  __VMC_SCENE_METRICS__?: SceneMetricsSnapshot
}

export default function SceneMetrics({ stage, quality }: SceneMetricsProps) {
  const gl = useThree((state) => state.gl)
  const rendererRef = useRef(gl)
  const stageRef = useRef(stage)
  const qualityRef = useRef(quality)
  const lastPublishedRef = useRef<SceneMetricsSnapshot | null>(null)
  const previousTimestampRef = useRef<number | null>(null)
  const frameTimesRef = useRef<number[]>([])
  const timingFrameCounterRef = useRef(0)
  const timingSummaryRef = useRef({ mean: null as number | null, p95: null as number | null })

  useEffect(() => {
    stageRef.current = stage
    qualityRef.current = quality
  }, [quality, stage])

  useEffect(() => {
    rendererRef.current = gl
    const renderer = rendererRef.current
    const metricsWindow = window as MetricsWindow
    const previousAutoReset = renderer.info.autoReset
    renderer.info.autoReset = false

    const removeBeforeEffect = addEffect(() => {
      renderer.info.reset()
    })

    const removeAfterEffect = addAfterEffect((timestamp) => {
      const canvas = renderer.domElement
      const previousTimestamp = previousTimestampRef.current
      previousTimestampRef.current = timestamp
      if (previousTimestamp !== null) {
        const frameTime = timestamp - previousTimestamp
        if (frameTime > 0 && frameTime < 1_000) {
          const samples = frameTimesRef.current
          samples.push(frameTime)
          if (samples.length > 120) samples.shift()
          timingFrameCounterRef.current += 1

          if (samples.length === 1 || timingFrameCounterRef.current % 15 === 0) {
            timingSummaryRef.current = summarizeFrameTimes(samples)
          }
        }
      }
      const timing = timingSummaryRef.current
      const snapshot: SceneMetricsSnapshot = {
        calls: renderer.info.render.calls,
        triangles: renderer.info.render.triangles,
        lines: renderer.info.render.lines,
        points: renderer.info.render.points,
        geometries: renderer.info.memory.geometries,
        textures: renderer.info.memory.textures,
        programs: renderer.info.programs?.length ?? 0,
        stage: stageRef.current,
        quality: qualityRef.current,
        dpr: renderer.getPixelRatio(),
        viewport: {
          width: canvas.clientWidth,
          height: canvas.clientHeight,
        },
        frame: renderer.info.render.frame,
        timestamp,
        frameTimeMs: timing.mean,
        frameTimeP95Ms: timing.p95,
        fps: timing.mean ? 1_000 / timing.mean : null,
        frameSamples: frameTimesRef.current.length,
      }

      lastPublishedRef.current = snapshot
      metricsWindow.__VMC_SCENE_METRICS__ = snapshot
    })

    return () => {
      removeBeforeEffect()
      removeAfterEffect()
      renderer.info.autoReset = previousAutoReset

      if (metricsWindow.__VMC_SCENE_METRICS__ === lastPublishedRef.current) {
        delete metricsWindow.__VMC_SCENE_METRICS__
      }
      lastPublishedRef.current = null
      previousTimestampRef.current = null
      frameTimesRef.current = []
      timingFrameCounterRef.current = 0
      timingSummaryRef.current = { mean: null, p95: null }
    }
  }, [gl])

  return null
}
