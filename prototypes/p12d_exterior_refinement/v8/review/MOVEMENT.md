# Playback guide · F-5E 49

Use a local player with frame advance. Start at normal speed and replay at 0.25×. All four films are silent 1920 × 1080 H.264 at 30 frames per second. Disable motion smoothing. The [chapter index](CHAPTERS.md) lists the first frame of each cut. The [camera paths](movements.json) give the frame counts, shot times and camera parameters.

## Which clock to use

| File | Duration | Reading the time |
| --- | ---: | --- |
| [Aircraft in motion](F5E-49-v8.mp4) | 3 min 54.57 s | The first 19 s introduce the aircraft. From 19 to 137 s the source runs continuously at 1×. Subtract 19 s from the film time. The remaining shots revisit individual actions at the rates on screen. |
| [Four views](F5E-49-four-views-v8.mp4) | 1 min 58 s | The source starts at zero. All four cameras share a clock. Port and starboard are above, underside and aft or overhead below. Each quadrant is 960 × 540. |
| [Surface study](F5E-49-Surfaces-v8.mp4) | 37.50 s | Nine camera moves around held poses. The chapter index gives the source pose, distance and lighting for each. |
| [Ground turn](F5E-49-Ground-Turn-v8.mp4) | 32 s | A separate 16 s clip runs twice. The first view is fixed. The second follows the airframe, nose wheel, main wheels and departure. Subtract 16 s for the second pass. |

A frame in a continuous shot samples its start time plus the frame offset times the displayed rate divided by 30. Cut points are rounded to frames. For slower inspection of the original motion, load the [primary GLB](F-5E-1986-Exterior-Motion-v8.glb) or the [ground turn GLB](F-5E-1986-Ground-Turn-v8.glb). Both contain one animation. Both were sampled at 60 Hz. Allow linear channel interpolation and quaternion rotation. Enable morph weights for the tyres. Each carcass mesh has one weight, at index 0. Some importers generate distinct names for these targets. Check each mesh’s own target name when replaying through an editor. Pause before the clip loops.

The main edit switches to ground air before the canopy seats. Use the half-speed heel and seal shot from film time 02:19:22 through 02:23:19 for the last part of closure. In the four-view film the first cut goes wide at 4.70 s. The canopy’s final movement overlaps the ground-air door opening by 0.30 s.

For a continuous view of the six gear doors, use the four-view film from 14.8 to 21.2 s and 33.8 to 40.1 s. The main edit cuts to other mechanisms during those intervals. For the additional sequences use 60.8 to 67.7 s and 74.8 to 105.3 s in the four-view film. Follow one leaf through the entire interval before changing quadrants.

## Primary source times

The clip groups separate mechanism demonstrations. It does not model a continuous sortie. Times below are in seconds on the **source** timeline.

| Seconds | Action to inspect |
| --- | --- |
| 0–5 | Parked, canopy lifting from 0.30, raised at 2.10, lowering from 3.15 and seated by 4.95. |
| 4.65–12.90 | Ground air door and coupling, taxi lights, independent auxiliary inlet banks, nozzle movement and slow compressor indexing. |
| 10.60–14.45 | Nose hike, hold and return to the ground attitude. |
| 15–21 | Normal retraction from the dehiked state. Follow the doors from rest, the wheel paths and the closed underside. |
| 19.85–22.40 | Upper gun deflectors and lower purge doors. Use 21 s to see both sides of the deck in separate views. |
| 21.70–34.25 | Pitch, rudder, incidence vane, roll reversal, leading and trailing flaps and speed brakes. |
| 34–40 | Normal extension. The lamp heads begin to move at 38.85. The first hook command follows at 39.45. |
| 40.23–44.20 | Port main, starboard main and nose touchdown, compression and recovery, landing to taxi lights, hook shoe and wheel rotation. |
| 44.20–46.96 | Inspection return of the hook and latch. |
| 46.82–53.62 | Chute attachment, catches, lid and pilot bundle. The bench reset draws the bundle back from 51.04. |
| 41.38–46.30 and 50.25–56.35 | A four-metre straight roll followed by reverse travel on the inspection fixture. The aircraft stays at the camera datum. |
| 56.64–60.45 | Steering sweep with the nose in its normal ground attitude. |
| 61.10–67.40 | Main-door ground service opening, hold and return. |
| 68.40–74.38 | Hike and steering with the nose raised. |
| 75–84 | Retraction from an initially hiked attitude, including the first three seconds of dehike. |
| 85–103 | Alternate extension. Observe door and steering states after the legs reach their stops. |
| 103.08–105 | Powered inspection reset. |
| 105.50–113.85 | Hike, second hook command at 108.35, dehike and runway contact. |
| 113.85–118 | Inspection return of the arm, catch and final hold. |

## Conditions and limits

The films use successive Unreal Engine 5.9 editor captures at specified source times. The film source in the manifest is the parked GLB. The still source is a separate inspection assembly with reference fixtures. The rig reads exported glTF channels, applies the relative transforms, ground path and tyre weights to the imported aircraft, then renders the scene. Camera cuts, labels and the four-view layout were assembled after capture. There are no generated intermediate views. Playback of the files does not measure the speed of a running game.

The editor supplies an angle-dependent glass material using the world-space view, surface normal, analytic sky, ground and lights. Through the open bow, the inner surface reflects an approximation of the apron and cockpit opening. The two 5 m daylight orbits and the sky-lit canopy cuts use an additional diffuse light at 14.8% of the key, as marked in the chapter index. The registered stills have their own recorded lighting. The editor also drives lamp emission, the fin beacon and two projected lights. The GLBs carry surface assignments and mechanical motion. A standalone viewer will give its own treatment to glass and lighting. The neutral ground and jointed pavement belong to the editor rig. For side, underside and some rear views the editor lowers the floor by 60 m to expose the parts. In the four-view film each camera is marked RAMP or FLOOR LOWERED. Use the rear RAMP view to judge runway contact. The other views share the same aircraft motion.

The dusk orbit spans a steady position-light selection and FLASH. In the detail sequence, compare both wingtip rails, the inlet light and a landing lamp at the times in the chapter index. From 8.70 to 13.70 s in the primary clip the inlet and white tail lights pulse, while auxiliary and fuselage lights remain steady. The 16 s ground turn uses a steady selection. Its runway is flat and the three struts hold their loaded ground positions. The straightening phase centres the nose wheel and brings the aircraft to rest. For the separate compression and rebound sequence use 40.23–43.33 s of the primary cycle. These demonstration rates and intensities are illustrative.

The removable hook safety pin and the ground-air fit gauge appear in selected stills only. The compartment is unoccupied. The slow rotor index, separate actuator requests, ground service exercise, loading, release and inspection resets illustrate ranges and sequences. They are independent of a live simulation. The shots marked TRAVEL CHECK follow the chute lid, packed pilot bundle and line guide. The rigid path holds at 0.88 m for inspection, then reverses for a housing reset. The clock does not represent operating RPM, flight or firing conditions, hydraulic loads or parachute inflation.

[Start here](START-HERE.md) · [Frame index](INDEX.md) · [Review form](REVIEW.md)
