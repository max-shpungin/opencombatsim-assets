---
name: inspect-unreal
description: Plan and verify OpenCombatSim UE 5.9 inspections, candidate imports, camera coverage, motion and portable review evidence. Use for current or future cockpit and exterior reviews, comparisons or suspected preview defects before handoff.
metadata:
  version: "1.0.0"
---

# Inspect installed assets in Unreal

Use the existing task harness and UE 5.9. Keep the current task, approval rules and branch write limits. A read-only check never starts a capture or modifies a review. The coordinator assembles evidence. Fresh reviewers judge it separately.

## Freeze and reproduce

1. Read the governing brief, asset contract, art direction and task replay notes. Identify the exact worktree, GLB per member and LOD, maps, build digest, import path, material assignments and candidate revision. Preserve the returned baseline with its matching views. Keep before and after at the same transform, FOV, state, resolution, lighting and exposure. Document any unavoidable differences.
2. Use the project's recorded UE command and engine discovery, not a generic fixture as evidence. Verify actual import or reimport, scale, axes, bounds, slot order, color space, normal orientation, packed channels, hierarchy, bindings and motion where applicable. Confirm the source file and digest for each set. Warm materials and check settled frames. Do a focused rerun only for evidence gaps. Respect the scratch limit.
3. Capture from player positions first. Use diagnostic views to explain observations. For each applicable signature feature inspect a second physical angle including the adjoining construction. Record which view exposes each feature, any excluded area and why. A different crop or light cannot expose an occluded side.
   - Cockpits need every station, design eye, both pupils and normal lean, approximately 40 cm detail views, day and night, unpowered, dim and lit controls, canopy and hood states and real travel. Separate physical obstruction from missing print. Avoid changes to datums for a fixed camera.
   - Exteriors need the tier's actual orbit and close inspection distances, belly and hidden returns, gear, attachment and moving states, glazing and crew, and both sides of relevant LOD transitions. Apply the exterior playbook and director's declared coverage to each member. For other categories follow the viewing matrix in ART_DIRECTION.
4. Judge finish in neutral, raking and operational light at native resolution. Inspect clipping, specular seams, texture direction, repeated markings, pinching, light leaks and silhouette in motion. Include an unprompted search. Keep static editor, packaged, live input, stereo simulation and physical headset evidence distinct.

## Check evidence before handoff

For an existing root manifest and production review registry use Python 3.11+ with Pillow from the skills checkout. Supply the absolute task directory.

```powershell
python -B .agents/skills/inspect-unreal/scripts/evidence.py "$task"
```

For a compatible cockpit pose index append `--index detail_review.json` or the replacement task-relative index. This selects only frames for the current candidate, verifies their registered hashes and dimensions and counts distinct views. Without an index the tool checks the registry, which may span multiple builds. A registry alone cannot bind an image's content to an import. Inspect duplicate pixels, unexpected viewpoints and missing seats before deciding. Use the director's frozen artifact record for directed work and experiment-specific evidence for experiments. Never manufacture a manifest for a measurement.

Run the applicable task checks. Reconcile the independent `review-cockpit` or `review-exterior` result and integration findings against the same files. Missing evidence stays unverified. Invalidate affected views on a rebuild. Apply the [maintenance workflow](../../../SESSION_GUIDE.md#review-maintenance) to coverage escapes.

Check the actual PDF pages and locked packet when required. Confirm the component, station, version, labels and matched comparison are legible at normal size. Verify any embedded or companion model against the reviewed digest and check for local paths, shortcuts and stale duplicates. Use the project's matching Drive folder when delivery is due. Keep browser-only differences separate and log them once. Reproduce suspected export faults in source or UE. Never change a shipping asset for a lighting difference between renderers or claim remote operation from a local test.
