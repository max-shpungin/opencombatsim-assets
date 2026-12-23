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
