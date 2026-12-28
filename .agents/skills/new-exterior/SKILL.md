---
name: new-exterior
description: Interactive wizard to kick off a new OpenCombatSim aircraft or rotorcraft exterior build (either an isolated off-queue sandbox test or a queued Track B airframe slice). Use whenever the user says `$new-exterior`, "new exterior", or asks to start/test-build an aircraft or helicopter exterior without pasting a full technical brief. Do not use for cockpit interiors, scenery, ground vehicles, or resuming an existing branch checkpoint directly (use `$exterior-director` to resume or adopt an existing directed sandbox).
metadata:
  short-description: Interactive wizard to start an aircraft exterior build
---

# New Exterior — Interactive Airframe Launcher

Start any new aircraft or rotorcraft exterior cleanly as the single primary entry point: collect missing parameters through one short interactive wizard, discover clean-room study packs without guessing paths, initialize an isolated workspace and `B08` project state (`exterior_project.json` when requested), and either run the 3-pass exterior playbook or hand off cleanly to `$exterior-director` in the same continuous conversation.

## Step 1: Quiet Context Lookup (Before Asking Questions)

Inspect the repository silently before prompting the user:
1. If the user already named an aircraft (e.g., `$new-exterior mig 21` or `new exterior F-4E`), run a read-only dry run of `setup_exterior_sandbox.py --slug <slug> --dry-run` (or inspect `queue.toml`, `../ocs-local/data/catalogs/aircraft.toml`, and `.gitignore`d `reference_docs/visual_refs/{owner_study,packs}/`) to discover matching platform specs and any pre-staged clean-room exterior study pack (`SPEC_SHEET.toml`, `SOURCES.md`, `PROVENANCE.json`, `views/`).
   - **Discovery-Only Rule**: Always resolve study packs through directory discovery (for example, `mig21` resolves to `owner_study/mig21bis_exterior`). Never construct `<slug>_exterior` paths blindly.
2. Check whether an existing sandbox worktree or `exterior_project.json` already exists for this aircraft, and whether the current working directory is on a `sandbox/*` branch or `main`.

## Step 2: Interactive Parameter Wizard (One Batched Turn)

Ask **only** for parameters the user has not already supplied. Use `request_user_input` (if available; otherwise ask one short numbered list in plain text) with concise multiple-choice options:

1. **Aircraft & exact variant/era** *(skip if already unambiguous from the user's message)*:
   - Offer the matching `aircraft.toml` / `queue.toml` variant first (e.g. `1986 MiG-21bis (Fishbed-N)`), plus an open choice for any custom variant or non-OCS aircraft.
2. **Budget tier**:
   - `fleet_airframe` *(Recommended for AI/fleet jets — `<= 150k / 30k / 6k / 900` tris, `<= 30..3` prims, `<= 6` mats)*
   - `hero_airframe` *(`<= 150k / 45k / 15k / 4k` tris, `<= 55..8` prims, `<= 10` mats)*
   - `fleet_rotorcraft` *(Helicopters — `<= 150k / 30k / 6k / 900` tris, `<= 30..3` prims, `<= 6` mats)*
3. **Workspace mode**:
   - `Isolated sandbox run (Recommended for off-queue tests)` — spins up or reuses a sibling git worktree on `sandbox/<slug>-exterior` off `main` with `reference_docs` linked, leaving `main` and any active queue branch untouched; skips `start_next_task.py` and `finish_task.py`.
   - `Production queue slice` — claims the matching `queue.toml` entry via `start_next_task.py` (only valid when all prerequisites are completed).
4. **Finish & study references**:
   - `Neutral tactical finish + replaceable markings (Recommended)` vs `Specific squadron/historical finish`
   - If discovery found a matching clean-room exterior study pack under `reference_docs/visual_refs/`, report its discovered `pack_id` and view count and use it automatically; otherwise offer to build from local manuals/online study, run `$gather-exterior-refs` first, or pause after folder creation so the user can drop photos into `_renders/owner_refs/`.
5. **Review cadence**:
   - `Staged checkpoints (Recommended — default)` — single-agent 3-pass execution pausing for the user's visual sign-off after **Pass 1** (neutral clay + orthographic 3-views + kinematics) and after **Pass 2** (surfaced `LOD0` in UE 5.9) before building **Pass 3** (`LOD1–LOD3`, final checks, and review packet). *(Retained as the default until `$exterior-director` passes an end-to-end sandbox test.)*
   - `Directed Production` — initializes B08 `exterior_project.json` (`b08.exterior_project.v1`) and hands off in the same continuous conversation to `$exterior-director` to coordinate sequential slices via fresh isolated workers, independent reviews, digest-bound approvals between slices, and optional non-shipping standalone animated GLB previews.
   - `One-shot autonomous` — run all 3 passes straight through to the full 4-LOD UE 5.9 review packet without intermediate pauses.

## Step 3: Automated Workspace & State Setup

- **For an isolated sandbox run** (authorized directly by the user's wizard response):
  Run the bundled `scripts/setup_exterior_sandbox.py` located beside this `SKILL.md` (always pass `--repo C:\Users\Max\Projects\ocs-assets` when invoked outside `ocs-assets` or inside an older sandbox worktree so you never execute a stale pre-B08 copy):
  - For **`Directed Production`** (initializes `exterior_project.json` with `sole_writer = "exterior-director"`):
    ```powershell
    python "<skill_dir>/scripts/setup_exterior_sandbox.py" --repo "C:\Users\Max\Projects\ocs-assets" --slug <aircraft_slug> --tier <quality_tier> --mode directed_production --variant "<variant>" --init-project
    ```
  - For **`Staged checkpoints`** *(default)* or **`One-shot autonomous`** (omit `--init-project` so single-agent runs use `CHECKPOINT.md` cleanly and remain eligible for future non-destructive `--adopt-existing` adoption by `$exterior-director`):
    ```powershell
    python "<skill_dir>/scripts/setup_exterior_sandbox.py" --repo "C:\Users\Max\Projects\ocs-assets" --slug <aircraft_slug> --tier <quality_tier> --mode <staged|autonomous>
    ```
  *(Pass `--adopt-existing --mode directed_production` when adopting an existing sandbox checkpoint non-destructively.)*
  - Work strictly inside the returned sandbox worktree (`prototypes/sandbox_<slug>_exterior/`).
  - Never modify `main`, active `proto/*` branches, production queue files, `tools/proto/**`, `tools/asset_review/**`, or Track A pins (`assets.lock`).
  - Never overwrite an existing `exterior_project.json` (`setup_exterior_sandbox.py` preserves existing state automatically so `$exterior-director` remains sole writer after initialization).
  - If the user asked to drop study photos into `_renders/owner_refs/`, print the exact folder path and wait for their go-ahead before modeling.
- **For a production queue slice**:
  Run `python tools/proto/start_next_task.py --id <slug>` from clean `main` and follow `AGENTS.md` §5 normally. If the user selected **`Directed Production`**, hand off immediately after `start_next_task.py` so `$exterior-director` initializes `exterior_project.json` (`workspace_mode = "production_queue"`, `sole_writer = "exterior-director"`) directly inside the claimed queue task directory.

## Step 4: Execution Mode Dispatch & Objective Checks

Astra retains full creative ownership of modeling methods, surfacing, and visual direction. Read `ART_DIRECTION.md`, `ASSET_CONTRACTS.md`, and `EXTERIOR_PLAYBOOK.md` (3-pass milestone flow, variant lock before 4K maps, neutral clay & orthographic 3-views before surfacing, conformal UVs & normal-driven pressed metal, tracked generators outside `_renders/`, non-shipping `_renders/preview/<slug>_preview.glb` discipline, and `<= 3.0 GiB` `_renders/` scratch hygiene) without requiring further technical prompts from the user.

Apply the **Exterior construction review** in the current assets checkout's `EXTERIOR_PLAYBOOK.md` to all three modes, including variants, rotorcraft and revisions. Use the current checkout's `tools/proto/inspect_exterior_geometry.py` on unpainted LOD0 before surfacing. Inspect all assemblies from two angles, including inherited parts and the underside. At clay review list secondary work with a concrete fix. Return exposed placeholders and unresolved joints before paint and recheck them in UE. Before staged and autonomous handoffs, obtain independent visual inspection and run `tools/proto/exterior_review.py` with the task evidence. Directed Production enforces the same coverage in the director. Preserve existing pass caps and review cadence.

### Mode A — Staged Checkpoints (Default until `$exterior-director` passes E2E sandbox verification)

Execute strictly **one pass at a time**, updating `CHECKPOINT.md` with the completed pass and **stopping for user sign-off** between passes:

1. **Stage 1 — Pass 1 Gate (Variant Lock, Neutral Clay, Ortho 3-Views & Kinematics)**:
   - Lock `SOURCES.md`, exact variant dimensions, and silhouette in neutral gray clay inside the target `LOD0` triangle ceiling, with single-root rigging and full-travel gear/control clearance checks.
   - **Do NOT** unwrap final `4K` maps, author final PBR textures, or generate `LOD1–LOD3` yet.
   - Present orthographic top/side/front 3-views (against discovered study references), key perspective clay views, kinematics/clearance notes, and `LOD0` triangle/primitive counts.
   - **STOP and wait for the user's approval** (or requested silhouette/proportion edits) before starting Stage 2.
2. **Stage 2 — Pass 2 Gate (Conformal UVs, 4K PBR Surfacing & UE 5.9 `LOD0` Review)**:
   - Only after Stage 1 is approved, build conformal UVs, `+Y` normal-driven pressed metal, causal wear, and replaceable markings, then inspect `LOD0` in stock UE 5.9 (`tools/proto/ue5_env.py`).
   - **Do NOT** generate `LOD1–LOD3` or the final `review_packet.html` yet.
   - Present key UE 5.9 `LOD0` views (hero 3/4, canopy/inlet/gear/nozzle close-ups, grazing surface shots), what works, and remaining limitations.
   - **STOP and wait for the user's approval** (or surfacing tweaks) before starting Stage 3.
3. **Stage 3 — Pass 3 Finalization (`LOD1–LOD3`, Full Validation & Packet)**:
   - Only after Stage 2 is approved, build silhouette-protected `LOD1–LOD3`, verify all generator scripts live outside `_renders/`, and run all required checks:
     - `..\ocs-local\target\release\ocs-runner.exe check-asset --manifest <task_dir>/asset_manifest.toml`
     - `python tools/proto/verify_exterior.py --manifest <task_dir>/asset_manifest.toml`
     - Stock UE 5.9 distance/transition inspection (`50 m`, `300 m`, `2 km`), independent read-only visual review (`production_review.json`), and locked portability packet (`tools/asset_review/build_review_packet.py --require-ue5`).
   - Present a concise final plain-English review (key UE views, what works, remaining limitations, and any choice that actually needs the user's input).

### Mode B — Directed Production (`B08`, Handoff to `$exterior-director`)

- After Step 3 writes (or preserves) `<task_dir>/exterior_project.json` (`interface_version = "b08.exterior_project.v1"`), hand off immediately to **`$exterior-director`** in the same continuous conversation with the returned `worktree_dir`, `task_dir`, `project_state_path`, and `selected_study_pack`.
- From handoff onward, `$exterior-director` is the **sole writer** of `exterior_project.json`, proposes the slice DAG and worker/reviewer policies for Max's digest-bound `plan_approval` before modeling begins, delegates each slice to a fresh isolated worker (`1 slice = 1 fresh worker`, preserving cumulative `completed_passes` across workers and recovery), collects independent reviews and digest-bound Max approvals between slices, tracks dependency-aware `stale` invalidation, and may export a non-shipping standalone textured/animated preview GLB under `_renders/preview/<slug>_preview.glb` alongside the mandatory UE 5.9 checks and locked `review_packet.html`.
- `$exterior-director` may also be invoked directly to resume or non-destructively adopt an existing sandbox worktree without re-running `$new-exterior`.

### Mode C — One-Shot Autonomous (only when explicitly selected in Step 2)

Follow the same Pass 1 → Pass 2 → Pass 3 internal discipline from `EXTERIOR_PLAYBOOK.md` without pausing between stages, run all Stage 3 validations above, and present the concise final visual review in plain English.
