# P-12e · F-5E exterior LOD production

**Resume P-12e · Persistent, High.** The master is approved. One production pass remains for three reductions and their shared motion, appearance and transition checks.

## Starter prompt

> Astra, resume P-12e on `proto/p-12e` in the existing `ocs-assets` checkout. Read `prototypes/p12e_f5e_exterior_lods/LOD_PRODUCTION.md` first. Begin pass 3 and build LOD1, LOD2 and LOD3 from my approved 1986 IHQ F-5E LOD0 `bcccc792e9e4`. Keep that GLB and all 20 maps byte-identical. Verify the controls, loaded and unloaded fit, and all three transitions in motion in UE 5.9. Show me matched views, budgets and any remaining issues. Stop after P-12e.

## Start safely

Use `C:\Users\Max\Projects\ocs-assets`. The existing branch contains the [approval](approved-lod0/APPROVAL.json) at `b2b672a728ce216ad6eb19f6eefb3e4e45b6eff5`. Max’s instruction to start LOD production supersedes the pause recorded at approval. Keep that record, the approved assets and the frozen reviews intact. P-12e remains incomplete. Do not claim another slice.

```powershell
git status -sb
python -B tools/proto/start_next_task.py --dry-run --no-fetch --json --id P-12e
$p = 'prototypes/p12e_f5e_exterior_lods'
python -B "$p/lods/approved.py" --stage
if ($LASTEXITCODE) { throw 'Inspect the reported LOD0 mismatch before using these files' }
python -B tools/proto/ue5_env.py
```

- Use [approved-lod0](approved-lod0/) as the sole aircraft input. SHA-256 `bcccc792e9e4beb71995d1f67865e1993bc6da77beae174bf28d2688feb85343`. The helper verifies the signed-off record, GLB and every map. It seeds [the working folder](_renders/pass3/runtime/) only when absent. Existing files are checked without replacement. Author reproducible code in `lods/`. Keep working outputs under `_renders/pass3/`.
- **Avoid the old root export.** The root GLB at handoff starts with `65940f9f5030`, and 16 of its 20 maps differ. Its `lod0/produce.py`, manifest, evidence, `production_review.json` and [old reproduction notes](REPRODUCE.md) describe that earlier aircraft. The [recovery index](_renders/pass3/prior-65940f9f5030/index.json) records 86 original paths with verified copies. Preserve any subsequent edits separately. The rejected December 23 reductions are diagnostic history only.
- Read [AGENTS](../../AGENTS.md), [art direction](../../ART_DIRECTION.md), [contracts](../../ASSET_CONTRACTS.md), [decisions](../../DECISIONS.md), [F-5 plan](../../F5_PLAN.md), [P-12e in the queue](../../queue.toml), [P-12d receipt](../p12d_exterior_refinement/RECEIPT.json), [source register](SOURCES.md) and the [assigned pack](../../reference_docs/visual_refs/packs/f5e_f2_exterior_stores/). Read B02, B04, P-12-audit-01/02, P-12d-01 and P-12e-01 in `../ocs-local/docs/TRACK_B_REPLIES.md`. P-12e-01 is **accepted** there. Use neutral gray with functional markings and document the separate 2K decal regions. Track A owns per-instance binding.

## Production priorities

| Level | Triangle cap | Primitive cap | At handoff |
| --- | ---: | ---: | --- |
| LOD0 | 150,000 | 55 | 149,982 triangles, 54 primitives, 10 materials. SDK headroom warning only. |
| LOD1 | 45,000 | 32 | To build |
| LOD2 | 15,000 | 16 | To build |
| LOD3 | 4,000 | 8 | To build |

Use the sibling SDK’s `hero_airframe` limits. Each GLB has a 20 MiB ceiling, 10 materials, 20 textures and a 4096 px maximum dimension. Share the approved maps. Keep opaque surfaces single-sided. Confirm the mandatory copyright on every GLB.

1. **Plan the draws first.** LOD0 has ten materials and LOD3 permits eight primitives. Test the distant grouping strategy early. The [part costs](_renders/pass3/parts.csv) and [triangle ranges](_renders/pass3/ranges.csv) come directly from LOD0. Each primitive’s `extras.rigidRanges` lists source node index, original finish index, triangle count and controlling node index, in draw order. Its material index is separate. Across 1,122 ranges, 366 parts account for all 149,982 triangles. Retain the moving parts behind the grouped draws. Check UV boundaries, skin joints, tire morphs and pivots after reduction.
2. **Preserve the approved read at each transition.** Prioritize the nose and canopy, inlet depth and rake, clear splitter slot, waist and LEX, straight underside seams, wing and stabilator sweep, tip rails, paired aft receivers, nozzles, gear and door gaps. Keep port and starboard lights distinct in the actual export. The rejected attempt masked an incorrect lens binding with scripted colors. Compare [full views](_renders/l0r7/panels60/gallery/aircraft.png) and [underside joins](_renders/l0r7/panels60/gallery/seams.png) against the approved right-hand views.
3. **Check the interfaces in every GLB.** Compare the 14 [P-06](../p06_exterior_lod_terrain_patch/) part tags plus both gun deflectors against the 16 approved `ocs_part` tags. Check real geometry motion, including bone-driven parts, `PilotSocket_0`, `DesignEye_0` and the seven numbered station transforms. Test through travel and reset, loaded and unloaded, including auxiliary doors, six gear doors, 94° nose stow, 107° mains, two independent stabilators (−17° to +5° with fixed parent), ailerons, speedbrakes and both nozzle groups. Identify clearance gauges separately from actual stores.
4. **Judge all three handoffs in UE 5.9.** Run the installed lineup and 5 m orbit, plus 50 m, 300 m and 2 km. Record FOV, resolution, projected size, lighting and pose. Cross each actual screen threshold in motion in both directions. Compare matched frames for silhouette, shading, decal shifts and control jumps. Keep native imports separate from labeled decoded-map controls. B02 remains open for native KTX2 loading and accounting. Verify map digests, mip chains and shared bytes independently of the SDK’s zero estimate.

The [frozen review](_renders/l0r7/panels60/verified/CHECKPOINT.md) documents the local source replay. Its [runtime checks](_renders/l0r7/panels60/verified/lod0/temp/export-check.json), [motion checks](_renders/l0r7/panels60/verified/lod0/temp/motion-check.json) and [editor rig](_renders/l0r7/panels60/verified/lod0/editor60.py) provide baselines. The standalone inspection GLB has embedded PNGs and three demonstration clips. Use it only to compare poses. Point any adapted capture scripts at fresh paths because the old scripts hard-code review folders.

## Final checks

Use one root manifest with approved LOD0 primary, distinct `[[lods]]` entries for 1–3, four strictly decreasing positive `lod_screen_sizes` and strictly decreasing triangle counts. Protect prior files before installing the verified set. The final `production_review.json` must hash every non-ignored KTX2 path, including the approved archive and installed maps. Preserve the lock and count shared textures once in reported memory.

**Check packet size early.** The locked builder embeds all four GLBs and the UE PNG as base64. LOD0 alone takes 15,748,600 of 20,971,520 bytes, leaving less than 3,917,190 raw bytes for the other GLBs and PNG combined after accounting for the HTML and metadata. Measure the real packet. Keep the builder and gates unchanged. Route an unresolved size or format issue through B02.

```powershell
python -B "$p/lods/approved.py" --check "$p"
if ($LASTEXITCODE) { throw 'Installed LOD0 or maps differ from approval' }
..\ocs-local\target\release\ocs-runner.exe check-asset --manifest "$p/asset_manifest.toml" --json
if ($LASTEXITCODE) { throw 'SDK validation failed' }
python -B tools/asset_review/build_review_packet.py --manifest "$p/asset_manifest.toml" --require-ue5 --ue5-shot "$p/evidence/ue5.png" --out "$p/review_packet.html"
```

Freeze the integrated candidate. Obtain fresh independent visual and separate hero integration reviews, reconcile findings and retest affected views. Before local completion inspect `git status -sb` and the full untracked file list. The finisher stages all changes, so keep superseded generators and unrelated work out of the delivery while preserving originals. Run `finish_task.py` with `--dry-run` first, following [AGENTS](../../AGENTS.md). Only finish on a genuine pass. Otherwise update [CHECKPOINT.md](CHECKPOINT.md) with the outstanding evidence. Present the results to Max and stop at P-12e. No push, merge, pin changes, Track A adoption or P-13.
