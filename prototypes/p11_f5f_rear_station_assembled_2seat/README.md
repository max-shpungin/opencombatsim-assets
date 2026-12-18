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

The clearance sweep samples pitch and roll together at one-degree intervals. It checks the seats installed, the handgrips in motion and the canopy through its full travel. Intended bearing and sealing contacts are listed in the report. The test covers cockpit fit and excludes seat deployment.
