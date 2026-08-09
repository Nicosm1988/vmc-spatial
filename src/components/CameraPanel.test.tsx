import { act, cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { CamApiRef } from '../scene/cameraTypes'
import { useExperienceStore } from '../state/useExperienceStore'
import CameraPanel from './CameraPanel'

function resetExperience() {
  useExperienceStore.setState(useExperienceStore.getInitialState(), true)
}

describe('CameraPanel interior focus presets', () => {
  beforeEach(() => {
    localStorage.clear()
    resetExperience()
  })

  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('only exposes verified interior poses inside the room', async () => {
    const user = userEvent.setup()
    const focus = vi.fn()
    const camApi = { current: { focus } } as CamApiRef
    render(<CameraPanel camApi={camApi} />)

    expect(screen.queryByRole('button', { name: 'Enfocar isla de trabajo' })).toBeNull()

    act(() => {
      useExperienceStore.setState({ stage: 'interior', activeScene: 'interior', transition: null })
    })

    await user.click(screen.getByRole('button', { name: 'Enfocar isla de trabajo' }))
    await user.click(screen.getByRole('button', { name: 'Enfocar videowall' }))

    expect(focus).toHaveBeenNthCalledWith(1, 'workstation')
    expect(focus).toHaveBeenNthCalledWith(2, 'videowall')
  })
})
