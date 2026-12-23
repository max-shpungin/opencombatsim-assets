# P-12d · 1986 F-5E exterior at five metres

**Latest owner revision for P-12e** — use [v7 intake, closure and aft details](closure/README.md) and `closure/build.py`. It includes the [v6 moving panels and undercarriage](underside/README.md), [v5 nose and canopy](canopy/README.md) and [v4 whole aircraft](whole_aircraft/README.md). The original receipt below describes an earlier export.

[Whole aircraft](evidence/ue5.png) · [Closed canopy](evidence/bay_sun.png) · [Guns](evidence/grazing.png) · [Starboard inlet](evidence/starboard.png) · [Measurements](exterior_refinement.json) · [Review](production_review.json) · [Sources](SOURCES.md)

The single-seat master is ready for P-12e. UE 5.9 imported both versions in separate editor sessions. All 52 camera, lighting and pose records matched, including 45 at 5 m from the target. Each image below opens the original 1920 × 1080 capture. Both columns use the same focal length within each row.

| P-12c · before | P-12d · after |
| --- | --- |
| [![Before, lip](evidence/before_lip.png)](evidence/before_lip.png) | [![After, lip](evidence/lip.png)](evidence/lip.png) |
| Neutral light | The inlet now turns into two columns of recessed bleed fields. The original throat and outer shoulder remain. |
| [![Before, open_sun](evidence/before_open_sun.png)](evidence/before_open_sun.png) | [![After, open_sun](evidence/open_sun.png)](evidence/open_sun.png) |
| Sun | The open hood carries a swept metal skirt, stronger side rails and visible joints. |
| [![Before, jetpipe](evidence/before_jetpipe.png)](evidence/before_jetpipe.png) | [![After, jetpipe](evidence/jetpipe.png)](evidence/jetpipe.png) |
| Sun | The outer plates and inner seals have formed backs. The wing no longer shows through the exhaust. |
| [![Before, web](evidence/before_web.png)](evidence/before_web.png) | [![After, web](evidence/web.png)](evidence/web.png) |
| Neutral light | The brake holes retain their diameter. The pressed skin has an uninterrupted finish and the false latch is gone. |
| [![Before, hook](evidence/before_hook.png)](evidence/before_hook.png) | [![After, hook](evidence/hook.png)](evidence/hook.png) |
| Sun | The locked hook and starter access now sit on the keel. |
| [![Before, mark](evidence/before_mark.png)](evidence/before_mark.png) | [![After, mark](evidence/mark.png)](evidence/mark.png) |
| Neutral light | LIFT reads left to right on the starboard side. |

## What the cameras and measurements establish

* **Nose and canopy.** The ramp, flattened nose and two teardrops agree with the registered side and plan studies. The photos suggest greater muzzle exposure than the assigned flush fit. The new rims stay at least 4.47 mm inside the uncut elliptical deck. The moving heel closes at the existing bead. Only the flexible seal registers contact at the closed sample. The stay retains 49.64 mm engagement at minimum. The eye, combiner, seat and socket remain at the audited coordinates. All three level sight rays clear the opaque parts.
* **Inlet and finish.** The 6.10 m station half-width changed from 741.41 to 701.46 mm against the 700 mm guide. At 6.40 m it remains 879.92 mm. Both wing joins retain contact and all 12,000 diverter probes hit the return. The two columns of five formed pockets on each splitter use the original punched relief. The revised glass reduces the blue cast over the seat. Keep the original local exhaust tint, access-panel wear and restrained oil streaks. Sun brings out the wing reflection without obscuring 49. Service words use the unused portion of the transfer atlas. All 230 new lettering triangles have the correct UV orientation.
* **Underside.** The 77.38 mm deeper keel at 12.20 m preserves the swept low tail root. The P-12c side overlays agree more closely with this turn than the isolated station suggests. The hook mounts and access panel follow the actual underside. Their proportions are estimates. The forward door looks long when open, but the [reverse angle](evidence/bearing.png) shows three journal mounts. The [well](evidence/land.png) retains the thin pressed edges, braces and pipe runs. Keep the door schedule and tyre clearances.
* **Motion.** The [brake](evidence/pin.png) retains 32 through-holes per side. Rays through all centres and at 19 mm offset clear, while 30 mm offsets meet metal. Maximum corner-to-face deviation on the underside dropped from 18.49° to 2.52°. The rod stays engaged by at least 19.73 mm. The [flap split](evidence/split.png) holds 2 mm either side of the pin through 61 samples per surface. Both stabilators follow −17° to +5° and reset with a fixed parent. Both directions of the 94° nose and 107° main gear cycle clear. The seven station frames match in the loaded and unloaded states.
* **Exhaust.** Compare [left closed](evidence/petals_deploy.png), [both halfway](evidence/petals_mid.png) and [right closed](evidence/petals_stowed.png). At 14.65 m the +X ray hits the inner surface at 181.61, 197.48 and 213.33 mm from the engine axis. The new return takes about 1.2 mm from the previous ray measurement. The pivots and outer envelopes are unchanged. Minimum bank separation is 8.97 mm. The off-axis view matters because radial probes alone missed one-sided gaps.

## How to repeat the inspection

Run from the repository root on Windows with the local pack, Blender 5.3.1, Python 3.12, Pillow, NumPy and the P-UE1 UE 5.9 setup. Use a fresh checkout or retain the reviewed working data first. Stop on any command failure. The following creates only local intermediate models and captures. The frozen baseline used the original P-12c export 3eac8e1b. A fresh baseline can vary in tangents.

```powershell
$p = "prototypes/p12d_exterior_refinement"
$bl = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
& $bl -b --factory-startup --python-exit-code 1 -P "$p/master.py" -- --baseline
& $bl -b --factory-startup --python-exit-code 1 -P "$p/installation_tests.py"
New-Item -ItemType Directory -Force -Path "$p/_renders/before" | Out-Null
Copy-Item -LiteralPath "$p/_renders/F5E.glb","$p/_renders/poses.json","$p/_renders/motion.json" -Destination "$p/_renders/before"
& $bl -b --factory-startup --python-exit-code 1 -P "$p/master.py"
& $bl -b --factory-startup --python-exit-code 1 -P "$p/installation_tests.py"
& $bl -b --factory-startup --python-exit-code 1 -P "$p/master.py" -- --repeat
python -B "$p/inspect_ue.py" --before
python -B "$p/inspect_ue.py"
$old = Get-ChildItem "$p/_renders/before" -Directory -Filter "ue*" | Sort-Object CreationTime -Descending | Select-Object -First 1
$new = Get-ChildItem "$p/_renders" -Directory -Filter "ue*" | Sort-Object CreationTime -Descending | Select-Object -First 1
python -B "$p/measure_refinements.py" "$($old.FullName)/detail" "$($new.FullName)/detail"
```

The last command writes a replay report next to the new captures. Only use `--freeze` to prepare new evidence for a fresh review. The sweep and UE scripts use P-12c's original functions with paths relative to this task. P-12d opts into revised paint, inlet, muzzle and petal construction. The default kit builds retain the original choices.

## Handoff to P-12e

The reviewed GLB begins **15b7a509**. The separate rebuild differs in 23 bytes across four tangents on the hull and seat. JSON, indices, positions, UVs, normals, maps and all other binary data agree. UE renamed the Transfers texture to Transfers1. Confirm the final binding and tangent stability on the production files.

The bare source has **173,171 triangles, 336 primitives and 24 materials** against final LOD0 ceilings of 150,000, 55 and 10. Remove the seven diagnostic gauges, group each engine without losing independent aperture travel, consolidate the maps and draws and test all four LODs. Preserve the actual mount frames, including the provisional ±4.136 m tip gauge centres. The fin and chute, physical door reach, auxiliary vanes, nozzle cores, wing outline and low tail shape showed no new defect that justified moving the approved installation.

This review covers source and editor inspection. The cockpit and sight are exterior representations. Production stores, occupied fit, live motion, powered states, packaged KTX2, headset use and runtime performance still require their own tests. P-11 and P-06 remain pinned.
