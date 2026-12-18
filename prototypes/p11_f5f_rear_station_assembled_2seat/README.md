# F-5F tandem cockpit

Open `review_packet.html` in a WebGL2 browser with gzip `DecompressionStream` support. It runs offline. Select **Seat 0** or **Seat 1** for the design eyes. **Clamshell** keeps the entire canopy in frame while moving the `tandem_canopy` slider. **Compare Web/UE5** opens four matched pairs of original PNGs. **Normal relief** frames the recessed arc below LG UP.

The two throttle pairs share left and right positions in the reviewer. Each station retains independent control IDs. The front combiner carries the only display material, `OCS_HUD`. Both radar screens use fixed artwork.

## Rebuild from the repository root

Use Blender 5.3, Python with Pillow, Node.js, Chrome and the content-only UE 5.9 harness. Set `CHROME_EXE` if Chrome is installed elsewhere. The generator inspects the assembled meshes before batching fixed parts. A preview packet supplies the WebGL2 evidence for the final build.

```powershell
$p = 'prototypes/p11_f5f_rear_station_assembled_2seat'
blender -b --factory-startup --python-exit-code 1 -t 1 -P "$p/generate_f5f_2seat_cockpit.py"
cargo run --release -p ocs-runner -- check-asset --manifest "$p/asset_manifest.toml"
python tools/proto/ue5_env.py
python "$p/run_ue.py"
python "$p/build_packet.py" --preview
node "$p/capture.mjs"
python "$p/build_packet.py"
node "$p/capture.mjs" verify
python tools/blender/render_ref_comparison.py --glb "$p/f5f_2seat.glb" --pack f5e_f2_full_cockpit_2seat --out "$p/_renders/ref_vs_model_sheet.png"
python "$p/macro_sheet.py"
```

The two reference sheets stay in the ignored `_renders` directory. The packet contains only the generated model and its renders. The report records native Interchange component tags, hierarchy checks, design eyes in centimetres, the HUD material slot, texture settings and luminance samples. Comparing the upper and lower inner edges checks relief direction under a common key light. Exposure, reflections and tone mapping differ between renderers.

The camera buttons include switch hardware, canopy jettison, both AoA indexers, the mirror faces and rear mounts, the console joins, rack skirt and cowl, the flap drum, and the three canopy bows. The 21 labeled WebGL2 close-ups are in `_renders/polish.png`. `_renders/macro_comparison.png` places the local study material beside the WebGL2 views. The two illuminated AoA captures turn on all three lamps together for inspection.

The 27 extra matched cameras for the twelve changes are grouped in three local sheets. Each row shows WebGL2 on the left and UE 5.9 on the right.

- `_renders/polish_1.png` covers the canopy profile and tangent, rack ends, headbox, straps, hips and hose runs.
- `_renders/polish_2.png` covers the inlets, camera, both trim areas, instructor brow and windblast deck, mode lights and radar case.
- `_renders/polish_3.png` covers the fuel lamps and jettison handle, aft seal, posts, striker, sidewall returns and inspection wells.

The instructor mode strip follows the four windows in Fig 1-14. The existing `rear_fcs_lamp`, `rear_camera_lamp` and `rear_mode_lamp` bindings drive MSL, DF and GUNS respectively. MAN is a passive lens. No new simulator channel is assigned.

For the main panel review, open `_renders/main_panels.png`. Its ten rows pair the same camera stations in WebGL2 and UE 5.9. Both full panels, the flap and gear fittings, the curved hood returns and the engine dials are included. The original PNGs remain local. Their hashes and camera coordinates are recorded in `panel_details` in the import report.

The generator checks the full meshes before removing buried faces. It groups geometry by rigid parent so moving hardware cannot hide a fixed surface. It tests opposing mounting planes and samples both hemispheres at seven positions per triangle, retaining the polygon if any triangle is exposed. The 84 camera presets and a grazing view past the port headbox also protect visible faces using a 324 by 216 grid and direct rays to the remaining candidates. This is a sampled visibility test. Both full seats, the console wells, flap and gear mountings and inlet recesses are retained intact. After trimming, sight lines through the aft corners, windblast closeout and four wall joins check that the opaque structure blocks daylight. See `closure_rays` in the report.

The generator uses complete rotational sections on the controls. It checks the bezel seats once per degree, measures the flap bores and rotating envelopes, and verifies the 5.5 mm acrylic plates against the casting. It also checks hood clearance, the spacing of the engine instruments and the 43 positions of each gear handle. At canopy closure it tests for overlapping coplanar triangles on the lid, windscreen bow, seals, windblast screen, intercockpit structure, hinge pins and upper sill lands. Shared edges are allowed. See `clearance` in `ue5_import_report.json` for the measurements and minimum forward stick separation.

The clearance sweep samples pitch and roll together at one-degree intervals. It checks the seats installed, the handgrips in motion and the canopy through its full travel. Intended bearing and sealing contacts are listed in the report. The test covers cockpit fit and excludes seat deployment.
