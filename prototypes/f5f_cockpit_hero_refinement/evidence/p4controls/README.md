# F-5F Pass 4 control travel

[Comparison PDF](F-5F-Pass-4-Control-Motion.pdf) · [Locked packet](../../review_packet.html) · [GLB](../../f5f_2seat.glb) · [Drive copies](delivery.json) · [Unreal captures](ue/freeze.json)

The interactive file is the place to test movement. The model contains local pivots, binding records, stops and travel. It has no baked animation clips. A static glTF viewer will not implement those bindings. The packet embeds this GLB and the F-2 control interpreter from the main checkout. The UE check separately poses the imported components. No simulation executable, control protocol, approved revision or baseline changed.

## What went wrong

The previous generic packet interpreted the authored axis letter directly in glTF space and used a common button stroke. It missed the F-2 frame conversion, linkage laws, marked stops and individual travel distances. The earlier travel audit and a check that the list opened in a browser did not exercise these gestures. [The original measurements](../p4motion/returned.json) include differences in defaults and linked positions. A discrepancy there is not necessarily a broken physical knob.

The [P11 cockpit study](../../../p11_f5f_rear_station_assembled_2seat/INSTRUMENTS.md), its motion table and the approved B-8 conventions define the moving parts. The decoder converts right, forward and up to glTF X, negative Z and Y, retaining native glTF axes where authored. It composes the delta with the original local pose. Translation follows the mounted shaft including sloped faces. Rotary stops, switch throws and linkage followers use the authored mechanical data.

- Search for `airspeed_index_knob` at 42% and `adi_pitch_trim_knob` at 25%. The knob center stays put while its face turns. The pilot’s `external_stores_knob` has four marked stops.
- `drag_chute_handle` extends 82.55 mm straight out. The separate `drag_chute_twist` cam can only turn after deployment. It turns clockwise to unlock the second pull for jettison. The release springs back. Reset All restores the preview. This sequence preserves the cockpit’s existing three bindings per station.
- The outlet rotates in the socket with independent azimuth, tilt and shutter. At high tilt and 14% azimuth a second issue appeared in Unreal. Fifteen exterior triangles faced inward. The [sleeve fix](change.json) repairs both instances through the shared indices and 17 normals. All other buffers, including all satin heel textures, match the previous model.
- The two-stage triggers and ejection grip interlocks show mechanical movement. The rear stick trigger retains its inoperative label. The standby indicator preview uses the P11 inferred reverse gesture to release the pull-and-turn latch. The pilot’s finger lift permits travel below idle.

## Evidence

The [Chrome test](chrome.json) found all 456 rows and exercised 37 targeted controls plus reset and filtering. The [comparison](parity.json) covers all 456 IDs, including 96 stationary lamp bindings and ten aliases. The [UE sweep](ue/samples.json) observed 469 component transforms at rest and after return, plus each affected part in 1,810 commands. Four mounted scenes supplement those tests. The final packet’s actual code and the separate UE pose script agreed in all 4,985 comparisons within 0.012 mm and 0.00002 per basis component. Peak errors were 0.000166 mm or less and below 0.000001 per component. The tests do not exercise every possible combination over time.

The first freeze listed the older similarly named control_motion.py as a source. Its archived [editor entry point](initial_editor.py) shows the actual import of installed_motion.py. A [second run](replay/freeze.json) recorded the right source and exactly reproduced all numeric samples, both endpoints and the third and survey poses. The [verification](verification.json) retains this correction. No first-run evidence was relabeled.

Independent reviewers motion_visual and motion_hardware checked the index, both vents, chute, guards, preset card, button and radar controls. The vent retest included nine high-tilt positions per station. motion_integration checked the axes and signs against P11, linked grip, trigger and cage behavior, the replay, browser evidence and timing. [Eight outlet checks](vent_clearance.json) and [30 sampled clearance checks](travel5.json) include raised switches and paired mechanisms. The guard tests cover sampled interactions. They do not establish continuous collision clearance in a live simulation.

Six additional installed UE imports provide [432 indexed views](../../control_review.json) with 108 distinct camera configurations at each station. The [geometry survey](surface_summary.json) and [frame checks](frame_inventory.json) use the installed digest. All 20 views of the four heel inserts are byte identical to the prior satin review. The views include fixed or scripted lighting and display inputs. They establish mechanical placement and appearance, not a live relationship between a knob and its instrument indication.

## Performance and limits

[Eight alternating launches](benchmark.json) compared the retained 249,924-triangle baseline with this 399,977-triangle model on the RTX 5090 in UE 5.9 editor at 1920 × 1080. There are [8,192 CSV samples](gpu-frames.csv), with 6,144 retained after trimming each 128-frame interval to its middle 96. Each model has 768 retained GPU samples per seat and mirror mode. No detail was removed for timing.

| Seat and mirrors | Baseline median ms | Revision median ms | Change ms | GPU p95 change ms |
| --- | ---: | ---: | ---: | ---: |
| Pilot live | 2.01065 | 2.09790 | +0.08725 | +0.09480 |
| Instructor live | 3.10240 | 3.27195 | +0.16955 | +0.15720 |
| Pilot fixed | 0.98670 | 1.01340 | +0.02670 | +0.02040 |
| Instructor fixed | 1.04365 | 1.09230 | +0.04865 | +0.04660 |

Both live medians meet the additional 0.50 ms GPU target. Total frame times fluctuate independently, reaching 28.574 ms in the revised live instructor run. These tests make no packaged, tracked headset, real input or physical fit claim. The earlier high instructor head position, thigh proxies, hood occlusion and editor shadows at FLAPS remain limitations. The importer still reports near-zero tangents and binormals on Intercockpit_Bulkhead. A small exposed seam is visible from the far-forward instructor pad diagnostic. See [ray evidence](rail_probe.json).

The [SDK](installed.json) accepted the GLB with the expected headroom warning. The [focused scan](review_assets_scan.json) cleared the model, HTML, preview and 116 motion frames. It does not replace the production check. Retained historical captures still have [reference similarity alerts](../p4satin/README.md). Keep every original alert and prior decision until resolved through the project process.

## Recheck the frozen installation

Run these from the task directory using the current seat-aware tools on main. The first two checks are read-only. The pass decision remains with Max.

```powershell
python -B pass4/control_verify.py
python -B surface_gate.py --index control_review.json --ledger control_surface.json
python -B ../../../ocs-assets/.agents/skills/inspect-unreal/scripts/evidence.py . --index control_review.json
python -B ../../../ocs-assets/.agents/skills/review-cockpit/scripts/review.py . --index control_review.json
```

For a future new revision, keep the previous indices frozen. The current geometry sequence is pass4/enamel.py followed by pass4/vent_sleeve.py. The installed pose driver is pass4/installed_editor.py, with OCS_CONTROL_REPLAY set to 1 for the independent replay. Pass 4 capture scripts, fit, optics, survey and GPU use OCS_HEEL_GUARD set to controls. The locked packet uses pass4/control_packet.py with --build. Recheck changed packets with pass4/installed_parity.mjs and pass4/control_widgets.mjs before delivery. A refreshed packet requires a new digest.
