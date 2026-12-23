# F-5E 01549 · Exterior review v6

[Whole aircraft GLB](_renders/F-5E-1986-Whole-Aircraft-v6.glb) · [Packed Blender scene](_renders/F-5E-1986-Whole-Aircraft-v6.blend) · [Measurements](review.json) · [References](SOURCES.md)

[![Parked aircraft in UE 5.9](evidence/stance.png)](evidence/stance.png)

## What to look for

The first marquee aircraft should reward the first walkaround. Start at wheel height. The brace should visibly carry the main leg into the well. Follow the pins, scissor links and brake hose down to the wheel. From underneath, look for formed door edges, distinct metal and rubber surfaces, actual openings in the brakes, and light along the trailing edges. Check these details again on LOD0 before accepting the reduction. Preserve the impression of connected parts as the view pulls back.

| UE 5.9 editor · main gear | Linkage |
| --- | --- |
| [![Main gear](evidence/gear.png)](evidence/gear.png) | [![Folding side brace](evidence/elbow.png)](evidence/elbow.png) |
| [![Recessed brake pack](evidence/hub.png)](evidence/hub.png) | [![Brace during retraction](evidence/bend.png)](evidence/bend.png) |
| [![Pressed nose door](evidence/nose_detail.png)](evidence/nose_detail.png) | [![Speed brake jack and backing ribs](evidence/jack.png)](evidence/jack.png) |

[Open speed brake](evidence/paddle.png) · [Pylon hooks and feet](evidence/rack.png) · [Closing main doors](evidence/panels.png) · [Stowed gear](evidence/racks.png)

## Matched captures

Each pair uses the same camera, light and pose. Select a view to inspect the original 1920 × 1080 capture.

| v5 · 2937d7b | v6 |
| --- | --- |
| [![Old heel](evidence/v5_joint.png)](evidence/v5_joint.png) | [![Formed heel and relocated studs](evidence/joint.png)](evidence/joint.png) |
| [![Old dorsal lap](evidence/v5_seam.png)](evidence/v5_seam.png) | [![Corrected UVs and fastener pitch](evidence/seam.png)](evidence/seam.png) |
| [![Old brake bearing](evidence/v5_bearing.png)](evidence/v5_bearing.png) | [![Captured shaft, knuckles and return](evidence/bearing.png)](evidence/bearing.png) |
| [![Old brake](evidence/v5_brake_open.png)](evidence/v5_brake_open.png) | [![Open brake and clear margins](evidence/brake_open.png)](evidence/brake_open.png) |
| [![Old gear](evidence/v5_main_detail.png)](evidence/v5_main_detail.png) | [![Braced gear](evidence/main_detail.png)](evidence/main_detail.png) |
| [![Old feet](evidence/v5_shoes.png)](evidence/v5_shoes.png) | [![Cast sway braces and round adjusters](evidence/shoes.png)](evidence/shoes.png) |

## Thickness

Measured vertical depths on the exported starboard side in millimetres. Stations are distances from the centreline. The tail is an all-moving stabilator. The original section depths remain appropriate for the aircraft's thin wing and tail. See the [section comparison with NASA](SOURCES.md) for the slightly fuller tail specified by the project.

| Station | Wing | Leading flap | Trailing flap | Aileron | Stabilator |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.75 m | — | — | — | — | 65.5 |
| 1.50 m | 114.0 | 87.0 | 58.1 | — | 41.3 |
| 2.14 m | — | — | — | — | 22.5 |
| 2.50 m | 83.0 | 67.4 | 46.8 | — | — |
| 3.00 m | 67.5 | 57.0 | — | 41.3 | — |
| 3.85 m | 41.2 | 38.1 | — | 31.3 | — |

The trailing flap and aileron have a 3.2 mm edge and a wider shoulder just ahead of it. The stabilator has a 2.6 mm edge at the measured stations. These narrow lands taper at the end caps. [Neutral](evidence/neutral_edge.png) · [Deflected](evidence/edges.png) · [End rib](evidence/aileron.png) · [Tail](evidence/tail_edge.png) · [Stabilator underside](evidence/stabilator.png)

The following are model dimensions chosen for appearance and clearance. Main doors have 6 mm skins, 10–15 mm folded edges and 12–34 mm overall pressed depths. The short trunnion cover has an 11 mm pressing. The nose door has a 7 mm skin, 12–14 mm edge returns and a 30 mm pressing. Each 9 mm brake plate now has 32 bevelled bores, five stiffeners and three articulated knuckles around a captured shaft.

## Validation and handoff

* Independent visual and integration review accepted the pre-LOD revision. The main legs, wheels, sway braces, plates and bearings have connected components. All six metal flap and aileron shells and both brake plates passed the closed-edge and winding check. The brake sweep clears the fixed bearings in 181 positions per side. Both braces clear the tested obstacles through 201 gear positions per side. The lower lug deliberately overlaps the pivot. This is visual fit testing.
* The UE 5.9 editor inspected source `647bb097` in 39 views. All 234 nodes, 120 motion records, 16 part keys and the original 130 transforms in ten states passed. The four brace links matched independently evaluated positions and axes in nine states. The hiked pose carries the parked assembly with the aircraft root. The original hinge, canopy, stations, cockpit landmarks and outer dimensions remain in place.
* Portable `a205fcb6` carries all 213 aircraft meshes, 227 nodes and 14 packed images. It omits the seven test gauges. Orbit the parked model in Blender Material Preview. Press Space for the five-second gas deflector cycle. Gear and flight-control travel are demonstrated in the UE review, with only the deflectors animated in the portable files. The packed scene was reopened. The independent rebuild differed in two seat tangents across ten bytes. Geometry, normals, UVs and images matched.
* Extreme zoom still shows slight tire faceting, soft sidewall lettering and a small dark return at the lower rear seal. The reviewers found no visible open gap there. The hinge stacks and panel gauges are approximations. Retain the earlier limitations on the sparse shelf, similar exhaust patterns and estimated fittings.
* P-12e starts from `underside/build.py`. This inspection master uses 245,528 triangles, 353 primitive uses and 24 materials. Target 150,000 / 55 / 10 at LOD0. Consolidate repeated fittings and move fine relief into the bake first. Protect the folded edges, working joints, contact shadows, cutouts and wheel silhouette. Compare the resulting LODs with these views. Recheck the inherited collapsed UVs, ten zero-area faces on the body and wing boxes, seat tangents and the UE `Transfers1` material rename. Track A still needs live deflector activation and the four `GearBrace` helper transforms driven by the main legs. The source adds no control IDs. Packaged performance and physical VR are unverified.

## Reproduce

Run in PowerShell from the repository root on the review workstation.

```powershell
$bl = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
$u = "prototypes/p12d_exterior_refinement/underside"
$g = "prototypes/p12d_exterior_refinement/deflectors"
& $bl -b --factory-startup --python-exit-code 1 -P "$u/build.py"
& $bl -b --factory-startup --python-exit-code 1 -P "$g/check.py" -- --underside
& $bl -b --factory-startup --python-exit-code 1 -P "$u/contact.py"
python -B "$g/review_glb.py" --underside
& $bl -b --factory-startup --python-exit-code 1 -P "$g/playback.py" -- --underside --blend
& $bl -b --factory-startup --python-exit-code 1 -P "$u/build.py" -- --repeat
python -B "$u/views.py"
```

Supply the printed editor run folder name in `python -B "$u/report_v6.py" <run>`. It checks the archived v5 records and images. On the original machine an optional second argument `uef33776f02` refreshes those matched stills from the untouched v5 capture.
