---
name: review-exterior
description: Independently inspect frozen OpenCombatSim aircraft or rotorcraft exteriors in UE views, grade intended geometry and finish, and retest known defects before owner delivery.
metadata:
  version: "1.7.0"
---

# Independent exterior review

Follow [ART_DIRECTION.md](../../../ART_DIRECTION.md), [EXTERIOR_PLAYBOOK.md](../../../EXTERIOR_PLAYBOOK.md) and the current plan. The supervisor runs the tools and records decisions. The fresh reviewer remains read-only. This review covers an integrated exterior, including inherited geometry. Component checks do not constitute an owner approval.

## 1. Supervisor prepares evidence

Run the read-only coordinator report from the skills checkout. Pass the absolute task root. For a staged build, add the stage folder and explicit camera register. The report verifies listed file hashes, checks normals on the main GLB, fingerprints the tools and prepares the current history. Keep the output internal until after blind inspection. A clean diagnostic does not establish delivery readiness.

```powershell
python -B .agents/skills/review-exterior/scripts/review.py "$task" --stage slice01_pass08 --register inspection_inputs.json
```

The example selects the MiG-21 sandbox. Omit `--stage` when the manifest is at task root. Without a register the report checks the GLB and history only. Missing mandatory inspection evidence still holds the review. If the assembly has no manifest yet, use the appropriate milestone checks on its frozen evidence.

The report checks [registered routes](../../../tools/asset_quality/WORKFLOW.md#routed-lines-and-terminals) when a task register exists. Compare the enrolled pairs and ends against the actual installation. An absent register means no automated route coverage. Preserve flags and lost registrations. Require specific native measurements or views for anything outside the detector's scope. Keep all of this out of the blind brief.

For [section profiles](../../../tools/asset_quality/WORKFLOW.md#raised-details-and-edge-slopes), check that the two shoulders land on the intended support. Keep failed projections, absent ray hits and contaminated controls visible. After blind inspection, reconcile the measured rise and opposite-edge slopes with the views. Do not infer an opening from a dark patch.

When a task lists [equipment locations and panel gaps](../../../tools/asset_quality/WORKFLOW.md#equipment-locations-and-panel-gaps), the report tests projected coverage on the opaque GLB. For a closed perforated panel, pair the registered handle count with sections through individual openings and separate checks on any backing. Inspect the actual placement, depth and visibility. Inspect the count and sides enrolled, any loss of registration and all findings. An absent register gives no coverage. Withhold the inventory and measurements until after the blind review.

The coordinator also runs a [fastener sweep](../../../tools/asset_quality/WORKFLOW.md#fastener-seats) over the opaque parked assembly. Investigate each lead and nearby copies on the actual substrate. Compare the number tested across builds. If a changed profile drops out, verify its continued presence and measure its seat separately. Keep the results for retest after blind inspection.

The same report screens [overlapping fittings and bends](../../../tools/asset_quality/WORKFLOW.md#sleeves-and-bends). Preserve measured failures and test their neighbours. Where an overlap disappears, check which part now supports the fitting. Confirm complete band visibility around the axis and along the edge in painted and neutral views. An intermittent color change can indicate a corner breaking through a sleeve.

After blind inspection, check [shading across seams](../../../tools/asset_quality/WORKFLOW.md#shading-across-seams) in both painted and neutral grazing views. Inspect full edges and isolated corner leads, each repeated part and the opposite side. Identify which edges continue the same surface and which separate distinct parts. Record the reason and supporting view for each group before closure.

For [registered optics](../../../tools/asset_quality/WORKFLOW.md#optical-surfaces), supply the frozen camera index with `--register`. Check the recorded centers, lighting and crop. Recheck radial breaks on both sides under changed lighting. Keep numerical leads for the directed retest.

Use `$inspect-unreal` for the engine captures and packet checks. Freeze the actual export, native maps, manifest, contact report, target camera register, current images, matched baseline pairs and digests. Run the official validators and [supplemental diagnostics](../../../tools/asset_quality/WORKFLOW.md). Resolve changed files, black or obscured targets, missing views and inconsistent camera records before assigning the reviewer. Keep issue histories and modeling arguments out of the blind brief.

Supply the selected variant, fitted equipment, current decision scope, player distances, reference IDs, permitted evidence paths, camera IDs and hashes. Use a fresh read-only assignment under the active project or task rules. For oversize evidence divide by signature feature with an integrated check. Respect the separate integration reviewer where required.

## 2. Reviewer inspects without prior findings

Verify that the views show the assigned frozen build and that comparison pairs match pose, lens, camera, lighting, floor and resolution. Start with both profiles, quarters, top, underside and axial views. Match the actual reference angles. State what differs in silhouette, section shape, installed equipment and visual weight. Where evidence cannot distinguish fit from illumination, request the precise missing angle.

Derive the area list from [exterior_review.py](../../../tools/proto/exterior_review.py) for the assigned tier and milestone. Use each required target and its distinct current crosscheck. Inspect at native resolution, including exposed reverse faces. Sweep beyond the named targets.

- Identify the visible side and top or bottom from the features in each photo. Trace a continuous path between the assigned areas on each flank and along each silhouette, including tiny projections beyond lips. Compare all copies of repeated hardware for edge slopes, cover positions and spacing to the nearest mount. Inspect each aperture outline and compare the front and rear rows at corresponding angles.
- Start from the study, including the background of gear and service views. List what protrudes, where light passes through, and the order of fittings along the leading and trailing edges. Compare both sides to that inventory. Check the full run between hinges in low profile, from above and below. Verify the position of control breaks against planform and oblique photographs. Check both the visible leaf and recessed backing of a closed perforated panel.
- Follow the skin past roots, clearances, access openings and canopy. Look along both sills and along moving seams. Inspect each rod end, bracket, pin, latch and repeated fitting for contact and credible movement. Look at small housings and their supports in profile.
- Sight along panel returns and fastener rows from both ends. Check crowns and rims against the skin at changes in curvature, bands and hinges. Look behind door covers and compare the mirrored hardware. An intersecting rim can leave the rest of a head completely unsupported.
- Trace lines through every repeated clip and connector. Compare the occupied volume, routed ends and attachments of exposed bays. Check the back of doors, antenna bases, lights, wing tips and the underside of the tail. Compare wall thickness, transitions and side-specific fit against actual references.
- Look along each line past its final collar and across the joint from both sides. Inspect from inside a recess facing out when the lip hides an endpoint. Follow every line in a bundle across adjacent ducts and rubber parts. A continuous highlight can mask a crossing in depth. Request an end-on view through the clips and a second angle along the support. Compare the equipment above and behind the visible fittings with the applicable variant.
- Where finish is due, compare neutral, painted and changed-light views. Examine smooth plates for triangular shading, seals for interrupted runs, service text at its intended range, detachable identities and seams crossing hardware. Distinguish lighting, a texture fault and geometric interference. State confidence in the visible problem separately from confidence in its cause.
- For later milestones also check motion and distance transitions with the required evidence. Do not infer runtime, packaged or headset behavior from individual editor captures.

Return blind observations to the supervisor **before receiving the history**. State area, reference, exact current view and crosscheck, consequence at viewing distance, confidence and retest. No author changes or state access.

## 3. Retest and decide

The supervisor now runs the history brief and supplies relevant earlier concerns, held angles, regression controls and original owner observations. Review the known defects and nearby or mirrored parts again. Verify a moved camera probe or region against the revised surface. An old failed probe stays in the record. Look for changes outside the intended correction.

Report one observation per required area with the exact current pair, reference and disposition. Use the project's allowed statuses. Explain genuine omissions and distinguish unresolved configuration from proven missing equipment. Return `changes_requested` for an in-scope defect or inadequate evidence with a specific correction and test. A single visible blocker holds delivery. Reserve `passed` for a complete result at the current scope.

The supervisor records the verdict against the frozen bytes, appends meaningful defect events and runs maintenance under the [shared workflow](../../../tools/asset_quality/WORKFLOW.md). Respect pass limits and owner approval. Deliver only a cleared integrated candidate with an explicit geometry, finish and functional scope, later-stage exclusions with reasons, matched UE comparisons and the requested packet. No partial component sign-offs.
