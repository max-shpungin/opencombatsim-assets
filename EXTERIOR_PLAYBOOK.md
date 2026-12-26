# Aircraft & Rotorcraft Exterior Production Playbook (`EXTERIOR_PLAYBOOK.md`)

Read this alongside [AGENTS.md](AGENTS.md), [ART_DIRECTION.md](ART_DIRECTION.md), [ASSET_CONTRACTS.md](ASSET_CONTRACTS.md), and the selected [queue.toml](queue.toml) entry whenever building a `hero_airframe`, `fleet_airframe`, or `fleet_rotorcraft` slice.

Astra owns modeling methods, surfacing choices, and visual direction. This playbook distills the hard lessons from the first production fighter exterior (`f5e-exterior`) so future aircraft ship in **3 clean milestone passes** without late silhouette rewrites over baked `4K` maps, post-hoc decimation damage, or runaway `_renders/` disk usage.

---

## 1. Lock Variant, Dimensions & Shared Sources Before Surfacing

1. **Freeze the Exact Configuration First (`SOURCES.md`)**:
   - Lock the exact block/variant, radome/intake/LEX/RWR/antenna configuration, overall length/span/height against `SPEC_SHEET.toml` and primary flight manuals, and default markings scope **before** unwrapping final `4K` UVs or painting textures.
   - Distinguish functional airframe stencils from replaceable individual tail-number/operator decal regions (`P-12e-01`) so changing an individual aircraft identity never requires repainting the shared `4K` skin.
2. **Pull Passive Canopy Interiors (`StationView_*`) From Current Accepted Cockpit Sources**:
   - When an exterior embeds a simplified, non-moving cockpit bay insert (`StationView_*` / seated crew & tub visible through `OCS_CANOPY_GLASS`), source geometry from the **latest accepted cockpit components** (e.g., remodeled grips, corrected sight/hood, and verified seat datums)—never from superseded early blockouts.

---

## 2. Three-Pass Exterior Milestone Sequence

### Pass 1 — Budget-Native Neutral Clay, Orthographic 3-Views & Kinematics
- **Prove Proportions in Neutral Material Inside the Target `LOD0` Ceiling**:
  - Validate silhouette, cross-section transitions, intake/exhaust depths, canopy-to-sill seating, and negative spaces in neutral gray clay **at or inside the `LOD0` triangle ceiling** (`<= 150k` across `hero_airframe`, `fleet_airframe`, and `fleet_rotorcraft` — remember budget is a ceiling, never a target; `fleet_*` retains strict `<= 30k / 6k / 900` `LOD1–LOD3`, `<= 30..3` prims, and `<= 6` materials) **before** painting `4K` panel seams, rivets, or wear.
  - Check **orthographic top, side, and front views** against manual 3-views alongside perspective photographs. Perspective photos alone can mask sweep errors, LEX break offsets, tip-rail overhang errors, and reversed intake-lip stagger until late review.
- **Protect Circular Fittings & Edge Flows Directly (Avoid `4x` Master Quadric Collapse)**:
  - Author round navigation lamps, pitot/AoA probes, wheel rims, gun muzzles, and nozzle petals directly at target segment counts (or lock their perimeter rings). Never rely on unconstrained post-hoc quadric decimation from an oversized (`400k–600k` tri) master, which crushes circular fittings into jagged polygons and buries flush fasteners under chorded skin.
- **Single-Root Rigging & Full-Travel Clearance Sweep**:
  - Keep the glTF hierarchy under a single clean root. Never parent standalone non-skinned meshes (such as morph-target tire carcasses) directly under nodes that are also referenced in `skins[*].joints`, because stock UE 5.9 Interchange absorbs skeleton joints as bones and drops bone-parent world offsets on child static/morph meshes.
  - Verify full-travel gear retraction, multi-leaf door schedules, speedbrake/store clearances, independent control surfaces, and all `Station_*` clearance envelopes before moving to `4K` surfacing.

### Pass 2 — Conformal UVs, Normal-Driven Pressed Sheet Metal & Causal Wear
- **Conformal / Cylindrical Unwraps on Curved Surfaces (Zero Side-Planar Smear)**:
  - Unwrap curved lower bellies, boundary-layer splitters, intake cheeks, fairings, and nacelles with conformal, cylindrical, or follow-active-quads projections. Never side-project curved undersides onto `< 1` texel, which stretches panel lines and grime into jagged bands.
- **Pressed Metal in `+Y` Normals & Roughness — Not Albedo "Pencil" Lines**:
  - Real aircraft panel joints and flush fasteners read primarily through opposing-flank `+Y` normal micro-bevels, subtle sheet-metal crown/oil-canning variation, and ORM roughness/AO micro-contrast—never dark albedo strokes or dark rings painted onto flat normals.
- **Physically Causal Weathering**:
  - Tie soot, hydraulic streaks, leading-edge erosion, and boot scuffs strictly to airflow direction, gun ports, vents, actuator hinges, and crew/maintenance walkways—avoid uniform procedural noise or isolated dark blotches.

### Pass 3 — Silhouette-Protected `LOD1–LOD3`, `20 MiB` Packet Budget & Tracked Generators
- **Protect Defining Silhouettes Across `LOD1–LOD3`**:
  - Preserve overall dimensions, probe tip, tip rails/adapters, twin nozzle mouths, `PilotSocket_*`, `DesignEye_*`, all `Station_*` frames, and required `ocs_part` articulations across levels (`>= 96%` threshold footprint IoU at switching distances; verify `50 m`, `300 m`, and `2 km` in UE 5.9).
- **Check the `20.00 MiB` `review_packet.html` Budget Early**:
  - `tools/asset_review/build_review_packet.py` base64-encodes `LOD0 + LOD1 + LOD2 + LOD3 + evidence/ue5.png` into a single `<= 20.00 MiB` (`20,971,520 B`) HTML file (`base64` adds `~33%` overhead). Keep `LOD1–LOD3` binary buffers compact (omit unused attributes/animations from runtime GLBs and keep `evidence/ue5.png` concise) so the 4-LOD packet fits cleanly within `20.00 MiB`.
- **Commit All Generator Source Outside Gitignored `_renders/`**:
  - Every script required to reproduce `LOD0` and `LOD1–LOD3` MUST live in tracked `<task_dir>/` or `tools/blender/` with SPDX headers—never leave the winning `LOD0` generator exclusively inside gitignored `_renders/`.
- **Run Objective Exterior Pre-Flight Before Independent Visual Review**:
  - Run `python tools/proto/verify_exterior.py --manifest <task_dir>/asset_manifest.toml` alongside `..\ocs-local\target\release\ocs-runner.exe check-asset` before freezing digests for independent review.

---

## 3. Scratch Disk Discipline (`<= 3.0 GiB` Active `_renders/` Target)

1. **Reuse 1–2 Overwritten Scratch Directories**: Write iterative UE captures and Blender checks into a fixed `<task_dir>/_renders/scratch/` folder rather than spawning dozens of unique timestamped/hashed render directories.
2. **Delete Raw 24-fps Frame Sequences Immediately**: After verifying a UE motion sweep or encoding a diagnostic clip, delete raw multi-hundred-frame `.png` sequences right away (`finish_task.py` also auto-prunes transient `_renders/` media upon receipt commit while preserving `preserve/`, `owner_refs/`, `deps/`, and `.py` scripts).
3. **Avoid Duplicate Uncompressed Viewer GLBs & `.zip` Archives (`B08` Standalone Preview Rule)**: Never accumulate `100+ MB` uncompressed-PNG standalone `.glb` copies or `.zip` bundles across iterations. When a standalone, fully textured and animated preview GLB is exported for interactive inspection alongside UE 5.9 captures and the locked `<= 20.00 MiB` `review_packet.html`, write strictly **one overwritten non-shipping file** at `<task_dir>/_renders/preview/<slug>_preview.glb` (`<= 2K` embedded PNG/WebP textures, mandatory `CC BY-SA 4.0` copyright embedded, never committed, never listed in `asset_manifest.toml`). Under `B08`, bind preview freshness in `exterior_project.json` to `source_lod0_sha256`, `source_texture_sha256`, `component_input_sha256`, `animation_def_sha256`, `export_config.config_sha256`, and `preview_sha256`. UE 5.9 remains visual authority; standalone previews stay intact on sandbox checkpoints and are pruned on production `finish_task.py` receipt commits (reproducible on demand from tracked generators).
4. **System Cache Firewall**: Never delete or touch files outside `<task_dir>/_renders/` (never touch NVIDIA DXCache, `%LOCALAPPDATA%`, Unreal Engine installation caches, or `..\ocs-local\target`).
