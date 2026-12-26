# Supervisor commands

Invoke the `scripts/director.py` bundled beside `SKILL.md` with Python 3.12 (pass `--repo C:\Users\Max\Projects\ocs-assets` when invoking from outside `ocs-assets` or from an older sandbox worktree). Pass the actual task directory via `--task`. Use UTF-8 JSON on stdin or a file via `--data <file>`. Pillow is needed for the standalone GLB check.

```powershell
$d = '<skill_dir>/scripts/director.py'
$t = 'C:\Users\Max\Projects\ocs-assets-sandbox-mig21\prototypes\sandbox_mig21_exterior'
'{"slug":"mig21","preset":"mig21"}' | python -B $d propose --repo 'C:\Users\Max\Projects\ocs-assets' --task $t --data -
```

This exercises discovery, baseline hashing, real project identity and the proposed DAG in memory. No task, junction, state or worker is created. For existing state use `python -B $d status --task $t`. Inspect the returned `disk_revision`, `next`, policy, active lease and digests. A simulation's `revision` is prospective. To persist one authorized action append `--apply N` where N is the exact revision read from disk, or 0 only for new state. Re-read after changes. The script never dispatches agents or synthesizes human decisions.

## Propose or resume

- **propose** — On a directed launcher handoff with initialized state, supply `{"preset":"airframe","clips":["gear_cycle","control_surfaces"]}` adjusted to the aircraft. An empty clip list requests a textured static preview. Use `preset=mig21` only for the four-slice adopted MiG-21bis plan. The generic three stages are clay and kinematics, surfacing, then LODs and final QA. On other adoptions include a specific `scope` for the new first milestone.
- Missing sandbox state requires `slug`, a real existing task with a manifest, and the intended preset. Optional `variant` and `finish_mode` override launcher defaults. First inspect its read-only result. Confirm the variant, queue mapping, study pack, baseline commit and verified count. Never adopt a dirty or mismatched baseline without reconciling it with Max. Use the returned proposal only for the authorized workspace.
- On a newly claimed production branch also supply `queue_task_id`, `slug`, `variant`, `finish_mode`, and the discovered `study_pack` object if present. Check the actual claim and all prerequisites. Queue `max_passes` applies to the total, including revisions. Reserve remaining milestones when briefing the worker. Never use another task's directory.
- Before execution, proposals can include `policies` keyed by slice ID and then `worker_policy` or `reviewer_policy` with `model`, `reasoning_effort` and optional `recommended_profile`. When a chosen setting later becomes unavailable use **policy** with `slice_id`, `role`, `model` and `reasoning_effort`. Both reviewer roles share the reviewer policy. Surface the change and obtain a new plan decision before launching.
- **approve-plan** — Supply `plan_sha256` and `message` from the actual reply. Use the full hash of the plan shown to Max. No approval is needed just to simulate a proposal.

## Execute

Use the exact `slice_id` for each action. File names are task-relative POSIX paths. Preserve existing pass counts. Never send full state, private reference pixels, model-building arguments or approval messages to reviewers.

1. **start** — Supply `role` matching `next` and the slice ID. For workers declare consumed `baseline` files from the adoption snapshot and `external` inputs, as path lists. Keep inputs and outputs distinct. Upstream slice digests are bound automatically. Persist the lease and use its worker ID for the fresh agent. In all handoffs report `actual_model` and `actual_reasoning_effort` only when observed, otherwise leave them null. If actual settings differ, stop, recover with the observed values and explain the mismatch.
2. **submit** — Supply `worker_id`, `slice_id`, additional `passes`, `files` (the complete candidate including GLB, maps and relevant source), `ue_captures` (list), and applicable `manifest` and `review_packet` paths. Check the actual work, evidence and candidate identity before submitting. For finalization require UE shots, manifest, locked packet and the single preview. The preview stays outside `files` and all shipping manifests. Use `preview` with `lod0` (a file in `files`) and `textures`, `components`, `animation_defs` path lists binding every source. Use the configured path and clip list from state. Verify by playback separately. Embedded images and clip names alone cannot establish correct motion.
3. **review** — After a separate **start** for each reviewer, supply that lease's `worker_id`, `slice_id`, the exact `candidate_id` presented, `verdict` (`passed` or `changes_requested`), concise evidence-based `message` and optional final `review_ref` path to the review record. A required integration verdict precedes owner review. Keep findings outside the frozen candidate bytes.
4. **approve** or **revise** — Supply `slice_id`, `candidate_id` and Max's exact `message`. The candidate ID hashes the full reviewed path-to-digest map. To reopen an approved slice use **revise** on that slice. Follow the returned order. Stop at an exhausted budget.
5. **sync** — If status reports `refresh_pending`, persist invalidations after confirming there is no active lease. This checks changed and missing files, dependencies and preview sources. Review the resulting stale reasons before dispatch. Never relabel changed bytes as approved.
6. **recover** — Only for a confirmed stopped or interrupted lease. Supply `slice_id`, `worker_id`, `message` describing the interruption, and for modeling the verified number of additional `passes` spent, including zero if none. Reconcile checkpoint and remaining budget before replacement. If the process is still active wait for its result. Never delete locks or reset counters to proceed.
