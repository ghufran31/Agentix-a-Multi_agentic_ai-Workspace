import { Suspense, useEffect, useRef } from "react"
import { OrbitControls, useProgress } from "@react-three/drei"
import { Canvas, useFrame, useThree } from "@react-three/fiber"
import { PCFShadowMap, Vector3 } from "three"
import { OfficeFurniture, Workstation } from "./OfficeFurniture"
import { OfficeCharacter } from "./OfficeCharacter"
import { officeAgentStatus, officeRoster, supervisorPose } from "./officeState"
import { advanceOffice, createSocialSchedule } from "./officeSocial"
import { observeOfficeContext } from "./officeContext"
import { fitOfficeCamera, OFFICE_CAMERA_POSITION, OFFICE_TARGET } from "./officeCamera"
import { placeOfficeLabels } from "./officeLabels"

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

function IdleClock({ motion, people, statuses }) {
  const social = useRef(null)
  const invalidate = useThree(state => state.invalidate)
  useEffect(() => {
    if (!motion) return
    const timer = setInterval(invalidate, 180)
    return () => clearInterval(timer)
  }, [motion, invalidate])
  useFrame((_, delta) => {
    if (!motion) return
    social.current ??= createSocialSchedule()
    advanceOffice(social.current, people.current, statuses, delta)
  }, -2)
  return null
}

function ProjectLabels({ labels, labelNodes, positions, selectedAgent, statuses }) {
  const point = useRef(new Vector3())
  useFrame(({ camera, size }) => {
    const anchors = labels.map(({ id, position, agent, text }) => {
      const character = positions.current.get(id)
      const projected = point.current.set(...(character?.position ?? position)).project(camera)
      return { id, agent: Boolean(agent), priority: id === selectedAgent ? 4 : statuses.get(id) === "running" ? 3 : agent ? 2 : 1,
        x: (projected.x + 1) * size.width / 2, y: (1 - projected.y) * size.height / 2,
        halfWidth: Math.ceil((text.length * 6.1 + (agent ? 25 : 16)) / 2) }
    })
    const positionsOnScreen = placeOfficeLabels(anchors, size.width, size.height)
    for (const { id } of labels) {
      const element = labelNodes.current.get(id)
      if (!element) continue
      const character = positions.current.get(id)
      if (character && element.dataset.pose !== character.pose) element.dataset.pose = character.pose
      const placed = positionsOnScreen.get(id)
      if (element.hidden !== !placed) element.hidden = !placed
      if (!placed) continue
      const move = `translate3d(${placed.x}px,${placed.y}px,0) translate(-50%,-50%)`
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
  const statuses = new Map(characters.filter(({ agent }) => agent).map(({ agent }) => [agent.id, officeAgentStatus(run, agent.id)]))

  return (
    <>
      <Canvas orthographic camera={CAMERA_OPTIONS}
        style={{ position: "absolute", inset: 0 }}
        dpr={shadows ? [1, 1.35] : 1} shadows={shadows ? BALANCED_SHADOWS : false} frameloop="demand"
        gl={RENDERER_OPTIONS}>
        <ContextLifecycle onLostChange={onLostChange} />
        <hemisphereLight args={["#f7f6ff", "#c6b6a8", 1.85]} />
        <directionalLight color="#fff5e8" intensity={2.05} position={[-7, 12, 8]} castShadow={shadows}
          shadow-mapSize={[1024, 1024]} shadow-camera-left={-16} shadow-camera-right={16}
          shadow-camera-top={15} shadow-camera-bottom={-15} shadow-normalBias={0.035} />
        <CameraRig controlRef={controlRef} rotate={rotate} />
        <IdleClock motion={motion} people={people} statuses={statuses} />
        <ProjectLabels labels={labels} labelNodes={labelNodes} positions={positions}
          selectedAgent={selectedAgent} statuses={statuses} />
        <OfficeFurniture />
        {characters.map((spot, ordinal) => {
          if (!spot.agent) return null
          const status = statuses.get(spot.agent.id)
          return (
            <group key={spot.agent.id}>
              <Workstation spot={spot} running={status === "running"} />
              <Suspense fallback={null}>
                <OfficeCharacter spot={spot} ordinal={ordinal} status={status} selected={selectedAgent === spot.agent.id}
                  onSelect={onSelectAgent} motion={motion} positions={positions} people={people}
                  supervisorPhase={spot.agent.id === "supervisor" ? supervisorPose(run) : undefined} />
              </Suspense>
            </group>
          )
        })}
      </Canvas>
      <AssetLoading />
    </>
  )
}
