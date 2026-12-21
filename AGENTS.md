# OpenCombatSim Assets — Contract-Driven Astra Governance (`AGENTS.md`)

> **Repository Role**: `opencombatsim-assets` (`C:\Users\Max\Projects\ocs-assets`) holds all clean-room procedural 3D glTF 2.0 (`.glb`), `KTX2` PBR (`BC7`/`BC5`), `48 kHz` dry mechanical foley `.wav` assets, headless Blender generators (`tools/blender/`), prototype queue tooling (`tools/proto/`), locked visual review harness (`tools/asset_review/`), and early UE 5.9 visual/VR/runtime-`.glb` testbeds (`prototypes/`).
> It pairs with sibling simulation repo **`opencombatsim`** (`..\ocs-local`, workspace `..\ocs.code-workspace`).

---

## 1. Contract-Driven Astra Autonomy

1. **Outcome + Engine-Interface Briefs**: Every `queue.toml` entry specifies *what* the player or spectator experiences and the exact engine interface contract (`quality_tier`, `LOD0..3` budgets, `OCS_*` materials, `ocs_control_id` / `ocs_part` / `PilotSocket_*` / `ISM` sockets) — never micromanaging internal Blender lofting or helper-script decomposition.
2. **Locked Shared Review Harness (`tools/asset_review/` is `READ_ONLY`)**:
   - *"Only the `.glb`/`.ktx2`/`.wav` ships."*
   - Asset tasks MUST **never** modify `tools/asset_review/build_review_packet.py` or ship bespoke per-task viewer HTML/JS workarounds. If an asset renders wrong in WebGL2 or headless UE 5.9, fix the `.glb` geometry, winding, UVs, `+Y` tangent-space normals, ORM packing, or control pivots.
3. **Read-Only Firewall on `proto/<id>` Branches**:
   - **Writable**: `prototypes/<id>_<slug>/**`, `prototypes/browser_harness/**`, `prototypes/ue5_harness/**`, `tools/blender/**`, `assets/prototypes/**`.
   - **STRICTLY READ-ONLY**: `tools/asset_review/**`, `tools/proto/**`, `AGENTS.md`, `queue.toml`, `LICENSE`, `LICENSE-CODE`, `README.md`, `.gitignore`, `reference_docs/**`, `reference_repos/**`.
   - `tools/proto/finish_task.py` enforces this firewall automatically on every `proto/<id>` commit.

---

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
| **1** | `hero_cockpit` | `<= 250k` (`1`-tier, seat-culled) | `<= 320` | `<= 24` | `4K/2K` `KTX2` (`BC7`/`BC5`); **1 shared emissive lamp/caution atlas**; `OCS_CANOPY_GLASS` fore-to-aft airflow UVs. |
| **2** | `hero_airframe` | `<= 150k / 45k / 15k / 4k` | `<= 55 / 8` | `<= 10` | `4K` mirrored weathered skin + `2K` decal cards (`KTX2`), decimated cockpit bay, `PilotSocket_*`, `ISM` store sockets. |
| **3** | `fleet_airframe` / `fleet_rotorcraft` | `<= 75k` (`50–65k` fighters) / `18k / 5k / 900` | `<= 30 / 3` | `<= 6` | Shared family sub-kits + `KTX2`; tinted clear canopy + pilot/seat silhouette; `ocs_part` gear & `RotorBlurDisc`. |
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
| `hero_cockpit` | **`4`** | (1) Shell & ergonomics -> (2) Primary controls & instruments -> (3) Markings, wear & 1 shared lamp atlas -> (4) Draw-call coalesce, `KTX2` & UE 5.9 parity. |
| `hero_airframe` | **`3`** | (1) Station loft, canopy & cockpit bay -> (2) `ocs_part` gear/doors/surfaces, panels & weathering -> (3) `LOD0..3`, `ISM` store sockets & UE 5.9 parity. |
| Family / Scenery / Early UE5 Packs | **`2–3`** | Shared sub-kit / atlas first -> variant assembly + `LOD0..3` -> Family Lineup scale-grid & UE 5.9 parity. |

- **Hard Stopping Rule**: Stop immediately once: (a) `ocs-runner check-asset` passes cleanly against `quality_tier`, (b) headless UE 5.9 capture matches WebGL2 concavity/materials/scale, and (c) close `1.5–8 m` spectator cameras + `50 m / 300 m / 2 km` LOD distance presets read crisply. Never spend extra passes on sub-millimeter unseen fasteners or detail below `< 50 mm` hardware shadow-culling thresholds.

---

## 5. Mandatory Session Loop

1. `python tools/proto/start_next_task.py` (reads root `queue.toml`, checks `ref_packs` & UE 5.9 via `tools/proto/ue5_env.py`, checks out `proto/<id>`).
2. Read `SPEC_SHEET.toml` + `CONTROL_INVENTORY.md` and inspect all `views/*` images before modeling.
3. Build reproducibly via `blender -b --factory-startup --python-exit-code 1 -P <script>.py` using `tools/blender/ocs_mil_std/` and `tools/blender/ocs_loft/`.
4. Validate against sibling `opencombatsim`:
   `..\ocs-local\target\release\ocs-runner.exe check-asset --manifest prototypes/<id>_<slug>/asset_manifest.toml`
5. Generate locked strict-CSP review packet (embedding headless UE 5.9 shots when `requires_ue5 = true`):
   `python tools/asset_review/build_review_packet.py --manifest prototypes/<id>_<slug>/asset_manifest.toml --out prototypes/<id>_<slug>/review_packet.html`
6. Record receipt & commit:
   `python tools/proto/finish_task.py --id <P-XX> --summary "<concise plain-English summary>"`
