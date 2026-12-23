# Aircraft 49  /  Reproduction

Use the original repository on proto/p-12d at c76a39514dd07cec9d4c57ab01034ea645aa944b with the local P-12d historical sources, untracked v8 and v9 trees, output dependencies and reference library intact. This is an owner-directed source continuation. The historic queue task is not re-opened. Work from the actual v10 directory, not the archival source copy.

## Build

Tested with Windows, Blender 5.3.1, Python 3.12.10 on PATH, Pillow 13.0.0 and NumPy 2.5.5. The UE editor is 5.9.0 build 61469031. Keep the existing project-specific modules, P-08, P-09, P-10b and shelf installation, procedural generators and frozen v9 GLBs available. paths10.py checks all three v9 digests and the baseline manifest before construction. The file under Technical/Source/station.json records the installed panel inputs. Use a fresh alphanumeric tag for every build.

```powershell
Set-Location C:/Users/Max/Projects/ocs-assets/prototypes/p12d_exterior_refinement/v10
blender -b --factory-startup --python-exit-code 1 -P forge10.py -- copy01 complete fresh
blender -b --factory-startup --python-exit-code 1 -P forge10.py -- copy02 complete fresh
python -B integrity10.py copy01 copy02
python -B proof10.py copy01
blender -b --factory-startup --python-exit-code 1 -P fit10.py -- copy01
blender -b --factory-startup --python-exit-code 1 -P sweep10.py -- copy01
blender -b --factory-startup --python-exit-code 1 -P roll10.py -- copy01
```

The three GLBs appear directly under _renders/copy01. Use complete fresh for reproduction. The review source masterG reused its unchanged local procedural pages after the cable correction. masterH regenerated everything from source and matched all three bytestrings. Only masterG was used for final views. The v8 scene builder resolves its local installation modules, then v10 supplies the physical constructors and derived finish pages. The original v9 sampler buffers are remapped by target name. No manual Blender save or image touch-up is needed. The time-dependent inspection lamp power and pavement are editor-side equipment in the inherited rig.

## UE editor

Run sequentially to keep peak editor memory modest. Each invocation prints a unique _renders/ue…/detail directory. Keep the command, run, clocks, source times and raw captures together. A failed import without run.json cannot substantiate inspection. The original capture batch encountered memory pressure. The review uses only successful replacement runs.

```powershell
python -B ue10.py copy01 apronlight details optics pilot build skin9 photos9 arch9 bow9 regression apron9 lamp9 ducts full_buffers readback
python -B ue10.py copy01 apronlight systems travel9
python -B ue10.py copy01 apronlight airframe flight
python -B ue10.py copy01 apronlight surface9
python -B ue10.py copy01 taxi9 ground turnreview
python -B ue10.py copy01 apronlight frontreview
python -B ue10.py copy01 apronlight aftreview
python -B ue10.py copy01 apronlight close rotors powerreview
python -B films10.py copy01 airframe flight systems travel9 ground surface9 rotors
python -B ue10.py baseline pilot build skin9 arch9 bow9 photos9 regression
python -B ue10.py baseline details optics
```

These are names of camera groups. An inherited group suffix does not select the previous asset. The GLB is always selected by the first argument. films10.py locates the finished captures by tag. It requires completed index files and uses Blender VSE, silent H.264, 1280 × 720, 30 or 7.5 fps. The source is the same sequence in both cases. Replaying the editor is subject to real clock and GPU variation.

## Inspect and reproduce the evidence

Use [the independent packet](_renders/review-00cfd15685/F5E-Director-v10/START-HERE.md) first and [the second-stage guide](_renders/review-00cfd15685/Verification/START-HERE.md) afterwards. The evidence is local and contains study extracts. Do not publish it as a licensed reference collection. Source scripts carry their own licensing. The generated GLBs contain the repository attribution.

release10.py records the capture IDs used here. Its three assembly operations are start, assemble and freeze. They intentionally refuse to replace the review directory. For a separate evidence rerun, bind its constants to the corresponding fresh tag and job IDs and choose a new empty output name. Historical iteration IDs are deliberately retained for comparison. The successive local study records are frozen-first.json, recheck.json and local-check.json. They are copied to Technical. The full hash check can be repeated from this directory.

```powershell
python -B verify10.py
```

No queue completion command, archived receipt, optimization stage or Track A change belongs to this reproduction.
