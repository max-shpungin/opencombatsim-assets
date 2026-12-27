---
name: aircraft-modeling
description: Build or repair original cockpit and exterior geometry for OpenCombatSim in an assigned Track B slice. Use for shape, assembly fit, topology, installed detail and LOD construction.
metadata:
  version: "1.6.0"
---

# Aircraft modeling

Use the authorized task, current datums, study index and budgets in [AGENTS.md](../../../AGENTS.md) and [ASSET_CONTRACTS.md](../../../ASSET_CONTRACTS.md). Preserve the active task, approved surfaces, sockets and animation axes. In directed work only the assigned worker authors the mesh. Setup and sequencing stay with the existing project workflow.

## Before editing

- Read the assigned correction and latest checkpoint. Run the [task history brief](../../../tools/asset_quality/WORKFLOW.md) for the relevant logs. Reuse the prevention tests for similar assemblies, including closed cases. Confirm which features, handedness and period equipment the evidence actually shows. Record inferences separately.
- Map each high-risk feature to source controls, mating surfaces, draw budget, approved reference angles and at least one view that would expose a wrong fit. Match views before detailing. Compare silhouette and cross sections without paint at useful player distance. Preserve honest baseline frames.
- Establish orientation from visible landmarks. Trace each flank between assemblies, including the spaces below roots, the edges of cutbacks and any terminal beyond the edge. Capture left and right differences. On repeated mounts compare front and rear slopes, which faces carry covers and their clearances to feet. Compare hole profiles and shoulders row by row. Check [raised details and edge slopes](../../../tools/asset_quality/WORKFLOW.md#raised-details-and-edge-slopes) against fitted and intentionally plain controls.
- Before looking at existing parts, record the visible equipment on each side from at least two study angles. Order lights, fences, hinges, projections and supports along edges. Compare panels behind the gear in open and closed views. Record the number, position and parent of openings as well as solid parts. Use [registered stations](../../../tools/asset_quality/WORKFLOW.md#equipment-locations-and-panel-gaps) to test missing geometry, former locations and open seams on the exported model. Retain a failing and a clean control. Confirm fit and movement separately.
- Reserve the triangle and material cost of later fitted components. Reallocate invisible detail before simplifying a visible outline. Keep one source of truth for repeated parts and handed copies.

## Construct and prove fit

For an exterior, follow [EXTERIOR_PLAYBOOK.md](../../../EXTERIOR_PLAYBOOK.md). Match section shape, shoulder transitions and changes in tangent along the axis. Inspect top, belly and both flanks. Check pressings at wing height from both ends. Compare an opening with the oblique reference as well as the profile. A smooth surface can have the wrong shape. Prove clearance and separation around doors, control surfaces, gear and nozzles in the required poses.

For a cockpit, use the seat and eye datums, control inventory and panel landmarks. Inspect from every design eye, normal lean and the specified close range. Keep glareshield, combiner, controls and instrument depths consistent with the sightlines. Check knob shafts against their collars, needle and glass separation, raised legends against bezels, guard and switch arcs, canopy seals and crew clearances. Preserve the actual interactive part IDs. A screenshot from one station cannot settle parallax in another.

For both contexts, follow the assembly from parent to interface to attachment to free end.

- Derive pins, tubes, brackets and bores from shared seat axes. Test both ends and each mirrored instance. Project endpoints into each support's local frame. Measure signed inset, centerline offset and radial envelope at both faces. A bar crossing a box can still protrude. Check the view down the joint. Identify what supports each hinge and which part moves.
- Fit repeated fasteners to the final triangulated parent. Measure the signed seat at the centre and around the rim on every copy, including the last one near a trim band. Retain the expected count, inspect crown exposure and distinguish a real seat from incidental contact with trim. Use the [fastener sweep](../../../tools/asset_quality/WORKFLOW.md#fastener-seats) to find inherited gaps independently of your chosen landmarks.
- Trace each exposed pipe from union to union. Include untouched runs, mirrored copies, neighbouring ducts and boots. List every intended seat and each crossing that should stay clear. Use the [route diagnostic](../../../tools/asset_quality/WORKFLOW.md#routed-lines-and-terminals) for rigid interfaces it can measure. Check centre and rim against the actual seat, including beyond the last clip. Measure clearance where routed parts pass each other, including steep crossings. Retain a clean adjacent run and a seated end as controls. For other designs document the direct fit check and any gap in coverage.
- Seat collars on straight portions of a run. Clip the enclosed triangles at both sleeve planes and measure minimum cover against every actual flat. On tapered or stepped bodies check each overlapping interval. A concentric hex can break through an octagonal band even when diameters look right. Preserve a continuous core and exposed length if fittings separate. See the [sleeve checks](../../../tools/asset_quality/WORKFLOW.md#sleeves-and-bends).
- Resolve holes, returns, wall thickness, pins and bearing surfaces where references show them. Separate stationary and moving leaves. Match the mounting plate and housing silhouette as well as the protrusion. Model the real termination instead of hiding a seam under another part.
- Test both tangents at every closed spline join, including the last-to-first seam. Check adjacent chord lengths and direction changes relative to the design curvature. Project each trim loop around its parent. Use oriented edge incidence at shared boundaries, even at split UV seams.
- For a continuous strip, match the last row to the first in position, slope and exported shading normals, including separately triangulated trim. Check the seam and its mip levels in a grazing highlight. Preserve intentional shoulders, differently formed faces, jambs and moving edges. Never smooth the entire assembly to hide a local step.
- Triangulate concave caps inside the boundary. Inspect winding and corner normals on the exported triangles, including the ends of swept sections. A flat cap needs an appropriate surface mapping. A fan stretched across a rectangular plate can remain mathematically flat yet look folded under paint.

## Before handing off

Run the existing task checks and the [exported normal diagnostic](../../../tools/asset_quality/check_normals.py) as described in the workflow. Investigate flags in Blender and the engine, including incidental inherited parts. Inspect matched clay, color and raking views via `$inspect-unreal` and give `$aircraft-texturing` the changed charts, seats and keep-out boundaries. If a changed layout invalidates a probe, preserve the failed original and project a new test from the export at the original tolerances. Recheck all repeated and adjacent parts on the integrated candidate.

Report what changed, the input and output digests, any remaining uncertainty and concrete retest angles to the task owner. Pass new misses and false alarms to the log writer. Leave approval and independent review to their respective owners.
