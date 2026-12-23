# Ground response · F-5E 49

The geometry and source solvers already support independent compression, opposite loads on the mains, body roll, pitch, steering and tyre contact. The aircraft-only GLB contains the nodes, hinges and shape targets. A simulator must supply changing ground state and update the rig. A rigid-body collider by itself will leave the struts at their imported positions.

## What the films show

[Ground turn](_renders/acceptance-c96d1d1a2c-glazing/F5E-Director-v8/F5E-49-Ground-Turn-v8.mp4) uses a flat surface and constant loaded radii. “Straighten and stop” straightens the nose wheel and reduces the prescribed speed. Its eight tracks carry root translation and heading, nose yaw, the three hub angles and both taxi lamp angles. There is no cornering roll or braking dive in this demonstration.

[Primary motion](_renders/acceptance-c96d1d1a2c-glazing/F5E-Director-v8/F-5E-1986-Exterior-Motion-v8.glb) at 40.23–43.33 seconds shows staggered contact, compression and rebound. Each main and the nose have independent stroke, torque links, hose paths and tyre shape. The body settles against the three contact positions. The 330.2 mm hike telescope is a separate input above the steering fork.

### Reading tyre motion in UE

[Contact at all three wheels](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Technical/Tyre-contact.png) shows the approach, initial touch, take-up and loaded footprint. The [nose view](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Technical/Tyre-retest.png) compares two replays of the same motion file in UE. In the first replay the tyre stays flattened before contact. Each imported mesh has its own generated morph name. Passing `Airborne` to the component returned the requested number without affecting the visible shape.

Bind by source node and target index. Confirm the imported target actually contains vertex data. In this offscreen editor, force the component to evaluate new weights before capture. The [editor code](deformation.py) and [projected silhouette test](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Technical/footprint.json) show the mapping and the result. In a running simulation use the normal skeletal update and verify the shape on screen. The GLB defines position and normal deltas for loaded to airborne. Spring rates, damping, evolving load and lateral tyre deformation are separate concerns.

## Displacement tests on the aircraft-only export

I reimported the bare aircraft in Blender and used the same source rig as the primary export. Each test sweeps from nominal static load to a prescribed pose and back in 49 samples. The table gives the peak commanded strut displacements along their own axes. Positive means compression. Positive bank means starboard down. The terrain test raises the starboard support by 40 mm under that wheel only.

| Pose | Steering | Nose, mm | Port, mm | Starboard, mm | Nose up | Bank |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Left turn | +12° | 0 | −6.89 | 31.80 | +0.132° | +0.561° |
| Right turn | −12° | 0 | 31.80 | −6.89 | +0.132° | −0.561° |
| Braking | 0° | 40.30 | −6.36 | −6.36 | −0.516° | 0° |
| Starboard rise | 0° | 0 | 0 | 27.56 | −0.075° | −0.203° |

The [measurements](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Technical/response.json) cover all 196 poses. The maximum absolute tread-to-support discrepancy is 0.00076 mm. The [test](response.py) checks the scissor solution, fixed total hose lengths and 37,240 selected tyre, door, gear and scissor comparisons. No unintended interference appeared. These are geometry probes. The angles depend on the assumed displacements. They are unsuitable for estimating suspension stiffness, loads or handling.

## Suggested runtime connection

This is an animation handoff. It makes no change to a Track A interface.

| Source of state | Visual mapping |
| --- | --- |
| Aircraft motion and attitude | Apply the simulation's one body transform to `F5E_1986`. Acceleration, braking and lateral load transfer act through vehicle mass, inertia and tyre forces. When the solver owns pitch, roll and heave, omit the three-point fixture alignment and any additional cosmetic lean. |
| Wheel-height samples, contact, spring travel and damper rate | Drive `Stroke_Nose`, `Stroke_Main_L` and `Stroke_Main_R` in their local axes. A bump under a single wheel can compress that leg before the body responds. Allow unloading, droop and loss of contact. |
| Current linkage geometry | Place the bushing pivots, solve both halves of each scissor and a fixed-length flex run between swages. Use the [source solver](suspension.py) as the geometric reference. Preserve the parent transforms. |
| Local ground normal, contact load and wheel travel | Orient each stationary tyre footprint to the contact normal and blend the `Airborne` target towards the round free shape as load comes off. Rotate the wheel with the appropriate signed travel and slip. The current tyre has a loaded-to-round range. A load-calibrated sidewall law would require additional work. |
| Hike and steering commands | Keep the hike stages and steering yaw independent of the stroke channels. Apply the downlock, right-main contact and steering availability rules. Inhibit powered steering after alternate extension. |

The scripted displacement cases are diagnostic. Live tyre forces, suspension spring and damping constants, friction, braking torque, runway input, sideslip, steering limits and response at speed remain simulation work. Validate eventual coupling with asymmetric bumps, braking on uneven pavement, loaded turns in both directions and rebound after touchdown.
