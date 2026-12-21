# P-11 · F-5F tandem cockpit

**CONDITIONAL ACCEPTANCE WITH LISTED LIMITATIONS**

**Open owner follow-up on `abaec65`** — [Remodel the joystick grip and buttons in both seats using the supplied OTTO B-8 photos and diagram](P11_REFINEMENT.md#otto-b-8-grip-remodel). The existing stick base is approved and stays unchanged.

I recommend moving the two-seat asset into controlled UE integration. Keep final VR and training sign-off open. The independent reviewer cleared the night radio defect in the corrected GLB. Before shipping, confirm full-stick leg clearance, seated radio readability and motion in a tracked headset. Measure the powered rear view with live mirrors in the full scene. The pilot compass-light lever also points to the wrong label when powered. Correct it before evaluating switch operation for training.

Across the [357 entries](P11_REFINEMENT.md), 316 are verified, 40 are deferred and physical headset testing is blocked. A verified measurement can still document a limitation. The earlier High items retained under the scope lock remain visible in the register. No Critical or High finding from the independent audit remains open.

The [cockpit GLB](f5f_2seat.glb) and [Blender generators](../../tools/blender/f5e_cockpit/) are the delivery. Use the [offline packet](review_packet.html) for inspection and the [refinement register](P11_REFINEMENT.md) to trace every requirement. The [rebuild procedure](README.md) and [material guide](SURFACES.md) explain what the Unreal host supplies. This prototype targets the 1986 USAF F-5F F-2 arrangement. Reference evidence includes the local flight manual plates, installed hardware, the staged photographs and the owner's additional views. The equipment mix varies across photographed aircraft.

For a quick review, compare [front](_renders/ue_pilot.png) and [rear](_renders/ue_wso.png), then the [original pilot view](_renders/archive/042b780/ue_pilot.png) and [original rear view](_renders/archive/042b780/ue_wso.png). In the packet, choose a seat and area, use the view shortcuts, or press **/** and search for a legend. **Show** locates a control without actuating it. For a useful first check try **engine gauges**, **joystick**, **breakers** and **pilot aoa indexer**. On the [lighting comparison page](_renders/p5bench/gallery.html), use the matched cameras to inspect how the instruments read at night.

## Independent review

A single fresh GPT-6.3 Astra reviewer received the frozen [Pass 5 assembly](_renders/archive/2aeae40/evidence.json), the acceptance criteria and the references without the earlier conclusions. The reviewer checked all 23 numbered references, 35 owner images and the F-2 manual plates and text. They sampled the 514 matched UE and browser views and inspected the GLB, motion evidence, timing records and stock import. The assessment found **one High, no Critical** and recommended holding acceptance for the radio windows. This recommendation applied to `2aeae40`. Only that High finding qualified for corrective asset work. The [audit index](_renders/p6_final/index.json) preserves the reviewed files and the supplemental tests.

| Severity | Independent observation | Disposition |
|---|---|---|
| High | In both seats at night, the UHF frequency, channel and TACAN digits had broken outlines at full console light. | See the focused retest below and 6.47. |
| Medium | The initial trim demonstration mixes a 315 kt input with a lowered gear handle, dark indicators, conflicting flap indications and a visible sight while the selector reads OFF. | Treat this as a control demonstration. Feed the cockpit one consistent aircraft state in the runtime. |
| Medium | Neither standard throttle view exposes the outer uncage button. | Confirmed in the fixed pictures. The packet has a separate live inspection view. Search **Missile uncage**, choose **Show** and use **Recenter** after moving a throttle. Both [front](_renders/layout_uncage_0.png) and [rear](_renders/layout_uncage_1.png) passed center picking at 15%, 50% and 100% travel. |
| Medium | Seat and strap folds repeat. Lower wall panels and foot pans look too uniform. The vent collars show facets. | Retain this concern for close-up art review. The reference states vary. No additional unverified equipment or decoration. |
| Medium | The wider near plane can remove a seat or hood edge from one eye. Some leg models overlap a fully deflected stick. | Treat both as physical fit and stereo integration risks. See 4.108, 6.03, 6.06 and 6.19. |
| Medium | Secondary browser passes substantially increase work, especially at the rear. | Measured separately below. Profile visibility and reflections in the shipping runtime. |
| Low | Small parts of distant front legends intermittently disappear during a rear lean. | Reproduced on Intel WebGL2. See 6.24 for the motion sequence and geometric constraints. |
| Low | Reflected edges are jagged at close range. Highlights can be weak on instruments and the canopy. | Inspect in a real environment before changing optical response. The studio has a simple sky. |
| Low | Six indexer and four repeater material names suggest the wrong colors. | The metadata and powered colors are correct. Bind by control ID and lens metadata. |
| Low | Four static batches may have up to eight compatible combinations. | A candidate for future profiling. Visual equivalence and any frame benefit are unproven. |

### Night radio check

| Camera | Pilot | Instructor |
|---|---|---|
| UE close, before and after | [Before](_renders/p6_final/radio_ue/pilot_face_console.png) · [After](_renders/p6_fix1/radio_ue/pilot_face_console.png) | [Before](_renders/p6_final/radio_ue/rear_face_console.png) · [After](_renders/p6_fix1/radio_ue/rear_face_console.png) |
| UE seated, alternate setting | [1,200 × 800](_renders/p6_fix1/radio_ue/pilot_seat_console_a.png) · [2,040 × 1,360](_renders/p6_fix1/radio_ue/wide_pilot_seat_console_a.png) | [1,200 × 800](_renders/p6_fix1/radio_ue/rear_seat_mixed_c.png) · [2,040 × 1,360](_renders/p6_fix1/radio_ue/wide_rear_seat_mixed_c.png) |
| Lean, same setting across engines | [UE](_renders/p6_fix1/radio_ue/pilot_lean_mixed_b.png) · [Web](_renders/p5bench/p6_fixed_radio/pilot_lean_mixed_b.png) | [UE](_renders/p6_fix1/radio_ue/rear_lean_console_a.png) · [Web](_renders/p5bench/p6_fixed_radio/rear_lean_console_a.png) |
| Console only, dim and full | [UE dim](_renders/p6_fix1/radio_ue/pilot_face_dim.png) · [Web full](_renders/p5bench/p6_fixed_radio/pilot_face_console.png) | [UE dim](_renders/p6_fix1/radio_ue/rear_face_dim.png) · [Web full](_renders/p5bench/p6_fixed_radio/rear_face_console.png) |

At the reviewer’s request I isolated console lighting from the engine, flight and flood circuits. In [the earlier pilot view](_renders/p6_final/radio_ue/pilot_face_console.png) and [the earlier rear view](_renders/p6_final/radio_ue/rear_face_console.png), the pale numbers and pale wheel backgrounds both failed the neutral ink test used by the powered materials. Only antialiased edges lit up. With the original fixed tuning in UE, three frequency regions showed **zero response** at the reference eyes. The decimal point changed by 155 and 174 code values. Only 46 of the 1,622 light TACAN pixels selected in the axial day view brightened by over 16 levels from dark to powered in each station. These are image diagnostics. The aircraft manual establishes the lighting circuit and provides no photometric limit.

The correction changed two colors in the shared [number-wheel artwork](../../tools/blender/f5e_cockpit/avionics.py#L396). Of the 1,971 GLB data blocks, only the console and instructor base-color textures changed. Geometry, UVs, motion, controls, material definitions, normals and ORM are identical to Pass 5. Palette repacking also shifted a small number of texels outside the wheels, by at most eight 8-bit levels. In the [export check](_renders/p6_fix1/scope.json), all 93,578 bright samples across 34 drums and 238 positions passed the powered material’s ink test. These readings reuse the same printed glyphs. Both oxygen OFF flags retain their separate ink.

- The [105 camera pairs](_renders/p6_fix1/readout_checks.json) include the original 37, separate lighting controls, four tunings, a 35% dimmer setting, mixed lighting and checks of [IFF](_renders/p6_fix1/radio_ue/pilot_iff_face_console.png) and [counter wheels](_renders/p6_fix1/radio_ue/pilot_program_console.png). The original positions, instrument states and camera projections match across the 37 repeats. In the close daytime panel region, the RMS difference from Pass 5 stayed below 0.48 of 255 luma levels in either renderer.
- In each seat the first fractional zero’s [UE contrast](_renders/p6_fix1/radio_luma.json) went from a reversed −5.60 front and −2.27 rear to +151.78 with the console knob at full power. The test compares median brightness in the lightest and darkest fifths of a day image against those same pixels at night. The three [seated test regions](_renders/p6_fix1/blind_retest.json) now show peak RGB changes of 175–179 levels. All 1,637 qualifying TACAN samples passed the same brightening test in each UE view. The day threshold selects a slightly different number of pixels after the color change.
- The first request for 2,400 × 1,600 caused the unattended editor to clamp the width to 2,048. Those 20 images were excluded. The [replacement series](_renders/p6_fix1/radio_ue/sampling.json) verified 2,040 × 1,360 at identical 56° vertical field, eye positions and settings. Both runs produced identical bytes for the 105 standard UE images. The higher resolution helps diagnose small strokes. It does not establish headset acuity.

**The same independent reviewer closed the High finding on `467daa123910`.** Before consulting the settings, the reviewer recorded 378.975 MHz / 17 / 119Y, 280.125 / 08 / 037X and 319.850 / 13 / 108Y, all correct. They also read the original 251.000 / 04 / 083X, IFF 01 / 3657 and counters 39 / 78. Dimmer, dark and independent lighting controls behaved as expected. The reviewer could read the wheels in both seats from closer angles in both engines. They could also read the seated WebGL captures and the denser UE images. Seeing the same settings in several views limits the independence of later reads.

**A Medium sampling limitation remains.** Initial readings of full frequencies from the 1,200 × 800 UE seated images were unreliable. The dark strokes of the UHF wheels occupy about six interior rows at that framing. Across 84 fixed [interior samples](_renders/p6_fix1/seated_ink.json), median contrast was 26.25 levels in those UE images, 45.59 in the browser and 51.94 in the denser UE images. This diagnostic uses the 95th minus the 5th percentile in each digit rectangle. The illumination is restored. Test the smallest characters at the actual headset resolution with unfamiliar settings before relying on them in flight.

### Other limitations from the register

**Correct the pilot compass-light lever before training use.** The [lit card](_renders/p5bench/ue/mag_card_night.png) responds to power and dimming, but the lever points toward OFF when commanded on. The sign of this individual throw is reversed. This earlier finding (6.37) fell outside the independent reviewer’s High list. Its mapping remains as delivered in Pass 5.

**Recheck gauge markings and close finishes in the target cockpit.** The local case work preserved the pointer paint masks and scale mappings. Reference studies suggest different pointer-root proportions, hydraulic and exhaust-temperature spacing and cabin dial markings. The exact instrument variants remain uncertain (6.33, 6.36). Some breaker captions sit close to the linework (6.38), and raking light exposes regular ridges on the rear coaming (6.40). The register retains the original evidence and priorities, including earlier High concerns outside the restricted corrective pass.

## What changed across the six passes

| Pass | Milestone | What to inspect |
|---|---|---|
| 1 · `36817a6` | Recovered the combiner texture coordinates, restored clearance around both eye points and removed verified hidden faces. Recovered 16,611 triangles for later work. | [Sight](_renders/archive/36817a6/ue_camera.png) and [seat headbox](_renders/archive/36817a6/ue_headbox.png) |
| 2 · `bdd6597` | Rebuilt the coamings, sidewalls, rails, canopy seals, mirrors and footwells. Added 1,848 combined pedal and brake poses. The original station datums stayed fixed. | [Front bow](_renders/archive/bdd6597/ue_bow_rail.png) and [rear footwell](_renders/archive/bdd6597/ue_aft_well.png) |
| 3 · `1581063` | Reworked both panels, gauges, shutters, lamps, printed markings and instructor equipment. Introduced individual display and pointer inputs. | [Pilot instruments](_renders/archive/1581063/ue_main.png) and [instructor panel](_renders/archive/1581063/ue_aft_main.png) |
| 4 · `c7d69e7` | Fitted the B-8 grips, throttle quadrant, seats, restraints, guarded controls, console trays, breaker labels, optical hardware and pedestal returns. Added seat and assembly navigation, search and direct selection for review. | [Throttle](_renders/archive/c7d69e7/ue_power_gate.png), [aft seat](_renders/archive/c7d69e7/ue_aft_seat_load.png) and [pilot console](_renders/archive/c7d69e7/ue_pilot_port.png) |
| 5 · `2aeae40` | Separated finishes, added contact shading to fixed surfaces, updated lenses and scale art, fitted normals and refitted the engine instrument groups. Recovered single-sided rendering on eligible shells. | [GLB material checks](SURFACES.md), [case dimensions](INSTRUMENTS.md) and [lighting gallery](_renders/p5bench/gallery.html) |
| 6 · [Local receipt](RECEIPT.md) | One independent, two-seat assessment found a night radio defect. The two native digit colors changed. The reviewer cleared the High after the retest. | [Issue register](P11_REFINEMENT.md) and [radio retest](#night-radio-check) |

The [visual comparison](_renders/compare.html) opens the preserved local revisions. Images, comparisons and test traces live under the ignored `_renders` folder on the authoring machine. The [offline review packet](review_packet.html) carries the complete delivery GLB. Only the generators and the [GLB](f5f_2seat.glb) supply the asset. The lighting and control demonstrations exercise possible integration.

## Compare the two stations

| View | Original | Delivered UE | Delivered WebGL2 |
|---|---|---|---|
| Front forward | [Before](_renders/archive/042b780/ue_pilot.png) | [After](_renders/ue_pilot.png) | [Packet view](_renders/web_pilot.png) |
| Rear forward | [Before](_renders/archive/042b780/ue_wso.png) | [After](_renders/ue_wso.png) | [Packet view](_renders/web_wso.png) |
| Front instruments | [Before](_renders/archive/042b780/ue_main.png) | [After](_renders/ue_main.png) | [Packet view](_renders/web_main.png) |
| Rear instruments | [Before](_renders/archive/042b780/ue_aft_main.png) | [After](_renders/ue_aft_main.png) | [Packet view](_renders/web_aft_main.png) |
| Front engine group | [Before](_renders/archive/042b780/ue_engines.png) | [After](_renders/ue_engines.png) | [Packet view](_renders/web_engines.png) |
| Rear engine group | [Before](_renders/archive/042b780/ue_aft_engines.png) | [After](_renders/ue_aft_engines.png) | [Packet view](_renders/web_aft_engines.png) |
| Front sight and indexer | [Before](_renders/archive/042b780/ue_camera.png) | [After](_renders/ue_camera.png) | [Packet view](_renders/web_camera.png) |
| Left wall and panel edge, front | [Before](_renders/archive/042b780/ue_pilot_port.png) | [After](_renders/ue_pilot_port.png) | [Packet view](_renders/web_pilot_port.png) |
| Right wall and panel edge, front | [Before](_renders/archive/042b780/ue_pilot_stbd.png) | [After](_renders/ue_pilot_stbd.png) | [Packet view](_renders/web_pilot_stbd.png) |
| Left wall and panel edge, rear | [Before](_renders/archive/042b780/ue_rear_port.png) | [After](_renders/ue_rear_port.png) | [Packet view](_renders/web_rear_port.png) |
| Right wall and panel edge, rear | [Before](_renders/archive/042b780/ue_rear_stbd.png) | [After](_renders/ue_rear_stbd.png) | [Packet view](_renders/web_rear_stbd.png) |
| Pilot footwell | [Before](_renders/archive/042b780/ue_well.png) | [After](_renders/ue_well.png) | [Packet view](_renders/web_well.png) |
| Instructor footwell | [Before](_renders/archive/042b780/ue_aft_well.png) | [After](_renders/ue_aft_well.png) | [Packet view](_renders/web_aft_well.png) |
| Pilot canopy rail | [Before](_renders/archive/042b780/ue_bow_rail.png) | [After](_renders/ue_bow_rail.png) | [Packet view](_renders/web_bow_rail.png) |
| Rear right mirror | [Before](_renders/archive/042b780/ue_rear_mirror_r.png) | [After](_renders/ue_rear_mirror_r.png) | [Packet view](_renders/web_rear_mirror_r.png) |
| Over the left shoulder, front | [Before](_renders/archive/042b780/ue_pilot_six_l.png) | [After](_renders/ue_pilot_six_l.png) | [Packet view](_renders/web_pilot_six_l.png) |
| Over the right shoulder, rear | [Before](_renders/archive/042b780/ue_rear_six_r.png) | [After](_renders/ue_rear_six_r.png) | [Packet view](_renders/web_rear_six_r.png) |

The [powered daytime view](_renders/ue_pilot.png) uses the review scene. In the separate [pilot](_renders/p5bench/ue/interchange/pilot.png) and [instructor](_renders/p5bench/ue/interchange/wso.png) stock imports, check the finishes with imported material instances. Scene lighting, active display masks, electrical power and moving reflections still need the target runtime.

The standard seat views use the same design eye positions. Across revisions, exposure, lighting, optical response and the image conversion also changed. A change in image colour alone cannot identify which material changed. Inspect the raw UE import and the GLB under consistent lighting to evaluate the finish separately.

Under the final inspection lighting, compare [pilot low sun](_renders/p5bench/ue/pilot_glint.png), [dusk](_renders/p5bench/ue/pilot_dusk.png) and [night](_renders/p5bench/ue/pilot_night.png) with [instructor low sun](_renders/p5bench/ue/wso_glint.png), [dusk](_renders/p5bench/ue/wso_dusk.png) and [night](_renders/p5bench/ue/wso_night.png). The sky and level horizon are test backgrounds. These views cannot establish the finished outside world, terrain contrast or aircraft reflections.

### Close inspections

| Assembly | Pilot | Instructor |
|---|---|---|
| Pedestal and both footwells | [UE](_renders/ue_fore_knees.png) · [Web](_renders/web_fore_knees.png) | [UE](_renders/ue_aft_knees.png) · [Web](_renders/web_aft_knees.png) |
| Left switch panels | [UE](_renders/ue_pilot_program.png) · [Web](_renders/web_pilot_program.png) | [UE](_renders/ue_rear_mode.png) · [Web](_renders/web_rear_mode.png) |
| Right console | [UE](_renders/ue_pilot_iff.png) · [Web](_renders/web_pilot_iff.png) | [UE](_renders/ue_rear_regulator.png) · [Web](_renders/web_rear_regulator.png) |
| Throttle | [UE](_renders/ue_power_cheek.png) · [Web](_renders/web_power_cheek.png) | [UE](_renders/ue_rear_thumb.png) · [Web](_renders/web_rear_thumb.png) |
| Control grip | [UE](_renders/ue_b8_hand.png) · [Web](_renders/web_b8_hand.png) | [UE](_renders/ue_rear_b8_port.png) · [Web](_renders/web_rear_b8_port.png) |
| Harness and seat | [UE](_renders/ue_seat_load.png) · [Web](_renders/web_seat_load.png) | [UE](_renders/ue_aft_seat_load.png) · [Web](_renders/web_aft_seat_load.png) |
| Right breaker chart | [UE](_renders/ue_right_bank.png) · [Web](_renders/web_right_bank.png) | [UE](_renders/ue_aft_right_bank.png) · [Web](_renders/web_aft_right_bank.png) |
| Canopy, left | [UE](_renders/ue_fore_canopy_l.png) · [Web](_renders/web_fore_canopy_l.png) | [UE](_renders/ue_aft_canopy_l.png) · [Web](_renders/web_aft_canopy_l.png) |

## Geometry, controls and portability

| Revision | Triangles | GLB bytes | Images | Materials | Meshes | Nodes | Primitive uses | Controls | Needles | Poses | Closure rays | Packet bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Original | 249,974 | 13,541,852 | 21 | 108 | 436 | 446 | 717 | 354 | 47 | 2,947 | 215,407 | 17,934,339 |
| Pass 1 | 233,363 | 12,519,708 | 21 | 107 | 436 | 446 | 715 | 354 | 47 | 2,947 | 215,407 | 17,614,549 |
| Pass 2 | 239,597 | 13,085,424 | 21 | 107 | 436 | 446 | 715 | 354 | 47 | 4,795 | 215,407 | 18,141,833 |
| Pass 3 | 248,945 | 14,322,244 | 21 | 155 | 620 | 649 | 924 | 411 | 59 | 5,007 | 215,407 | 19,276,794 |
| Pass 4 | 249,960 | 14,478,352 | 24 | 159 | 666 | 703 | 971 | 456 | 59 | 5,220 | 347,354 | 19,360,503 |
| Pass 5 | 247,711 | 14,415,148 | 24 | 185 | 666 | 703 | 988 | 456 | 59 | 5,220 | 347,354 | 19,136,671 |
| Pass 6 | 247,711 | 14,415,172 | 24 | 185 | 666 | 703 | 988 | 456 | 59 | 5,220 | 347,354 | 19,136,943 |

The table counts each mesh primitive used by a node. The geometry and motion suites overlap, so the tests below are separate coverage measures. See the [asset contract](asset_manifest.toml), [Unreal import report](ue5_import_report.json) and [revision checks](_renders/p6_fix1/108_revision_check_c7d69e7.log).

The delivered GLB is `467daa1239109f29c058d2adf427acce9fc89cb25ee56a1bf1a90589d70b01f3`. It leaves 264,892 bytes under the 14 MiB limit and 2,289 triangles below 250,000. The 24 image slots are full. The only display binding is OCS_HUD. There are no MFDs. The [UE report](ue5_import_report.json) checks 704 imported actors including the root, 666 LOD0 meshes, all 456 control bindings, 4,591 interaction fields, eight normal maps and the combiner. In a fresh [UE 5.9 Interchange import](_renders/p6_fix1/radio_ue/editor.json), all 22 top-level fields matched the delivery report. The scale was 100 cm per metre. The maximum translation error was below 0.000001 cm. All eight normal maps were linear with green flipped. The 988 material assignments preserve sidedness. The fresh import had zero reported errors. The [asset validator](_renders/p6_fix1/62_cargo.log), [Pass 4 comparison](_renders/p6_fix1/108_revision_check_c7d69e7.log) and [Pass 5 comparison](_renders/p6_fix1/120_revision_check_2aeae40.log) passed. The delivery retains all 354 original control IDs, 47 original hands and 102 original camera poses. The comparison to Pass 5 preserves all 456 bindings, 59 hands and 472 protected camera poses.

- **Geometry and interaction** — The checks included 5,220 assembly poses, 347,354 closure rays, 39,220 instrument poses for each of the complete and reduced models, 4,028 door and switch pairs, 1,960 control-axis samples and 91 independent rotating assemblies. The [motion audit](_renders/motion_audit.json) checked 350 inputs and 2,663 recorded states. The 5,938 samples yielded 17,435,370 combinations and 47,375 detailed mesh tests with no collisions. The largest error in 1,031 measured positions over 105 angular paths was approximately 0.00001445°. All four small RPM hands passed the unchanged tip checks.
- **Visibility** — The [instrument test](_renders/instrument_audit.json) found zero blocked samples in 1,083,957 ink, 272,552 range-band and 50,519 oxygen rays. The breaker test covered another 1,311,032 printed samples. Some console markings remain partly obscured behind hardware, particularly the throttles and radio controls. In the resting pose one whole plate is covered. The [NO FILM flag](_renders/web_camera_scale.png) retracts to reveal [FILM/FT](_renders/web_camera_scale_turn.png). The separate lighting test checked 216 paired lamp readings and four mechanical oxygen shutters. None of the 98,487 lamp samples per renderer hit full scale in the measured day and night pairs. The independent actuated check found zero obstructions in 48,004 rays. A separate hardware check found 227 blocked rays of 513,524. No tested point was blocked in both eyes at 72 mm IPD.
- **Mounting and scale** — The 25 cases and their local attachments use the unchanged panel planes. The tachometer and exhaust temperature cases use the documented 2-inch class under the owner's exception. The small hydraulic pairs use a 28.5 mm photo and plate estimate, with 42 mm spacing in both seats. Other gauges follow photo and plate proportions. See [the dimensional notes](INSTRUMENTS.md). The main panel widths, design eyes, stick pivots, console lengths, pedestal origins and windscreen structure remain fixed. The smaller gauges leave more exposed grey panel, especially at the rear.
- **Portable finish** — The [native material scan](_renders/native_finish.json) checks 156,094 mapped triangles, eight texture sets, six indexer masks, four globe charts and 107 dark resting lens materials. The panel and liner contacts use stationary occlusion. The enamel charts have a flat tangent normal where the import builds the missing basis. [Surface checks](SURFACES.md) separate baked contact from scene lighting, dynamic shadows and reflections.
- **Headroom** — From the paused 249,996 triangles, the net reduction is 2,285. This misses the 5,000–10,000 goal. Retaining 239 faces proved necessary in a second raster comparison. The count of single-sided primitive uses rose from 8 to 203, of which 201 are opaque. Across 7,696,514 test samples at 39 viewpoints, no previously covered sample disappeared or moved more than 0.01 mm in depth. This reduction in back-face work does not remove a mesh submission.
- **Controlled exceptions** — The extra high-lean lettering test and three grayscale-only hatch comparisons still miss their stricter criteria. The [hatch evidence](P11_REFINEMENT.md) includes the raw failures. The matching colour, diffuse, linkage and motion checks pass. A small rear hydraulic dial gave the lowest whole-face contrast in the stock low-sun set. Inspect it at headset resolution. Unreal noon lighting also exposes a small field of dark dots at the pilot’s right brow and on the headrest seen by the instructor. Check those patches under motion in the target lighting system. The [local measurements](_renders/p5_lock3/local_contrast.json) establish a light-sensitive result. They cannot identify its cause.

### What the eye tests establish

At 58, 64 and 72 mm IPD the 8,376 ordinary turn, tilt, lean and shoulder samples had no eye crossing or 3 mm near-plane clipping. At 40 mm, 112 front and 156 rear samples clipped a seat or canopy part. In the separate [neck offset and lean sweep](_renders/neck.json) the 3 mm result held over 41,880 samples including the repeated baseline. Some wider-plane clips affected just one eye.

The deliberate fixed-neck, upward and aft stress paths still intersect solid geometry. Among 1,512 stress positions per seat there were 250 headrest crossings per seat in the forced turn, 58 per seat in the aft push, and 30 front / 72 rear in the crown test. The pilot combiner model has zero reference angular disparity for the parallel target at all three IPDs. At 64 mm the same mark stuck to glass gives 5.79°. These geometric tests establish the need for a close cockpit projection, constrained tracked movement and per-eye collimation. A real headset test remains open.

At 64 mm IPD, across 8,001 sampled horizon directions within ±20°, the pilot can see 100% with at least one eye and 76.1% with both. For the instructor these figures are 76.6% and 59.3%. The original both-eye figures were 89.6% and 44.1%. The revised sight supports and indexer cost some front binocular overlap. The revised divider improves it at the rear. The horizon measurements match Pass 4. The front seat and bow still interrupt the rear view. There is no crew avatar in this test.

The extra [raised-eye test](_renders/p5_lock3/ink.json) cleared all 892,073 seated chart samples. At 105 mm forward and 70 mm higher, the pilot loses the F and part of the U above the hydraulic dials. The coaming blocks 299 of 17,992 extra samples across the displaced set. The [left and right pupils](_renders/p5_lock3/hydraulic_pupils.json) both lose that F. Returning to eye height clears both letters. This affects the plate above the instruments. At full stick deflection the long-leg, narrow-knee proxy still indicates up to 11.95 mm of thigh overlap. Verify those postures against a tracked occupant before moving the cockpit or revising the controls.

The [head motion test](_renders/p6_motion_final/steps.json) ran 20 sequences of 15 positions at both 3 and 40 mm on Intel UHD, 64 mm IPD. On each [paired strip](_renders/p6_motion_final/chute_22_r.png) the upper row uses 3 mm. From the instructor seat with a 106 mm lateral lean and a 22° zoom, the **4** on the distant pilot airspeed scale disappears in [frame 7](_renders/p5bench/final_step_chute/chute_22_r_07_3.png) and returns in [frame 8](_renders/p5bench/final_step_chute/chute_22_r_08_3.png). At pixel (636, 392) the green channel rises from 26 to 115 and stays at 115 in the corresponding [40 mm sequence](_renders/p6_motion_final/samples.json). [Small legends across the other shoulder](_renders/p6_motion_final/clock_22_r.png) also change. At ordinary 56° framing at most nine pixels per 160 × 160 crop changed by over 48 levels between successive samples after subtracting the 40 mm result. The [close pilot view](_renders/p6_motion_final/nearchute_56_r.png) and [canopy fitting](_renders/p6_motion_final/right_22_l.png) showed no comparable dropout. The indexer’s lit-pixel counts agreed in [all 84 comparisons](_renders/p5_aoa_hw.json), including 12 blocked views with no visible lamp at either plane. A global move to 40 mm would introduce the clipping above. Check the distant text in the target stereo projection before changing its geometry.

### Unreal workload

Pilot / instructor. The UE 5.9 editor used a 1,200 × 800 offscreen scene capture on the laptop GPU with texture streaming off. Each RHI figure counts a whole frame. The sky column measures the same setup pointing away from the asset. Visible mesh rows count the cockpit mesh commands across passes. The GPU timer uses the middle 32 frames of each 48-frame series. The wall timer includes the synchronous pixel readback, with 12 samples after warm-up.

| Run | RHI draws | Sky draws | Visible rows | RHI primitives | GPU ms | Wall ms | Imported textures MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Original](_renders/profiles/P11d3a0182dea/profile.json) | 1,129 / 2,117 | 147 / 147 | 982 / 1,970 | 378,537 / 700,312 | 5.8447 / 5.1055 | 8.911 / 9.233 | 73.25 |
| [Pass 1](_renders/profiles/P11a1683063d4/profile.json) | 1,128 / 2,115 | 147 / 147 | 981 / 1,968 | 351,517 / 654,891 | 6.2918 / 6.1227 | 8.633 / 9.198 | 67.9375 |
| [Pass 2](_renders/profiles/P111e5bcc4c58/profile.json) | 1,128 / 2,115 | 147 / 147 | 981 / 1,968 | 365,986 / 673,593 | 6.3552 / 5.9973 | 8.867 / 9.258 | 67.9375 |
| [Pass 3](_renders/profiles/P1189c1da6619/profile.json) | 1,406 / 2,758 | 147 / 147 | 1,259 / 2,611 | 390,872 / 706,414 | 6.28 / 5.9986 | 9.074 / 9.627 | 67.9375 |
| [Pass 4](_renders/profiles/P11f80d1cfd26/profile.json) | 1,538 / 2,873 | 156 / 156 | 1,382 / 2,717 | 361,181 / 697,533 | 4.5874 / 4.7924 | 11.503 / 12.062 | 78.6875 |
| [Pass 4 matched stock](_renders/profiles/P11ff4c92386d/profile.json) | 1,837 / 1,983 | 147 / 149 | 1,382 / 1,213 | 364,575 / 566,338 | 6.3652 / 4.7556 | 11.753 / 10.784 | 78.6875 |
| [Pass 5 matched stock](_renders/profiles/P11e828b46ed3/profile.json) | 1,879 / 2,022 | 159 / 152 | 1,412 / 1,249 | 361,258 / 559,449 | 5.8983 / 5.7714 | 10.75 / 11.329 | 78.6875 |
| [Pass 5 powered](_renders/profiles/P1115f20dbb21/profile.json) | 3,784 / 5,653 | 159 / 174 | 3,267 / 4,758 | 2,123,317 / 3,622,555 | 10.1637 / 15.6245 | 23.98 / 29.426 | 78.6875 |
| [Pass 6 matched stock](_renders/profiles/P11d8d3b21f09/profile.json) | 1,867 / 2,019 | 147 / 149 | 1,412 / 1,249 | 360,906 / 559,399 | 6.3698 / 4.7291 | 11.159 / 10.864 | 78.6875 |
| [Pass 6 powered](_renders/profiles/P11b5ec4f1e82/profile.json) | 3,784 / 5,653 | 159 / 174 | 3,267 / 4,758 | 2,123,317 / 3,622,555 | 10.1333 / 19.5012 | 22.665 / 28.632 | 78.6875 |

The archived revisions record development runs on the same machine. For an asset comparison use the matched stock imports under one lighting rig and precision setting. Texture memory is the sum of the loaded cockpit mip chains from each run’s texture list. Total editor VRAM also includes other engine allocations. All timing samples are monoscopic.

UE 5.9 stock RHI draws moved from 1,837 / 1,983 in Pass 4 to 1,867 / 2,019 now, with median GPU times of 6.37 / 4.76 ms in Pass 4 and 6.37 / 4.73 ms in Pass 6. The powered scene used 3,784 / 5,653 draws and 10.13 / 19.5 ms with live mirrors, versus 2,020 / 2,365 draws and 5.67 / 6.99 ms with the reflections held. The stock comparison uses the GTX 1650 Ti with D3D12. The current stock model draws fewer primitives than Pass 4 but makes slightly more submissions. The rear powered frame varied from 15.62 ms in Pass 5 to 19.50 ms in Pass 6 despite identical scene geometry and powered draw counts. These measurements do not isolate the cause of the timing change. There is no evidence of an overall GPU speedup.

The clearest opportunity is the cost of updating mirrors. In the [powered run](_renders/profiles/P11b5ec4f1e82/rhi.json), updating reflections added 1,764 / 3,288 draws and 4.47 / 12.51 ms per frame. Holding them fixed is a measurement control. Moving eyes still need correct parallax. Compare reflected-scene culling, resolution and update frequency with a moving exterior scene. Retain both stations’ simulation state throughout.

### Offline review

The packet is 19,136,943 bytes against a decimal 20 MB ceiling. Its single standard gzip payload decompresses byte for byte to the delivery GLB. All 492 camera frames, 524 instrument frames, 478 lighting views and 44 diffuse canopy frames matched the preview. The [layout check](_renders/layout.json) covered seven screen sizes. The interaction tests covered 107 shortcuts, 25 control searches, 17 equipment queries, 20 direct selections and both outboard thumb controls. The geometry comparison matched 740 pairs across 600,582,144 pixels. Another 36 pointer pairs, 36 layer comparisons and 32 enclosure cases showed no difference. All 73 distinct build and validation commands passed after one diagnostic rerun. The [run log](_renders/p6_fix1/runs.jsonl) retains the failed attempt at the extra high-resolution capture as well as its successful rerun.

| Intel UHD WebGL2 | Main draws | Main triangles | Submit ms | GL timer ms | Readback total ms | Initial buffer bytes |
|---|---:|---:|---:|---:|---:|---:|
| Original | 717 / 717 | 249,974 / 249,974 | 2.2 / 2.4 | 12.489 / 13.493 | 15.1 / 16.7 | 23,551,176 |
| Delivery | 390 / 421 | 117,809 / 193,489 | 4.5 / 6.3 | 64.329 / 86.01 | 68.5 / 89.5 | 10,886,490 |

[Paired measurements](_renders/device.json) used three alternating runs with seven timed frames per station and four samples per pixel. Values are medians of the per-run medians. Initial buffers exclude textures. Including the contact, mirror and other passes, the browser submits **1,210 / 1,755 calls and 570,216 / 946,276 triangles** per frame, up from 717 calls and 249,974 triangles in each original view. The lower main draw count saves submission work in that pass. The current full scene takes more GPU time. A GPU timer includes rendering of the additional views. The total time with readback also includes synchronization.

Test duration is a separate cost. On an earlier unchanged build, hardware acceleration took the 492-frame camera sweep from 2,636 seconds in software to 81 seconds. The final preview took 77 seconds for those cameras and 97 for the instrument tests. Replaying both groups from the final packet took 173 seconds. See [command timings](_renders/p6_fix1/runs.jsonl). All browser code was held fixed during the corrective pass.

## Remaining acceptance work

1. **Review the actual fit in both seats.** In a tracked headset, set each seat and confirm the eye datum, then check the horizon, six o’clock views, upper dials and both shoulders. Include a high forward lean, looking back and reaching for a guarded switch. Compare the anti-glare shield, canopy edges, seat pads, mirrors and harness from each pupil. Check through the full range of seat settings and representative IPDs, including 58 and 72 mm.
2. **Resolve the physical envelope before changing major geometry.** The [downward pilot view](_renders/ue_fore_knees.png) and [instructor view](_renders/ue_aft_knees.png) show the grip below the forward camera. Check stick height, reach and thighs during full travel, especially with a long-legged occupant. Fixed-eye photograph studies suggest a higher grip and narrower panel faces, with uncertain magnitudes. Retain the frozen data until real fit evidence is available. The [register](P11_REFINEMENT.md) records the unresolved receiver, shoulder, backing width, pedestal pitch, console and windscreen studies.
3. **Connect the Unreal runtime.** Bind the instruments, electrical circuits, interlocks, crew handoff and sounds to aircraft state. Maintain the hidden station’s simulation state. Drive the combiner with per-eye collimation and check focus and clipping away from the reference eye. Test body collision, hand tracking and both canopy motions. Correct and retest the pilot compass switch at both stops. Check small gauges, warnings, printed limits and breakers against the installed cockpit under day, direct sun, dusk and dark cockpit conditions.
4. **Profile on the intended headset.** Measure both eyes, CPU and GPU frame times, worst sustained frames, memory, reprojection and motion under the intended refresh target. Include the aircraft exterior, terrain, both occupants, mirror views and independent instrument updates. Check shadows, reflected silhouettes, missing text, aliasing and depth conflicts with head movement. Inspect a true night scene without increasing global exposure to hide unlit indications.

The owner retains the production decision. No simulator code, aircraft data, queue, reference material or governance file was changed. No push or merge.
