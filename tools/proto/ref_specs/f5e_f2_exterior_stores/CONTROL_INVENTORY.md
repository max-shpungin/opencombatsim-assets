# Exterior & Store-Clearance Inventory — `f5e_f2_exterior_stores`

## 1. Authoritative Airframe Geometry (`F-5E` & `F-5F` Shark-Nose / Enlarged-LEX Baseline)
- **Overall Principal Dimensions (`T.O. 1F-5E-1` p. 13 & `NASA CR-158936` Figs. 2–3)**:
  - **Wingspan (including wingtip `AIM-9` launcher rails)**: `26 ft 8 in` (`8.128 m`)
  - **Overall Length (including nose pitot boom)**: `48 ft 2 in` (`14.681 m`) for single-seat `F-5E`; `51 ft 8 in` (`15.748 m`; NASA `15.76 m`) for two-seat `F-5F`
  - **Overall Height (to vertical fin tip)**: `13 ft 4 in` (`4.064 m`) for `F-5E`; `4.020 m` for `F-5F`
  - **Stabilator Span**: `4.310 m` (`169.58 in`), low-set **below** the `J85` exhaust centerline (`z ≈ 1.45 m` vs nozzle center `z ≈ 1.66 m`)
  - **Main Landing Gear Tread**: `12 ft 6 in` (`3.810 m`)
  - **Wheelbase**: `16 ft 11 in` (`5.156 m`) for `F-5E`; `21 ft 2 in` (`6.452 m`) for `F-5F`
- **Orthographic Silhouette Mandate (Anti-Drift Rule)**:
  - Ground fuselage/canopy/wing/empennage/gear stations directly in `f5e_ortho_stations` (fuselage dorsal spine & hull width only; nose gear axle at `d = 4.04 m` for exact `5.156 m` wheelbase) and `vertical_fin_stations` (separate vertical tail fin & rudder profile) inside `SPEC_SHEET.toml` (digitized from `NASA CR-158936` Figs. 2–3 — `views/02`, `views/03` — plus `views/owner_01_f5e_3view_7station_stores.png` and `views/owner_02_f5e_scale_m39_gear_details_4k.png` *(when staged locally)*).
  - Key proportional signatures that MUST hold:
    1. **Long Razor-Slim Needle Nose (`3.75 m` radome apex to windscreen on `F-5E`, `+1.067 m` stretch on `F-5F`)**: Flattened elliptical "Shark Nose" cross-sections (`views/06`, `views/11`), never a stubby cone; fuselage half-width ahead of the inlets stays `<= 0.49 m` (`0.98 m` total width) with belly flat at `z ≈ 1.00 m`.
    2. **Compact Side D-Inlets & Blended `LEX`**: Boundary-layer splitter plates sit cleanly beside the aft canopy (`d ≈ 6.1 m`), total width across inlet fairings `~1.76 m` (never `> 1.9 m`), smoothly feeding the sharp `LEX` and thin `4%` low-aspect-ratio wing.
    3. **Low-Set Horizontal Stabilators & Tall Tapered Fin**: Horizontal stabilators mount low beneath the twin `J85-GE-21` nozzles; vertical fin rises separately (`vertical_fin_stations`) from `d ≈ 11.2 m` (`z = 2.20 m` fuselage spine) to `4.064 m` tip while the aft fuselage dorsal spine tapers cleanly to `1.86 m` at the nozzle exit.
    4. **Orthographic Overlay Self-Check**: Before finishing `P-12` or `P-13`, render orthographic Top, Side, and Front silhouettes in Blender and composite them over `views/owner_01_f5e_3view_7station_stores.png` *(when staged locally; guaranteed catalog fallback: `views/03_nasa_cr158936_p049_f5e_3view_300dpi.png`)* for `F-5E`, or `views/02_nasa_cr158936_p048_f5f_3view_300dpi.png` for `F-5F`, inside `.gitignore`d `_renders/ortho_overlay_check.png` to visually confirm tight silhouette agreement.
- **Articulated DOF Nodes (`OCS-SIMG-025` & `OCS-MODG-002`)**: Nose gear (forward-retracting, 2-position hike strut), inward-retracting wide-track main gear, twin ventral belly speed-brake paddles ahead of main wheel wells, `CADC` auxiliary intake louvers aft of the wing trailing edge, leading/trailing-edge flaps, ailerons, all-movable low-set horizontal stabilators, rudder, and `7` store stations (`Tip_L`, `Outbd_L`, `Inbd_L`, `Station_CL`, `Inbd_R`, `Outbd_R`, `Tip_R`).

## 2. Multi-Angle Study View Map (`views/`)
| View File | Angle / Source | Key Dimensional & Silhouette Anchors |
| :--- | :--- | :--- |
| `views/01_manual_fig1_2_general_arrangement_300dpi.png` | 3-View Callout (`T.O. 1F-5E-1` Fig. 1-2) | Complete 29-item external component layout (`E` & `F`), aux intake doors, speed brake, guns, pitot |
| `views/02_nasa_cr158936_p048_f5f_3view_300dpi.png` | Engineering 3-View (`NASA CR-158936` Fig. 2, p. 48) | Exact `F-5F` two-seat orthographic 3-view with metric & inch fuselage stations (`15.76 m`, `6.44 m` wheelbase, `4.31 m` tailplane) |
| `views/03_nasa_cr158936_p049_f5e_3view_300dpi.png` | Engineering 3-View (`NASA CR-158936` Fig. 3, p. 49) | Exact `F-5E` single-seat orthographic 3-view with metric & inch fuselage stations (`14.68 m`, `5.17 m` wheelbase, `275 gal` CL tank) |
| `views/04_nasa_cr158936_p079_forebody_fineness_300dpi.png` | Forebody Comparison (`NASA CR-158936` Fig. 13, p. 79) | Exact `F-5A` vs `F-5E` (`4.8D`) vs `F-5F` (`6.0D`) forebody fineness ratio geometry |
| `views/05_affdl_tr78_94_p018_f5_planforms_300dpi.png` | Planform Genealogy (`AFFDL-TR-78-94` Fig. 1, p. 18) | Exact `F-5A` vs `F-5E` vs `F-5F` wing, LEX, inlet, and nose-length planform comparison |
| `views/06_affdl_tr78_94_p083_shark_nose_sections_300dpi.png` | Aerodynamic Geometry (`AFFDL-TR-78-94` Fig. 56, p. 83) | Exact Shark-Nose fineness, `50°` chine sweep, and flattened elliptical cross-sections |
| `views/07_photo_usmc_vmft401_f5n_flightline_pd.jpg` | Photo Front/3Q (`USMC VMFT-401`, PD) | Shark-nose chine highlight, splitter-plate gap, canopy bow, nose & main gear stance |
| `views/08_photo_usaf_527tftas_alconbury_f5e_pd.jpg` | Photo Side (`USAF 527th TFTAS` Alconbury, PD) | Authentic European Cold War Aggressor `F-5E` pure side silhouette & sleek nose-to-tail proportions |
| `views/09_photo_usaf_f5f_2seat_stores_pd.jpg` | Photo Side (`USAF F-5F` `00889`, PD) | `F-5F` two-seat canopy line, low-set stabilator height, and centerline/underwing stores |
| `views/10_photo_f5f_rollout_chute_pd.jpg` | Photo Side (`F-5F` Rollout, PD) | Extended landing gear stance, centerline store, and deployed drag chute |
| `views/11_photo_f5e_m39_nose_cannon_troughs.jpg` | High-Res Macro (`5616x3744` `F-5E` Nose) | Shark-Nose upper deck curvature and twin `M39` 20 mm cannon barrels / gas deflector troughs |
| `views/12_photo_f5e_main_gear_belly_speedbrakes.jpg` | High-Res Walkaround (`5616x3744` `F-5E` Belly) | Main landing gear struts, wheel doors, open ventral speedbrake paddles & aft fuselage |
| `views/13_photo_f5e_splitter_plate_lex_root.jpg` | High-Res Walkaround (`4608x2592` `F-5E` Port) | Boundary-layer splitter plate gap, side D-inlet lip, `LEX` root, canopy sill & nose gear strut |
| `views/owner_01_f5e_3view_7station_stores.png` *(when staged locally)* | Clean Orthographic 3-View (Local Owner Study) | Optional clean orthographic Top / Side / Front `F-5E` silhouette for station digitization & overlay verification (fallback: `views/03_nasa_cr158936_p049_f5e_3view_300dpi.png`) |
| `views/owner_02_f5e_scale_m39_gear_details_4k.png` *(when staged locally)* | 4K Scale-Barred 3-View & Details (Local Owner Study) | Optional metric/foot scale bar, nose/main gear mechanical drawings, `M39` cannon bay & 7-station store profiles (fallback: `views/01`, `views/03`, `views/11..13`) |
