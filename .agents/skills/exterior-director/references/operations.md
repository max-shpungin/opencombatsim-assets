# Supervisor commands

Invoke the `scripts/director.py` bundled beside `SKILL.md` with Python 3.12 (pass `--repo C:\Users\Max\Projects\ocs-assets` when invoking from outside `ocs-assets` or from an older sandbox worktree). Pass the actual task directory via `--task`. Use UTF-8 JSON on stdin or a file via `--data <file>`. Pillow is needed for the exterior comparison and standalone GLB checks.

```powershell
$d = '<skill_dir>/scripts/director.py'
$t = 'C:\Users\Max\Projects\ocs-assets-sandbox-mig21\prototypes\sandbox_mig21_exterior'
'{"slug":"mig21","preset":"mig21"}' | python -B $d propose --repo 'C:\Users\Max\Projects\ocs-assets' --task $t --data -
```

This exercises discovery, baseline hashing, real project identity and the proposed DAG in memory. No task, junction, state or worker is created. For existing state use `python -B $d status --task $t`. Inspect the returned `disk_revision`, `next`, policy, active lease and digests. A simulation's `revision` is prospective. To persist one authorized action append `--apply N` where N is the exact revision read from disk, or 0 only for new state. Re-read after changes. The script never dispatches agents or synthesizes human decisions.

## Propose or resume

- **propose** — On a directed launcher handoff with initialized state, supply `{"preset":"airframe","clips":["gear_cycle","control_surfaces"]}` adjusted to the aircraft. An empty clip list requests a textured static preview. Use `preset=mig21` only for the five-slice adopted MiG-21bis plan, beginning with `exterior-refinement`. The generic three stages are clay and kinematics, surfacing, then LODs and final QA. On other adoptions include a specific `scope` for the new first milestone.
- Missing sandbox state requires `slug`, a real existing task with a manifest, and the intended preset. Optional `variant` and `finish_mode` override launcher defaults. First inspect its read-only result. Confirm the variant, queue mapping, study pack, baseline commit and verified count. Never adopt a dirty or mismatched baseline without reconciling it with Max. Use the returned proposal only for the authorized workspace.
- On a newly claimed production branch also supply `queue_task_id`, `slug`, `variant`, `finish_mode`, and the discovered `study_pack` object if present. Check the actual claim and all prerequisites. Queue `max_passes` applies to the total, including revisions. Reserve remaining milestones when briefing the worker. Never use another task's directory.
- Before execution, proposals can include `policies` keyed by slice ID and then `worker_policy` or `reviewer_policy` with `model`, `reasoning_effort` and optional `recommended_profile`. When a chosen setting later becomes unavailable use **policy** with `slice_id`, `role`, `model` and `reasoning_effort`. Both reviewer roles share the reviewer policy. Surface the change and obtain a new plan decision before launching.
- **approve-plan** — Supply `plan_sha256` and `message` from the actual reply. Use the full hash of the plan shown to Max. No approval is needed just to simulate a proposal.

## Exterior refinement comparisons

When submitting `exterior-refinement`, give the first four `ue_captures` in this order.

1. Original exterior, angle A
2. Revised exterior, angle A
3. Original exterior, angle B
4. Revised exterior, angle B

Use four distinct UE PNGs. Match camera, lighting, pose and resolution within each pair. Choose one angle showing the fuselage and wing root and another exposing the sill, spine and fairings under grazing light. Append additional views after the pairs. Keep the original files intact. The director freezes the captures with the candidate and checks distinct files and paired resolutions. The reviewer judges framing and visible construction. A request to revise the exterior reopens affected cockpit, installation and final work while preserving an unchanged independent pilot.

## Exterior inspection before owner review

For each `airframe_pass` and `finalization`, use the current assets checkout's `EXTERIOR_PLAYBOOK.md` section **Exterior construction review**. Use `tools/proto/exterior_review.py` as the common area list for the tier, including the rotorcraft branch, plus variant-specific equipment. Brief the worker to run `tools/proto/inspect_exterior_geometry.py` before paint, investigate the flagged groups, check the rest of the model and supply the needed angles. Use `--repo` pointing to the current checkout when working from an older sandbox.

Before submitting a surfaced airframe or final exterior, follow **Close inspection before handoff** in EXTERIOR_PLAYBOOK.md. Generate the LOD0 contact report with headless Blender and the close-view register with the UE camera records. Include both sidecars, the model, native texture files and the complete current capture set in the freeze. Supply a manifest when submitting multiple GLBs. The director repeats the scan on the submitted model and validates the images before scheduling independent review. A failed submission leaves the worker lease open. Correct within the remaining authorized work or recover the stopped lease and account for passes spent. The initial clay milestone still requires the unpainted shape inspection.

Have the fresh independent reviewer assess the geometry without prior conclusions. For a passing visual `review`, include their area table as `coverage` in the command data. Each fitted area needs `status`, `reference`, `capture`, `crosscheck` and a separate `observation`. Cite task-relative paths in the frozen `ue_captures`. Use the two current angles, never a before shot. Keep the approved plan, pass count and cadence. Only `pass1-clay-silhouette` allows secondary `planned` rows with a `fix`. The combined first stage of a two-pass plan must already pass full construction. For an in-scope failure or inadequate evidence use `changes_requested` with the corrective action and retest angle. No passing table is needed for a rejection.

### MiG-21bis refinement

For the adopted MiG-21bis, the initial three passes are a shared ceiling. A blocked owner rejection in the off-queue sandbox can receive a single explicit scope amendment. Use propose-rebuild with slice_id, candidate_id, prior_plan_sha256, exact owner message, worker reasoning_effort and one to three internal stages. This preserves completed passes, consumes one remaining revision and invalidates plan approval. Require the owner's explicit new plan decision before dispatch. Queue limits never change.

In an approved rebuild, bind all prior candidate files and inputs on start. Use handoff with the running worker_id, slice_id, passes of 1, message and the stage files including model, sources and checkpoint to freeze each internal stage and move to a fresh worker. Use submit only on the integrated last stage. Never send internal stages for owner grading. State exactly which geometry, finish and functional behaviour the owner can judge, list exclusions and their reasons and identify the next approval scope.
 Only a candidate ready to close the exterior slice earns a passing review. Use an explicitly labeled progress report to discuss a work in progress. Never interpret a progress discussion as approval or as a request to consume the next pass.

| Milestone | Reviewer must establish | Can still be open |
| --- | --- | --- |
| 1. Shape and audit | Check scale, silhouette, cross-sections, all visible attachments and cutouts, including inherited parts. List every visible approximation with a view, impact and planned fix. | Identified local rebuilds and material work in an interim report. |
| 2. Construction | Verify shape, edge thickness, seating, openings, joints and credible attachment at normal viewing distance. Check the underside and opposite side. | Fine stencil lettering, final roughness and wear. No exposed placeholder hardware. |
| 3. Finish and retest | Recheck the installed exterior under neutral and grazing light. Resolve seams, material scale, markings, paint and wear. Compare each earlier finding with new evidence. | Cockpit and periscope in Slice 2, crew in 3–4, final motion and LOD transitions in 5. |

Before submission, inspect the whole parked LOD0 in UE at 3–8 m from both sides, above, below and at wheel height. Include usable views of the far side and underside. Add oblique detail views where a silhouette, shadow or cropped view hides an attachment. A simple real part may be correct. Require evidence of its profile, contact and material. Do not add fictional hardware to make a surface busier.

Give the independent reviewer the neutral area list, the references and frozen views. Ask what looks fabricated or incomplete and which second angle could disprove it. After the blind assessment, reconcile prior findings including Max's six Review 01 examples. Treat a hidden feature as unverified. Reject obvious stand-ins, floating parts, open edges and unsupported shapes. Keep HTML-only discrepancies separate, verify against UE and the export, and disclose them in the owner handoff.

The fleet requirements also apply here. Require the MiG-specific rows listed in the playbook for both refinement and finalization. A single overall tail view cannot establish fin cap fit, stabilator root seating and nozzle depth. Supply the actual angles needed to resolve each feature.

**Review 01 follow-up for the supervisor and worker.** Compare with the frozen Slice 1 evidence. In D, check the slab-like deflector and the shadow beneath 21. The solid rectangle behind the digits was confined to HTML. In B, inspect the stepped side probe and its base. In gear and belly, inspect the open-edged green ventral fin, blocky pylons, oval hinge covers and the repetitive ribs and straight lines in the main wheel bay. Add clear views of the mounts and bay walls. Also retest the panel crossing behind the aft fairing in C. Withhold these conclusions from the reviewer until after their independent assessment.

**Second set of Review 01 findings.** Retest the fin cap, rudder gap, upper housing and side fairing. Check the fin base and aft fairings from front and behind, including nozzle shroud overlaps. Revisit the nose probe saddle, collars, vanes, cone band and duct clearance. Inspect the belly housing footprint, its recessed opening, the speedbrake edges and relief details and the wing-root seam beside the auxiliary inlet. Check the exhaust interior axially and obliquely for unsupported spokes or rings and false depth. Inspect the stabilator root, tip thickness and fairing, and the lower tail housing junction. Compare against the exact study angles. Treat possible cracks as unverified until checked in the mesh or UE. Check the tail serial alpha separately from the geometry.

## Owner comparison PDF

Plan for comparisons before starting work. Record the same pose, camera, resolution and lighting on both sides. Use the prior reviewed version for revisions. For the first review of a new asset, capture the initial study alongside the finished pass and label it clearly. Never substitute study photographs or fabricated earlier views. If no honest comparison exists, disclose the missing baseline.

Include a `scope` page for each owner packet. For a rebuild the script requires it. Use a current frozen UE overview for `view`, one approval question for `decision`, a viewing instruction for `viewing`, up to three specific lines for `grade`, and a `defer` list of `subject` and `reason` pairs. Say explicitly whether to judge geometry, finish or both. Name the stage that covers each omitted item.

After independent review and a clean director status, use [comparison_pdf.py](../scripts/comparison_pdf.py) with Python 3.12, Pillow and ReportLab. It reads the current candidate and writes a separate owner deliverable without changing the frozen files or approvals. Put the comparison spec in scratch. Supply the full `candidate_id` from status, the slice ID, aircraft, component and a list of pairs in display order. Paths must be task-relative and present in the frozen `ue_captures`. Include `inspection` when the frozen frame register records camera, pose, lighting, distance and image digests. Otherwise verify the match visually. Optional `before_label` and `after_label` identify the versions. Each `focus` gives the normalized horizontal and vertical center from the top left plus the detail magnification.

```json
{
  "candidate_id": "<full reviewed candidate ID>",
  "slice_id": "exterior-refinement",
  "aircraft": "MiG-21bis",
  "component": "Exterior refinement",
  "inspection": "slice01_exterior/inspection.json",
  "pairs": [{
    "before": "slice01_exterior/evidence/A_before.png",
    "after": "slice01_exterior/evidence/A_after.png",
    "title": "Wing root and wheel fairing",
    "caption": "The raised oval now blends into the fuselage as a shallow wheel fairing.",
    "detail": "Upper edge of the wing root",
    "focus": [0.62, 0.51, 2.2]
  }]
}
```

```powershell
& $python -B "$skillDir/scripts/comparison_pdf.py" --repo $repo --task $task --data $specPath --out $pdfPath
```

Use a new PDF path named for the aircraft, slice, pass and subject. Keep the strongest views, one pair per page. Render the pages and check the framing, labels and captions before copying the PDF to the review folder. Verify the destination hash and link the PDF in the handoff.

## Execute

Use the exact `slice_id` for each action. File names are task-relative POSIX paths. Preserve existing pass counts. Never send full state, private reference pixels, model-building arguments or approval messages to reviewers.

1. **start** — Supply `role` matching `next` and the slice ID. For workers declare consumed `baseline` files from the adoption snapshot and `external` inputs, as path lists. Keep inputs and outputs distinct. Upstream slice digests are bound automatically. Persist the lease and use its worker ID for the fresh agent. In all handoffs report `actual_model` and `actual_reasoning_effort` only when observed, otherwise leave them null. If actual settings differ, stop, recover with the observed values and explain the mismatch.
2. **submit** — Supply `worker_id`, `slice_id`, additional `passes`, `files` (the complete candidate including GLB, maps and relevant source), `ue_captures` (list), and applicable `manifest` and `review_packet` paths. Check the actual work, evidence and candidate identity before submitting. For finalization require UE shots, manifest, locked packet and the single preview. The preview stays outside `files` and all shipping manifests. Use `preview` with `lod0` (a file in `files`) and `textures`, `components`, `animation_defs` path lists binding every source. Use the configured path and clip list from state. Verify by playback separately. Embedded images and clip names alone cannot establish correct motion.
3. **review** — After a separate **start** for each reviewer, supply that lease's `worker_id`, `slice_id`, the exact `candidate_id` presented, `verdict` (`passed` or `changes_requested`), concise evidence-based `message` and optional final `review_ref` path to the review record. A required integration verdict precedes owner review. Keep findings outside the frozen candidate bytes.
4. **approve** or **revise** — Supply `slice_id`, `candidate_id` and Max's exact `message`. The candidate ID hashes the full reviewed path-to-digest map. To reopen an approved slice use **revise** on that slice. Follow the returned order. Stop at an exhausted budget.
5. **sync** — If status reports `refresh_pending`, persist invalidations after confirming there is no active lease. This checks changed and missing files, dependencies and preview sources. Review the resulting stale reasons before dispatch. Never relabel changed bytes as approved.
6. **recover** — Only for a confirmed stopped or interrupted lease. Supply `slice_id`, `worker_id`, `message` describing the interruption, and for modeling the verified number of additional `passes` spent, including zero if none. Reconcile checkpoint and remaining budget before replacement. If the process is still active wait for its result. Never delete locks or reset counters to proceed.
