# P-07 · UE5 Interchange control response

Open [the review packet](review_packet.html) locally. Pick one of four controls and a transition. **Overlay** lets you fade between the two UE captures. **Save trace** and **Save GLB** export the recorded data and the unchanged P-02 source. The [trace](interchange_pivot_click_trace.json) includes the off-target ray, every click and the imported metadata.

## Findings

UE 5.9.0 imported P-02 through `InterchangeManager.import_scene`. All 22 mesh components kept their parents, centimeter-scale pivots and 60 material slots. The test checks three sets of packed maps, seven textures, sRGB settings and the normal-map green flip. All 50 source fields on 12 controls matched both the component's `InterchangeUserData` keys and the mesh's `INTERCHANGE.<node>.ocs_*` tags. P-02 supplied no `ocs_sound_profile`, so each binding records its control kind as the fallback.

In two editor processes the 11 hits, one miss, switch values, poses, lamp parameters and step hashes matched. All 15 JPEGs also matched byte for byte on this machine. The transition index is the number of successful Rust simulation steps since creation. Seat occupancy takes step 1. Missing three-position switches initially return `NotFound` (shown as −1), so the bridge submits their center detent through the DLL and reads it back after step 2. The miss takes step 3. Clicks arrive on steps 4 through 14.

The default CI flight's F-16 module returned `NotFound` for the three other switch IDs even after accepting the input. The harness therefore selects the live friendly `A-10C` entry by platform ID in the same CI scenario. Its generic switch map preserves the original P-02 keys and integer detents. This establishes the panel-to-FFI round trip. Flap and speed-brake flight dynamics and F-5E systems remain untested.

## How it works

1. The editor compares the resulting actor hierarchy, component user data, mesh tags, material slots and texture bindings with the GLB. The only alignment is +90° yaw at the scene root. This maps glTF coordinates to UE world centimeters as `100 × (−z, x, y)`. Local coordinates retain the importer's `100 × (x, z, y)` convention. The editor uses imported LOD0 with Nanite disabled for these close views.
2. The test casts scripted visibility rays from the capture camera toward local points on the moving components. The native Motion bridge dispatches a left click to the actual hit component. Its delegate reads the current value, cycles to the next detent and submits the unchanged control ID with `ocs_unified_sim_actuate_switch`. P-05's procedural fixture remains separate. No procedural mesh participates in P-07.
3. The harness samples Rust and the visible components immediately after dispatch. Neither may change until `ocs_unified_sim_step` succeeds. Only `ocs_unified_sim_get_switch` and `ocs_unified_sim_get_cockpit_gauges` drive the following update. Each pair of images uses the same camera and records its step and hash. These are simulated step counts, independent of mouse, GPU and display latency.

| Imported control | Measured local movement |
| --- | --- |
| Gear handle | Roll −42° to 0°. The hub stays attached. |
| Flap lever | Roll +40°, 0°, −40°. |
| Flap thumb switch | Zero angular throw. Each detent shifts along the P-02 rail by −4.2 mm in local Y and −1.22 mm in local Z. |
| Speed brake switch | Yaw +6°, 0°, −6°. |
| Nose, left and right lenses | Three independent material instances share one Rust gear gauge. It controls the imported `EmissiveFactor` vector. |

## Reproduce from the repository root

Use Windows x64 with Python 3.11+, Pillow, Rust, the UE 5.9 editor and its MSVC and Windows SDK prerequisites. The packet test uses Node 18+ and Chrome. Set `CHROME_EXE` for a nonstandard Chrome installation.

```powershell
python tools/proto/ue5_env.py
python -B prototypes/p07_ue5_interchange_pivot_click/run.py
python -B prototypes/p07_ue5_interchange_pivot_click/run.py --no-build --check
node prototypes/p07_ue5_interchange_pivot_click/test_packet.mjs
```

The launcher resolves `UE5_ROOT` first and uses P-04's local AutoSDK cache if present and no override is set. It builds the locked Rust DLL in the task's ignored `_renders/`, runs `Build.bat` on the shared Motion editor target and invokes `UnrealEditor-Cmd.exe` offscreen. The second command with `--check` verifies a fresh import against the published trace without replacing it. GPU rendering can differ across machines.

After a successful build, `python -B prototypes/p07_ue5_interchange_pivot_click/packet.py` rebuilds the offline review from local measurements and captures. It uses the shared review builder for P-02's licensed GLB, metadata and first UE shot. A task-local template pairs the remaining shots with the recorded steps and applies a hash-only script and style policy. P-07 produces no new asset manifest.
