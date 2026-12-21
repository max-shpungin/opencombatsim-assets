# OpenCombatSim Assets (`opencombatsim-assets`)

Clean-room procedural 3D glTF 2.0 (`.glb`), `KTX2` PBR (`BC7`/`BC5`), and `48 kHz` dry mechanical foley `.wav` asset repository for **[OpenCombatSim](https://github.com/max-shpungin/opencombatsim)**.

## Licensing

- **3D Models, Textures & Foley Audio (`assets/`, `prototypes/**/*.glb`, `*.ktx2`, `*.wav`)**: Licensed under **[Creative Commons Attribution-ShareAlike 4.0 International (`CC BY-SA 4.0`)](LICENSE)** (`Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors`).
- **Blender Generators, Tooling & Review Harness (`tools/blender/`, `tools/proto/`, `tools/asset_review/`)**: Licensed under **[`LGPL-3.0-only`](LICENSE-CODE)** (`MIT OR Apache-2.0` on UE5 C++ host harness files).
- **Zero CLA / Zero DCO**: Contributions follow standard `inbound = outbound` open-source licensing. Never commit external simulator meshes/textures/audio or `reference_docs/` visual reference images.

## Dual-Repo Local Setup (Sibling Checkout + `reference_docs` Junction)

Clone alongside `opencombatsim` (`ocs-local`) and open the shared multi-root workspace `..\ocs.code-workspace`:

```powershell
# From C:\Users\<you>\Projects\
git clone https://github.com/max-shpungin/opencombatsim.git ocs-local
git clone https://github.com/max-shpungin/opencombatsim-assets.git ocs-assets
cmd /c mklink /J "ocs-assets\reference_docs" "ocs-local\reference_docs"
```

## Contract-Driven Astra Workflow

See [AGENTS.md](AGENTS.md) for the complete 10-category spectator-grade VR `.glb` budget matrix, tier-proportional pass depth, locked `tools/asset_review/` review harness rules, and anti-rabbit-hole stopping criteria.

```powershell
# Claim next task from queue.toml (creates proto/<id> branch)
python tools/proto/start_next_task.py

# Validate repo catalogs, queue.toml & Gate 1D copyrights
python tools/proto/verify_assets_repo.py

# Validate an asset manifest against sibling ocs-local's ocs-runner
..\ocs-local\target\release\ocs-runner.exe check-asset --manifest prototypes/<id>_<slug>\asset_manifest.toml

# Build offline strict-CSP visual review packet (<= 20 MB)
python tools/asset_review/build_review_packet.py --manifest prototypes/<id>_<slug>\asset_manifest.toml --out prototypes/<id>_<slug>\review_packet.html
```
