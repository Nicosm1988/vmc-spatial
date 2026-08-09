import { useEffect, useMemo } from 'react'
import { Canvas } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import * as THREE from 'three'
import * as PBR from '../interior/pbrMaterials'
import {
  createChairMeshAlphaTexture,
  createGoldenChairGeometries,
  disposeGeometryRecord,
} from '../interior/proceduralFurniture'

type ChairStudyView = 'front' | 'quarter' | 'side'

const CHAIR_STUDY_CAMERAS: Record<ChairStudyView, [number, number, number]> = {
  front: [0, 0.82, 2.75],
  quarter: [1.65, 0.92, 2.05],
  side: [2.75, 0.85, -0.04],
}

function requestedChairStudyView(): ChairStudyView {
  const requested = new URLSearchParams(window.location.search).get('chairView')
  return requested === 'front' || requested === 'side' ? requested : 'quarter'
}

function ProceduralChairStudy() {
  const geometries = useMemo(() => createGoldenChairGeometries(), [])
  const meshAlpha = useMemo(() => createChairMeshAlphaTexture(), [])

  useEffect(
    () => () => {
      disposeGeometryRecord(geometries)
      meshAlpha.dispose()
    },
    [geometries, meshAlpha],
  )

  return (
    <group
      position={[0, 0.49, 0]}
      name="golden-procedural-chair-study"
      userData={{ classification: 'DEMO / NO VERIFICADO' }}
    >
      <mesh geometry={geometries.seat} castShadow receiveShadow>
        <meshPhysicalMaterial
          color={PBR.CHAIR_ARMREST_COLOR}
          metalness={PBR.CHAIR_ARMREST_METALNESS}
          roughness={PBR.CHAIR_ARMREST_ROUGHNESS}
        />
      </mesh>
      <mesh geometry={geometries.frame} castShadow receiveShadow>
        <meshPhysicalMaterial
          color={PBR.CHAIR_ARMREST_COLOR}
          metalness={0}
          roughness={PBR.CHAIR_ARMREST_ROUGHNESS}
        />
      </mesh>
      <mesh geometry={geometries.mesh} receiveShadow>
        <meshPhysicalMaterial
          color={PBR.CHAIR_MESH_COLOR}
          alphaMap={meshAlpha}
          transparent
          opacity={0.88}
          depthWrite
          side={THREE.DoubleSide}
          metalness={PBR.CHAIR_MESH_METALNESS}
          roughness={PBR.CHAIR_MESH_ROUGHNESS}
        />
      </mesh>
      <mesh geometry={geometries.arms} castShadow receiveShadow>
        <meshPhysicalMaterial
          color={PBR.CHAIR_ARMREST_COLOR}
          metalness={PBR.CHAIR_ARMREST_METALNESS}
          roughness={PBR.CHAIR_ARMREST_ROUGHNESS}
        />
      </mesh>
      <mesh geometry={geometries.column} castShadow receiveShadow>
        <meshPhysicalMaterial
          color={PBR.CHAIR_BASE_COLOR}
          metalness={PBR.CHAIR_BASE_METALNESS}
          roughness={PBR.CHAIR_BASE_ROUGHNESS}
        />
      </mesh>
      <mesh geometry={geometries.base} castShadow receiveShadow>
        <meshPhysicalMaterial
          color={PBR.CHAIR_BASE_COLOR}
          metalness={PBR.CHAIR_BASE_METALNESS}
          roughness={PBR.CHAIR_BASE_ROUGHNESS}
        />
      </mesh>
      <mesh geometry={geometries.casters} castShadow receiveShadow>
        <meshPhysicalMaterial color="#08090b" metalness={0} roughness={0.72} />
      </mesh>
    </group>
  )
}

export default function ChairTestScene() {
  const view = requestedChairStudyView()

  return (
    <div style={{ width: '100vw', height: '100vh', background: '#d8d6d1' }}>
      <Canvas
        shadows
        camera={{ position: CHAIR_STUDY_CAMERAS[view], fov: 34, near: 0.05, far: 40 }}
        dpr={[1, 1.5]}
        gl={{ antialias: true, toneMapping: THREE.ACESFilmicToneMapping }}
      >
        <color attach="background" args={['#d8d6d1']} />
        <hemisphereLight args={['#f5f8ff', '#80766b', 1.45]} />
        <directionalLight
          position={[-2.5, 3.2, 2.8]}
          intensity={2.2}
          color="#fff8ee"
          castShadow
          shadow-mapSize-width={1024}
          shadow-mapSize-height={1024}
          shadow-bias={-0.0004}
        />
        <directionalLight position={[2.2, 1.8, 1.2]} intensity={0.75} color="#dceaff" />
        <directionalLight position={[0.5, 2.4, -2.5]} intensity={1.7} color="#ffffff" />

        <ProceduralChairStudy />
        <mesh rotation-x={-Math.PI / 2} position={[0, -0.006, 0]} receiveShadow>
          <planeGeometry args={[5, 5]} />
          <meshStandardMaterial color="#b9b5ae" roughness={0.92} metalness={0} />
        </mesh>
        <OrbitControls
          target={[0, 0.63, -0.04]}
          enablePan={false}
          minDistance={1.25}
          maxDistance={3.2}
          minPolarAngle={0.5}
          maxPolarAngle={Math.PI / 2.04}
        />
      </Canvas>
    </div>
  )
}
