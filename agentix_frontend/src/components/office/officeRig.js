import { PropertyBinding, Quaternion, Vector3 } from "three"
import { clone } from "three/addons/utils/SkeletonUtils.js"

const UP = new Vector3(0, 1, 0)
const BONE_NAMES = ["UpperLeg", "LowerLeg", "Foot", "UpperArm", "LowerArm", "Hand"]
  .flatMap(name => ["L", "R"].map(side => `${name}.${side}`))
  .concat(["Head", "Chest"])

export function makeRig(source) {
  const scene = clone(source)
  scene.updateMatrixWorld(true)
  const bones = new Map(BONE_NAMES.flatMap(name => {
    const bone = scene.getObjectByName(PropertyBinding.sanitizeNodeName(name))
    return bone ? [[name, {
      bone, local: bone.quaternion.clone(), world: bone.getWorldQuaternion(new Quaternion()),
    }]] : []
  }))
  const hipHeight = bones.get("UpperLeg.L")?.bone.getWorldPosition(new Vector3()).y ?? 0.9
  scene.position.y = 0.63 - hipHeight
  return { scene, bones, hipHeight, aim: new Vector3(), initial: new Vector3(), parent: new Quaternion(), delta: new Quaternion() }
}

export function handAttachmentScale(hand) {
  // The GLB skeleton uses different units from the scene geometry.
  const scale = hand.getWorldScale(new Vector3())
  return scale.set(1 / scale.x, 1 / scale.y, 1 / scale.z)
}

export function pointBone(rig, name, x, y, z) {
  const entry = rig.bones.get(name)
  if (!entry) return
  const { bone, local } = entry
  bone.parent.getWorldQuaternion(rig.parent).invert()
  rig.aim.set(x, y, z).normalize().applyQuaternion(rig.parent)
  rig.initial.copy(UP).applyQuaternion(local)
  rig.delta.setFromUnitVectors(rig.initial, rig.aim)
  bone.quaternion.copy(rig.delta).multiply(local)
}

export function composePose(rig, phase, time) {
  const reading = phase === "reading"
  const working = phase === "working"
  const typing = working ? Math.sin(time * 12) * 0.08 : 0
  for (const [side, sign] of [["L", 1], ["R", -1]]) {
    pointBone(rig, `UpperLeg.${side}`, sign * 0.12, -0.06, 1)
    pointBone(rig, `LowerLeg.${side}`, sign * 0.01, -1, 0.04)
    const foot = rig.bones.get(`Foot.${side}`)
    if (foot) {
      foot.bone.parent.getWorldQuaternion(rig.parent).invert()
      foot.bone.quaternion.copy(rig.parent).multiply(foot.world)
    }
    pointBone(rig, `UpperArm.${side}`, sign * 0.17, -1, working ? 0.46 : 0.31)
    pointBone(rig, `LowerArm.${side}`, -sign * 0.23, reading ? 0.4 : -0.08, 1)
    pointBone(rig, `Hand.${side}`, -sign * 0.10, typing * sign - 0.12, 1)
  }
  const head = rig.bones.get("Head")
  if (head) {
    head.bone.quaternion.copy(head.local)
    head.bone.rotateX(reading ? 0.19 : working ? 0.03 : 0.07)
    if (working) head.bone.rotateY(Math.sin(time * 1.25) * 0.035)
  }
  const chest = rig.bones.get("Chest")
  if (chest) {
    chest.bone.quaternion.copy(chest.local)
    chest.bone.rotateX((working ? 0.035 : 0.015) + (working ? Math.sin(time * 2) * 0.012 : 0))
  }
}
