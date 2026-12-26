# P-12e · Track A handoff

**Max approved the [four-level F-5E exterior](APPROVAL.json) on 26 December 2026 UTC.** P-12e-01 is accepted. Track A owns `exterior_markings` v1 and live part resolution in W3-18a and W5-1. See the replies in `../ocs-local/docs/TRACK_B_REPLIES.md`. The adoption decision and `assets.lock` remain with Gemini.

## P-12e-02 · IMPLEMENTED · Track B specification check for joint-driven parts

**Scope.** P-12e, pass 3 of 3. Gemini’s P-12e-01 reply identifies three gear and four flap parts as bone-driven on LOD0. The change below concerns the assets repository’s inspection of moving parts. Track A retains responsibility for live part resolution.

**Original finding.** The SDK passed. The [checker in the approval snapshot](../../tools/proto/finish_task.py) exited 4 on approved LOD0 `bcccc792e9e4`. It followed only a node’s mesh and children. The [specification](../../tools/proto/ref_specs/f5e_f2_exterior_stores/SPEC_SHEET.toml) requires `LeadingEdgeFlap_L`, `LeadingEdgeFlap_R`, `TrailingEdgeFlap_L` and `TrailingEdgeFlap_R`. Each is a leaf joint in skin 0, driving mesh 1 on `Batch_joint`. These were the only four errors. All node and slot indices below are zero-based.

| Joint pair | Nodes | Joint slots | Triangles per side, LOD0 / 1 / 2 / 3 | UE stop | Furthest vertex |
| --- | --- | --- | --- | ---: | ---: |
| Leading edge | 268, 269 | 158, 159 | 740 / 302 / 116 / 28 | −24° | 149.24 mm |
| Trailing edge | 366, 367 | 232, 233 | 696 / 286 / 112 / 26 | +20° | 216.80 mm |

[Raw index and UE measurements](evidence/flaps.json) trace positive weights through the actual referenced vertices without using range labels. Every counted triangle has nonzero area and full joint weight on all three vertices. [Leading rest](evidence/le_L_0_rest.png) · [deflected](evidence/le_L_0_down.png) · [trailing rest](evidence/te_R_0_rest.png) · [deflected](evidence/te_R_0_down.png). See [the focused reproduction](REPRODUCE.md#flap-evidence) for reset and both sides at every level.

**Resolution on 26 December 2026 UTC.** Track B commit `f097e517e15d4bab28248b528a97084cfc51b6c2` on local `main` traces an active mesh’s skin to the actual indexed positions and weights. An articulated part can establish geometry through a joint that owns all three corners of a triangle with nonzero area. The original mesh and child checks remain available. Interactive controls and static details retain their existing checks. No part names, limits, aircraft files or review tools changed.

**Retest.** The primary passes its complete specification. Across the four files, reassigning each flap’s vertices in memory removed credit for that flap alone in all 16 trials. The independent integration retest also verified primitive order, extra bind rows, invalid matrices and the scope of the new rule. [Reproduction](REPRODUCE.md#repository-validation) records how to use the separately committed checker. Runtime adoption remains with Track A.

## 1986 single-seat IHQ F-5E Tiger II, shark nose

**Max superseded the Aircraft 49 default for this cycle.** Use the flattened, chined radome with a round plan tip, fine rim and enlarged LEX. Use neutral tactical gray with functional markings alone. The review aircraft has no USAF lettering, 01549 serial, 49 display number or stars-and-bars. The serial was also stripped from the emergency placard. The stencil sheet is separate from the common paint. No livery pack or live identity binding was built.

**Length** is **14.453 m (47 ft 5 in)** at three decimals. The dimension is exactly 569 in or 14.4526 m. T.O. 1F-5E-1, 1984 PDF p. 13, gives 48 ft 2 in or 14.6812 m for the longer fit. Max’s prescribed change is **−9 in (−228.6 mm)** at the pitot only. The old tip reference is station 0. The new tip is at 0.228600 m and the nominal nozzle exit remains at 14.681200 m. The GLB measures 14.452600 m. No datum behind the radome apex was moved to achieve length. The old sampled petal edge was short of its authored exit plane by 0.405 mm. LOD0 samples that existing curve at the center of the edge. The airframe has not been rescaled.

The current selection is a generic period receiver-equipped aircraft. A matched pair of teardrop forward covers, aft fairings and fin slots is shown. This is an exterior installation choice. Receiver applicability varied. The drawing does not prove one electronics fit for every IHQ airframe. See [the source register](SOURCES.md). OCS-F5-003 governs the B29/W44 family interpretation. The fitted outline is a visual reconstruction from the drawings and photographs.

## What the loader must resolve

There are 16 distinct `ocs_part` keys in **every** GLB. They comprise exactly the P-06 names plus the two gun gas deflectors. The packet reports 15 `ocs_control_id` values, a different set that includes the seven-station interface. Parse the node extras before Interchange or any flattening. Resolve named components **and** joint transforms for the current level. Use the same signed state for the incoming level before making it visible.

| Interface | LOD0 | LOD1–3 |
| --- | --- | --- |
| Rudder, both stabilators, both ailerons, both brakes, both gun deflectors | Nine tagged UE components | Nine named bones |
| Nose and main gear, both pairs of flaps | Seven named bones | Seven named bones |
| Tire deflection | Three independent `Airborne` morphs | Same targets |
| Fixed suspension points | Seven named pylon or rail meshes and their child markers | The zero-travel meshes share fixed draws. The seven child transforms remain present. |

Interchange component user data exposes 9 / 0 / 0 / 0 tags. All 384 source nodes resolve through the combined hierarchy. Seven stations can be positioned independently of render batching. Traverse by name and hierarchy, never by mesh ordinal or an assumed material slot index. One indexed rigid skin per aircraft has 240 / 252 / 252 / 252 joints. The trajectory test used rigid weights, 103 signed channels, three morph weights, real socket reads and a fixed `TailplanePivot`. Use one aperture fraction per engine for its 32 leaves. Keep the loaded brake limit at 30° and the clean stop at 45°.

### Placement in metres

Positions are right, forward, up relative to `F5E_1986`. Convert to the exercise basis as UE centimetres (forward, right, up) × 100. [Full precision, transforms and weights](evidence/inspection.json) are tied to the GLB hashes.

| Marker | Right | Forward | Up |
| --- | ---: | ---: | ---: |
| PilotSocket_0 | 0 | 1.650500 | 1.418000 |
| DesignEye_0 | 0 | 1.690500 | 2.178000 |
| Station_1 / 7 | −4.136 / +4.136 | −2.259500 | 1.330000 |
| Station_2 / 6 | −3.135 / +3.135 | −2.289043 | 0.875000 |
| Station_3 / 5 | −2.405 / +2.405 | −2.081869 | 0.825000 |
| Station_4 | 0 | −0.540000 | 0.575000 |

The amber P-12c gauges cover all seven stations. Test actual stores, release paths and live ISM attachment in the integrating application. Each tip adapter reaches 15 mm into its rail. LOD3 seats the adapter 2 mm inside the outline of the open wing skins. It represents a visual joint. Do not use the reduced model as a solid collision or engineering model.

## Shared skin and identity

`Markings` uses the separate `IHQ_Transfers` BLEND primitive and [F5E_Markings_Color.ktx2](maps/F5E_Markings_Color.ktx2), image 18. The eight patches retain these UV bounds through LOD3. Coordinates are pixel edges measured from the top left on a 2048 × 2048 page. Divide by 2048 for `TEXCOORD_0`.

| Functional patch | Port x | Starboard x | Both y |
| --- | ---: | ---: | ---: |
| Ejection seat warning | 60–964 | 1084–1988 | 40–832 |
| Pull panel | 289–735 | 1313–1759 | 871–1348 |
| Emergency canopy release | 110–914 | 1134–1938 | 1387–1713 |
| Rescue arrow | 48–976 | 1072–2000 | 1763–1981 |

These are occupied regions. The approved neutral fallback has no separate operator, tail number or serial geometry. The obsolete Aircraft 49 layout does not describe these bytes. Preserve these markings and the common weathered surfaces when adding the runtime identity layer. Track A will keep leading zeros, synchronize the serial on tail and placard, and verify two independently identified aircraft through switches and reload. Record the extra draws and texture cost before adoption.

## B02 and runtime limits

- The locked HTML packet `cb0d8f27c325` passes size and payload checks but fails to display the aircraft. Replaying its transform function against each embedded GLB reproduced a read of missing `travel[1]` on `LowerSideBrace_L`. The brace uses a two-link solver. This stops initialization before the first draw. The Blender and UE review set is identified in [APPROVAL.json](APPROVAL.json). The packet and builder remain unchanged.

- The stock 5.9 editor reported 80 unsupported KTX2 references across four native imports and bound zero maps. The SDK reports zero external texture dimensions and bytes. The decoded Interchange controls bind 20 / 20 / 20 / 8 textures, with sRGB colors, linear ORM and normal compression with green inversion for glTF +Y. UE regenerates its editor mips from the decoded top images.
- Read the actual KTX2 headers. The 20 shared files total 324,719,632 bytes including their headers. All 251 BC mip levels total 324,709,568 bytes. Charge shared content once by digest. This is the complete block payload. Streamed residency and packaged size require Track A measurement.
- The editor selected separate imports on a common parked sphere. Test the live selector, streaming, hysteresis, pose transfer, per-instance identity and native texture loader together in W3-18a / W5-1. No packaged, VR, flight-model or physical training acceptance follows from this run.
- Reconcile nominal variant dimensions and the historical configuration in the specification and decisions separately. No other repository or governance files changed here.
