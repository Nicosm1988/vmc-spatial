import { useEffect, useRef } from 'react'
import { useThree, useFrame } from '@react-three/fiber'
import type { OrbitControlsHandle } from '../cameraTypes'
import { useExperienceStore } from '../../state/useExperienceStore'

interface PresentationDirectorProps {
  controlsRef: React.MutableRefObject<OrbitControlsHandle | null>
}

export default function PresentationDirector({ controlsRef }: PresentationDirectorProps) {
  const stage = useExperienceStore((state) => state.stage)
  const isTransitioning = useExperienceStore((state) => state.transition !== null)
  
  const lastInteractionTime = useRef(Date.now())
  const isInteracting = useRef(false)
  const isAutoOrbiting = useRef(false)
  
  const INACTIVITY_DELAY_MS = 2500
  const ORBIT_SPEED = 0.15 // degrees per frame approximately

  useEffect(() => {
    const controls = controlsRef.current
    if (!controls) return

    const onStart = () => {
      isInteracting.current = true
      isAutoOrbiting.current = false
    }
    const onEnd = () => {
      isInteracting.current = false
      lastInteractionTime.current = Date.now()
    }

    controls.addEventListener('start', onStart)
    controls.addEventListener('end', onEnd)

    return () => {
      controls.removeEventListener('start', onStart)
      controls.removeEventListener('end', onEnd)
    }
  }, [controlsRef])

  useFrame((_, delta) => {
    if (stage !== 'floor16' || isTransitioning) {
      isAutoOrbiting.current = false
      return
    }

    if (isInteracting.current) return

    const now = Date.now()
    if (now - lastInteractionTime.current > INACTIVITY_DELAY_MS) {
      isAutoOrbiting.current = true
    }

    if (isAutoOrbiting.current && controlsRef.current && controlsRef.current.enabled) {
      const controls = controlsRef.current
      const camera = controls.object
      const target = controls.target
      
      const offset = camera.position.clone().sub(target)
      // Rotate slowly around Y axis
      offset.applyAxisAngle({ x: 0, y: 1, z: 0 } as any, ORBIT_SPEED * delta)
      camera.position.copy(target).add(offset)
      controls.update()
    }
  })

  return null
}
