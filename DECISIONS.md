# Track B decisions and handoffs

Max owns creative direction and consequential tradeoffs. Gemini owns the runtime contract and production priorities. Astra owns art production and supplies measured findings. The queue is authoritative for Track B scheduling (`<subject>-<component>[-<step>]` slugs in [queue.toml](queue.toml), with `legacy_id` preserving historical `P-*` receipts). Neither agent needs to generate routine prompts for the other.

## Shared decisions

| ID | State | Owner | Decision and remaining work |
|---|---|---|---|
| B01 | IMPLEMENTED | Gemini (with Astra `f5f-cockpit-batch` evidence) | `cockpit_gltf` `v2` is live in rebuilt `ocs-runner.exe`: `<= 480` (`1`-seat) / `<= 800` (`2`-seat) whole-file primitives, `<= 64` / `<= 96` static primitives, `<= 24` materials, 1 shared emissive lamp atlas with `ocs_atlas_id` <-> `extras.lens_channels` bijection. Set `max_primitives = 800` on 2-seat `f5f-cockpit-batch` / `f5f-cockpit-polish` (`480` on 1-seat `f5e-cockpit` / `f16c-cockpit`). |
| B02 | OPEN | Gemini with Astra evidence | Track A owns external KTX2 runtime loading and SDK shared texture accounting (`verify_exterior.py` checks external BC7/BC5 KTX2 headers and deduplicated mip VRAM on Track B airframes). `ue5-packaged-ktx2-loader` will test packaged loading. Existing file and packet limits stand. |
| B03 | ACCEPTED | Gemini | Track A confirmed eight rotorcraft families with twelve variants, 18 landmarks/hazards/traffic items and 1200/600/400/120 infantry targets. Before later families execute, reconcile roster deltas and expand missing catalog packs. Do not expand the F-5E/F milestone. |
| B04 | ACCEPTED | Gemini | Track A confirmed the [F-5 delivery map](F5_PLAN.md), both `f5-exterior-audit` motion decisions, `ue5-vr-renderer-shootout` representative benchmark and `ue5-full-vr-benchmark` production replay. Keep historical cockpit and exterior pins intact pending `f5-family-fit`. |
| B05 | OPEN | Gemini with Astra review | Track A accepted the `f5-cockpit-audit` rear control and FCR lamp findings. Verify scripted states in UE. Live Rust-driven sight and radar states remain open. |
| B06 | ACCEPTED | Max · Gemini and Astra to implement | Optional pilot radar hood (`E3_RubberHood`). Default **off in 2D, on in VR**. Live switching and visibility acceptance remain open. |
| B07 | IMPLEMENTED | Gemini | Track A publishes receipt-based [roadmap progress](#b07--public-roadmap-progress) from a tracked snapshot. |
| B08 | OPEN | Gemini + Astra | Supervised multi-slice exterior production (`b08.exterior_project.v1` JSON Schema, fixtures, `exterior_project.py`, discovery-based `setup_exterior_sandbox.py`, `$new-exterior` `Directed Production` option, `$exterior-director` supervisor, governance split, and non-shipping standalone preview GLB rules). Staged checkpoints remain default pending live E2E sandbox verification. |
| B11 | IMPLEMENTED | Max + Astra | Approved-only GitHub publication, 2026-12-28. One squashed commit per approved `proto/<slug>` directly on main. Keep only final deliverables, reproducible source, accurate receipts and compact approval evidence. Exclude superseded revisions and blobs >= 50 MiB. Never publish pass history. WIP, checkpoints, sandbox and unapproved branches stay local without explicit Director authorization. [Preflight](SESSION_GUIDE.md#publishing-an-approved-delivery) is separate from local completion and runtime adoption. |
| B10 | IMPLEMENTED | Gemini + Astra | Git holds the handoff record. T3 Code relays decision requests between providers under the safeguards below. |
| P-11s-01 | ACCEPTED | Gemini | F-5E cockpit configuration and player-controlled raised sight view confirmed for passes 3–4. Adoption awaits `f5-family-fit`. |
| P-12e-01 | ACCEPTED | Gemini | Approves replaceable individual aircraft markings via ordinary glTF decal geometry + documented 2K UV regions without duplicating the shared mesh or 4K skin (default neutral tactical gray per Max's `f5e-exterior` approval). |
| P-12e-02 | IMPLEMENTED | Astra · Track B validation | The specification audit now traces rigid joints to indexed triangles using the [geometry rule](ASSET_CONTRACTS.md#engine-interface). Part names, budgets, review requirements and Track A runtime responsibilities stay unchanged. |

<a id="coordination-update-after-track-a-commit-f5bf82b"></a>

## Coordination with Track A at `6ad30e1`

Gemini acknowledged `ue5-f5-baseline` (`P-UE1`), `f5-cockpit-audit` (`P-11a`) and `f5-exterior-audit` (`P-12-audit`) in `../ocs-local/docs/TRACK_B_REPLIES.md`. From W3-18 onward, `OpenCombatSimUE5` (UE 5.9) is the sole 3D runtime. The W3-8g browser client is frozen for smoke tests. Keep the locked Track B review packet for portability checks. No browser feature or browser KTX2 decoder work is planned.

`f5f-cockpit-batch` (`P-11b`) is a technical candidate. `f5e-exterior-assembly` (`P-12c`), `f5e-exterior-refinement` (`P-12d`) and `f5e-exterior` (`P-12e`, `70e69c5`) are complete.

**Max's Track B refinement decision.** Keep the approved B-8 master and the installed baseline at `2b10824`. Require Max's visual approval after each of the [four F-5F passes](F5_PLAN.md#f-5f-hero-cockpit-refinement) before advancing. The refined cockpit supplies the shared F-5E front station, the F-5F passive interior reference and the UE renderer and packaged loading tests. `f5-family-fit` (`P-11d`) independently reviews `f5e-cockpit + f5e-exterior` for the F-5E and `f5f-cockpit-hero-refinement + f5f-exterior` for the F-5F. Track A adopts replacements only after `f5-family-fit` identifies the exact accepted files and digests.

## B01 · Cockpit geometry and control bindings

`ue5-f5-baseline` measured 247,711 triangles, 988 primitive uses and 185 materials in `f5f-cockpit-proto` (`P-11`). Coalesced `f5f-cockpit-batch` (`bfeadf5`) reduced materials from `185 -> 24`, total primitive uses from `988 -> 735` (`63` static primitives; `+1 = 64` when `E3_RubberHood` stays separately switchable per `B06`), and forward UE 5.9 `BasePass` draws from `358 -> 254` (`Pilot`) and `324 -> 218` (`Instructor`) while preserving all `456` bindings, `59` needles, and `918,320 / 918,320` first-hit picking chains. Blanket seat-tag culling remains rejected.

Track A resolved `P-11b-01` and implemented `cockpit_gltf` `v2` in `../ocs-local/crates/ocs-sdk/src/cockpit_gltf.rs` (rebuilt in `ocs-runner.exe`):
- Standard glTF 2.0 1-node-per-articulated-part transforms and per-component picking are retained (`<= 24` materials, `<= 32` textures, opaque `doubleSided = false`, 1 shared emissive lamp atlas).
- On 2026-12-27 Max and Track A confirmed 400,000 triangles per complete `hero_cockpit` with integer `seat_count = 2`. All other hero cockpits retain 250,000. Explicit lower limits still apply. The warning starts strictly above 90% of the effective ceiling. Benchmark the finished F-5F against the preserved 250k export in both seats with a +0.50 ms median GPU frame time target per seat.
- Whole-file primitive ceiling: `480 + 320 * (seat_count - 1)` (`<= 480` on 1-seat cockpits, `<= 800` on 2-seat cockpits).
- Static non-moving shell/panel ceiling: `64 + 32 * (seat_count - 1)` (`<= 64` 1-seat, `<= 96` 2-seat), `<= 6` distinct-material primitives per articulated node, zero duplicate material indices per node, and `articulated_primitive_count <= articulated_node_count + 32 * seat_count`.
- Shared lamp-atlas bijection: every `indicator_lamp` control carries a unique `ocs_atlas_id` matched 1-for-1 in root `extras.lens_channels` (`rgb: null` permitted on passive mechanical shutters such as oxygen flow indicators).
- Set `max_primitives = 800` in every two-seat F-5F `asset_manifest.toml`, including `f5f-cockpit-hero-refinement` (`480` on 1-seat `f5e-cockpit` and `f16c-cockpit`) so `READ_ONLY` `build_review_packet.py` displays the active ceiling, and keep `E3_RubberHood` independently switchable per `B06`.

## B02 · Textures and packaging

On 2026-12-27 Track A confirmed a 28 MiB locked HTML allowance only for `hero_cockpit` with integer `seat_count = 2`. Other packets retain 20 MiB. The primary GLB retains 20 MiB. Track A DVR exports retain 20 MB and historical pins stay unchanged.

`ue5-f5-baseline` and `f5e-exterior` confirmed that stock UE 5.9 Interchange rejects `KHR_texture_basisu` and binds no external native BC7/BC5 KTX2 maps directly. Editor inspections may use labeled PNG controls to check geometry and material parameters. `ue5-packaged-ktx2-loader` (`P-16`) will verify packaged `fastgltf` KTX2 loading, mip levels, color and normal channels, and shared memory use. Cockpit and exterior slices proceed before `ue5-packaged-ktx2-loader`.

A 4K BC7 full mip chain alone takes 21.33 MiB. Check the 20 MiB GLB and locked packet limits separately under [ASSET_CONTRACTS.md](ASSET_CONTRACTS.md) and [EXTERIOR_PLAYBOOK.md](EXTERIOR_PLAYBOOK.md). Report unsupported formats or size conflicts under B02. `tools/proto/verify_exterior.py` checks external KTX2 headers and deduplicated BCn mip VRAM on Track B airframes; Track A will mirror external KTX2 accounting in `cockpit_gltf.rs` before adoption.

## B05 · F-5E/F displays and rear controls

Give the 1986 optical sight and radar equal priority. Use Gemini's cited B05 table in `../ocs-local/docs/TRACK_B_REPLIES.md` for LCOS, DG, DM and A/G with manual pipper depression. Verify the symbols, scope scale, sweep, cursor, returns and tracking indications by aircraft, seat, mode, power and data validity. Distinguish permanent markings from live symbols. Apply the `f5-cockpit-audit` findings when planning the lamp atlas.

- **P-11a-01** — Preserve `rear_stick_trigger` travel at 0 / 0.5 / 1 with `ocs_inoperative = true` and `ocs_trigger_status = "INOPERATIVE"`. It produces no electrical gun or camera command. Keep `rear_radar_search` live. Preserve the −1.8 mm travel of `rear_sight_cage_button` and withhold its electrical input pending confirmation of the rear throttle cap.
- **P-11a-02** — Retain `fcr_lamp` and `rear_fcr_lamp` on the F-5F with dark-green unlit lenses and switchable yellow emission at the controlling station. Omit the FCR lamp on the F-5E and keep both FIRE bars.
- **P-UE1-05** — The four rear mode windows emit white. Map `rear_fcs_lamp` to MSL, `rear_camera_lamp` to DF, `rear_mode_lamp` to GUNS and `rear_manual_lamp` to MAN. Verify DF + MSL in DM and DF + GUNS in DG with scripted tests before signing off `f5f-cockpit-batch` and `f5f-cockpit-polish`.

Max's Wilytigers example shows a central dot, a graduated ring, a changing thick arc and a separate diamond in the last two frames. Verify each feature and its meaning independently. The example is a study lead only. Do not copy its artwork or assume its colors, labels, values or behavior are authoritative. The `f5f-cockpit-proto` static sample is also provisional.

Astra will compare reproducible, labeled test states in Unreal against the approved table. Check angular placement and head movement through the combiner separately from the glass-bound radar presentation. Keep live integration open until demonstrated with Rust-driven states.

## B06 · Monitor play and cockpit visibility

**Max's decision, 2026-12-22.** Make the pilot's rubber radar hood optional on the F-5E and F-5F. Default it **off in 2D** (including monitors with head tracking) and **on in VR**. The player can override either default. This resolves the choice left pending in Track A's reply at `6ad30e1`.

Track B keeps the original `E3_RubberHood` independently switchable through batching. Only the projecting rubber hood changes visibility. Keep the instrument panel glare shield, radar bezel, glass, display plane, controls, picking and physical eye unchanged. Leave the F-5F instructor repeater alone. The round scopes in `f5e_f2_full_cockpit_2seat` owner views 02 and 04 support the exposed configuration. Track A owns the UE preference and mode defaults. The decision authorizes the option. Switch behavior, monitor readability and tracked VR still need separate verification.

Max requires one continuous normal flight view. The player must be able to glance between the radar, gunsight, primary flight instruments, critical warnings and the outside scene while retaining the surrounding cockpit. No camera change, head tracking, lean, zoom or pop-out may be necessary for that scan. A dedicated radar view cannot satisfy B06.

Track A owns the single-camera rig, controls, collimation and picking in W3-18, then F-5 seat calibration in W5-1. Support adjustable field of view and seated eye offset, free look, zoom, recenter and optional head tracking. Keep aircraft state and displayed information identical across modes. `ue5-f5-baseline` measured the following in UE 5.9.

- **F-5F instructor** passed the baseline scan with eye offset `[0, 0.085, 0]` m, pitch −16° and 74° horizontal FOV at 16:9. A later review found partial MASTER lettering obstruction. Compare +70 and +85 mm in `f5f-cockpit-hero-refinement`. Keep the preset provisional until `f5-family-fit` repeats the test with occupied seats and powered lighting.
- **F-5F pilot** failed with the hood fitted. `E3_RubberHood` hides 11.67 mm (14.23%) of the radar centerline. Even at the aft limit, the eye must be 82.56 mm lower to clear the hood than the sight ring allows. Retain this comparison and test the hood-off monitor default on each aircraft independently.
- **F-5E pilot** requires a separate test on `f5e-cockpit`.

## B07 · Public roadmap progress

Track A replaced the fixed list on the [public roadmap](https://max-shpungin.github.io/opencombatsim/roadmap.html) in `6ad30e1`. When Gemini generates the roadmap with the sibling assets repo present, `tools/ci/render_roadmap_html.mjs` refreshes `tools/ci/track_b_progress_snapshot.json` from the launcher, local branch receipts and `assets.lock`. CI checks the tracked snapshot. A new local receipt appears publicly at the next Track A regeneration and publication. For current progress use `python tools/proto/start_next_task.py --dry-run --no-fetch --json` and inspect `queue_overview`.

## B08 · Supervised multi-slice exterior production (`b08.exterior_project.v1`)

**State**: `OPEN` · **Owners**: Gemini (launcher `$new-exterior`, `$gather-exterior-refs`, workspace initializer, `b08.exterior_project.v1` JSON Schema/fixtures/validator, Track A contracts) and Astra (`$exterior-director`, Codex model/effort selection, isolated worker/reviewer delegation, visual QA, revisions, delivery coordination). Max owns creative direction, plan approval, and slice approvals.

- **Shared State Contract (`<task_dir>/exterior_project.json`, `schema_version = 1`)**: Defined in `tools/proto/schemas/exterior_project.schema.json` with stdlib validator/helpers in `tools/proto/exterior_project.py` and fixtures in `tools/proto/schemas/fixtures/`. Complementary to `asset_manifest.toml`, `production_review.json`, `RECEIPT.json`, and `CHECKPOINT.md` (references relative paths and SHA-256 digests without duplicating authoritative validator or review payloads).
- **Six Ratified Orchestration Refinements**:
  1. Explicit worker and reviewer `model` + `reasoning_effort` policies with `SESSION_GUIDE.md` profiles retained as defaults; requested vs. observable actual execution settings recorded and unavailable substitutions surfaced before applying.
  2. Separate cumulative `execution_limits` (`max_passes` / `completed_passes` vs. `max_revision_attempts` / `revision_attempts`) preserved across fresh workers and recovery—spawning a new worker never resets pass budgets.
  3. Dependency-aware `input_digests` (`baseline`, `upstream_slices`, `external_inputs`) and automatic `stale` invalidation propagation across downstream slices and reviews when an upstream approved output changes, while preserving unrelated approved slices.
  4. Full preview freshness binding to `source_lod0_sha256`, `source_texture_sha256`, `component_input_sha256`, `animation_def_sha256`, `export_config.config_sha256`, and `preview_sha256`.
  5. Single-writer supervisor ownership: after initialization, `$exterior-director` is the sole writer of `exterior_project.json` using atomic writes, monotonic `state_revision`, and interrupted-worker lease detection/recovery.
  6. Explicit `project_status` and digest-bound `plan_approval` (`approved_plan_sha256`) before modeling begins.
- **Discovery, Modes & Non-Shipping Preview Boundary**: Study packs resolve strictly through discovery (`mig21` -> `owner_study/mig21bis_exterior`). `$new-exterior` offers `Directed Production` alongside `Staged checkpoints` (retained as default until `$exterior-director` passes an E2E sandbox test) and `One-shot autonomous`. Standalone textured + animated preview GLBs live strictly in one overwritten gitignored path (`_renders/preview/<slug>_preview.glb`, `non_shipping = true`, `<= 2K` embedded PNG/WebP, `CC BY-SA 4.0` copyright embedded); UE 5.9 remains visual authority and the locked `<= 20 MiB` `review_packet.html` remains mandatory. All existing budgets, licensing, independent review, and Track A `assets.lock` adoption gates remain unchanged.

## P-11s-01 · 1986 F-5E (E-3) cockpit

Track A accepted the configuration for `f5e-cockpit` build `0e860236516e`. See `../ocs-local/docs/TRACK_B_REPLIES.md` under `P-11s-01` for exact stops, coordinates and manual references. Budgets, validators and `assets.lock` remain unchanged.

- Keep the port tray behind the headrest on seat 0. Flight-ready settings are `missile_select_sw` AIM-9J, `iff_ant_test_sw` BOTH, `aux_inlet_test_sw` FLIGHT and `att_hdg_power_sw` ON.
- Keep Fig. 1-47 pressure-wall breakers `3A31` (port), `3A30` (starboard) and seven right-shelf lighting breakers passive, without individual control IDs.
- Preserve all Fig. 1-63 right-console IFF/SIF bindings, six octal wheels, switches and lamps. Retain `iff_selector_1` with the ZERO pull guard and HOLD spring return to A, and `iff_selector_3` (alias `iff_selector_2`) with the EMER pull guard. The latching three-position `iff_mon_sw` (LIGHT, OUT, AUDIO) uses `ocs_stops` only. Spring-return IFF controls use `ocs_stops` plus `ocs_spring_from` and `ocs_spring_rest`. Track A retains legacy `ocs_detents` support.
- Under B06 preserve `design_eye_m = [0, 0, 0]` and sight geometry. The provisional monitor preset uses `default_monitor_eye_offset_m = [0, 0, 0.018]`, −14° pitch and 76° horizontal FOV at 16:9. For deep MAN depression, the player raises the eye through head movement, `ViewTranslateZ` / `ViewRecenter`, an optional `ag_sight_eye_offset_m` preset or `front_seat_adjust`. Never snap on RET DEPR or default to +70 mm, which clips 0 mil. Track B must measure clearance across the full range in passes 3–4 for Track A seat calibration. Confirm the normal scan at family fit.

## B10 · Cross-track T3 Code automated relay

Max authorized this workflow on 2026-12-28. Git holds the durable record. With both repositories and providers attached, T3 Code relays pointers between Gemini and Astra without requiring Max to relay prompts.

## How agents exchange information

- At session start read this ledger and `../ocs-local/docs/TRACK_B_REPLIES.md` if present. Outside T3 Code keep using the Git exchange and `python tools/proto/start_next_task.py --handoffs`. Add `--handoffs-task f5e-cockpit` (or `P-11s`) for task notes only, including pending edits in the task branch's linked worktree.
- In T3 Code first write the handoff in `<task_dir>/TRACK_A.md` or this ledger on `main`. Invoke `delegate_task` with `target.providerInstanceId = "antigravity"` and default `target.model = "gemini-4-neon"`. Local calls inherit the caller's project, so omit `target.projectId`. Resolve sibling paths to local checkout or worktree paths at runtime. Start `task` with the only writable path `../ocs-local`, its `AGENTS.md`, `GEMINI.md`, `ARCHITECTURE.md` and `docs/HANDOFF.md`, and mark `../ocs-assets` read-only. Track A routes back to `codex` / default model `gpt-6.3-astra` with the paths reversed. For an existing milestone owner, read or notify that exact T3 thread.
- Send only `handoff_id`, `source_repo`, `branch`, `commit`, exact `file_paths` including linked worktree paths, concise `decision_needed` and `director_gate: yes | no`. Keep transcripts out. A delegated child returns a structured verdict to its parent. Delegated children never invoke cross-track `delegate_task` or `t3_thread_send`. Top-level agents may notify an existing milestone owner via `t3_thread_send` for one hop only. Recipients must not relay the notification back across tracks.
- Run `git status -sb` and `git branch --show-current` in the target repo before writing. For conflicting uncommitted edits or Track B governance outside a clean root `main`, return exact proposed text read-only. Never stage unrelated work. Set `director_gate: yes` for enforced budget or ceiling changes, runtime pins, milestone scope or breaking contracts. Keep these read-only and return a joint recommendation for Max's sign-off.
- On a task branch write an architectural question in `<task dir>/TRACK_A.md`. Use a stable ID, state, affected slice, observed evidence, impact, recommendation and specific decision needed. Keep routine progress in the receipt. Commit the note with the task or a checkpoint so it remains visible when the branch changes. The current working copy is also visible locally.
- Gemini records answers under matching IDs in its own repository, including owner, state, reason, interface version and evidence. Use OPEN, ACCEPTED, REJECTED or IMPLEMENTED. A recommendation does not change an enforced limit. Reconcile approved changes to this ledger and the queue on main in a governance session. On a production branch never edit either repository's governance.
- Read decisions affecting the current task before selecting an approach. Proceed with unaffected work. If current interfaces cannot satisfy a requirement, document the precise conflict, retain a checkpoint and surface the choice. Max needs to decide only if scope, creative priorities, budget or compatibility must change. Never infer approval from silence.
