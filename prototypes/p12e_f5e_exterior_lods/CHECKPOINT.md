# P-12e · LOD0 approved · Track B paused

**Max approved the 1986 IHQ F-5E exterior LOD0 `bcccc792e9e4` on 26 December 2026 UTC. Stop here.** Max explicitly directed that no further Track B work begin. Pass 3, LOD1–3, transitions, completion, integration and adoption remain on hold.

The [approval record](approved-lod0/APPROVAL.json) identifies the exact [runtime GLB](approved-lod0/f5e_exterior_lod0.glb) and [20 external KTX2 maps](approved-lod0/maps/). Keep this read-only set together. The older GLB and maps at the task root belong to `65940f9f5030` and must stay separate.

| Approved identity or evidence | SHA-256 |
| --- | --- |
| LOD0 runtime GLB | `bcccc792e9e4beb71995d1f67865e1993bc6da77beae174bf28d2688feb85343` |
| [Standalone inspection GLB](_renders/exports/F-5E-1986-IHQ-LOD0-bcccc792e9e4-Inspection.glb), verified against Max’s BMS copy | `e4a7e8e2680981f6f9bd6db67d970247a36d936d7c5672e07a649ea06270da32` |
| [Frozen source and review snapshot](_renders/l0r7/panels60/verified/snapshot.json) · 813 entries | `201dfc5d3d0eb9bdaec314456e921d215bfeffbf42e8e96b2725f3fc711d2a11` |
| Approval record | `91a31f6414039247dbd2e5e0cbebd3c1851e8a6aecb954206c16036b875accd4` |

The [review files](_renders/l0r7/panels60/NEXT.md) and [reproduction notes](_renders/l0r7/panels60/verified/CHECKPOINT.md) are preserved as presented. This decision supersedes their pending status and all earlier instructions below. It applies to LOD0 only. P-12e remains incomplete.

---

## Historical review hold for `65940f9f5030` (superseded)

**Stop here.** The replacement candidate is complete for personal inspection only. Max has not approved this LOD0. No lower levels, transitions, receipt, pin, branch integration or adoption. Preserve these bytes. Only an explicit request from Max for a correction authorizes a revised LOD0, which needs a separate snapshot and review. Approval must identify this exact GLB and twenty maps before the reserved pass may begin.

## Current configuration and files

- 1986 IHQ F-5E Tiger II, single seat. Short probe, rounded shark-nose plan and fine chine, enlarged LEX, revised inlet lips and paired warning receiver covers. Technical stencils on tactical gray. Max superseded the old USAF 527th and 49 finish for this cycle. The F-5F photographs and dimensions stay with P-13. [Sources and scope](SOURCES.md) · [Track A](TRACK_A.md).
- [Runtime LOD0](f5e_exterior_lod0.glb) · `65940f9f5030dfb1a8b8b3c326d4dbd4b39e007a787e2d6757722c8d6fc8b2d2`. Keep [all 20 external maps](maps/) with it. [Production review](production_review.json) binds the manifest, GLBs, map checksums, six original evidence images and the review decision. [Reproduction](REPRODUCE.md) identifies the remaining local studies and how to repeat them.
- [Animated inspection GLB](_renders/l0r2/review-65940f9f5030-43f2772f36/F-5E-1986-IHQ-LOD0-Inspection.glb) · `43f2772f3666fd664562dbe263dbc174a4886463c3d5c1fad0f90541ec3a90ad`. It embeds PNGs decoded from the compressed top mips. It contains exterior inspection, ground turn and parked reset tracks. [Snapshot register](_renders/l0r2/review-65940f9f5030-43f2772f36/snapshot.json) · `5aed5a247069f03748c03234cc644be4c561375bc2c647085b01a29d5a26dd5b`. These ignored files are preserved locally.
- [Representative frame](evidence/ue5.png) · [Receiver](evidence/cheek_quarter_L15.png) · [Inlet](evidence/j3052_intake.png) · [Raw port](evidence/cell_intake_L_off.png) · [Raw starboard](evidence/cell_intake_R_off.png) · [Seven gauges](evidence/loads_gear.png). The [original inspection](V10_INSPECTION.md) lists Max’s 33 images. The [review plan](LOD0_REVIEW.md) remains historical context.

## Passes and outstanding checks

The rejected attempt remains closed. The directed restart used pass 1 for the protected baseline and defect studies and pass 2 for finishing, retest and capture. Pass 3 remains reserved. Local modeling iterations and retests belong to the finishing pass. The review exports reproduce from v10 without the earlier rejected reduction.

1. **Await Max.** The nose received local positive feedback. That does not approve the complete candidate. Copy Max’s eventual decision against exact file identities. Retain the prior review if a change is requested.
2. **B02 is open.** Direct UE 5.9 imports the runtime scene with 54 slots but binds zero of its 20 external KTX2 maps. The independent inventory counts 251 mip levels and 324,709,568 BC bytes. The SDK currently estimates zero bytes. The visual comparison uses the decoded control. Native loading, mip and memory handling, live motion, lamp states and component versus bone resolution need Track A work before integration.
3. **Do not infer broader coverage.** The seven mounted test objects are clearance envelopes. Live store combinations, flight, packaged performance, headset appearance, cross-LOD handoffs and the locked packet are outside this review. The current production decision is deliberately pending.

---

## Historical handoff before the directed restart

The original text below preserves the rejected attempt and v10 source record. Its numbered finish, old pass status and next-session instructions are superseded by the review hold above.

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

**Choose Persistent** to resume P-12e for LOD0 only. Verify the approved master first and use the [gun deflector surround](V10_INSPECTION.md#fixed-panel-seam-quality) to judge fixed seams before applying the technique across the aircraft.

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
