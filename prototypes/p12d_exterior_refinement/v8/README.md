# F-5E 49 · source correction V8

This is the owner’s post-receipt P-12d pass on `proto/p-12d`, based on `c76a39514dd07cec9d4c57ab01034ea645aa944b`. The working set and local inspection data live under this folder. The earlier [production instruction](../closure/_renders/F5E-Director-v7-review/PRODUCTION-HANDOFF.md) and [decision](../closure/_renders/F5E-Director-v7-review/DECISION.md) govern this pass. Keep the historical receipt, v7, all source datums, Track A pins and the queue unchanged.

## Review paths

- Give the next independent Creative Director only the [neutral ZIP](_renders/acceptance-c96d1d1a2c-glazing/F5E-Director-v8.zip) or [its extracted folder](_renders/acceptance-c96d1d1a2c-glazing/F5E-Director-v8/START-HERE.md). Ask for separate decisions on geometry, materials and animation. After the first read, use the existing decision to reconcile the findings. Keep that work outside the freeze.
- For the owner, read the [disposition](DISPOSITION.md), [six visual comparisons](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Overview.png), [paired evidence](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/VIEWS.md), [source notes](SOURCES.md), [ground response](GROUND-RESPONSE.md), [single-seat reuse notes](SINGLE-SEAT.md) and [measurements](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Technical/README.md). The [film chapters](_renders/acceptance-c96d1d1a2c-glazing/F5E-Director-v8/CHAPTERS.md) index actions by source and review time.
- The [aircraft-only master](_renders/acceptance-c96d1d1a2c-glazing/F-5E-1986-Aircraft-Only-Master-v8.glb), [118 s motion](_renders/acceptance-c96d1d1a2c-glazing/F-5E-1986-Aircraft-Only-All-Motion-v8.glb) and [16 s ground path](_renders/acceptance-c96d1d1a2c-glazing/F5E-Director-v8/F-5E-1986-Ground-Turn-v8.glb) all retain the seven empty station transforms. Their hashes are in the [director manifest](_renders/acceptance-c96d1d1a2c-glazing/F5E-Director-v8/manifest.json) under the descriptive filenames for the three equivalent files. The [build comparison](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Technical/rebuild.json) lists the files from two independent runs.
- The [review record](REVIEW-RECORD.json) identifies the local jobs, capture arguments and hashes. The [verification inventory](_renders/acceptance-c96d1d1a2c-glazing/VERIFICATION.json) covers the supporting evidence, code, frozen source and director archive. The review files are local and ignored by Git. Preserve them with this working copy.

## Rebuild the aircraft

Use the project workstation with Blender 5.3.1, Python 3.12.10, NumPy 2.5.5, Pillow 13.0.0 and the installed project dependencies. From `prototypes/p12d_exterior_refinement/v8`, run the following commands in PowerShell. The two builds have distinct output folders and generate their own maps. Use the default worker settings. A forced single worker changes several vertex splits on this installation.

```powershell
blender -b --factory-startup --python-exit-code 1 -P build.py
blender -b --factory-startup --python-exit-code 1 -P regenerate.py
blender -b --factory-startup --python-exit-code 1 -P build.py -- --repeat
blender -b --factory-startup --python-exit-code 1 -P regenerate.py -- --repeat
blender -b --factory-startup --python-exit-code 1 -P interlock.py
blender -b --factory-startup --python-exit-code 1 -P interlock.py -- --repeat
```

The last two commands run the [hook command tests](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Technical/interlock.json) from the two corresponding direct builds. Each writes into its own directory under `_renders`, reuses only the airframe with service fittings and exports all three aircraft files again. Compare their hashes with those from `regenerate.py`. The rejected inputs are bench probes. The two accepted requests are present in the primary animation.

The authoring script reuses the approved loft, installations and local cockpit. It constructs the seven station transforms directly. `regenerate.py` reads the resulting GLB, removes the hook ground pin and air-fit cylinder from the delivery files and bakes the rigid tracks and tyre weights into the two diagnostic clips. It verifies all three file hashes. Outputs go to `_renders/aircraft-source` and `_renders/aircraft-repeat`. The source with service tools is named `F5E.glb` in each folder. The other three GLBs are the aircraft. Never substitute the service source for the master in a viewer.

## Inspection history

The [frozen inspection record](_renders/review-c96d1d1a2c-glazing/audit.json) records the original 388-node test assembly and checks. The [airframe build](_renders/review-c96d1d1a2c-glazing/Airframe/F5E.glb) omits the seven inherited station gauges. The aircraft itself has 379 nodes. The [export check](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Technical/aircraft.json) verifies the retained data including morphs, images and empty frames. For the last lens change `formation.py` separated two existing lens groups on both independent prior builds. `stage.py` generated their clean derivatives and `qualify.py` verified the change. These archival steps are already reflected in the direct generator through `pigment.py`.

The following diagnostics read the versioned local inspection inputs in `_renders`. They do not operate on the archived director folder. The source, its prior comparison jobs, the study library and v7 are required to reproduce this historical comparison. They are separate from the clean aircraft rebuild.

```powershell
blender -b --factory-startup --python-exit-code 1 -P verify.py
blender -b --factory-startup --python-exit-code 1 -P fit.py
blender -b --factory-startup --python-exit-code 1 -P hook_check.py
blender -b --factory-startup --python-exit-code 1 -P clearance.py -- access lights chute flight intake exhaust
blender -b --factory-startup --python-exit-code 1 -P rolling.py -- --exported
blender -b --factory-startup --python-exit-code 1 -P rolling.py -- --turn
blender -b --factory-startup --python-exit-code 1 -P response.py
python -B drive_check.py
python -B sections.py
python -B aerial_check.py
python -B drawings.py
python -B aerial_drawing.py
python -B differences.py 3e27a0c2e7
```
## Editor and films

This workstation used UE `5.9.0-61469031+++UE5+Release-5.9` with the existing OCSParity project and an offscreen render target. This is editor evidence. The direct imports use the aircraft-only parked GLB, Interchange scene components, tyre morphs, an editor glass material and per-node lamp assignments. The motion samples come from the animated GLBs. The films do not use a packaged runtime or a live physics model.

Each editor command prints a unique directory under `_renders/ue<id>/detail`. Preserve each job’s `command.json`, `run.json`, engine log, camera data and capture indices. Run one editor job at a time. The [review record](REVIEW-RECORD.json) gives the original arguments, controls, intermediate comparisons and actual job IDs. The main camera sets were captured with these commands.

```powershell
python -B timed_editor.py v8 aircraft readback footprint trial
python -B glazing_study.py v8 aircraft window_probe rear_reference
python -B glazing_study.py v8 aircraft lip_probe
python -B timed_editor.py v8 aircraft return_test lamp_sequence lamp_detail
python -B timed_editor.py v8 full_buffers readback lip shade fittings aft_light lamps ports arrest roots revisit reflection apron register compare station study glass dolly aerial paint mouth sectors travel route stance trucks swing rubber wells chute ends jet checks surface_test supplement additional identity lamp_shell lamp_sequence lamp_detail return_test
python -B timed_editor.py reference compare revisit supplement
python -B timed_editor.py stock compare glass
python -B timed_editor.py grid charts
python -B timed_editor.py optics glass compare
python -B editor.py taxi apron_test readback turn turn_run turn_slow
python -B timed_editor.py v8 walk film details surface
python -B timed_editor.py v8 quad0 quad1 quad2 quad3
python -B timed_editor.py v8 run slow run_angles slow_angles
python -B glazing_study.py v8 aircraft edge_probe
python -B timed_editor.py v8 aircraft timing timing_detail
```

For the comparisons, `baseline` uses the original v7 source with the imported material. `optics` holds that aircraft fixed with the editor glass. `previous` reads the v7 motion derivative and its own timestamps for the 46 seconds available. `stock` is the candidate’s imported material, `reference` places the detailed project panel in the aircraft, and `grid` checks UV correspondence. The served views omit all station gauges. The safety pin and air gauge appear only in the selected service stills.

`walk`, `film`, `details`, `surface`, the four `quad` groups and `turn` produce consecutive editor frames on a 30 Hz source clock, with the selected rate within each cut. The four-view edit lays out four synchronized 960 × 540 images. `run`, `slow`, `run_angles`, `slow_angles`, `turn_run` and `turn_slow` instead use elapsed time at 1× and 0.25× and save every shot’s last frame. Keep both records when checking movement. The latter can skip keys at a slow render rate. For the fresh tyre, camera and main motion passes, the timed launcher runs the editor driver with a process-local 120-minute autosave interval and config writes suppressed. An editor autosave paused the earlier fixed-rate capture for 18 seconds. Frame numbers advanced without a gap. The timed run uses a monotonic clock, so it needs the longer interval to avoid skipping source time.

The last capture revisits four short spans at both speeds. Its `timing` group uses elapsed time. `timing_detail` records every 1/120 s of source time at quarter speed. Preserve the two independent clock histories and the [unscaled crops](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Clock/Intervals/Trunnion.png).

### Canopy return and shadow controls

The [ramp material](bow_glass.py) combines the project glass section normals with an analytic sky and apron. The raised hood uses the actual direction of the local vertical in the scene, the virtual hinge and the front opening. Its front contour is approximated by a half ellipse with 442 and 423 mm radii at 830 mm forward of the pivot. Through the opening a second reflection describes the cockpit cutout and fuselage shoulders below. The crown, outer response, windscreen, airflow coordinates and closed transmission stay fixed. This material assumes the aircraft is at the inspection datum during opening. A moving runtime aircraft needs its current pose and actual environment. The older ground-turn capture uses the same closed response in [the initial material](optics.py).

The [inner return comparison](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Controls/Aperture/Inside.png) holds the light fixed. The [shadow comparison](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Controls/Aperture/Shoulder.png) holds the material fixed. An unshadowed diffuse light from the port bow at 14.8% of key applies to the two daylight 5 m orbits and the sky-lit canopy shots in motion. Registered stills retain their original lighting. Compare the [camera settings](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Controls/Aperture/controls.json) with the [motion frame matches](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Controls/Aperture/film.json). The separate single-seat study was captured under the earlier material with the inner reflection test disabled.

### Tyre deformation in offscreen playback

The three exported meshes each have one glTF weight at index 0 named `Airborne`. In this Interchange build the imported names are unique to each mesh. The editor accepts an arbitrary curve name and returns its weight even when no vertices are bound. [The editor binding](deformation.py) resolves the actual morph on each imported skeletal mesh, checks its data at the first detail level, then notifies the transient editor component after a change. Keeping the same animation tick setting and sending a post-edit notification forces a fresh evaluation in this offscreen level. This is a tool-specific refresh. Runtime binding and ticking belong to the simulation.

The `footprint` probe holds a camera and airframe pose constant for seven shape weights per wheel, then replays actual contacts at thirteen times per leg. Its `trial` cut supplies the same camera and rate as the nose close-up in `details`. [The image check](footprint.py) compares the lower silhouette in each frame to projected triangles from the exported GLB, including sparse position displacements. Earlier uncorrected playback is retained as the negative control under `ue7c7553f3e`. The ground path has no varying weights and uses its original capture. None of these editor operations modifies the exported aircraft.

## Recheck the evidence on this workstation

The following commands identify the captured runs and the dependency order. Preserve the release folder and its checksums. Use the final two read-only checks for an intact package. If reproducing the evidence in a separate local copy, retain the original `_renders` study and historical control inputs. Substitute the new nine-character IDs per role for a fresh render set, including the pairs used for the registration. A rerender has its own capture history. The retained negative controls are the pre-refresh UE jobs 1f6763820 and 7c7553f3e. For their driver consult the earlier [frozen editor script](_renders/review-c96d1d1a2c/editor.py) in its original v8 directory layout. The tyre-only recheck is f6d09a7a7. It used the same glass for both captures. The following glazing tests changed the raised-hood reflection. The final capture set uses [the ramp material](bow_glass.py). For the interim tyre, static and glazing studies see the [preserved driver](_renders/preserved-c96d1d1a2c-studies/editor.py). Recreate the last lighting comparison with `python -B glazing_study.py v8 aircraft edge_probe` before `edge_light.py`. It records the original light, the additional port fill used by the ramp study and the hangar rig in separate frames. The archived [P-08 panel comparison](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Controls/Panel.png) used the project GLB in the same exterior.

```powershell
python -B audit.py 07fcc18b7
python -B custody.py --stage
python -B aircraft.py
python -B rear_reference.py a61b992bf
python -B canopy_replay.py 66fc3b9fd
python -B marking_check.py 1b2a93337 07fcc18b7
python -B lights_check.py 07fcc18b7
python -B variants.py 07fcc18b7 66c514478 876c2708f b40f61187 f8d3bd9d9 08733cbd2
python -B corners.py 07fcc18b7 08733cbd2
python -B technical.py 07fcc18b7 06846b128
python -B crosscheck.py
python -B stills.py 07fcc18b7
python -B owner_views.py 07fcc18b7 68f64365b 549c36a8c f2a01958f 1f2b47daf f822cee4d 515d6acd4 0001c6949 1b2a93337 3264a45b4 69e25b483 72515b6fe 61444fad7
python -B registration.py
python -B overview.py
python -B screen_test.py --preflight 0e1491e50 07fcc18b7
python -B aircraft.py 09a780610 07fcc18b7
python -B canopy_replay.py 66fc3b9fd d5edf1cc6
python -B screen_test.py d5edf1cc6 07fcc18b7
python -B footprint.py --compare 1f6763820 f6d09a7a7
python -B footprint.py feb2e5b95 7c7553f3e d5edf1cc6
python -B edges.py d5edf1cc6 07fcc18b7
python -B edge_light.py 8842ce59c d5edf1cc6 07fcc18b7
python -B indexing.py d5edf1cc6 e350f5ed1
```

Use the Blender sequencer to package UE frames in the order below. The edit applies labels, timing information, compression and the four-view arrangement. The evidence scan compares decoded samples with the original image sequences and checks adjacent frames within each camera move. For each film, `footage.py` needs the completed editor job and the intermediate PNG frames.

```powershell
blender -b --factory-startup --python-exit-code 1 -P edit_movie.py -- F5E-49-Ground-Turn-v8 57761dce3 turn
python -B footage.py 57761dce3 F5E-49-Ground-Turn-v8
blender -b --factory-startup --python-exit-code 1 -P edit_movie.py -- F5E-49-v8 d5edf1cc6 walk film details
python -B footage.py d5edf1cc6 F5E-49-v8
python -B stops.py d5edf1cc6
blender -b --factory-startup --python-exit-code 1 -P edit_movie.py -- F5E-49-Surfaces-v8 d5edf1cc6 surface
python -B footage.py d5edf1cc6 F5E-49-Surfaces-v8
blender -b --factory-startup --python-exit-code 1 -P edit_movie.py -- F5E-49-four-views-v8 09a780610 quad0 quad1 quad2 quad3
python -B footage.py 09a780610 F5E-49-four-views-v8
python -B temporal.py
python -B movie_checks.py d5edf1cc6 09a780610 e350f5ed1 57761dce3
python -B endpoints.py e350f5ed1 d5edf1cc6 09a780610 57761dce3
python -B timing_check.py 26be6abbb e350f5ed1 d5edf1cc6 09a780610
python -B chapters.py d5edf1cc6 09a780610 57761dce3
python -B custody.py
python -B pack.py
python -B close.py --seal 09a780610 e350f5ed1
```

After the first assembly, verify the director ZIP in place and compare both review records, every archived member, local proof files, generator sources, all Markdown links and the original v7 register.

```powershell
python -B pack.py
python -B close.py
```

These operations create local review evidence only. They do not issue a queue receipt. The owner requested a stop for independent review before any reduction, texture packing or runtime integration.
