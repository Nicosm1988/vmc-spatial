export function summarizeFrameTimes(samples: readonly number[]) {
  if (samples.length === 0) return { mean: null, p95: null }
  const sorted = [...samples].sort((left, right) => left - right)
  const mean = samples.reduce((total, value) => total + value, 0) / samples.length
  const p95Index = Math.min(sorted.length - 1, Math.ceil(sorted.length * 0.95) - 1)
  return { mean, p95: sorted[p95Index] ?? null }
}
