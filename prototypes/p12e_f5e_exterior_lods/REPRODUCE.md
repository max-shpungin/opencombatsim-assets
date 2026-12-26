# Reproduce the four F-5E exterior levels

Run these commands from the root of the assets checkout on the P-12e pass 3 branch on Windows. Stop on any error. [Max’s approved GLB and maps](approved-lod0/APPROVAL.json) are the only source of aircraft geometry and material images. The task root holds the candidate. Use [the separate validation checkout](#repository-validation) for P-12e-02. Builds and fresh editor runs stay under `_renders/pass3`. The initial [production instructions](LOD_PRODUCTION.md) describe the state before pass 3.

## Dependencies

- Blender 5.3.1 with NumPy 2.3.4. The reducer runs in Python with NumPy and needs no compiler. The standalone replay used CPython 3.12.10 with NumPy 2.5.5.
- Python 3.12 with NumPy, Pillow 13.0.0 and SciPy 1.18.1 for testing. The optional reels use imageio-ffmpeg 0.8.2 with libass and libx264, the contact sheets use PowerShell 7 and System.Drawing. Both use Segoe UI and Consolas. Existing local packages in `_renders/deps` are also recognized.
- The sibling release `ocs-runner.exe`, the repo’s P-06, P-12c and P-12d helpers, the OCSParity project and UE 5.9 resolved by the environment probe. Captures used Windows 11, D3D12, Ryzen 7 9800X3D and GeForce RTX 5090. The two primary runs used a fresh 5.9.0-61469031 editor process each, with texture streaming and dynamic resolution disabled. Run one editor at a time.

## Geometry and installed checks

```powershell
$p = 'prototypes/p12e_f5e_exterior_lods'
$w = "$p/_renders/pass3"
python -B "$p/lods/approved.py" --check "$p"
python -B "$p/lods/approved.py" --stage
blender -b --factory-startup --python-exit-code 1 -P "$p/lods/build.py"
blender -b --factory-startup --python-exit-code 1 -P "$p/lods/build.py" -- --installed
python -B "$p/lods/maps.py"
python -B "$p/lods/gauges.py"
python -B "$p/lods/validate.py" --installed
python -B "$p/lods/linkages.py" --installed
blender -b --factory-startup --python-exit-code 1 -P "$p/lods/sweep.py" -- --levels 3210 --installed
..\ocs-local\target\release\ocs-runner.exe check-asset --manifest "$p/asset_manifest.toml" --json | Set-Content -Encoding utf8 "$w/installed-sdk.json"
```

`approved.py` checks the signed record before reading the 21 approved files. It refuses to replace a partial working set. `build.py` generates the three levels independently, with protected shape and UV boundaries, local quadric collapses, sampled mechanical sections, grouped rigid weights and cache-local opaque indices. The second invocation rebuilds in isolation and compares every installed GLB, the maps and manifest. It does not recreate or optimize the master. The installed files, the source archive and the batch axes must remain in place.

`maps.py` checks the entire mip index and physical payload for every shared image. Its temporary PNG controls use the approved top mip, with positive Z restored from BC5 XY. The binary geometry, indices, skin, materials, texture references by index and scene hierarchy are compared to the shipping inputs in `editor.py`. UE generates its own control mips. The native runs go directly to the installed KTX2-referencing files.

The original inspected pose clip and P-12c working assembly are local reference inputs for validation only. For other checkouts, [testdata.py](lods/testdata.py) reads the retained [numeric fixture](lods/inspection.json.gz). This is compressed JSON of the 987 timed tracks, referenced float arrays, seven clearance volumes and provenance. It has no aircraft geometry, textures or review imagery. The source material has the same CC BY-SA 4.0 notice as the aircraft. All track keys and values were compared against the inspection file. Rebuilding the gauge GLB from the numeric input reproduced its exact SHA-256. When available, a present but altered source fails its identity check. Run `python -B "$p/lods/testdata.py"` only to compare the data to the original local files.

## UE 5.9 editor

```powershell
python -B tools/proto/ue5_env.py
python -B "$p/lods/ue.py" native shading travel lineup orbit ranges compare articulation matched crossings --installed
python -B "$p/lods/ue.py" decoded travel lineup orbit ranges compare articulation matched crossings packet --installed
python -B "$p/lods/ue.py" decoded retest mechanical --installed --portable
python -B "$p/lods/assess.py"
```

Each process writes a fresh folder and a run index under `$w`. The portable run explicitly replays the retained samples. The 107 test states per level read back angles from imported component or bone transforms, three tire weights, both stabilators and their fixed parent, and all seven attachment frames. Interchange supplies the meshes. The script poses a transient poseable mesh and swaps visibility of the separate imports at the manifest thresholds. This measures editor behavior. It does not exercise a packaged loader or a headset.

- [Camera definitions](lods/itinerary.py) use right, forward and up in metres. The overhead row order is 0/1 then 2/3. The walkaround uses 13 five-metre feature targets. The range pairs use one clean broadside and one three-quarter view with seven gauges at 50, 300 and 2,000 metres.
- [Capture settings](lods/exterior_cameras.py) use the OCSParity sky and floor, four shadow cascades and a second directional fill. Each frame records lens, aim, eye, illumination, signed pose inputs, actual selection and digest. The crossings use the daylight rig, intensity factor 1.76, 1920 × 1080, 100% resolution and 60° horizontal FOV. Five settled captures precede each export.
- The parked sphere is centred at (0, −0.1144, 2.032) m, radius 8.536072 m. For these 16:9 captures the UE screen size is `radius × (16/9) / (distance × tan(HFOV/2))`. Use the common centre even when the gear moves. The outer 20.5% on both sides of each distance is covered in 48 samples each way. Switches occur between samples 23 and 24, without forcing a level.
- Pairs held at the threshold use the identical camera, pose and lights on either side. [Projection tests](lods/projection.py) integrate the front-face footprint of the airframe alone on a 4×4, 8×8 or 16×16 subpixel grid. The overlap is intersection over union. The RGB comparison uses the actual captured pixels over the union, including any occluding gauges. The motion statistic compares a central 900 × 560 crop against neighbouring steps. It includes camera travel and animation, so it cannot distinguish their effects by itself.
- The [measurement record](evidence/inspection.json) includes exact source and frame hashes, the signed ranges, geometry and decoded material checks, full collision summaries, lenses, matched pairs and stored evidence. Full sweeps are local. Editor image hashes bind this run and can change with drivers or fresh rasterization. Rebuilds should reproduce the model bytes.

## Flap evidence

Run this focused diagnostic after the installed checks. It inspects the installed GLBs and writes only under `$w`. No governance tool is modified.

```powershell
python -B "$p/lods/ue.py" native flaps --installed --portable
python -B "$p/lods/flaps.py"
& "$p/lods/plates.ps1" -Flaps
```

[flaps.py](lods/flaps.py) follows the primitive indices, skin joint slots and normalized vertex weights independently of part metadata. It measures each nondegenerate panel’s maximum movement about the stored hinge using the inverse bind matrix. The UE test fixes all other controls at inspection time 22 s, records both sides of both edges at 1920 × 1080 and 42° HFOV, and commands neutral, full travel and reset. Each camera stays fixed for its three samples. Every angle comes from UE bone readback. The frame count of pixels with any RGB channel change above 15 compares deployment and reset to neutral. Minor raster variation remains after reset.

The [retained diagnostic](evidence/flaps.json) includes hashes for every image and the four direct GLBs. Contact sheets are in `$w/review/Flaps-LOD*.png`. It documents why the original mesh-or-child check missed the joint-driven panels.

## Repository validation

The approval checkpoint `fbc4266` predates [P-12e-02](TRACK_A.md). Keep the approved task checkout on `proto/p-12e`. Run the standard finisher from a separate checkout of local `main` at `f097e517e15d4bab28248b528a97084cfc51b6c2`. The `--repo` option points all task, queue, SDK and evidence checks at the production checkout. The original check there reproduces the four false negatives. No branch merge is needed.

```powershell
python -B "$p/lods/approved.py" --check "$p"
if ($LASTEXITCODE) { throw 'Check the approval record and installed bytes' }
$rules = Join-Path ([IO.Path]::GetTempPath()) ("ocs-validation-" + [guid]::NewGuid().ToString('N'))
git worktree add --detach "$rules" f097e517e15d4bab28248b528a97084cfc51b6c2
if ($LASTEXITCODE) { throw 'Check the separate validation revision' }
try {
    python -B "$rules/tools/proto/finish_task.py" --repo . --id P-12e --summary "Verify the approved four-level exterior and its UE editor evidence" --dry-run
    if ($LASTEXITCODE) { throw 'Inspect the validation errors' }
} finally {
    git worktree remove "$rules"
}
```

Use the dry run for replay. The [local receipt](RECEIPT.json) records the original completion run, its SDK results and the exact checker revision in the owner notes.

## Handoff media and packet

```powershell
& "$p/lods/plates.ps1"
python -B "$p/lods/reel.py"
python -B tools/asset_review/build_review_packet.py --manifest "$p/asset_manifest.toml" --require-ue5 --ue5-shot "$p/evidence/ue5.png" --out "$w/review_packet.html"
```

The first two commands write contact sheets and silent 24 fps replays to `$w/review`. Playback resamples inspection time. The angular readouts come from UE. Full-size crops in the comparison sheets preserve the native pixel grid. Enlargements are identified on the sheets.

The packet command above leaves the delivered packet alone. For the original freeze the output argument was `--out "$p/review_packet.html"`. [freeze.py](lods/freeze.py) checked the installed files and raw UE images before `--retain` copied eleven original PNGs to evidence. It refuses to replace a different retained capture. [record.py](lods/record.py) bound that exact freeze and packet to `$w/inspection.json`, copied to `evidence/inspection.json` for review. Keep the approved record, retained images and receipt intact during subsequent comparisons.
