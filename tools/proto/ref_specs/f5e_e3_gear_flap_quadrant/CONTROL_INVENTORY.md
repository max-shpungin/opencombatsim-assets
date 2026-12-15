# Control Inventory & Variant Reconciliation — `f5e_e3_gear_flap_quadrant`

## 1. Baseline Airframe & Variant Fusion Rule (`USAF F-5E E-3`, `1984–1986`)
- **Authoritative Variant**: `USAF F-5E` (`E-3` Auto-Flap serial block, `T.O. 1F-5E-1` Change 8/9, paired with `ALE-40` chaff/flare dispenser, `AN/ASG-31` optical sight, and `AN/APQ-159` radar).
- **Why Dash-1 Figures Must Be Unioned**:
  - `Fig. 1-52` (`views/06_manual_fig1_52_e3_auto_flap_thumb_300dpi.png`) zooms exclusively onto the `E-3` **`UP / FXD / AUTO`** Auto-Flap thumb switch and omits callouts for the remaining throttle grip buttons.
  - `Fig. 1-31` (`views/03_manual_fig1_31_throttles_full_callouts_300dpi.png`) shows the complete twin-grip switchology (**`Microphone Button`**, **`Speed Brake Switch`**, **`Sight Cage Button`**, **`Missile Uncage Switch`**, **`Chaff/Flare Release Button`**, and **`Fingerlifts`**) drawn on an earlier `EM/CR/UP` maneuver-flap grip.
  - **Mandatory Union**: On an `E-3` aircraft, the pilot has **100% of the grip controls in `Fig. 1-31`**, with the inboard thumb slider updated to the **`UP / FXD / AUTO`** `E-3` Auto-Flap track from `Fig. 1-52`.

## 2. Anti-Hallucination Pitfalls (Never Repeat)
1. **Left Throttle Outboard Boss Is `Chaff/Flare Release` (Not a Cosmetic Cap)**: The shrouded cylindrical boss projecting from the outboard face of the Left (`#1`) throttle barrel houses the `ALE-40` Chaff/Flare momentary release pushbutton (`ThrottleLeft_ChaffFlareBtn`). Never model it as a blank plug or cap.
2. **Forward Face of Right (`#2`) Throttle Carries `Sight Cage` + `Missile Uncage`**: Under the index and middle fingers on the forward face of the Right throttle barrel sit two distinct momentary controls (`ThrottleRight_SightCageBtn` upper, `ThrottleRight_MissileUncageSw` lower).
3. **Both Throttle Arms Carry Mechanical `Fingerlifts`**: Each throttle arm has a spring-loaded forward fingerlift loop/trigger (`ThrottleFingerLift_L`, `ThrottleFingerLift_R`) below the barrel grip that must be lifted to retard the lever past the `IDLE` stop to `OFF`.
4. **Sculpted Barrel Contours (Zero Stacked Boxes)**: Model the paired left/right throttle grips via Catmull-Clark subdivision control cages or smooth multi-station lofts (`ocs_loft`), never stacked rectangular boxes.
5. **Excluded Non-`E-3` Controls**: Omit the `E-1/E-2`-only `External Stores Jettison T-Handle` (replaced on `E-3` by the main-panel `EMERGENCY ALL JETTISON` pushbutton, `T.O. 1F-5E-1` Fig. 1-37). Do not copy post-2010 center-pedestal glass displays seen on modernized `F-5N+` upgrades.

## 3. Multi-Angle Study View Map (`views/`)
| View File | Angle / Source | Key Features & Dimensional Anchors |
| :--- | :--- | :--- |
| `views/01_manual_fig1_12_e3_front_panel_300dpi.png` | Ortho Front (`T.O. 1F-5E-1` Fig. 1-12) | Relative placement of Landing Gear sub-panel (left vertical leg) and `FLAPS` circular indicator window |
| `views/02_manual_fig1_24_e3_left_console_300dpi.png` | Ortho Top (`T.O. 1F-5E-1` Fig. 1-24) | `MS25212` `5.750 in` (`146.05 mm`) left-console rail width, quadrant footprint, outboard `FLAPS` paddle lever |
| `views/03_manual_fig1_31_throttles_full_callouts_300dpi.png` | Multi-Angle Technical (`Fig. 1-31`) | Exact locations of `Sight Cage`, `Missile Uncage`, `Chaff/Flare`, `Mic`, `Speed Brake`, and `Fingerlifts` |
| `views/04_manual_fig1_32_engine_fingerlifts_300dpi.png` | Technical Callout (`Fig. 1-32`) | `OFF / IDLE / MIL / MAX` quadrant track detents and fingerlift actuation |
| `views/05_manual_fig1_50_landing_gear_panel_300dpi.png` | Ortho Front (`Fig. 1-50`) | `NOSE / LEFT / RIGHT` green `MS25041` lamp triangle, `MS25165` wheel lever, `WARNING SILENCE`, hazard `DOWNLOCK OVERRIDE` |
| `views/06_manual_fig1_52_e3_auto_flap_thumb_300dpi.png` | Technical Detail (`Fig. 1-52`) | `E-3` `UP / FXD / AUTO` inclined thumb track, ribbed slider pad, and 5-state `FLAPS` drum |
| `views/07_photo_f5e_lampcheck_front_left_panel_pd.jpg` | Photo Front (`E-3` Lampcheck, PD) | Real lens colors (emerald green `MS25041` domes, ruby/amber wheel handle, crisp `MS33558` legends) |
| `views/08_photo_f5e_payerne_e3_left_gear_stick_oblique.jpg` | Photo Oblique (`5616x3744` Swiss `E-3`) | 3D relief of `E-3` left gear/flap sub-panel, `CHUTE` handle, `LG DOWN` wheel, left console & `B-8` stick |
| `views/09_photo_f5_left_gear_panel_wheel_macro.jpg` | Photo Macro (Northrop `CF-5` Left Panel) | `LG DOWN` yellow wheel lever, vertical slot, 3 safe lamps, `DOWN LOCK OVERRIDE` hazard stripe, `FLAPS` window & grip top *(see `CF-5A` vs `E-3` caveat)* |
| `views/10_photo_f5_twin_throttle_quadrant_macro.jpg` | Photo Macro (Northrop Twin Throttles) | Arched `POWER CONTROL / IDLE / OFF` throttle drum, sculpted grip heads, inboard buttons/thumb switch & friction lever *(fuse with `Figs. 1-31 & 1-52` for `E-3` switchology)* |
| `views/11_photo_f5_throttles_left_console_stick.jpg` | Photo Wide Interior (Northrop Left Console) | 3D spatial relationship between twin throttle quadrant, `MS25212` left console bay, armament sub-panel & `B-8` stick |
