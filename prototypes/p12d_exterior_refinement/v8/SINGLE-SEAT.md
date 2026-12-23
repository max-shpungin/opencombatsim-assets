# F-5E single-seat cockpit · Reference from aircraft 49

**The front cockpit already exists in modules.** V8 adds a fitted reference for what the pilot can see behind the seat, including the stepped aft pressure wall, shelf, attachment points, cables, aft canopy shoes and moving links. The front of the F‑5F shares hardware with the E. The second cockpit and the structure between its stations do not belong in the E.

[Seat and aft wall](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Single-seat/Aft-bay.png) · [Looking back](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Single-seat/Shoulders.png) · [Canopy travel](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Single-seat/Lift.png) · [All cameras and node data](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Single-seat/study.json)

These are UE 5.9 editor studies of the [aircraft-only exterior](_renders/acceptance-c96d1d1a2c-glazing/F-5E-1986-Aircraft-Only-Master-v8.glb). The seat and its four child controls are hidden in the labelled cutaways. They remain in the GLB. The study uses diffuse inspection lighting. Pilot-eye views here are diagnostic angles into an exterior model. A dedicated cockpit still needs its own close-range work and seated review.

With the seat installed the headbox fills most of the central rearward view. Moving the eye 124 mm toward either rail and 62 mm up reveals the side link, its lower attachment, the inner rim and the routes into the shelf. Those are the first areas to finish for a dedicated interior. Hiding the seat exposes a broad plain face below the shelf. The close cockpit would need a resolved junction there with the seat rails and tub liner. The trial offsets describe these pictures only. They do not set the allowed head travel.

## Where to start

| Assembly | Existing project work | Useful transfer from v8 |
| --- | --- | --- |
| Front instrument panel, sight and radar hood | P-08 and the audited shared front station | Use [the comparison](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Controls/Station.png) to retain the same installed depth. Keep the detailed instruments and live controls in their own source. The `StationView_*` meshes are passive exterior substitutes. |
| Side consoles, centre pedestal, stick and pedals | P-09, P-10a and P-10b | Match the tops of the console shoulders, coaming and stick boot. Check the E-3 pedestal against Figure 1-29. |
| Tub and glazing | P-10a single-station shell and clamshell | Compare `PressureBay`, `Glazing`, `SillSeal_L/R` and `Canopy`. The rolled skirt belongs to the moving hood. Both lower rubbers stay fixed. See the [closure sweep](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Technical/fit.json). |
| Seat, rails and headbox | P-10c front ejection seat | `EjectionSeat_Front` is installed at the pilot socket. Retain the existing seat and control hierarchy. Verify shoulder harness placement, adjustment clearance and views past the headbox in the seated model. |
| Pressure wall and shelf | [V8 aft assembly](station.py) in `aft(objects)` | `AftDeck` contains the dished closure, formed shelf lip, cross shaft, lower supports, connectors, trays and looms. The sloping backing comes from the actual exterior fuselage. Use that shape as a fit reference when closing the cockpit tub. |
| Lift and retention | [Link geometry](hood_links.py) and [motion solver](fit.py) | Reuse the attachment coordinates and swept envelopes. The upper shoes are part of `Canopy`. The links and stays are separate parts. The [animated GLB](_renders/acceptance-c96d1d1a2c-glazing/F-5E-1986-Aircraft-Only-All-Motion-v8.glb) covers opening and seating from 0 to 5 s. |

The [aft views through the hood](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/After/aft_L_shut.png) and [the open quarter](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/After/cap_R_open.png) show the exterior presentation. For the panel, use the [side-by-side port views](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Controls/Panel.png).

## What already existed behind the seat

The original single-seat P-10a generator, `tools/blender/f5e_cockpit/tub_canopy_pedals.py`, closes the tub with a flat pressure diaphragm. It also makes a separate upper panel that travels with the rear arch of `Clamshell_Front`. The current source records those two constructions near lines 1037 and 1555. V8 supplies the stepped structure behind the headbox, fixed shelf and moving support hardware for comparison. Avoid stacking the two treatments. Decide which faces belong to the fixed fuselage and which move with the hood, and inspect the joints with the seat installed.

[The five original files and fitted motion samples](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Single-seat/modules.json) give a direct starting point. The project’s existing exports have **208 distinct control IDs** across P-08 (41), P-09 (145), P-10a (7), P-10b (9) and P-10c (6). The P-11a audit traces these into 267 front control IDs in the tandem build. The difference requires an applicability check for the E. Use the shared corrections from P-11c when available.

## Installation coordinates

Positions below use the P-12d aircraft frame, in metres **right, forward, up**. A glTF vector `(x, y, z)` maps to `(x, −z, y)` in this frame. To express an installed point in pilot-eye coordinates, subtract the design eye after applying ancestor transforms. The [node list](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Single-seat/study.json) records local coordinates and the parent of each part.

| Landmark | Right | Forward | Up |
| --- | ---: | ---: | ---: |
| `DesignEye_0` | 0 | 1.6905 | 2.178 |
| `PilotSocket_0` and nominal seat origin | 0 | 1.6505 | 1.418 |
| Hood object origin, shut | 0 | 1.3905 | 1.960 |
| Virtual rotation centre | 0 | 0.8405 | 2.033 |
| Fixed link pivots | ±0.229 | 1.144 | 2.041 |
| Moving link pivots, shut | ±0.229 | 1.286 | 2.346 |

With `Shell_Front` placed at the design eye, its `front_canopy_clamshell` control origin coincides with the exterior’s shut origin to within a micrometre in the two files. Both describe 38° of opening. At 2.6 seconds the exterior origin has travelled **71.65 mm aft and 400.09 mm up**. A straight spin about the hood object origin would move the rear attachment points incorrectly. Follow the 46 mm initial lift and 38° arc about the virtual centre in `Assembly.canopy`. The two-link solve uses 302 and 310 mm centres. `Deck_Link_L/R` rotate at their fixed bases. `Hood_Link_L/R` follow the shoes. Keep `Stay_L/R` and `Piston_L/R` concentric. In the exterior sweep the minimum overlap was 49.64 mm. Recheck these paths if the cockpit liner, rail thickness or headbox changes.

## Evidence and limits

- The local study library under `reference_docs/visual_refs/airframes/f5e_tiger_ii/cockpit_front_e3/` includes Payerne 6147, 6148 and 6150 plus the lamp-check view. Use 6150 for the paired dog-leg silhouette. The Swiss fit does not establish every US 1986 cable or box. The obscured wall section, box dimensions, loom routes and brackets are artistic interpretations. Use the underlying single-seat evidence to resolve what becomes visible at eye distance.
- The [source notes](SOURCES.md) and [geometry tests](_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification/Technical/fit.json) cover the exterior. They cannot establish cockpit visibility at all head offsets, night behaviour, control operation, or headset comfort. Check for daylight around the tub, underside of the shelf, hose and cable connections, inner seal section and rearward sight lines during a dedicated cockpit pass.
- The project reuse map is in `prototypes/p11a_cockpit_audit/README.md` and `cockpit_audit.json`. Keep the corrected shared front controls. Exclude the instructor station, tandem canopy hardware and crew-transfer logic. The complete E-specific interior fit and its independent UE inspection belong to P-11s. This note records P-12d evidence only.
