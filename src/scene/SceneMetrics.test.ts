import { describe, expect, it } from 'vitest'
import { summarizeFrameTimes } from './sceneMetricsTiming'

describe('summarizeFrameTimes', () => {
  it('keeps an empty sample explicit', () => {
    expect(summarizeFrameTimes([])).toEqual({ mean: null, p95: null })
  })

  it('reports a stable mean and nearest-rank p95 without mutating input', () => {
    const samples = [20, 10, 16, 18, 12]

    expect(summarizeFrameTimes(samples)).toEqual({ mean: 15.2, p95: 20 })
    expect(samples).toEqual([20, 10, 16, 18, 12])
  })

  it('surfaces a long frame at the 95th percentile', () => {
    const samples = [...Array.from({ length: 19 }, () => 16), 42]

    expect(summarizeFrameTimes(samples).p95).toBe(16)
  })
})
