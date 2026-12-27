---
name: prepare-cockpit
description: Prepare or resume an OpenCombatSim Track B cockpit, panel, seat or control assignment. Use to recover approved work, verify study inputs, plan stations and dependencies, and set authoring and review scope before modeling or changing cockpit textures.
metadata:
  version: "1.0.0"
---

# Prepare the cockpit

Keep the current queue and branch lifecycle in charge. A planning request stays read-only. Use the actual task worktree, including its uncommitted work. Never recreate an existing claim or reset a pass. The coordinator owns the plan. Workers receive bounded assignments.

## Recover the brief

For a queued cockpit run this read-only inventory from the checkout containing the skill. Supply the task worktree and queue ID.

```powershell
python -B .agents/skills/prepare-cockpit/scripts/prepare.py "$worktree" "$slug"
```

Read the queue entry, applicable contracts, decisions and Track A answers, dependency receipts, source record, checkpoint, approval record, task QA and prior defect history. Resolve inconsistencies against the actual evidence. A missing candidate on a new task is normal. A returned candidate stays frozen. For an audit, experiment or isolated control without a cockpit queue entry, use its specific brief and evidence directly. Preserve any read-only scope.

## Establish the installed target

- Identify variant, period, operator, seat differences, equipment and states. Verify the assigned study pack, then inspect its spec, controls and every staged view. Use authorized manuals and the local catalog for gaps. Record source IDs, uncertainty and conflicting configurations in the existing task source record. Never bake a reference or import external assets.
- Map the design eyes, optical axis, hood states, coamings, seat rails, floor, grips, mounting, label masks and display surfaces. Tie each signature form to a primary reference and an angle that can disprove the shape. Separate known dimensions, derived values and estimates. Preserve previously approved positions. Test a suspected obstruction with two pupils and a natural glance before considering a source defect.
- Inventory controls by station, including descendant geometry, aliases, seat-specific differences, pivots, detents, motion envelopes, sound and lamps. Compare against the actual binding inventory and downstream requirements. A manifest list is a minimum. Preserve the original baseline and matched views before editing.
- Divide the in-scope work into seat and restraints, footwell and lower walls, left and right consoles, forward instruments and backing, hood and canopy. Include less obvious surfaces and a named owner for each join. Plan shared generator and atlas changes once. Have one integrator own cross-section interfaces and budgets. Where concurrent work is authorized, isolate file ownership. Keep independent reviewers separate.
- Choose a representative high-risk assembly, prove its construction and material read under neutral and operational light, then propagate the technique. Budget triangles, draw calls, materials and texture space against the actual limits before adding detail. Use `aircraft-modeling` and `aircraft-texturing` for applicable authoring. Use `inspect-unreal` and `review-cockpit` at the existing review points.

Reuse the task's source, plan and checkpoint records. Keep scope, protected datums, current evidence, open cases, next action and unresolved consequential decisions there. Do routine decisions and retests internally. Preserve explicit owner pass stops. Do not add a component approval round.
