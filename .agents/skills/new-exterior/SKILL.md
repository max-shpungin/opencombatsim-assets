---
name: new-exterior
description: Interactive wizard to kick off a new OpenCombatSim aircraft or rotorcraft exterior build (either an isolated off-queue sandbox test or a queued Track B airframe slice). Use whenever the user says `$new-exterior`, "new exterior", or asks to start/test-build an aircraft or helicopter exterior without pasting a full technical brief. Do not use for cockpit interiors, scenery, ground vehicles, or resuming an existing branch checkpoint.
metadata:
  short-description: Interactive wizard to start an aircraft exterior build
---

# New Exterior — Interactive Airframe Launcher

Start any new aircraft or rotorcraft exterior cleanly by collecting missing parameters through a short interactive wizard, setting up an isolated workspace automatically, and then executing autonomously under the repository's art and engineering contracts.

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

## Step 4: Autonomous Creative Execution & Objective Checks

Astra retains full creative ownership of modeling methods, surfacing, and visual direction. Follow the repository's existing guides without requiring further technical prompts from the user:
1. Read `ART_DIRECTION.md`, `ASSET_CONTRACTS.md`, and `EXTERIOR_PLAYBOOK.md` (3-pass milestone flow, variant lock before 4K maps, neutral clay & orthographic 3-views before surfacing, conformal UVs & normal-driven pressed metal, tracked generators outside `_renders/`, and `<= 3.0 GiB` `_renders/` scratch discipline).
2. Validate deliverables before presenting the review to the user:
   - `..\ocs-local\target\release\ocs-runner.exe check-asset --manifest <task_dir>/asset_manifest.toml`
   - `python tools/proto/verify_exterior.py --manifest <task_dir>/asset_manifest.toml`
   - Stock UE 5.9 inspection (`tools/proto/ue5_env.py`), independent read-only visual review (`production_review.json`), and locked portability packet (`tools/asset_review/build_review_packet.py --require-ue5`).
3. Present a concise visual review in plain English (key UE views, what works, remaining limitations, and any choice that actually needs the user's input).
