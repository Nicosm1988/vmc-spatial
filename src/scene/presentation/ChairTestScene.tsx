import React from 'react'
import { Canvas } from '@react-three/fiber'
import { OrbitControls, useGLTF, Environment, ContactShadows } from '@react-three/drei'
import * as THREE from 'three'

function Chair() {
  const { scene } = useGLTF('/models/VMC_CHAIR_ERGO_01.glb')
  
  // Clone and traverse to enable shadows and materials
  const clone = React.useMemo(() => {
    const cloned = scene.clone(true)
    cloned.traverse((child) => {
      if ((child as THREE.Mesh).isMesh) {
        child.castShadow = true
        child.receiveShadow = true
      }
    })
    return cloned
  }, [scene])

  return <primitive object={clone} />
}

export default function ChairTestScene() {
  return (
    <div style={{ width: '100vw', height: '100vh', background: '#ccc' }}>
      <Canvas shadows camera={{ position: [1.5, 1.2, 1.5], fov: 45 }}>
        <color attach="background" args={['#cccccc']} />
        
        {/* Environment for reflections */}
        <Environment preset="city" environmentIntensity={0.5} />
        
        {/* Key Light */}
        <directionalLight 
          position={[-2, 3, 3]} 
          intensity={2} 
          color="#ffffff"
          castShadow
          shadow-mapSize-width={2048}
          shadow-mapSize-height={2048}
          shadow-bias={-0.001}
        />
        
        {/* Fill Light */}
        <directionalLight 
          position={[2, 2, 1.5]} 
          intensity={0.6} 
          color="#dceaff"
        />
        
        {/* Rim Light */}
        <directionalLight 
          position={[0, 3, -2]} 
          intensity={2.5} 
          color="#ffffff"
        />
        
        <Chair />
        
        <ContactShadows 
          position={[0, 0, 0]} 
          opacity={0.8} 
          scale={5} 
          blur={1.5} 
          far={2} 
          resolution={1024} 
        />
        
        <OrbitControls target={[0, 0.5, 0]} />
      </Canvas>
    </div>
  )
}

useGLTF.preload('/models/VMC_CHAIR_ERGO_01.glb')
