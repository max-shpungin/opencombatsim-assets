# Creative director review · F-5E Tiger II

**Decision requested** — Would you accept this aircraft as the exterior master for the first marquee release of **a true AAA flight sim**? Decide whether to proceed to P-12e or hold the master for specific corrections. Give the animation a separate verdict.

This is the 1986 single-seat F-5E, 527th TFTAS, aircraft 49. Judge what a graphics-focused player would notice on the ramp, in a chase view and in a slow 1.5–8 m orbit. A recognisable outline alone is insufficient. The aircraft should survive a paused 5 m screenshot beside period photography.

## 1 · First impression

Open [the four views](First-look.png) before reading anyone else's findings. Spend ten seconds on each. Write down the **first detail that breaks the illusion** and the strongest feature worth protecting. Compare the [ramp](UE/stance.png), [rear quarter](UE/rear.png), [profile](UE/side.png) and [front](UE/front.png) at full size. Does it have the correct stance, mass and proportion, even without markings?

![First impression](First-look.png)

## 2 · Close inspection

Use [the complete aircraft](F-5E-1986-Whole-Aircraft-v7.glb) with playback paused for a free orbit. Start with [the detail board](Detail.png). The following 1920 × 1080 UE 5.9 editor frames are the visual authority. Inspect at normal framing first, then at 100%. Distinguish a persistent asset defect from a viewer or lighting difference. Record anything that needs another angle.

| Walkaround | Full-size views | What should hold up |
| --- | --- | --- |
| Silhouette | [Opposite side](UE/flightline.png) · [Plan](UE/plan.png) · [Parked](UE/ue5.png) | Nose length, upper curvature, canopy shoulders, wing roots, swept tail and ground contact. |
| Eyes and glass | [Closed](UE/glance.png) · [Windscreen](UE/windshield.png) · [Open](UE/open.png) · [Heel](UE/seal_left.png) | Convex glass, believable thickness and reflections, seat and sight depth, seals that meet the sill. |
| Forward detail | [Stowed](UE/deck_closed.png) · [Raised](UE/deck_raised.png) · [Splitter](UE/liner.png) · [Axial](UE/intake_axis.png) | Muzzle wells and hinge clearance, edge radii, convincing duct depth as the line of sight changes. |
| Surface finish | [Shoulder](UE/metal.png) · [Wing root](UE/wing_join.png) · [Flaps](UE/deflected.png) · [Panels](UE/vanes.png) | Correct fastener scale, wear tied to use, metal versus paint, decal edges, UV shear, repeated grain and panel lines crossing moving seams. |
| Mechanical detail | [Main](UE/main.png) · [Axle](UE/gear.png) · [Nose](UE/nosegear.png) · [Hike](UE/hiked.png) · [Transit](UE/transit.png) · [Shut](UE/lands.png) · [Brakes](UE/brakes.png) | Tyre profiles, casting detail, hoses, door thickness, hinges, light leaks and attachment under changing angles. |
| Aft end | [Tail](UE/tail.png) · [Deflected](UE/pitch.png) · [Nozzles](UE/aperture.png) · [Cases](UE/cases.png) · [Chute](UE/cap.png) · [Hook](UE/jaw.png) | Silhouette under deflection, heat colour, petal overlap and plausible interfaces between differently finished parts. |

On the project workstation compare the numbered views under `reference_docs/visual_refs/packs/f5e_f2_exterior_stores/views`. Use 08 for the Alconbury identity and stance, 03 for overall proportions, 11 for the nose, 12 for gear and brakes and 13 for the splitter. Account for lens, configuration and load. Reference photographs stay in the library.

## 3 · Motion

Play [Exterior motion](F-5E-1986-Exterior-Motion-v7.glb) once uninterrupted. Orbit and scrub again at quarter speed across starts, reversals, mid-travel and the reset. Replay from below for the doors and from behind for the nozzles. The model stays in place for inspection. [Motion frames](Motion.png) come from Blender reading this exact GLB. The UE stills show the source in selected poses.

| Seconds | Watch |
| --- | --- |
| 0–5 | Canopy lift and rotation, piston engagement and seal return. |
| 4.65–12.9 | Belly starter door, compressor rotation, auxiliary doors, staggered left and right exhaust petals. |
| 10.1–14.9 | Wheel rotation, nose strut hike, fuselage pitch and return. |
| 15–20 | Gear folds, braces hinge and doors close. Check the last part of travel closely. |
| 19.85–22.4 | Twin gas deflectors raise, hold and retract. |
| 21.7–32.4 | Angle-of-attack vane, stabilators, rudder, opposed ailerons, leading and trailing edges. |
| 29.75–34.25 | Perforated speed brakes and hydraulic jacks. |
| 34–39 | Doors reopen, legs extend and braces straighten. |
| 39.45–46 | Tailhook drops, holds, returns to its saddle and the loop resets. |

## 4 · Return the decision

Write your independent findings in [the decision form](DECISION.md) first. Then read [the art and animation limitations](SECOND-PASS.md) and challenge each one. Rank defects by player impact, visibility and confidence. Give a concrete acceptance test for every required change. Keep asset work separate from engine and simulation follow-up.

The requested decision covers the high-detail source. Final LODs, player cockpit, pilot integration, packaged performance, physical headset checks and live system timing have separate acceptance work.
