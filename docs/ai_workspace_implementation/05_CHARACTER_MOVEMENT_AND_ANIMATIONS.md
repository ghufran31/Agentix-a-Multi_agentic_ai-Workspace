# Character movement and animations

The Living Office uses the four existing Quaternius CC0 rigged GLBs for all
seven agents. The files contain no clips. No new model, texture, or runtime
dependency was added. See [model sources and licensing](02_LIVING_AI_OFFICE.md#characters-and-licensing).

## Implementation

| Module | Responsibility |
| --- | --- |
| `officeClips.js` | Generates and caches Three.js skeletal clips per source GLB. Each character has its own mixer and skeleton. |
| `officeMotion.js` | Tracks idle timing, protected walking paths, speed, orientation, and chair docking. |
| `OfficeCharacter.jsx` | Blends clips, updates character transforms, and reacts to shared task status. |
| `OfficeScene.jsx` | Projects moving name tags and requests idle frames without a continuous idle render loop. |

The reusable states are standing idle, walk, sit down, seated idle, typing,
and stand up. An additional seated reading pose represents approval waits.
Clips crossfade over 130–160 ms. A two-bone leg solve controls ankle height and
forward placement. On straight segments, the planted foot moves backward
relative to the skeleton at the same rate the character advances. Separate
swing phases lift the shoes. Playback scales with travel speed. Sit and stand
clips move the hips while the shoes stay near the floor.

## Movement and task synchronization

Each desk has an exclusive side route with a chair-front alignment point.
Idle characters draw different delays, distances along the free aisle, and
pause durations. Disjoint routes prevent agents from crossing one another.
The layout accounts for workstation footprints and the Supervisor's glass
cabin. An assigned agent breaks its idle activity, reverses along its own
route if needed, faces the desk, and sits before typing. Completed work
returns the character to seated idle. If a short task finishes before the
animation catches up, the character still finishes returning and takes the
seated idle pose. The Supervisor, timeline, and chat never wait for animation.

The controller operates on refs inside the frame loop, so movement does not
update React state on every frame. The scene renders on demand. An idle timer
checks for new departures, and active motion requests animation frames.
Reduced motion freezes the current pose in place and resumes from that
position when re-enabled. Existing camera and efficient-rendering controls
are available.

## Verification and limits

- All 19 frontend tests passed. Route tests cover seven agents together,
  workstation clearance, parallel travel, bounded speed, interrupted travel,
  and seated arrival. The rig test checks all four actual GLBs, clip sharing,
  planted foot motion, swing lift, and sit/stand hip and ankle positions.
- In the local browser, all seven walked and were observed sitting down.
  Five were observed walking simultaneously in a clean run. Starting the
  Flutter demo while Project was walking produced the parallel branch and
  all four completed tasks. Project returned to seated idle. Reduced motion
  held the projected positions. The clean preview reported no console errors.
- Production build, lint, and Git whitespace checks completed. Existing
  application lint and build warnings remain. Performance was checked
  interactively. No formal frame-rate benchmark across hardware was run.
- Routes apply to the authored office layout. They do not discover paths
  dynamically around moved furniture. The procedural clips use simplified
  foot placement at turns and during blends. No imported mocap was used.

Open the local `/agents` preview and watch the office for several seconds.
Use **Restart demo** while the characters are walking to see task dispatch
and the return-to-desk behavior.

## Idle visits

The office chooses one shared visit at a time from available activities. Research
and RAG sit at separate meeting chairs and alternate gestures and nods. Matching
visits the coffee counter and lifts a mug. Gmail and Matching can share the
sofa in separate seats and take turns gesturing. Visits
reuse designated paths and participants, while other idle characters can still
walk their workstation aisles or move casually at their desks.

The motion controller checks spacing before each step and reserves visit
participants until they return to their own desks. An assigned task interrupts
the visit and agents stand up before walking back. Execution runs independently.
Existing run events
drive the Supervisor's planning and coordination poses, typing, and waiting
poses. Idle activity is silent and local to the scene.

Browser verification showed both meeting gestures, the coffee and lounge
arrivals, and both attendees returning to their chairs when the demo was
started mid-meeting. All four demo tasks completed. An expanded balanced-mode
view briefly showed a blank canvas. Reloading with Efficient rendering restored
the scene, and the final walkthrough reported no console errors.
