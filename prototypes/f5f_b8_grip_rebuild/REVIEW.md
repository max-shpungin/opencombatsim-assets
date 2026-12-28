# F-5F tandem cockpit | OTTO B-8 installation

[**Pilot**](evidence/hand0.png) · [**Instructor**](evidence/hand1.png) · [Control side](evidence/grip0_profile.png) · [Palm side](evidence/grip1_palm.png) · [Installed GLB](f5f_2seat.glb)

**Accept the 1986 F-2 tandem cockpit as a candidate for family review.** Both stations show the approved upper grip on the original column. The round ribbed hat, release and search rocker are distinct from the seated eye. Steering needs a lean. The largest remaining risk is possible thigh interference at combined pitch and roll limits. Test with an occupant before drawing a physical-fit conclusion.

## What was reviewed

1. Built a new cage, switch parts and surface maps from the [study](SOURCES.md). The [standalone review](owner_approval.json) records the fixes and independent retest. Max approved the initial master before installation.
2. Installed the master in both stations of P-11c at `bf38410`. Checked geometry, texture ownership, motion, eye positions, picking and leg envelopes. A second build produced identical cockpit bytes.
3. Froze the cockpit, inspected UE imports, exercised the two stations, B05 and B06, and reconciled fresh independent art, integration and blind monitor reviews. The [packet](review_packet.html) includes the exact export and a native UE close-up. The source images for inspection are full resolution in `evidence/`.
4. Applied Max's [approved pilot-view changes](owner_approval.json) to the master and rebuilt both stations. Repeated the independent reviews and editor checks. The following hashes identify the final pass.

| File | SHA-256 |
| --- | --- |
| b8_grip.glb | `f806e2864f61c41bcb7e30f3fd21a9735a00905c87df4d096d9ae335bb2b715c` |
| f5f_2seat.glb | `a64dd050fb0ae1bd3a2d3e2e5c4d05496a0ce72d866cead26c1442066c27cdef` |

### Pilot-view changes since `91fd47c`

The [pilot view](evidence/pilot.png) shows the broader release lobe on the left and the added projection to the right of the hat. The [shoulder](evidence/shoulder.png) blends into the fuller crown. Head width grew from 59.7 to 64.7 mm, with 1.5 mm added on the left and 3.5 mm on the right. The standalone and cockpit exports each reproduced byte for byte on a second build.

A fresh art reviewer compared the exported shape with the approved study, OTTO 04–06 and the two UE hand views. The head matches the intended silhouette. Mild angular steps along the palm-side brow and hat rings and a bright crease between the switch housings show at close range. They do not obscure either control in the seated views. Check moving highlights and gloved reach during runtime review.

An independent integration reviewer verified that only the shared mould positions and normals changed in the cockpit binary. The 110 vertex records cover 87 distinct positions and move only laterally. Both seats reproduce the master after the joint and atlas transforms. All switches, pivots, bindings, UVs and textures match the prior installation. The reviewer reproduced the steering visibility and all 132 leg measurements.

### Construction and appearance relative to P-11c

The 171.5 mm upper grip sits at right, forward, up (0, −30, 113) mm from each roll pivot. The master contributes 6,050 triangles per seat. Only the six upper mesh streams per station changed. The roll section keeps 952 original triangles per seat including the cutoff clevis, shaft and ferrule. Both trim axes still share a hinge. Five upper pivot positions per seat follow the approved master. The two control columns retain their bases, boots, bearings, pivot locations and cutoff travel. All other attributes, indices, node metadata and the +34° compass correction match P-11c.

The shared 2048² B-8 maps contain exact copies of the master's 512 × 1024 albedo, ORM and normal pixels at (128, 128). Only the upper left 1024 × 1536 allocation changed. Triangle checks protect the neighboring panel fittings, seals, cutoff and column UVs. All other embedded image streams match P-11c. [Measurements](measurements.json) lists every map hash and byte count. No study pixels enter the export.

The original installation review found both grips centered and seated. [Thumb](evidence/grip0_thumb.png) and [three-quarter](evidence/grip1_pair.png) show the raised checkering, gloss and rocker ribs. The [unobstructed profile](evidence/shape3.png) shows slight facets on the dome and shelf rim. The collar seems tall from the thumb side. The same neck and small pinch below it appear in the [approved study](evidence/thumb.png). Perspective limits a precise height judgment. At seated distance the controls remain distinct. Retain the approved shape.

### Mechanics, access and fit

* [Travel and eyes](fit.json) cover 575 combined stick poses per station, 289 trim combinations, ±13° search, 8° trigger, 6° cutoff and the two plungers. The receiver stays engaged. Contacts with the boot stay within 17.61 mm of the pivot, with no rigid cockpit strikes. In UE all 18 stick controls reached stops, intermediate poses and return. [Pilot](evidence/sweep0_0.png) and [instructor](evidence/sweep1_2.png) show opposite deflections. All 36 canopy samples and the closure checks passed.
* [Picking](picking.json) compares 937,260 first-hit rays from five eyes with the hood in both positions. All 23,908 changes relative to P-11c involve stick controls. No control ID disappeared from any sampled set. All 18 stick bindings have reachable inspection targets. At each design eye the lower steering button remains hidden. At a left, down, forward lean of 170, 120, 150 mm, 41 of 176 triangle centers are visible versus 30 of 156 before. Each denominator uses its own mesh. Only a narrow edge appears in [front](evidence/steer0.png) and [rear](evidence/steer1.png). The independent integration reviewer reproduced these counts. Confirm live hover and selection in W3-18 and W5-1.
* **[Leg envelopes](leg_fit.json) flag 18 of 36 assumed postures, up from 8 in P-11c and unchanged since `91fd47c`.** The maximum overlap rose from 14.278 to 26.290 mm at the left radar rocker, +11° pitch and +12° roll, long/148 posture with +9° pedal and −12° brake. The closest centered thigh clears by 17.571 mm. Minimum shin clearance fell from 14.190 to 13.227 mm with the revision. This measurement uses assumed limbs and pedal positions. Keep audit 4.108 and 6.19–20 open for a seated full-travel test with representative flight gear and the actual receiver. The approved mounting datums stay fixed.
* At +1° pitch and −12° roll, the wider head increases right thigh overlap from 5.081 to 8.559 mm for the long/148 posture in both stations. The long/166 case with an 86 mm hip radius leaves just 0.082 mm at +11° pitch and −12° roll. Include these right-side cases alongside the unchanged worst nominal case at the left rocker in occupied testing.
* All 8,376 ordinary eye samples clear 3 mm. At 40 mm, 268 clip. Extreme neck and crown stress poses cross surfaces in 718 of 3,024 samples. All 151,116 upper-dial rays clear. These results match P-11c. Keep the physical head constraints for headset review.

## B05 | Powered instruments and lighting

The 21 scripted display states exercise both radar presentations and the optical sight. The [track sample](evidence/track_0.png) shows the center dot, divided ring, thick arc and separate diamond above the panel. In the [left](evidence/track_lean0.png) and [right](evidence/track_lean1.png) leans the amber envelope holds the same pixel bounds at ±18 mm lateral displacement. The night DM pair gives the same result. The two CRTs remain attached to the panel. Cold and power loss remove the bright amber and green symbols. Powered frames have both. The 10 NM track, search, loss, reacquisition, A/A1, A/A2, BIT, manual depression, cage and two test positions use synthetic offsets and targets. [Manual](evidence/MAN_0.png) applies −18 mil and cage returns to zero. The physical selector and depression counter are separate.

[Rear DM](evidence/DM_1.png) lights white DF + MSL. [Rear DG](evidence/DG_1.png) lights DF + GUNS. The yellow FCR lamp follows the controlling station. [FAIL](evidence/fault_1.png) and [clear](evidence/cleared_1.png) differ at both seats. The separate 18-frame lamp test reads actual dark, dim and bright pixels. Rear trigger travel remains mechanical at 0°, −4° and −8° with INOPERATIVE status. Preserve live search and mechanical rear cage travel of 1.8 mm. Withhold cage electrical input pending Track A confirmation.

The compass bat rises from −5.045 to +5.045 mm for [OFF](evidence/compass_off.png) to [LIGHT](evidence/compass_lit.png). The compass card and radio windows brighten in the correct order. Blind readings at the directed seated views match [342.675 MHz, 16, 092Y](evidence/radio0_seat.png) and [286.325 MHz, 07, 114X](evidence/radio1_seat.png). Preset selection logic was outside this test.

## B06 | Normal monitor view

Native 1920 × 1080, 2560 × 1440 and 3440 × 1440, 100% render scale, day and night. Single forward frame without tracking, zoom, overlays or lean. Local glTF eye and offset values are metres. The proposed instructor monitor offset leaves the VR datum unchanged.

| Seat | Design eye | Monitor offset | Pitch | Horizontal FOV 16:9 / wide |
| --- | --- | --- | --- | --- |
| Pilot | (0, 0, 0) | (0, 0, 0) | −14° | 76° / 92.786° |
| Instructor | (0, .130, 1.430) | (0, .085, 0) | −16° | 74° / 90.717° |

| Frame | Set kt / left RPM % | Independent blind read | NM | Identified |
| --- | --- | --- | --- | --- |
| [Pilot day](evidence/day_2560.png) | 332 / 72 | ~330 / 72 | 10 | Left FIRE, CAUTION, FCR |
| [Pilot night](evidence/night_1920.png) | 224 / 86 | ~220 / 84 | 20 | Left FIRE, CAUTION, FCR |
| [Instructor day](evidence/A_3440.png) | 386 / 78 | ~395 / 80 | 10 | Right FIRE, MASTER CAUTION, FCR, MSL |
| [Instructor night](evidence/B_1920.png) | 308 / 62 | ~310 / 62 | 5 | Right FIRE, MASTER CAUTION, FCR, GUNS |

The blind reader retained these cues at all three sizes. The reader had high confidence in the lights and scales and moderate confidence in analog estimates. Night RPM ticks are dim and the Mach window interrupts the IAS needle. The green indexer, radar center and four test markers remain visible in all 12 exposed frames. The pilot sees the amber ring, pipper and horizon. The sight dial masks part of the runway. The instructor sees the threshold and centerline above the headrest, faintly at night. The rear brow closely borders the warnings.

**The fitted pilot hood fails this monitor comparison.** All six fitted views hide the upper radar marker, including [day 1080p](evidence/fitted_day_1920.png). It masks 11.67 mm or 14.23% of centerline height. Restoring it reproduces the obstruction and leaves the rear display usable. Preserve the independent hood with the B06 monitor default off and VR default on. The cyan markers are diagnostic.

## Engineering limits and reproduction

UE 5.9.0-61469031 editor, offscreen Interchange, Windows 11, D3D12 SM5, RTX 5090 driver 616.92, Ryzen 7 9800X3D. No Nanite. Day light multiplier 1, night 0.095. The import checks recover 456 controls including 31 backed by descendants, 178 instrument records, 59 needles, 110 channels on one lamp atlas and three display materials. Pilot and instructor have 267 and 189 bindings, 30 and 29 needles. All 736 material sides agree. Ten normal maps import as linear with green inversion. Bounds agree within 0.000002 cm.

The 15,490,764-byte file uses **249,856 / 250,000 triangles**. The warning leaves just 144 triangles after retaining both full masters and all mounting hardware. There are 736 primitive uses including 64 static, 24 materials and 31 embedded diagnostic PNGs. Estimated BCn footprint is 153.33 MB. Fixed-mirror forward BasePass counts are 255 pilot and 218 instructor, with 107,271 and 172,637 visible triangles respectively. These editor command stats do not predict frame rate. The 20,951,624-byte locked packet has 19,896 bytes spare. The earlier 384 × 216 comparison exceeded the ceiling. A native 240 × 240 installed-grip capture fits without changing the asset or monitor resolution.

Reproduce from the repository root with Blender 5.3.1, Python, NumPy and Pillow. See [rebuild instructions](PUBLICATION.md) for the isolated source. Inspect fresh frames before retaining replacements. Run the audit before the finisher prunes transient captures.

```powershell
$t = 'prototypes/f5f_b8_grip_rebuild'
python -B "$t/generate.py"
blender -b --factory-startup --python-exit-code 1 -P "$t/verify.py" -- --full
blender -b --factory-startup --python-exit-code 1 -P "$t/picks.py"
python -B "$t/inspect_candidate.py"
python -B "$t/audit_install.py" --retain
& '../ocs-local/target/release/ocs-runner.exe' check-asset --manifest "$t/asset_manifest.toml"
python -B tools/asset_review/build_review_packet.py --manifest "$t/asset_manifest.toml" --require-ue5 --ue5-shot "$t/evidence/ue5.png" --out "$t/review_packet.html"
python -B "$t/audit_install.py"
```

Carry forward [P-11 readiness](../p11_f5f_rear_station_assembled_2seat/P11_READINESS.md) except where explicitly retested. Engine scale and hand identification (6.33, 6.36, 6.45), close-up rear skin, liner, pad and strap finish and breaker lettering (6.38, 6.40, 6.46, 6.50) remain open. The editor samples cannot establish live Rust-driven sight and radar behavior, slew or timing, mirrors in stereo, camera and hood controls, moving speckle, occupied clearance, packaged KTX2 performance or tracked OpenXR. Track A retains adoption and pins after family fit.
