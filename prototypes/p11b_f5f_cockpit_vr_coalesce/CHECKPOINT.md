# P-11b · F-5F cockpit consolidation

**Blocked on [P-11b-01 / B01](TRACK_A.md)** on `proto/p-11b`. Three of four passes used. Preserve [f5f_2seat.glb](f5f_2seat.glb) at SHA-256 `ca6a044a3af0fc7e70749128cc6c5e773185a0afe9151769e247c1212b5adaee`. A second clean Blender build reproduced the export and [fit report](fit.json) byte for byte. No success receipt or change to the P-11 pin.

## UE 5.9 comparison

| Station | P-UE1 day | P-11b day | P-UE1 night | P-11b night |
|---|---|---|---|---|
| Pilot | [Before](../pue1_ue5_inspection/evidence/ue5.png) | [After](evidence/day_1920.png) | [Before](../pue1_ue5_inspection/evidence/night0_1920.png) | [After](evidence/night_1920.png) |
| Instructor | [Before](../pue1_ue5_inspection/evidence/station_A_1920.png) | [After](evidence/A_1920.png) | [Before](../pue1_ue5_inspection/evidence/station_B_1920.png) | [After](evidence/B_1920.png) |

1. Reconciled the [source installation](SOURCES.md) and batched surfaces that share a material and rigid frame. Combined finishes and lamp art. Assigned +V aft to the three exterior panes, excluding the compass window and interior screen. Preserved the grips, coamings and original points of rotation.
2. The first UE comparison and independent review caught lost compass backing and index, bow arcs behind the mirrors and rail fasteners. The original two-sided coverage had hidden inconsistent winding. Used 22 viewpoints to reorient 5,133 faces and retain 163 reverse faces where both sides were seen.
3. Reimported and retested the corrected file with both reviewers. Coverage returned. The matched static frames have maximum channel changes of 46 and 51, with no pixel over 60. The [review](production_review.json) records residual readability issues and the [measurements](measurements.json) identify the frozen frames. The SDK still rejects 735 primitive uses against 320. The finisher dry run stops at the unaccepted review.

| Whole file | P-11 | P-11b | Limit |
|---|---:|---:|---:|
| Primitive uses | 988 | 735 | 320 |
| Materials | 185 | 24 | 24 |
| Triangles | 247,711 | 247,874 | 250,000 |

Triangle utilization is 99.15%, above the 90% advisory threshold. The original installation and reverse coverage leave 2,126 triangles. The primitive error stops validation before a warning can be relied on. The GLB is 15,032,152 bytes. The locked packet is 20,875,110 bytes with 96,410 bytes to spare. The packet was generated and checked for size and identity only.

## Cost and fit

Windows 11, Ryzen 7 9800X3D, RTX 5090, D3D12, UE 5.9.0-61469031 editor. P-UE1 offscreen SceneCapture2D, manual exposure, 100% scale, streaming and Nanite off. No exterior or station mask. Both stations and shared hardware remain in the scene and reflections. Forward profiling used both design eyes at −14° pitch and 76° horizontal FOV. Console views used −52° pitch and −51° yaw. All were 1920 × 1080.

| View | Cockpit BasePass before → after | Scene RHI base / frozen / updating | Mirror increment before → after |
|---|---:|---:|---:|
| Pilot forward | 358 → 254 | 138 / 1,114 / 2,190 | 1,671 → 1,076 |
| Pilot console | 245 → 140 | 128 / 662 / 662 | 0 → 0 |
| Instructor forward | 324 → 218 | 131 / 1,328 / 3,406 | 3,198 → 2,078 |
| Instructor console | 192 → 111 | 128 / 552 / 552 | 0 → 0 |

Count visible cockpit mesh commands in the frozen view, excluding the ground plane. RHI figures are whole-frame medians from the middle 32 of 48 samples. Base hides all cockpit components. Updating adds two pilot or four instructor 512² reflection captures forward. [P-UE1](../pue1_ue5_inspection/TRACK_A.md) supplies the before figures. These are editor submissions only.

* All 703 node frames and parent links match, including identical local triangle sets independent of winding. UE retained 456 bindings, 4,695 interaction fields and 178 instrument records including 59 hands. Four vector travels and the rear trigger flag use the portable metadata path. Maximum bounds error was below 0.000002 cm.
* The [pick comparison](picking.json) targeted 91,832 opaque control face centers at five eyes with and without backface culling. All 918,320 first-hit control chains match, including ancestor ownership. This tests the installed geometry at rest. Visibility varies by pose. Live hover, press and full runtime travel remain unverified.
* The mechanical sweep covers 7,728 handle pairs, 252 link pairs and 1,764 opposing canopy placements through 38°. All 347,354 seal probes match and 151,116 upper dial rays are clear. Among 8,376 ordinary eye samples there were zero crossings or 3 mm clips and 268 clips at 40 mm. Deliberate stress poses crossed surfaces in 718 of 3,024 samples. No physical headset test.

## Displays and textures

**B05.** The optical combiner, front scope and rear repeater each have their own named interface. One shared emissive atlas covers the 96 indicators and 14 additional illuminated controls. The two mechanical oxygen shutters have no emission. The script selects individual channels by component. Compare white [DF + MSL at 10](evidence/DM.png), [DF + GUNS at 5](evidence/DG.png), [MAN at 40](evidence/manual.png) and [off](evidence/dark.png). FCR authority switches yellow between stations over dark-green lenses. On-speed uses the green source value. Preserve the inoperative rear trigger and its 0 / 0.5 / 1 stops, separate radar search and −1.8 mm cage travel. Withhold rear cage input. Samples establish neither full lamp sequencing nor live radar, collimation or electrical authority.

**B06.** Day and night at 1920 × 1080, 2560 × 1440 and 3440 × 1440 reproduce the pilot failure. The hood obscures the top probe and 11.67 mm of the centerline (14.23%, 18.79 or 25.06 pixels). Preserve the hood. The provisional unoccupied instructor eye raised 85 mm at −16° and 74° at 16:9 sees all five marks. Ultrawide preserves vertical framing. Max's monitor policy and occupied P-11d checks remain open.

**B02.** UE used 31 embedded diagnostic PNGs up to 2048, including ten linear normals with green flipped at import. [Native conversion](native_maps.json) indexes 11 sRGB BC7, ten linear BC7 ORM and ten +Y BC5 chains under ignored `_renders/native`. Checked level offsets, payloads and decoded base levels. The largest channel mean absolute error was 0.4974 on a 0–255 scale. Files total 160,797,536 bytes including headers, with 160,782,512 bytes of unique mip data. Packaged loading, residency and reuse await P-16.

## Replay and resume

Run from the repository root with Blender 5.3, Python with NumPy and Pillow, and the P-UE1 UE installation. Retain the generated UE profiling CSVs until the audit finishes. Copy a fresh set of images only when preparing another review. A new export or changed evidence requires a fresh digest and affected retests.

```powershell
$p = "prototypes/p11b_f5f_cockpit_vr_coalesce"
$blender = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
python -B prototypes/p11a_cockpit_audit/inventory.py --check
& $blender -b --factory-startup --python-exit-code 1 -P "$p/generate.py"
& $blender -b --factory-startup --python-exit-code 1 -P "$p/picking.py"
python -B "$p/native_maps.py"
python -B "$p/inspect_ue.py"
$run = Get-ChildItem "$p/_renders" -Directory -Filter "inspection_*" | Sort-Object CreationTime -Descending | Select-Object -First 1
foreach ($name in 'ue5','day_1920','night_1920','A_1920','B_1920','DM','DG','manual','dark') {
    Copy-Item -LiteralPath (Join-Path $run.FullName "$name.png") -Destination "$p/evidence"
}
python -B tools/asset_review/build_review_packet.py --manifest "$p/asset_manifest.toml" --require-ue5 --ue5-shot "$p/evidence/ue5.png" --out "$p/review_packet.html"
python -B "$p/audit.py" $run.FullName
& "../ocs-local/target/release/ocs-runner.exe" check-asset --manifest "$p/asset_manifest.toml"
python -B tools/proto/finish_task.py --id P-11b --summary "Checkpointed both F-5F stations with all 456 bindings and 59 needles. B01 remains open at 735 of 320 primitive uses." --dry-run
```

Reserve pass four for the agreed B01 interface, revalidation and independent review. Preserve the [P-11a register](../p11a_cockpit_audit/cockpit_audit.json) for P-11c. While blocked, the [family plan](../../F5_PLAN.md) allows explicit selection of P-12c from clean main using audited datums. Leave this checkpoint intact.
