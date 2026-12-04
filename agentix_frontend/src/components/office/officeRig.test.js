import test from "node:test"
import assert from "node:assert/strict"
import { readFile } from "node:fs/promises"
import { AnimationMixer, Box3, CylinderGeometry, Group, Mesh, Vector3 } from "three"
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js"
import { composePose, handAttachmentScale, makeRig } from "./officeRig.js"
import { officeClips } from "./officeClips.js"
import { STEP_CYCLE, WALK_SPEED } from "./officeMotion.js"
import { CHAIR_HEIGHT, SOFA_HEIGHT } from "./officeFurnitureLayout.js"

test("local office character GLBs bind their seated and working poses", async () => {
  // The Node loader only needs image dimensions for this geometry and skeleton check.
  globalThis.self = globalThis
  globalThis.createImageBitmap = async () => ({ width: 1, height: 1 })
  for (const name of ["suit", "casual", "formal", "creative"]) {
    const file = await readFile(new URL(`../../../public/office/${name}.glb`, import.meta.url))
    const data = file.buffer.slice(file.byteOffset, file.byteOffset + file.byteLength)
    const asset = await new GLTFLoader().parseAsync(data, "")
    assert.equal(asset.animations.length, 0, name)
    const rig = makeRig(asset.scene)
    assert.equal(rig.bones.size, 14, name)
    composePose(rig, "idle", 0)
    const hip = rig.bones.get("UpperLeg.L").bone.getWorldPosition(new Vector3())
    const knee = rig.bones.get("LowerLeg.L").bone.getWorldPosition(new Vector3())
    assert.ok(Math.abs(hip.y - 0.63) < 0.001, name)
    assert.ok(knee.z > hip.z + 0.2, name)
    const hand = rig.bones.get("Hand.L").bone.quaternion.clone()
    composePose(rig, "working", 1)
    assert.ok(hand.angleTo(rig.bones.get("Hand.L").bone.quaternion) > 0.03, name)

    const mixer = new AnimationMixer(rig.scene)
    const clips = officeClips(asset.scene)
    assert.equal(officeClips(asset.scene), clips, name)
    for (const [clip, joint] of [[clips.talk, "LowerArm.R"], [clips.listen, "Head"]]) {
      mixer.clipAction(clip).play()
      mixer.setTime(0)
      const jointRotation = rig.bones.get(joint).bone.quaternion.clone()
      mixer.setTime(clip.duration / 2)
      assert.ok(jointRotation.angleTo(rig.bones.get(joint).bone.quaternion) > 0.08, `${name} ${clip.name}`)
      mixer.stopAllAction()
    }
    const ankle = rig.bones.get("Foot.L").bone
    for (const [clip, cushion] of [[clips.meetingTalk, CHAIR_HEIGHT], [clips.meetingListen, CHAIR_HEIGHT],
      [clips.sofaTalk, SOFA_HEIGHT], [clips.sofaRelax, SOFA_HEIGHT]]) {
      mixer.clipAction(clip).play()
      mixer.setTime(clip.duration / 2)
      const hip = rig.bones.get("UpperLeg.L").bone.getWorldPosition(new Vector3())
      assert.ok(Math.abs(hip.y - cushion - 0.04) < 0.02, clip.name)
      assert.ok(Math.abs(ankle.getWorldPosition(new Vector3()).y - 0.025) < 0.025, clip.name)
      mixer.stopAllAction()
    }

    mixer.clipAction(clips.walk).play()
    mixer.setTime(STEP_CYCLE * 0.1)
    const first = ankle.getWorldPosition(new Vector3())
    mixer.setTime(STEP_CYCLE * 0.45)
    const last = ankle.getWorldPosition(new Vector3())
    assert.ok(Math.abs(first.y - 0.025) < 0.025, `${name} first heel at ${first.y}`)
    assert.ok(Math.abs(last.y - 0.025) < 0.025, `${name} last heel at ${last.y}`)
    assert.ok(Math.abs(first.z - last.z - STEP_CYCLE * WALK_SPEED * 0.35) < 0.04, name)
    mixer.setTime(STEP_CYCLE * 0.8)
    assert.ok(ankle.getWorldPosition(new Vector3()).y > 0.09, `${name} swing lifts the shoe`)

    mixer.stopAllAction()
    for (const [clip, rises] of [[clips.standingUp, true], [clips.sittingDown, false]]) {
      mixer.clipAction(clip).play()
      mixer.setTime(0)
      const start = rig.scene.position.y
      mixer.setTime(clip.duration * 0.999)
      assert.ok((rig.scene.position.y - start) * (rises ? 1 : -1) > 0.3, name)
      assert.ok(Math.abs(ankle.getWorldPosition(new Vector3()).y - 0.025) < 0.025, name)
      mixer.stopAllAction()
    }

    const character = new Group()
    character.position.set(7.25, 0, -3.9)
    character.rotation.y = Math.PI
    character.add(rig.scene)
    const handBone = rig.bones.get("Hand.R").bone
    const pivot = new Group()
    pivot.scale.copy(handAttachmentScale(handBone))
    const mug = new Mesh(new CylinderGeometry(0.044, 0.037, 0.09, 10))
    mug.position.set(0, 0.08, 0.035)
    mug.rotation.x = Math.PI / 2
    handBone.add(pivot)
    pivot.add(mug)
    for (const clip of Object.values(clips)) {
      mixer.clipAction(clip).play()
      for (const fraction of [0, 0.25, 0.5, 0.75]) {
        mixer.setTime(clip.duration * fraction)
        character.updateMatrixWorld(true)
        const label = `${name} ${clip.name} at ${fraction}`
        const body = new Box3().setFromObject(rig.scene, true)
        assert.ok(body.max.y < 2.3 && body.min.y > -0.2, label)
        assert.ok(body.min.x > 6.25 && body.max.x < 8.25 && body.min.z > -4.9 && body.max.z < -2.9, label)
        const hand = handBone.getWorldPosition(new Vector3())
        const mugPosition = mug.getWorldPosition(new Vector3())
        assert.ok(Math.abs(hand.distanceTo(mugPosition) - Math.hypot(0.08, 0.035)) < 0.001, label)
        const mugSize = new Box3().setFromObject(mug, true).getSize(new Vector3())
        assert.ok(Math.max(...mugSize.toArray()) < 0.16, label)
      }
      mixer.stopAllAction()
    }
    mug.geometry.dispose()
  }
})
