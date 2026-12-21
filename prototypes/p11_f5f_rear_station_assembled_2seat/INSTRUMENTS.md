# F-2 instrument review and integration

The interactive instrument samples run in `review_packet.html`. They drive the delivered GLB and can be inspected with any camera. The data are deterministic bench inputs. The demonstration contains no flight, navigation, warning, radio, weapons or sensor simulation.

## Inspect the installation

| Select | Look at | What to check |
| --- | --- | --- |
| Datum | Flight, navigation and engine details at each seat | Mechanical reference pose, 244° heading, 12,540 ft, 29.92 inHg, ARC-164 manual 251.000 and TACAN 083 X |
| Turn | Same cameras | Bank and climb, rolling scales, 25,480 ft, 30.16 inHg, FROM indication, raised gear handles, engine differences and independent radio settings |
| Turn | Radar, repeater, RWR and camera | Vector marks over etched scales, one selected radar scale, FCR, camera and mode indications |
| Flags | Both navigation and attitude details | OFF shutters, PNEU, white-on-red range bar and two outlined triangular windows. The pilot shows the red deviation warning and the instructor shows DF |
| Front test or Rear test | Caution and lighting panels, vertical panels, both fire bars | The local switch is held at TEST. Both pairs of fire bars illuminate. The mechanical oxygen-flow shutters retain their positions |
| Dim | Flight, sight, pedestal and engine details | Lit faces, warning dimming and undimmed fire bars. This tests the response to light controls under the viewer's existing environment |
| Datum | Instructor pedestal | Turn the ejection sequence selector through SOLO, NORMAL and DUAL. The pull, rotation, guard swings and switch movement use distinct pivots |

Search for a control ID in the reviewer's control list. Hold a spring-loaded button or throw and release to return. Press and lamp state are separate on the illuminated buttons. The test stations can be operated simultaneously. Some mechanisms have a local mechanical interlock. Other parts remain independently testable, including switches inside a guard. A runtime aircraft implementation must authorize commands, manage the two crew stations and enforce the applicable procedures.

### Moving hardware in the reviewer

| Mechanism | How to inspect it |
| --- | --- |
| B-8 | Hold **Stage 1** or **Stage 2** on `front_stick_trigger` and release. The aft trigger has the same mechanical inspection and an inoperative tag. The two trim axes recenter independently. |
| Throttles | The throttles are linked by side. Use **Lift to OFF** on the pilot throttle to pass IDLE. The finger lift can also be inspected separately. The IDLE position at 0.15 is an estimate. The pilot has maintained flap and speed-brake controls. The rear switches return to centre. Both flap shoes start in the middle of their inclined tracks. |
| Gear indicators | Use `gear_down_test_l`, `gear_down_test_n` or `gear_down_test_r` for a 2.20 mm press and local test. Use `gear_down_lamp_l` and its counterparts to set the underlying indication. Release restores the current independent lamp and warning-test state. |
| Chute | Select **Pull to lock** on `drag_chute_handle`, then **Turn 90° CW** on `drag_chute_twist`. Hold `drag_chute_release` for the final extension. The cam must return before the grip can be stowed. Each pull moves the crossbar 82.55 mm. The two telescopes, final spring return and reverse sequence are review mechanisms. |
| Guarded and locking controls | Open each cover and then operate the switch. On SELECT JETT and AUTO BALANCE the position button lifts the sleeve, changes the throw and releases it. A direct caller must first lift the named coaxial plunger. |
| Standby attitude instrument | A straight pull returns on release. **Pull and turn** holds the knob out. Turn it back while pulled to release the latch. The angular increment and return gesture are inferred. The small aircraft retains its independent pitch setting. |
| Oxygen | Each local supply lever trips its diluter to 100% at OFF. The pressure, quantity and flow indications retain their supplied values. |
| Seat | Either handgrip moves the pair. The first 12° unlock the legbraces. Full travel raises and locks the grips and exposes both blades for mechanical inspection. **Reset seat preview** restores that seat's grips and triggers. The seat stays installed. |
| Harness | The HBU release requires the squeeze catch. Dragging the release engages both. The individual `front_hbu_squeeze` and `rear_hbu_squeeze` controls expose the short travel for inspection. The webbing stays fitted. |
| Crew equipment | Inspect the anti-G dust cap, utility light tilt, intensity, pushbutton and red or white spot and flood positions. Aim down over the outboard console to see its pool and cast shadows. Compare the lens positions at low intensity and press for full power. The canopy breaker pin moves while the tool stays in its holder. |
| Aft shelf | Four separate switches show missile selection, IFF antenna test, auxiliary inlet door test and attitude and heading power. The service setting is visual. The fitted breaker caps stay in. |

## Public interface

Open the local HTML file in a WebGL2 browser. After the model loads, `window.ocsInstruments` provides the following console interface. The same object is used by the automated motion checks. It works without a server, a network connection or a diagnostic URL.

```js
const panel = window.ocsInstruments
panel.demo("turn")
panel.set(0, { rpm_left_pct: 93.4, oil_right_psi: 33, rpm_right_pct: 89.6 })
panel.set(1, { heading_deg: 94, bank_deg: -26, altitude_ft: 15200, course_deg: 68 })
panel.set(1, { radar_video: 0.8, radar_cursor: -0.45, radar_tilt: -26 })
panel.command("rear_uhf_preset_chart_guard", 1)
panel.command("rear_uhf_preset_set_btn", 1)
panel.release("rear_uhf_preset_set_btn")
panel.command("rear_uhf_preset_chart_guard", 0)
panel.indexer(1, "slightlySlow")
panel.lamp("rear_master_caution_btn", 1)
panel.command("rear_master_caution_btn", 1)
panel.release("rear_master_caution_btn")
panel.level("rear_master_caution_btn")
```

| Call | Contract |
| --- | --- |
| `demo(key)` | Reset controls, instruments and lighting, then apply `trim` (Datum), `turn`, `flags`, `test0`, `test1` or `dim`. A new sample replaces the previous inputs. The environment and review supply mode remain independent |
| `ranges(seat)`, `read(seat)` | Independent copies of each station's signal definitions and readings. Each range is [minimum, maximum, datum]. Seat 0 is pilot and 1 is instructor |
| `set(seat, values)` | Update only the named signals. Unknown names and non-finite values are rejected before applying the patch. Finite values clamp at the defined bounds. Supply integers to discrete codes and digits |
| `controls()` | Read exported interaction tags keyed by control ID |
| `resolve(id, v, legacy)` | Convert normalized input 0–1 to the physical control ID, value and stop index. A smooth control has index −1. The optional legacy flag defaults to false |
| `command(id, v, legacy)`, `release(id)` | Request a position or return a spring-loaded control. The first chute stop, raised seat handgrips and turned standby pull retain their latches |
| `resetSeat(seat)` | Restore the linked handgrips, legbraces and firing triggers for one local inspection |
| `position(id)`, `pose(id)` | Read normalized position and the physical shaft's column-major glTF world matrix in metres |
| `lamp(id, v)`, `level(id)` | Supply a diagnostic lens value 0–1 and read its effective response including test and dimming. On oxygen-flow shutters this is white surface exposure |
| `indexer(seat, key)` | Show one of the five Figure 1-56 examples or turn it off. Use `slow`, `slightlySlow`, `onSpeed`, `slightlyFast`, `fast`, `off` |

Raw values drive the indicators without turning the input knobs. A knob carrying `ocs_input` updates that reading when a command is sent. The caller can then supply the actual indication independently, including an instrument failure or a different seat's observation. The demonstrations deliberately send contrasting values to make both sources visible. They do not calculate physically consistent engine output, air data, trim or aircraft performance.

## Data-driven surfaces

Use `ranges(0)` and `ranges(1)` for the complete machine-readable inventory. There are 82 pilot inputs and 66 instructor inputs in this installment. The surface mappings are additional to the control IDs and lamp addresses.

| Assembly | Inputs and units |
| --- | --- |
| Air data | `airspeed_kt`, `mach`, `set_speed_kt`, `max_speed_kt`, `altitude_ft`, `baro_inhg`, `vertical_fpm`, `alpha_units`, `alpha_off`, `pneumatic` |
| Attitude and trim | `pitch_deg`, `bank_deg`, `horizon_trim_deg`, `attitude_off`, `standby_pitch_deg`, `standby_bank_deg`, `standby_aircraft_mm`, `standby_attitude_off`, `pitch_trim` in indicated units. Main pitch trim shifts the horizon, standby trim moves the miniature aircraft. Pulling the standby shaft exposes OFF and inhibits trim while pulled |
| Navigation | `heading_deg`, `bearing_deg`, `course_deg`, `selected_heading_deg`, `distance_nm`, `course_deviation` from −1 to +1 full scale. `to_from` uses 0 blank, 1 TO, 2 FROM. `hsi_df` uses 0 blank, 1 DF, 2 red. `hsi_off` and `hsi_range_flag` are independent. The pilot wet compass uses `magnetic_deg` |
| Time and acceleration | `clock_seconds` from 0 through 86,400, `g_load`, `g_max`, `g_min`. PUSH TO SET aligns both recording hands with the supplied G reading |
| Engine pair | Replace SIDE with `left` or `right` in `rpm_SIDE_pct`, `egt_SIDE_c`, `nozzle_SIDE_pct`, `flow_SIDE_pph`, `fuel_SIDE_lb` and `oil_SIDE_psi`. `intake_doors` uses 0 CLOSE, 1 barber pole, 2 OPEN |
| Pressure and oxygen | `flight_psi`, `utility_psi`, `oxygen_psi`, `oxygen_liters`, `oxygen_off`. The later oxygen regulator in Figure 1-67 uses an expanded low-pressure scale. The left half covers 0–100 psi and the right half 100–500 psi. Quantity spans 0–5 liters. The pilot also has `cabin_ft`. The independent flow window has a shutter address |
| ARC-164 | `uhf_100mhz`, `uhf_10mhz`, `uhf_1mhz`, `uhf_100khz`, `uhf_25khz` and `uhf_preset`. The last tuning wheel selects 00, 25, 50 or 75. The preset wheel selects 1 through 20 |
| TACAN | `tacan_tens` from 00 to 12 and `tacan_units` from 0 to 9. The unit knob also slides to set `tacan_band` to 0 for X or 1 for Y |
| Radar | Each tube accepts `radar_video` from 0 to 1, normalized `radar_x`, `radar_y`, `radar_cursor`, `radar_pitch` from −1 to 1, and `radar_tilt` in degrees |
| Pilot RWR | `rwr_video`, `rwr_radius` from 0 to 1, `rwr_bearing_deg`, and `rwr_symbol` from 0 to 3 for a test point, circle, triangle or diamond |
| Other pilot inputs | Six octal wheels `iff_digit_1` through `iff_digit_6`, `chaff_count`, `flare_count` and `reticle_mils` |
| Pilot sight camera | `camera_film_ft` from 0 to 65, `camera_motor_deg` from 0 to 360, and `no_film` from 0 to 1 |

The flap drum is a physical 288° control. Its five stops are UP, FXD, AUTO, FULL and barber pole. The datum uses AUTO. Spring-centered AOA MANUV is a separate control at each seat. The LCOS depression register and diagnostic optical texture have separate inputs. Test traces have no target identity, scan history, tracking solution, timing or range computation. The APQ knobs demonstrate individual intensity, scale and halo responses to a stationary trace. The separate rear VIDEO TRIM controls its mark. The RWR INT and DIM controls adjust the trace and pushlight brightness. The sight intensity control affects Infinity mode. The registration targets retain their calibration brightness.

The two film digits display whole feet. The test button, latch, frame selector, overrun dial and aperture ring move independently of the counter, drive and NO FILM shutter. `sight_camera_test` springs back on release. The latch `sight_camera_load_lock` travels 6.3 mm vertically. `sight_camera_fps` selects 24 or 48. `sight_camera_overrun` has 0, 3, 10 and 20 second positions. `sight_camera_f_stop` indexes 2.8D, 5.6, 11 and 22B. The face above LOAD LOCK is part of the camera. Changing the aperture leaves the optical sight and its `OCS_HUD` mapping alone. The diagnostic infinity example uses a static 50 mrad ring and 2 mrad centre dot. The browser checks its rendered angular size, centre dot coverage and stray marks from both eyes.

## Reuse the GLB

Each driven piece carries `ocs_instrument_seat` and an ASCII JSON string in `ocs_instrument`. Start with its original node transform, original texture coordinates and reference inputs. Evaluate each field at the new values and subtract the value at the datum. Applying the resulting delta to the original pose avoids accumulated error.

| Field | Evaluation |
| --- | --- |
| `inputs` | Object mapping signal names to [minimum, maximum, datum] |
| `angle` | Sum the piecewise linear, unwrapped degree values of the named paths. Each entry is [signal, ordered [value, degrees] pairs]. Subtract the sum at datum and rotate about local negative glTF Z, clockwise when viewed from the seat. Respect `axis` and `sign` overrides including the wet compass and side-console oxygen gauges |
| `slide` | [signal, millimetres per unit, clockwise bearing from +X in degrees]. Include the mechanism's own angular delta in the bearing. The displacement in the panel frame is (cos bearing, −sin bearing, 0) times input delta and scale. Convert millimetres to metres |
| `v` | [signal, atlas V increment, divisor, modulus]. For continuous travel the divisor is zero. Otherwise take the floor of the value divided by the divisor, modulo the modulus. Subtract the datum's wheel position and multiply the difference by the increment. glTF V increases down the printed strip. The primary ball adds `v_trim` before clamping |
| `group` | Lighting group for this mechanism. Static engravings also use `ocs_light_group` where a dedicated lamp circuit is required |
| `tube`, `radius` | Tube type and active face radius in mm. Resolve diagnostic coordinates from the surface's own center and radius. All three tubes use fixed geometry and original etched art |

The packet resolves these mappings in `instruments.js`. `renderer.js` supplies chart V offset, lighting and lens response for each visible instance. `instrument_shader.glsl` adds the vector strokes to the APQ and ALR glass. The transient UE harness reads those same commands, including each drive and lamp independently. See [lighting and optics](SURFACES.md) for power and lighting controls. The GLB itself shows the rest pose.

The UE import checks verify numeric and string control tags and compare every decoded instrument mapping, its exact text digest and seat. The original `ocs_travel_m` vectors and `ocs_inoperative` Boolean remain in the GLB. Scalar `ocs_press_x_m`, `ocs_press_y_m`, `ocs_press_z_m` and the instructor's `ocs_trigger_status` duplicate these values for importers without vector or Boolean support. Apply only one representation. The UE captures show imported geometry and materials before a runtime adapter has been installed.

### Control semantics

The original 354 bindings and all 411 addresses in the previous instrument revision retain their existing fields. Additional bindings follow the same contract. Read all fields before applying legacy animation defaults.

- `ocs_stops` gives the ordered physical stops. `ocs_legend` or `ocs_throw_labels` describes the face. `ocs_rest` selects the reviewer datum and `ocs_shape_rest` specifies the authored pose. For calibrated selectors subtract `ocs_pointer_deg` from the selected `ocs_stops_deg`. For smooth actuators use signed `ocs_axis`, `ocs_range_deg` and `ocs_direction` as implemented in the reviewer.
- `ocs_input_values` maps the stops to the associated indication. Smooth `ocs_input` controls span their declared input range. `ocs_spring_rest` and optional `ocs_spring_from` specify returns. `ocs_pull_mm`, `ocs_travel_mm` and `ocs_coaxial` distinguish slide from shaft rotation. `ocs_gate_deg`, `ocs_branch_id`, `ocs_branch_of` and `ocs_branch_stops` coordinate orthogonal shafts on the arming and cabin temperature selectors.
- `ocs_detents` retains the original serialized values. With the optional legacy flag, `resolve` and `command` translate the old index through `ocs_legacy_values` if supplied. For example, 0.67 on the old four-stop TACAN control becomes 0.5, T/R on the five-stop face. The original ten left-hand TACAN settings remain 00–09 and the physical input also reaches 10, 11 and 12. Extra historic digit-wheel placeholders can resolve to the same stop. The four UHF function stops retain 0, 0.33, 0.67 and 1.
- The B-8 controls use native glTF axes, as do nodes marked `ocs_axis_frame = glTF`. Other rotation shafts follow the authoring basis, with X → X, Y → −Z and Z → Y in glTF. A flap slide uses its fore-and-aft displacement and `ocs_rail_deg` to recover the vertical component. A throttle's `ocs_lift_id` and `ocs_idle_stop` identify the pull and gate.
- `ocs_press_id` associates a passive gear lens with its test actuator. `ocs_chute_stage` identifies each of three sequenced motions. On the first pull the original 12 mm ferrule stroke combines with 70.55 mm of additional crossbar travel. `ocs_slide_driver` and `ocs_draw_mm` specify dependent slides on the two pull mechanisms.
- `ocs_linked_control` pairs both seat grips in addition to the two throttle sets. `ocs_grip_driver`, `ocs_unlock_deg` and `ocs_rise_deg` drive the braces. `ocs_grip_required` names the raised grip required for a trigger. `ocs_release_catch` names the squeeze control for the HBU latch.
- Ten earlier addresses refer to hardware already represented elsewhere. Each uses `ocs_alias_of` to address the physical pivot. The physical node declares `ocs_alias_id`. Resolve commands in both directions but apply travel once on the physical shaft. `ocs_alias_values` explicitly maps a historical press to one side of a three-position switch.

| Earlier address | Present physical mechanism |
| --- | --- |
| `caution_lamp_test_btn` and its rear counterpart | Local `lighting_warning_sw` |
| `panel_light_knob` | `sight_panel_light_btn`, a push-on, push-off switch |
| `fuel_oxygen_gauge_test_btn` | GAGE TEST side of `fuel_oxygen_test_sw`. Release returns to center |
| `iff_selector_2` | IFF MASTER on `iff_selector_3`. CODE is separate |
| `rear_lighting_nav_knob`, `rear_lighting_formation_knob`, `rear_lighting_beacon_sw` | Corresponding pilot exterior light controls. The instructor has an independent interior panel |
| `rear_finger_lift_l`, `rear_finger_lift_r` | Pilot finger lift on the linked throttle of the same side. The aft casting has no second lift |

### Lamps

Each address resolves to one surface. A lamp command affects neither spring position nor press depth. Some historic material or control names describe a different color or warning. Use `ocs_legend`, `ocs_signal`, `ocs_lens_color` and material `ocs_lens_rgb` for the installed fit. The unique `ocs_lens_material` string identifies the lens of an illuminated pushbutton. The two black/white flow windows change reflectance without emission.

- Both AoA indexers show a red downward V above the green circle and a yellow upward chevron below it. Intermediate examples light two adjacent shapes. Holding both lamp tests suppresses both indexers while the fire bars stay lit.
- Each of the 3 × 7 caution arrays has 21 independent addresses. The two upper side warnings for hydraulic pressure flank a spare. The matrix uses the F-2 signal names recorded in the exported tags. For example, the historic `caution_lamp_yaw` now addresses the INS tile. All six matrix spares and two instructor fuel spares carry `ocs_lamp_test_only`. They remain dark outside TEST unless explicitly driven for a lens diagnostic.
- The instructor fuel windows `rear_fuel_warning_0` through `_6` run from left to right by row. CENTERLINE ON, PYLONS ON and SPARE are green. LEFT BOOST OFF, CROSSFEED ON, RIGHT BOOST OFF and the remaining spare are yellow. COMPASS DIRECT GYRO has its own yellow annunciator. MSL, DF, GUNS and MAN emit white.
- FCR emits green. The HOOK and MASTER CAUTION lenses emit yellow. FIRE emits red and remains at full level with warning lights dimmed. The local DIM/BRT switch returns to center. The reviewer uses 20% of the normal driving level for dimmed warnings when FLT INSTR is on and FLOOD is below 3 o'clock. The warning sample returns to bright with AC unavailable. That 20% drive and the internal white light levels are uncalibrated visual settings.

## F-2 instrument cases and clamps

The local Pass 5 refit covers 4.157, 6.16, 6.26 and 6.32. The owner authorized a departure from the inventory’s 2¼-inch entry on 20 December. The [tachometer case record](https://www.wbparts.com/rfq/6620-00-043-6082.html) and [EHU-31/A record](https://www.parttarget.com/6685-00-022-7983_6685000227983_8DJ179WBA1.html) give a nominal 2-inch case. The [EHU-31A/A](https://aerobasegroup.com/nsn/6685-00-111-4172) and MIL-I-83262/1A §3.5 corroborate that size on a related part. The face remains the EHU-31/A studied against Figures 1-32 and 5-1. The [MS33639 clamp interface](https://quicksearch.dla.mil/qsDocDetails.aspx?ident_number=41950) differs from the MS33638 flange pattern on the primary instruments.

Nominal case size, clamp grip and exposed rim are separate dimensions. The [MS28042 clamp table](https://www.avionicsmounts.com/pdf/MS28042%20Clamps.pdf#page=3) and [mounting section](https://avionicsmounts.com/pdf/Catalog6.pdf#page=8) give a 1.932-inch grip family and two radii of 1.250 and 1.203 inches for the 2-inch mounting. Their sum gives 62.306 mm between head centres. The model shows the exposed parts. The rim estimate of 50.8 mm is 60.4% of the unchanged 84.14 mm flight flange. Owner photos 01 and 02 suggest about 59% and Dash-1 Figures 1-13 and 1-14 about 61%. The diagonal at 45°, the upper left adjusting head (9.2 mm diameter, 3.2 mm high) and lower right fixed head (7.8 mm diameter, 0.48 mm high) follow the plates and photos 10 and 11. Their profiles are estimates.

The two visible screw heads can differ in size. As a dimensional cross-check, the MS28042-1A row on page 3 of the clamp table specifies the [MS35215-58 adjusting screw](https://military-fasteners.com/catalog/pdf/MS35215-58#page=2) and the [MS24693BB52 mounting screw](https://military-fasteners.com/products/ms24693bb52-machine-screw). The pan head is 9.07–9.47 mm in diameter and 3.10–3.38 mm high. The countersunk head is 7.24–8.43 mm across. Both modelled diameters fall inside these ranges. Photos 10 and 11 show more relief on the upper left and much less contrast on the lower right. The catalog pairing supports the geometry, while the exact clamp variant and exposed countersink height on each USAF gauge remain uncertain.

The local measurements below use millimetres. Pitch is horizontal × vertical, measured between centres. The previous values are from GLB `cf2b66d01638`. All group centres, both flat spans and the step under the rear lower group stay fixed.

| Group | Prior rim and pitch | Fitted rim and pitch | Estimate from plate or photo |
| --- | --- | --- | --- |
| Pilot RPM, EGT, nozzle, oil, flow, quantity and cabin altitude | 57, 60 × 58 | 50.8, 55 × 56 | In Figure 1-13 the tachometers and EGT rims span about 70 pixels. Nozzles span 69.7–69.9, oil 69.2, flow 69.9, quantity 70.3 and cabin altitude 69.5 on that image. |
| Instructor RPM, EGT and nozzle | 60.3, 66 × 63 | 50.8, 56 × 57 | In Figure 1-14 the tachometers span about 100 pixels, EGT 99 and nozzles 99–101. |
| Instructor flow, quantity and oil | 57.53, 62 | 50.8, 57 | Figure 1-20 gives about 136, 135 and 134 pixels with a pitch of 150–153. These cases sit on the 13 mm carrier. |
| Hydraulic pairs | 37.5, 60 forward and 40 aft | 28.5, 42 both | Photo 01 gives 44.5/77.5 of the tachometer, or 29.2 mm. Figure 1-13 gives 38–39/70 and Figure 1-20 about 74/135 with 111 pixels between centres. Each pair has two outer screws and one on the shared nameplate. |
| Pitch trim | 37.5 | 26.5 | The trim rims span about 36/70 and 52/100 of the tachometer in Figures 1-13 and 1-14. The two original trim centres stay fixed. |

Only RPM and EGT have the cited case-size evidence. Similar visible diameters on other instruments do not establish identical parts or clamp hardware. The painted face diameters are 45.44 mm for RPM, 46.44 for EGT, 45.92 for nozzle, 44.44 for the three paired-hand dials, 45.72 for cabin altitude, 24.06 for pressure and 22.40 for trim. Each crystal seats 0.31 mm below the rolled edge. The retaining cones, hands, caps and printed inserts fit the individual faces. Angular mappings and scale artwork are unchanged.

Run `python -B "$p/gauge_fit.py"` with the prototype path in `$p`. The test reconstructs bearing surfaces from indexed triangles and measures all 25 rims and 48 heads, including the two nameplates and the lower rear carrier. It projects each full chart to its own aperture for the design eye, the three stereo pairs and eight displaced viewpoints. This tests obstruction by the rolled edge. The separate instrument and rendering checks cover sight lines through the rest of the cockpit, pointer motion and lighting. See `_renders/gauge_fit.json` for the GLB hash and dimensions, and `_renders/clearance.json` for the assembled hood and clamp checks.

**Hydraulic nameplate sight line.** Across the 25 refitted faces, bands and both nameplates, all 892,073 mark samples at the seven design origins cleared the surrounding structure. A stricter study also required uninterrupted plate lettering over four extra head positions. It failed on 299 of 17,992 extra samples. With the pilot 105 mm forward and 70 mm up, the fixed brow covers 134 of 200 sampled points on U and all 165 on F. The obstruction is above the gauges. At the same forward displacement with no rise, every point of both letters remains clear.

At 64 mm eye spacing and that raised position, the left and right eyes lose 114 and 155 points of U. Both lose F. Pass 4 lost every sampled point of both letters from both pupils in that pose. This comparison uses each revision’s own letter masks. Keep the coaming and eye datums fixed for the headset fit review. Local measurements are in [the full ray count](_renders/p5_lock3/ink.json) and [the two-revision pupil test](_renders/p5_lock3/hydraulic_pupils.json).

## Evidence and remaining work

The F-2 fit follows the unclassified USAF T.O. 1F-5E-1 and the local visual pack. The instrument, engine, navigation and radio review uses OCS-F5-005 through 007, 010, 012 and 019 as context for the signals. Dimensions and curves interpolate visible artwork. Clockwise scale knots, mechanical trim limits, sleeves, mask shapes and the small panel clearances are authored reconstructions. They are unsuitable as flight-model or maintenance limits.

- Figures 1-13 and 1-14 establish the pilot and instructor panels. The F-2 pilot's FCR light sits above the radar's right mounting ear. Figure 1-32 and Figure 5-1 inform the J85 scales, colored limits and speed references. Figure 1-52 shows the flap legends. Figures 1-56 to 1-58 distinguish the two attitude controls, indexer patterns, HSI shutters and compass. The standard attitude indicator follows the fitted pack. Optional ILS director equipment has different internal parts.
- Figures 1-19, 1-20, 1-25, 1-26 and 1-28 establish the vertical panels, outboard switches, deck layout, rear compass cards and ejection sequence bracket. The F-2 plates and Figure 1-61 put the transfer controls directly below the pilot compass. These specific plates take precedence over the inventory's generic transfer location. Both pedestals retain NAV MODE. The single ARC-164 installation follows Figure 1-60 sheet 2. The marked ADF position on the UHF function selector is inoperative on aircraft fitted with DF on NAV MODE. A second radio and post-service retrofit equipment are excluded.
- Figure 1-67 and the regulator close-up show the pressure graduations. The reviewer uses separate angular intervals below and above 100 psi. Both stations use the same pressure artwork under the ferrule. Each needle and the 0–5 liter quantity, OFF flag and flow window receive independent inputs.
- Figures 1-63, 1-64, 1-66, 1-74 and 1-76 establish IFF, caution positions, lighting controls, cabin air and RWR controls. The F installation has no thunderstorm control. The active and dimmed states use the procedures around Figures 1-64 and 1-66. The photographic studies guide physical appearance where the configuration agrees.
- Engraved references, station symbols, aircraft call plate, blank rear correction sleeves, preset chart grid, lens graticules, fixed speed dash, scale limits, the altimeter's two trailing zeros and decimal marks are static. The compass correction cards carry headings with blank spaces for readings. They have no effect on the magnetic compass input. The clock takes a supplied time. Its two original knob axes have no winding, timer or setting logic. The fit of a specific clock face inscription could not be verified. No operational frequencies, measured compass corrections, stores or cryptographic data are supplied.
- The tube marks, 3D gyro caps and counter wheels visualize data. The pitch texture uses a continuous angular strip on a spherical segment and a physical roll axis. Sleeves use UV motion across dedicated windows. A flight implementation must supply time histories, per-seat failures, control transfer, circuit and lamp state, lockouts, limits, actual reticle imagery and tone or sound events. Photometric calibration, stereo optics and physical headset tests remain runtime work.

Run the sequence in [README.md](README.md). The local `_renders/instrument_clearance.json` covers the assembled panel hardware, nested strokes, radio lids, two standby guides and both HSI range strips. Additional rays test six emitting indexer masks and the outer edges of all four oxygen scales. `_renders/instruments.json` records the packet's actual shaft poses, legacy commands, signals, oxygen pointer alignment, samples, returns and lighting responses. It also compares the selected pixels of each nested pivot with its attached control. This includes all ten aliases and both grips. `_renders/profile.json` checks each lens on rendered pixels as well as the unculled comparison. The commissioning views and close-ups are separate from the distributed packet.

Inspect `_renders/instrument_pairs_1.png` through `instrument_pairs_9.png` for browser and UE pairs and `instrument_study_1.png` through `instrument_study_5.png` for local visual comparisons. The original 1,200 × 800 frames include `web_pilot_nav_turn.png`, `web_rear_nav_flags.png`, `web_pilot_flight_trim0.png`, `web_rear_cage_trim1.png`, `web_radio_open.png`, `web_rear_sequence_dual.png`, `web_pilot_caution_test0.png` and `web_rear_fuel_test1.png`. For the pressure pair, `web_rear_pressure_l.png` and `web_rear_pressure_r.png` use the actual 72 mm design-eye offsets with a magnified field of view.
