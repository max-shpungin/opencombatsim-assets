# Track B delivery contract

Read this with [AGENTS](AGENTS.md), [art direction](ART_DIRECTION.md), the selected queue entry and its source inventory. The budget matrix and Track A SDK remain binding until a recorded decision changes both. The art assessment is a separate gate. Preserve the in-game experience when the two conflict and report the conflict before claiming success.

## Engine interface

- Deliver original reproducible glTF 2.0 in meters, with the mandatory copyright string, compatible handedness, winding, pivots and scale. Preserve station datums and named sockets across levels. Test the imported bounds and axes, including glTF meters to UE centimeters. Scripts and C++ carry the license notices in AGENTS.
- Use the exact assigned `quality_tier` and `asset_class`. Each independently loaded variant or state gets a manifest. Define the accounting unit for a module, vehicle or state before production. Name the concrete members of collective kit entries in SOURCES and map all manifests to their queue member. Never substitute a proxy for a required production asset.
- The sibling SDK in `../ocs-local/crates/ocs-sdk/src/cockpit_gltf.rs` governs per-level primitive limits, materials, texture counts and file sizes. Supply each level from 0 through the last budget column. The primary GLB is LOD0. In `[[lods]]` list remaining levels with distinct files. Include strictly decreasing positive `lod_screen_sizes` for multi-level assets and test the transitions. Capture the 90% warning and explain it. Budget is a ceiling, never a target.
- Use linear ORM and +Y normal maps. Verify orientation after UE import. Match texture density to the inspected surface, unique text and asymmetric wear. Identify shared atlases by file and hash. Report packaged bytes, resident mips and reuse separately. Preserve exact hover, pick, press and travel behavior through batching. Never drop nodes to fit a limit.
- Cockpits retain all required `ocs_control_id`, seat, kind, sound, axis, range and detent data, named displays and independent moving geometry. Confirm full travel, unpowered, dim and lit states using one shared emissive lamp atlas. The scoped control lists are minimum automated checks. F-16C partial assemblies use the scoped checks until P-50f and P-50 validate the full pack. Prove seat visibility and whole-file counts separately.
- Aircraft retain the correct `PilotSocket_*`, `ocs_part` surfaces, gear, doors, rotors and ISM store interfaces. Check attachment and movement at each applicable LOD. Crew, weapons, structures, ground vehicles and vegetation follow their category contracts, including destruction, thermal, seasonal and deployment states. Review a same-scale lineup of every family in UE.
- A required part or control must have geometry of its own or in its descendants. For `articulated_structural` parts in rigid batches, trace the active mesh instance through its skin to the joint. Require an indexed triangle with nonzero area and full weight on that joint at all three corners. The check reads dense embedded positions, indices, `JOINTS_0` and `WEIGHTS_0`. A name, unused vertices, padding or membership in a skin alone cannot prove geometry. Interactive controls and static details retain their existing mesh checks. Verify actual motion separately in UE.
- UE 5.9 editor import, packaged runtime and tracked VR are distinct tests. Use `tools/proto/ue5_env.py` and the supported UnrealEditor-Cmd, Build or RunUAT entry points. Never invoke UnrealBuildTool directly. Record hardware, versions, render path, camera, lighting, state, timings and measurement limits where relevant. A screenshot cannot establish runtime speed.

## Candidate and evidence

For F-5 rows the queue's `stage` and [F5_PLAN.md](F5_PLAN.md) define exactly what a receipt accepts. Baseline, audit, source and acceptance rows use the UE report format. Supply each named `measurements` entry and retain the cited UE frames. Only candidate rows enter the family selection. The technical cockpit still requires the full manifest checks. No stage changes the Rust ceilings.

Use a nonempty JSON object per named measurement. Include `TRACK_A.md` for the baseline and family review. A baseline may report a measured failure. Family acceptance requires an `integration_review` and a `"verdict": "pass"` in every required measurement, including both aircraft and the monitor test. The finisher rechecks the four candidate reviews and file digests against their receipts. Cockpit manifests must match the queue's `seat_count` and `required_display_materials`.

All paths below are relative to the selected task directory. Keep only a small reproducible set of original UE images in `evidence/`. Store private reference studies and larger intermediate sweeps under ignored `_renders/`. Document camera presets or a rerun command. Confirm a clean import of this export and freeze the file digests before review. Changed inputs require affected checks to run again.

1. **Production assets** require `SOURCES.md`, root `asset_manifest.toml`, any further `<member>/asset_manifest.toml`, candidate GLBs, maps and source. Cite source IDs and the exact geometry, control or configuration each supports. Run `..\ocs-local\target\release\ocs-runner.exe check-asset --manifest <path>` on **each** manifest. The finisher repeats these checks.
2. **Asset portability** requires one locked packet. From the repo root run the printed command, with `--manifest <dir>/asset_manifest.toml --require-ue5 --ue5-shot <dir>/evidence/ue5.png --out <dir>/review_packet.html`. Use the installed master as primary. Keep the packet within 20 MiB. Never replace an oversize candidate with unrelated geometry. Escalate an unsupported format or packet limit via B02. Keep the UE family lineup separately reproducible.
3. **UE experiments** use the named JSON report in the queue, UE evidence and independent review. No dummy manifest or browser packet. Provide three nonempty JSON objects named `inputs` (assets and hashes), `settings` (rerun command, environment and controls) and `measurements` (samples and results). Give limitations and a recommendation. An experiment can be accepted with a measured negative result. A missing run remains unverified.
4. **Every delivery** requires `production_review.json`. Store the exact queue ID, number of passes actually used, scope decision, review observations, limitations, method and evidence. Use relative forward-slash paths and lowercase SHA-256 of the actual file bytes. Include each reviewed GLB and UE PNG, with `evidence/ue5.png` as the representative frame. Include map hashes when external. Use `python tools/proto/finish_task.py --id <ID> --summary "<summary>" --dry-run` to test the candidate. No skipped validator, partial reference waiver or receipt for failed art. The checks verify evidence structure and candidate identity. Reviewers determine visual truth.

### Record fields

| JSON field | Required value |
|---|---|
| task_id, passes, decision | Queue ID, integer within the cap, and `accepted` for completion |
| independent_review | Reviewer role, frozen views inspected, actual criticism and disposition or retest |
| integration_review | Separate review of bindings, import and runtime limitations, mandatory for hero work |
| ue_method, limitations | How to reproduce the UE run and what remains unproven |
| ue_captures, sha256 | List of PNG paths and a dictionary mapping relative paths to candidate digests |
| findings | List, possibly empty. Each has observation and status. Accepted entries require evidence. Deferred entries require required=false, impact, owner and next_action. Keep open required items in CHECKPOINT.md. |
| result | Experiments only. Measured answer and implications for the project |
| checks | Assets only. Map each of the ten ART_DIRECTION keys to a specific observation, or a justified explanation of inapplicability |
| members | Assets only. Map each exact queue inventory label to an object with a manifests list and observation describing that member's visual evidence |

The recorded ID, evidence and findings flow into RECEIPT.json. A completed receipt authorizes dependent work in this repository. Gemini decides Track A adoption and pins the approved bytes in assets.lock. A task receipt never grants general shipping or training approval.

## Local branch lifecycle

Start on clean main. The launcher selects the newer linear main and refuses divergent histories. Completed historical rows already reside on main. Production dependencies come from integrated receipts or local and remote task branches with accepted records. Existing incomplete branches are preserved. P-12c uses `proto/p-12c-production` to avoid the historical working branch. For a resume, inspect the branch, prerequisite merge history, status and checkpoint before continuing. When a merge is interrupted, complete or resolve that prerequisite before modeling. Never force a checkout. Return to main once the work is committed and clean. Governance and Track A integration are separate operations.
