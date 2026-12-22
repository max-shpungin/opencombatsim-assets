# F-5E 01549 · Whole-aircraft review v4

[Packed Blender scene](_renders/F-5E-1986-Whole-Aircraft-v4.blend) · [Portable GLB](_renders/F-5E-1986-Whole-Aircraft-v4.glb) · [Measurements](review.json) · [Reference notes](SOURCES.md)

[![UE 5.9 editor, 49 from the rear quarter](evidence/rear.png)](evidence/rear.png)

[Parked](evidence/ue5.png) · [Exhaust and fin](evidence/tail_match.png) · [Fin fittings](evidence/fin_detail.png) · [Open canopy](evidence/open_ramp.png) · [Windscreen](evidence/windshield.png) · [Raised gas deflectors](evidence/nose_raised.png)

Open the Blender scene in Material Preview and orbit with the middle mouse button. Press Space for the five-second deflector inspection. At 24 fps both leaves are closed at frame 0, halfway at 36, raised at 48–72 and closed again at 96. The portable file has the same animation. All other moving parts stay parked in these two files.

## Matched Unreal views

Each pair uses the same UE 5.9 editor camera, pose and lighting. Open a frame at 1920 × 1080. The profile uses a long lens. The three detail pairs are at 5 m. All views are original editor captures.

| v3 · 9e2abc9 | v4 |
| --- | --- |
| [![Alconbury profile v3](evidence/v3_alcone.png)](evidence/v3_alcone.png) | [![Alconbury profile v4](evidence/alcone.png)](evidence/alcone.png) |
| [![Exhaust v3](evidence/v3_pipes.png)](evidence/v3_pipes.png) | [![Exhaust v4](evidence/pipes.png)](evidence/pipes.png) |
| [![Closed canopy v3](evidence/v3_glance.png)](evidence/v3_glance.png) | [![Closed canopy v4](evidence/glance.png)](evidence/glance.png) |
| [![Rear shelf and consoles v3](evidence/v3_tub.png)](evidence/v3_tub.png) | [![Rear shelf and consoles v4](evidence/tub.png)](evidence/tub.png) |

**Rear metal and paint.** The darker brushed panels now extend forward of the two nozzles. The chute housing and upper spine retain the painted finish. The new anti-glare panel follows the nose crown into the swept windscreen and clears both deflector openings. The nozzle petals, gun troughs and deflector mechanisms retain their v3 geometry.

**Canopy and visible cockpit.** The moving frame carries inner seals and brackets around each stay pin. The sight has a stepped housing, projector ring, edge channels and hardware. Grilles follow the coaming. Short harness loops, boxes and varied controls break up the shelf and consoles. The slight tint change affects all three surfaces sharing Optical, including the combiner. The eye, sight glass, seat, pilot socket and canopy hinge stay at their approved positions.

**Fin and rudder.** The fixed tip has a paler cap, a round fitting, a framed red lens and a band at the fuel vent. Independent review caught the rudder starting too high. The corrected joint sits about halfway down the visible fin. The band stays fixed through the full ±30° rudder range. The axis, control law and silhouette are unchanged. The upper edge of the moving panel measures 3.032 m above ground.

| Neutral | Deflected |
| --- | --- |
| [![Neutral](evidence/fixed_parked.png)](evidence/fixed_parked.png) | [![Deflected](evidence/fixed_deploy.png)](evidence/fixed_deploy.png) |

## Evidence and limits

* **Accepted for visual review.** The independent art retest confirmed the new separation between the fixed band and moving rudder. The brackets and console changes read at exterior distances. The open space aft of the headrest still looks sparse in profile. The heat patterns are similar on both sides. The vent profile, fitting shapes, exact colors, wear and equipment layout are estimates.
* **Accepted in Blender and UE 5.9 editor.** The final inspection source begins `d3052543`. All 228 nodes imported. Ten poses matched 130 transforms each within 0.00032 mm. Both deflectors matched the sampled world axes at closed, half, raised and reset. The reimport passed the control sweeps, 3,071 canopy checks and 201 samples per deflector. An early bracket fouled the sill. The revised brackets clear it. Three level sight rays hit only the combiner and windscreen. Blender reopened the packed scene with 221 objects and 14 images. Windows blocked thumbnail cache writes outside the project.
* **Accepted in independent integration review.** The portable model beginning `b1b262e6` preserves the aircraft data with seven fit gauges removed and the inspection animation added. All 15 control bindings and seven station frames match v3. The rudder retained 3 mm upper clearance at five tested angles across the sweep.
* **Repeatability.** A separate rebuild matched geometry, transforms, normals, UVs, materials, textures and motion. Eighteen bytes differed in four tangent vectors, three on the seat and one on Fittings. The largest angular change was 4.91°. No handedness changed. Use the reviewed hashes for comparisons. The v3 entry point also reproduced its archived source apart from two tangents.
* **Deferred to P-12e.** The bare assembly has 195,142 triangles, 347 primitive uses and 24 materials. Produce four LODs and consolidate to the LOD0 ceilings of 150,000, 55 and 10. Recheck inherited zero-area faces, tangent stability, the UE Transfers1 rename, the seven stations and the canopy, rudder and nozzle motion. Keep the exterior representation separate from the functional cockpit. Track A still owns the live deflector state. Packaged use, runtime performance and headset behavior are unverified.

## Reproduction

This owner follow-up on proto/p-12d builds on 9e2abc9. The original P-12d receipt at 06922b8 remains historical. No new queue claim, release asset or pin change. Working models stay local under the ignored _renders directory. Start a fresh checkout with the local reference pack, Blender 5.3.1, Python 3.12, NumPy, Pillow and the UE 5.9 harness. Run from the repository root and stop on any failure.

```powershell
$bl = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
$h = "prototypes/p12d_exterior_refinement/whole_aircraft"
$g = "prototypes/p12d_exterior_refinement/deflectors"
& $bl -b --factory-startup --python-exit-code 1 -P "$h/build.py"
& $bl -b --factory-startup --python-exit-code 1 -P "$g/check.py" -- --whole
python -B "$g/review_glb.py" --whole
& $bl -b --factory-startup --python-exit-code 1 -P "$g/playback.py" -- --whole --blend
& $bl -b --factory-startup --python-exit-code 1 -P "$h/build.py" -- --repeat
python -B "$h/views.py"
```

Use the printed run directory name in `python -B "$h/evidence.py" <run-directory-name>` to check the new export and refresh its evidence in that checkout. The command compares the archived v3 cameras and retained stills when the original local runs are unavailable.
