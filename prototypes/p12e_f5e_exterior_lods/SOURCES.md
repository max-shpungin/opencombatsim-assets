# F-5E exterior | Sources for Max’s LOD0 review

## Controlling evidence

Max directed a fresh start from the three accepted [P-12d v10 inputs](../p12d_exterior_refinement/v10-director-review/DECISION.md). The parked aircraft supplies the mesh and appearance. The 118 s exterior inspection and 16 s turn supply motion. File identities are in [the checkpoint](CHECKPOINT.md) and `production_review.json`. The rejected P-12e exports supply no geometry, maps or approvals. The [33-image inspection](V10_INSPECTION.md) governs the detail pass. Earlier v8 screenshots are excluded.

Max subsequently selected a **1986 IHQ F-5E Tiger II with shark nose, enlarged LEX and technical markings only**. This overrides the original request to preserve the numbered Aggressor finish. The final rim direction concerns the cross-section where the two surfaces meet. The plan remains round. Max indicated the nose looked good and identified the missing fairing on both cheeks. That is local shape feedback. Whole-candidate approval remains pending.

## Reference register

The assigned local pack is `f5e_f2_exterior_stores` under `reference_docs/visual_refs/packs`. See its MANIFEST.toml for provenance. All 15 views were included in the study. The reference sheets and Max’s photos remain local.

| Item | Use in the exterior | Limits |
| --- | --- | --- |
| 01, USAF T.O. 1F-5E-1, 1984, Fig. 1-2 | Single-seat arrangement, controls, servicing and equipment positions | Airframe applicability varies across the manual. |
| Same manual, PDF p. 13, printed 1-2, dimensions table | E lengths of 48 ft 2 in and 47 ft 5 in with shark nose. F lengths of 51 ft 8 in and 50 ft 11 in with shark nose. E span, height, tread and wheelbase | The instruction to remove 9 in from the pitot alone comes from Max. The table gives overall lengths. |
| Same manual, Fig. 1-1 and Fig. 1-76, PDF p. 153 | Variant applicability and illustration of the two forward and aft spiral installations, lower blade and fin slot locations | Equipment varies by aircraft. The antenna diagram shows a two-seater. IHQ alone does not establish which receiver was installed. |
| 02–04, [NASA CR-158936](https://ntrs.nasa.gov/citations/19790001876), pp. 48, 49 and 79 in local PDF | Keep E and F center sections distinct. Check the plan, side elevation and forebody stations. | Two-seat dimensions stay with P-13. |
| 05–06, AFFDL-TR-78-94, Vol. I, ADA069646, planforms and Fig. 56 | Flattened sections, chine and the transition into the fuller body | Test profiles guide the form. No factory loft or exact E section offsets are claimed. |
| CR-158936, Figs. 91 and 110, and OCS-F5-003 in the sibling systems specification | B29 family and W44 enlargement, use the 32° leading cut measured from spanwise and preserve the outboard run. | The experimental delta is about one square foot total. The measured change here is 1.153 ft² against v10 over the specified outer integration strip on both wings. The article and v10 have different baselines. |
| [Tiger Century, production history](https://www.tigercenturyaircraft.com/products) | Secondary cross-check for later production changes | Production descriptions also use W6. W44 is the OCS design reference. No inference that all IHQ airframes carried an identical production W44 outline. |
| 07–10, flight-line, Aggressor, two-seat stores and chute views | Overall family proportions, access, materials and mechanism context | No import of a late F-5N fit, Aggressor insignia or two-seat canopy. |
| 11–13, M39, belly and splitter close views | Gun troughs, wheels, brakes, negative spaces, splitter, lip radius and forward LEX | Lighting and perspective inform shape judgments. |
| owner_01 and owner_02 | Seven station frames and independent cross-checks on the gun and gear installations | The authoritative transforms remain those in the approved single-seater. |
| [Swiss Federal Council, message 87.018 of 21 April 1987](https://entscheidsuche.ch/docs/CH_VB/CH_VB_001_87-018_1987-04-21.pdf#page=63), §231, pp. 60–63 | Contemporary evidence of an existing radar warning installation on Swiss Tiger E/F aircraft before its proposed replacement | Supports a period-equipped example. No Swiss identity, later upgrade, serial or electronic function is implied. |

## Max’s study photos

The issued pictures inform the exterior only. No photograph, manual artwork, insignia or third-party mesh is embedded. Internal names below refer to the ignored study register under `_renders/l0r2/study/nose`.

- 01–04, 10–11 and 13–17 show the broad U-shaped plan, rolled crown, fuller underside, short probe and fine continuous edge seen at different heights. The angled black outline sketched across a close-up was a defect to avoid.
- 05-taxi, 06-profile, 12-Swiss-J-3084, 13-plan and 19-J3052 establish the leading extension height and inlet silhouette across independent angles. 18-intake informs the leading edge alone. 09-F5EM is useful for projection in profile. Its refuelling equipment and camouflage are excluded.
- The latest close-up of the teardrop and the side views of the installed aircraft support the paired cheek housings. Their exact approximately 386 × 122 mm envelope, mounting land and material response are artistic estimates. The aft pair and five fin openings are a coherent external fit chosen for this candidate. There is no electronics change. The P-08 panel provides supporting project context only.
- The two-seat Malaysian and Swiss photographs stay separate for P-13. The later conversion, serials, colors, refuelling pipes, stores, crew and display equipment seen across the study photos are outside this selection.

## Scope of the geometry check

The v10 straight aft datum remains in force. The exported tip moved aft 228.600 mm. The parked v10 triangle maximum fell 0.405 mm short of its authored 14.6812 m exit plane. The remake samples the center of the existing curved petal edge on that plane. This changes the extreme sampled vertex without translating the nozzle, hinge or station. The measured final length is 14.452600 m, 47 ft 5 in, conventionally reported as 14.453 m. The right, up and aft coordinate order used by the GLB and the right, forward and up order used by the camera rig are distinguished throughout the scripts.

The 1986 fit is a generic, receiver-equipped IHQ interpretation. The selected photos include later aircraft. There is no claim of a reconstruction of one documented serial or production block. See [Track A](TRACK_A.md) for variant, integration and governance follow-up.
