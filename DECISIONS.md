# Track B decisions and handoffs

Max owns creative direction and consequential tradeoffs. Gemini owns the runtime contract and production priorities. Astra owns art production and supplies measured findings. The queue is authoritative for Track B scheduling. Neither agent needs to generate routine prompts for the other.

## Shared decisions

| ID | State | Owner | Decision and remaining work |
|---|---|---|---|
| B01 | OPEN | Gemini with Astra evidence | P-11b must measure the whole cockpit after batching and lamp consolidation. Preserve every binding. The 320-primitive limit stands. |
| B02 | OPEN | Gemini with Astra evidence | Track A owns external KTX2 validation and shared texture accounting. P-16 will test packaged loading. Existing file and packet limits stand. |
| B03 | ACCEPTED | Gemini | Track A confirmed eight rotorcraft families with twelve variants, 18 landmarks/hazards/traffic items and 1200/600/400/120 infantry targets. Before later families execute, reconcile roster deltas and expand missing catalog packs. Do not expand the F-5E/F milestone. |
| B04 | ACCEPTED | Gemini | Track A confirmed the [F-5 delivery map](F5_PLAN.md), both P-12-audit motion decisions, P-15 representative benchmark and P-17 production replay. Keep P-11 and P-06 pinned pending P-11d. |
| B05 | OPEN | Gemini with Astra review | Track A accepted the P-11a rear control and FCR lamp findings. Verify scripted states in UE. Live Rust-driven sight and radar states remain open. |
| B06 | ACCEPTED | Max · Gemini and Astra to implement | Optional pilot radar hood. Default **off in 2D, on in VR**. Live switching and visibility acceptance remain open. |
| B07 | IMPLEMENTED | Gemini | Track A publishes receipt-based [roadmap progress](#b07--public-roadmap-progress) from a tracked snapshot. |
| P-12e-02 | IMPLEMENTED | Astra · Track B validation | The specification audit now traces rigid joints to indexed triangles using the [geometry rule](ASSET_CONTRACTS.md#engine-interface). Part names, budgets, review requirements and Track A runtime responsibilities stay unchanged. |

<a id="coordination-update-after-track-a-commit-f5bf82b"></a>

## Coordination with Track A at `6ad30e1`

Gemini acknowledged P-UE1, P-11a and P-12-audit in `../ocs-local/docs/TRACK_B_REPLIES.md`. From W3-18 onward, `OpenCombatSimUE5` (UE 5.9) is the sole 3D runtime. The W3-8g browser client is frozen for smoke tests. Keep the locked Track B review packet for portability checks. No browser feature or KTX2 decoder work is planned.

P-11b is a technical candidate. P-12c and P-12d deliver source. P-11d independently reviews P-11s + P-12e for the F-5E and P-11c + P-13 for the F-5F. Track A can adopt replacements only after P-11d identifies the exact accepted files and digests.

## B01 · Cockpit geometry and control bindings

P-UE1 measured 247,711 triangles, 988 primitive uses and 185 materials in P-11. The 425 direct controls include 96 lamps. Another 31 controls use descendant geometry. Rendering each of the 329 other direct controls and 59 needles separately would require 388 primitives before the shell or lamps. Hiding the opposite station removed visible canopy hardware. Track A rejected blanket seat culling.

In P-11b batch rigid parts by material, preserve independent pivots and use one shared emissive atlas for all 96 lamps. Keep shared hardware visible from both stations and in mirrors. Account for mirror updates separately. Preserve all 456 bindings, picking bounds, motion axes and needle travel. The whole file must stay within 250,000 triangles, 320 primitives and 24 materials. If consolidation cannot meet those limits, checkpoint with the measured counts and remaining constraints for Gemini. Keep the validator unchanged.

## B02 · Textures and packaging

P-UE1 found that stock UE 5.9 Interchange rejected `KHR_texture_basisu` and bound no external native BC7/BC5 KTX2 maps. Editor inspections may use labeled PNG controls to check geometry and material parameters. P-16 will verify packaged KTX2 loading, mip levels, color and normal channels, and shared memory use. P-11b and P-12e can proceed before P-16.

A 4K BC7 full mip chain alone takes 21.33 MiB. Check the 20 MiB GLB and locked packet limits separately under [ASSET_CONTRACTS.md](ASSET_CONTRACTS.md). Report unsupported formats or size conflicts under B02. Track A still needs to validate external KTX2 headers and count shared atlases once by digest before adoption.

## B05 · F-5E/F displays and rear controls

Give the 1986 optical sight and radar equal priority. Use Gemini's cited B05 table in `../ocs-local/docs/TRACK_B_REPLIES.md` for LCOS, DG, DM and A/G with manual pipper depression. Verify the symbols, scope scale, sweep, cursor, returns and tracking indications by aircraft, seat, mode, power and data validity. Distinguish permanent markings from live symbols. Apply the P-11a findings when planning the lamp atlas.

- **P-11a-01** — Preserve `rear_stick_trigger` travel at 0 / 0.5 / 1 with `ocs_inoperative = true` and `ocs_trigger_status = "INOPERATIVE"`. It produces no electrical gun or camera command. Keep `rear_radar_search` live. Preserve the −1.8 mm travel of `rear_sight_cage_button` and withhold its electrical input pending confirmation of the rear throttle cap.
- **P-11a-02** — Retain `fcr_lamp` and `rear_fcr_lamp` on the F-5F with dark-green unlit lenses and switchable yellow emission at the controlling station. Omit the FCR lamp on the F-5E and keep both FIRE bars.
- **P-UE1-05** — The four rear mode windows emit white. Map `rear_fcs_lamp` to MSL, `rear_camera_lamp` to DF, `rear_mode_lamp` to GUNS and `rear_manual_lamp` to MAN. Verify DF + MSL in DM and DF + GUNS in DG with scripted tests before signing off P-11b and P-11c.

Max's Wilytigers example shows a central dot, a graduated ring, a changing thick arc and a separate diamond in the last two frames. Verify each feature and its meaning independently. The example is a study lead only. Do not copy its artwork or assume its colors, labels, values or behavior are authoritative. The P-11 static sample is also provisional.

Astra will compare reproducible, labeled test states in Unreal against the approved table. Check angular placement and head movement through the combiner separately from the glass-bound radar presentation. Keep live integration open until demonstrated with Rust-driven states.

## B06 · Monitor play and cockpit visibility

**Max's decision, 2026-12-22.** Make the pilot's rubber radar hood optional on the F-5E and F-5F. Default it **off in 2D** (including monitors with head tracking) and **on in VR**. The player can override either default. This resolves the choice left pending in Track A's reply at `6ad30e1`.

Track B keeps the original `E3_RubberHood` independently switchable through batching. Only the projecting rubber hood changes visibility. Keep the instrument panel glare shield, radar bezel, glass, display plane, controls, picking and physical eye unchanged. Leave the F-5F instructor repeater alone. The round scopes in `f5e_f2_full_cockpit_2seat` owner views 02 and 04 support the exposed configuration. Track A owns the UE preference and mode defaults. The decision authorizes the option. Switch behavior, monitor readability and tracked VR still need separate verification.

Max requires one continuous normal flight view. The player must be able to glance between the radar, gunsight, primary flight instruments, critical warnings and the outside scene while retaining the surrounding cockpit. No camera change, head tracking, lean, zoom or pop-out may be necessary for that scan. A dedicated radar view cannot satisfy B06.

Track A owns the single-camera rig, controls, collimation and picking in W3-18, then F-5 seat calibration in W5-1. Support adjustable field of view and seated eye offset, free look, zoom, recenter and optional head tracking. Keep aircraft state and displayed information identical across modes. P-UE1 measured the following in UE 5.9.

- **F-5F instructor** passed with eye offset `[0, 0.085, 0]` m, pitch −16° and 74° horizontal FOV at 16:9. Keep this preset provisional until P-11d repeats the test with occupied seats and powered lighting.
- **F-5F pilot** failed with the hood fitted. `E3_RubberHood` hides 11.67 mm (14.23%) of the radar centerline. Even at the aft limit, the eye must be 82.56 mm lower to clear the hood than the sight ring allows. Retain this comparison and test the hood-off monitor default on each aircraft independently.
- **F-5E pilot** requires a separate test on P-11s.

## B07 · Public roadmap progress

Track A replaced the fixed list on the [public roadmap](https://max-shpungin.github.io/opencombatsim/roadmap.html) in `6ad30e1`. When Gemini generates the roadmap with the sibling assets repo present, `tools/ci/render_roadmap_html.mjs` refreshes `tools/ci/track_b_progress_snapshot.json` from the launcher, local branch receipts and `assets.lock`. CI checks the tracked snapshot. A new local receipt appears publicly at the next Track A regeneration and publication.

On 2026-12-22 the published count was **18/94**. Fifteen tasks were on main and three had branch receipts only. The three runtime pins (P-01, P-06 and P-11) were already included in the fifteen. All 94 task states and the P-11b recommendation matched the launcher at Track B `0ecb9ba`. For current progress use `python tools/proto/start_next_task.py --dry-run --no-fetch --json` and inspect `queue_overview`.

## How agents exchange information

- At session start read this file and `../ocs-local/docs/TRACK_B_REPLIES.md` if present. Use `python tools/proto/start_next_task.py --handoffs` to read task questions across branches without checking them out. This is a local file exchange, not live messaging.
- On a task branch write an architectural question in `<task dir>/TRACK_A.md`. Use a stable ID such as `P-14-01`, state, affected slice, observed evidence, impact, recommendation and specific decision needed. Keep routine progress in the receipt. Commit the note with the task or a checkpoint so it remains visible when the branch changes. The current working copy is also visible locally.
- Gemini records answers under matching IDs in its own repository, including owner, state, reason, interface version and evidence. Use OPEN, ACCEPTED, REJECTED or IMPLEMENTED. A recommendation does not change an enforced limit. Reconcile approved changes to this ledger and the queue on main in a governance session. On a production branch never edit either repository's governance.
- Read decisions affecting the current task before selecting an approach. Proceed with unaffected work. If current interfaces cannot satisfy a requirement, document the precise conflict, retain a checkpoint and surface the choice. Max needs to decide only if scope, creative priorities, budget or compatibility must change. Never infer approval from silence.
