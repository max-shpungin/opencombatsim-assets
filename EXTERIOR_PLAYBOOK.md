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

## Exterior construction review

Apply this to every fixed-wing and rotorcraft exterior, including staged and autonomous sandboxes, directed production, queue work and revisions. Review the whole installed model at the intended camera distance. Preserve the chosen pass budget and cadence. A progress report on clay clears shape only. Approval of a finished exterior requires convincing construction everywhere the player can see.

### Before modeling and surfacing

1. List the actual fitted assemblies from the exact variant and two study angles. Include the inherited kit, opposite side, underside, openings, distinctive equipment and areas left visible with stores removed. Trace each to its references in `SOURCES.md`. Add a named row for each distinctive fitting that the common list would otherwise hide. For a family, do this for each member.
2. Model the section and the attachment together. Check the free edge from behind, the contact with the skin at a grazing angle and the negative space from the front. Show appropriate thickness, joints, lips, pivots and visible depth. Validate any deliberate gap against motion and references. A real thin plate can be simple. Do not invent fasteners or internal machinery. Allow textures to describe flush detail only after the unpainted shape holds up.
3. Before surfacing, run `python tools/proto/inspect_exterior_geometry.py <lod0.glb>`. Inspect the indicated mesh-local positions in neutral clay. This advisory scan finds flat opaque islands within triangle primitives, including separate sheets and some coincident faces. A split at a material boundary can be legitimate. The scan also flags long tapered strips with a fourfold or greater change in width across a similar turn in the normals. Sweep a grazing highlight across those strips. Where the reflection breaks into radial bands, check the spacing of profile stations along the taper. Record the disposition of suspect groups in the associated area observations. The scan cannot judge curved stand-ins, contact, silhouette, intentional gaps or whether a dark face is a convincing opening.
4. Walk the model in both directions. Check upper and lower surfaces, both flanks, nose-on and tail-on, then wheel or skid height. At 3–8 m in UE for fleet and 5 m for hero, include views into openings, across joints and underneath overhangs. Use closer views to isolate defects. Always inspect a second revealing angle. Keep neutral and grazing light, with sufficient fill to read the underside. Verify LOD, pose and geometry against the actual export. Reproduce HTML complaints in source or UE. A shadow or alpha issue confined to HTML gets a separate disclosure.
5. Give a fresh independent reviewer the exact variant, relevant references, neutral area names and frozen current views. Ask them to find the least convincing geometry, including untouched parts. Withhold prior verdicts. Reconcile earlier criticism afterwards and require a same-angle retest plus a second angle. Split large view sets by assembly. Return visible stand-ins, unexplained holes, detached or intersecting parts, crude caps and hidden or unverified construction to the worker within budget. At the cap leave an incomplete checkpoint.

### Close inspection before handoff

Hold hero and fleet LOD0 to the same construction standard at the near end of the spectator range. The wider views above establish continuity across the airframe. Add the following checks before sending surfaced geometry to an independent reviewer. Run the geometry scan on clay during construction as well. A blocked check means repair or checkpoint within the existing pass limit. Never use a failed inspection as an owner approval packet.

1. Export the actual assembly. In neutral clay trace every hose to both terminations, each brace through its joint and the leg into its pivot. Inspect every wheel face, axle, fork, guard, main and nose door, bay line and clamp. A wheel bay photo cannot clear the wheel. Inspect opposite sides and repeat the same checks on every instance of a fitting, including empty pylons.
2. Inspect the root, free edge and end view of each vane, probe, fairing, hinge cover and rail. Check fixed and moving pieces separately, then together. Check that a narrow control gap follows the intended edge, retains backing where the study shows it and has actual pivot support. Look under the tail housing and along both stabilator shoulders. Examine bore rims axially and from the side. Reject visible mesh crossings, hanging ends, intersecting sleeves, paper edges, inappropriate smooth normals, and unresolved primitive shapes even when the part count or placement is right.
3. Use the scan below to locate possible contact defects. Repair hard failures and inspect each remaining group. Check for fitting edges emerging through the parent and for abrupt changes along a seam. A deliberate inset needs a reference and a convincing return. Avoid smoothing across a flat machined rim. Allocate polygons by visible profile and remove hidden duplication before reducing profile quality. Preserve rig pivots and budgets.
4. Review at 1.5 m in the UE editor with neutral fill and angled light. Keep the same parked pose and the same export. Aim into the joint, then across it. Show both endpoints of a hose and its support, using additional views as necessary. Use a separate primary image for each detail below. Include a second sightline and a direct retest of reported trouble spots. Read warnings and service text in the native texture and in the engine. Increase local lettering resolution through UV allocation or a dedicated marking chart. Enlarging a coarse glyph does not restore its strokes.

Run from the assets root, using the actual task directory and model stem.

```powershell
blender -b --factory-startup --python-exit-code 1 -P tools/proto/scan_exterior_contacts.py -- "$task/aircraft.glb" --out "$task/aircraft.contacts.json"
if ($LASTEXITCODE) { throw 'Resolve overlapping faces before inspection' }
python -B tools/proto/exterior_preflight.py --task $task --lod0 aircraft.glb --tier fleet_airframe --register "$task/inspection_inputs.json"
```

The second command repeats the scan and checks the detail register before handoff. Add `--mig21` for the bis. Run these commands explicitly in every workflow. The shared evidence check also validates the frozen reports on passing review. Include both sidecars and cited texture files in the candidate file list, with all cited captures in `ue_captures`. The register uses the same `ue_captures` and `sha256` maps as the review. Paths there are relative to the task root. Keep the reports internal.

**Retesting interrupted details.** Author a complete cover or omit it at a verified opening. Test the entire perimeter after all masks have been applied. Check the endpoints of rivet runs and seals, especially at the boundary between two surfaces. Inspect both flanks from normal and tangent angles. Where a return crosses a seam, take a filled clay view along its foot. A single visible point on the joint cannot establish continuity.

For repeatable views, use `python -B tools/proto/inspect_exterior_continuity.py --task $task --spec $traces` to screen known features. A trace file has a `sources` array. Each source gives a task-relative `path`, pixel `size` as [width, height] and named `checks`. For a registered UE frame include the `camera` fields listed in the script, copied from the locked camera. Each check gives `name`, `line` as two pixel coordinates or `circle` as [x, y, radius] with `sectors`, perpendicular `tolerance_px`, `signal`, `minimum` and `allowed_gap` in consecutive samples. Use `normal_xy` for native unsigned BC5 relief, or `green` or `red_minus_green` for contrasting edges in UE. Calibrate against an intact neighboring feature and a known interruption. Preserve the failed trace and original evidence. Reproject explicitly if the layout or view changes. Exit 1 flags a break for inspection. These samples alone cannot determine fit, shape accuracy or the cause of a gap.

**Reading the scan.** It examines opaque triangle surfaces of the assembled GLB in its default pose, including shared UV seams and rigid batches. The report gives point coordinates in glTF scene metres and the part, node, primitive and triangle IDs. Duplicate faces and exposed co-oriented coplanar overlaps above 0.5 mm² block review. Multiple triangle pairs can describe one defect. Open edges from 12 mm, smooth folds over 75° on edges from 3 mm, and shallow crossings under 35° are investigation points. These are screening thresholds. The scan samples visibility and can miss cracks, occluded contacts, near-plane bin boundaries and movement. It cannot establish mechanical plausibility. Check untouched areas too.

**Writing the detail register.** Put `aircraft.details.json` beside `aircraft.contacts.json`. Use these fields.

- `frames` contains the keyed camera records from the UE capture job. Each record carries `level` (0), `glb_sha256`, PNG `sha256`, `eye_cm`, `aim_cm`, horizontal `hfov` in degrees, `resolution` as width and height, and `pose`. Use a common aircraft frame and fixed orientation. The primary aim must fall within 2 m at 800 pixels per metre or better. The second sightline must differ by at least 20° and include the original aim inside the central field. Projection alone does not prove visibility.
- `targets` maps the common and applicable type-specific names in [exterior_preflight.py](tools/proto/exterior_preflight.py) to pairs such as `{"capture":"nose_fork","crosscheck":"nose_back"}`, using frame keys. For absent optional equipment use `{"not_fitted":"reference and reason"}`. A passing independent observation must cite the corresponding PNGs. Keep separate coverage for `nose_gear`, `main_gear`, `wheel_hubs`, `gear_lines` and, on fixed-wing aircraft, `tail_hinges`.
- `investigations` is a list with a row for each remaining `kind` and `part` (first face owner). Include `capture`, `crosscheck`, `status` of `intentional` and a distinct `construction` explanation of the studied fit. Both images must frame at least one common measured point with a small border. The point must meet the primary distance and pixel density limits. At least one view must have a clear sightline to that point. Register the parked aircraft with zero camera roll and aircraft-relative UE coordinates in centimetres, mapping glTF metres (x, y, z) to (-100z, 100x, 100y). The Blender rescan casts rays against the exact opaque geometry. Use `--details <model>.details.json` with the contact scanner to check the sightlines before submission. Inspect all locations in a group and retain extra views. A single unexplained witness keeps the group open. Empty scans use an empty list. There is no exception for hard failures.
- `lettering` lists each legible stencil family. Record `legend`, `texture_sha256` and `native_rows` from the generator. Use the lesser of the independent source glyph height and the cap height on the native atlas, before enlargement. The initial screening floor is 16 rows. For vector sources use the rasterized native height. Verify these declarations against the source and judge the actual text in UE. Aircraft without service text may give a `not_fitted` reason outside the MiG study.

### Review evidence

For initial clay approval, assess the exterior in neutral views and list each planned secondary rebuild with the part, what is wrong and the fix due before surfacing. Resolve primary shape issues first. Inspect construction again before paint and confirm it in UE on surfaced LOD0. A combined two-pass job still needs the internal clay check. Only the initial clay checkpoint allows planned items. The final check follows the exported aircraft through its intended states and LOD changes. Keep technical evidence internal. Give Max the strongest comparisons, decision, outstanding issues and the stage responsible for each.

| Coverage keys | What to inspect |
| --- | --- |
| `skin_roots`, `glazing`, `tail` | Section flow, root blends, glazing seats, fin edges, caps and joints |
| `intakes`, `exhaust`, `openings` | Lips, duct and nozzle depth, internal silhouettes, vent and speedbrake recesses |
| `sensors`, `fairings`, `mission_fit` | Probe bases, vanes, aerials, scoop throats, housings and variant equipment |
| `belly`, `gear_bay`, `gear_doors`, `pylons` | Lower seams, gear or skids, bay walls and line routing, rails, mounting feet and empty stations |
| `wing_hinges`, `wing_tips`, `stabilizers` | Fixed wing only. Check profiles, fences, ends, control gaps, pivots and tailplane roots |
| `rotor_hub`, `rotor_blades`, `anti_torque` | Rotorcraft only. Check mast, links, grips, blade roots and tips, tail drive or alternate arrangement |
| `markings` | After clay. Inspect paint edges, stencil placement, seams and decal contact |

The [shared evidence check](tools/proto/exterior_review.py) uses a table keyed by these areas. Add aircraft-specific rows. For MiG-21bis include `sill_spine`, `intake_deflector`, `side_probe`, `ventral_fin`, `aft_body`, `fin_tip`, `pitot`, `shock_cone`, `gun_housing`, `muzzle` and `speed_brakes`. Record the actual finding, a study identifier and two current PNG paths per area. Use distinct angles. A frame may cover related parts when both are clear. Cite at least six distinct views overall and two primary underside angles. A baseline shot never counts as a current view.

```json
{
  "fairings": {
    "status": "accepted",
    "reference": "SOURCES.md views 04 and 11",
    "capture": "evidence/scoop_front.png",
    "crosscheck": "evidence/scoop_rear.png",
    "observation": "The lip returns into the duct and the rear edge sits flush with the skin in the reverse view."
  }
}
```

Use `planned` with a specific `fix` only at initial clay for secondary work. Use `not_fitted` with reference and reason only for genuinely absent optional equipment (gear bay, pylons, mission fit, anti-torque system, stabilizers or tail). Only mission fit can be omitted on the MiG-21bis. Missing evidence, lack of time and an occluded feature are never reasons to mark an assembly absent.

- **Directed** — The independent reviewer's table goes in `coverage` on a passing airframe or finalization review. Keep it outside the frozen files. Rejections can report blockers immediately. Use the normal B08 plan and state transitions.
- **Staged or autonomous** — Before each handoff, save the inspection in the task directory. Include `ue_captures` (current view paths, neutral evidence for clay), `sha256` (GLB and image digests) and `exterior_coverage` keyed by task-relative LOD0 GLB path, each value the area table. Run the check below from the current assets checkout. Use `--clay` only at initial shape review, `--mig21` for the bis, and repeat `--lod0` for multiple variants.
- **Production** — Include the final tables per LOD0 in `production_review.json`. The finish check verifies evidence for each manifest. The reviewer judges reference fidelity, geometry and framing. The validator checks completeness and image identity.

```powershell
python tools/proto/exterior_review.py --task <task_dir> --tier <quality_tier> --review <inspection_file.json> --lod0 <relative_model.glb>
```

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
