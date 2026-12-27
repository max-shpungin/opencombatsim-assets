---
name: review-cockpit
description: Review OpenCombatSim cockpit exports, investigate returned interior defects, check evidence for each station or conduct a cockpit postmortem. Use at review, correction and pass handoff, including partial assemblies within their brief. For exterior-only models use review-exterior.
metadata:
  version: "1.0.1"
---

# Cockpit review

Work from the exact task directory. Follow its governing brief, approval history and write boundaries. Do not claim work, repair art or award approval while acting as the independent reviewer. A coordinator handles edits, receipts and history.

## Separate discovery from regression

1. The coordinator uses `inspect-unreal` to freeze the installed export, map seating and lighting coverage and verify native files. Send a fresh reviewer only the configuration, study references, candidate identity and bounded native views. Withhold the author's assessment, historical findings and expected fixes. An assigned blind reviewer stops after returning independent observations. Never delegate recursively.
2. In each seat trace the least convincing assembly from the focal part through its mounting, backside, underside, adjacent surface and counterpart. Search outside amended sections. Look from the design eye, both pupils, a normal lean and a detail view near 40 cm. Check operational day, power and night, then rake to resolve ambiguous material and shape. Use [defect prompts](references/defects.md). Identify what the view supports and which view could disprove it.
3. After blind findings, reconcile the task history and all returned examples. Check related instances and transitions even when the affected generator did not change. Reproduce browser observations in source or UE. Keep physical layout and intentional occlusions intact. Separate an ink or mesh error from an obstructed sight line.
4. Require a fresh independent hero integration review of the same export, actual import, controls, travel, displays, glass, lighting, budget and evidence. Keep defects, absolute art quality and integration distinct. A missing view, unresolved defect or absent required reviewer stays on hold. Repeat affected checks after atlas, geometry, compression or export changes. Review the finished installation internally before an owner pass decision. Never solicit per-component approvals.

## Coordinator tools

Run from the checkout containing this skill, with an absolute task path in `$task`. Python 3.11 or newer is sufficient. A linked task may be on an older branch.

```powershell
python -B .agents/skills/review-cockpit/scripts/review.py "$task"
```

The read-only report identifies the skill and shared checks by content, the manifest GLB by hash, instance totals, UV and material leads, compatible survey coverage and outstanding cases. Use `--index <current_review.json>` relative to the task directory for a replacement survey or `--history-only` for a postmortem. Missing surveys need equivalent actual coverage evidence. A matching survey only identifies its inputs. Run the task's own review and integration checks from its worktree. For the F-5F follow `VISUAL_QA.md`, including the surface gate and the applicable frozen-index checks. Never refresh a prior candidate's evidence in place.

## Learn on every review

Use the common [event format](../../../tools/asset_quality/defect.schema.json) and [maintenance workflow](../../../SESSION_GUIDE.md#review-maintenance). The coordinator records the model hash, skill fingerprint and task gate results with the checkpoint. Record discoveries and retests in task-local `defects.jsonl` through the shared tool. Before declaring completion, address new misses, false alarms and recurring families. Update reusable checks on main inside the permitted scope. Preserve prior results and compare against the original failure and a valid control.

At the requested postmortem, group by family and first detector, show earlier misses, regressions, false alarms and still unverified cases. Cite actual tested examples, distinguish implemented checks from recommendations, and identify the smallest useful future change. Do not infer a detection rate without independently sampled coverage.
