# F-5E · LOD0 review handoff

**Max’s v10 feedback is complete. The next review is the replacement LOD0.** [Return to the checkpoint](CHECKPOINT.md) · [Read the v10 inspection notes](V10_INSPECTION.md). The rejected attempt stays closed. Exclude the earlier v8 screenshots from the v10 findings. Use all screenshots for review only. The three files below are the accepted v10 references.

## Files for Max

- [Parked aircraft](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/F-5E-1986-Whole-Aircraft-v10.glb) · `00cfd15685` · use this for close inspection.
- [Animated exterior](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/F-5E-1986-Exterior-Motion-v10.glb) · `0f614c1145` · 118 seconds.
- [Ground turn](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/F-5E-1986-Ground-Turn-v10.glb) · `7ca490f4ae` · 16 seconds.

Each original export embeds its textures. These three files match the [accepted identities](../p12d_exterior_refinement/v10-director-review/DECISION.md). Keep the original GLBs unchanged. Record fresh observations against the file, side, view and animation time when applicable.

## Fresh inspection

Start each comparison with the unchanged v10 reference. Match the candidate's camera, pose, light and exposure in UE 5.9. Separate an inherited issue, a reduction error and a viewer difference by checking the source and exported geometry, material assignments and textures. Reproduce an apparent preview defect in the source or UE before editing.

- Compare the [fixed gun panel and moving deflector](V10_INSPECTION.md#fixed-panel-seam-quality) early. Preserve the sharp working edge. Judge crispness, depth and highlight movement across the neighboring fixed joints before extending the treatment to the rest of the aircraft.
- Check [visible service wear](V10_INSPECTION.md#visible-service-wear) in the actual LOD0 materials before approval. Compare the wing roots, hinge recesses, access points and markings in soft and raking light. Check the same wear with the flaps moving and confirm the inspection GLB retains it.
- Inspect both upper intake junctions at 1.5 m and 5 m under oblique and raking light. Check panel continuity, independent terminations and fastener rows across the adjoining charts. Distinguish a change in surface depth from drift in UVs, relief or projection. Apply the same check to comparable junctions.
- Judge the whole aircraft at player distances and through motion. Check the canopy and cockpit depth, nose, probes, gun recesses, lights, wing roots, aerials, tail, exhausts, gear, doors, speed brakes and store fittings. Fix visible construction and finish defects confirmed on the working copy. Preserve the approved character and motion.
- Check the actual lens materials with scripted light overrides off. Verify red on port and green on starboard, then test the lit states separately. Check circular parts for faceting, detached rings, clipping, and missing openings. Keep contact between adjacent parts through motion.

## Historical UE comparisons

These local editor captures document the rejected reduction only. The control used decoded images in place of the production KTX2 bindings. It cannot establish native compressed texture support. Use the pairs to understand what the reduction lost. Capture new evidence for any replacement.

| View | Matched pair |
|---|---|
| Port position lamp | [v10](_renders/ue5babca766/detail/position_L_master.png) · [Rejected control](_renders/ue5babca766/detail/position_L_batch.png) |
| Starboard position lamp | [v10](_renders/ue5babca766/detail/position_R_master.png) · [Rejected control](_renders/ue5babca766/detail/position_R_batch.png) |
| Landing lamps | [v10](_renders/ue5babca766/detail/landing_pair_master.png) · [Rejected control](_renders/ue5babca766/detail/landing_pair_batch.png) |
| Landing lamp recess | [v10](_renders/ue5babca766/detail/recess_L_master.png) · [Rejected control](_renders/ue5babca766/detail/recess_L_batch.png) |
| Intake shoulder | [v10](_renders/ue5babca766/detail/shoulder_wide_L_master.png) · [Rejected control](_renders/ue5babca766/detail/shoulder_wide_L_batch.png) |
| Tail joint | [v10](_renders/ued702a0392/detail/tail_joint_L_master.png) · [Rejected control](_renders/ued702a0392/detail/tail_joint_L_batch.png) |

## Approval package

Give Max the exact frozen LOD0 GLB and KTX2 hashes, measured budgets, a standalone animated GLB for inspection and matched v10 comparisons at 1.5 m and 5 m. Preserve geometry and material assignments in the inspection export. Label any image conversion and distinguish direct runtime import from diagnostic controls. Show moving highlights, canopy travel, gear, controls and ground turn. Check clip switching and reset. Verify `PilotSocket_0`, all seven store stations and runtime interfaces. Include independent visual and integration findings, unresolved items and the scope actually tested in UE.

**Freeze the files presented to Max and stop.** Wait for his review before making any further changes. If he requests corrections, preserve the reviewed files and present the revision separately. Start the lower levels only after he explicitly approves a specific LOD0.
