# F-5E 49 · v9 production source

**P-12d follow-up · proto/p-12d · c76a395 plus retained local work.** The only decision requested is independent review of the exterior master. Keep the historical checkpoint, reviews, assets, archives and receipt in place. No downstream work is authorized here.

- [Independent start page](_renders/acceptance-e53d495c40/F5E-Director-v9/START-HERE.md)
- [Owner comparison record](_renders/acceptance-e53d495c40/F5E-v9-verification/COMPARISONS.md) and [finding dispositions](DISPOSITION.md)
- [Capture register](capture.json) and [neutral archive](_renders/acceptance-e53d495c40/F5E-Director-v9.zip)

## Verify the delivered files

Run in this directory on the original workstation. Use the existing project environment, Python with NumPy and Pillow, Blender 5.3.1 and the UE 5.9 editor. The versioned v8 generator, project GLBs, reference library, editor harness and previous raw surface takes must be present. No imported third-party model or texture is required.

```powershell
python -B pack9.py verify
python -B ../v8/close.py
```

The first command reads the completed inventories, checks links and images, verifies the packet and reads the archive back. The second rechecks v8 against its existing receipt in read-only mode. The validation record lives in `_renders/acceptance-e53d495c40/VERIFICATION.json`. Regenerated timestamps and UE session IDs will differ in new evidence.

## Rebuild into fresh directories

Choose unused alphanumeric names. The recorded directories are `v9A` and `v9B`. The first has a freeze guard. Keep both untouched. Each fresh build regenerates the approved paint maps, applies the local paint layers, constructs the aircraft, imports the established cockpit parts, adds the frame equipment and adjusts the seat roughness. The build makes a private assembly, strips two service indicators and attaches the existing inspection tracks by node name. The seven station sockets stay empty. The three GLBs at the top of each build folder are the inspection derivatives.

```powershell
blender -b --factory-startup --python-exit-code 1 -P forge.py -- checkA complete fresh
blender -b --factory-startup --python-exit-code 1 -P forge.py -- checkB complete fresh
python -B integrity.py checkA checkB
blender -b --factory-startup --python-exit-code 1 -P fit9.py -- checkA
blender -b --factory-startup --python-exit-code 1 -P seats9.py -- checkA
```

Compare `_renders/checkA/build.json` with the delivered hashes. The two source builds must match one another. The historical motion samplers are checked by resolved bytes and decoded key values. To repeat the early trials use `forge.py -- portTrial port` and `forge.py -- paintTrial patch` with the same Blender switches. The omitted fresh flag reuses existing project maps before the v9 treatment. Capture `portTrial one` and `paintTrial root9 ducts`.

## UE evidence

The launcher requests normal offscreen editor access. It directs records into a unique `_renders/ue<id>/detail` directory, prints its path and checks the import digest. The first three commands reproduce the before cameras. The five-minute-plus elapsed replay samples continuously and saves a witness at the end of each cut. The fixed-frame renders take longer.

```powershell
python -B ue9.py baseline ducts arch9 skin9
python -B ue9.py baseline reference9 regression apronlight
python -B ue9.py baseline apronlight apron9 bow9 photos9
python -B ue9.py checkA apronlight bow9 arch9 skin9 regression ducts lamp9 readback full_buffers
python -B ue9.py checkA apronlight apron9 surface9 travel9 film9
python -B ue9.py checkA apronlight photos9 clock9 slow9
python -B ue9.py checkA taxi9 readback
```

The historical run for the matched v8 film is `../v8/_renders/ued5edf1cc6/detail/surface`. The recorded v9 film job is `e9393242b`. For a new proof, use a fresh copy of this v9 **source** directory without its `_renders` tree beside v8, or keep the delivered movies and use unique output stems. The encoder refuses to overwrite a movie. The examples below show the recorded job and filenames for a clean reproduction.

```powershell
python -B sidebyside.py e9393242b v9A
blender -b --factory-startup --python-exit-code 1 -P screen.py -- F5E-49-Walkaround-v9 e9393242b surface9
blender -b --factory-startup --python-exit-code 1 -P screen.py -- F5E-49-Inlets-v9 e9393242b travel9
blender -b --factory-startup --python-exit-code 1 -P screen.py -- F5E-49-Movement-v9 e9393242b film9
blender -b --factory-startup --python-exit-code 1 -P screen.py -- F5E-49-Registered-v9 e9393242b matched
```

## Staging a new review

Under an unused output root, record the build tags, four new editor IDs, three baseline IDs, port and wing trials and unique acceptance folder in a copy of `capture.json`. Reproduce the guards with `python -B protect.py checkA checkB` only after identity and clearance checks. Set the two trial IDs to the new jobs. Use `python -B pack9.py prepare new.json` for tests and plates, then `publish` for the two registers. Update the local review notes and cross-links for that run before publication. Run `freeze` to create the neutral manifest and archive after inspection. The `record` and `verify` modes check the inventories. Only the recorded delivery is documented here. None of these commands performs task selection, acceptance, a commit or a production receipt.

## Reproduction limits

UE clocks log elapsed time and camera poses, with no promise of identical wall time or identical rendered bytes on another GPU. Video and still material overrides are local to this inspection. The GLBs embed the paint, mechanisms and cockpit hardware. They do not carry the editor scene or lighting scripts.
