# 1986 F-5E · Whole-aircraft owner review v3

[Complete GLB](_renders/F-5E-1986-Whole-Aircraft-v3.glb) · [Packed Blender file](_renders/F-5E-1986-Whole-Aircraft-v3.blend) · [Measurements](review.json) · [References](SOURCES.md)

[![Raised door and paired openings in the UE 5.9 editor](evidence/inside_raised.png)](evidence/inside_raised.png)

| Closed | Halfway | Raised |
| --- | --- | --- |
| [![Closed](evidence/inside_closed.png)](evidence/inside_closed.png) | [![Half](evidence/inside_half.png)](evidence/inside_half.png) | [![Raised](evidence/inside_raised.png)](evidence/inside_raised.png) |
| [![Quarter view closed](evidence/quarter_closed.png)](evidence/quarter_closed.png) | [![Quarter view halfway](evidence/quarter_half.png)](evidence/quarter_half.png) | [![Quarter view raised](evidence/quarter_raised.png)](evidence/quarter_raised.png) |

[Whole aircraft](evidence/ue5.png) · [Both doors](evidence/deck_raised.png) · [Reverse angle](evidence/well_raised.png) · [Muzzle and hinge](evidence/rim_closed.png) · [Raised head-on](evidence/grazing_raised.png) · [Closed head-on](evidence/grazing_closed.png) · [Plan](evidence/plan_raised.png) · [Side](evidence/side_closed.png)

In Blender press Space for the five-second inspection loop. At 24 fps use frame 0 for closed, 36 for half travel, 48–72 for raised and 96 for closed again. Orbit in Material Preview with the middle mouse button. The aircraft is parked with the canopy closed. Only the two deflectors move.

## What changed

Each door carries a curved backing plate with two flared ribs. Their oval openings have continuous turned edges. The door and seat follow the same tapered corner curve. A darker folded liner, shallow channels in the floor, worn ribs and a blued tube use the existing alloy, roughness and normal maps. The door pivots, muzzle locations and surrounding forebody are unchanged from 56d6228.

Fig. 6 of the Configuration III parts supplement shows the surrounding panels, seal, drains and forward bushing. The two outlines in the open inset of USAF Fig. 1-33 suggest paired openings. Their shape, the attachment to the door, interior details, wear and 78° travel are artistic estimates. The photos constrain the overall silhouette. They do not resolve the internal shapes or travel.

## Evidence and limits

* **Accepted for owner inspection.** UE 5.9 imported the complete assembly and hid its seven fit gauges for photography. Ten installation poses passed. The two deflectors matched the reference transforms at closed, halfway, raised and reset with less than 0.001 mm sampled world-axis error.
* **Accepted in Blender.** Each reimported leaf cleared the airframe, barrel, markings, nose well and nose gear through 201 samples with no pivot drift. The pin contact is intentional and excluded. All five components per leaf formed closed surfaces, passed the non-adjacent triangle overlap test and touched as an assembly. Blender played the portable GLB and reopened the packed scene with 221 objects and 14 images. Windows blocked extension and thumbnail cache writes outside the project.
* **Independent art review.** The first review flagged faceted corners and bright rib edges. The revised curvature and narrower highlights passed retest. The inset plate still shows small facets at extreme magnification. The dark pocket under the muzzle looks deeper than in the photograph. Lighting and the viewing angle leave the depth uncertain.
* **Independent integration review.** The portable model preserves the source geometry, material bindings and station frames after removing seven gauges and adding the review animation. Compared with v2, the fittings retain their materials in a different slot order. The seat tangents match v2. The same ten zero-area triangles remain on the airframe and wing boxes.
* **Deferred to P-12e.** This preview has 186,446 triangles, 344 primitive uses and 24 materials, above the hero shipping limits. Address inherited degenerates, the Transfers binding and material consolidation while preserving the silhouette, openings and motion. See [P-12d-01](../TRACK_A.md) for live state ownership. Packaged and headset testing remain outstanding.

This is an owner follow-up on proto/p-12d. The P-12d receipt at 06922b8 describes the original two-pass review of 15b7a509. The previous preview is at 56d6228. Use deflectors/build.py to reproduce v3 after owner review. The parent master.py alone still builds the earlier nose. Working exports stay local in the ignored _renders folder. No new queue receipt or runtime pin changes.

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
