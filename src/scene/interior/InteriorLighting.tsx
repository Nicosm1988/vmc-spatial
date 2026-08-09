import { useMemo } from 'react'
import { ContactShadows } from '@react-three/drei'
import * as THREE from 'three'

interface InteriorLightingProps {
  width: number
  depth: number
  ceilingHeight: number
  night: boolean
  castShadow: boolean
  shadowMapSize: 512 | 1024 | 2048
  contactShadows: boolean
  contactShadowResolution: 256 | 512
  contactShadowKey: string
}

interface AreaLightPlacement {
  readonly id: string
  readonly xRatio: number
  readonly zRatio: number
  readonly width: number
  readonly height: number
  readonly dayIntensity: number
  readonly nightIntensity: number
}

const AREA_LIGHTS: readonly AreaLightPlacement[] = [
  {
    id: 'north-west',
    xRatio: 0.27,
    zRatio: 0.3,
    width: 4.8,
    height: 0.62,
    dayIntensity: 0.46,
    nightIntensity: 1.65,
  },
  {
    id: 'north-east',
    xRatio: 0.69,
    zRatio: 0.3,
    width: 4.8,
    height: 0.62,
    dayIntensity: 0.42,
    nightIntensity: 1.55,
  },
  {
    id: 'south-west',
    xRatio: 0.27,
    zRatio: 0.72,
    width: 4.8,
    height: 0.62,
    dayIntensity: 0.4,
    nightIntensity: 1.48,
  },
  {
    id: 'south-east',
    xRatio: 0.69,
    zRatio: 0.72,
    width: 4.8,
    height: 0.62,
    dayIntensity: 0.44,
    nightIntensity: 1.6,
  },
]

/**
 * Neutral, stage-local office rig. It is mounted in the floor coordinate frame,
 * so none of its lights compete with the exterior or specimen rigs.
 */
export default function InteriorLighting({
  width,
  depth,
  ceilingHeight,
  night,
  castShadow,
  shadowMapSize,
  contactShadows,
  contactShadowResolution,
  contactShadowKey,
}: InteriorLightingProps) {
  const shadowTarget = useMemo(() => {
    const target = new THREE.Object3D()
    target.name = 'interior-key-light-target'
    target.position.set(width * 0.5, 0.72, depth * 0.5)
    return target
  }, [depth, width])

  return (
    <group name="interior-lighting">
      <hemisphereLight
        args={[
          night ? '#8da4bf' : '#d5e0e4',
          night ? '#1e252d' : '#5a554f',
          night ? 0.22 : 0.1,
        ]}
      />
      <ambientLight color={night ? '#aab7c5' : '#e5e9e8'} intensity={night ? 0.045 : 0.006} />

      <primitive object={shadowTarget} />
      <directionalLight
        name="interior-window-key"
        position={[width * 0.18, ceilingHeight + 8, depth * 0.14]}
        target={shadowTarget}
        intensity={night ? 0.22 : 0.58}
        color={night ? '#9db5d4' : '#fff0dc'}
        castShadow={castShadow}
        shadow-mapSize-width={shadowMapSize}
        shadow-mapSize-height={shadowMapSize}
        shadow-bias={-0.00035}
        shadow-normalBias={0.025}
      >
        <orthographicCamera
          attach="shadow-camera"
          args={[-width * 0.54, width * 0.54, depth * 0.54, -depth * 0.54, 0.1, 100]}
        />
      </directionalLight>
      <directionalLight
        name="interior-window-fill"
        position={[width * 0.82, ceilingHeight + 5, depth * 0.82]}
        target={shadowTarget}
        intensity={night ? 0.08 : 0.08}
        color={night ? '#6f8fb8' : '#c9dded'}
      />

      {AREA_LIGHTS.map((light) => (
        <rectAreaLight
          key={light.id}
          name={`interior-softbox-${light.id}`}
          position={[width * light.xRatio, ceilingHeight - 0.18, depth * light.zRatio]}
          rotation={[-Math.PI / 2, 0, 0]}
          width={light.width}
          height={light.height}
          color={night ? '#e1e8f1' : '#f1eee6'}
          intensity={night ? light.nightIntensity : light.dayIntensity}
        />
      ))}

      {contactShadows ? (
        <ContactShadows
          key={contactShadowKey}
          position={[width * 0.5, 0.018, depth * 0.5]}
          opacity={night ? 0.5 : 0.42}
          scale={Math.max(width, depth) * 1.04}
          blur={1.6}
          far={2.5}
          frames={1}
          resolution={contactShadowResolution}
          color={night ? '#070a0d' : '#202327'}
        />
      ) : null}
    </group>
  )
}
