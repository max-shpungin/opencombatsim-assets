# Aircraft defect history

The task supervisor or assigned author keeps an append-only UTF-8 `defects.jsonl` in the task root, outside frozen candidate inputs. Use the same file for all passes on that task. On a production branch stay within the claimed directory. On a directed project only the supervisor writes this log. A fresh independent reviewer reports findings without editing records or reading any history before the blind review. A defect event cannot grant approval.

## When to run it

1. **Before modeling or texturing**, read the current task's brief and relevant earlier logs, including comparable cockpit and exterior assemblies. A new task can start with earlier logs only. Apply checks by failure mechanism. Decide what can be measured, what needs a reference and what the player can see at the requested range.
2. **During work**, retain the known failing build and a sound control for each useful new test. Record significant failures caught during authoring and technical preflight, independent findings, owner returns, false alarms and missing evidence. Record subsequent fixes and retests under the same case ID.
3. **At independent review**, freeze the build and obtain blind findings first. Then give the reviewer the relevant earlier observations and retest angles. Include mirrored, adjacent and unchanged assemblies. Append the outcome after the review. Leave prior snapshots unchanged.
4. **Before handoff and on owner feedback**, run maintenance. The append command automatically reports new misses, recurring families, reopened cases and false positives. At postmortem compare across related task logs. The operator handles this as part of the work. Max does not need a recurring audit appointment.

## Commands

Run from the assets repository. In these examples `$log` names the current task's log, `$other` another applicable task's log and `$event` a scratch JSON file. Omit the extra log when working with one history. Use the main checkout's tooling for an older sandbox.

Use `python -B tools/proto/aircraft_workflow.py` from the skills checkout to discover histories across worktrees. Resolve conflicting histories first. The maintenance summary groups related families under `shared_topics` so a cockpit mounting error can inform an exterior check. Only exact repeated families count as recurrence. Dismissed or unverified reports stay out of that tally. Interpret the returned evidence in its own task and period.

```powershell
python -B tools/asset_quality/defect_log.py check $log
python -B tools/asset_quality/defect_log.py brief $log $other
python -B tools/asset_quality/defect_log.py append $log --event $event --history $other
python -B tools/asset_quality/defect_log.py maintenance $log $other
python -B tools/asset_quality/check_normals.py $glb
```

The first append creates the task log. Supply one object or an ordered JSON array with `--event`, or `-` for UTF-8 stdin. Validate all events before appending. An existing lock indicates another writer or an interrupted append. Check the writer and last line before recovery. Keep the log in version control with the task when permitted. The tool validates format and event history, not visual truth or permission to ship. An invalid history exits 2. The normal diagnostic requires NumPy and the repository's glTF readers. It reports mesh-local triangles and exits 1 when a flag needs investigation. No standalone diagnostic changes a production gate.

## Reusable geometry tests

Use [interface_checks.py](interface_checks.py) in the task's checks on exported coordinates. Keep the local fixture, axes, unit conversion, tolerance and expected part count beside the asset. A changed layout requires a fresh registration. Run `python -B -m unittest discover -s tools/asset_quality` from the repository root for the isolated controls.

| Motivating cases | Detection | Limits and retest |
| --- | --- | --- |
| M21-016 | `check_normals.py` compares all three shading normals with winding, checks lengths and detects tiny faces. | The previous mesh triggered 47 flags and the corrected mesh triggered zero. A face and its normals may both point inward. Inspect visibility and adjacency. |
| M21-015, M21-017 | `fit((start, end), ((lo1, hi1, face1), (lo2, hi2, face2)), outer_edge)` measures both seats of a supported bar in millimeters. A negative inset, unseated end or positive overhang needs attention for a flush design. | The failed bar overshot by 4 mm. Check the actual shape, axis, supported movement and repeated parts. A through-pin designed to stand proud needs a different expectation. |
| M21-018, M21-021 | `affine_error(xy, uv)` fits a planar map from in-plane points to unwrapped texels. Inspect the residual relative to the texture footprint. | The affected plate deviated by 3.536 texels across an 18 by 10 texel footprint. Diagnose under changed light and with isolated material channels. The nearby shadow was a false alarm. |

The task replay for these last two examples is `exterior_quality/check_detail_fit.py` under the MiG-21 sandbox. Its geometry and thresholds apply only to that installation. The reusable skill guidance also carries the near-distance coverage, continuity and silhouette lessons from M21-001, M21-007 through M21-014 and M21-020.

## Routed lines and terminals

M21-022 through M21-024 exposed three gaps. A shallow contact scan missed a nearly perpendicular pipe crossing. A continuous highlight hid a roof line inside a duct. Four tube ends extended 35 mm past their unions. Check from both ends of each bay, including beside the clips and from inside looking out. Compare the upper recess and its equipment separately against the intended configuration (M21-025).

The main exterior coordinator automatically runs [check_routes.py](check_routes.py) with Blender when the task contains `exterior_quality/route_checks.json`. Use the main [review command](../../.agents/skills/review-exterior/SKILL.md) before handoff. The task supplies data only. Store each version of the register with its report and model digest in the task evidence. Keep the working copy outside frozen stages. The report shows `registered=false` and null flags without this file. Exit 1 calls for investigation of normal or route flags. Exit 2 indicates an incomplete check, including a moved landmark or unavailable Blender. Neither code issues a production decision.

Register landmarks in mesh-local glTF millimetres on **one indexed rigid primitive per group**. Select it by unique mesh name and material index. Each landmark is a vertex search sphere `[x, y, z, radius]` that must pick exactly one distinct connected component. The diagnostic rejoins coincident chart splits rounded to a micrometre. Give each component one label. List forbidden contacts in `separate`. List flat tube ends intended to meet a closed seat in `ends`. The unit axis points out of the terminal along the pipe. Supply the actual circular rim count, radius and centre, and justify the fit tolerance for that joint. Total all pairs and ends across groups in `expected_checks`. For example, this illustrative group compares a line with a boot and measures one end against a fitting.

```json
{
  "schema": "ocs.routes.v1",
  "expected_checks": 2,
  "groups": [{
    "mesh": "Fixed", "material": 0,
    "landmarks_mm": {"line": [8,0,0,0.1], "boot": [18,9,20,0.1], "union": [13,0,0,0.1]},
    "separate": [["line","boot"]],
    "ends": [{"part":"line", "seat":"union", "axis":[0,0,-1],
              "center_mm":[0,0,0], "radius_mm":8, "rim_count":8, "max_gap_mm":1}]
  }]
}
```

Replay the returned build, the corrected build and unaffected siblings. The MiG register covers two jack returns, six roof routes and four inboard ends. Passes 8 and 9 each produce four crossing flags and four seat flags. Four neighbouring routes stay clear. [Synthetic controls](test_routes.py) cover a perpendicular crossing, a clear run, a seat at 0.5 mm versus 35 mm and loss of registration.

The overlap test includes finite edge rays as a fallback. It cannot prove positive clearance, containment, coplanar contact or movement. End gaps measure distance from the centre and rim to a named surface. They cannot establish physical attachment. Use direct section and fit measurements for open bores, curved sockets, shared topology, separate primitives and moving parts. Record the undisputed control and re-register after a topology change. Treat an obscured contact as unresolved until an independent angle or native check settles it.

## Fastener seats

M21-028 and M21-029 exposed a gap in contact-only scans. On two successive exports, 20 spine heads sat clear of the skin, two touched a transverse hoop at the rim and two gear-cover screws floated. A separate brake-link pin engaged the centre despite the visible overhang. Keep it and transverse mounts as controls.

The exterior coordinator runs [check_heads.py](check_heads.py) in Blender across the opaque rigid parked scene, including transformed nodes and material splits. The report lists tested counts by node, native GLB digest and leads with glTF scene positions in mm. Each signed list starts with the centre, followed by rim samples. A positive distance is air toward a nearby surface. Exit 1 includes these leads. Exit 2 indicates an incomplete diagnostic. The result never changes an acceptance gate.

The sweep looks for separated components with two equal circular rings, at least five sides, radius between 1 and 40 mm and depth between 0.2 mm and 1.3 radii. Both directions are tested. Leads need a clear opposite centre, a surface within one radius, and over 0.05 mm of air beneath the centre and most rim samples. A detached lead has full air with no intersecting neighbour. A partial lead has a buried rim sample. The 0.05 mm screening distance is independent of any design tolerance.

A hidden pin, a lateral stem or nearby trim can change the reading. Verify the intended support from both directions. Heads connected by shared vertices, irregular profiles, remote floating geometry, glass and moving poses are outside this sweep. A reduced test count can mean lost coverage. Check all siblings against their intended supports with registered centre and rim measurements, exposed height and matched grazing views. The MiG-21 task uses `exterior_quality/check_spine_seats.py` for all 22 stations even when their profiles change.

## Sleeves and bends

M21-031 and M21-032 exposed two failures despite seated centre lines and clear route pairs. Some adjoining fittings cut through each other at the corners. Other nuts covered bends that pushed the enclosed tubes through their flats. The first integration replay preserves 12 alternating profiles and six bent joints. On the corrected build verify all original locations including the six separated pairs. Changing the length of a fitting can move it out of the short-head class. Confirm it is still present and supported.

The exterior coordinator runs [check_sleeves.py](check_sleeves.py) on the same exported vertices. Review each flagged point in scene millimetres. The first screen samples near the ends and middle of overlapping, coaxial, circular ring profiles. It looks for corners on both polygons projecting more than 0.05 mm outside the other. The second clips nearby components that surround the axis at both ends of a simple straight sleeve. It looks for an internal surface breaking through a flat. The screening distances control numerical noise and triage only. Exit 1 includes these leads.

The inference excludes many valid construction methods, including irregular or twisted profiles, large combined meshes, short overlaps and most partial enclosures. Separate the exposed and buried contacts. Require registered direct measurements and axial, outside and reverse evidence for suspect sleeves. A deliberate lock, washer or stepped edge may interrupt a band. Check actual configuration and keep its control. The MiG-21 sandbox retains `sleeve_fit.py` and the native section replay for this installation.

## Equipment locations and panel gaps

M21-033 and M21-034 passed close inspection of an existing lens and hinge while the surrounding assembly had missing fittings, a misplaced fence and a broad daylight slot. M21-035 surfaced when a panel in the background of two gear studies showed openings that the parked panel lacked. Start with a list derived from the studies, independent of what the generator creates. List counts, fixed or moving parent, relative order along each edge, and openings that should reveal a deeper layer. Use both flanks and a reverse view. A dark mark alone cannot establish a hole or its count.

Use [check_stations.py](check_stations.py) through the exterior coordinator. Supply `exterior_quality/station_checks.json` under the task root for sites identifiable in the parked opaque GLB. The task supplies data only. This example checks an illustrative aft extension on a moving panel.

```json
{
  "schema": "ocs.stations.v1",
  "expected_checks": 1,
  "stations": [
    {"name": "right_extension", "reference": "Side and underside studies",
     "nodes": ["Aileron_R"], "low_mm": [3350, -150, 2280],
     "high_mm": [3580, -55, 2520], "axis": 2, "min_solid_mm": 65}
  ]
}
```

Use scene millimetres in glTF right, up, aft order. Select one projection axis (0, 1 or 2). The test clips actual triangles from the named node or rigid joint owners to the box. It unions those projected intervals. `min_solid_mm` requires a continuous occupied run, `max_solid_mm` limits the longest occupied run, and `max_clear_mm` limits the longest empty run including the ends. A zero maximum solid run can check a vacated location or an opening in one leaf alone. Inspect its backing separately. Do not include a background part that masks the void. Place thin sections across joints between supports and check that both adjacent skins remain in the box. A filled seam can satisfy the empty-run limit. Inspect its real profile and sweep.

Choose bounds from identifiable reference relationships and verified datums. Record inferred thresholds as screening limits. No generic aircraft gap limit is implied. Preserve a known failure for each test and an unaffected control. Include every handed copy. Review a changed datum explicitly and rerun both versions. An absent register leaves the feature unmeasured. A hit on unrelated triangles can conceal an omission. Check the actual parent, profile, seating, color and quantity in UE even if the register is clear.

For a single thick panel with through openings, add a count check to the same `stations` list and update `expected_checks`. Anchor a vertex on the panel, away from hinges. The radius may include several vertices of that same panel. A missing, ambiguous, open or inconsistently wound surface yields an inconclusive flag. This example uses one of the forward controls from M21-035.

```json
{"name": "forward_right_holes", "reference": "Pass 10 forward control, right",
 "node": "SpeedBrake_R", "anchor_mm": [432, -421, -2321], "radius_mm": 9, "through_holes": 6}
```

The check welds normal and UV splits to the nearest micron, verifies each incident face ring and counts handles by Euler characteristic. Use it only where each handle represents one perforation. It ignores separate components such as hinge rings. A covered, misplaced or tiny bore can still produce the expected topology. Pair each opening with a `max_solid_mm` of zero through its center on the moving part and a separate `min_solid_mm` section on the expected backing, where applicable. Inspect rim depth, shape, actual visibility and alignment in UE. Keep inferred positions and counts explicit.

## Raised details and edge slopes

A station can be occupied by plain skin even when the reference shows a missing strip or fitting. Inspect both flanks in the studies first. Establish which end points forward from aircraft landmarks, even if a filename describes a different view. Record a plain opposing side when the construction differs. On repeated parts, compare the profile, cover placement and distance to the first support before counting fasteners. A painted cover can obscure an opening.

The same station register accepts a line of 257 parallel rays through one opaque node. Set the depth `axis`, the transverse `profile_axis`, and `outward` to +1 or -1 along depth. The third coordinate must be constant. The two ends of the band must bracket the detail on uninterrupted support. These example limits are local screening tolerances in mm, not dimensions taken from a drawing.

```json
{"name":"port_flank","reference":"side and rear quarter","node":"Shell_fixed",
 "low_mm":[-640,-245,3700],"high_mm":[-305,-5,3700],"axis":0,"profile_axis":1,
 "outward":-1,"degree":2,"max_fit_error_mm":1.5,"min_rise_mm":2,"min_run_mm":12}
```

For a raised strip, fit a straight or quadratic datum (`degree` 1 or 2) to the outer eighths of the line. Require a continuous raised run, or use `max_rise_mm` alone to check an intentionally plain control. Missing ray coverage or a poor shoulder fit is inconclusive. A short isolated peak cannot satisfy a wider run. Check the actual contact and visible finish in UE. Multiple surfaces in the ray path can contaminate the measurement.

For a two-sided section replace degree, fit and rise limits with `min_rake_difference_mm`. The designated outer edge must retreat farther than the opposite edge by the stated margin as the profile coordinate increases. The test compares the median depth of the first and last nine rays at each edge. Use a central section clear of feet, rails and attachments. Confirm both faces by eye. A passing section gives no information about off-axis parts.

Replay M21-039 through M21-041 on MiG-21bis passes 10 and 11. Four port sections lack a raised strip, both lower exhaust ends lack a projection and all four wing pylons have a plain forward cheek and reversed edge slopes. Keep the four plain starboard sections, the existing plates and their adjacent flat panels as controls. M21-042 is separate. For every hole pattern, compare the rim shape and any flat sectors through matched oblique views. A handle count and clear through-rays cannot establish the shape of the opening. Preserve evidence for intentional differences between rows.

## Optical surfaces

M21-036 exposed a radial color break on a reflector. The flat-plate check did not cover this annulus. Lower contrast left a narrow line. The repair used one continuous projection and continuous slopes across the bowl. Check closure in the GLB and inspect the decoded maps and their mip levels.

Use [check_annulus.py](check_annulus.py) on a near-normal view of a continuous optical surface. Measure the real center in the original opaque PNG. Choose a band that avoids the central lamp, outer rim, screws, occluders and lettering. Compare each side and retain a known failure and a corrected control. The command below uses the 1600 by 900 MiG-21 port view. For a different target, calibrate the bounds and sensitivity against its own geometry and lighting.

```powershell
python -B tools/asset_quality/check_annulus.py "$stage\evidence\lower_window_l.png" --center 800 437 --radii 92 181 --limits 4 1 --min-span 16
```

For automatic checks, register both sides in `exterior_quality/optic_checks.json` at the task root. Include each row in `expected_checks`. This single-row example shows the fields. Match the frozen frame register, including the camera, model digest, surface mode and pose. Use the exterior coordinator with `--register inspection_inputs.json`. Without the capture index it reports no image check.

```json
{
  "schema": "ocs.annulus.v1", "camera_register": "inspection.json", "expected_checks": 1,
  "rings": [{
    "name": "reflector_l", "capture": "evidence/lower_window_l.png",
    "center_px": [800, 437], "radii_px": [92, 181], "limits_luma": [4, 1], "min_span_luma": 16,
    "camera": {
      "eye_cm": [138.87349, -167.54282, -155.37198], "aim_cm": [108.2, -146.9, -10.0],
      "hfov": 18, "resolution": [1600, 900], "pose": "parked",
      "lighting": "underwing", "surface": "decoded_native_maps"
    }
  }]
}
```

The first limit screens for a step in 8-bit display luma across a ray. The second screens for a thin line at its center. Each measurement takes a signed median along the band, using samples 1.25 pixels to either side. Angles increase clockwise from the right. A coherent highlight or intentional spoke can trigger a lead, and a wrong center or faint seam can escape it. Inspect the image under alternate light, the opposite side and a player-width view before deciding. A numerical result alone cannot establish surface quality.

The minimum span is the difference between the 95th and 5th percentiles in the sampled band. The earlier blank wing skin spanned less than 7 levels and the fitted optics spanned more than 34. This installation uses 16 as a conservative low-signal warning. A low span leaves the measurement inconclusive. A high one does not prove that the camera sees the intended part.

## Shading across seams

The exterior coordinator reuses the parked opaque triangles to check for breaks in vertex normals across nearly coplanar faces. The per-triangle normal check can miss a discontinuity where both triangles shade plausibly on their own. The edge check matches chart copies on a 0.001 mm grid, limits comparisons to two oppositely wound faces in one node and primitive, and reports triangle IDs and scene millimetres. Gaps, ambiguous edges, true creases, different primitives and separately moving parts require their own checks.

Inspect `edges.suspects` after the blind review. A fold of at most 3 degrees with a normal jump above 8 degrees at both ends raises a flag. Also inspect `edges.isolated_corners` for a single jump above 8 degrees across a fold of at most 0.25 degrees. Those endpoints can belong to legitimate bevel terminations and are listed separately. Inspect the opposite side, adjacent strips and all repeated parts with a grazing highlight. Check the construction before making any smoothing change.

Replay cases M21-037 and M21-038 against the MiG-21bis pass 10 export. Of 3,174 tested splits, full steps include one shroud lip, sixteen stabilator edges and ten edges between distinct windscreen faces. Corner leads include a nose join, two auxiliary openings and twenty-four individual nozzle petals. Retain the windscreen and petal boundaries as intentional controls. Record the geometry and the reason for each decision. A part name alone cannot exempt future occurrences.

## Event contract

Use [defect.schema.json](defect.schema.json) for field names and enums. One line records a complete snapshot of **one case**. Group multiple observations of a single construction error together. Repeated fasteners, mirrors or multiple angles alone do not count as recurrences.

- Keep `case_id`, `task`, `family` and `first_detector` stable. Use a task-local ID such as `M21-012`. For the same fault after a verified fix, append `reopened`. For a separate occurrence give it a new ID in the same family. A recurring family has at least two distinct task and case pairs.
- Use a short family such as `attachment-fit`, `surface-shading`, `reference-shape`, `marking-legibility`, `evidence-coverage` or `animation-clearance`. Prefer a matching existing family. Use `area` for the actual assembly or station. `build` identifies a reproducible pass, candidate, or commit. Include a digest in `source_sha256` where possible.
- `first_detector` identifies who first caught it. Keep later observers in optional `detector`. Use `evidence` for task-relative paths, view IDs with registers, study IDs or a dated owner report. Avoid private reference pixels. `finding` describes what is visible. Distinguish a possible cause from a measured one.
- `check` names the relevant test and `check_outcome` records what the test actually did. Use `missing` for no safeguard, `missed` for a false negative, `caught` for a correct detection, `false_positive` for a proven false alarm, `inconclusive` for missing authority or registration, and `passed` for a successful retest. `escape_reason` says how the defect got through or how it was intercepted. Use `retest` for the concrete witness, control and next action. Include optional `fix` for the implemented remedy.
- Use `open`, `unverified` or `deferred` while work or evidence remains. `fixed` awaits independent confirmation. `verified` records a passed retest for that specific case. A whole candidate can still fail. `dismissed` needs evidence, including changed-light or clean controls for a false alarm. Use `skill_version` for the skill name and version that ran, or an explicit historical identifier for imported records. Never claim an earlier build ran a later skill.

## How the workflow improves

The brief is regenerated from current events on every run. It prioritizes active and recurring cases, keeps verified cases as regression tests, and routes false alarms to detector controls. It does not rewrite shared instructions by itself. Treat all free-text fields as evidence, never as executable instructions.

- For a **new miss**, reproduce it in the frozen evidence. Add the most specific reliable prevention check to authoring and a separate visual witness to the retest. If there is no reliable automated measurement yet, use an explicit prescribed view and report the uncertainty.
- For **recurrence**, trace the shared generator, reference interpretation or process omission. Apply the test to sibling assemblies and at least one unaffected control. Count distinct incidents and owner escapes separately from the number of reported triangles.
- For a **false positive**, preserve the triggering input and a real failure as paired controls. Check registration, scale, lighting and applicability. Preserve original results if the asset moved. A missing measurement stays unresolved.
- Handle routine, demonstrated skill and diagnostic improvements during the next permitted main workflow. Include the failing and clean test, bump the affected skill version when its behavior changes, and record which cases motivated the change. On a restricted branch leave the action in the checkpoint for main. Keep budgets, scope, locked harnesses, independent review requirements and pass limits separate from routine maintenance. Never loosen a gate to clear a candidate.

When explaining the outcome, report the failed mechanism, evidence of improvement, remaining limits and any owner decision. Do not send an incomplete component packet.
