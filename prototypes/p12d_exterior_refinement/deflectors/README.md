# 1986 F-5E · Whole-aircraft owner review v2

[Complete GLB](_renders/F-5E-1986-Whole-Aircraft-v2.glb) · [Packed Blender file](_renders/F-5E-1986-Whole-Aircraft-v2.blend) · [Measurements](review.json) · [Reference record](SOURCES.md)

This is Max’s follow-up to the P-12d source receipt at 06922b8. That receipt and its two-pass record remain the historical review of 15b7a509. The new nose supersedes its muzzle finding. Use **deflectors/build.py** for this version when the owner is ready for P-12e. The parent master.py alone still builds the earlier version. The working exports are local and stay under the ignored _renders folder.

[![Full aircraft in the UE editor](evidence/ue5.png)](evidence/ue5.png)

| Doors closed | Doors raised |
| --- | --- |
| [![Closed](evidence/quarter_closed.png)](evidence/quarter_closed.png) | [![Raised](evidence/quarter_raised.png)](evidence/quarter_raised.png) |

[Both doors](evidence/deck_raised.png) · [Inside the door](evidence/well_raised.png) · [Raised head-on](evidence/grazing_raised.png) · [Closed head-on](evidence/grazing_closed.png) · [Plan view](evidence/plan_raised.png) · [Side view](evidence/side_closed.png) · [Half travel](evidence/quarter_half.png)

In Blender press Space for the five-second inspection loop. At 24 fps use frame 0 for closed, 36 for half travel, 48–72 for raised and 96 for closed again. Orbit in Material Preview with the middle mouse button. The parked aircraft includes the closed canopy, exterior seat, seven mounts and 14 embedded images. Only the two doors move.

Compared with 8c430a1, each leaf carries two open rings on tapered supports. The doors have formed edges, a recessed inner face and hinge shoulders. The fixed panel has a stepped opening, a darker floor and cross-head fasteners. The trough now starts closer to the seam, spanning 2.485 to 2.865 m aft of the pitot tip. The original hinge datums, barrels and surrounding nose profile are retained.

The separate panel, seal, drains and forward hinge bushing appear in Fig. 6 of the Configuration III parts supplement. The two rings follow the open inset in Fig. 1-33 of the earlier USAF manual. Their attachment, depth, the wider opening and the 78° travel are visual estimates. The small flight photos establish the silhouette. They cannot settle the interior arrangement or finish.

## Evidence and limitations

UE 5.9 checked the full assembly with its fit gauges hidden for the photographs. All ten installation poses passed. Two mirrored pivots passed through closed, half, raised and reset with less than 0.001 mm sampled world-axis error. Each leaf cleared the hull, barrel, markings, nose well and nose gear across 201 Blender samples on the opening and closing path. A separate check on the imported triangles verified contact between each door, its supports and both rings. Hinge pin contact is intentional and excluded from the sweep.

Blender played the GLB and reopened the packed file. Windows blocked external extension and thumbnail cache writes. The saved scene retained all 221 objects and 14 packed images. The independent art review led to a narrower painted strip between each door and trough and smaller cross-head fasteners. On retest, the hinge corners remained less recessed and the troughs cleaner than in the close-up photograph. The wells are plain and the ring profiles conspicuous at high magnification. The reviewer found no blocker for owner inspection.

The independent integration review matched the 207 retained meshes, all materials and images to the UE source after removal of seven fit gauges. All 221 node interfaces and the seven station frames are preserved. Geometry changes cover the gun deck, the two moving assemblies, fittings and the conforming nose markings. The same ten zero-area triangles remain from v1. Three seat tangents varied by up to 2.67° without a change in seat geometry.

This is an owner preview. No new queue receipt, LOD optimization, live signal, packaged test or headset claim. The portable model exceeds shipping limits at 182,334 triangles, 344 primitive uses and 24 materials. Check inherited degenerate triangles, tangent variation and Transfers binding during optimization. Maintain the pivots, station frames and coverage at each LOD. See [P-12d-01](../TRACK_A.md) for live state ownership. The underlying cockpit and exterior runtime pins are unchanged.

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
