---
name: gather-exterior-refs
description: Interactive clean-room research skill to gather, verify, license-check, evaluate, and organize hero-standard exterior reference materials (3-views, dimensions, walkaround photos, and manual plates) into a gitignored study folder under reference_docs/visual_refs/owner_study/ that Codex/Astra automatically reads when modeling an airframe. Use whenever the user says `$gather-exterior-refs`, "gather exterior refs", or asks to research/collect clean-room references for an aircraft or helicopter exterior. Do not use to edit 3D meshes, textures, or simulation code.
metadata:
  short-description: Gather clean-room hero-standard exterior reference packs for airframes
---

# Gather Exterior Refs — Clean-Room Airframe Reference Builder

Research, license-verify, download, visually inspect, lock, and evaluate a **hero-standard** clean-room study pack for any aircraft or helicopter exterior into `.gitignore`d **`reference_docs/visual_refs/owner_study/<slug>_exterior/`**. Because `ocs-assets/reference_docs` and all `$new-exterior` sandbox worktrees share `ocs-local/reference_docs` via an NTFS junction, populating this folder makes the study pack immediately available to Codex/Astra everywhere while enrolling every image in `finish_task.py`'s SHA-256 + perceptual dHash anti-baking firewall.

> **Uniform Hero Reference Standard (No Fleet-vs-Hero Ref Split):** Every exterior study pack MUST be gathered to full hero-grade reference quality (`14–22` sharp, variant-pure, visually inspected views covering all core exterior angles, key movable states, and operational patina). Whether a given airframe is modeled at `hero_airframe` or `fleet_airframe` triangle/texture budgets is strictly a downstream modeling call made in Codex (`queue.toml` / `$new-exterior`), never a reason to gather thinner references.

## Step 1: Quiet Catalog Lookup & Interactive Wizard

1. Silently check `../ocs-local/data/catalogs/aircraft.toml`, `../ocs-assets/queue.toml` (when present), and existing folders in `reference_docs/visual_refs/owner_study/` for matching platform specs (`platform_id`, `display_name`, `hardpoint_stations`, `seat_count`, `engine_count`, `intro_year`, `default_liveries`) and check `reference_docs/papers/` + `reference_docs/real_manuals/` for existing local manuals.
2. Ask **only** for parameters not already stated by the user in one concise interactive wizard (`ask_question` in Antigravity, `request_user_input` in Codex, or one numbered message if neither tool exists):
   - **Exact aircraft, block/variant & era** *(skip if unambiguous; pre-fill catalog matches first, e.g., `1986 MiG-29A (9.12) Fulcrum-A`)*
   - **Include personal local study files?** `None (public clean-room sources only)` vs `Ingest files from a local folder path`

## Step 2: Strict Clean-Room & Licensing Firewall (Non-Negotiable)

Every file placed in the study folder MUST belong to one of these four explicit provenance tiers:

| Tier (`license_tier`) | Permitted Sources | Usage Rule |
| :--- | :--- | :--- |
| `US_FEDERAL_PD_17USC105` | U.S. federal-employee works (`NASA TP/SP/TM`, `USAF`/`USN`/`DoD`/`NMUSAF`/`DVIDS`/`NARA`/`CIA FOIA` public-domain photos & manuals) | Study & dimensional measurement; never bake verbatim photos into `.glb`/`.ktx2`. |
| `OPEN_LICENSE_STUDY` | Verified `CC0`, `Public Domain`, `CC BY`, or `CC BY-SA` museum/walkaround photos & drawings (e.g., Wikimedia Commons API verified license metadata) | **Strictly study-only**; record exact author, license, and source URL; never bake pixels into deliverables. |
| `FACT_EXTRACTION_17USC102B` | Contractor-authored gov technical reports (`NASA CR-*`, `AFFDL-TR-*`, `DTIC` Dist. A), published unclassified flight manuals, museum data sheets | Extract **strictly uncopyrightable physical measurements, tables, angles & facts (`17 U.S.C. § 102(b)`)** into clean-room `SPEC_SHEET.toml`; never copy prose or bake figures. |
| `OWNER_LOCAL_STUDY` | Personal photos/drawings provided directly by the user | **Strictly study-only**; SHA-256 + dHash locked in `PROVENANCE.json`. |

**Hard Prohibitions (Never Violate):**
- **ZERO** external flight-simulator wikis, mod portals, game screenshots, game textures, or 3D model files (`.obj`, `.fbx`, `.blend`, `.glb`, `.dds`, `.edm`, `.lod`).
- **ZERO** watermarked/paywalled stock agencies (Getty, Alamy, Shutterstock, iStock) or scraped All-Rights-Reserved galleries (e.g., Airliners.net / JetPhotos copyrighted rips).
- **ZERO** bypassing login walls, paywalls, or anti-bot/CAPTCHA gates.
- **ZERO** committing downloaded references to Git — keep all outputs strictly inside `.gitignore`d `reference_docs/visual_refs/owner_study/<slug>_exterior/`.

## Step 3: Research & Gather Variant-Pure Hero-Standard Coverage

1. **Query Verified Open Archives First**:
   - Use the bundled Wikimedia Commons helper (and/or Wikimedia Commons category queries when hyphenated aircraft designations like `"MiG-23ML"` need exact category traversal) to find license-verified (`Public domain`, `CC0`, `CC BY`, `CC BY-SA`) high-resolution photos & 3-views with machine-checked author/license metadata:
     ```powershell
     python "<skill_dir>/scripts/build_study_pack.py" search-commons --query "MiG-21bis" --limit 25
     ```
   - Search `NASA NTRS` / `DTIC Distribution A` / `NMUSAF` / `DVIDS` / `reference_docs/_text_index/` for authoritative principal dimensions, station drawings, gear stance, and weapon stations.
2. **Target All 9 Core Hero Exterior Buckets (Variant-Pure, Non-Redundant)**:
   Aim for `14–22` sharp, visually verified images (`>= 750 px` long side, `>= 500 px` short side; target median `>= 3000 px`) covering:
   - `ortho_3view`: Orthographic top/side/front 3-view or manual general arrangement (critical for sweep, span, length, fin & intake stagger)
   - `profile_port` & `profile_starboard`: Clean broadside silhouettes, panel breaks, and uncradled ground-stance pitch attitude
   - `front_nose_intake`: Head-on elevation, radome/shock cone, pitot boom + AoA vanes, **uncovered open intake ducts & ramps**, splitter plates, chin sensors
   - `canopy_spine`: Windscreen bow, open & closed canopy frame/hinge, dorsal spine taper
   - `top_planform` & `belly_weapons`: Wing sweep/fences/LEX, ventral fin, speedbrakes, cannon pack, weapon pylons & stores
   - `gear_wells`: Nose and main landing gear struts, wheel hubs, gear doors, bay interiors (or skids/struts for rotorcraft)
   - `tail_nozzle`: Vertical fin tip, rudder, stabilator hinge/anhedral, drag-chute fairing, exterior & interior exhaust nozzle petals (or tail rotor/boom for rotorcraft)
   - `markings_wear`: Period tactical stencils, authentic **active operational color** finish/sheen, and physically causal soot/wear patterns (do not rely solely on glossy indoor or faded outdoor museum repaints)
   - **Movable / Variant States**: Capture signature mechanical configurations where applicable (e.g., all variable-sweep wing detents, folding ventral fins deployed + folded, deployed flaps/airbrakes, rotor mast & blade-fold details).
3. **Visually Inspect Every Candidate Before Locking**:
   - Inspect candidate images visually (`read_file` / contact sheets) to reject mislabeled variants (e.g., reject a long-fillet `MiG-23MF` or twin-seat `MiG-23UB` when targeting a `MiG-23ML`, or an early `MiG-21F-13` when targeting a `MiG-21bis`). Mark any unavoidable secondary-variant fallback honestly as `secondary_family_context` and state explicitly in `limits` what does NOT apply.

## Step 4: Build & Verify the Locked Study Pack

1. Write a clean JSON input manifest (`_intake.json`) describing the verified `views`, principal `dimensions` (every number tagged with its exact `17 U.S.C. § 102(b)` primary source), `signature_features`, and `uncertainties`, then run:
   ```powershell
   python "<skill_dir>/scripts/build_study_pack.py" build --spec <intake.json>
   ```
   The script deterministically enforces clean-room domain/extension/license/resolution firewalls, computes `SHA-256`, 64-bit perceptual `dhash_hex`, and `luma_std`, generates `PROVENANCE.json`, `SPEC_SHEET.toml`, and `SOURCES.md`, and checks `.gitignore` in the target repository.
2. Verify hashes, licenses, and `.gitignore` status cleanly across both `ocs-local` and `ocs-assets`:
   ```powershell
   python "<skill_dir>/scripts/build_study_pack.py" verify --pack-dir "<pack_dir>" --repo "<repo>"
   ```

## Step 5: Mandatory Quantitative & Visual Quality Evaluation (Plus One Remediation Pass)

After building and verifying the pack, **always** evaluate the actual files written to disk before reporting completion:

1. **Run the Deterministic Quantitative Evaluator**:
   ```powershell
   python "<skill_dir>/scripts/build_study_pack.py" evaluate --pack-dir "<pack_dir>" --repo "<repo>"
   ```
   This computes a reproducible `/ 10.0` scorecard directly from disk artifacts across 5 weighted dimensions (`angle_coverage` 30%, `variant_purity` 20%, `resolution_sharpness` 20%, `depth_color_operational` 15%, `spec_sheet_completeness` 15%) gated by a binary integrity check (`0` hash/dHash errors, `0` orphan files).
2. **Conduct a Cold Visual Audit on the Saved Views**:
   Inspect a contact sheet (or individual saved files in `views/`) to verify the four visual-only hero checks that pixel metrics cannot prove:
   - **Uncovered internals**: Are intakes, exhausts, and key sensor apertures open/visible (not plugged by museum FOD covers in every front shot)?
   - **Movable & operational states**: Are signature mechanical states (sweep detents, folding fins, open canopy, deployed flaps/airbrakes, rotor head) clearly shown?
   - **Framing & cleanliness**: Are extremities (pitot booms, wingtips, tail tips) uncropped and free of watermarks or heavy occlusions?
   - **Operational patina**: Is there at least one authentic active-service color photo (not 100% museum repaints)?
3. **Remediate Once if Needed**:
   - If `overall_quantitative_score < 8.8 / 10`, any core angle bucket is missing, OR the visual audit flags a concrete modeling blocker (e.g., all intakes covered by FOD blanks, or zero operational color wear refs), run **one targeted gap-closing pass** to add/swap the missing views, then re-run `build`, `verify`, and `evaluate`.
4. **Final Report**:
   Report back to the user in plain English: exact folder path, view count by angle, principal dimensions locked in `SPEC_SHEET.toml`, the **final deterministic `/ 10.0` quantitative scorecard + visual audit verdict**, any remaining unavoidable ceilings/uncertainties, and confirm that **`$new-exterior <slug>`** in Codex/Astra will now discover and use this folder automatically.
