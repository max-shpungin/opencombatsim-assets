# P-03 · UE5 Interchange parity

Open [the review packet](../p03_ue5_interchange_parity/review_packet.html) directly from disk. **Compare renders** opens on the groove below LG UP. Choose **Gear panel** for material response, **Throttle quadrant** for the casting, or **A/B wipe** to check alignment. **Import checks** lists the native fields. **3D blockout** runs the separate two-seat WebGL2 inspector.

## Reproduce the run

Use Windows, Python 3.11+ with Pillow, Node 18+, Microsoft Edge and a rendering-capable UE 5.9 installation. Run from the repository root with the P-02 prerequisite present. No C++ target, simulation, FFI library or new asset manifest is needed.

```powershell
python tools/proto/ue5_env.py
python prototypes/ue5_harness/run.py
```

The resolver checks `UE5_ROOT` before the standard Epic Games directories. Override the default Edge path with `EDGE_EXE` if needed. The launcher runs only `UnrealEditor-Cmd.exe` for UE, with the content-only project, offscreen rendering and `-ExecutePythonScript`. Allow time for the first shader compile. Edge uses an isolated profile and disables networking for the local pages.

Each run imports into a fresh ignored `Content/P03/Run_*` folder to prevent old packages from satisfying a missing import. UE build caches, generated input defaults and editor output stay ignored. The log, intermediate JSON, six PNGs and browser test captures live in `../p03_ue5_interchange_parity/_renders/`. Only the [report](../p03_ue5_interchange_parity/interchange_import_report.json) and packet are needed to review the results.

## What the harness verifies

1. **Source and scale.** `source_contract.py` reads the original GLB position buffers and composes each node's scale, quaternion and translation through its parents. Both input files carry the Gate 1D copyright. The stock glTF translator bakes world vertices in centimeters as `(x, z, y) × 100`. A +90° actor yaw gives `(-z, x, y) × 100` with +X forward, +Y right and +Z up. Each signed bound must agree within 0.001 UU. This checks the assembled static shape. It does not validate runtime pivots.
2. **Native bindings.** `parity.py` imports both GLBs, saves the packages, then calls `InterchangeManager.reimport_asset` on each static mesh. It checks the source path, bounds, ordered material names, resolved material objects, slot indices and every native `INTERCHANGE.<mesh>.ocs_*` tag before and after. Numeric fields compare by value. Detent lists compare as strings. Nothing writes or restores metadata. The JSON stores the common values only after the two snapshots agree. The six named display surfaces on the two-seat model use four distinct display materials. The panel has none.
3. **Textures.** Both checks verify sRGB color, linear ORM and linear normal maps, including the material instance parameters. Each packed map feeds occlusion and metallic/roughness. Interchange sets the green-channel flip on all three normal maps. Do not flip the source images again.
4. **Visual comparison.** `capture.py` uses the reimported panel in a transient scene with the P-02 Noon key direction and three matching 50° vertical cameras. It disables Nanite in memory for the captures after the stock checks because the SM5 fallback visibly facets the lamp rims. It waits for shaders and warms each view before reading the render target. `browser.mjs` captures the same presets from the inherited, unmodified P-02 viewer. Both use 960 × 800 pixels.
5. **Review.** `build_review.py` checks the groove's lower and upper edges, the left lens highlight against flat paint, and the amber handle cover. The thresholds in the report are specific to these views. Light fill, tone mapping and transparency differ between renderers. The lens contrast check supplements visual review and the ORM binding checks. It cannot establish identical BRDFs. The script calls the shared packet builder, adds the comparison views and seals script and style hashes under a restrictive CSP. The final offline test exercises the wipe, metadata tables, WebGL2 and mobile layout.

The fixture reader deliberately expects the two supplied Blender GLBs with dense float positions, TRS nodes and unique mesh names. P-03 covers editor import and static rendering only. It does not drive live displays or simulate cockpit controls.
