import React, { useRef } from 'react'
import * as THREE from 'three'
import { ContactShadows, Environment } from '@react-three/drei'
import { useGSAP } from '@gsap/react'
import gsap from 'gsap'
import { useExperienceStore } from '../../state/useExperienceStore'

interface FloorSpecimenLightingProps {
  centerX: number
  centerZ: number
  elevation: number
}

export default function FloorSpecimenLighting({ centerX, centerZ, elevation }: FloorSpecimenLightingProps) {
  const stage = useExperienceStore((state) => state.stage)
  const groupRef = useRef<THREE.Group>(null)

  useGSAP(() => {
    if (!groupRef.current) return
    const isIsolated = stage === 'floor16'

    const lights: THREE.Light[] = []
    groupRef.current.traverse((child) => {
      if ((child as THREE.Light).isLight) {
        const light = child as THREE.Light
        if (light.userData.originalIntensity === undefined) {
          light.userData.originalIntensity = light.intensity
        }
        lights.push(light)
      }
    })

    gsap.to(lights, {
      intensity: isIsolated ? (_i: number, light: any) => light.userData.originalIntensity : 0,
      duration: 1.5,
      ease: 'power2.inOut',
      onStart: () => {
        if (groupRef.current) groupRef.current.visible = true
      },
      onComplete: () => {
        if (!isIsolated && groupRef.current) groupRef.current.visible = false
      }
    })
  }, [stage])

  return (
    <group ref={groupRef} visible={stage === 'floor16'}>
      <ambientLight intensity={0.15} color="#ffffff" userData={{ originalIntensity: 0.15 }} />
      
      {/* Key Light (Window direction) */}
      <directionalLight 
        position={[centerX - 80, elevation + 20, centerZ + 80]} 
        intensity={2.8} 
        color="#ffe8c4"
        castShadow
        shadow-mapSize-width={2048}
        shadow-mapSize-height={2048}
        shadow-bias={-0.0005}
        shadow-normalBias={0.02}
        userData={{ originalIntensity: 2.8 }}
      >
        <orthographicCamera attach="shadow-camera" args={[-40, 40, 40, -40, 0.1, 250]} />
      </directionalLight>

      {/* Fill Light (Interior bounce) */}
      <directionalLight 
        position={[centerX + 40, elevation + 30, centerZ - 40]} 
        intensity={0.6} 
        color="#aaccff"
        userData={{ originalIntensity: 0.6 }}
      />

      {/* Rim Light */}
      <directionalLight 
        position={[centerX, elevation + 10, centerZ - 100]} 
        intensity={1.2} 
        color="#ffffff"
        userData={{ originalIntensity: 1.2 }}
      />
      
      {stage === 'floor16' && <Environment preset="city" environmentIntensity={0.4} />}

      <ContactShadows 
        position={[centerX, elevation - 0.1, centerZ]} 
        opacity={stage === 'floor16' ? 0.8 : 0} 
        scale={100} 
        blur={2} 
        far={10} 
        resolution={512} 
        color="#000000"
      />
    </group>
  )
}
