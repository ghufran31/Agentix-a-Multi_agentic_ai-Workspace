import { AnimationClip, QuaternionKeyframeTrack, Vector3, VectorKeyframeTrack } from "three"
import { composePose, makeRig, pointBone } from "./officeRig.js"
import { CHAIR_FRONT, SIT_TIME, STAND_TIME, STEP_CYCLE, WALK_SPEED } from "./officeMotion.js"
import { CHAIR_HEIGHT, SOFA_HEIGHT } from "./officeFurnitureLayout.js"

const cache = new WeakMap()
const SIDES = ["L", "R"]
const sole = 0.025
const smooth = (value) => value * value * (3 - 2 * value)

function legLengths(rig, side) {
  const position = (name) => rig.bones.get(`${name}.${side}`).bone.getWorldPosition(new Vector3())
  const hip = position("UpperLeg")
  const knee = position("LowerLeg")
  return [hip.distanceTo(knee), knee.distanceTo(position("Foot"))]
}

function plantFoot(rig, side, lengths, height, forward) {
  const hip = rig.bones.get(`UpperLeg.${side}`).bone.getWorldPosition(rig.hip)
  const [thigh, shin] = lengths
  const y = height - hip.y
  const z = forward - hip.z
  const reach = Math.max(0.12, Math.min(thigh + shin - 0.0001, Math.hypot(y, z)))
  const angle = Math.atan2(z, -y)
  const bend = Math.acos(Math.min(1, (reach ** 2 + thigh ** 2 - shin ** 2) / (2 * reach * thigh)))
  const kneeY = -Math.cos(angle + bend) * thigh
  const kneeZ = Math.sin(angle + bend) * thigh
  pointBone(rig, `UpperLeg.${side}`, 0, kneeY, kneeZ)
  pointBone(rig, `LowerLeg.${side}`, 0, y - kneeY, z - kneeZ)
  const foot = rig.bones.get(`Foot.${side}`)
  foot.bone.parent.getWorldQuaternion(rig.parent).invert()
  foot.bone.quaternion.copy(rig.parent).multiply(foot.world)
}

function sample(rig, lengths, name, ratio, seconds) {
  const walking = name === "walk"
  const stride = STEP_CYCLE * WALK_SPEED * 0.62
  const rising = name === "standingUp" || name === "sofaRise"
  const transition = rising || name === "sittingDown" || name === "sofaSit"
  const planning = name === "planning"
  const coordinating = name === "coordinating"
  const casual = name === "casual"
  const sofa = name.startsWith("sofa")
  const socialSeat = name.startsWith("meeting") || (sofa && !transition)
  const seat = socialSeat || name === "seated" || name === "typing" || name === "reading" || planning || coordinating || casual
  const seatedness = seat ? 1 : transition ? smooth(rising ? 1 - ratio : ratio) : 0
  const wave = walking ? Math.cos(ratio * 2 * Math.PI) : 0
  const beat = Math.sin(ratio * 2 * Math.PI)
  const speaking = name === "talk" ? Math.sin(Math.PI * ratio) ** 2 : 0
  const sip = name === "sip" ? smooth(Math.min(1, ratio * 4, (1 - ratio) * 3)) : 0
  const hipHeight = (sofa ? SOFA_HEIGHT : CHAIR_HEIGHT) + 0.04
  rig.scene.position.set(0, (hipHeight - rig.hipHeight) * seatedness
    - (walking ? 0.046 + 0.019 * Math.cos(ratio * 4 * Math.PI) : 0.008 * (1 - seatedness)),
  -CHAIR_FRONT * seatedness)
  for (const { bone, local } of rig.bones.values()) bone.quaternion.copy(local)
  if (seat) {
    composePose(rig, name === "typing" || coordinating ? "working" : name === "reading" || planning ? "reading" : "idle", seconds)
    if (socialSeat) {
      const gesture = name.endsWith("Talk") ? Math.sin(Math.PI * ratio) ** 2 : 0
      const head = rig.bones.get("Head").bone
      const chest = rig.bones.get("Chest").bone
      head.rotateY((sofa ? 0.20 : 0.11) * beat)
      head.rotateX((1 - Math.cos(ratio * 2 * Math.PI)) * (gesture ? 0.022 : 0.045))
      chest.rotateX(sofa ? -0.065 : 0.04 * gesture)
      for (const [index, side] of SIDES.entries()) {
        const sign = index === 0 ? 1 : -1
        const lift = side === "R" ? gesture : gesture * 0.22
        pointBone(rig, `UpperArm.${side}`, sign * (0.14 + lift * 0.13), -1, 0.17 + lift * 0.23)
        pointBone(rig, `LowerArm.${side}`, -sign * (0.18 - lift * 0.43), -0.32 + lift, 1)
        pointBone(rig, `Hand.${side}`, -sign * 0.08, -0.21 + lift * 0.5, 1)
      }
    }
    if (planning || coordinating || casual) {
      const head = rig.bones.get("Head").bone
      head.rotateY(beat * (casual ? 0.14 : 0.10))
      head.rotateX(Math.cos(ratio * 2 * Math.PI) * 0.035)
    }
  } else {
    for (const [index, side] of SIDES.entries()) {
      const sign = index === 0 ? 1 : -1
      const gesture = side === "R" ? speaking : speaking * 0.35
      const drink = side === "R" ? sip : 0
      pointBone(rig, `UpperArm.${side}`, sign * (0.13 + gesture * 0.12), -1 + drink * 0.6, -sign * wave * 0.29 + seatedness * 0.24 + gesture * 0.32 + drink * 0.45)
      pointBone(rig, `LowerArm.${side}`, -sign * (0.09 + drink * 0.59), -1 + seatedness * 0.65 + gesture * 1.18 + drink * 2.6, 0.22 + seatedness * 0.72 + gesture * 0.52 - drink * 0.32)
      pointBone(rig, `Hand.${side}`, 0, -1 + seatedness * 0.75 + gesture * 0.95 + drink * 2, 0.12 + seatedness * 0.75 + gesture * 0.55)
    }
    const { bone: chest } = rig.bones.get("Chest")
    chest.rotateX(transition ? Math.sin(ratio * Math.PI) * 0.19 : 0.025 + (name === "stand" ? Math.sin(ratio * 2 * Math.PI) * 0.018 : 0))
    chest.rotateY(wave * 0.04)
    const head = rig.bones.get("Head").bone
    if (name === "talk") head.rotateX(beat * speaking * 0.09)
    if (name === "listen") head.rotateX((1 - Math.cos(ratio * 2 * Math.PI)) * 0.055)
    if (name === "sip") head.rotateX(-sip * 0.12)
  }
  for (const [index, side] of SIDES.entries()) {
    const phase = (ratio + index * 0.5) % 1
    const stance = phase < 0.62
    const swing = (phase - 0.62) / 0.38
    const travel = stance ? 0.5 - phase / 0.62 : -0.5 + smooth(swing)
    const lift = !walking || stance ? 0 : Math.sin(Math.PI * swing) * 0.105
    plantFoot(rig, side, lengths[index], sole + lift, 0.07 + (walking ? stride * travel : 0))
  }
}

export function officeClips(source) {
  if (cache.has(source)) return cache.get(source)
  const rig = makeRig(source)
  rig.hip = new Vector3()
  const lengths = SIDES.map(side => legLengths(rig, side))
  const clips = {}
  for (const [name, duration] of Object.entries({
    walk: STEP_CYCLE, stand: 2.4, standingUp: STAND_TIME, sittingDown: SIT_TIME,
    seated: 0.5, typing: Math.PI, reading: 0.5, talk: 2, listen: 2,
    casual: 4, planning: 3.6, coordinating: Math.PI, sip: 3.2,
    meetingTalk: 2.4, meetingListen: 2.4, sofaRelax: 3.4, sofaTalk: 2.4,
    sofaSit: SIT_TIME, sofaRise: STAND_TIME,
  })) {
    const times = []
    const positions = []
    const rotations = [...rig.bones.values()].map(({ bone }) => ({ bone, values: [] }))
    const frames = Math.ceil(duration * 30)
    for (let frame = 0; frame <= frames; frame++) {
      const ratio = frame / frames
      sample(rig, lengths, name, ratio, ratio * duration)
      times.push(ratio * duration)
      positions.push(...rig.scene.position.toArray())
      for (const { bone, values } of rotations) values.push(...bone.quaternion.toArray())
    }
    clips[name] = new AnimationClip(name, duration, [
      new VectorKeyframeTrack(".position", times, positions),
      ...rotations.map(({ bone, values }) => new QuaternionKeyframeTrack(`${bone.name}.quaternion`, times, values)),
    ])
  }
  rig.scene.traverse(object => { if (object.isSkinnedMesh) object.skeleton.dispose() })
  cache.set(source, clips)
  return clips
}
