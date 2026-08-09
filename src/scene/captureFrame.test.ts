import { describe, expect, it } from 'vitest'
import { flipRgbaRows } from './captureFrame'

describe('flipRgbaRows', () => {
  it('converts WebGL bottom-up rows to canvas top-down rows', () => {
    const bottomRow = [1, 2, 3, 4, 5, 6, 7, 8]
    const topRow = [9, 10, 11, 12, 13, 14, 15, 16]

    expect([...flipRgbaRows(new Uint8Array([...bottomRow, ...topRow]), 2, 2)]).toEqual([
      ...topRow,
      ...bottomRow,
    ])
  })

  it('rejects inconsistent dimensions instead of returning a corrupt image', () => {
    expect(() => flipRgbaRows(new Uint8Array(4), 2, 2)).toThrow(RangeError)
  })
})
