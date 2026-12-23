# F-5E 49 · whole aircraft v7

[Creative director review and playback instructions](director/README.md) · [46-second exterior motion GLB](_renders/F-5E-1986-Exterior-Motion-v7.glb)

[Review GLB](_renders/F-5E-1986-Whole-Aircraft-v7.glb) · [Packed Blender scene](_renders/F-5E-1986-Whole-Aircraft-v7.blend) · [Whole aircraft](evidence/ue5.png) · [Measurements](review.json) · [Basis](SOURCES.md)

This is the P-12d inspection model for the 1986 single-seat exterior. Orbit in Material Preview. Press Space in Blender to see the five-second deflector cycle. The other controls are parked in both portable files. The editor tests exercised their transforms separately.

## Matched UE 5.9 editor views

Both runs used the same 28 camera and pose records. Each link opens an original capture. The first two rows show how the sight line into the duct changes with the angle.

| Area | v6 | v7 | Other angles and poses |
| --- | --- | --- | --- |
| Splitter and duct | [Port](evidence/v6_liner.png) | [Port](evidence/liner.png) | [Starboard](evidence/intake.png) |
| Compressor | [Axial](evidence/v6_intake_axis.png) | [Axial](evidence/intake_axis.png) | [Aircraft](evidence/ue5.png) |
| Auxiliary intake doors | [Parked](evidence/v6_vanes.png) | [Parked](evidence/vanes.png) | [Open](evidence/inlets.png) · [Opposite side](evidence/vents.png) |
| Rear canopy seal | [Port](evidence/v6_seal_left.png) | [Port](evidence/seal_left.png) | [Starboard](evidence/seal_right.png) · [Closed](evidence/joint.png) · [Raised](evidence/lift.png) |
| Main wheel well | [Aft](evidence/v6_bay_aft.png) | [Aft](evidence/bay_aft.png) | [Rim](evidence/rim.png) · [Forward](evidence/bay_front.png) · [Down](evidence/gear.png) · [Transit](evidence/swing.png) · [Shut](evidence/lands.png) |
| Parked arresting hook | [Jaw](evidence/v6_jaw.png) | [Jaw](evidence/jaw.png) | [Throat](evidence/throat.png) · [Shoe](evidence/shoe.png) · [Mount](evidence/installation.png) |
| Drag chute housing | [Quarter](evidence/v6_cap.png) | [Quarter](evidence/cap.png) | [Side](evidence/cap_side.png) · [Aft](evidence/direct.png) · [Above](evidence/shoulder.png) |
| Exhaust skin | [Jacket](evidence/v6_pipes_skin.png) | [Jacket](evidence/pipes_skin.png) | [Both cases](evidence/cases.png) |

The abrupt inlet cutoff came from two layers of darkening at the splitter. Across that join, the median occlusion values in the two map regions changed from 249 and 107 to 199 and 199 on an 8-bit scale. The new duct then descends through 156 and 117. The compressor remains in shadow and is visible along the axis. The lower recess is still dark at grazing angles. These are artistic lighting estimates.

The apparent thin diagonal across the well was its exposed edge. The panel behind it faced inward. Both wells now have outward-facing, riveted returns. The real folding brace is retained. The rear canopy seal has a fixed backing behind the moving bead. Three rays on each side now meet rubber at the former hole. A narrow dark joint remains by design.

The auxiliary doors have painted blades, edge returns, spindle eyes and fixed supports on the original axes. The hook has a wider opening, a tapered forged profile, a wear shoe and a recessed pin. The drag chute cover now meets a curved seat following the actual deck. The exhaust skin uses the measured distance around each section and local grain in place of repeating stripes.

## Viewer report and production handoff

The three codes in the owner's v6 report are informational in the [Khronos issue list](https://github.com/KhronosGroup/glTF-Validator/blob/main/ISSUES.md). Local GLB inspection reproduced the counts. No aircraft was uploaded for this check.

| Portable GLB | Vertices | Triangles | Primitives | Materials | Tangents unused by glTF materials | UV sets unused by glTF materials |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| v6 a205fcb6 | 263,069 | 245,528 | 353 | 24 | 169 | 160 |
| v7 f4ac2f57 | 283,778 | 262,682 | 397 | 24 | 193 | 184 |
| LOD0 limits | | 150,000 | 55 | 10 | | |

* Node 47 is `PilotSocket_0`. Keep that transform and all seven stations. Both GLBs have 213 aircraft meshes, 227 nodes, 14 embedded images, one clip with two rigid deflector channels and no skeletal rig. The 8.128 × 4.064 × 14.681 m bounds are unchanged.
* The flagged tangent and UV streams represent 1,536,104 bytes in v6 and 1,895,216 in v7 before repacking. These totals are logical accessor sizes. Preserve any data needed for the runtime shaders, canopy effects, normal maps or import. Validate the final baked materials before pruning streams. These notices do not diagnose texture stretching or clipping.
* P-12e starts from `closure/build.py`. Primitive count is an export cost indicator. Measure actual draws and frame cost in UE. The auxiliary doors and supports alone use 124 primitives here, up from 82. First consolidate their finishes on a common atlas, bake small fittings, group pieces with identical motion and simplify the exterior seat. Preserve the hinge axes, silhouettes, door thickness, seal backing and duct depth. Verify the part map before merging any moving nodes.
* The runtime pass still owes four LODs, compressed textures, the manifest, transition and clearance checks, and runtime validation. Recheck inherited zero-area faces, collapsed UVs, the ten mesh names with degenerate tangent diagnostics in both editor logs, and the UE `Transfers1` rename. Track A still needs live deflector activation and the four main-leg brace helper transforms.

## Evidence and limits

Independent visual and assembly retests accepted editor source `1a058703`. The parked hook has 14.0 mm clearance at the earlier collar interference. All 528 independent door-to-support checks confined contact to the spindle region. The export passed its installation sweep, the 201-position gear and 181-position brake checks and 130 transforms in each of ten UE states. All 120 motion records and 16 part keys are retained. Seven test gauges are excluded from the portable GLB. The packed scene was reopened. A fresh rebuild differed by 16 bytes in two seat tangents. Positions, normals, UVs and images matched.

A faint hairline remains near the chute hinge at close range and the well return is slightly lighter than the belly. The parked hook, latch and hinge details are visual estimates. No deployed hook, packaged performance or physical VR result is claimed.

## Reproduce

Run in PowerShell on the review workstation from the repository root.

```powershell
$bl = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
$d = "prototypes/p12d_exterior_refinement"
$q = "$d/closure"
& $bl -b --factory-startup --python-exit-code 1 -P "$q/build.py"
& $bl -b --factory-startup --python-exit-code 1 -P "$d/deflectors/check.py" -- --closure
& $bl -b --factory-startup --python-exit-code 1 -P "$d/underside/contact.py" -- --closure
python -B "$d/deflectors/review_glb.py" --closure
& $bl -b --factory-startup --python-exit-code 1 -P "$d/deflectors/playback.py" -- --closure --blend
& $bl -b --factory-startup --python-exit-code 1 -P "$q/build.py" -- --repeat
python -B "$q/views.py"
```

Pass the editor run folder name to `python -B "$q/report_v7.py" <run>`. On this machine, adding `uea05f7d78d` as the second argument refreshes the archived comparisons from the matched v6 captures.
