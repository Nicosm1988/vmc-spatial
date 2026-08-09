import { lazy, Suspense, useEffect, useMemo, useRef, type ReactNode } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { ContactShadows, Edges, MapControls } from '@react-three/drei'
import * as THREE from 'three'
import type { InsightKey, VmcDocument, Zone } from '../types'
import { toM } from '../lib/geometry'
import { TorreYPF, Entorno } from './TorreYPF'
import { QUALITY_PROFILES } from '../scene/qualityProfiles'
import { useExperienceStore } from '../state/useExperienceStore'
import CameraDirector from '../scene/CameraDirector'
import type { CamApi, OrbitControlsHandle } from '../scene/cameraTypes'
import SceneMetrics from '../scene/SceneMetrics'
import { EXTERIOR_DEMO_SPEC } from '../domain/exteriorSpec'
import { mmToMeters } from '../domain/units'
import PerformanceInterior from '../scene/interior/PerformanceInterior'
import InteriorLighting from '../scene/interior/InteriorLighting'
import { resolveVideoWallArchitecture } from '../scene/interior/performanceInteriorLayout'
import { FLOOR16_WORLD_FRAME, worldToFloorLocal } from '../scene/spatialFrame'
import { RectAreaLightUniformsLib } from 'three/examples/jsm/lights/RectAreaLightUniformsLib.js'
import FloorHotspots from '../scene/presentation/FloorHotspots'
import { resolveRenderPipeline, type RenderPipelinePolicy } from '../scene/renderPipeline'
import { useGSAP } from '@gsap/react'
import gsap from 'gsap'
import { createGlobalSectionPlanes, type SectionMode } from '../scene/sceneSection'
import { resolveSceneVisibility, type SceneVisibilityState } from '../scene/sceneVisibility'
import AtmosphericHorizon from '../scene/exterior/AtmosphericHorizon'
import { resolveCameraConstraintStage } from '../scene/cameraOwnership'
import { resolveExteriorDetailPolicy } from '../scene/exterior/exteriorDetailPolicy'

const CinematicEffects = lazy(() => import('../scene/CinematicEffects'))

// Initialize RectAreaLight uniforms once at module load (required by Three.js)
RectAreaLightUniformsLib.init()

export type { CamApi } from '../scene/cameraTypes'

interface Props {
  doc: VmcDocument
  selectedId: string | null
  insight: InsightKey
  techo: boolean
  editing: boolean
  snap: boolean
  sectionMode: SectionMode
  sceneVisibility: SceneVisibilityState
  camApi: React.MutableRefObject<CamApi>
  onSelect: (id: string | null) => void
  onMove: (id: string, cxmm: number, cymm: number) => void
}

interface EditorProxyProps {
  zone: Zone
  selected: boolean
}

function DistanceAwareFloor({
  children,
  center,
  forceVisible,
}: {
  children: ReactNode
  center: readonly [number, number, number]
  forceVisible: boolean
}) {
  const group = useRef<THREE.Group>(null)
  const revealDistanceSquared = 112 * 112
  const hideDistanceSquared = 124 * 124

  useFrame(({ camera }) => {
    if (!group.current) return
    if (forceVisible) {
      group.current.visible = true
      return
    }
    const distanceSquared =
      (camera.position.x - center[0]) ** 2 +
      (camera.position.y - center[1]) ** 2 +
      (camera.position.z - center[2]) ** 2
    const experience = useExperienceStore.getState()
    const transitionRevealsFloor =
      experience.transition?.to !== 'exterior' &&
      (experience.transition?.phase === 'cover' ||
        experience.transition?.phase === 'handoff' ||
        experience.transition?.phase === 'reveal')
    if (experience.stage !== 'exterior' || transitionRevealsFloor) {
      group.current.visible = true
      return
    }
    group.current.visible = group.current.visible
      ? distanceSquared < hideDistanceSquared
      : distanceSquared < revealDistanceSquared
  })

  return <group ref={group}>{children}</group>
}

function RendererPipelineController({
  policy,
  sectionMode,
  centerX,
  elevation,
}: {
  policy: RenderPipelinePolicy
  sectionMode: SectionMode
  centerX: number
  elevation: number
}) {
  const { gl, invalidate } = useThree()

  useEffect(() => {
    // Three.js is an imperative external renderer; this component exclusively
    // owns these runtime settings when quality or presentation mode changes.
    // eslint-disable-next-line react-hooks/immutability
    gl.toneMapping = policy.rendererToneMapping
    gl.toneMappingExposure = policy.toneMappingExposure
    const previousClippingPlanes = gl.clippingPlanes
    const previousLocalClipping = gl.localClippingEnabled
    gl.clippingPlanes = createGlobalSectionPlanes(sectionMode, { x: centerX, elevation })
    gl.localClippingEnabled = gl.clippingPlanes.length > 0
    // eslint-disable-next-line react-hooks/immutability
    gl.domElement.dataset.toneMappingOwner = policy.toneMappingOwner
    gl.domElement.dataset.sectionMode = sectionMode
    invalidate()
    return () => {
      gl.clippingPlanes = previousClippingPlanes
      gl.localClippingEnabled = previousLocalClipping
      delete gl.domElement.dataset.sectionMode
      invalidate()
    }
  }, [centerX, elevation, gl, invalidate, policy, sectionMode])

  return null
}

interface FloorSpecimenRigProps {
  centerX: number
  centerZ: number
  elevation: number
  castShadow: boolean
  shadowMapSize: 512 | 1024 | 2048
  contactShadows: boolean
  contactShadowFrames: 1
  contactShadowResolution: 256 | 512
  contactShadowKey: string
}

function FloorSpecimenRig({
  centerX,
  centerZ,
  elevation,
  castShadow,
  shadowMapSize,
  contactShadows,
  contactShadowFrames,
  contactShadowResolution,
  contactShadowKey,
}: FloorSpecimenRigProps) {
  return (
    <group name="floor-specimen-lighting">
      <ambientLight intensity={0.15} color="#ffffff" />
      <directionalLight
        position={[centerX - 80, elevation + 20, centerZ + 80]}
        intensity={2.8}
        color="#ffe8c4"
        castShadow={castShadow}
        shadow-mapSize-width={shadowMapSize}
        shadow-mapSize-height={shadowMapSize}
        shadow-bias={-0.0005}
        shadow-normalBias={0.02}
      >
        <orthographicCamera attach="shadow-camera" args={[-40, 40, 40, -40, 0.1, 250]} />
      </directionalLight>
      <directionalLight
        position={[centerX + 40, elevation + 30, centerZ - 40]}
        intensity={0.6}
        color="#aaccff"
      />
      <directionalLight
        position={[centerX, elevation + 10, centerZ - 100]}
        intensity={1.2}
        color="#ffffff"
      />
      {contactShadows ? (
        <ContactShadows
          key={contactShadowKey}
          position={[centerX, elevation - 0.1, centerZ]}
          opacity={0.8}
          scale={100}
          blur={2}
          far={10}
          frames={contactShadowFrames}
          resolution={contactShadowResolution}
          color="#000000"
        />
      ) : null}
    </group>
  )
}

function EditorZoneProxy({ zone, selected }: EditorProxyProps) {
  const color = selected ? '#ffd166' : '#31d7c5'
  if (zone.kind === 'circular') {
    const radius = toM(zone.r ?? 1650)
    return (
      <mesh position={[0, 0.75, 0]}>
        <cylinderGeometry args={[radius, radius, 1.5, 24]} />
        <meshBasicMaterial
          color={color}
          transparent
          opacity={selected ? 0.08 : 0}
          depthWrite={false}
        />
        {selected ? <Edges color={color} /> : null}
      </mesh>
    )
  }

  const dimensions: [number, number, number] =
    zone.kind === 'bench'
      ? [toM((zone.pairs ?? 3) * 1600) + 0.6, 1.55, 3.3]
      : zone.kind === 'comedor'
        ? [toM(zone.w ?? 3600) + 0.5, 1.4, 2.5]
        : [toM(zone.w ?? 3800), 2.8, toM(zone.h ?? 2600)]

  return (
    <mesh position={[0, dimensions[1] / 2, 0]}>
      <boxGeometry args={dimensions} />
      <meshBasicMaterial
        color={color}
        transparent
        opacity={selected ? 0.07 : 0}
        depthWrite={false}
      />
      {selected ? <Edges color={color} /> : null}
    </mesh>
  )
}

function EditorWallProxy({ length, selected }: { length: number; selected: boolean }) {
  const color = selected ? '#ffd166' : '#31d7c5'
  return (
    <mesh position={[0, 1.55, 0]}>
      <boxGeometry args={[length, 3.1, 0.38]} />
      <meshBasicMaterial
        color={color}
        transparent
        opacity={selected ? 0.08 : 0}
        depthWrite={false}
      />
      {selected ? <Edges color={color} /> : null}
    </mesh>
  )
}

const toMM = (meters: number) => Math.round(meters * 1000)

export default function Scene3D({
  doc,
  selectedId,
  insight,
  techo,
  editing,
  snap,
  sectionMode,
  sceneVisibility,
  camApi,
  onSelect,
  onMove,
}: Props) {
  const controls = useRef<OrbitControlsHandle | null>(null)
  const drag = useRef<{ id: string; obj: THREE.Object3D } | null>(null)
  const stage = useExperienceStore((state) => state.stage)
  const activeScene = useExperienceStore((state) => state.activeScene)
  const transitionFrom = useExperienceStore((state) => state.transition?.from ?? null)
  const transitionTo = useExperienceStore((state) => state.transition?.to ?? null)
  const transitionHandedOff = useExperienceStore((state) => state.transition?.handedOff ?? false)
  const controlsStage = useExperienceStore((state) =>
    resolveCameraConstraintStage(state.stage, state.transition),
  )
  const night = useExperienceStore((state) => state.night)
  const quality = useExperienceStore((state) => state.resolvedQuality)
  const profile = QUALITY_PROFILES[quality]
  const exteriorDetail = resolveExteriorDetailPolicy({
    stage,
    activeScene,
    transition:
      transitionFrom && transitionTo
        ? { from: transitionFrom, to: transitionTo, handedOff: transitionHandedOff }
        : null,
    profileDetail: profile.exteriorDetail,
  })
  const resolvedVisibility = resolveSceneVisibility(sceneVisibility)
  const pipeline = useMemo(
    () => resolveRenderPipeline({ quality, stage, night }),
    [night, quality, stage],
  )
  const floorCenterX = toM(doc.ancho) / 2
  const floorCenterZ = toM(doc.alto) / 2
  const centerX = FLOOR16_WORLD_FRAME.centerXM
  const centerZ = FLOOR16_WORLD_FRAME.centerYM
  const cameraCenter = useMemo<[number, number, number]>(
    () => [centerX, FLOOR16_WORLD_FRAME.elevationM, centerZ],
    [centerX, centerZ],
  )
  const daylightTarget = useMemo(() => {
    const target = new THREE.Object3D()
    target.position.set(centerX, FLOOR16_WORLD_FRAME.elevationM + 18, centerZ)
    return target
  }, [centerX, centerZ])
  const diagnosticsEnabled = useMemo(
    () => new URLSearchParams(window.location.search).get('diagnostics') === '1',
    [],
  )
  const videoWallArchitecture = useMemo(() => resolveVideoWallArchitecture(doc), [doc])
  const contactShadowKey = `${quality}:${night ? 'night' : 'day'}:${techo ? 'roof' : 'open'}:${doc.actualizado}`

  const exteriorLightsRef = useRef<THREE.Group>(null)

  useGSAP(() => {
    if (!exteriorLightsRef.current) return
    const isExterior = stage === 'exterior'

    const lights: THREE.Light[] = []
    exteriorLightsRef.current.traverse((child) => {
      if ((child as THREE.Light).isLight) {
        const light = child as THREE.Light
        lights.push(light)
      }
    })

    gsap.to(lights, {
      intensity: isExterior
        ? (_index: number, light: THREE.Light) =>
            Number(light.userData.exteriorIntensity ?? light.intensity)
        : 0,
      duration: 1.5,
      ease: 'power2.inOut',
    })
  }, [night, stage])

  useEffect(
    () => () => {
      document.body.style.cursor = 'auto'
    },
    [],
  )

  useEffect(() => {
    if (editing) return
    drag.current = null
    document.body.style.cursor = 'auto'
    if (controls.current) controls.current.enabled = true
  }, [editing])

  function floorPoint(event: { ray: THREE.Ray }) {
    const denominator = event.ray.direction.y
    if (Math.abs(denominator) < 0.0001) return { x: centerX, y: centerZ }
    const distance = (FLOOR16_WORLD_FRAME.elevationM - event.ray.origin.y) / denominator
    return worldToFloorLocal(
      {
        x: event.ray.origin.x + event.ray.direction.x * distance,
        y: FLOOR16_WORLD_FRAME.elevationM,
        z: event.ray.origin.z + event.ray.direction.z * distance,
      },
      { x: floorCenterX, y: floorCenterZ },
    )
  }

  function beginGrab(id: string, event: any) {
    onSelect(id)
    if (!editing) return
    event.stopPropagation()
    if (controls.current) controls.current.enabled = false
    drag.current = { id, obj: event.eventObject as THREE.Object3D }
    ;(event.target as Element)?.setPointerCapture?.(event.pointerId)
  }

  function moveGrab(event: any) {
    if (!drag.current) return
    event.stopPropagation()
    const point = floorPoint(event)
    drag.current.obj.position.x = point.x
    drag.current.obj.position.z = point.y
  }

  function endGrab() {
    if (drag.current) {
      let nextX = toMM(drag.current.obj.position.x)
      let nextY = toMM(drag.current.obj.position.z)
      if (snap) {
        nextX = Math.round(nextX / 250) * 250
        nextY = Math.round(nextY / 250) * 250
      }
      onMove(drag.current.id, nextX, nextY)
      drag.current = null
    }
    if (controls.current) controls.current.enabled = true
  }

  const setCursor = (active: boolean) => {
    document.body.style.cursor = editing ? (active ? 'grab' : 'auto') : 'auto'
  }
  const dragHandlers = {
    onPointerMove: moveGrab,
    onPointerUp: endGrab,
    onPointerCancel: endGrab,
  }
  const wrapProxy = (
    id: string,
    node: JSX.Element,
    position: [number, number, number],
    rotationY = 0,
  ) => (
    <group
      key={id}
      position={position}
      rotation={[0, rotationY, 0]}
      onPointerDown={(event) => beginGrab(id, event)}
      onClick={(event) => event.stopPropagation()}
      {...dragHandlers}
      onPointerOver={(event) => {
        event.stopPropagation()
        setCursor(true)
      }}
      onPointerOut={() => setCursor(false)}
    >
      {node}
    </group>
  )
  const wrapFixedProxy = (
    id: string,
    node: JSX.Element,
    position: [number, number, number],
    rotationY = 0,
  ) => (
    <group
      key={id}
      position={position}
      rotation={[0, rotationY, 0]}
      onPointerDown={(event) => {
        event.stopPropagation()
        onSelect(id)
      }}
      onClick={(event) => event.stopPropagation()}
      onPointerOver={(event) => {
        event.stopPropagation()
        document.body.style.cursor = 'pointer'
      }}
      onPointerOut={() => {
        document.body.style.cursor = 'auto'
      }}
    >
      {node}
    </group>
  )

  return (
    <Canvas
      className="scene-canvas"
      shadows={pipeline.shadowMapEnabled}
      dpr={Math.min(profile.dpr, window.devicePixelRatio || 1)}
      camera={{
        position: [
          centerX - mmToMeters(EXTERIOR_DEMO_SPEC.heightMm) * 0.94,
          mmToMeters(EXTERIOR_DEMO_SPEC.heightMm) * 0.49,
          centerZ + mmToMeters(EXTERIOR_DEMO_SPEC.heightMm) * 1.375,
        ],
        fov: 44,
        near: 0.08,
        far: 4000,
      }}
      gl={{
        alpha: true,
        antialias: !pipeline.postprocessing,
        powerPreference: 'high-performance',
        toneMapping: pipeline.rendererToneMapping,
        toneMappingExposure: pipeline.toneMappingExposure,
        preserveDrawingBuffer: pipeline.preserveDrawingBuffer,
        outputColorSpace: THREE.SRGBColorSpace,
      }}
      onCreated={({ gl }) => {
        // Keep furniture and facade contact edges soft without adding another
        // shadow pass; the quality profile still owns whether shadows exist.
        gl.shadowMap.type = THREE.PCFSoftShadowMap
        gl.domElement.dataset.sceneComposition = 'unified-world'
        gl.domElement.dataset.interiorRenderer = 'shared'
      }}
      onPointerMissed={() => onSelect(null)}
    >
      <color attach="background" args={[night ? '#050d18' : '#5f8197']} />
      <fog
        attach="fog"
        args={[night ? '#0b1b29' : '#7894a3', night ? 620 : 650, night ? 1900 : 2200]}
      />

      <group ref={exteriorLightsRef}>
        <hemisphereLight
          args={[night ? '#7898b4' : '#d6e5ec', night ? '#1d3038' : '#4b5558', night ? 0.92 : 0.58]}
          userData={{ exteriorIntensity: night ? 0.92 : 0.58 }}
        />
        <ambientLight
          intensity={night ? 0.25 : 0.1}
          color={night ? '#6c88a0' : '#edf2f2'}
          userData={{ exteriorIntensity: night ? 0.25 : 0.1 }}
        />
        <primitive object={daylightTarget} />
        <directionalLight
          position={[centerX - 220, 134, centerZ - 135]}
          target={daylightTarget}
          intensity={night ? 1.42 : 2.15}
          color={night ? '#aec8dd' : '#ffeed7'}
          userData={{ exteriorIntensity: night ? 1.42 : 2.15 }}
          castShadow={pipeline.exteriorShadows}
          shadow-mapSize-width={pipeline.shadowMapSize}
          shadow-mapSize-height={pipeline.shadowMapSize}
          shadow-bias={-0.0003}
          shadow-normalBias={0.02}
        >
          <orthographicCamera attach="shadow-camera" args={[-150, 150, 150, -150, 0.1, 800]} />
        </directionalLight>
        <directionalLight
          position={[centerX + 175, 86, centerZ + 175]}
          target={daylightTarget}
          intensity={night ? 0.62 : 0.56}
          color={night ? '#4f7898' : '#b8d8e9'}
          userData={{ exteriorIntensity: night ? 0.62 : 0.56 }}
        />
        <directionalLight
          position={[centerX + 35, 148, centerZ - 235]}
          target={daylightTarget}
          intensity={night ? 0.94 : 0.7}
          color={night ? '#376a92' : '#9bb8c6'}
          userData={{ exteriorIntensity: night ? 0.94 : 0.7 }}
        />
      </group>

      {stage === 'floor16' ? (
        <FloorSpecimenRig
          centerX={centerX}
          centerZ={centerZ}
          elevation={FLOOR16_WORLD_FRAME.elevationM}
          castShadow={pipeline.floorShadows && quality === 'cinematic'}
          shadowMapSize={pipeline.shadowMapSize}
          contactShadows={pipeline.contactShadows && quality === 'cinematic'}
          contactShadowFrames={pipeline.contactShadowFrames}
          contactShadowResolution={pipeline.contactShadowResolution}
          contactShadowKey={contactShadowKey}
        />
      ) : null}

      <RendererPipelineController
        policy={pipeline}
        sectionMode={sectionMode}
        centerX={centerX}
        elevation={FLOOR16_WORLD_FRAME.elevationM}
      />
      <AtmosphericHorizon
        centerX={centerX}
        centerZ={centerZ}
        night={night}
        environmentMode={activeScene === 'interior' ? 'interior' : 'exterior'}
      />
      <group
        name="layer-site-context"
        visible={resolvedVisibility.exteriorArchitecture}
      >
        <Entorno
          centerX={centerX}
          centerZ={centerZ}
          noche={night}
          detail={exteriorDetail.contextDetail}
        />
      </group>
      <group
        name="layer-envelope-architecture"
        visible={resolvedVisibility.exteriorArchitecture && activeScene === 'exterior'}
      >
        <TorreYPF
          centerX={centerX}
          centerZ={centerZ}
          noche={night}
          detail={exteriorDetail.towerDetail}
        />
      </group>

      <group
        name="floor16-shared-world-frame"
        position={[centerX, FLOOR16_WORLD_FRAME.elevationM, centerZ]}
        rotation={[0, FLOOR16_WORLD_FRAME.rotationRad, 0]}
      >
        <group position={[-floorCenterX, 0, -floorCenterZ]}>
          <DistanceAwareFloor
            center={cameraCenter}
            forceVisible={resolvedVisibility.forceFloorVisible}
          >
            {stage === 'interior' ? (
              <InteriorLighting
                width={toM(doc.ancho)}
                depth={toM(doc.alto)}
                ceilingHeight={mmToMeters(doc.alturaLibre)}
                night={night}
                castShadow={pipeline.interiorShadows}
                shadowMapSize={pipeline.shadowMapSize}
                contactShadows={false}
                contactShadowResolution={pipeline.contactShadowResolution}
                contactShadowKey={`${contactShadowKey}:interior`}
              />
            ) : null}
            <PerformanceInterior
              doc={doc}
              night={night}
              insight={insight}
              roof={techo}
              furnitureDetail={activeScene === 'interior' ? 'full' : 'mid'}
              // The 176 chairs and 130 monitors already have one-pass
              // instanced contact shadows. Re-rendering every repeated mesh
              // into the cinematic shadow map nearly doubles the floor's
              // triangle work without improving the readable contact edge.
              castFurnitureShadows={false}
              architectureVisible={resolvedVisibility.floorArchitecture}
              equipmentVisible={resolvedVisibility.floorEquipment}
              annotationsVisible={resolvedVisibility.annotations}
            />

            {resolvedVisibility.annotations ? (
              <group name="layer-annotations">
                <FloorHotspots doc={doc} />

                {editing ? (
                  <group name="editor-selection-layer">
                    {doc.zonas
                      .filter((zone) => zone.kind !== 'nucleo')
                      .map((zone) =>
                        wrapProxy(
                          zone.id,
                          <EditorZoneProxy zone={zone} selected={zone.id === selectedId} />,
                          [toM(zone.cx), 0, toM(zone.cy)],
                          -(zone.rot ?? 0),
                        ),
                      )}
                    {doc.videoWalls.map((wall) => {
                      const geometry = videoWallArchitecture.walls.find(
                        (structure) => structure.ownerId === wall.id,
                      )
                      if (!geometry) return null
                      return wrapFixedProxy(
                        wall.id,
                        <EditorWallProxy
                          length={geometry.length}
                          selected={wall.id === selectedId}
                        />,
                        [geometry.centerX, 0, geometry.centerZ],
                        geometry.rotationY,
                      )
                    })}
                  </group>
                ) : null}
              </group>
            ) : null}
          </DistanceAwareFloor>
        </group>
      </group>

      <MapControls
        ref={controls}
        makeDefault
        target={[centerX, 17, centerZ]}
        enableDamping
        dampingFactor={0.1}
        zoomToCursor
        enablePan
        panSpeed={1.15}
        zoomSpeed={1.25}
        rotateSpeed={0.8}
        screenSpacePanning
        maxPolarAngle={controlsStage === 'exterior' ? Math.PI * 0.62 : Math.PI / 2 - 0.02}
        minDistance={0.45}
        maxDistance={1400}
        mouseButtons={{
          LEFT: THREE.MOUSE.PAN,
          MIDDLE: THREE.MOUSE.DOLLY,
          RIGHT: THREE.MOUSE.ROTATE,
        }}
        touches={{ ONE: THREE.TOUCH.PAN, TWO: THREE.TOUCH.DOLLY_ROTATE }}
      />
      <CameraDirector
        camApiRef={camApi}
        center={cameraCenter}
        controlsRef={controls}
        editing={editing}
      />
      {diagnosticsEnabled ? <SceneMetrics stage={stage} quality={quality} /> : null}

      {pipeline.postprocessing ? (
        <Suspense fallback={null}>
          <CinematicEffects night={night} />
        </Suspense>
      ) : null}
    </Canvas>
  )
}
