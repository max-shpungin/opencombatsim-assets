# Approved F-5F delivery

Use the installed f5f_2seat.glb from the approved proto/f5f-b8-grip-rebuild delivery in the sibling f5f_b8_grip_rebuild directory as the generator input. Its SHA-256 is a64dd050fb0ae1bd3a2d3e2e5c4d05496a0ce72d866cead26c1442066c27cdef. Keep the two branch inventories separate.

The four binding approval records and their exact UE views are retained. The benchmark, control measurements and image inventories describe the original runs. Diagnostic sweeps, superseded revisions, the comparison PDF and local rebuild scratch are omitted. Historical report paths outside the receipt inventory refer to local production records. The final correction is pass4/vent_sleeve.py. Earlier geometry stages use the original accepted fillet digest in pass3_approval.json before the final approval was recorded.

Local source commit ff74482e832d90b72bf7ffc4b432870649d1c0b5. The receipt lists the complete published inventory. Family fit, runtime adoption, packaged performance and tracked VR remain separate.

## Rebuilding in a disposable checkout

Use rustc (2021 edition support), Blender 5.3.1, Python 3.12, NumPy 2.5.5, Pillow 13.0.0 and zopfli 0.2.3.post1. Run the following from this task directory. These steps write scratch under _renders and regenerate the final GLB. Use a disposable copy to preserve the approved release. The Python steps also call Blender in background mode.

1. Place the approved B-8 input as described above. Run `python -B finish.py --study`. The generator reads camera data from installation_review.json and visibility_cameras.json to test visibility. Create `_renders/preserve/GPU-Baseline-250k/` and copy `_renders/pass2/study.glb` there as `forge.glb`. Its required SHA-256 is `3781ebc0ecb48386d6fc1b0b4c5c137a75fe1e5bf12aefa3fc58ad86755e1cbd`.
2. Run each script with `python -B`, in order. Start with `dual_detail.py` and `railworks.py`, then run `build_profiles.py`, `build_wells.py`, `build_enamel.py` and `build_fillet.py`. The aft castings are stored as source arrays in `aft_castings.npz` so restore_stock.py needs no intermediate cockpit export.
3. Copy asset_manifest.toml to `_renders/pass2/fillet_manifest.toml` with primary_file set to `fillet.glb` and generator_script set to `build_fillet.py`. This is scratch metadata for the historical stages. Run `pass4/heelguard.py`, `pass4/enamel.py` and `pass4/vent_sleeve.py` in order. The first two check the unchanged fillet input against its Pass 3 approval. The final Pass 4 approval covers the corrected output.
4. Compare the rebuilt `f5f_2seat.glb` against SHA-256 `81293e778f22d80de4fc0602309ed83dec3d21df990a0b5f8ec786b4c56de806`.
