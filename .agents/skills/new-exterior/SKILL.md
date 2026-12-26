---
name: new-exterior
description: Interactive wizard to kick off a new OpenCombatSim aircraft or rotorcraft exterior build (either an isolated off-queue sandbox test or a queued Track B airframe slice). Use whenever the user says `$new-exterior`, "new exterior", or asks to start/test-build an aircraft or helicopter exterior without pasting a full technical brief. Do not use for cockpit interiors, scenery, ground vehicles, or resuming an existing branch checkpoint.
metadata:
  short-description: Interactive wizard to start an aircraft exterior build
---

# New Exterior — Interactive Airframe Launcher

Start any new aircraft or rotorcraft exterior cleanly by collecting missing parameters through a short interactive wizard, setting up an isolated workspace automatically, and then executing the 3-pass exterior playbook (pausing for the user's visual sign-off between stages by default, or running one-shot when requested) under the repository's art and engineering contracts.

## Step 1: Quiet Context Lookup (Before Asking Questions)

Inspect the repository silently before prompting the user:
1. If the user already named an aircraft (e.g., `$new-exterior mig 21` or `new exterior F-4E`), search `queue.toml`, `../ocs-local/data/catalogs/aircraft.toml` (when present), and `.gitignore`d `reference_docs/visual_refs/{packs,owner_study}/` for matching platform specs and any pre-built clean-room study pack (`SPEC_SHEET.toml`, `SOURCES.md`, `PROVENANCE.json`, `views/`).
2. Check whether the current working directory is already on a `sandbox/*` branch or on `main`.

## Step 2: Interactive Parameter Wizard (One Batched Turn)

Ask **only** for parameters the user has not already supplied. Use `request_user_input` (if available; otherwise ask one short numbered list in plain text) with concise multiple-choice options:

1. **Aircraft & exact variant/era** *(skip if already unambiguous from the user's message)*:
   - Offer the matching `aircraft.toml` / `queue.toml` variant first (e.g. `1986 MiG-21bis (Fishbed-N)`), plus an open choice for any custom variant or non-OCS aircraft.
2. **Budget tier**:
   - `fleet_airframe` *(Recommended for AI/fleet jets — `<= 150k / 30k / 6k / 900` tris, `<= 30..3` prims, `<= 6` mats)*
   - `hero_airframe` *(`<= 150k / 45k / 15k / 4k` tris, `<= 55..8` prims, `<= 10` mats)*
   - `fleet_rotorcraft` *(Helicopters — `<= 150k / 30k / 6k / 900` tris, `<= 30..3` prims, `<= 6` mats)*
3. **Workspace mode**:
   - `Isolated sandbox run (Recommended for off-queue tests)` — spins up or reuses a sibling git worktree on `sandbox/<slug>` off `main` with `reference_docs` linked, leaving `main` and any active queue branch untouched; skips `start_next_task.py` and `finish_task.py`.
   - `Production queue slice` — claims the matching `queue.toml` entry via `start_next_task.py` (only valid when all prerequisites are completed).
4. **Finish & study references**:
   - `Neutral tactical finish + replaceable markings (Recommended)` vs `Specific squadron/historical finish`
   - If a matching clean-room study pack already exists in `reference_docs/visual_refs/owner_study/<slug>_exterior/` (populated by `$gather-exterior-refs`), note its view count and use it automatically; otherwise offer to either build from local manuals/online study, run `$gather-exterior-refs` first, or pause after folder creation so the user can drop photos into `_renders/owner_refs/`.
5. **Review cadence**:
   - `Staged checkpoints (Recommended — default)` — pause for the user's visual sign-off after **Pass 1** (neutral clay + orthographic 3-views + kinematics) and after **Pass 2** (surfaced `LOD0` in UE 5.9) before building **Pass 3** (`LOD1–LOD3`, final checks, and review packet).
   - `One-shot autonomous` — run all 3 passes straight through to the full 4-LOD UE 5.9 review packet without intermediate pauses.

## Step 3: Automated Workspace Setup

- **For an isolated sandbox run** (authorized directly by the user's wizard response):
  Run the bundled helper from the `ocs-assets` repo root:
  ```powershell
  python ".agents/skills/new-exterior/scripts/setup_exterior_sandbox.py" --slug <aircraft_slug> --tier <quality_tier>
  ```
  *(If invoked outside `ocs-assets`, pass `--repo C:\Users\Max\Projects\ocs-assets` or use the script next to this `SKILL.md`.)*
  - Work strictly inside the returned sandbox worktree (`prototypes/sandbox_<slug>/`).
  - Never modify `main`, production queue files, `tools/proto/**`, `tools/asset_review/**`, or Track A pins (`assets.lock`).
  - If the user asked to drop study photos into `_renders/owner_refs/`, print the exact folder path and wait for their go-ahead before modeling.
- **For a production queue slice**:
  Run `python tools/proto/start_next_task.py --id <slug>` from clean `main` and follow `AGENTS.md` §5 normally.

## Step 4: Stage-Gated Creative Execution & Objective Checks

Astra retains full creative ownership of modeling methods, surfacing, and visual direction. Read `ART_DIRECTION.md`, `ASSET_CONTRACTS.md`, and `EXTERIOR_PLAYBOOK.md` (3-pass milestone flow, variant lock before 4K maps, neutral clay & orthographic 3-views before surfacing, conformal UVs & normal-driven pressed metal, tracked generators outside `_renders/`, and `<= 3.0 GiB` `_renders/` scratch discipline) without requiring further technical prompts from the user.

### Default Mode — Staged Checkpoints (unless the user explicitly chose `One-shot autonomous`)

Execute strictly **one pass at a time**, updating `CHECKPOINT.md` with the completed pass and **stopping for user sign-off** between passes:

1. **Stage 1 — Pass 1 Gate (Variant Lock, Neutral Clay, Ortho 3-Views & Kinematics)**:
   - Lock `SOURCES.md`, exact variant dimensions, and silhouette in neutral gray clay inside the target `LOD0` triangle ceiling, with single-root rigging and full-travel gear/control clearance checks.
   - **Do NOT** unwrap final `4K` maps, author final PBR textures, or generate `LOD1–LOD3` yet.
   - Present orthographic top/side/front 3-views (against study references), key perspective clay views, kinematics/clearance notes, and `LOD0` triangle/primitive counts.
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

### Opt-In Mode — One-Shot Autonomous (only when explicitly selected in Step 2)

Follow the same Pass 1 → Pass 2 → Pass 3 internal discipline from `EXTERIOR_PLAYBOOK.md` without pausing between stages, run all Stage 3 validations above, and present the concise final visual review in plain English.
