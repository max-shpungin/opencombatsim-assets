---
name: gather-exterior-refs
description: Interactive clean-room research skill to gather, verify, license-check, and organize exterior reference materials (3-views, dimensions, walkaround photos, and manual plates) into a gitignored study folder under reference_docs/visual_refs/owner_study/ that Codex/Astra automatically reads when modeling an airframe. Use whenever the user says `$gather-exterior-refs`, "gather exterior refs", or asks to research/collect clean-room references for an aircraft or helicopter exterior. Do not use to edit 3D meshes, textures, or simulation code.
metadata:
  short-description: Gather clean-room exterior reference packs for airframes
---

# Gather Exterior Refs — Clean-Room Airframe Reference Builder

Research, license-verify, download, visually inspect, and lock a clean-room study pack for any aircraft or helicopter exterior into `.gitignore`d **`reference_docs/visual_refs/owner_study/<slug>_exterior/`**. Because `ocs-assets/reference_docs` and all `$new-exterior` sandbox worktrees share `ocs-local/reference_docs` via an NTFS junction, populating this folder makes the study pack immediately available to Codex/Astra everywhere while enrolling every image in `finish_task.py`'s SHA-256 + perceptual dHash anti-baking firewall.

## Step 1: Quiet Catalog Lookup & Interactive Wizard

1. Silently check `../ocs-local/data/catalogs/aircraft.toml` and `queue.toml` (when present) for matching platform specs (`platform_id`, `display_name`, `hardpoint_stations`, `seat_count`, `engine_count`, `intro_year`, `default_liveries`) and check `reference_docs/papers/` + `reference_docs/real_manuals/` for existing local manuals.
2. Ask **only** for parameters not already stated by the user in one concise interactive wizard (`ask_question` in Antigravity, `request_user_input` in Codex, or one numbered message if neither tool exists):
   - **Exact aircraft, block/variant & era** *(skip if unambiguous; pre-fill catalog match first, e.g., `1986 MiG-21bis (Fishbed-N)`)*
   - **Coverage depth**: `Standard fleet pack (8–12 views, Recommended for fleet_airframe)` vs `Deep hero pack (12–18 views, Recommended for hero_airframe)`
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

## Step 3: Research & Gather Variant-Pure Exterior Coverage

1. **Query Verified Open Archives First**:
   - Run the bundled Wikimedia Commons clean-room search helper to find license-verified (`Public domain`, `CC0`, `CC BY`, `CC BY-SA`) high-resolution photos & 3-views with machine-checked author/license metadata:
     ```powershell
     python ".agents/skills/gather-exterior-refs/scripts/build_study_pack.py" search-commons --query "MiG-21bis" --limit 25
     ```
   - Search `NASA NTRS` / `DTIC Distribution A` / `NMUSAF` / `DVIDS` / `reference_docs/_text_index/` for authoritative principal dimensions, station drawings, gear stance, and weapon stations.
2. **Target the 8 Core Exterior Angles (Variant-Pure, Non-Redundant)**:
   Aim for `8–18` sharp, visually verified images (`>= 750 px` long side, `>= 500 px` short side) covering:
   - `ortho_3view`: Orthographic top/side/front 3-view or manual general arrangement (critical for sweep, span, length, fin & intake stagger)
   - `nose_intake`: Radome/shock cone, pitot boom, inlet lips, splitter plate, gun ports
   - `canopy_spine`: Windscreen bow, canopy frame/hinge, dorsal spine taper
   - `profile_port` & `profile_starboard`: Clean broadside silhouettes and ground-stance pitch attitude
   - `top_planform` & `belly_lower`: Wing sweep, fences/LEX, ventral fin, speedbrakes, gun pack, pylons
   - `gear_wells`: Nose and main landing gear struts, wheel hubs, gear doors, bay interiors
   - `tail_nozzle`: Vertical fin tip, rudder, stabilator hinge/anhedral, drag-chute fairing, exhaust nozzle petals
   - `markings_wear`: Period tactical stencils, panel sheen, and physically causal soot/wear patterns
3. **Visually Inspect Every Candidate Before Locking**:
   - Inspect downloaded images visually (`read_file` / image viewer) to reject mislabeled variants (e.g., reject an early `MiG-21F-13` or narrow-spine `MiG-21MF` when targeting a `MiG-21bis` deep dorsal spine, or a conical-nose F-5E when targeting a shark-nose F-5E). Mark any secondary-variant fallback honestly as `secondary_family_context` and state exactly what does NOT apply.

## Step 4: Build & Verify the Locked Study Pack

1. Write a clean JSON input manifest (`_intake.json`) describing the verified `views`, principal `dimensions` (every number tagged with its exact primary source), `signature_features`, and `uncertainties`, then run:
   ```powershell
   python ".agents/skills/gather-exterior-refs/scripts/build_study_pack.py" build --spec <intake.json>
   ```
   The script deterministically:
   - Enforces the clean-room domain, file-extension, license-tier, and resolution firewalls (rejecting forbidden domains, 3D formats, and low-res thumbnails)
   - Downloads remote open-license URLs or copies local `OWNER_LOCAL_STUDY` files into `reference_docs/visual_refs/owner_study/<slug>_exterior/views/`
   - Computes `SHA-256`, 64-bit perceptual `dhash_hex`, and `luma_std` for every image
   - Generates `PROVENANCE.json`, clean-room `SPEC_SHEET.toml`, and `SOURCES.md`
   - Verifies that the entire output directory is `.gitignore`d in both `ocs-local` and `ocs-assets`
2. Verify the completed folder cleanly with:
   ```powershell
   python ".agents/skills/gather-exterior-refs/scripts/build_study_pack.py" verify --pack-dir "<pack_dir>"
   ```
3. Report back to the user in plain English: exact folder path, view count by angle, principal dimensions locked in `SPEC_SHEET.toml`, any remaining angle/measurement gaps, and confirm that **`$new-exterior <slug>`** in Codex/Astra will now discover and use this folder automatically.
