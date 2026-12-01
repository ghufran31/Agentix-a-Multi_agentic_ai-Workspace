import { Suspense, useEffect, useRef } from "react"
import { OrbitControls, useProgress } from "@react-three/drei"
import { Canvas, useFrame, useThree } from "@react-three/fiber"
import { PCFShadowMap, Vector3 } from "three"
import { OfficeFurniture, Workstation } from "./OfficeFurniture"
import { OfficeCharacter } from "./OfficeCharacter"
import { officeAgentStatus, officeRoster } from "./officeState"
import { advanceSocialSchedule, createSocialSchedule } from "./officeSocial"
import { observeOfficeContext } from "./officeContext"
import { fitOfficeCamera, OFFICE_CAMERA_POSITION, OFFICE_TARGET } from "./officeCamera"

const CAMERA_OPTIONS = { position: OFFICE_CAMERA_POSITION, near: 0.1, far: 100 }
const RENDERER_OPTIONS = { antialias: false, alpha: true, powerPreference: "low-power" }
const BALANCED_SHADOWS = { type: PCFShadowMap }

function ContextLifecycle({ onLostChange }) {
  const gl = useThree(state => state.gl)
  const invalidate = useThree(state => state.invalidate)
  useEffect(() => {
    const removeListeners = observeOfficeContext(gl.domElement, onLostChange, invalidate)
    onLostChange(gl.getContext().isContextLost())
    return removeListeners
  }, [gl, invalidate, onLostChange])
  return null
}

function CameraRig({ controlRef, rotate }) {
  const size = useThree(state => state.size)

  useEffect(() => {
    const control = controlRef.current
    if (!control || !size.width || !size.height) return
    // Recenter when expanding, collapsing or resizing so previous pans cannot crop the fitted scene.
    control.object.position.sub(control.target)
    control.target.set(...OFFICE_TARGET)
    control.object.position.add(control.target)
    control.update()
    fitOfficeCamera(control)
  }, [controlRef, size.width, size.height])

  return (
    <OrbitControls ref={controlRef} makeDefault enableDamping={false}
      minPolarAngle={0.42} maxPolarAngle={Math.PI * 0.46}
      enableRotate={rotate} target={OFFICE_TARGET} />
  )
}

function AssetLoading() {
  const active = useProgress(state => state.active)
  return active ? <p className="office-model-loading" role="status">Loading office characters…</p> : null
}

function IdleClock({ motion, people, statuses, social }) {
  const invalidate = useThree(state => state.invalidate)
  useEffect(() => {
    if (!motion) return
    const timer = setInterval(invalidate, 180)
    return () => clearInterval(timer)
  }, [motion, invalidate])
  useFrame((_, delta) => {
    if (motion) advanceSocialSchedule(social.current, people.current, statuses, Math.min(delta, 0.25))
  }, -2)
  return null
}

function ProjectLabels({ labels, labelNodes, positions }) {
  const point = useRef(new Vector3())
  useFrame(({ camera, size }) => {
    for (const { id, position } of labels) {
      const element = labelNodes.current.get(id)
      if (!element) continue
      const character = positions.current.get(id)
      if (character && element.dataset.pose !== character.pose) element.dataset.pose = character.pose
      const projected = point.current.set(...(character?.position ?? position)).project(camera)
      const x = (projected.x + 1) * size.width / 2
      const y = (1 - projected.y) * size.height / 2
      const move = `translate3d(${Math.round(x)}px,${Math.round(y)}px,0) translate(-50%,-50%)`
      if (element.style.transform !== move) element.style.transform = move
    }
  })
  return null
}

export default function OfficeScene({ agents, run, selectedAgent, onSelectAgent, motion, quality, rotate, controlRef, labels, labelNodes, onLostChange }) {
  const shadows = quality === "balanced"
  const characters = officeRoster(agents)
  const positions = useRef(new Map())
  const people = useRef(new Map())
  const social = useRef(createSocialSchedule())
  const statuses = new Map(characters.filter(({ agent }) => agent).map(({ agent }) => [agent.id, officeAgentStatus(run, agent.id)]))

  return (
    <>
      <Canvas orthographic camera={CAMERA_OPTIONS}
        style={{ position: "absolute", inset: 0 }}
        dpr={shadows ? [1, 1.35] : 1} shadows={shadows ? BALANCED_SHADOWS : false} frameloop="demand"
        gl={RENDERER_OPTIONS}>
        <ContextLifecycle onLostChange={onLostChange} />
        <ambientLight intensity={1.25} />
        <hemisphereLight args={["#f7fcff", "#baa792", 1.25]} />
        <directionalLight color="#fff3de" intensity={2.15} position={[-7, 12, 8]} castShadow={shadows}
          shadow-mapSize={[1024, 1024]} shadow-camera-left={-16} shadow-camera-right={16}
          shadow-camera-top={15} shadow-camera-bottom={-15} shadow-normalBias={0.035} />
        <CameraRig controlRef={controlRef} rotate={rotate} />
        <IdleClock motion={motion} people={people} statuses={statuses} social={social} />
        <ProjectLabels labels={labels} labelNodes={labelNodes} positions={positions} />
        <OfficeFurniture />
        {characters.map((spot, ordinal) => {
          if (!spot.agent) return null
          const status = statuses.get(spot.agent.id)
          return (
            <group key={spot.agent.id}>
              <Workstation spot={spot} running={status === "running"} />
              <Suspense fallback={null}>
                <OfficeCharacter spot={spot} ordinal={ordinal} status={status} selected={selectedAgent === spot.agent.id}
                  onSelect={onSelectAgent} motion={motion} positions={positions} people={people} social={social} />
              </Suspense>
            </group>
          )
        })}
      </Canvas>
      <AssetLoading />
    </>
  )
}
