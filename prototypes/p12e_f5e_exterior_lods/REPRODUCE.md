# Reproducing the personal review

This is a LOD0 checkpoint for P-12e. The GLB, map inventory and evidence already exist. All commands below start at the root of the matching ocs-assets production checkout on `proto/p-12e`. They do not install an aircraft, finalize a task or generate another LOD.

## Environment used

- Windows x64, CPython 3.12.10 without optimization, NumPy 2.5.5 and Pillow 13.0.0. The task-local ignored `_renders/deps` directory supplies SciPy 1.18.1, ispc_texcomp 1.0.1, imageio-ffmpeg 0.8.2 and meshoptimizer 0.2.30a0. Use the same versions to compare hashes. The v10 source, its dependencies, the accepted three GLBs and the local P-12c envelopes must be available.
- Blender 5.3.1 on PATH with `ktx.dll` in its blender.shared directory. The optional KTX_BIN environment variable identifies that directory if it is elsewhere. LLVM clang++ 23.1.7 builds the local C++17 reduction library. The review strips use the Windows Segoe UI and Consolas font families.
- The sibling release build of ocs-runner, the UE 5.9 editor resolved by `tools/proto/ue5_env.py`, and the local OCSParity project with its established render and inspection controls. The recorded editor is 5.9.0-61469031. Use the same light, exposure and view lists to compare. Tiny stochastic image differences are possible on a rerun. Reruns get new directory names.

## Protect the packet and reproduce one level

```powershell
$p = 'prototypes/p12e_f5e_exterior_lods'
$l = "$p/lod0"
$a = "$p/_renders/l0r2"
python -B prototypes/p12d_exterior_refinement/v10/verify10.py
python -B "$l/produce.py" --fits
..\ocs-local\target\release\ocs-runner.exe check-asset --manifest "$p/asset_manifest.toml" --json
```

The build checks the approved packet digests, regenerates clean source layers, reduces geometry, applies the approved configuration and paint, transfers the instruments, allocates materials and writes BC mip chains. Then it audits the exported data and invokes the SDK on the scratch manifest. With `--fits`, it also runs the Blender import, gauge, mount and collision checks. `--check-only --fits` rechecks an existing scratch build. Use the recorded original versions. A pre-existing scratch build is working data and can be replaced by those commands. Keep a separate copy of any changes first.

The working destination is `_renders/l0r2/scratch_lod0`. Compare its runtime GLB, manifest and twenty map digests with `production_review.json`. Do not copy a changed result over the reviewed files. The original working build and independent clean source replay agreed on the 24 aircraft files including both inspection controls. The SDK warning concerns a 149,977 triangle count. It omits external texture dimensions and BC memory from the budget estimate. Inspect the measured mip inventory in `export-check.json`.

The archived identity is `_renders/l0r2/review-65940f9f5030-43f2772f36/snapshot.json`. Its digest is `5aed5a247069f03748c03234cc644be4c561375bc2c647085b01a29d5a26dd5b`. There are 48 source, product and test records in that snapshot and 765 primary UE image hashes. The frozen snapshot lives in the ignored working area. Its reference directory and hashes must stay intact. The production tree holds the actual manifest, GLB, maps, reproducible sources and a small set of original UE images. The runtime ZIP supplies the same runtime files. Extract it with the maps folder beside the GLB.

## Rebuild the UE comparisons

Use the run list below to recover the view groups. Each command emits a new `ue…/detail` directory with a run record, engine log and original PNGs. The trailing `apronlight` is a lighting option. The aliases below index the local review. Record fresh directory IDs for a rerun. The direct probe intentionally produces an import report without PNGs.

```powershell
python -B "$l/run49.py" v10 orbit joints travel fans details build close apronlight  # B  ueba08928f83
python -B "$l/run49.py" v10 backdrops  # BB  ue5c2fbbd1b4
python -B "$l/run49.py" v10 fit  # BF  ue43e3bd9e83
python -B "$l/run49.py" v10 signals surround  # BS  ueb9c3b45d5f
python -B "$l/run49.py" v10 radome shark nosecheck  # Bsh  ue02ce166785
python -B "$l/run49.py" v10 photos w44 mouth outline  # B7  ue37865d871d
python -B "$l/run49.py" v10 glints rotorholds apronlight  # BM  uea2c0f70f03
python -B "$l/run49.py" v10 rotorwalks apronlight  # BW  uec792477a15
python -B "$l/run49.py" v10 receivers distance apronlight  # BR  ue755ca3b1d7
python -B "$l/run49.py" v10 retest apronlight  # BR2  ue9333a75418
python -B "$l/run49.py" v10 reversal apronlight  # XR  ue30c38a7d02
python -B "$l/run49.py" batch portrait reversal suncheck apronlight  # HR  uedfe171b309
python -B "$l/run49.py" batch joints backdrops orbit signals travel fit fans details build close apronlight surround buffers switch mouth w44 photos outline shark approach radome nosecheck receivers retest distance  # H  uea74ea6479f
python -B "$l/run49.py" direct probe  # Hstock  ue2eeb2d70d3
python -B "$l/run49.py" batch fixtures switches apronlight  # Hfit  ue86bbfd2a69
python -B "$l/run49.py" raw signals fit  # Hraw  ue78e1cf49c4
python -B "$l/run49.py" power signals lampsweep apronlight  # Hpower  uee65cd59f66
python -B "$l/run49.py" batch glints rotorholds rotorwalks apronlight  # HM  ue378fb489c1
python -B "$l/run49.py" batch airshow rigging apronlight  # HA  ue364f4fdc1b
python -B "$l/run49.py" batch turns apronlight  # HT  ue3d13088bf3
```

The fresh master runs import the approved parked GLB and use the accepted exterior or ground motion as appropriate. The direct probe imports the actual KTX2-referencing GLB. It produced 54 material slots and no external textures. The remaining UE runs import `Bound.glb`, a parked control with the same geometry, skin, indices, transforms and assignments. The 20 images are PNGs decoded from the exported BC top mips. The conversion preserves 11,677,348 bytes of geometry data. No image treatment from the old rejected candidate enters the comparison.

The normal controls add the existing inspection glass and mirror materials and run the named motion on the imported assembly. The raw control removes the visual overrides. The powered demonstration adds transient test lighting and colors sampled from the lens maps. The fit run uses external clearance gauges for the seven station frames. The inspection GLB contains the same decoded maps, a 118 s inspection, a 16 s ground turn and a 1 s parked reset, each with all 329 channels for deterministic switching. Only the first two are source motions. No claim of native game playback or automatic metadata resolution follows from the editor.

## Verify captures and encode the five films

The original alias table is `lod0/ue_runs.json`. For an independent rerun, create a working copy under the ignored tree with the new IDs, then pass its path to the proof script. Do not point new images at the old film records.

```powershell
$ids = Get-Content -Raw "$l/ue_runs.json" | ConvertFrom-Json
$sample = [guid]::NewGuid().ToString('N')
$proof = "$a/check-$sample"
$movies = "$a/films-$sample"
python -B "$l/proof49.py" "$l/ue_runs.json" $proof
python -B "$l/temporal49.py" $ids.BM 6
python -B "$l/temporal49.py" $ids.HM 6
python -B "$l/screening49.py" 01-Airframe $movies "airshow,$($ids.HA)"
python -B "$l/screening49.py" 02-Mechanisms $movies "rigging,$($ids.HA)"
python -B "$l/screening49.py" 03-Turn-and-lights $movies "turns,$($ids.HT)" "lampsweep,$($ids.Hpower)"
python -B "$l/screening49.py" 04-Surface-comparison $movies "glints,$($ids.HM),$($ids.BM)"
python -B "$l/screening49.py" 05-Intake-comparison $movies "rotorholds,$($ids.HM),$($ids.BM)" "rotorwalks,$($ids.HM),$($ids.BW)"
```

The proof checks source hashes, PNG sets and dimensions, matching camera and pose fields, UE assembly readbacks, reset images, mount visibility and contact results. The temporal check projects the 28-blade ring at each frame, including the aircraft’s rise and pitch, and follows its repeating angular pattern in the six fixed 6° runs. Judge slow motion and walking views separately. The encoder checks both inputs for each pair, uses all original frames in order and decodes each finished file at 24 fps. It leaves the full-resolution UE source frames in place. Reference always appears on the left in split views. The review PDF and its original PNG archive include a page index for the 33 initial screenshots and separate evidence for Max’s later configuration direction.

Stop at Max’s personal review. The next pass remains reserved. No adoption, lower levels, transitions, final portability run or receipt are part of these instructions.

