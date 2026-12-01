import { useEffect, useMemo, useRef } from "react"
import { useGLTF } from "@react-three/drei"
import { useFrame, useThree } from "@react-three/fiber"
import { AnimationMixer, LoopOnce } from "three"
import { officeClips } from "./officeClips"
import { characterClip, CHAIR_FRONT, makePedestrian, stepPedestrian, WALK_SPEED } from "./officeMotion"
import { makeRig } from "./officeRig"
import { statusColor } from "./officeState"
import { workStatuses } from "./officeSocial"

function makePlayback(source) {
  const { scene } = makeRig(source)
  const mixer = new AnimationMixer(scene)
  const actions = Object.fromEntries(Object.entries(officeClips(source)).map(([name, clip]) => {
    const action = mixer.clipAction(clip)
    if (name === "standingUp" || name === "sittingDown") {
      action.setLoop(LoopOnce, 1)
      action.clampWhenFinished = true
    }
    return [name, action]
  }))
  return { scene, mixer, actions }
}

function selectClip(playback, animation, clip, reduced) {
  if (animation.current === clip) return
  const previous = playback.actions[animation.current]
  const next = playback.actions[clip].reset().setEffectiveWeight(1).setEffectiveTimeScale(1).play()
  if (previous && !reduced) {
    const duration = clip === "walk" || animation.current === "walk" ? 0.13 : 0.16
    previous.crossFadeTo(next, duration, false)
    animation.fade = duration
  } else if (previous) previous.stop()
  animation.current = clip
}

export function OfficeCharacter({ spot, ordinal, status, selected, onSelect, motion, positions, people, social }) {
  const { scene } = useGLTF(`${import.meta.env.BASE_URL}office/${spot.model}.glb`)
  const playback = useMemo(() => makePlayback(scene), [scene])
  const animation = useRef({ current: null, fade: 0 })
  const group = useRef(null)
  const pedestrian = useRef(null)
  const label = useRef({ position: [spot.x, 2.08, spot.z], pose: "seated" })
  const invalidate = useThree(state => state.invalidate)

  useEffect(() => {
    playback.scene.traverse(node => {
      if (node.isSkinnedMesh) {
        node.castShadow = true
        node.frustumCulled = false
      }
    })
    return () => {
      playback.mixer.stopAllAction()
      animation.current = { current: null, fade: 0 }
      playback.scene.traverse(node => { if (node.isSkinnedMesh) node.skeleton.dispose() })
    }
  }, [playback])

  useEffect(() => {
    const person = makePedestrian({ x: spot.x, z: spot.z }, ordinal)
    const id = spot.agent.id
    const registry = people.current
    pedestrian.current = person
    registry.set(id, person)
    selectClip(playback, animation.current, "seated", true)
    playback.mixer.update(0)
    invalidate()
    return () => registry.delete(id)
  }, [spot.x, spot.z, spot.agent.id, ordinal, playback, invalidate, people])

  useEffect(() => {
    positions.current.set(spot.agent.id, label.current)
    const registry = positions.current
    const id = spot.agent.id
    return () => registry.delete(id)
  }, [positions, spot.agent.id])

  useEffect(() => { invalidate() }, [status, motion, invalidate])

  useFrame((_, delta) => {
    const person = pedestrian.current
    if (!person || !group.current) return
    const resting = person.state === "seated" || person.state === "paused"
    const dt = Math.min(delta, 0.06)
    const dock = workStatuses.has(status) || (social.current.hold && !person.visit)
    if (motion) stepPedestrian(person, resting ? Math.min(delta, 0.25) : dt, dock)
    const current = animation.current
    const clip = !motion && person.state !== "seated" ? current.current : characterClip(person, status)
    selectClip(playback, current, clip, !motion)
    if (clip === "walk") playback.actions.walk.setEffectiveTimeScale(person.pace / WALK_SPEED)
    playback.mixer.update(motion ? dt : 0)
    current.fade = Math.max(0, current.fade - dt)
    group.current.position.set(person.x, 0, person.z)
    group.current.rotation.y = person.yaw
    const position = label.current.position
    label.current.pose = clip
    position[0] = person.x + Math.sin(person.yaw) * playback.scene.position.z
    position[1] = 2.08 + (person.state === "seated" ? 0 : Math.max(0, 0.33 + playback.scene.position.y))
    position[2] = person.z + Math.cos(person.yaw) * playback.scene.position.z
    if (motion && (current.fade > 0 || person.state !== "seated" || clip === "typing")) invalidate()
  }, -1)

  return (
    <>
      <group ref={group} position={[spot.x, 0, spot.z + CHAIR_FRONT]}>
        <primitive object={playback.scene} onClick={event => { event.stopPropagation(); onSelect(spot.agent.id) }} />
        {selected && <mesh position={[0, 0.045, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <ringGeometry args={[0.38, 0.46, 32]} />
          <meshBasicMaterial color="#7563e8" toneMapped={false} />
        </mesh>}
      </group>
      <mesh position={[spot.x, 0.035, spot.z]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[selected ? 0.52 : 0.53, 0.59, 24]} />
        <meshBasicMaterial color={statusColor(status)} transparent opacity={selected ? 1 : 0.45} />
      </mesh>
    </>
  )
}
