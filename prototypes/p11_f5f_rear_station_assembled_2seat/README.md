# F-5F tandem cockpit

The production asset is [f5f_2seat.glb](f5f_2seat.glb). The [offline reviewer](review_packet.html) carries the same GLB, with standard gzip compression. The reflection, illumination and control samples in the viewer and editor are demonstrations. For static materials, check the first Interchange captures in [the pilot station](_renders/p5bench/ue/interchange/pilot.png) and [the instructor station](_renders/p5bench/ue/interchange/wso.png).

Open `review_packet.html` in a WebGL2 browser with gzip `DecompressionStream` support. It runs offline. Choose **Pilot** or **Instructor**, then choose an area above the cockpit. **Home → Forward** goes to the design eye. **Home → Wide** shows more of the cockpit. Switch seats to keep a paired view. **Recenter** restores the selected view after you move around. **Reset controls** restores the hardware and instrument samples for both seats.

To test related hardware, try **Panel → Gear & chute**, **Left → Console**, **Center → Pedestal** or **Right → Oxygen**. Use the section names above longer control lists to jump between groups without moving the camera. Use **More** when a narrow screen hides the rest of an area. Click an exposed switch or handle on the model to open its group. Use the controls beside the view to operate it. Click a name to see its original identifier. The camera stays in place during operation. Drag to orbit, right-drag to pan and scroll to zoom.

**Panel → Standby → Clock** keeps both clock knobs visible together. **Gear & chute** has buttons for the entire pull, the gear lever, the lamps and the hook. **Sight** includes the indexer. These view buttons leave the control list, settings and any partial travel in place.

Press **/** to search both seats by a printed legend, name or control ID. **Enter** or **Show** locates the hardware without moving it. For protected controls, look for the paired guard or grip in the same list. The two outboard throttle buttons can be inspected from outside the grip using **Show**. This puts the review camera close to the left wall. It is an inspection angle outside the seated eye positions. **Back** restores your previous view and search. **Browse all** shows the complete inventory. The filter button narrows it by seat or type. A linked control can take you to hardware in the other cockpit.

The same search finds inspection views for parts without a switch. Try **breakers**, **rear left mirror**, **sidewalls**, **leg openings** or **magnetic compass**. Choose an **Inspect** button to look directly at the part. **Back** returns to the search. **Pipper** and **projector** lead to the two sight views and the reticle controls. Use **KB26A** for the film camera and its aperture, magazine and frame controls.

Use **Views** for the full inspection camera library. **Scene** contains lighting, display modes, sight checks and instrument samples. Expand **View details and shortcuts** there to copy the camera position and selected control for a screenshot. **Compare** keeps the matched browser and UE5 images accessible at their captured resolution.

Use **Low sun** to see the raking shadows across the rails, pedals and panels. At **Night**, compare **Datum** with **Dim**. For a dark sight, set the intensity control to its minimum. Each seat has separate instrument, console and flood knobs. **DC only** exercises a review supply condition independently of the environment. See [surfaces, controls and renderer checks](SURFACES.md) for the lighting groups, mirror response and validation limits.

Search for **Pilot arrangement** or **Instructor arrangement** to compare stations. The F-2 canopy has two moving hoods and a separate fixed windblast screen. Search the control list for `front_canopy_clamshell` or `rear_canopy_clamshell` for individual opening, or `tandem_canopy` to move both together. In a split position the combined slider follows the rear hood. Opening a locked hood in the viewer releases its own handle. Closing it returns a handle released this way. Each handle can also be operated separately.

For an eye-level comparison, load `pilot_level` and `rear_level`. The magnetic compass is mounted high on the right side of the front bow. Use `fore_knees` and `aft_knees` to check the upper inside corners of the two leg openings. Check the console slopes in `fore_port_rail`, `fore_stbd_rail`, `aft_port_rail` and `aft_stbd_rail`. The curved rise on the left is the throttle quadrant. `bus_access` looks at the rear shelf from the service side.

[The refinement register](P11_REFINEMENT.md) records the issue history, tests, limits and geometry changes by pass. Numeric results below belong to their named revision. Confirm the hash in each diagnostic before using it for a later GLB.

In **Views**, search by camera name or ID. **Enter** loads the first match. Select **All** and clear the search to restore the camera list. In **Canopy → Outside**, use the combined slider for both hoods. The **Normal relief** camera frames the recessed arc below LG UP.

The two throttle pairs share left and right positions in the reviewer. Each station retains independent control IDs. The front combiner carries the only display material, `OCS_HUD`.

Choose **Pilot → Panel → Camera** to inspect the KB-26A above the magazine. Check all four aperture positions against the ivory index. **Hold for LOAD** raises the latch with the mouse, Space or Enter. Release it to restore LOCK. Check the drive and frame selector on the left with `camera_drive`, then the test button and overrun control on the right with `camera_run`. In `camera_scale`, switch from **Datum** to **Turn** to clear NO FILM independently of the latch. The counter and motor follow separate instrument inputs. The sight projects the reticle through a separate optical path. The reviewer does not simulate film transport or recording.

In **Scene → Instrument samples**, use **Datum**, **Turn**, **Flags**, **Front test**, **Rear test** and **Dim** to inspect the F-2 panels. Try **Turn** at the pilot and instructor pressure gauges, flight displays, pedestal and radar. Use **Flags** for the warning shutters. The two analogue radar tubes and the pilot RWR combine a fixed graticule with an independent luminous test trace. The [instrument guide](INSTRUMENTS.md) covers the synthetic inputs, control mappings, data interface, evidence and runtime limits.

In **Scene → Pilot sight**, use **Left eye**, **Center** or **Right eye** for a close view along the pilot's sight axis. The two eyes are parallel and 64 mm apart. **Glass grid** attaches a calibration target to the inclined optical plate. Check the L, R, upper arrow, lower 7, upper left corner and lower right dot. **Infinity** projects a 50 mrad ring and a 2 mrad dot for the static sight example in T.O. 1F-5E-34-1-1, Figure 1-19. The ring follows a common angular direction in both eyes. Set the indexer lamps from **Panel → Sight** and compare the shade in `indexer_profile` with the windows in `camera_lights` and `instructor_aoa`. **Off** leaves the clear plate. The original `camera_shade` angle now records the obstruction by the closed hood’s left mirror. Choose **Home → Forward** in either seat to restore the seated field of view.

## Rebuild from the repository root

Use Blender 5.3, Python with NumPy and Pillow, Node.js, Chrome and the content-only UE 5.9 harness. Set `CHROME_EXE` if Chrome is installed elsewhere. During the complete rebuild Blender checks clearances, exports the assembly and runs a local Node and headless Chrome check before finishing the GLB. This step uses the offline WebGL2 renderer with four-sample antialiasing. The full preview and final packet still run separately.

The Python command that Blender launches for packing needs `zopfli==0.2.3.post1`. Install it in the Python environment used for generation. This is a build dependency. It changes only the lossless DEFLATE encoding of PNG scanlines, with byte comparisons on unpacking and again after image decode. The viewer and UE need no additional codec. For an isolated installation on this worktree, the following commands put the wheel in the ignored render directory and expose it to the current shell. The install is needed only once. In a fresh shell that uses the local wheel, set `PYTHONPATH` again before starting Blender. The first import in the rebuild block checks this before the geometry pass.

```powershell
$p = 'prototypes/p11_f5f_rear_station_assembled_2seat'
python -m pip install --no-deps --only-binary=:all: --target "$p/_renders/codec_trial" zopfli==0.2.3.post1
$env:PYTHONPATH = (Resolve-Path "$p/_renders/codec_trial").Path + [IO.Path]::PathSeparator + $env:PYTHONPATH
```

```powershell
$p = 'prototypes/p11_f5f_rear_station_assembled_2seat'
python -B -c "import zopfli.zlib, importlib.metadata as m; assert m.version('zopfli') == '0.2.3.post1'"
if ($LASTEXITCODE -ne 0) { throw "Check the Python packing dependency and PYTHONPATH" }
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/generate_f5f_2seat_cockpit.py"
python -B "$p/gauge_fit.py"
python -B "$p/native_finish.py"
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/verify_eyes.py"
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/verify_enclosure.py"
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/verify_neck.py"
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/mirror_audit.py"
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/leg_audit.py" -- --previous 1581063
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/stick_fit.py" -- --previous 042b780 --previous 1581063
python -B "$p/console_profile.py" --previous 1581063
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/contact_review.py"
python -B "$p/sight_camera_check.py"
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/panel_survey.py" -- --previous 1581063
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/review_targets.py"
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/instrument_clearance.py" -- --solid-pointers
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/instrument_clearance.py"
python -B "$p/surface_compass.py"
cargo run --release -p ocs-runner -- check-asset --manifest "$p/asset_manifest.toml"
python tools/proto/ue5_env.py
python "$p/build_packet.py" --preview
node "$p/capture.mjs" --surfaces --gpu-fixture
node "$p/capture.mjs" --surfaces --gpu-fixture --hatch-diffuse
node "$p/capture.mjs" --surfaces --gpu-fixture --fallback
python -B "$p/surface_maps.py"
python "$p/run_ue.py"
python -B "$p/run_ue.py" --hatch-diffuse
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/surface_optics.py"
python -B "$p/surface_signal.py" --ue
python -B "$p/surface_compare.py"
python -B "$p/surface_compass.py" --paired
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/surface_depth.py"
python -B "$p/surface_gallery.py"
node "$p/capture.mjs" --all-cameras --gpu-fixture
node "$p/capture.mjs" --instruments --gpu-fixture
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/motion_audit.py"
python "$p/build_packet.py" --cyan
node "$p/capture.mjs" --cyan --gpu-fixture
python "$p/build_packet.py"
node "$p/capture.mjs" verify
node "$p/capture.mjs" --surfaces --gpu-fixture --match-preview
node "$p/capture.mjs" --surfaces --gpu-fixture --hatch-diffuse --match-preview
node "$p/capture.mjs" --all-cameras --gpu-fixture --match-preview
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/verify_visibility.py"
node "$p/capture.mjs" --needle-wells --gpu-fixture
node "$p/capture.mjs" --needle-wells --gpu-fixture --check-layers
node "$p/capture.mjs" --retained-gpu
node "$p/capture.mjs" --device
node "$p/capture.mjs" --enclosure --gpu-fixture
node "$p/capture.mjs" --instruments --gpu-fixture
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/motion_audit.py"
python -B "$p/instrument_audit.py" --actuated
python -B "$p/selector_plates.py"
python -B "$p/breaker_audit.py"
python -B "$p/compare_sightlines.py" --previous 1581063
node "$p/capture.mjs" --layout --gpu-fixture
python tools/blender/render_ref_comparison.py --glb "$p/f5f_2seat.glb" --pack f5e_f2_full_cockpit_2seat --out "$p/_renders/ref_vs_model_sheet.png"
python "$p/macro_sheet.py"
python -B "$p/surface_gallery.py" --history
python -B "$p/revision_check.py" --previous c7d69e7
python -B "$p/profile_ue.py" --revision c7d69e7
python -B "$p/profile_ue.py"
```

Run one renderer or profiler at a time. The first hardware sweep records the camera, light and motion inputs for Unreal. Keep the preview evidence until the final packet passes `--match-preview`. The second gallery call adds the comparison with Pass 4. Both galleries use `_renders/p5bench/gallery.html` and depend on the local image files. Leave optional browser timing experiments out of a release rebuild. The existing `--profile`, `--surfaces --gpu-fixture --phase` and `--surfaces --gpu-fixture --tile-cache` modes are available for diagnosing performance separately.

The local refit uses the existing main-panel outline at both stations. `gauge_fit.py` reads the packed cases, their glass seat, the control clearance, mounting screw footprints and chart openings for seated and translated eyes. `native_finish.py` reads the embedded textures, contact strips and material factors. Run both before importing. The [instrument notes](INSTRUMENTS.md) separate specified dimensions from estimates. No change to either design eye, grip pivot, pedestal origin, bow, panel width or console length is needed.

The standard camera sweep above records the comparison images on hardware. The final `--all-cameras --gpu-fixture --match-preview` call repeats the same 492 captures on the same adapter and compares each complete PNG with its preview. Check the two manifests `_renders/cameras_hardware.json` and `_renders/cameras_hardware_final.json` for the input and replay hashes. For an independent SwiftShader sweep use `node "$p/capture.mjs"` instead, after saving any images you still need. It replaces the ordinary PNGs. Hardware and software can produce different pixels. Give `--gpu-fixture` a specific test name. The harness checks the renderer string and rejects software fallback.

Use the same adapter for both instrument sweeps. The hardware path records the browser, model, packet and ordered PNG hashes in `_renders/instruments_hardware_preview.json` and `_renders/instruments_hardware_final.json`. It checks every image, including the empty sky frame at the hatch crank. The hardware comparison of the uncut and retained models records both GLB and packet hashes, the camera plan and the actual adapter in `_renders/retained_frames_hardware.json`. Its pixel comparison is identical to the software version. Use `--retained` for that version. Omitting `--gpu-fixture` from both instrument sweeps, cyan, enclosure and layout keeps those checks on SwiftShader. Keep `--profile` as the software baseline and `--device` for the alternating hardware benchmark.

Each `--instruments` sweep includes both `verifyInstruments` and `verifySelections` and records `_renders/instruments.json` before capturing the image series. For a standalone control check, `node "$p/capture.mjs" --instrument-check` stops there. The full sequence already records the controls on preview and delivery.

The two `--hatch-diffuse` captures supplement the full noon sequence with one overcast setting for every camera, in both renderers. They use separate files under `_renders/p5bench/hatch` and `_renders/p5bench/hatch_ue`. The final browser replay checks the preview pixels and measured inputs again. Keep the noon controls, both independent empty-sky captures and the 29 opening images per engine. See [rear canopy measurements](SURFACES.md#rear-canopy-motion) for the three noon grayscale misses and the two contrast tests.

The layout check measures the viewer at seven sizes from 320 to 1,920 pixels wide. It also exercises the camera list, category tabs, seat filters, control search and sample reset. See `_renders/layout.json` for dimensions and the accompanying `layout_*.png` files. The capture script compares control IDs on screen with the delivered GLB, first as a complete set, then by station and again after clearing the station filter. It also checks the compact home layout separately from the full list, the paired area buttons, multi-control operations, exact search, linked hardware, selection without actuation, and reset. `review_areas.json` supplies groups, captions and preferred cameras. `review_targets.py` checks rest-pose sightlines to samples of the actual control surfaces and ranks clear cameras by position, projected size and visibility. The saved `review_routes.json` must match the current asset, camera poses and group definitions. A clear sample cannot guarantee a whole unobstructed part or a legible label. See `review_sightlines.json` for the samples, including blocked locations.

The camera and wall checks use the exported geometry. `sight_camera_check.py` checks the ledge across all eight side pockets, the continuous wall under the windscreen bow, the latch slot, alignment and bore and the full aperture-ring clearance to the combiner. `motion_audit.py` replays measured motion including intermediate positions against the fixed casting. The results are in `_renders/sight_camera.json` and `_renders/motion_audit.json`. Check `pocket_lg` beside the yellow handle and the five matching return views for steps or thin bright lines. Check `camera_head`, `camera_top`, `camera_forward`, `sight_left` and `sight_right` for lens placement and obstruction.

Use `main` and `aft_main` to check how much grey backing shows between cases. Repeat from the pilot and instructor eye positions. The panel cameras are 235 mm lower and 66 mm forward, which exposes more of the casting under the brow. `panel_survey.py` measures the indexed case edges and projects a 2 mm grid onto a fixed 870 × 312 mm rectangle on each panel plane. The percentage in `_renders/panel_fit.json` is the share of that entire rectangle where the first opaque surface is the casting. It includes the bent ends. The centre region covers the middle 730 mm. The survey measures from the top of the airspeed and attitude cases to the brow, including any lights or placards in between. A null distance means another part hides the lip along that line. Use the control and scale tests to check operability.

All reference sheets stay in the ignored `_renders` directory. The packet contains only the generated model and its renders. The report records native Interchange component tags, hierarchy checks, design eyes in centimetres, the HUD material slot, texture settings and luminance samples. Comparing the upper and lower inner edges checks relief direction under a common key light. Exposure, reflections and tone mapping differ between renderers.

Blender 5.3 treats braces in a temporary directory name as template syntax. If the local sandbox supplies such a path, set `$env:TEMP = (Resolve-Path "$p/_renders").Path` and `$env:TMP = $env:TEMP` in the comparison process before invoking `render_ref_comparison.py`.

## Pass 1 measurements and limits

The front glass uses the original Blender UV island. The generator captures it before the common solid-hardware packer, establishes exact position order, restores the island and compares the exported float values. Its 146 × 110 mm frontal aperture has center UV (0.5, 0.5). The review shader maps an eye ray to the inclined aperture at the design datum. A parallel ray from the other eye therefore samples the same point. The physical aperture still clips the graphic during a lean. The straight-alpha RGBA8 test texture uses the same upload path as the optional byte-buffer input. The UE import test checks the display binding and draws a transient angular ring and dot for the review scene. The marked calibration grid and direct RGBA buffer input remain browser checks. A simulator would supply per-eye matrices, a live image and optical alignment.

`verify_eyes.py` reads the **delivered GLB**. It records mesh and UV validity, a per-eye BVH sweep, first surface crossed from the design eye, pad clearance, canopy height and forward rays in `_renders/eyes.json`. Optional `-- --baseline` after the script path measures the incoming file if `_renders/archive/042b780/f5f_2seat.glb` is available. Test coordinates use Blender X right, Y forward and Z up in millimetres. The eyes stay at the specified datums for a straight-ahead centered pose. For each head orientation, the test rotates the eye midpoint about a neck point 75 or 90 mm aft, adds the prescribed translation, then offsets the two eyes by half the IPD along the rotated right vector. IPDs are 58, 64 and 72 mm.

Each eye uses a square 100° frustum. Triangle clipping covers the full near pyramid including corners. A separate segment test to the moved eye includes transparent skins. It catches viewpoints that have passed entirely through the seat or canopy.

| Sample family | Eyes per seat | Crossings, both seats | 3 mm clips, both seats | 40 mm clips, pilot / instructor |
|---|---:|---:|---:|---:|
| Level turns from −90° to +90° | 444 | 0 | 0 | 0 / 0 |
| Turn with pitch to ±65° and roll to ±15° | 1,872 | 0 | 0 | 140 / 140 |
| Lateral, forward, vertical and mixed lean | 504 | 0 | 0 | 12 / 72 |
| Shoulder check from 90° to 180° with torso motion | 1,368 | 0 | 0 | 0 / 14 |

At Pass 1 both seats retained the design eye and had a 148.295 mm gap to the center of the cushion, previously 85.651 mm. With 64 mm IPD, minimum signed pad gaps at 90° are 43.021 mm and 31.167 mm for the two neck radii. The worst level turn in the sweep leaves 27.167 mm along the pad test ray. The closest visible surface in the nominal families is 5.0345 mm deep during a 145 mm downward lean. A 3 mm cockpit layer clears these samples. The 40 mm layer clips 378 of 8,376 eye positions. Test the smaller near plane with separate cockpit depth, actual per-eye frusta and tracking on target hardware before adopting it in a runtime.

The shoulder path includes ±145 mm sideways, 135 mm forward and 15 mm up. **Stress tests exceed the usable envelope.** Turning a fixed neck past 90° toward check-six crosses the cushion in 416 of 1,368 samples at each seat. The aft translation stress crosses a surface in 60 of 72 samples at each seat. The upward stress crosses 30 of 72 at the pilot and all 72 at the instructor, even though the instructor's near-frustum test alone reports no clips. Vertical crown heights at the datums are 298.829 and 206.259 mm. These point-eye tests cannot certify head, helmet or headset clearance. The simulator needs a tracked boundary response to actual seat and canopy collisions.

At the instructor center, the lower opening originally spanned −1.15° through horizontal at 0.05° sampling. The new indexer housing leaves −1.20° through horizontal clear. Each forward horizontal ray at ±29, 32 and 36 mm meets the fixed front windscreen bow. These physical obstructions are consistent with the tandem arrangement visible in study views 02, 13 and 14. The bow and seat remain in the sightline. Off-axis rays through ±140 mm of lateral displacement are recorded separately.

## Renderer checks

`capture.mjs --profile` loads the local packet in offline headless Chrome and writes `_renders/profile.json`. If the archived packet is present, it measures that file in the same process first. A browser-side counter observes actual WebGL2 draws and buffer uploads. The timed runs use 1,200 × 800 images and a warm-up before seven samples per camera. CPU submission time, GL elapsed queries when available and synchronous one-pixel readback time are separate observations. The harness explicitly uses ANGLE SwiftShader. Software timings vary with host load and cannot establish frame rate on a headset.

The optimized renderer reuses immutable GLB accessor buffers and native index types. Each instance carries a matrix, independent emission or shutter reflectance and selection. One proof per closed shell checks welded-position edge orientation and positive volume. Open skins and unresolved cases remain double sided. Nearby opaque bounds fall back to two sides. Blended layers draw in depth order, with the single closed outer wheel shell drawn once. The occlusion test accepts only an entire moving bound behind a fixed opaque triangle and inside all three of its projected edge planes for that eye. The moving canopy and mirror surfaces cannot block other draws in this test. Control transforms are updated even when hidden.

The `#diagnostic` harness compares the optimized view to all primitives drawn separately with fixed vertex attributes and identical surface sidedness. A separate two-sided run measures shading changes and compares flat coverage masks. `--diagnose` highlights the latter shading differences in local `profile_*_delta.png` images. Wireframe line buffers are allocated on first use. A second draw checks for reuse. The original Pass 1 texture estimates cover the 21 source images as uncompressed RGBA8 through the 1 × 1 mip, excluding render targets, dynamic sight, driver overhead and staging. Repacking the three instructor maps to 2048 × 1024 preserves their native texel pitch and reduces the estimate from 432 to 400 MiB. GPU texture compression would require separate runtime format and fidelity tests.

Use `_renders/web_mount.png` and `web_mount_lit.png` for the front wheel, with the `web_aft_mount` pair for the instructor. `_renders/hud_*.png` contains both eyes at all three IPDs. `profile_front_*` and `profile_aft_*` include native-size neck turns and shoulder checks. The flow indicator buttons show the mechanical black and white states. The lens tests drive one indicator at a time and include an independent handle stroke, selection and a hidden control returning into view.

The Pass 1 comparison used incoming GLB `4b46f4615fe5` and revised GLB `6072aa4dc86c` in Chrome 159 on SwiftShader with 4× MSAA. Millisecond values below are medians from one run. The startup buffer count includes static geometry, index buffers and the instance stream. It excludes image uploads. The revised packet has 356 distinct geometries, 46 material states, and 361 batches before visibility tests. The individual lens materials and control IDs remain available in the GLB.

| Metric | Incoming pilot | Pass 1 pilot | Incoming instructor | Pass 1 instructor |
|---|---:|---:|---:|---:|
| WebGL draw calls | 717 | 232 | 717 | 250 |
| Submitted triangles | 249,974 | 116,375 | 249,974 | 179,612 |
| CPU submission, ms | 3.5 | 1.3 | 2.9 | 1.7 |
| Elapsed GL query, ms | 631.457 | 614.260 | 995.130 | 943.346 |
| Through synchronous readback, ms | 653.0 | 626.4 | 1,021.3 | 964.1 |

The initial buffer allocations fell from 4,303 calls and 23,551,176 bytes to 951 calls and 8,056,526 bytes. The instructor atlas covers 1,180,153 distinct texels in both revisions when rasterizing rounded UV triangle vertices with Pillow. Its estimated occupancy changes from 28.137% to 56.274%. The sum of absolute UV triangle areas including overlaps changes from 28.942% to 57.887%.

All 74 optimized frames matched every byte of the full reference with the same surface sidedness. A separate 16-view comparison against two-sided opaque rendering found 6,711 shading changes and 445 partially covered mask pixels, with a maximum mask difference of 128/255 and no whole-pixel loss. The first wire view allocated 2,029,740 bytes and the repeat allocated zero additional bytes. All 66 individual indicator tests produced a visible change. At 18° vertical field of view, 1,200 × 800 and 58 / 64 / 72 mm IPD, the physical target moved by 231.421 / 255.425 / 287.315 pixels between eyes. Infinity mode stayed within 0.03 pixels. The RGBA8 input check cleared, replaced and restored the sight image exactly.

The exported GLB has no collapsed geometry, zero-area UV triangles or opposing tub center walls. The exported normal, tangent and bitangent lengths all exceed 0.9999. The default Nanite import produced near-zero tangent and bitangent messages on the two tub meshes before a second full-resolution rebuild. The P-11 importer now constructs a transient glTF scene pipeline using the installed hierarchy, normal, material and collision settings and requests full LOD0 at first import. It checks for any unexpected Nanite rebuilds and reports the mesh diagnostics.

### Independent comparisons and UE measurements

After regenerating all paired views, run `python -B "$p/revision_check.py" --previous 042b780`. Substitute the actual previous commit when checking later revisions. The incoming 042b780 contract is always checked as well. This verifies the embedded GLB, camera poses, PNG and CSP digests, budget, identity of prior controls and needles, UE tags, mechanical coverage and closures.

For a separate renderer measurement run `python -B "$p/profile_ue.py"` or add `--revision 042b780` to profile the original GLB. The harness uses a transient scene and one measured eye capture per editor tick. The working model also updates the visible mirror feeds. A stationary control holds their previous views to isolate the cost of updating them. Archived models use the legacy lighting and import materials as a separate baseline. Each camera has five warmup frames and twelve timed samples. The synchronous pixel readback includes CPU and GPU work. It measures neither GPU-only time nor stereo frame rate. The sky-only control must have zero mesh rows. The per-pass CSV lists mesh draw commands before final driver submission. UE ListTextures reports the current loaded mip size of the cockpit textures separately from whole-device memory. Check the `profile.json`, `textures.json`, PNG and CSV files under the printed `_renders/profiles/` folder.

The local comparison viewer at `_renders/compare.html` reads archived unaltered render pairs. To regenerate it from the captured history run `python -B "$p/compare_revisions.py"`. Each `_renders/archive/<short commit>/` contains `stage.json` with a numeric `pass` and short `title`, the GLB, import report, packet and local PNGs. The viewer needs this ignored archive. Only `review_packet.html` is a portable, single-file interactive delivery.

## Existing inspection views and mechanical checks

The camera buttons include switch hardware, canopy jettison, both AoA indexers, the mirror faces and rear mounts, the console joins, rack skirt and cowl, the flap drum, and the three canopy bows. The 21 labeled WebGL2 close-ups are in `_renders/polish.png`. `_renders/macro_comparison.png` places the local study material beside the WebGL2 views. The two illuminated AoA captures turn on all three lamps together for inspection.

The 27 extra matched cameras for the twelve changes are grouped in three local sheets. Each row shows WebGL2 on the left and UE 5.9 on the right.

- `_renders/polish_1.png` covers the canopy profile and tangent, rack ends, headbox, straps, hips and hose runs.
- `_renders/polish_2.png` covers the inlets, camera, both trim areas, instructor brow and windblast deck, mode lights and radar case.
- `_renders/polish_3.png` covers the fuel lamps and jettison handle, aft seal, posts, striker, sidewall returns and inspection wells.

For the VR inspection, open these sheets in `_renders`. The first three pair the same views in WebGL2 and UE 5.9.

- `vr_rails.png` shows all three arch feet, the fixed bow shoe and the closed seal along the front, slope and rear runs.
- `vr_corners.png` shows both ends of each dashboard, the rear radar underside and both check-six corners at each seat.
- `vr_mirrors.png` shows the two design eyes and four mirror close-ups. UE 5.9 skips the main-view real-time SkyLight pass for SceneCapture2D. The original offscreen scene used a refreshed movable SkyLight. The current transient materials read independent scene and depth captures from translated virtual pupils. The import report records the mean brightness of each mirror face at the design eyes.
- `vr_cyan.png` collects 64 local WebGL2 inspection angles against a bright cyan background. These include 20 close-ups, 20 enclosure views and three additional head positions on each side of each seat. The last 12 views inspect each brow and both shoulders with parallel eyes 64 mm apart. The diagnostic uses the same GLB in a separate `_renders/cyan.html` file.

The instructor mode strip follows the four windows in Fig 1-14. The existing `rear_fcs_lamp`, `rear_camera_lamp` and `rear_mode_lamp` bindings drive MSL, DF and GUNS respectively. `rear_manual_lamp` drives MAN separately. All four emit white light.

For the main panel review, open `_renders/main_panels.png`. Its ten rows pair the same camera stations in WebGL2 and UE 5.9. Both full panels, the flap and gear fittings, the curved hood returns and the engine dials are included. The original PNGs remain local. Their hashes and camera coordinates are recorded in `panel_details` in the import report.

The generator checks the full meshes before removing buried faces. It groups geometry by rigid parent so moving hardware cannot hide a fixed surface. It tests opposing mounting planes and samples both hemispheres at seven positions per triangle, retaining the polygon if any triangle is exposed. The 176 camera presets and a grazing view past the port headbox also protect visible faces using a 324 by 216 grid and direct rays to the remaining candidates. This is a sampled visibility test. Both full seats, the console wells, flap and gear mountings and inlet recesses are retained intact. After trimming, sight lines through the full aft diaphragm, its corner returns, the windblast closeout, four wall joins and four trim joins check that the opaque structure blocks daylight. A second sweep checks the sill seals across both rails at 1 mm intervals. The four upper corners of the panel carriers each have 480 additional rays through the flange return where it meets the liner. See `closure_rays` in the report.

The generator uses complete rotational sections on the controls. It checks the bezel seats once per degree, measures the flap bores and rotating envelopes, and verifies the 5.5 mm acrylic plates against the casting. It also checks hood clearance, the spacing of the engine instruments and the 43 positions of each gear handle. At canopy closure it tests for overlapping coplanar triangles on the lid, windscreen bow, seals, windblast screen, intercockpit structure, hinge pins and upper sill lands. Shared edges are allowed. `bow_split_mm` measures longitudinal separation at the left and right lower bow lands. The rear rack check also measures the vertical distance to the offset radar case. See `clearance` in `ue5_import_report.json` for the measurements and minimum forward stick separation.

The clearance sweep samples pitch and roll together at one-degree intervals. It checks the seats installed, the handgrips in motion and the canopy through its full travel. Intended bearing and sealing contacts are listed in the report. The test covers cockpit fit and excludes seat deployment.

## Pass 2 enclosure checks

The original 102 presets retain their camera stations. Each seat has a level view, a whole enclosure view with an 84° vertical field of view, a pedal-bay view, a close-up of the heel and crank, a sidewall detail, two shoulder checks and a view across the padded brow. Four additional cameras show the canopy catch, aft hinge, windblast foot and rear canopy rib. See the matched WebGL2 and UE 5.9 sheets in `_renders/enclosure_1.png` through `_renders/enclosure_4.png`. The WebGL2 captures also show the canopy lifted, both levers operated, and the left toe brake fully depressed at either end of rudder travel for both stations.

The pre-batch mesh tests cover 33 rudder positions × 14 toe angles at all four pedals in addition to the original sweeps. The `clearance.enclosure_contacts` measurements in `ue5_import_report.json` check the tongue and pin gaps, the pressure wall behind each liner return, the concentric hinge journals and the clearance between the cast brake pedal and the crank. Pass 2 used one common lid. Pass 4 replaced it with two separately articulated hoods and their own links. The aft service leads have both ends fixed to their respective parts, clear of the moving split.

In Pass 2, `verify_enclosure.py` checked the common lid against each lever at every degree from 0° through 45° of handle travel and 0° through 38° of hood travel. In Pass 4 the exported geometry test checks both hoods against both levers in 7,728 combinations. It also checks 252 linkage settings and 1,764 opposing positions. See `_renders/enclosure_motion.json` for the asset hash and results.

For GLB `333ae8e46336`, all 4,795 pre-batch poses, 3,588 exported canopy and lever pairs and 215,407 closure rays passed. Both seats retain 127.285 mm minimum forward stick clearance to the pedestal. The outboard and inboard toe roller ends each clear the crank by 0.55 mm. All eight openings in the side liners have 13.5 mm of depth to the recessed return.

The `--cyan` build also writes the 20 enclosure presets and 12 stereo cameras to `_renders/enclosure_views.json`. Run `capture.mjs --enclosure` against the final packet to compare the same 32 poses at 1,200 × 800 with every primitive drawn individually and again with instancing and culling. The test records both counts and pixel differences in `_renders/enclosure_profile.json` and fails if any pixel differs. `--profile` runs the original 74 views and 15 additional instrument and indicator states separately.

In Pass 2, across the same 8,376 nominal eyes, the nearest surface lies 6.0 mm from an eye and minimum forward depth in the near frustum is 5.0345 mm. There were zero surface crossings, zero clips at 3 mm and 378 at 40 mm. Both pad gaps remain 148.295 mm. The stress cases and physical limits described above still apply.

Fittings and exposed returns are visual reconstructions. Their small internal dimensions, hidden attachment points and cable routing are inferred where the study views do not show both ends. The reviewer moves the canopy, controls and levers independently. Lock sequencing, seal inflation and a pressure-system simulation are outside this asset.

## Additional sightline and surface checks

The eye sweep also measures the visible level horizon at 0.005° intervals across ±20° and ±90°. Each horizontal direction is counted for either eye and for both together. Glass transmits and opaque frames block. The result is geometric coverage at the design datums without crew or helmet. It cannot certify usable peripheral vision in a headset. Clock and pitch trim use 0.5 mm grids over their clear faces from the center and all six eye offsets at each seat. The rays stop 5 mm ahead of the spindle to exclude the dial's own mechanism.

`contact_review.py` fails the current build on a potentially visible overlap between coplanar faces with equal or opposite normals. Archived models get the same diagnostic with no assertion. Run it on the delivery or add `-- 36817a6` after the script path to read the archived Pass 1 GLB. See `_renders/contacts.json` or `_renders/contacts_<commit>.json`. It groups triangles by quantized plane, checks overlap on both triangles' separating axes and casts towards the intersection from the eyes and inspection views. The ray test checks the centroid using a conservative cone around each camera. It can include off-screen geometry and miss very small, partially occluded and moving overlaps. Use the report to guide close inspections and preserve the separate swept motion and canopy contact checks.

The same report records control visibility under `occlusion`. Each key lists blocked eye offsets in cabin millimetres and the two most frequent occluders. Tests seek any unobscured triangle center on each binding or its gimbal child, ignoring alpha-blended surfaces as obstructions. The test includes the center eye, 58/64/72 mm eye pairs and six translated positions. It uses the GLB at rest and assumes you can turn to look directly at each point. Closed guards and the far surfaces of handgrips can legitimately hide hardware. Check the open or articulated poses in the packet and assess legend readability separately.

## Hardware measurements

To add an accelerated WebGL measurement, run `node "$p/capture.mjs" --device` separately. This uses Chrome's default graphics adapter and requires `_renders/archive/042b780/review_packet.html`. It alternates the original and current offline packets in three pairs, reversing the order for the second pair. See `_renders/device.json` for the renderer, 1200 × 800 viewport, draw and buffer counters and seven warm samples per camera per run. The timer query can be absent or disjoint. Keep the sample count with any median. Software fallback raises an error instead of producing a hardware result.

Both comparison modes check the original packet against its committed SHA-256 before accepting 21 loaded textures. The current packet, cyan proof and pre-trim comparison each require 24. Copy the unmodified archive as binary to preserve its exact bytes.

The optional `profile_ue.py` also measures whole-frame RHI counters in UE 5.9 using CsvProfiler. See `rhi.json` beside the five `profile_*.png` captures. Each seat gets a sky control, center and two independent parallel views at ±32 mm. Only the control hides the imported mesh components. Each position receives 24 warmup ticks followed by 48 measured captures, one per editor tick with no forced readbacks for this series. The report keeps the middle 32 to avoid capture transitions and preserves the complete CSVs separately. It checks that the sky control has no base, depth or translucency draws.

`RHI/DrawCalls` counts the entire offscreen editor frame, including its atmosphere and post-processing. Subtracting the control median estimates the added workload. `RHI/PrimitivesDrawn` spans all passes. `GPUTime` and `FrameTime` are whole-frame milliseconds. Frame time includes editor pacing. `GPUMem` includes the editor's other resources. Only `textures.json` isolates imported texture mip sizes. These measurements do not test simultaneous stereo, installed cockpit display feeds, flight simulation, headset cadence or end-to-end latency.

### Independent instrument and marking inspection

From the repository root, run `python -B prototypes/p11_f5f_rear_station_assembled_2seat/instrument_audit.py`. This uses the same Python, NumPy, Pillow and headless Blender as the other tests. Use `--revision bdd6597` to repeat the historical measurement without changing the working files. Current output goes to `_renders/instrument_audit.json` with `ink_*.png`. A historical run uses `_renders/ink_before_<revision>/`.

This test reads the exact GLB. Each needle, its rigid inserts, each rotating card and the course deviation bar have a swept annulus in their actual shaft coordinates, with 0.15 mm clearance to non-bearing surfaces. The test clips obstacles against both depth limits before finding the minimum and maximum radius. It also checks moving envelopes against each other. Only the small central bearings including the 1.7 mm oxygen-meter bosses and the wet-compass post have intentional engagement. The bound includes the full rotation and both extrema of the lateral slide, independent of which displayed values are reachable. The six OFF flags and two sliding range warnings also have a continuous motion test. Each full rectangular sweep is enlarged by 0.15 mm and checked against the surrounding instrument in the local slide frame. Two additional standby aircraft symbols move 3.8 mm on paired guides. The same expanded envelope permits only the two 1.22 × 6.24 mm rail footprints at a measured running gap of 0.04 ±0.001 mm at the bearing surface. A complementary BVH and support test in `instrument_clearance.py` moves the actual shaped strips in steps of at most 0.05 mm. Optical surface changes, such as the rolling digits, are separate packet checks.

The colour test samples red, green and yellow atlas texel centres between 59% and 99% of dial radius, grouped into sectors of at least six samples. It traces the centre and left and right design eyes at 58, 64 and 72 mm IPD. It checks that fixed opaque hardware leaves the markings exposed, omitting animated instruments and retaining mounting hardware. The four oxygen scales have a further check over the semicircular band of light ticks and digits in each control-plate atlas. They use the actual local spindle positions. The test retains the opaque rim and omits the moving hand. In an early build the quantity and pressure faces looked clear from in front but lost some low-end graduations from the seated angle. A second pass measures selected light-coloured markings on rectangular artwork islands against all opaque geometry at the exported rest pose. It adds 110 mm side leans and two fore and vertical offsets. The offsets in the report use the glTF frame, in mm.

`ink_windows.png` shows each family of digit and flag sheets. The check visits all declared digit positions and both pitch limits on the GLB, verifies bounds and distinct window rasters, and groups equivalent sheets in the illustration. This includes individual drum digits that share a channel. The HSI's two apertures share one TO/FROM strip in each seat. A separate check reads both triangles at their actual texel centres, verifying neither, upper only and lower only. The two range warnings are tested as mechanical slides rather than scrolling artwork. The aircraft model remains responsible for valid combinations of digits and indications.

In the local ink maps grey means visible from both 72 mm eyes. Blue means obstructed in one, amber in both, pink in every tested pose. Read the map together with the rendered controls. Outlines, mounting circles and stripes can pass behind equipment, and parts of the lettering can be hidden in a legitimate pose. These are targeted geometric diagnostics. They do not measure optical clarity, lighting, head comfort or headset readability.

After recording control poses with either `capture.mjs --instruments` or the standalone `--instrument-check`, run the current audit with `--actuated`. The audit applies both raised chart-door transforms and each of the three rear ejection selector positions from that recording. It composes the measured selector pull with each turn and repeats with the handle seated. It traces the actual PRESET and SET legends within each tray, the selector lettering and its index marks from all seven design origins and four additional leans. It excludes the button outline and the decorative sweep arc under the paddle, and fails if any sampled legend point is blocked at a design origin.

The indexer audit sends 45 interior points per triangle on the actual luminous faces to the same eleven origins. It reports any masked points in the translated views and rejects an obstruction at any of the seven design origins.

The fixed white-ink test uses bright centres on the 37 circular plates between a 3.45 mm boss exclusion and 99% of face radius. It joins centres touching by an edge or corner and counts each connected patch of at least three as a stroke. The report lists the largest percentage of a stroke hidden by fixed hardware in any single eye. It rejects any completely hidden patch at a seated origin or any obstruction on the four hydraulic scales. In the E3 ink illustrations the circular ink shows the fixed-hardware test, with pointers omitted. The rectangular patches still show complete rest poses. A connected patch can include adjoining marks. Inspect the actual images to judge spacing.

The three extra `legends` entries cover both HOOK PUSH plates and the instructor VIDEO TRIM label. They use the same brightness cutoff of 95/255 on the generated engraved surface. They repeat all eleven views and add ±110 mm sideways while 110 mm forward, a 145 mm rise, a 65 mm drop while 110 mm forward and the specific camera from `views.py`. The `blocked` list is in this order. All sixteen views must now clear every selected bright point. Another 231 checks cover the pedestal radios, external stores and regulator plates across eleven combinations. See `coverage.hardware` for the blocked count from each eye. The UHF housing and the extended locking switch can cover parts of OFF and ALL PYLONS from a rightward lean. The left eye and centre must retain both markings.

### Measured control pairs

After `node prototypes/p11_f5f_rear_station_assembled_2seat/capture.mjs --instruments` or the shorter `--instrument-check`, run `blender -b --factory-startup --python-exit-code 1 -P prototypes/p11_f5f_rear_station_assembled_2seat/motion_audit.py`. The offline reviewer records each physical shaft's world matrix at every detent or at eleven continuous samples in `_renders/instruments.json`. Shared input aliases use their common physical shaft. The two-position covers and their enclosed SET buttons contribute the actual endpoints. The Blender check pairs every unrelated actuator, including rigid descendants at the packet's displayed rest state. It inserts rigid interpolants along the short arc between recorded stops. The covers use 1° intervals through 105°, paired with 35 positions per toggle or 19 per SET button. Box separation eliminates disjoint pairs before exact surface tests. For the seven release or adjustment handles the test measures stroke sign, axial travel and penetration past the first fixed face on the centreline. The same audit measures the contrasting insert on each calibrated pointer relative to cabin right in its own mounting plane. The measured angles at all 83 stops must agree with the targets within 0.01°. Results go to `_renders/motion_audit.json`.

This supplements the dedicated Blender checks of linkages, coupled axes and static hardware. It tests sampled pairs of moving components, with other controls at rest. It cannot certify every simultaneous combination, physical hand access or real-time integration.

Run `python -B prototypes/p11_f5f_rear_station_assembled_2seat/selector_plates.py` after recording the matrices to inspect `_renders/selector_plates.png`. The chart reprojects the exported triangles along each selector shaft, with the delivered label textures behind the moving knobs. Each position comes from the browser readback. The caption gives the intended stop. Check the artwork itself for alignment, touching characters and lost strokes. This is a depth-buffered, unlit local diagram using nearest texels and a 44 mm inspection slab. Use the actual cockpit views and the independent seated rays for occlusion and finish.

`breaker_audit.py` checks whether a breaker or its retaining ring covers the print on its own panel. It projects the exported triangles of all 110 buttons onto the actual atlas samples. Review `_renders/breaker_clearance.json` for the six fitted plates. The four console panels and front pedestal each use the centred view, both eyes at 58, 64 and 72 mm IPD, two lateral offsets, three raised and forward eye positions, a low forward view and a close inspection. The shelf faces away from the seated instructor, so its two checks use access views. This local test excludes other hardware and says nothing about visual acuity in a headset.

The angular check records the browser's world matrix at all interpolation knots and halfway between them, including each independent angular input on a shared spindle. It measures the change of a local spoke around the installed shaft against the GLB mapping. It tests each of the 59 physical pointer tips against the upright direction at those samples. On the four oxygen dials it also tests every marked tick and the midpoints. Both angular tests require less than 0.01° error. This verifies what the programmed calibration does. Its accuracy relative to an original flight instrument still depends on the evidence for the scale.

### Instructor visibility close to the horizon

Run `python -B prototypes/p11_f5f_rear_station_assembled_2seat/compare_sightlines.py --previous 1581063`. The test loads the recorded and current GLBs, treating the same glazing as transmissive as in `verify_eyes.py`. It casts parallel, distant-world rays at 0.05° intervals across ±8° azimuth and ±5° elevation. Each 321 × 201 grid has 64,521 directions. Alongside the centreline diagnostic and 58, 64 and 72 mm IPDs are 64 mm trials from ±75 mm sideways and ±40 mm high or low. `_renders/aperture.json` reports separate counts of directions gained and lost by either eye and by both eyes. The `zero` entry is a single eye at the midpoint for comparison with the centreline elevation test.

In `_renders/vr_instructor_field.png`, dark blue, slate and light blue mean no eye, one eye and both eyes have a clear ray, respectively. The right column shows where the number of eyes with a clear ray decreased or increased. The loss count in the left margin covers only directions that used to have binocular coverage. These are angular samples through the cabin geometry, independent of shading. They do not model an exterior airframe, eye adaptation, eye relief or headset optics.

### Vertical neck position and stereo sensitivity

Run `blender -b --factory-startup --python-exit-code 1 -P prototypes/p11_f5f_rear_station_assembled_2seat/verify_neck.py`. Add `-- --revision <commit>` to measure a recorded delivery. See `_renders/neck.json` and `_renders/neck_<commit>.json`. The original verification remains unchanged.

This separate sensitivity test repeats all 8,376 turn, tilt, lean and shoulder eye samples with the effective rotation point 0, 45, 75 and 90 mm below the eye midpoint, retaining both original fore and aft radii. The eye moves by the rotated vector from the chosen pivot to the eye, plus the recorded translation. A fifth scenario repeats the 90 mm drop with 15 mm of extra forward torso translation only in the tilt set. All unshifted results are retained. These are geometric sensitivity trials. The parameters are neither measured neck anatomy nor instructions for moving a tracked camera.

The first ray detects a surface crossing even when a displaced eye sees through the shell. Only eyes that have not crossed are counted in `clip_3` and `clip_40`. The `one_eye` entries count pairs where only one eye has crossed or would clip at the specified near plane. A 3 mm clip is also counted at 40 mm. The clips cover the entire original 100° square frustum. Near-plane choice, user tracking limits, calibrated eye transforms, guard responses and actual headset comfort need runtime and owner verification.

## Pass 4 controls, seats and fitted hardware

Use the seated views to judge the installation. Search by camera ID for inspection details. The macro cameras can sit beside a mechanism or below a panel. They supplement the design eyes and the original 176 projections.

An intermediate Pass 4 export (`cd0580e7`) retains the two design eyes. The straight ray aft measures 159.146 mm to the cushion at both seats. Across the 41,880 eye positions of the five neck and torso trials, no eye crossed a surface or clipped at 3 mm. At 40 mm, 1,862 eyes clipped. The closest eye approached to 3.990 mm. A person can meet the cushion before an eye crosses it. Check steep upward looks, sideways turns, the upper rear frame, and full aft-left stick travel with a seated user. The register separates these fit estimates from actual mechanical clearance.

| Area | Camera IDs | What to inspect |
| --- | --- | --- |
| B-8 | `b8_port`, `b8_trim`, `b8_trigger`, `b8_search`, `rear_b8`, `boot_zipper`, `boot_screws` | Moulded palm, inset checks, two trigger stops, thumb switch post and the sewn boot |
| Power | `pilot_thumb`, `rear_thumb`, `power_track`, `pilot_lifts`, `rear_shanks`, `power_gate` | Slide, brake rocker, separate throttle hands and pilot lift gate |
| Gear and emergency equipment | `gear_retainer`, `down_lights`, `alt_bore`, `pilot_arch`, `chute_barrel`, `jettison_guide`, `rear_jettison_guide` | Axle bearings, press-to-test travel, release seals, hook retainer and staged chute pull |
| Switches and selectors | `master_hinge`, `pilot_fuel_guard`, `toggle_lock`, `jett_sleeve`, `armt_light_face`, `sequence_index`, `sequence_side` | Open channel, pin, lock plunger, plate margin and actual arrow at the stops |
| Pedals and rack | `pedal_web`, `pedal_beam`, `pedal_liner`, `adjust_shank`, `aft_adjust_shank` | Brake axle, boot roller, cast toe web, sloped adjustment guide and retained sleeve |
| Service equipment | `lamp`, `light_tail`, `tool_pin`, `left_bank`, `armament_bank`, `map_pressing`, `shelf`, `shelf_bus` | Lens stops, pull pin, seated breaker crowns, pressed case lid and controls behind the instructor |
| Seat | `headside`, `flange`, `blade_line`, `seat_trim`, `brace_side`, `firing_blade`, `latch_pivot`, `lap_belt` | Retained pad, canopy breaker blades, linked handgrips and legbraces, HBU mechanism and webbing |
| Crew leads | `oxygen_retainer`, `oxygen_adel`, `oxygen_tip`, `g_cap`, `g_plug`, `g_gas`, `g_kit` | Fixed sockets, oxygen and interphone lines, anti-G spring cap and the forward dual gas fitting |

### Reading the checks

* `_renders/clearance.json` contains the assembly checks and the original named parts before batching. `installed_sticks` reuses the B-8 direction, seating and two-axis tests. It also checks the search post at 27 angles. `power_controls` checks 22 addresses including two lift aliases. The slide bed, guide lips and shoe are tested with the physical 8.4 mm fore-and-aft stroke.
* `installed_seats` measures the pad at 35 sagittal sections, both fixed blade mounts, the wiring, attachment paths, couplings and the pressure-hose retention. The pad keeps its broad head support and the existing blade heights. A seated view can legitimately lose sight of a strap, pedal or lamp. The flap trunnions and the stationary radar elevation pins retain their entire working surfaces inside the housings.
* `_renders/instrument_clearance.json` checks the exported surfaces. `deck`, `trim`, `hotas`, `switches`, `rotaries`, `seats` and `air` include fit and actuator-specific measurements. The moving release shafts and bored switch guards must clear the stationary structure over their full sampled paths. The adjustment rack is checked in its own tilted frame.
* `_renders/motion_audit.json` repeats those measurements using the browser transforms. `per_control` gives each physical actuator its measured and interpolated counts, pair count and links to individual fits. `aliases` gives the resolved shafts. `indicators` keeps passive light addresses separate. These reports must agree with `_renders/instruments.json` on the model digest.
* `close_bearings` cuts the actual moving and fixed triangles at five or more levels and measures running gaps at 72 angles at each pose. For the gear, rudder and canopy pulls this includes the fixed spring guide inside the sliding stem. `chute_guides` records the independent draw, quarter-turn and final stroke. `stems` tests retained depth and outward projection.
* `_renders/leg_openings.json` compares the opening and inner cheek against sampled leg postures through pedal and brake travel. These are dimensional checks using the assumptions in `leg_audit.py`. Real boot fit, reach and shoulder motion require a physical or tracked trial.
* The fixed `crank_head` lens is centred on the closed pin. With both hoods up, every triangle clears that lens. The open frame stays in the study as a negative control. `hatch_study.crank` in the import report checks the position of each end of the joint, every triangle against the camera planes, the empty web background and the change from the occupied close-up. The wider `aft_rocker` holds the moving bearing at all 50 sampled positions. Check the closed, halfway, rear-only and fully raised frames together.
* `_renders/stick_fit.json` separately checks the stick against the knee, shin and a tapered upper-leg proxy. Keys identify the seat, side (−1 left, 1 right), limb length case and knee centre distance in mm from the cockpit centreline. Positive values indicate remaining space. Negative values mark possible contact with the assumed tube. The test includes each of 575 stick angles against 462 pedal and toe angles. For every combination the nearest approach is either tested directly or bounded by a covering sphere. An independent check moves the triangles and queries all the probes at a subset of angles. The main assumed thigh radius at the hip is 76 mm. For the longest leg, 66 and 86 mm show the sensitivity. These are illustrative dimensions. Actuator tips are at rest relative to the stick. Seat position, knee movement, a hand on the grip, clothing, pressure and tracking all need a separate seated evaluation. The test records possible contacts even on earlier revisions.
* `_renders/console_profiles.png` and `console_profiles.json` compare the fixed console geometry with 1581063. Seven longitudinal sections per side sample 240 to 665 mm forward of each design eye at 0.25 mm intervals. The plot uses identical horizontal and vertical scales. A separate outboard section checks the flap housing. Compare these measurements with the installed views and Figures 1-25, 1-26 and 1-31. The slopes are inferred from the reference views and measured panel pitch. Verify the two opposing facets along each switch-box mount, then sample all four ridges at 256 points each against the final exported lining. Each pair must meet along the complete contact line within 0.0005 mm of the modeled surface. The tolerance checks numerical continuity in the export. It does not describe manufacturing precision.
* Both `hotas` reports include the complete gear-handle sweep. They also measure the radial socket at 17 depths, the four outer and two hub screws, the two bearing contacts, and the lamp, reflector and clear wheel. The MS25165 dimensions and tread pitch come from the local military hardware data. The socket, two bearing flats and the internal ends of the lamp follow the external photographs and are inferred engineering details.
* On each inner throttle, `bore_seat_error_mm` measures both sides of the joint where the casting meets the chaff and flare button collar. The two inside rims must share the same 16 points within 0.001 mm. This complements the moving cap clearance test, which by itself cannot detect two finishes on the same stationary surface.

### References and limits

The applicable F-2 plates in the USAF T.O. 1F-5E-1 take precedence over individual aircraft photographs. Figures 1-19, 1-20, 1-28, 1-31, 1-36 and 1-52 govern the main controls and their differences by station. Figures 1-43, 1-44 and 1-48 guide the breaker panels. Breakers are modelled seated IN, consistent with the preflight state. The exposed part of the body is dark. Their ratings, mounting holes, blanks and attachment positions are static. The service switches are independent.

Use Figures 1-7, 1-8, 1-13 and 1-14 for the two main panels. Primary case width and mounting pattern come from the hardware specification. The brow, bends, bracket returns and panel offsets are fits to the drawings and photographs. Leave the space below the rear clock open. The pilot retains the ARC-164, antenna selector and intercom, with the corresponding instructor control head and transfer switches from Figure 1-60. The extra band switch beside the sight on some Swiss aircraft has no identified equivalent on this installation. The rolled coaming ends and the camera drive are separate fittings.

The two glass supports have tapered feet and overhanging cheeks. The pilot angle-of-attack indexer uses a shared hood over its three lamps. The rear indexer has a separate mount on the instructor brow. `verify_eyes.py` casts through the illuminated shapes from both eyes at three IPDs and translated head positions. These geometric tests do not establish light output or perceived visibility in a headset.

The B-8 grip envelope, MS25041 lens stroke, MS25165 wheel, MS25224 guards, switch nuts, lightplate section, stud pitch and AJ5 head dimensions use the local hardware sheets. Oblique photos guide the asymmetric grip, castings, seating hardware, shoulder straps, wrinkles and surface relief. Rail angle, internal journals, trigger cams, guide pins, collar interiors, lift stop, hidden chute linkage and formed-sheet construction are geometric inferences. They preserve the exposed motion without claiming manufacturing dimensions. A spring guide remains seated behind each release. Springs, boots and leads use a fixed shape except for explicitly driven covers and arms.

Figures 1-67 through 1-70 and 3-1 inform the regulator, canopy controls, seats and stowed canopy breaker. The canopy caution text is an original reconstruction of its function. The photographed speed threshold was unclear and no value has been guessed. Correction-card spaces are blank. The anti-G free end is capped and retained beside the headrest. The oxygen retainer is a separate fitting. HBU travel, the depth of the two resting harnesses, legbrace rise after the initial 12° unlock and the rear headbox fittings are inferred. Handgrips, triggers and quick-release hardware demonstrate the linkage only. The seat, canopy breaker tool, harness tangs and service leads stay in the aircraft. No deployment, injury, explosive, weapons or aircraft-system response runs in this asset.

## Additional packing checks for Pass 4

The generator keeps the Blender controls, visible vertex attributes and optical UVs distinct. `solid_interior.py` considers an opaque primitive or the opaque slots in one of the four fixed panel and fitting batches. It joins exactly matching edges and finds closed, consistently oriented components with positive volume. It rejects candidate triangles within 0.03 mm of the protecting surface using box or triangle separation and tests winding at the centroid. Each triangle removed must lie entirely inside a different, intact solid in the original rigid set. Even when two overlapping solids each conceal part of the other, those triangles are strictly inside their union. All faces on its exterior remain. The tests run on the original intact solids, with a byte comparison for every surviving indexed corner before renumbering. `_renders/geometry.json` records the reductions, with `closed` for intact shells and `sealed` for previously closed primitives with internal cuts. The browser can reject back faces of the latter for exterior views. A camera through solid matter remains a tracking error.

`shared_ranges.py` places matching attribute records at the end of one glTF stream and the start of its partner. Each accessor has its own tightly packed buffer view. Every shared byte and every indexed corner is compared, including UV and tangent data. Draw ranges, moving hierarchies, material assignments and triangle order remain independent. Any new shared index stream must save more than its storage cost including headroom for the header. Where the glTF declares floating-point bounds, the stored decimals resolve to the original single-precision limits. The generator checks their bit patterns after a JSON round trip. After matching pairs, the packer looks for shared records at unused ends and complete buffers already present inside a longer stream. Every view retains four-byte alignment. These steps save storage. They have no effect on submitted draw counts.

The only normalized U16 UVs are synthetic projections on solid-color surfaces with no texture sampler, viewport or tangent stream. They help the UE importer construct a tangent frame. Each connected island keeps its proportions and winding. The writer tests the projected and half-precision winding of every triangle. The delivered-asset check repeats the half test. All sampled charts, including the sight, retain their authored precision. The current Interchange pass requests full precision and checks each LOD 0 build setting. The surface density test separately quantifies how many transformed UVs would collapse or reverse under naive binary16 conversion.

`visibility_trim.py` considers the stationary opaque structures. It protects moving parts, complete and sealed components, the seat assemblies, optical surfaces and working bearings. It tests both sides, checks again without any candidate acting as an occluder and checks the camera, mirror and head envelopes. No operating mechanism can move away and reveal a surface that only it concealed.

A mathematical ray can miss samples at a silhouette. Blender invokes `node capture.mjs --guard-edges` before accepting any cuts. `sample_guards.mjs` draws the eligible static surfaces in their assembled transforms and records the triangles that reach any of the four multisamples in each view. It repeats the test with a depth offset in favour of keeping ambiguous fragments. Both tests can only protect additional geometry. Neither offset nor identifying colour is used in the asset or its viewer. The headless check writes `_renders/edge_protection.json`. The final counts and source hash are in `_renders/visibility.json`.

The uncut comparison file is `_renders/before_visibility.glb`. `verify_visibility.py` checks every retained indexed attribute and compares the binocular results. `node "$p/capture.mjs" --retained` runs the ordinary full-detail viewer on both assets at matching projections. It compares uncompressed RGBA pixels, records the results in `_renders/retained_frames.json` and rejects any mismatch. The checks include 58, 64 and 72 mm eye separations, 3 and 40 mm near planes, and the mechanism views. Their finite samples cannot certify every possible camera or headset.

`mirror_audit.py` checks the normals of all four mirrors and their reflected rays in the exported mesh. It projects both mirror faces onto the nominal eye images, excludes occluded and border pixels, and supplies the masks for the UE luminance check. The percentage of rays that clear the cockpit measures the geometry alone. The scene in a working mirror also depends on the aircraft, occupants and outside world.

The original procedural maps are full resolution. `pack_maps.py` considers indexed color first and measures each channel against the RGB artwork. Indexed conversion can change values. It requires RMS error below 1.25 levels out of 255 in every channel. Each paint or packed-data reduction has tighter RMS and peak limits. The normal palettes also limit three-dimensional and reconstructed-Z error. The retained RGB normals stay lossless.

`pack_maps.py` tries additional reversible PNG filters after the existing procedural atlas encoding. It keeps the palette, dimensions and every decoded sample. The four pairs in the review packet can use smaller lossless PNG encodings of the original captures. The external files remain unchanged. The import report supplies SHA-256 values for both the original and embedded files. `revision_check.py` checks both, plus channel mode, metadata, dimensions and every decoded byte including alpha.

## Pass 5 materials, light and optics

GLB `3157bfe5f0ff0a27acc41e9666841b16c99c132a47d0f4ec68c8f4c0b3c56492` has 247,711 triangles, 988 primitive uses, 666 meshes, 703 nodes, 185 materials, 24 textures up to 2,048 pixels, 456 controls and one combiner display. At 14,415,148 bytes, it leaves 264,916 bytes and 2,289 triangles free. The local refit added two panel material uses. The 20 definitions created to separate open and closed surfaces did not add geometry submissions.

To see how much of the finish travels with the asset, inspect the **unmodified Interchange materials** at [pilot](_renders/p5bench/ue/interchange/pilot.png), [instructor](_renders/p5bench/ue/interchange/wso.png), [forward gauges](_renders/p5bench/ue/interchange/engines.png) and [aft gauges](_renders/p5bench/ue/interchange/aft_engines.png). The import harness records those views at rest before it sets up powered lenses, moving displays, the sight and mirror captures. The camera, light direction and exposure are shared with the inspection rig. See the [surface evidence](SURFACES.md).

For other lighting, open [the local gallery](_renders/p5bench/gallery.html). **Flight deck** compares hardware WebGL2 with Unreal 5.9 at matched gazes. **Base colour** isolates material response. **Rear hood in overcast** shows the articulated chains in diffuse daylight. The local gallery and study images stay outside the portable packet.

* [Unreal history](_renders/p5bench/gallery.html#unreal-history/wso) pairs the Pass 4 and Pass 5 engine images. The earlier harness used an extra display conversion and different exposure.
* [Browser history](_renders/p5bench/gallery.html#browser-history/pilot) pairs the Pass 4 software images with the Pass 5 hardware images. A change in contrast between passes can come from the renderer or environment. Compare shape against the reference photographs independently.

### Geometry and reconstruction

Only the two pitch trim pointers omit their buried faces. `needle_wells.py` verifies the floor and continuous retainer around each full rotation. The least margins in the packed model are 0.29999 mm to the floor, 0.99001 mm to the top of the wall and 0.74417 mm radially. The motion tests also run on the complete solids. The check assumes the observer stays outside the instrument. A larger trial passed the geometric enclosure test but failed the raster comparison. The other 28 hands in that trial retain their original back faces.

The full authored assembly had 261,370 triangles. Blender removed 6,709 concealed faces. The exporter removed 5,075 enclosed triangles and 14 buried pointer faces. Of 3,273 further proposed removals, the coverage tests kept 1,345. A second rasterizer detected three additional surfaces in the light, contact or reflection buffers. The export now keeps the corresponding families of slot liners and outer wall returns, protecting another 67 faces. Removing the remaining 1,861 triangles brings the total to 247,711. The survey used 44,904 head positions, 18,440,398 direct tests, 497 grids and 34,782,048 grid rays. All 24 boot screws follow their mounting surfaces. The 20 moving screws retain their positions, UVs, tangents and normals. The net reduction from the 249,996-triangle pause was 2,285 after fitting the new cases. This fell short of the requested 5,000 to 10,000. See 5.51 and 5.53 for the retention decisions.

### Engine inputs

UE 5.9.0-61469031 imported 704 actors with 666 LOD0 meshes, 456 control bindings, 4,591 interaction fields, eight normal maps and the OCS_HUD surface. Interchange preserved the single-sided flag on 203 of 988 material uses. Of these, 201 are opaque. The remainder includes open sheets and groups containing both inside and outside surfaces. A paired opaque depth test covered 7,696,514 samples in 39 views. None lost coverage or shifted by more than 0.01 mm. This measures geometry visibility. Refer to the [refinement register](P11_REFINEMENT.md) for rendering workload and the remaining runtime and headset tests.
