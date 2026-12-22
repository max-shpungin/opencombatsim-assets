# F-5E 01549 · Nose and canopy review v5

[Whole aircraft GLB](_renders/F-5E-1986-Whole-Aircraft-v5.glb) · [Packed Blender scene](_renders/F-5E-1986-Whole-Aircraft-v5.blend) · [Measurements](review.json) · [References](SOURCES.md)

[![Closed canopy in UE 5.9](evidence/glance.png)](evidence/glance.png)

## Matched UE 5.9 editor captures

The upper nose now rolls down a little sooner on both sides. The windscreen still seats on its level rim. The narrow rear frame at the rail widens toward the crown, with a more upright edge along the glass. Open either image in a pair for the original 1920 × 1080 view. The camera position, lens, lighting and parked pose match in each row.

| v4 · 7c5f919 | v5 |
| --- | --- |
| [![Rear closure before](evidence/v4_rear_frame.png)](evidence/v4_rear_frame.png) | [![Rear closure after](evidence/rear_frame.png)](evidence/rear_frame.png) |
| [![Shoulder before](evidence/v4_shoulder.png)](evidence/v4_shoulder.png) | [![Shoulder after](evidence/shoulder.png)](evidence/shoulder.png) |
| [![Front before](evidence/v4_head_on.png)](evidence/v4_head_on.png) | [![Front after](evidence/head_on.png)](evidence/head_on.png) |

The first two pairs use a 5 m camera range. The front pair uses 14 m to limit perspective. [Low front quarter](evidence/apron.png) · [Seal at the rail](evidence/heel.png) · [Nose profile](evidence/nose_match.png) · [Open profile](evidence/open_profile.png) · [Stays and aft lip](evidence/open_frame.png) · [Full aircraft](evidence/clean.png)

## Shape and fit

| Measured on the exported aircraft | v4 | v5 |
| --- | ---: | ---: |
| Crown height at 4.24 m aft of probe | 1.9494 m | 1.9494 m |
| Fall at 200 mm either side | 14.2 mm | 19.0 mm |
| Fall at 300 mm either side | 36.9 mm | 52.5 mm |
| Fall at 350 mm either side | 57.4 mm | 73.8 mm |
| Rear glass edge from vertical | 27.6° | 15.7° |
| Moving rear seam from vertical | 32.0° | 39.7° |

The two angles use the projected moving metal from 2.12 to 2.45 m above ground. The reference angles are visual estimates. The centreline of the nose, overall length, windscreen footprint, sill, crown height, pilot eye, seat, optical sight, stays and hinge datums remain fixed. The added rake carries the upper closure farther aft. The original gas deflectors and previous finish are retained.

* **Accepted in independent art review.** The low front view shows continuous shoulders under the level windscreen. The raised lip clears the spine. The lower seal has a small square recess without visible daylight. This detail and the exact windscreen apron width remain approximations. Retain them unless they become conspicuous at exterior viewing distance.
* **Accepted in independent integration review.** Source `2474ec7c` and the follow-up editor views use the same geometry. UE 5.9 imported all 228 nodes including seven gauges and checked 116 motion bindings, 16 part keys and 10 poses. Motion, pose and deflector records match v4 apart from the model digest. All 3,071 canopy and support pair checks passed through the 46 mm lift and 38° sweep. Sill seals touch only at closure. Minimum stay engagement was 49.64 mm.
* **Portable review.** The gauge-free GLB `fe6b5a45` contains the full aircraft, 221 nodes and 14 embedded images. The packed Blender scene was reopened. Use Material Preview and orbit with the middle mouse button. Press Space for the five-second gas deflector inspection at 24 fps. Both leaves rise and return. The canopy stays parked in these files. The editor views above show the opening mechanism.
* **Repeatability.** The second full build matched positions, normals, UVs, images, materials, indices and animation metadata. Five tangent vectors differed across 28 bytes, three on the seat and one each on Airframe and Fittings. The largest vector difference was 1.848 on the seat. Handedness stayed fixed. Replaying v4 through the shared code varied only two tangents.
* **Deferred to P-12e.** This owner master has 195,570 triangles, 347 primitive uses and 24 materials. Build the four LODs and consolidate for 150,000 triangles, 55 primitives and 10 materials at LOD0. Track B should recheck the seat tangents, ten inherited zero-area triangles on Airframe and the wing boxes, UE Transfers1 rename, seven store stations and control motion. Carry forward the v4 limitations on the sparse shelf, similar exhaust patterns and estimated fittings. Track A owns live deflector activation. Packaged performance and physical headset use are unverified.

## Reproduce the review

This owner follow-up stays on `proto/p-12d`. The original receipt at 06922b8 remains historical. Models and full editor runs stay local in ignored directories. Use the local reference pack, Blender 5.3.1, Python 3.12, NumPy, Pillow and UE 5.9. From the repository root, stop on a failed command.

```powershell
$bl = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
$j = "prototypes/p12d_exterior_refinement/canopy"
$g = "prototypes/p12d_exterior_refinement/deflectors"
& $bl -b --factory-startup --python-exit-code 1 -P "$j/build.py"
& $bl -b --factory-startup --python-exit-code 1 -P "$g/check.py" -- --canopy
python -B "$g/review_glb.py" --canopy
& $bl -b --factory-startup --python-exit-code 1 -P "$g/playback.py" -- --canopy --blend
& $bl -b --factory-startup --python-exit-code 1 -P "$j/build.py" -- --repeat
python -B "$j/views.py"
```

Use the printed run name in `python -B "$j/evidence.py" <v5-run>` to verify the captures and refresh this review against the archived v4 camera records, measurements and PNGs. With the original v4 export and motion files available, `python -B prototypes/p12d_exterior_refinement/whole_aircraft/views.py --match-canopy` captures that baseline again. Supply its run name as the second argument to the evidence script to refresh both sides.
