# P-12e | Max’s configuration decision and LOD0 review hold

## 1986 single-seat IHQ F-5E Tiger II, shark nose

**Max superseded the Aircraft 49 default for this cycle.** Use the flattened, chined radome with a round plan tip, fine rim and enlarged LEX. Use neutral tactical gray with functional markings alone. The review aircraft has no USAF lettering, 01549 serial, 49 display number or stars-and-bars. The serial was also stripped from the emergency placard. The stencil sheet is separate from the common paint. No livery pack or live identity binding was built.

**Length** is **14.453 m (47 ft 5 in)** at three decimals. The dimension is exactly 569 in or 14.4526 m. T.O. 1F-5E-1, 1984 PDF p. 13, gives 48 ft 2 in or 14.6812 m for the longer fit. Max’s prescribed change is **−9 in (−228.6 mm)** at the pitot only. The old tip reference is station 0. The new tip is at 0.228600 m and the nominal nozzle exit remains at 14.681200 m. The GLB measures 14.452600 m. No datum behind the radome apex was moved to achieve length. The old sampled petal edge was short of its authored exit plane by 0.405 mm. LOD0 samples that existing curve at the center of the edge. The airframe has not been rescaled.

The current selection is a generic period receiver-equipped aircraft. A matched pair of teardrop forward covers, aft fairings and fin slots is shown. This is an exterior installation choice. Receiver applicability varied. The drawing does not prove one electronics fit for every IHQ airframe. See [the source register](SOURCES.md). OCS-F5-003 governs the B29/W44 family interpretation. The fitted outline is a visual reconstruction from the drawings and photographs.

**P-13 reference only.** The two-seat F-5F with shark nose is **50 ft 11 in / 15.519 m** at three decimals (15.5194 m). Keep the two-seat references and their station layout separate. No F-5F delivery here.

## Track A follow-up

- Reconcile the nominal dimensions and configuration in `SPEC_SHEET.toml` and `DECISIONS.md` separately on main. Neither is edited in this task. Preserve the existing aircraft origin, flight-model stations and mounting frames. The RFU origin of the design eye is (0, 1.690500, 2.178000) m. The pilot socket is (0, 1.650500, 1.418000) m.
- Under B02, account for 20 external maps and 251 mip levels. The full BC7/BC5 block payload is 324,709,568 bytes. KTX2 containers total 324,719,632 bytes. The current SDK returned zero for external texture dimensions and memory. Use the independent inventory alongside the SDK. This is a single LOD0 result. No change to any budget, gate or lock is implied.
- The direct UE 5.9 Interchange probe of `65940f9f5030` built the scene and all 54 slots but returned **zero bound textures**. The comparison control loaded 20 decoded top mips with the identical geometry, skin and material assignments. Ordinary captures apply only the existing inspection glass and mirror controls. The raw run removes those. The separate powered demonstration uses the candidate’s actual lens samples and a temporary illumination setup. Live lamp, motion, morph, station and material resolution still require Track A integration. Native compressed binding, mip choice, shared accounting and packaged loading remain open for B02 / P-16.
- The GLB keeps all 16 `ocs_part` interfaces, including the 14 prior P-06 parts and two gas deflectors. Only nine appeared as UE component metadata. Three landing-gear and four flap names resolve as bones. Verify the production resolver against both forms before adoption. All 382 v10 node transforms and original extras survived the reduction.
- The long-term question of per-aircraft identity below remains a separate runtime design matter. No matching P-12e-01 reply was present in the local Track B replies at inspection. The old 527th default below no longer applies to this review.

## Stop for personal review

Current runtime SHA-256 is `65940f9f5030dfb1a8b8b3c326d4dbd4b39e007a787e2d6757722c8d6fc8b2d2`. The [review record](production_review.json) binds the external maps. Await Max’s explicit decision against those exact files. No lower levels, transition tests, adoption, completion receipt or governance changes are authorized by this handoff.

---

## Earlier request retained as history

# P-12e-01 · OPEN · Gemini · Individual aircraft markings

**Decision requested before the P-12e decal layout is frozen.** Can Track B preserve replaceable markings through ordinary glTF decal geometry and documented regions of the 2K artwork, with Aircraft 49 as the default? Please flag any binding or layout requirement that would force a different export. Track A owns the runtime interface and its implementation schedule.

## Why this matters

Max wants aircraft of the same type to carry different identities without duplicating the aircraft mesh or the shared 4K skin. In [accepted v10](../p12d_exterior_refinement/v10-director-review/DECISION.md) (`00cfd15685`), the `Markings` and `WingTransfers_L/R` meshes use artwork separate from the skin. The [art generator](../../tools/blender/f5e_exterior/paint.py) explicitly draws 49 and repeats 01549 on the tail and the emergency release placard. Changing just the large digits would leave conflicting identities.

In `ocs-local` at `01b6f05`, `data/catalogs/aircraft.toml` lists F-5E liveries and `crates/ocs-mrm/src/logistics.rs` generates a unique roster key in `tail_number`. That key includes base, type, year and sequence. It is unsuitable as literal painted text. The catalogue and roster alone do not demonstrate per-aircraft rendering in UE.

## Proposed split

- **Track B, P-12e.** Keep the 527th TFTAS Aircraft 49 finish for Max’s review. Separate the operator artwork and replaceable identity fields from the underlying weathered skin. Document where the fields appear on each side and at each LOD where visible. Keep wear in register without leaving the old number visible after a swap. Retain current budgets and the [F-5 milestone](../../F5_PLAN.md). No additional livery pack is requested.
- **Track A, later integration.** Map a persistent aircraft identity to an operator scheme, display number and serial. Keep leading zeros and use the same serial wherever repeated. Select markings per aircraft without modifying the shared material for its neighbors. Define the fallback for missing overrides and when the binding will be tested.
- **Joint verification when implemented.** Show two F-5Es together in UE 5.9 with different numbers and corresponding serials. Change one, check the other, then verify both through LOD changes and a reload. Confirm the shared mesh and skin stay shared. Record any extra draw and texture costs under B02.

Please reply under `P-12e-01` in `ocs-local/docs/TRACK_B_REPLIES.md` with the decision, interface version if applicable and target milestone. Until then P-12e can retain the existing decal contract. This question changes no budget, validator, pin or approval gate.
