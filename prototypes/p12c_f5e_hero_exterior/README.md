# P-12c · 1986 F-5E installation

[UE overview](evidence/ue5.png) · [Side](evidence/side.png) · [Canopy up](evidence/open.png) · [Canopy down](evidence/return_closed.png) · [Splitter](evidence/splitter.png) · [Tail](evidence/pitch.png) · [J85s](evidence/aperture.png)

This is the source assembly for P-12d. The temporary cockpit liner and both nozzle closures are gone. One Improved seat, a rear shelf, a pressure wall and a coaming now sit inside the cut shell. The windscreen stays fixed when the lid lifts. The two kits share one origin, one set of gear and brake cutouts and seven keyed station frames. The P-06 and P-12a/b fixtures remain intact.

## Fit in UE 5.9

The editor imported all 224 nodes and 210 meshes from the reviewed GLB. All 114 motion records and 14 part keys survived as strings. With the assembly facing UE +X, the eye sits 1690.5 mm forward of origin and 2178 mm above grade. In millimetres relative to that eye, right, forward, up, the front seat and `PilotSocket_0` coincide at (0, −40, −760), the combiner starts at (0, 681, −51) and the lid datum is (0, −300, −218). Three level rays at x = 0 and ±32 mm cross the combiner and fixed glazing only. The moving pane starts behind the fixed bow at d = 5.12 m. These checks cover P-11a datums and the P-10a coaming. P-11s and crew still need a physical fit check.

[Parked](evidence/nosegear.png) · [Retracting](evidence/transit.png) · [Stowed](evidence/racks.png) · [Clean brakes](evidence/brakes.png) · [With gauges](evidence/loaded.png) · [Without gauges](evidence/unloaded.png)

| Test | Result on this source |
| --- | --- |
| Gear | Each tyre has 16 vertices within 0.1 mm of grade. Tread 3.810 m and wheelbase 5.156 m. Full 330.2 mm hike gives 3.664° pitch on the three rigid tyres. The manual describes about 3°. Tyre compression and dynamic suspension remain outside this model. |
| Door sequence | Dehike first. In normalized retraction time the three struts and two carried doors move from 0.15 to 0.85. Two nose, two inboard and two trunnion leaves then close. Reverse on extension. Stow angles are 94° nose and 107° main. |
| Gear clearance | A coarse kit test missed a tyre crossing the main door knee. Shortening its reach from 48 to 31 mm cleared the fitted leg. The independent closest approach was about 13.2 mm near 76.64% travel. The two nose leaves remain on their bearing through travel. |
| Brakes | The jack cylinder rotates and the inner rod slides to the plate pin. Extending the buried end retains at least 19.7 mm engagement through 45°. Loaded examples use 30°. No rigid part stretches. |
| Controls | Signed travel on each stabilator is −17° to +5° with the shared parent stationary. Negative raises the trailing edge. Ailerons get separate commands including +14° and −18.5°. The neutral flap split is 4 mm on both sides. |
| Engines | One opening fraction per engine. At d = 14.65 m a +X ray measures 182.8, 198.7 and 214.5 mm at closed, half and full opening. Radius varies around the perimeter. The two swept envelopes leave at least 8.97 mm between banks. |
| Mounts | The matched loaded and unloaded views differ only in gauge visibility. All seven attachment frames hold position. The nearest gauge is 353 mm above grade. The centreline nose extends beyond the image. The test includes the full mesh. |

## Reproduce

From the repository root on Windows with the local reference pack, Blender 5.3.1, Python 3.12 with NumPy and Pillow, and the configured UE 5.9 editor, run the following in PowerShell. Stop on any failure. Keep a reviewed run before regenerating its working files.

```powershell
$p = "prototypes/p12c_f5e_hero_exterior"
$bl = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
& $bl -b --factory-startup --python-exit-code 1 -P "$p/generate.py" -- --verify
& $bl -b --factory-startup --python-exit-code 1 -P "$p/sweep.py"
& $bl -b --factory-startup --python-exit-code 1 -P "$p/ortho.py"
& $bl -b --factory-startup --python-exit-code 1 -P "$p/repeat.py" -- --verify
python -B "$p/inspect_ue.py"
$run = Get-ChildItem "$p/_renders" -Directory -Filter "ue*" | Sort-Object CreationTime -Descending | Select-Object -First 1
python -B "$p/report.py" "$($run.FullName)/detail" --compare-build
```

The first command checks the original P-12b module boundary before building the complete installation. Its 364,100 pairs cover the historical kit. The second command reads the exported triangles, runs the installed tests and creates the ten pose samples. The fourth command rebuilds under `_renders/reproduce` without changing the reviewed export. The UE launcher prints its own output directory. Use that path if running multiple imports. Report replay writes only `replay.json` beside the new captures. `--freeze` copies the selected originals and measurements. `--check` checks the original freeze against the separately authored review. Both use `--compare-build` for this record.

The two clean rebuild checks reproduced positions, normals, UVs, indices, transforms, metadata and embedded maps. Blender varied eight tangent vectors on the first comparison and six on the recorded repeat, with no sign changes. The latter differed in 29 binary bytes. Use exact GLB digests for each import. Never carry a review over to different bytes.

## Orthographic comparison

The private study `_renders/ortho_overlay_check.png` registers the bare aircraft to owner_01 and NASA Fig. 3 at one uniform scale per plate. The nose ramp, cockpit crown, fin, wheel stance and span agree closely. The owner drawing shows the trailing edges of the wing and stabilator farther aft than the model. NASA is closer. External tanks and tip hardware differ between plates. Preserve the measured rail span of 8.128 m and tail span of 4.310 m. The tessellated probe-to-tail distance is 14.680795 m and the fin reaches 4.064 m.

At d = 6.10 m the inlet half-width is 741.4 mm against the 700 mm station guide. It reaches 879.9 mm against 880 mm by d = 6.40. Preserve the paired mouths and reconsider the leading turn against view 13. The belly at d = 12.20 remains 77.4 mm below the section guide. The overlaid side contours and swept low tail support keeping the root clearance through installation. Reassess the local turn with the missing arresting hook and starter inlet in P-12d. Preserve the contact geometry while refining the broad door lips and well treatment.

## Scope and reuse

* `exterior_assembly.json` contains bare dimensions, sampled joints, side-specific travel, GLB origins, UE transforms, lighting and camera data, input digests and all 30 capture hashes. The UE import bounds include the removable gauges. Rack origins remain the audited mechanical points. The two tip gauge centres sit at |x| = 4.136 m, 72 mm outboard and 260 mm forward of the rail origins to engage the exposed dovetail. This is a fixture choice. Confirm production stores against the approximate 4.000 m centreline in the pack.
* The door and strut sweeps sample 101 states each way, both directions at 0.1% increments from 74% through 80%, and an eased pass at the sensitive hinge. Control sweeps include 153 flap/aileron combinations per side. The nozzle test assembles each bank as one indexed surface per pose and checks 361,984 radial rays. These sampled checks cannot prove continuous clearance under untested command combinations. The editor plays precomputed transforms. It verifies origins and two axes for 130 nodes per state before the separate ground pitch adjustment.
* The lift and pivot path for the 38° canopy and ±32° auxiliary vane stops are provisional. The 46 mm initial lift clears the swept shoulder. The closed lid bears on separate flexible strips. The bottom of the cockpit wall now steps aft to clear the nose well. The later consumer owns linkage solves, primary state inputs, lights under power and timing.
* The source without gauges uses 162,633 triangles, 330 primitives and 24 materials. This exceeds all three LOD0 shipping ceilings. P-12e must remove the gauges, consolidate the rigid nozzle leaves and other draws, settle B02, build four LODs and validate new bytes. The editor used embedded PNG maps. It renamed the Transfers texture to Transfers1. Blender reported duplicate texture-node sampler selection and encoded a single linear mipmapped sampler. Check the final texture bindings and finish in UE.
* [Source record](SOURCES.md) and [independent review](production_review.json) document visual priorities. The evidence covers the editor only. No release manifest, locked packet, live runtime, physical headset, monitor cockpit or Track A adoption is implied.
