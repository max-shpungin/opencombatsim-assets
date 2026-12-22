# P-UE1 · F-5 editor calibration

**Pilot scan fails. Instructor scan passes the editor framing test.** [Pilot at 1080p](evidence/ue5.png) · [Instructor at 1080p](evidence/station_A_1920.png) · [Both exterior kits](evidence/quarter_sun.png) · [Measurements](baseline.json)

This receipt covers a measurement of existing fixtures. Retain the P-11 and P-06 pins and the current limits. P-11d owns the eventual four-candidate acceptance. All four questions below remain OPEN for Gemini.

## P-UE1-06 · B06 · Monitor camera

| Native frame | Pilot day / night | Instructor day / night |
|---|---|---|
| 1920 × 1080 | [Fail](evidence/ue5.png) / [fail](evidence/night0_1920.png) · 18.79 px lost | [Pass](evidence/station_A_1920.png) / [pass](evidence/station_B_1920.png) |
| 2560 × 1440 | [Fail](evidence/day0_2560.png) / [fail](evidence/night0_2560.png) · 25.06 px lost | [Pass](evidence/station_A_2560.png) / [pass](evidence/station_B_2560.png) |
| 3440 × 1440 | [Fail](evidence/day0_3440.png) / [fail](evidence/night0_3440.png) · 25.06 px lost | [Pass](evidence/station_A_3440.png) / [pass](evidence/station_B_3440.png) |

**Pilot.** At the original eye, −14° pitch and 76° horizontal at 16:9 (92.786° ultrawide), the caged 50 mrad ring, horizon, runway edges, primary and engine needles, warnings, scale, center and three edge ticks share one frame. The camera knob masks the near centerline. The hood hides the upper tick and range line. Projecting the exported rubber triangles onto the dial at its center column gives **11.67 mm of 82 mm** hidden, or 14.23% of height. This fraction describes a column, not the area of the display. Wider images retain the same vertical obstruction.

In millimeters forward and up, the highest inner lip is (612, −269.1) and the required top point is (660.83, −279). At the most favorable longitudinal bound 160 mm aft, clearing the crown would require the eye below −112.58 mm. The bottom of the ring through the lower combiner edge (679, −51) requires at least −30.02 mm. The resulting **82.56 mm gap** widens farther forward. The lip drops toward either side. Pitch and field of view only reframe those rays. Even the [extreme diagnostic](evidence/day0_limit.png), 150 mm aft and 27 mm down, loses 5.87 mm plus part of the ring and sits only 6.6 mm from the seat. The provisional 60° test also cuts off the lower panel. No passing pilot default.

The runway starts 1 km ahead and 60 m down, about 60 mrad below level. It is a reference through the cockpit opening. The 196 mrad F and 182 mrad E pitot checks in B05 are separate aircraft datums. Neither a complete F nose nor a seated pilot is fitted here. Do not use the E kits to certify an F sightline. **Recommendation for Max** — keep the hood intact. If full range visibility remains mandatory, authorize a separate reversible monitor-only aid study after the cockpit audit. No aid or altered geometry was used.

**Instructor.** The [design eye](evidence/s1_normal_fixed.png) leaves the threshold behind the front seat. The tested provisional preset below raises the camera without moving the physical eye datum. The threshold and a short centerline appear below the bow, with horizon above, both banks of dials, warnings and all five scope marks together. There is no rear optical sight. The runway is faint at night. Independent blind reads distinguished right FIRE from [both off](evidence/station_C_1920.png) and returned scales 10, 5 and 20 correctly. Retest with occupied seats and full lighting before family acceptance.

```toml
# W5-1 candidate for Seat 1 only. Right, up, aft in the glTF frame.
design_eye_m = [0.0, 0.13, 1.43]
default_monitor_eye_offset_m = [0.0, 0.085, 0.0]
default_monitor_pitch_deg = -16.0
default_monitor_hfov_deg = 74.0  # 16:9, Hor+ gives 90.717 degrees at 3440x1440
```

The selected eye point is 167.74 mm from the rear seat mesh and 124.59 mm from the canopy acrylic. This improves on 94.47 mm to the seat in the aft trial. These are point distances. Keep physical head fit, recentering, picking and tracked operation open. Gemini should carry the rear preset provisionally and withhold the front default. The single-seat E needs its own test.

## P-UE1-01 · B01 · Movable parts and mirrors

P-11 has 247,711 triangles, 988 primitive uses and 185 materials. Both Interchange imports reconciled all 456 bindings. Of 425 direct control meshes, 96 are lamp meshes. Even treating all lamps as free leaves 329 plus 59 hands, or 388 against 320 before shell and fixtures. Preserve all bindings. Pilot and instructor have 208 and 121 non-lamp control meshes plus 30 and 29 hands respectively.

| Eye at 1080p | Visible BasePass rows / triangles | Base scene RHI | Frozen RHI | Updating RHI | Added draws | Paired wall Δ |
|---|---:|---:|---:|---:|---:|---:|
| Pilot forward | 358 / 107,177 | 129 | 1,433 | 3,104 | 1,671 | +4.32 ms |
| [Pilot console](evidence/s0_console_fixed.png) | 245 / 145,963 | 128 | 978 | 978 | 0 | +0.91 ms |
| Instructor forward | 324 / 173,124 | 131 | 1,659 | 4,857 | 3,198 | +7.56 ms |
| [Instructor console](evidence/s1_console_fixed.png) | 192 / 136,387 | 128 | 799 | 799 | 0 | +1.65 ms |

The base scene hides cockpit meshes. RHI counts cover the entire editor frame. Frozen and updating use the same cameras and display inputs. The inherited curved mirror rig issues two and four 512² scene captures forward, none on console views. Wall time includes Python and synchronous readback. Editor cadence shifted even on both zero-capture controls. Treat the timings as local observations only. The previous powered lighting driver was unavailable and the GPU differs from P-11.

**Reject blanket culling.** Compare the port linkage in the [full](evidence/s1_normal_fixed.png) and [masked](evidence/s1_normal_culled.png) frames at x370–443, y348–458. Hiding the other seat's tagged components loses visible hardware including `PilotCanopy_Balance`. The 373 fewer RHI draws cannot be credited. Pilot counts stayed flat. The mask leaves reflected views intact. Gemini should prioritize rigid batching with individual picking and motion, distinguish shared canopy hardware explicitly, and test visibility in reflections before adopting any per-seat limit. Resolve the v1 conflict before P-11b sign-off.

## P-UE1-02 · B02 · Texture ingestion

Stock Interchange rejected required `KHR_texture_basisu` outright. External native KTX2 produced a mesh and material with **zero bound maps**. The importer rejected each BC7 sRGB, BC7 linear ORM and BC5 +Y URI, and standalone imports reported an unknown extension. Gamma, swizzle and residency remain unverified for either KTX path. The PNG control resolved all four parameters with one shared linear ORM, sRGB color and the normal green flip. UE recorded three five-level chains of 4 KiB each. The existing cockpit's 24 loaded chains total 78.6875 MiB.

One native 4K BC chain takes 22,369,648 bytes before headers or geometry. The existing P-11 packet is 19,141,636 bytes. Keep both 20 MiB caps. Gemini should decide how to validate external resources, provide an explicit editor import path and account for shared mips by digest. P-16 still owns packaged upload and deduplication. No browser changes or packet regeneration here.

## P-UE1-05 · B05 · Display surfaces

Read against the Code [2] table in the local Track A reply. See [static pilot](evidence/static0.png), [static instructor](evidence/static1.png), [search](evidence/ue5.png), [track](evidence/track0.png) and [power removed](evidence/dark0.png). The pilot has `OCS_HUD`. The dial nodes use shared artwork. Gemini should require `OCS_RADAR_SCOPE` and `OCS_RADAR_REPEATER` on their actual finite surfaces in P-11b.

The scripted sight uses an angular dot and ring through the combiner. The track sample moves the image and adds an arc and diamond. Manual depression clips behind hardware. The two scopes retain fixed center and edge probes while search bars give way to a track cross. Power removal clears the electronic stimuli. Mechanical hands retain the preceding pose. These discrete samples do not validate authentic symbol geometry, every mode, timing or Rust state.

Preserve `rear_fcs_lamp` (MSL), `rear_camera_lamp` (DF), `rear_mode_lamp` (GUNS) and `rear_manual_lamp` (MAN). All four metadata colors are white despite amber material suffixes. MSL and MAN were driven. DF and GUNS were mapped only. Both FCR lenses are green in P-11. The Code [2] manual calls for yellow. Cockpit pack owner_09 and Payerne 10 do not resolve powered tandem tint. Use the manual as the working emission reference pending confirmation. Leave single-seat applicability open. Gemini should confirm the alias map and powered color before atlas work.

## Reproduction and identity

Run from the repository root using Python with NumPy and Pillow, UE 5.9 and Blender 5.3's bundled libktx. Set `KTX_BIN` to an alternate compatible DLL directory if necessary. No Blender or browser session is needed. The first command prints a fresh directory for each subprocess. Supply the common parent of those directories to the reducer.

```powershell
python -B prototypes/ue5_harness/inspect_f5.py
python -B prototypes/ue5_harness/reduce_f5.py prototypes/pue1_ue5_inspection/_renders/<run>
```

The reducer writes `metrics.json` beside the captures. Original run directories, settings, states, raw sample summaries, source paths and evidence digests are in [baseline.json](baseline.json). [Review](production_review.json) records the interpretation. The [side view](evidence/side_neutral.png) and [neutral three-quarter](evidence/quarter_neutral.png) show the E kits on the same datum. Overall length, width and height are 14.681, 8.128 and 4.064 m. All three tires touch grade. Check empty cockpit fit, faint glazing, root and intake joins, nozzle blanks and petals in P-12-audit.

| Unchanged source | SHA-256 |
|---|---|
| P-11 | `8a5af764269d8dbd1db22a9c2d42e30318c67389ef43a770401a93007789d23c` |
| P-12a | `4b6bcc561134f29d54e78f41ab0074a3854bfe47ece607f560ad6486e664999f` |
| P-12b | `abefde22e846407abd9a0815b306106e814c09d7a48beb45e5e0842e54871333` |
