# P-12d · director review package

The branch holds the brief templates and the verified capture and playback records. Use the [assembled brief](../_renders/F5E-Director-v7/START-HERE.md) on the review workstation. The [portable archive](../_renders/F5E-Director-v7.zip) includes both GLBs, the full-size editor captures, motion frames, boards and decision form. It contains no study photos. The director's verdict is pending.

The authoring source remains `closure/build.py` from c4180bd. The motion GLB demonstrates exterior movement on a stationary inspection rig. It has seven additional children for geometry that was merged into stationary or parent assemblies. It adds no simulation IDs. Never substitute the review animation for the master when building the LODs.

## Rebuild

Start with the checked v7 source, portable GLB, poses, camera records and maps described in the closure README. Work in the repository root.

```powershell
$bl = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
$q = "prototypes/p12d_exterior_refinement/closure"
& $bl -b --factory-startup --python-exit-code 1 -P "$q/motion_review.py"
& $bl -b --factory-startup --python-exit-code 1 -P "$q/verify_motion.py"
& $bl -b --factory-startup --python-exit-code 1 -P "$q/motion_stills.py"
python -B "$q/director_views.py"
```

Use the resulting UE editor folder name with `python -B "$q/director/package.py" <run>`. The recorded run is `ue01ca1dbba`. The packager verifies the editor identity, preserves the renders at their original resolution, builds the overview boards in PowerShell, and checks each local link and archived file. The SHA-256 list in `manifest.json` identifies the reviewed files. See `motion_review.json` for the animation channel inventory, end stops and reimport measurements.

The independent integration retest accepted the local review copy. Its readable limitations are in SECOND-PASS.md. The art review raised questions about the glass, skin weathering and undercarriage. Keep those separate from the creative director's own first pass. The next recommendation is P-12e, Persistent / High, after the source verdict.
