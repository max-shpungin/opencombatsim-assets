# OpenCombatSim Assets — Contract-Driven Astra Governance (`AGENTS.md`)

> **Repository Role**: `opencombatsim-assets` (`C:\Users\Max\Projects\ocs-assets`) holds all clean-room procedural 3D glTF 2.0 (`.glb`), `KTX2` PBR (`BC7`/`BC5`), `48 kHz` dry mechanical foley `.wav` assets, headless Blender generators (`tools/blender/`), prototype queue tooling (`tools/proto/`), locked visual review harness (`tools/asset_review/`), and early UE 5.9 visual/VR/runtime-`.glb` testbeds (`prototypes/`).
> It pairs with sibling simulation repo **`opencombatsim`** (`..\ocs-local`, workspace `..\ocs.code-workspace`).

---

## 1. Track B operating agreement

Max directs the product and the look. Gemini leads Track A architecture, campaign priorities, IDs, budgets and integration. Astra leads Track B art, references, geometry, surfacing, visual QA and UE inspection. Choose the best reproducible modeling method, including an original hand-authored cage or a replacement sculpt. Escalate consequential choices with a recommendation in ordinary language. Routine artistic decisions belong to Astra.

**Start the next Track B slice** means execute one ready queue entry in this repository. **Resume `<task-slug>`** means continue the existing branch and checkpoint. **`$gather-exterior-refs`** researches and locks clean-room airframe study packs into `.gitignore`d `reference_docs/visual_refs/owner_study/<slug>_exterior/`. **`$new-exterior`** launches the interactive exterior wizard (`.agents/skills/new-exterior/SKILL.md`) to collect aircraft parameters, discover pre-staged study packs, spin up either an isolated off-queue sandbox worktree or a queued airframe slice, and optionally initialize `B08` `exterior_project.json` (`b08.exterior_project.v1`) for **`$exterior-director`** supervised multi-slice production. **Status** means inspect only. Never claim a slice during discussion, status or governance work. No further prompt from Gemini is needed.

- Read [ART_DIRECTION.md](ART_DIRECTION.md), [ASSET_CONTRACTS.md](ASSET_CONTRACTS.md), [DECISIONS.md](DECISIONS.md), [EXTERIOR_PLAYBOOK.md](EXTERIOR_PLAYBOOK.md) (for `airframe` exteriors/rotorcraft), and the selected [queue.toml](queue.toml) entry (`<subject>-<component>[-<step>]` slugs; historical `legacy_id` aliases remain accepted by CLI tools). Also read relevant Track A replies and prerequisite receipts. Phase numbers organize the roadmap. Dependencies and file order govern selection.
- For the first milestone read [F5_PLAN.md](F5_PLAN.md). Only the 1986 F-5E and F-5F are in scope. Start with the unchanged baseline (`ue5-f5-baseline`), then audit before editing. For `f5f-cockpit-hero-refinement`, checkpoint and stop for Max's explicit visual approval after each of four passes, including the last. `f5-family-fit` reviews `f5e-cockpit + f5e-exterior` and `f5f-cockpit-hero-refinement + f5f-exterior`. Check its candidate map before Track A adoption.
- **What should I run next?** Follow [SESSION_GUIDE.md](SESSION_GUIDE.md). Use `python tools/proto/start_next_task.py --dry-run --no-fetch --advice` for a read-only recommendation. Give one line with the task, mode, effort and reason. Include the next recommendation in each handoff. Never escalate effort just because a job takes time.
- **UE 5.9 is the visual authority.** Use Blender to iterate and Unreal to judge the player experience. Spend zero asset-production time developing browser features. The locked WebGL packet is a secondary portability check. Compare scale, geometry, orientation, material assignments, UVs and controls. Differences in exposure, reflections or lighting alone never justify changing a shipping asset. Reproduce a suspected export fault in the source or UE before correcting it. Log browser-only issues once and move on. No custom viewers, HTML workarounds, browser tuning or repeated unrelated capture sweeps.
- **Scratch Disk Hygiene (`<= 3.0 GiB` Active `_renders/`)**: Reuse 1–2 overwritten scratch directories under `<task_dir>/_renders/`, delete raw 24-fps UE PNG frame sequences immediately after checking transitions, avoid duplicate uncompressed viewer `.glb`s or `.zip` archives, and never touch system, NVIDIA, Unreal install, or `..\ocs-local\target` caches (`finish_task.py` automatically prunes transient `_renders/` media on receipt commit while preserving `preserve/`, `owner_refs/`, `deps/`, and `.py` scripts).
- **Production firewall on `proto/*`**. Write only the selected task directory, `prototypes/ue5_harness/**`, `tools/blender/**` and `assets/prototypes/**`. Shared changes must serve the claim. Everything else is read-only, including `tools/asset_review/**`, `prototypes/browser_harness/**`, `tools/proto/**`, governance, queue, `EXTERIOR_PLAYBOOK.md`, licenses, README, references and the sibling repo. Never alter a gate to pass a task. Handle governance on main separately. Never push, merge into main or change Track A pins without authorization.

### Approved deliveries to GitHub

Keep pass history local. With Max's explicit publication authorization, publish each approved `proto/<slug>` to `origin` as **one commit whose only parent is current main**. Include only final approved assets, manifests, locked packets, source, review, regenerated receipts and compact acceptance evidence. Exclude superseded renders, revision directories, scratch and every blob at or above 50 MiB. Never push development history. Unapproved work, WIP, checkpoints and `sandbox/*` remain local unless Max explicitly authorizes an exception. Follow [the publication steps](SESSION_GUIDE.md#publishing-an-approved-delivery).

### B10 · Cross-track T3 Code relay

Follow [the handoff protocol](DECISIONS.md#how-agents-exchange-information). Write the decision request in `<task_dir>/TRACK_A.md` or, on `main`, `DECISIONS.md`. In T3 Code with both lanes attached, use `delegate_task` for Track A (`antigravity` / default model `gemini-4-neon`). Omit local `target.projectId`. Resolve sibling paths to local checkout or worktree paths at runtime and pass them in `task`. Name `../ocs-local` as the only writable repo and `../ocs-assets` as read-only in `task`. Outside T3 use `python tools/proto/start_next_task.py --handoffs`.

Incoming Track B requests (`codex` / default model `gpt-6.3-astra`) keep Track A read-only and respect the production firewall. Check `git status -sb` and `git branch --show-current` before writing. Return advice only on conflicting edits, Track B governance outside clean `main`, or `director_gate: yes`. Return the verdict to the caller in one hop. Delegated children never invoke cross-track `delegate_task` or `t3_thread_send`. Top-level agents may notify an existing milestone owner via `t3_thread_send` for one hop only. Recipients must not relay the notification back across tracks.

### Apply the aircraft skills at existing work steps

On aircraft start, resume, revision and review, use the [Track B skill routing and maintenance steps](SESSION_GUIDE.md#aircraft-skills). The coordinator locates the project skills in `.agents/skills/`, reads the applicable instructions at each step and briefs workers on their own scope. For older linked tasks, use the main checkout's skills and shared diagnostics against the actual task path. Respect that task's contracts, pass history and write limits. Planning and status remain read-only.

Use `prepare-cockpit` for cockpit preparation, the established exterior setup or director for exterior projects, `aircraft-modeling` for geometry, `aircraft-texturing` for surfacing and `inspect-unreal` for installed evidence. Use `review-cockpit` or `review-exterior` for the appropriate independent review. Keep prior findings away from the first blind inspection. The coordinator records defects, runs maintenance and handles routine retests internally. Preserve explicit pass approvals. No additional owner checklist is required.

## 2. Clean-Room & Licensing Firewall (Non-Negotiable)

- **3D, Textures & Foley Audio (`CC BY-SA 4.0`)**: Every `.glb` MUST embed Gate 1D `asset.copyright`:
  `"Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets). Licensed under Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/, provided AS-IS without warranties per Section 5)."`
- **Scripts & Tooling (`LGPL-3.0-only` / `MIT OR Apache-2.0`)**: Every `.py`, `.js`, `.html` generator/harness file MUST carry `SPDX-License-Identifier: LGPL-3.0-only` and `Max Shpungin & OpenCombatSim Contributors` (C++ UE5 harness files use `SPDX-License-Identifier: MIT OR Apache-2.0`). Zero CLA / zero DCO (`inbound = outbound`).
- **Zero External Assets or Reference Baking**: Never import external `.blend`/`.glb`/`.fbx`/textures/audio. Never bake `.gitignore`d `reference_docs/visual_refs/` imagery (enforced via SHA-256 + dHash in `finish_task.py`).
- **Foley Audio Rule**: Short (`<= 4.0 s`) dry `48 kHz` mechanical one-shots only (switches, latches, gear handles, canopy thumps); zero static RWR, AIM-9, Mach, or engine loops (dynamic acoustics live in `ocs-audio`).

---

## 3. Complete 10-Category Spectator-Grade `.glb` VR Budget Matrix

All non-hero exteriors omit *clickable `40 cm` cockpit interiors*, **never** close-up spectator quality (`1.5–8 m` `F2`/`F7`/`F6`/`F12` orbit; tinted clear canopies with seated pilot + seat silhouettes on AI aircraft — never opaque black canopies).

| # | `quality_tier` | `LOD0 / LOD1 / LOD2 / LOD3` Max Tris | Max Prims (`LOD0 / LOD3`) | Max Mats | Texture / Runtime Hygiene Contract |
| :-: | :--- | :--- | :--- | :--- | :--- |
| **1** | `hero_cockpit` | `<= 250k` default / `<= 400k` only for `seat_count = 2` (one LOD) | `<= 480` (`1`-seat) / `<= 800` (`2`-seat); `<= 64 / 96` static | `<= 24` | `4K/2K` `KTX2` (`BC7`/`BC5`); **1 shared emissive lamp/caution atlas** (`B01`); `OCS_CANOPY_GLASS` fore-to-aft airflow UVs. |
| **2** | `hero_airframe` | `<= 150k / 45k / 15k / 4k` | `<= 55 / 8` | `<= 10` | `4K` mirrored weathered skin + `2K` decal cards (`KTX2`), decimated cockpit bay, `PilotSocket_*`, `ISM` store sockets. |
| **3** | `fleet_airframe` / `fleet_rotorcraft` | `<= 150k / 30k / 6k / 900` *(hero-grade `LOD0` ceiling; strict fleet `LOD1–LOD3`)* | `<= 30 / 3` | `<= 6` | Shared family sub-kits + `KTX2`; tinted clear canopy + pilot/seat silhouette; `ocs_part` gear & `RotorBlurDisc`. |
| **4** | `fleet_ground` / `sam_iads` | `<= 25k` (`35k` TELs) / `6k / 1.8k / 350` | `<= 16 / 2` | `<= 4` | Shared NATO/Pact hulls/wheels/dishes (`KTX2`); `turret_az_el_rad` pivots + scorch/thermal custom-data states. |
| **5** | `structure_military` | `<= 35k / 5k / 1.2k / 300` | `<= 12 / 2` | `<= 4` | Shared concrete/steel `4K` `KTX2` atlas; paired `Intact` + `Destroyed` meshes & animated `QRA` shelter doors. |
| **6** | `structure_civilian_kit` | `<= 20k / 5k / 1.5k / 150` | `<= 8 / 2` | `<= 3` | Modular Central German VFR landmarks + `3` shared `4K` German roof/facade trim atlases. |
| **7** | `ordnance_prop` | `<= 8k / 1.2k / 250` | `<= 4 / 1` | `<= 2` | **`2` shared munition atlases total** (`1` NATO, `1` Pact) instanced via `ISM`. |
| **8** | `crew_infantry` | `<= 6k / 1.5k / 400 / 120` | `<= 4 / 1` | `<= 2` | Seated `PilotSocket_*` aircrew + static posed `HISM` 5-role squad infantry (zero skeletal skinning). |
| **9** | `foliage_prop` | `<= 1.2k / 400 / 16` | `<= 3 / 1` | `<= 2` | `1` shared seasonal conifer/broadleaf/hedgerow `KTX2` atlas + octahedral impostors (`> 1.2 km`). |
| **10** | `silhouette_proxy` | `<= 1,000 / 250` | `<= 2 / 1` | `<= 1` | `0` textures (`<= 35 KB`) for synthetic CI conformance & blockouts. |

- **Opaque Backface Rule**: `doubleSided = false` on all opaque/mask materials (`BLEND` glazing/alpha cards only).
- **90% Headroom Warning**: `ocs-runner check-asset` emits a soft warning whenever any LOD exceeds `90%` of its triangle limit.

---

## 4. Tier-Proportional Pass Depth & Anti-Rabbit-Hole Stopping Rules

| Tier | Max Passes | Pass Structure |
| :--- | :-: | :--- |
| `hero_cockpit` | **`4`** | Shell and ergonomics → controls and instruments → markings, wear and lamp atlas → optimization and UE acceptance. |
| `hero_airframe` | **`3`** | Shape, canopy and cockpit bay → moving parts, panels and finishes → LODs, store sockets and UE acceptance. |
| Family / Scenery / Early UE5 Packs | **`2–3`** | Shared kit and atlas → variants and applicable LODs → scale lineup and UE acceptance. |

- A pass is a coherent review milestone. Local modeling iterations and focused corrections fit inside it. Use the queue limit. For refinements preserve accepted work, concentrate on the requested changes, and reserve a final check. For experiments use setup, measurement and independent interpretation.
- Stop when the scope, fidelity, engine contract and required evidence pass. Do not chase invisible detail or incidental preview changes. At the limit, record any unmet requirement and checkpoint it. Never turn a failed or missing check into a completed receipt.

## 5. One-slice session loop (and `B08` Directed Production supervisor exception)

Single-agent production sessions remain strictly **one slice per session**. Under `B08` **Directed Production** (`$exterior-director`), one continuous master conversation with Max may supervise multiple sequential slices strictly under these boundaries:
- **Supervisor (`$exterior-director`)**: Owns orchestration, digest-bound `plan_approval`, slice handoffs, Max approval gates, and is the **sole writer** of `<task_dir>/exterior_project.json` (atomic writes, monotonic `state_revision`, interrupted-worker recovery). Keep heavy 3D authoring out of the supervisor context.
- **Ephemeral Slice Workers**: Strictly **one slice (or one bounded revision) per fresh isolated subagent**, retired at handoff—no standing pool of agents. Fresh workers inherit cumulative `completed_passes` and never reset exhausted pass caps.
- **Independent Reviewers**: Always spawned as separate fresh read-only subagents receiving only relevant study references and frozen candidate views/digests.
- **Production Firewall Preserved**: On `proto/*` queue branches, directed execution stays strictly inside the single claimed `queue.toml` task directory and still requires `start_next_task.py` / `finish_task.py` boundaries; multi-component cross-task workflows (such as combining a cockpit bay rebuild with a reusable pilot candidate) run in isolated `sandbox/*` worktrees until promoted through `queue.toml`.

1. Inspect `git status -sb` and `python tools/proto/start_next_task.py --dry-run --json`. Check for work in progress before claiming. Resume the matching branch in place, including uncommitted work. Never discard or reset a branch. For new work start from clean current main and run `python tools/proto/start_next_task.py` (optional `--id <task-slug>`). If the previous slice has a completed receipt, return to main first. Do not silently switch away from unfinished work.
2. Read the brief, previous limitations and reference plan. Inspect the assigned SPEC_SHEET.toml, CONTROL_INVENTORY.md and every staged view. Where no pack exists, establish the source record required in ART_DIRECTION before modeling. Identify signature features and protect approved datums. Resolve local issues directly. Route interface conflicts using DECISIONS.
3. Build assets reproducibly with `blender -b --factory-startup --python-exit-code 1 -P <script>.py`, using the shared ocs_mil_std and ocs_loft libraries as applicable. Inspect the largest visual risk early. Use focused checks until integrated, then check the exported candidate in UE. For UE experiments run the specified measurements instead.
4. **Independent review is required for production slices.** Assign a fresh read-only reviewer a bounded set of references and frozen candidate views without your conclusions. For hero assemblies assign a separate integration reviewer. Split oversized review sets by signature feature. Experiments need an independent methods/result check. If a reviewer is unavailable, retain an unverified checkpoint. See ART_DIRECTION for the scope, retest and stop rules.
5. Follow ASSET_CONTRACTS (and [EXTERIOR_PLAYBOOK.md](EXTERIOR_PLAYBOOK.md) + `python tools/proto/verify_exterior.py --manifest <dir>/asset_manifest.toml` on `airframe` exteriors) for validation, locked packet where required, and `production_review.json`. Run `python tools/proto/finish_task.py --id <task-slug> --summary "<plain English>" --dry-run`, then repeat without `--dry-run` to commit locally and prune transient `_renders/` media. For a partial slice leave `CHECKPOINT.md` in the task directory with branch, candidate, completed pass, unresolved items, next action and any Track A decision. Never issue a success receipt for an incomplete asset.
6. Give Max a short visual review. Lead with the UE views or measurement, what changed, remaining limitations, and any decision he actually needs to make. Distinguish editor, packaged and physical headset results. Stop after this slice.
