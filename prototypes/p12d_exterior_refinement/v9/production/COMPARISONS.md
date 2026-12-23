# Aircraft 49 · Registered production comparison

**For the owner and the second stage of review.** Start an independent appraisal in the separate [review folder](../F5E-Director-v9/START-HERE.md) before reading this record.

[Disposition by finding](../../../DISPOSITION.md) · [Reproduction](../../../README.md) · [All 433 paired views](PAIRS.md) · [Independent checks](CHECKS.md)

## Inlet installation

| Study 13, port front | Aircraft 49, port front |
| --- | --- |
| ![Original photograph from the local reference library](../../../../../../reference_docs/visual_refs/packs/f5e_f2_exterior_stores/views/13_photo_f5e_splitter_plate_lex_root.jpg) | ![UE 5.9, camera 64 degrees from the nose](Comparisons/photo13_A64.png) |

The left image is a link into the local library. Compare the splitter, perforations and masking of the face behind the lip. This is an angular match, with differences in airframe, perspective, exposure and ground equipment. The actual focal length and exact viewpoint are unknown. Also inspect [71 degrees](Comparisons/photo13_A71.png), [64 degrees with broad fill](Comparisons/photo13_H64.png) and the [closer angle](Comparisons/port_photo_40.png). The photograph constrains a quarter view. It cannot establish how much rotor should be visible looking straight in.

| Comparison | Inspection |
| --- | --- |
| [Development trials](Comparisons/00-Tests.png) | Port-only return and wing root trials before propagation |
| [Inside the lip](Comparisons/01-Inlets.png) · [5 m](Comparisons/02-Depth.png) | Axis, appearance of the compressor and progressive masking |
| [Directional sky and apron](Comparisons/03-Sky.png) | Single rig, followed by the same camera with directional diffuse return |
| [12 camera moves](../F5E-Director-v9/F5E-49-Inlets-v9.mp4) | At each of 1.5, 3 and 5 m, port and starboard with sky plus apron return, then the same pair with broad fill |

## Coatings

| Aircraft 49 at Alconbury, study 08 | UE 5.9 exterior |
| --- | --- |
| ![USAF reference 08](../../../../../../reference_docs/visual_refs/packs/f5e_f2_exterior_stores/views/08_photo_usaf_527tftas_alconbury_f5e_pd.jpg) | ![Registered starboard flight line](Comparisons/ramp_flightline.png) |

Review the pale base, colour breaks and identity. The ramp orientation, illumination, hood position and surrounding personnel differ.

[Play the synchronized comparison](F5E-49-Registered-v9.mp4). Each pair has the same camera trajectory, pose, lens and light. The upper row presents both complete images at a common scale. The lower row repeats the same native pixel window from each source. Labels show the two original film clocks. No graded comparison, interpolated motion or added exposure correction.

| Subject | Comparison film | v8 surface film | v9 walkaround |
| --- | ---: | ---: | ---: |
| Wing root | 0–5 s | 15.50–20.50 s | 22–27 s |
| Flaps | 5–10 s | 20.50–25.50 s | 27–32 s |
| Fin | 10–14 s | 28.50–32.50 s | 35–39 s |
| Aft service panels | 14–17 s | 25.50–28.50 s | 32–35 s |
| Headbox | 17–21 s | 5–9 s | 15–19 s |

[5 and 8 m](Comparisons/04-Paint.png) · [Moving seams](Comparisons/05-Wing.png) · [Fin and aft skin](Comparisons/06-Aft.png) · [Frame matching](Technical/surface9-decode.json)

## Flight station and moving equipment

| Observation | Matched images and timing |
| --- | --- |
| Flight station | [Open](Comparisons/07-Open.png) · [Hood travel](Comparisons/08-Lift.png) · [Seat and shelf](Comparisons/09-Seat.png) · [Forward sill](Comparisons/10-Sill.png) |
| Lighting | [Day and dusk](Comparisons/11-Lens.png) · [Landing to taxi](Comparisons/12-Taxi.png) · [Projection test](Technical/photometry.json) |
| Port incidence vane | [Fixed 1.5 m](Comparisons/13-Vane.png) · source 21.70–26.25 s |
| Regression | [Whole aircraft](Comparisons/14-Regression.png) · [Port angles](Comparisons/15-Angles.png) · [Ground handling](../F5E-Director-v9/Taxi.png) |

[Movement film](../F5E-Director-v9/F5E-49-Movement-v9.mp4) · [Film and source clocks](../F5E-Director-v9/CHAPTERS.md) · [Timed replay summary](Technical/clocks.json)

The projection control leaves both lens emission and the glTF pose intact. The camera is fixed for each pair. Full-resolution examples at 40.52 s include [left on](../F5E-Director-v9/UE/beam_L_04_on.png) and [off](../F5E-Director-v9/UE/beam_L_04_off.png), [right on](../F5E-Director-v9/UE/beam_R_04_on.png) and [off](../F5E-Director-v9/UE/beam_R_04_off.png), [pavement on](../F5E-Director-v9/UE/beam_floor_04_on.png) and [off](../F5E-Director-v9/UE/beam_floor_04_off.png).

## Inspection records

[Original cameras](Technical/original.json) · [Candidate cameras](Technical/candidate.json) · [Pair keys](Technical/matched.json) · [Run identity](Technical/ue-jobs.json) · [GLB changes](Technical/identity.json) · [Interface geometry](Technical/seams.json) · [Sweeps](Technical/fit.json) · [Joint materials](Technical/joints.json) · [UE readback](Technical/ue-1.json) · [Turn readback](Technical/ue-2.json) · [Render buffer match](Technical/corners.json)

Camera keys beginning with `mirror_` look through nearby structure. The two obstructed frames remain in the production diagnostics. Use `mount_L`, `mount_R`, `bow_close` and the low inner pair to judge the fittings.
