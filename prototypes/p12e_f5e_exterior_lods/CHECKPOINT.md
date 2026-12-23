# P-12e · Rejected attempt and fresh-session handoff

**Max rejected all four P-12e levels on 23 December 2026. No LOD0 has approval.** The first attempt reached pass 3 of 3 and ends here, incomplete. Max directed a fresh start from the accepted P-12d v10. No replacement has been built and no completion receipt issued.

**Max closed the v10 feedback round on 23 December 2026. The next session is LOD0 only.** The [inspection record](V10_INSPECTION.md) includes all 33 v10 screenshots. Start from the verified v10 inputs below. No further input on v10 is pending.

**Stop at Max’s LOD0 review.** Present the [frozen candidate and comparisons](LOD0_REVIEW.md#approval-package). Once presented, make no further changes until Max responds. A request for corrections authorizes a revised LOD0 for review. Only Max’s explicit approval of the exact candidate permits work on LOD1, LOD2 or LOD3.

## Creative direction from Max

**Finish target** · A regularly flown, well-maintained aircraft. Include [visible service wear](V10_INSPECTION.md#visible-service-wear) on the skin, moving surfaces and relevant markings in the LOD0 approval candidate. Preserve the light paint and readable livery.

**Individual markings** · [P-12e-01](TRACK_A.md) is open with Gemini. Keep Aircraft 49 as the review default and its identifying artwork separate from the shared skin. Check for a matching reply in `../ocs-local/docs/TRACK_B_REPLIES.md` before freezing the decal layout. No new livery or runtime implementation is part of this restart.

Treat LOD0 as a finished AAA flight simulator exterior. Astra owns the creative review. Look for anything a player would notice in a slow walkaround, a close inspection or a moving highlight. Correct visible mesh defects, poor fits, broken seams, displaced relief and texture distortion even when inherited from the approved source. Inspect the entire aircraft. Use the [visual review checklist](LOD0_REVIEW.md) for verified inputs and comparison views.

**Screenshot correction.** Max identified the earlier close-ups as v8. Exclude that set from v10 findings. His new inspection began after the verified v10 export was supplied. Use only the [v10 observations and measurements](V10_INSPECTION.md) for that feedback. Keep rejected P-12e comparison evidence separate.

**v10 is the immutable authoring master. LOD0 is the highest-detail runtime model.** Work from a fresh copy or reproducible operations over the verified v10 inputs. Make source-level polish in the P-12e working area and carry it through to the export. No separate v11 approval stage is requested. Preserve the approved forms, character, markings and mechanical behavior. Keep historical research closed. Limit shape changes to resolving observable defects.

## Where to resume

**Recommended session** · Resume P-12e, LOD0 only · Persistent, High. Verify the approved master first and use the [gun deflector surround](V10_INSPECTION.md#fixed-panel-seam-quality) to judge fixed seams before applying the technique across the aircraft.

- Repository `C:\Users\Max\Projects\ocs-assets`, branch `proto/p-12e`, current base `165800f618111e8a14a3c3490caeec1df175d112`. The preserved source commit `d4cf2ac0c6041a140795b609bdd0b7edf2c0a042` is already an ancestor. Stay on the matching branch. Protect uncommitted and ignored work.
- Read [AGENTS](../../AGENTS.md), [art direction](../../ART_DIRECTION.md), [contracts](../../ASSET_CONTRACTS.md), [decisions](../../DECISIONS.md), [F-5 plan](../../F5_PLAN.md), [queue P-12e](../../queue.toml), prerequisite receipts, Track A replies B02/B04 and the assigned [pack](../../reference_docs/visual_refs/packs/f5e_f2_exterior_stores/). Review the [v10 decision](../p12d_exterior_refinement/v10-director-review/DECISION.md), [findings](../p12d_exterior_refinement/v10-director-review/FINDINGS.md) and [accepted views](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/START-HERE.md).
- Run `git status -sb` and the read-only queue check. Resume the existing P-12e claim. Use fresh output directories and capture IDs. Never select a master by recency, branch name alone or the historical P-12d receipt.
- Verify the input packet first. From the repository root run `python -B prototypes/p12d_exterior_refinement/v10/verify10.py`. The handoff check passed all 1,012 packet entries. Compare all three SHA-256 values below. Local recovery copies and the earlier 182-file source snapshot are in [preserve](_renders/preserve/). The snapshot matches its own raw digests. The checkout has line-ending differences only across those source files. All three original GLBs and their backups match byte for byte.

| Accepted input | SHA-256 |
|---|---|
| [Parked, geometry and materials](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/F-5E-1986-Whole-Aircraft-v10.glb) | `00cfd15685e334008ab4fd356838734c22dbd610ed4244f476bac9e1e843039a` |
| [Exterior motion](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/F-5E-1986-Exterior-Motion-v10.glb) | `0f614c114559a12071e96992191370f6ae8ee1b44159e458c1a6bb7df4742d34` |
| [Ground turn](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/F-5E-1986-Ground-Turn-v10.glb) | `7ca490f4ae602ea677dd72ce9316e84ca5f406d3ca37d3bae441d32b8e8fb50e` |

## Production sequence

Keep the three-pass limit for the directed restart. Record the prior rejection separately. This handoff starts no new pass.

1. **Protect the aircraft and resolve visible defects.** Audit unchanged v10 in UE 5.9. Establish matched player views, identify inherited issues, and make a component-by-component triangle allocation. Test the hardest close details early. Retain shared edges across finishes and model the negative spaces. Recover cost first where it cannot be seen. Keep the accepted silhouette, canopy transparency, cockpit depth, intakes, exhausts and gear.
2. **Finish and freeze LOD0.** Aim within 150,000 triangles, 55 primitives, 10 materials, 20 textures and 20 MiB for the production GLB. Deliver the 4K skin, 2K decals, BC7/BC5 KTX2 mip chains, `PilotSocket_0`, seven station frames and runtime interfaces. Verify the actual asset in UE. Obtain fresh independent visual and integration reviews. Hand Max the [approval package](LOD0_REVIEW.md#approval-package) and stop. Record his explicit decision against the GLB and texture hashes. Keep approval pending until then.
3. **Reserved until Max approves LOD0.** Only then produce and test the other three levels. Preserve the approved LOD0 and its material set. Re-present any changed LOD0 for approval. Apply the full queue contract, transition and distance tests, loaded and unloaded checks, SDK validation, locked packet, final reviews and local completion procedures. Stop after P-12e.

No Track A change was agreed. If an unavoidable tradeoff would materially harm the accepted experience, show the measured cost and matched UE alternatives to Max before proceeding. Keep the browser harness frozen. The locked packet remains a final portability check.

## Rejection record

The rejected candidate met numerical budgets. It lost visible construction detail and had an incorrect lens binding. Scripted inspection restored individual colors that were absent from the exported material. The resulting review missed failures that were visible in the actual batch. Outstanding findings are recorded in the checklist.

| Rejected level | Triangle count | SHA-256 prefix |
|---|---:|---|
| 0 | 149,996 | `47a8e6a8d63e` |
| 1 | 42,632 | `5b8dbbfbb080` |
| 2 | 12,794 | `1c93b12c3a0e` |
| 3 | 3,977 | `fca8e3508f77` |

The [rejection index](_renders/rejected-2026-12-23/rejected.json) identifies all 63 files moved intact to the [local archive](_renders/rejected-2026-12-23/attempt/). The previously shared animated GLB `310030fdfce8`, old `_renders/Delivery`, controls, staged maps and capture pointers also belong to the rejected attempt. Some archived scripts contain unfinished edits made after that export. Keep these as diagnostic history only. No meshes, atlases, review conclusions or evidence carry forward as accepted. Recheck any useful measurement code independently. No changes to main, governance, pins or the P-12d source are needed.
