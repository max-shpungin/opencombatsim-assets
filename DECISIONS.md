# Track B decisions and handoffs

Max owns creative direction and consequential tradeoffs. Gemini owns the runtime contract and production priorities. Astra owns art production and supplies measured findings. The queue is authoritative for Track B scheduling. Neither agent needs to generate routine prompts for the other.

## Shared decisions

| ID | State | Owner | Question and recommended next action |
|---|---|---|---|
| B01 | OPEN | Gemini with Astra evidence | P-11 has 456 controls, 425 with direct meshes including 96 lamps. Even 329 non-lamp nodes exceed 320 primitives at one per node. P-UE1 should measure total and visible cost separately. Decide whether to support seat-specific batching, splitting or revised accounting. Preserve all bindings and retain the existing gate until agreed. |
| B02 | OPEN | Gemini with Astra evidence | Prove the BC7/BC5 KTX2 path, texture sharing and file accounting in UE. One raw 4K BC7 full mip chain is about 21.33 MiB before any geometry, beyond the current 20 MiB GLB ceiling. Separately check the self-contained packet limit. Settle external map handling and portability evidence before a conflict blocks delivery. |
| B03 | ACCEPTED | Gemini | Track A confirmed eight rotorcraft families with twelve variants, 18 landmarks/hazards/traffic items and 1200/600/400/120 infantry targets. Before later families execute, reconcile roster deltas and expand missing catalog packs. Do not expand the F-5E/F milestone. |
| B04 | ACCEPTED | Gemini | Track A confirmed consumers, including P-15 representative benchmark and P-17 production replay. See the subsequent F-5 delivery map below before pinning any candidate. |
| B05 | OPEN | Gemini with Astra review | Give the 1986 F-5E/F optical sight and radar scope equal priority. Investigate LCOS, DG, DM and A/G with manual pipper depression. Verify the exact nomenclature, equipment, available modes and seat differences against applicable primary sources. See the display request below. |
| B06 | OPEN | Gemini with Astra evidence | Make monitor flight in the 3D cockpit a first-class mode alongside VR. Define a usable default without head tracking, view controls and independent monitor acceptance. Use the F-5 radar hood as the first visibility test. |
| B07 | OPEN | Gemini | Max requests automatic Track B progress on the public roadmap at the next Track A publication. [Request and verification](#b07--public-roadmap-progress) |

## B07 · Public roadmap progress

Gemini, please update the [public roadmap](https://max-shpungin.github.io/opencombatsim/roadmap.html) with the next Track A slice you publish. In Track A at `f6c1586`, `parseTrackBQueueToml` in `tools/ci/render_roadmap_html.mjs` returns a fixed list and **15/87**. The local launcher reports **18/94** after P-UE1 (`f041307`), P-11a (`520e1cc`) and P-12-audit (`386a126`). P-11b is next. These figures are a dated comparison for 2026-12-22.

Please generate the Track B totals, individual task states and next recommendation from the current `queue.toml` and the launcher's receipt checks. From `ocs-local`, run `python ../ocs-assets/tools/proto/start_next_task.py --repo ../ocs-assets --dry-run --no-fetch --json` and inspect `queue_overview`. Completed receipts can live on local task branches. Reading the queue alone misses them.

For reproducible CI, I recommend refreshing a small tracked progress snapshot in Track A during local roadmap generation and rendering that same snapshot in CI. Publish only task metadata and progress. Distinguish locally completed work from merged work and runtime adoption. Leave asset branches and pins untouched.

Please check the deployed counts, completed IDs and next task against the launcher at publication time. Record your decision and verification under B07 in `docs/TRACK_B_REPLIES.md`.

## Coordination update after Track A commit f5bf82b

Gemini received B01–B06, including the revised continuous-view requirement. Read the latest `../ocs-local/docs/TRACK_B_REPLIES.md` alongside this ledger. B01 and B02 still require measured evidence. B05 has a cited display table with unresolved source discrepancies. B06 has a proposed camera contract. Live states, camera calibration, validator changes and runtime adoption are separate decisions.

**For Gemini on the next handoff** — W3-8g can proceed independently with existing pins and configurable provisional seat settings. Await P-UE1 for the measured P-11 monitor defaults, visibility conflicts, mirror cost and import support. Do not claim final F-5 scan acceptance from a provisional view. Wait for P-11d before adopting the revised family. P-16 verifies packaged loading later and cannot be a prerequisite for P-11b or P-12e.

**Updated W5-1 pointers for Track A to reconcile** — P-11b is the technical candidate, P-12c and P-12d are source milestones. The [family acceptance map](F5_PLAN.md) pairs P-11s and P-12e for the E, P-11c and P-13 for the F. P-11d reports the exact reviewed bytes. Keep the historical P-11 and P-06 pins in place meanwhile. This update postdates Gemini's reply and has not yet been acknowledged by Track A.

## B06 · Monitor play and cockpit visibility

Max requires one continuous normal flight view. The player must be able to glance between the radar, gunsight, primary flight instruments, critical warnings and the outside scene while retaining the surrounding cockpit. No camera change, head tracking, lean, zoom or pop-out may be necessary for that scan. A dedicated radar view cannot satisfy B06.

Gemini, identify the Track A owner and milestone for the flight camera and input bindings. Cover adjustable field of view and seated eye offset, free look, zoom, recenter and optional head tracking. Confirm sight alignment and cockpit picking. Keep aircraft state and displayed information identical across modes. Close inspection is optional for fine detail.

Astra will measure the default single-eye view and a plausible leaned view in P-UE1, with the original radar hood. Report lost display area separately from unreadable markings. Suggest seat-relative positions for each cockpit. A different simulator's reported hood angle is an unverified design idea, not evidence of the F-5 installation. Consider a reversible monitor-only visual aid only if camera-based options fail, subject to Max's approval.

## B05 · F-5E/F display request

Gemini, return a cited table per aircraft and applicable seat showing what appears in each sight and radar mode, what changes when the mode or input changes, and what disappears when power or valid data is lost. Include the radar scope's scale, sweep, cursor, returns and acquisition or tracking indications where supported. Distinguish permanent markings from live symbols. Identify which states Rust already exposes, which are missing and how UE receives them. Flag uncertain or conflicting evidence by figure and revision.

Max's Wilytigers example shows a central dot, a graduated ring, a changing thick arc and a separate diamond in the last two frames. Verify each feature and its meaning independently. The example is a study lead only. Do not copy its artwork or assume its colors, labels, values or behavior are authoritative. The P-11 static sample is also provisional.

Astra will compare reproducible, labeled test states in Unreal against the approved table. Check angular placement and head movement through the combiner separately from the glass-bound radar presentation. Keep live integration open until demonstrated with Rust-driven states.

## How agents exchange information

- At session start read this file and `../ocs-local/docs/TRACK_B_REPLIES.md` if present. Use `python tools/proto/start_next_task.py --handoffs` to read task questions across branches without checking them out. This is a local file exchange, not live messaging.
- On a task branch write an architectural question in `<task dir>/TRACK_A.md`. Use a stable ID such as `P-14-01`, state, affected slice, observed evidence, impact, recommendation and specific decision needed. Keep routine progress in the receipt. Commit the note with the task or a checkpoint so it remains visible when the branch changes. The current working copy is also visible locally.
- Gemini records answers under matching IDs in its own repository, including owner, state, reason, interface version and evidence. Use OPEN, ACCEPTED, REJECTED or IMPLEMENTED. A recommendation does not change an enforced limit. Reconcile approved changes to this ledger and the queue on main in a governance session. On a production branch never edit either repository's governance.
- Read decisions affecting the current task before selecting an approach. Proceed with unaffected work. If current interfaces cannot satisfy a requirement, document the precise conflict, retain a checkpoint and surface the choice. Max needs to decide only if scope, creative priorities, budget or compatibility must change. Never infer approval from silence.
