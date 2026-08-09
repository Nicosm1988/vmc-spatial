import { useEffect, useLayoutEffect, useRef } from 'react'
import { useThree } from '@react-three/fiber'
import { useTexture } from '@react-three/drei'
import * as THREE from 'three'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'

const DAY_HORIZON_URL = '/assets/approved/environments/vmc-rio-horizon-day-v1.webp'
const NIGHT_HORIZON_URL = '/assets/approved/environments/vmc-rio-horizon-night-v1.webp'

interface AtmosphericHorizonProps {
  centerX: number
  centerZ: number
  night: boolean
  environmentMode: 'exterior' | 'interior'
}

/**
 * Original, brand-free optical infinity shared by exterior and floor 16. The
 * panorama is runtime scenery, not implementation evidence: tower, site and
 * interior remain live geometry in the same navigable world.
 */
export default function AtmosphericHorizon({
  centerX,
  centerZ,
  night,
  environmentMode,
}: AtmosphericHorizonProps) {
  const { gl, scene } = useThree()
  const sceneRef = useRef(scene)
  const { day: dayTexture, night: nightTexture } = useTexture({
    day: DAY_HORIZON_URL,
    night: NIGHT_HORIZON_URL,
  })

  useLayoutEffect(() => {
    for (const texture of [dayTexture, nightTexture]) {
      texture.colorSpace = THREE.SRGBColorSpace
      texture.mapping = THREE.EquirectangularReflectionMapping
      texture.wrapS = THREE.RepeatWrapping
      texture.wrapT = THREE.ClampToEdgeWrapping
      texture.anisotropy = 8
      texture.needsUpdate = true
    }
  }, [dayTexture, nightTexture])

  useEffect(() => {
    const targetScene = sceneRef.current
    const previousEnvironment = targetScene.environment
    const previousEnvironmentIntensity = targetScene.environmentIntensity
    if (environmentMode === 'interior') {
      const generator = new THREE.PMREMGenerator(gl)
      const room = new RoomEnvironment()
      const target = generator.fromScene(room, 0.04)
      generator.dispose()
      room.dispose()
      targetScene.environment = target.texture
      targetScene.environmentIntensity = night ? 0.24 : 0.72

      return () => {
        if (targetScene.environment === target.texture) {
          targetScene.environment = previousEnvironment
        }
        targetScene.environmentIntensity = previousEnvironmentIntensity
        target.dispose()
      }
    }

    const exteriorEnvironment = night ? nightTexture : dayTexture
    targetScene.environment = exteriorEnvironment
    targetScene.environmentIntensity = night ? 0.82 : 1
    return () => {
      if (targetScene.environment === dayTexture || targetScene.environment === nightTexture) {
        targetScene.environment = previousEnvironment
      }
      targetScene.environmentIntensity = previousEnvironmentIntensity
    }
  }, [dayTexture, environmentMode, gl, night, nightTexture])

  return (
    <group
      name="shared-rio-de-la-plata-atmospheric-horizon"
      position={[centerX, 0, centerZ]}
      userData={{ classification: 'ORIGINAL / CONCEPTUAL BACKDROP' }}
    >
      <mesh
        name="panoramic-atmospheric-horizon"
        raycast={() => null}
        renderOrder={-1000}
        rotation={[0, -Math.PI / 2, 0]}
      >
        <sphereGeometry args={[1_720, 48, 24]} />
        <meshBasicMaterial
          map={night ? nightTexture : dayTexture}
          color={night ? '#697784' : '#b7bdc0'}
          side={THREE.BackSide}
          depthWrite={false}
          fog={false}
          toneMapped
        />
      </mesh>
    </group>
  )
}

useTexture.preload([DAY_HORIZON_URL, NIGHT_HORIZON_URL])
