# F-5F tandem cockpit

Open `review_packet.html` in a WebGL2 browser with gzip `DecompressionStream` support. It runs offline. Select **Seat 0** or **Seat 1** for the design eyes. **Clamshell** keeps the entire canopy in frame while moving the `tandem_canopy` slider. **Compare Web/UE5** opens four matched pairs of original PNGs. **Normal relief** frames the recessed arc below LG UP.

The two throttle pairs share left and right positions in the reviewer. Each station retains independent control IDs. The front combiner carries the only display material, `OCS_HUD`. Both radar screens use fixed artwork.

Use **Sight → Left eye**, **Center** or **Right eye** for a close view along the pilot's sight axis. The two eyes are parallel and 64 mm apart. **Glass grid** attaches a calibration target to the inclined optical plate. Check the L, R, upper arrow, lower 7, upper left corner and lower right dot. **Infinity** projects a test reticle along the same directions for both eyes. **Off** leaves the clear plate. Switch back to **Seat 0** or **Seat 1** to restore the original field of view.

## Rebuild from the repository root

Use Blender 5.3, Python with Pillow, Node.js, Chrome and the content-only UE 5.9 harness. Set `CHROME_EXE` if Chrome is installed elsewhere. The generator inspects the assembled meshes before batching fixed parts. A preview packet supplies the WebGL2 evidence for the final build.

```powershell
$p = 'prototypes/p11_f5f_rear_station_assembled_2seat'
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/generate_f5f_2seat_cockpit.py"
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/verify_eyes.py"
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/verify_enclosure.py"
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/contact_review.py"
cargo run --release -p ocs-runner -- check-asset --manifest "$p/asset_manifest.toml"
python tools/proto/ue5_env.py
python "$p/run_ue.py"
python "$p/build_packet.py" --preview
node "$p/capture.mjs"
python "$p/build_packet.py" --cyan
node "$p/capture.mjs" --cyan
python "$p/build_packet.py"
node "$p/capture.mjs" verify
node "$p/capture.mjs" --profile
node "$p/capture.mjs" --enclosure
python tools/blender/render_ref_comparison.py --glb "$p/f5f_2seat.glb" --pack f5e_f2_full_cockpit_2seat --out "$p/_renders/ref_vs_model_sheet.png"
python "$p/macro_sheet.py"
```

The two reference sheets stay in the ignored `_renders` directory. The packet contains only the generated model and its renders. The report records native Interchange component tags, hierarchy checks, design eyes in centimetres, the HUD material slot, texture settings and luminance samples. Comparing the upper and lower inner edges checks relief direction under a common key light. Exposure, reflections and tone mapping differ between renderers.

Blender 5.3 treats braces in a temporary directory name as template syntax. If the local sandbox supplies such a path, set `$env:TEMP = (Resolve-Path "$p/_renders").Path` and `$env:TMP = $env:TEMP` in the comparison process before invoking `render_ref_comparison.py`.

## Pass 1 measurements and limits

The front glass uses the original Blender UV island. The generator captures it before the common solid-hardware packer, establishes exact position order, restores the island and compares the exported float values. Its 146 × 110 mm frontal aperture has center UV (0.5, 0.5). The review shader maps an eye ray to the inclined aperture at the design datum. A parallel ray from the other eye therefore samples the same point. The physical aperture still clips the graphic during a lean. The straight-alpha RGBA8 test texture uses the same upload path as the optional byte-buffer input. Only the review packet implements this projection. The simulator would supply per-eye matrices, a live display image and the appropriate optical alignment. The UE import test checks the display material binding.

`verify_eyes.py` reads the **delivered GLB**. It records mesh and UV validity, a per-eye BVH sweep, first surface crossed from the design eye, pad clearance, canopy height and forward rays in `_renders/eyes.json`. Optional `-- --baseline` after the script path measures the incoming file if `_renders/archive/042b780/f5f_2seat.glb` is available. Test coordinates use Blender X right, Y forward and Z up in millimetres. The eyes stay at the specified datums for a straight-ahead centered pose. For each head orientation, the test rotates the eye midpoint about a neck point 75 or 90 mm aft, adds the prescribed translation, then offsets the two eyes by half the IPD along the rotated right vector. IPDs are 58, 64 and 72 mm.

Each eye uses a square 100° frustum. Triangle clipping covers the full near pyramid including corners. A separate segment test to the moved eye includes transparent skins. It catches viewpoints that have passed entirely through the seat or canopy.

| Sample family | Eyes per seat | Crossings, both seats | 3 mm clips, both seats | 40 mm clips, pilot / instructor |
|---|---:|---:|---:|---:|
| Level turns from −90° to +90° | 444 | 0 | 0 | 0 / 0 |
| Turn with pitch to ±65° and roll to ±15° | 1,872 | 0 | 0 | 140 / 140 |
| Lateral, forward, vertical and mixed lean | 504 | 0 | 0 | 12 / 72 |
| Shoulder check from 90° to 180° with torso motion | 1,368 | 0 | 0 | 0 / 14 |

Both seats retain the design eye and now have a 148.295 mm gap to the center of the cushion, previously 85.651 mm. With 64 mm IPD, minimum signed pad gaps at 90° are 43.021 mm and 31.167 mm for the two neck radii. The worst level turn in the sweep leaves 27.167 mm along the pad test ray. The closest visible surface in the nominal families is 5.0345 mm deep during a 145 mm downward lean. A 3 mm cockpit layer clears these samples. The 40 mm layer clips 378 of 8,376 eye positions. Test the smaller near plane with separate cockpit depth, actual per-eye frusta and tracking on target hardware before adopting it in a runtime.

The shoulder path includes ±145 mm sideways, 135 mm forward and 15 mm up. **Stress tests exceed the usable envelope.** Turning a fixed neck past 90° toward check-six crosses the cushion in 416 of 1,368 samples at each seat. The aft translation stress crosses a surface in 60 of 72 samples at each seat. The upward stress crosses 30 of 72 at the pilot and all 72 at the instructor, even though the instructor's near-frustum test alone reports no clips. Vertical crown heights at the datums are 298.829 and 206.259 mm. These point-eye tests cannot certify head, helmet or headset clearance. The simulator needs a tracked boundary response to actual seat and canopy collisions.

At the instructor center, the lower opening spans −1.15° through horizontal at 0.05° sampling. Each forward horizontal ray at ±29, 32 and 36 mm meets the fixed front windscreen bow. These physical obstructions are consistent with the tandem arrangement visible in study views 02, 13 and 14. The bow and seat remain in the sightline. Off-axis rays through ±140 mm of lateral displacement are recorded separately.

## Renderer checks

`capture.mjs --profile` loads the local packet in offline headless Chrome and writes `_renders/profile.json`. If the archived packet is present, it measures that file in the same process first. A browser-side counter observes actual WebGL2 draws and buffer uploads. The timed runs use 1,200 × 800 images and a warm-up before seven samples per camera. CPU submission time, GL elapsed queries when available and synchronous one-pixel readback time are separate observations. The harness explicitly uses ANGLE SwiftShader. Software timings vary with host load and cannot establish frame rate on a headset.

The optimized renderer reuses immutable GLB accessor buffers and native index types. Each instance carries a matrix, independent emission or shutter reflectance and selection. One proof per closed shell checks welded-position edge orientation and positive volume. Open skins and unresolved cases remain double sided. Nearby opaque bounds fall back to two sides. Blended layers draw in depth order, with the single closed outer wheel shell drawn once. The occlusion test accepts only an entire moving bound behind a fixed opaque triangle and inside all three of its projected edge planes for that eye. The moving canopy and mirror surfaces cannot block other draws in this test. Control transforms are updated even when hidden.

The `#diagnostic` harness compares the optimized view to all primitives drawn separately with fixed vertex attributes and identical surface sidedness. A separate two-sided run measures shading changes and compares flat coverage masks. `--diagnose` highlights the latter shading differences in local `profile_*_delta.png` images. Wireframe line buffers are allocated on first use. A second draw checks for reuse. Texture estimates cover the 21 source images as uncompressed RGBA8 through the 1 × 1 mip, excluding render targets, dynamic sight, driver overhead and staging. Repacking the three instructor maps to 2048 × 1024 preserves their native texel pitch and reduces the estimate from 432 to 400 MiB. GPU texture compression would require separate runtime format and fidelity tests.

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

For a separate renderer measurement run `python -B "$p/profile_ue.py"` or add `--revision 042b780` to profile the original GLB. The harness uses a transient scene, the same camera transforms and lighting as the import checks, and one scene capture per editor tick. Each camera has five warmup frames and twelve timed samples. The synchronous pixel readback includes CPU and GPU work. It measures neither GPU-only time nor stereo frame rate. The sky-only control must have zero mesh rows. The per-pass CSV lists mesh draw commands before final driver submission. UE ListTextures reports the current loaded mip size of the cockpit textures separately from whole-device memory. Check the `profile.json`, `textures.json`, PNG and CSV files under the printed `_renders/profiles/` folder.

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
- `vr_mirrors.png` shows the two design eyes and four mirror close-ups. UE 5.9 skips the main-view real-time SkyLight pass for SceneCapture2D. The offscreen scene explicitly refreshes a movable captured-scene SkyLight after loading the cockpit and atmosphere. The import report records the mean brightness of each mirror face at the design eyes.
- `vr_cyan.png` collects 64 local WebGL2 inspection angles against a bright cyan background. These include 20 close-ups, 20 enclosure views and three additional head positions on each side of each seat. The last 12 views inspect each brow and both shoulders with parallel eyes 64 mm apart. The diagnostic uses the same GLB in a separate `_renders/cyan.html` file.

The instructor mode strip follows the four windows in Fig 1-14. The existing `rear_fcs_lamp`, `rear_camera_lamp` and `rear_mode_lamp` bindings drive MSL, DF and GUNS respectively. MAN is a passive lens. No new simulator channel is assigned.

For the main panel review, open `_renders/main_panels.png`. Its ten rows pair the same camera stations in WebGL2 and UE 5.9. Both full panels, the flap and gear fittings, the curved hood returns and the engine dials are included. The original PNGs remain local. Their hashes and camera coordinates are recorded in `panel_details` in the import report.

The generator checks the full meshes before removing buried faces. It groups geometry by rigid parent so moving hardware cannot hide a fixed surface. It tests opposing mounting planes and samples both hemispheres at seven positions per triangle, retaining the polygon if any triangle is exposed. The 122 camera presets and a grazing view past the port headbox also protect visible faces using a 324 by 216 grid and direct rays to the remaining candidates. This is a sampled visibility test. Both full seats, the console wells, flap and gear mountings and inlet recesses are retained intact. After trimming, sight lines through the full aft diaphragm, its corner returns, the windblast closeout, four wall joins and four trim joins check that the opaque structure blocks daylight. A second sweep checks the sill seals across both rails at 1 mm intervals. See `closure_rays` in the report.

The generator uses complete rotational sections on the controls. It checks the bezel seats once per degree, measures the flap bores and rotating envelopes, and verifies the 5.5 mm acrylic plates against the casting. It also checks hood clearance, the spacing of the engine instruments and the 43 positions of each gear handle. At canopy closure it tests for overlapping coplanar triangles on the lid, windscreen bow, seals, windblast screen, intercockpit structure, hinge pins and upper sill lands. Shared edges are allowed. `bow_split_mm` measures longitudinal separation at the left and right lower bow lands. The rear rack check also measures the vertical distance to the offset radar case. See `clearance` in `ue5_import_report.json` for the measurements and minimum forward stick separation.

The clearance sweep samples pitch and roll together at one-degree intervals. It checks the seats installed, the handgrips in motion and the canopy through its full travel. Intended bearing and sealing contacts are listed in the report. The test covers cockpit fit and excludes seat deployment.

## Pass 2 enclosure checks

The original 102 presets retain their camera stations. Each seat has a level view, a whole enclosure view with an 84° vertical field of view, a pedal-bay view, a close-up of the heel and crank, a sidewall detail, two shoulder checks and a view across the padded brow. Four additional cameras show the canopy catch, aft hinge, windblast foot and rear canopy rib. See the matched WebGL2 and UE 5.9 sheets in `_renders/enclosure_1.png` through `_renders/enclosure_4.png`. The WebGL2 captures also show the canopy lifted, both levers operated, and the left toe brake fully depressed at either end of rudder travel for both stations.

The pre-batch mesh tests cover 33 rudder positions × 14 toe angles at all four pedals in addition to the original sweeps. The `clearance.enclosure_contacts` measurements in `ue5_import_report.json` check the tongue and pin gaps, the pressure wall behind each liner return, the concentric hinge journals and the clearance between the cast brake pedal and the crank. The moving hinge arm and arch feet remain rigidly attached to the common lid. The aft service leads have both ends fixed to their respective parts, clear of the moving split.

`verify_enclosure.py` reads the delivered GLB and tests both lever meshes against the full canopy mesh. It checks each one-degree lever position from 0° through 45° at every one-degree canopy opening from 0° through 38°. See `_renders/enclosure_motion.json` for the GLB hash and the 3,588 pair checks.

For GLB `333ae8e46336`, all 4,795 pre-batch poses, 3,588 exported canopy and lever pairs and 215,407 closure rays passed. Both seats retain 127.285 mm minimum forward stick clearance to the pedestal. The outboard and inboard toe roller ends each clear the crank by 0.55 mm. All eight openings in the side liners have 13.5 mm of depth to the recessed return.

The `--cyan` build also writes the 20 enclosure presets and 12 stereo cameras to `_renders/enclosure_views.json`. Run `capture.mjs --enclosure` against the final packet to compare the same 32 poses at 1,200 × 800 with every primitive drawn individually and again with instancing and culling. The test records both counts and pixel differences in `_renders/enclosure_profile.json` and fails if any pixel differs. The original 74-view suite runs separately under `--profile`.

Across the same 8,376 nominal eyes, the nearest surface lies 6.0 mm from an eye and minimum forward depth in the near frustum is 5.0345 mm. There were zero surface crossings, zero clips at 3 mm and 378 at 40 mm. Both pad gaps remain 148.295 mm. The stress cases and physical limits described above still apply.

Fittings and exposed returns are visual reconstructions. Their small internal dimensions, hidden attachment points and cable routing are inferred where the study views do not show both ends. The reviewer moves the canopy, controls and levers independently. Lock sequencing, seal inflation and a pressure-system simulation are outside this asset.

## Additional sightline and surface checks

The eye sweep also measures the visible level horizon at 0.005° intervals across ±20° and ±90°. Each horizontal direction is counted for either eye and for both together. Glass transmits and opaque frames block. The result is geometric coverage at the design datums without crew or helmet. It cannot certify usable peripheral vision in a headset. Clock and pitch trim use 0.5 mm grids over their clear faces from the center and all six eye offsets at each seat. The rays stop 5 mm ahead of the spindle to exclude the dial's own mechanism.

`contact_review.py` flags potentially visible same-facing coplanar overlaps. Run it on the delivery or add `-- 36817a6` after the script path to read the archived Pass 1 GLB. See `_renders/contacts.json` or `_renders/contacts_<commit>.json`. It groups triangles by quantized plane, checks overlap on both triangles' separating axes and casts towards the intersection from the eyes and inspection views. The ray test checks the centroid using a conservative cone around each camera. It can include off-screen geometry and miss very small, partially occluded and moving overlaps. Use the report to guide close inspections and preserve the separate swept motion and canopy contact checks.

The same report records control visibility under `occlusion`. Each key lists blocked eye offsets in cabin millimetres and the two most frequent occluders. Tests seek any unobscured triangle center on each binding or its gimbal child, ignoring alpha-blended surfaces as obstructions. The test includes the center eye, 58/64/72 mm eye pairs and six translated positions. It uses the GLB at rest and assumes you can turn to look directly at each point. Closed guards and the far surfaces of handgrips can legitimately hide hardware. Check the open or articulated poses in the packet and assess legend readability separately.

## Hardware measurements

To add an accelerated WebGL measurement, run `node "$p/capture.mjs" --device` separately. This uses Chrome's default graphics adapter and requires `_renders/archive/042b780/review_packet.html`. It alternates the original and current offline packets in three pairs, reversing the order for the second pair. See `_renders/device.json` for the renderer, 1200 × 800 viewport, draw and buffer counters and seven warm samples per camera per run. The timer query can be absent or disjoint. Keep the sample count with any median. Software fallback raises an error instead of producing a hardware result.

The optional `profile_ue.py` also measures whole-frame RHI counters in UE 5.9 using CsvProfiler. See `rhi.json` beside the five `profile_*.png` captures. Each seat gets a sky control, center and two independent parallel views at ±32 mm. Only the control hides the imported mesh components. Each position receives 24 warmup ticks followed by 48 measured captures, one per editor tick with no forced readbacks for this series. The report keeps the middle 32 to avoid capture transitions and preserves the complete CSVs separately. It checks that the sky control has no base, depth or translucency draws.

`RHI/DrawCalls` counts the entire offscreen editor frame, including its atmosphere and post-processing. Subtracting the control median estimates the added workload. `RHI/PrimitivesDrawn` spans all passes. `GPUTime` and `FrameTime` are whole-frame milliseconds. Frame time includes editor pacing. `GPUMem` includes the editor's other resources. Only `textures.json` isolates imported texture mip sizes. These measurements do not test simultaneous stereo, installed cockpit display feeds, flight simulation, headset cadence or end-to-end latency.
