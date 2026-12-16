# P-06 exterior and corridor

Open `review_packet.html` directly in a WebGL2 browser. The Airframe tab keeps the pose and camera as you switch levels. The WebGL2 & UE5 tab compares three pairs of independent 1280 × 800 captures.

## Reproduction

Run from the worktree root in PowerShell. The local build used Blender 5.3, Python 3.11 with Pillow, Rust, Node 18, Edge and UE 5.9. Set `UE5_ROOT` or `EDGE_EXE` for a custom installation. The generated project, world sample, textures, comparisons and build caches stay in `_renders`.

```powershell
$task = "prototypes/p06_exterior_lod_terrain_patch"
$env:CARGO_TARGET_DIR = Join-Path $PWD "$task/_renders/target"
blender -b --factory-startup --python-exit-code 1 -P "$task/generate_fighter_proxy_lods.py"
cargo run --release -p ocs-runner -- check-asset --manifest "$task/asset_manifest.toml"
$env:TMPDIR = Join-Path $PWD "$task/_renders"
python tools/blender/render_ref_comparison.py --glb "$task/fighter_proxy_lod0.glb" --pack f5e_f2_exterior_stores --out "$task/_renders/ref_vs_model_sheet.png"
python "$task/sample_patch.py"
blender -b --factory-startup --python-exit-code 1 -P "$task/make_patch.py"
python "$task/run_ue.py"
python "$task/build_review.py" --capture
node "$task/browser.mjs" --capture
python "$task/build_review.py"
node "$task/browser.mjs"
```

The shared packet builder supplies the payload, LOD files and WebGL2 renderer. The task wrapper adds the exterior controls, comparison views, credits and hash-based CSP. Rebuild the packet with the wrapper to retain these features. Keep the private reference comparison sheet out of the packet.

## Scope and interpretation

- Each tier rebuilds the same metric sections and independent pivots. The exterior study uses a single seat, opaque glazing, inert station covers and gear rotation without well cutouts or sequencing. The fourteen sliders exercise geometry only.
- The scratch scene samples the chunked `data/theaters/fulda_gap` world at Eisenach using the workspace world loader and the runway record in its theater manifest. The compact CI fixture still uses OCSWLD02. The glTF axes are right, up and opposite runway heading. The center sample is the vertical origin. The central 50 m is level for tire contact. The parked shadow is projected from the exported triangles.
- UE5 imports the patch and LOD0 via a content-only project. The script rotates the baked meshes by 90° in yaw and compares signed bounds against glTF at 100 UU/m. Array extras remain available in glTF. A JSON string in `ocs_motion` also carries the original glTF pivot in meters, axis and angle limits through Interchange. A runtime would need to restore pivots before animation.
- World imagery in the comparison is subject to the [Fulda data attribution and redistribution terms](../../data/theaters/fulda_gap/ATTRIBUTION.md), included in the comparison tab. The public airframe GLBs contain only the original mesh and procedural maps.
