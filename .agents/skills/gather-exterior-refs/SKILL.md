---
name: gather-exterior-refs
description: Interactive clean-room research skill to gather, verify, license-check, evaluate, and organize operational-primary hero-standard exterior reference materials (3-views, dimensions, active flight-line photos, and verified intact-museum macro close-ups — zero pole/park monuments or stripped displays) into a gitignored study folder under reference_docs/visual_refs/owner_study/ that Codex/Astra automatically reads when modeling an airframe. Use whenever the user says `$gather-exterior-refs`, "gather exterior refs", or asks to research/collect clean-room references for an aircraft or helicopter exterior. Do not use to edit 3D meshes, textures, or simulation code.
metadata:
  short-description: Gather operational-primary clean-room hero exterior reference packs for airframes
---

# Gather Exterior Refs — Operational-Primary Clean-Room Airframe Reference Builder

Research, license-verify, download, visually inspect, lock, and evaluate an **operational-primary, hero-standard** clean-room study pack for any aircraft or helicopter exterior into `.gitignore`d **`reference_docs/visual_refs/owner_study/<slug>_exterior/`**. Because `ocs-assets/reference_docs` and all `$new-exterior` sandbox worktrees share `ocs-local/reference_docs` via an NTFS junction, populating this folder makes the study pack immediately available to Codex/Astra everywhere while enrolling every image in `finish_task.py`'s SHA-256 + perceptual dHash anti-baking firewall.

> **Uniform Hero Reference Standard (No Fleet-vs-Hero Ref Split):** Every exterior study pack MUST be gathered to full hero-grade reference quality (`14–22` sharp, variant-pure, visually inspected views covering all core exterior angles, key movable states, and operational patina). Whether a given airframe is modeled at `hero_airframe` or `fleet_airframe` triangle/texture budgets is strictly a downstream modeling call made in Codex (`queue.toml` / `$new-exterior`), never a reason to gather thinner references.

> **Operational-Primary & Zero-Monument Rule:** Active in-service flight-line / flying / live-airshow aircraft (`operational_active`) plus orthographic engineering drawings (`technical_drawing`) are the **primary authority** (`>= 65%` of every pack; target `>= 70%`). Intact wheeled museum aircraft (`museum_intact`) are **strictly secondary** (`<= 35%` cap, quarantined in a separate section of `SOURCES.md`, and limited to hard-to-get macro/bay close-ups verified un-stripped against active references). **Outdoor pillar/pole/pedestal gate guardians, city-park memorials, and stripped/demilitarized hulks (`monument_or_stripped`) are hard-banned.**

## Step 1: Quiet Catalog Lookup & Interactive Wizard

1. Silently check `../ocs-local/data/catalogs/aircraft.toml`, `../ocs-assets/queue.toml` (when present), and existing folders in `reference_docs/visual_refs/owner_study/` for matching platform specs (`platform_id`, `display_name`, `hardpoint_stations`, `seat_count`, `engine_count`, `intro_year`, `default_liveries`) and check `reference_docs/papers/` + `reference_docs/real_manuals/` for existing local manuals.
2. Ask **only** for parameters not already stated by the user in one concise interactive wizard (`ask_question` in Antigravity, `request_user_input` in Codex, or one numbered message if neither tool exists):
   - **Exact aircraft, block/variant & era** *(skip if unambiguous; pre-fill catalog matches first, e.g., `1986 MiG-29A (9.12) Fulcrum-A`)*
   - **Include personal local study files?** `None (public clean-room sources only)` vs `Ingest files from a local folder path`

## Step 2: Strict Clean-Room, Licensing & Specimen Authenticity Firewalls (Non-Negotiable)

### 2A. Provenance & Licensing Tiers (`license_tier`)

Every file placed in the study folder MUST belong to one of these four explicit provenance tiers:

| Tier (`license_tier`) | Permitted Sources | Usage Rule |
| :--- | :--- | :--- |
| `US_FEDERAL_PD_17USC105` | U.S. federal-employee works (`NASA TP/SP/TM`, `USAF`/`USN`/`DoD`/`NMUSAF`/`DVIDS`/`NARA`/`CIA FOIA` public-domain photos & manuals) | Study & dimensional measurement; never bake verbatim photos into `.glb`/`.ktx2`. |
| `OPEN_LICENSE_STUDY` | Verified `CC0`, `Public Domain`, `CC BY`, or `CC BY-SA` operational & intact-museum photos & drawings (e.g., Wikimedia Commons API verified license metadata) | **Strictly study-only**; record exact author, license, and source URL; never bake pixels into deliverables. |
| `FACT_EXTRACTION_17USC102B` | Contractor-authored gov technical reports (`NASA CR-*`, `AFFDL-TR-*`, `DTIC` Dist. A), published unclassified flight manuals, museum data sheets | Extract **strictly uncopyrightable physical measurements, tables, angles & facts (`17 U.S.C. § 102(b)`)** into clean-room `SPEC_SHEET.toml`; never copy prose or bake figures. |
| `OWNER_LOCAL_STUDY` | Personal photos/drawings provided directly by the user | **Strictly study-only**; SHA-256 + dHash locked in `PROVENANCE.json`. |

### 2B. Specimen Condition Tiers (`specimen_condition` — Mandatory on Every View)

Every view MUST declare its exact `specimen_condition` and obey strict operational-primary limits:

| Condition (`specimen_condition`) | Definition | Policy & Share Rule |
| :--- | :--- | :--- |
| `operational_active` | Active in-service flying, taxiing, live flight-line, or active flying-display aircraft with intact combat equipment, real glazing, working engines/nozzles, real antenna arrays, loaded oleo weight, and authentic operational patina | **Primary modeling authority.** Together with `technical_drawing`, MUST comprise **`>= 65%`** of the pack (target `>= 70%`) and back at least `4/5` (target `5/5`) whole-airframe core buckets (`profile_port`, `profile_starboard`, `front_nose_intake`, `tail_nozzle`, and `top_planform`/`belly_weapons`). |
| `technical_drawing` | Orthographic 3-view, flight manual general arrangement, or engineering station plate | **Primary dimensional authority** (typically 1–2 views). |
| `museum_intact` | Complete, un-gutted museum airframe standing on its own wheels, visually cross-checked against an active `operational_active` reference for intact glass, sensors, guns, antennas, and control surfaces | **Strictly secondary (`<= 35%` cap).** Reserved for macro/underside close-ups impractical on a live ramp (deep wheel-well bays, recessed cannon barrels, axial intake compressor faces). Quarantined under `Secondary Intact-Museum Supplemental Views` in `SOURCES.md`; MUST record >= 40 chars of `limits` noting verified intact features and museum caveats (FOD plugs, repaints, unloaded oleos). |
| `monument_or_stripped` | Outdoor pillar/pole/pedestal gate guardians, city-park memorials, or demilitarized hulks with painted-over/opaque canopies, welded-shut intakes/exhausts/guns, stand-in sheet-metal sensor housings, sawn-off aerials, or steel gear cradles | **HARD-BANNED.** `build_study_pack.py build` rejects `monument_or_stripped` outright and blocks monument/park keywords on any view. |

**Hard Prohibitions (Never Violate):**
- **ZERO** pillar/pole/pedestal gate guardians, city-park memorials, or stripped/demilitarized museum displays (`monument_or_stripped`).
- **ZERO** external flight-simulator wikis, mod portals, game screenshots, game textures, or 3D model files (`.obj`, `.fbx`, `.blend`, `.glb`, `.dds`, `.ktx2`, `.edm`, `.lod`).
- **ZERO** watermarked/paywalled stock agencies (Getty, Alamy, Shutterstock, iStock) or scraped All-Rights-Reserved galleries (e.g., Airliners.net / JetPhotos copyrighted rips).
- **ZERO** bypassing login walls, paywalls, or anti-bot/CAPTCHA gates.
- **ZERO** committing downloaded references to Git — keep all outputs strictly inside `.gitignore`d `reference_docs/visual_refs/owner_study/<slug>_exterior/`.

## Step 3: Research & Gather Operational-Primary, Variant-Pure Coverage

1. **Search Operational & Flight-Line Archives FIRST (Never Start with Museums)**:
   - Use the bundled Wikimedia Commons helper, which now inspects Commons categories + metadata, excludes monument/park displays by default, and ranks `operational_candidate` results ahead of `museum_candidate` hits:
     ```powershell
     python "<skill_dir>/scripts/build_study_pack.py" search-commons --query "MiG-21bis" --limit 30
     ```
   - Prioritize **active operational sources** first: U.S. Federal Public Domain (`DVIDS`, `defenseimagery.mil` / NARA / USAF / USN / USMC / NASA, `Soviet Military Power`, NATO/allied exercises), active-service Wikimedia categories (`Category:<Aircraft> in flight`, `Category:<Aircraft> in <country> service`, active airbase & airshow flying-display categories).
   - Consult intact-museum categories **only second**, strictly to fill isolated macro angles (wheel wells, recessed cannon muzzles, axial intake compressor faces, bare unloaded pylons) that cannot safely be photographed on a live flight line.
   - Search `NASA NTRS` / `DTIC Distribution A` / `NMUSAF` / `DVIDS` / `reference_docs/_text_index/` for authoritative principal dimensions, station drawings, gear stance, and weapon stations.
2. **Target All 9 Core Hero Exterior Buckets (Operational-Primary, Variant-Pure, Non-Redundant)**:
   Aim for `14–22` sharp, visually verified images (`>= 750 px` long side, `>= 500 px` short side; target `>= 1400 px` for archival operational scans and `>= 2000 px` for museum/3-view shots, with `>= 2000 px` pack median) covering:
   - `ortho_3view`: Orthographic top/side/front 3-view or manual general arrangement (`technical_drawing`)
   - `profile_port` & `profile_starboard`: Clean broadside silhouettes, panel breaks, and loaded operational ground-stance pitch attitude (**must be backed by `operational_active`**)
   - `front_nose_intake`: Head-on / front-3/4 elevation, radome/shock cone, pitot booms + AoA vanes, **uncovered open intake ducts & ramps**, splitter plates, chin sensors (**must be backed by `operational_active`**)
   - `canopy_spine`: Windscreen bow, transparent glazing, open & closed canopy frame/hinge, dorsal spine taper
   - `top_planform` & `belly_weapons`: Wing sweep/fences/LEX, ventral fin, speedbrakes, cannon pack, weapon pylons & stores (**at least one backed by `operational_active`**)
   - `gear_wells`: Nose and main landing gear struts, wheel hubs, gear doors, bay interiors (or skids/struts for rotorcraft; active ramp gear shots preferred, intact-museum macros permitted as secondary)
   - `tail_nozzle`: Vertical fin tip, rudder, stabilator hinge/anhedral, drag-chute fairing, uncovered exterior & interior exhaust nozzles (**must be backed by `operational_active`**)
   - `markings_wear`: Period tactical stencils, authentic **active operational color** finish/sheen, and physically causal soot/wear patterns (**strictly `operational_active`**)
   - **Movable / Variant States**: Capture signature mechanical configurations on live aircraft where applicable (variable-sweep detents, folding ventral fins, open split wingtip/fuselage airbrakes, deployed flaps/slats/drag chutes, open canopy, rotor mast & blade-fold details).
3. **Visually Inspect Every Candidate + Run the 6-Point Anti-Stripping Gate Before Locking**:
   - Inspect candidate pixels (`read_file` / contact sheets) to reject mislabeled variants (e.g., twin-seat trainers, prototypes, or later modernized blocks) AND apply the **6-Point Anti-Stripping Visual Gate** to every static/museum candidate (cross-checking against an active `operational_active` photo of the exact variant):
     1. **No pillar/pedestal mounts**: Reject any aircraft mounted on a pole, pillar, pedestal, plinth, or welded steel gear cradle.
     2. **Real transparent glazing & optics**: Reject any painted-over/opaque canopy, fogged replacement acrylic, or blanked-over laser/IRST/FLIR optical window (`Klen-PS`, `TP-23`, HUD).
     3. **No gutted engines or welded plates**: Reject engineless hollow ducts, welded sheet-metal intake/exhaust caps, or pedestal pipes inside tailpipes (removable FOD plugs are allowed on at most 1–2 secondary intact-museum views only when operational views show uncovered ducts and nozzles).
     4. **Intact gun, pitots & antenna suite**: Reject airframes with plated-over gun troughs, sawn-off pitot/AoA probes, or stripped IFF/RWR/VHF/UHF aerials and flare racks for any whole-airframe view.
     5. **Intact control surfaces & real pylons**: Reject welded-shut/removed flaps, slats, or airbrakes, and crude dummy stand-in pylons.
     6. **No heavy monument brush-repaints**: Reject thick glossy commemorative park repaints that bury panel lines, fasteners, and stencils.
   - Mark any unavoidable secondary-variant fallback honestly as `secondary_family_context` and state explicitly in `limits` what does NOT apply.

## Step 4: Build & Verify the Locked Study Pack

1. Write a clean JSON input manifest (`_intake.json`) describing the verified `views` (including mandatory `specimen_condition` on every view), principal `dimensions` (every number tagged with its exact `17 U.S.C. § 102(b)` primary source), `signature_features`, and `uncertainties`, then run:
   ```powershell
   python "<skill_dir>/scripts/build_study_pack.py" build --spec <intake.json>
   ```
   The script deterministically enforces clean-room domain/extension/license/resolution **and anti-monument/specimen-condition** firewalls, stages views cleanly so rebuilds never leave orphan files, computes `SHA-256`, 64-bit perceptual `dhash_hex`, and `luma_std`, generates `PROVENANCE.json` (`schema_version = 2`), `SPEC_SHEET.toml`, and split Primary/Secondary `SOURCES.md`, and checks `.gitignore` in the target repository.
2. Verify hashes, licenses, specimen conditions, and `.gitignore` status cleanly across both `ocs-local` and `ocs-assets`:
   ```powershell
   python "<skill_dir>/scripts/build_study_pack.py" verify --pack-dir "<pack_dir>" --repo "<repo>"
   ```

## Step 5: Mandatory Quantitative & Visual Quality Evaluation (Plus One Remediation Pass)

After building and verifying the pack, **always** evaluate the actual files written to disk before reporting completion:

1. **Run the Deterministic Quantitative Evaluator**:
   ```powershell
   python "<skill_dir>/scripts/build_study_pack.py" evaluate --pack-dir "<pack_dir>" --repo "<repo>"
   ```
   This computes a reproducible `/ 10.0` scorecard directly from disk artifacts across **6 weighted dimensions** (`angle_coverage` 25%, `specimen_authenticity` 25%, `variant_purity` 15%, `resolution_sharpness` 15%, `depth_color_diversity` 10%, `spec_sheet_completeness` 10%) gated by binary integrity, **zero `monument_or_stripped` views**, **`<= 35%` `museum_intact` cap (`>= 65%` operational + technical drawing)**, and operational backing across core whole-airframe buckets.
2. **Conduct a Cold Visual Audit on the Saved Views**:
   Inspect a contact sheet (or individual saved files in `views/`) to verify the five visual-only hero checks that pixel metrics cannot prove:
   - **Zero stripped/monument artifacts**: Confirm zero pillar/pedestal mounts, zero painted-over opaque canopies, zero welded exhaust/gun plates, and intact antennas/sensors on all whole-airframe shots.
   - **Uncovered internals**: Confirm intakes, exhausts, and key sensor apertures are open/visible on operational or verified intact-museum views (not FOD-plugged in every front/rear shot).
   - **Movable & operational states**: Confirm signature mechanical states (sweep detents, folding fins, open airbrakes, open/closed canopy, deployed flaps/slats/chutes, rotor head) are clearly shown on live aircraft where possible.
   - **Framing & cleanliness**: Confirm extremities (pitot booms, wingtips, tail tips) are uncropped and free of watermarks or heavy occlusions.
   - **Operational patina**: Confirm authentic active-service color wear, soot, and matte sheen are represented across multiple operational shots.
3. **Remediate Once if Needed**:
   - If `overall_quantitative_score < 8.8 / 10`, `ready_threshold_met == false`, `museum_intact_ratio > 0.35`, any core whole-airframe bucket is `museum_only`, any core angle bucket is missing, OR the cold visual audit flags any stripped feature or concrete modeling blocker, run **one targeted gap-closing pass** to add/swap the missing operational views, then re-run `build`, `verify`, and `evaluate`.
4. **Final Report**:
   Report back to the user in plain English: exact folder path, view count by angle & `specimen_condition` split (`operational_active` / `technical_drawing` / `museum_intact`), principal dimensions locked in `SPEC_SHEET.toml`, the **final deterministic `/ 10.0` quantitative scorecard + visual audit verdict**, any remaining unavoidable ceilings/uncertainties, and confirm that **`$new-exterior <slug>`** in Codex/Astra will now discover and use this folder automatically.
