# Living AI Office

The Living Office is an interactive React Three Fiber scene. The larger
Three.js subtree and GLB models load on entry to the office, with a loading
indicator while characters arrive. The stage uses an orthographic camera,
warm timber flooring, glass partitions and windows, seven occupied workstations,
four reserved desks, a meeting room, shelving, a coffee bar, plants and a lounge.
Office furniture and architecture are original procedural geometry.

## Controls and shared state

- Zoom, four directional pan controls, camera reset and full screen are
  accessible from the office. Optional rotation is in Office settings.
- Select a character or its projected name tag to inspect the specialist's
  role, task, activity, status and latest demonstration result. The small-screen
  roster provides an alternate selection control.
- Occupied desks correspond to Supervisor, Database, Project, Employee Matching,
  Research, RAG and Gmail. Task Management, Calendar, Document Generation and
  Presentation are represented only by empty reserved desks.
- The office derives character poses and monitor activity from the same run
  data as Supervisor Chat and the execution timeline. Parallel active agents
  respond independently. Waiting approvals use a reading pose. Running agents
  return to their assigned desks and type after sitting down.
- When WebGL 2 or the scene is unavailable, a roster remains usable alongside
  chat and the timeline.

## Characters and licensing

The downloaded, locally bundled GLBs are redistributable CC0 1.0 assets by
Quaternius. Four source files total about 3.2 MB and are reused across the seven
agents. Files retain their upstream textures and skinning. Three.js clones the
skeleton per agent so animated joints remain independent.

| Local file | Upstream asset |
| --- | --- |
| public/office/suit.glb | Modular Men, Suit |
| public/office/creative.glb | Modular Men, Casual2 |
| public/office/casual.glb | Modular Women, Casual |
| public/office/formal.glb | Modular Women, Formal |

Upstream [Modular Men](https://quaternius.com/packs/ultimatemodularcharacters.html)
and [Modular Women](https://quaternius.com/packs/ultimatemodularwomen.html).
The converted GLBs are from the [public showcase mirror and its license
inventory](https://github.com/trebeljahr/quaternius-showcase/blob/main/LICENSES.md).
See the [CC0 1.0 dedication](https://creativecommons.org/publicdomain/zero/1.0/).

## Animation and rendering limits

The four GLBs contain skeletons and no animation clips. Agentix builds original
skeletal walking, standing, sitting, typing, and reading clips for those rigs.
Idle agents can walk along separate paths beside their desks. For route geometry,
verification, and movement limitations, see
[character movement and animations](05_CHARACTER_MOVEMENT_AND_ANIMATIONS.md).

The scene has roughly 44,000 character triangles before furniture. Balanced
rendering caps the device pixel ratio at 1.35 and uses a 1024-square shadow map.
Efficient rendering uses device pixel ratio 1 without real-time shadow maps.
Both modes use the same WebGL renderer and switch only pixel ratio and PCF
shadows. The office reports a lost context while keeping chat and the agent
roster available. It redraws automatically on restoration or can restart the
3D view from the recovery panel. Browser checks forced real context loss and
confirmed restoration on the same canvas in both modes.
Rendering happens on demand when idle or reduced motion is selected. Reduced
motion defaults to the browser accessibility preference. A formal frame-rate
benchmark across laptop hardware remains outside this verification.

The automated rig test loads all four bundled GLBs with Three.js, checks the
rebinding of each bone, verifies the seated hip and knee geometry, and confirms
the hand rotates between seated and work poses.
