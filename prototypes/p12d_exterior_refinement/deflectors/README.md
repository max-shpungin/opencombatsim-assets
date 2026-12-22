# 1986 F-5E · Whole-aircraft owner review

[Complete GLB](_renders/F-5E-1986-Whole-Aircraft.glb) · [Packed Blender file](_renders/F-5E-1986-Whole-Aircraft.blend) · [Measurements](review.json) · [Reference record](SOURCES.md)

This is Max’s follow-up to the P-12d source receipt at 06922b8. That receipt and its two-pass record remain the historical review of 15b7a509. The new nose supersedes its muzzle finding. Use **deflectors/build.py** for this version when the owner is ready for P-12e. The parent master.py alone still builds the earlier version. The working exports are local and stay under the ignored _renders folder.

[![Full aircraft in the UE editor](evidence/ue5.png)](evidence/ue5.png)

| Doors closed | Doors raised |
| --- | --- |
| [![Closed](evidence/quarter_closed.png)](evidence/quarter_closed.png) | [![Raised](evidence/quarter_raised.png)](evidence/quarter_raised.png) |

[Head-on close-up](evidence/grazing_closed.png) · [Plan view](evidence/plan_raised.png) · [Side view](evidence/side_closed.png) · [Half travel](evidence/quarter_half.png)

The new nose has two plain barrels, short pressed recesses with a pale forward runout and a separate, flush door ahead of each. The trough spans 2.495 to 2.865 m aft of the pitot tip. The hinge and 78° illustrated travel are estimates. Before firing, the doors can rise together. The preview holds them open for inspection. In Blender use Material Preview and orbit with the middle mouse button. Press Space to play the five-second inspection or scrub frames 0, 36, 48, 84 and 96 at 24 fps. The aircraft stays parked. The canopy is closed. The whole exterior, external seat representation, seven mounts and all 14 embedded images are present. Only the two doors move in this clip.

## Evidence and limitations

UE 5.9 checked the full assembly with its fit gauges hidden for the photographs. All ten installation poses passed. Two mirrored pivots passed through closed, half, raised and reset with less than 0.001 mm sampled world-axis error. Each leaf also cleared the surrounding hull, barrel, marking mesh, nose well and nose gear in a 201-position Blender sweep. Contact at the hinge pins is intentional.

The separate integration reviewer matched the gauge-free portable mesh, images, station frames, keys and motion to the inspected source. Blender independently played the GLB and reopened the packed file. The art reviewer identified light inside the bores and a sharp shading step at the painted runout. The final export uses a graduated shadow in the existing alloy tile. The reviewer cleared both in the final grazing and quarter views. The bore and hinge detail, pocket fittings, stowed hook, sight and seat remain exterior approximations.

This is an owner preview. No new queue receipt, LOD optimization, live signal, packaged test or headset claim. The source still exceeds shipping limits at 179,564 triangles, 344 primitive uses and 24 materials. Check the ten inherited zero-area triangles, earlier tangent variation and Transfers binding during optimization. Maintain the pivots, station frames and coverage at each LOD. See [P-12d-01](../TRACK_A.md) for live state ownership. The underlying cockpit and exterior runtime pins are unchanged.

## Rebuild from the repository root

Use Blender 5.3.1, the P-12d Python environment and the existing UE 5.9 installation. Stop on any failure. The UE script prints its run folder. Work in a fresh checkout to retain this review’s exact local files.

```powershell
$bl = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
$g = "prototypes/p12d_exterior_refinement/deflectors"
& $bl -b --factory-startup --python-exit-code 1 -P "$g/build.py"
& $bl -b --factory-startup --python-exit-code 1 -P "$g/check.py"
python -B "$g/views.py"
python -B "$g/review_glb.py"
& $bl -b --factory-startup --python-exit-code 1 -P "$g/playback.py" -- --blend
```
