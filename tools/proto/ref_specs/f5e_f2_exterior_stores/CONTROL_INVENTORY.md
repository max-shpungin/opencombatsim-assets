# Exterior & Store-Clearance Inventory — `f5e_f2_exterior_stores`

## 1. Authoritative Airframe Geometry (`F-5E` & `F-5F` Shark-Nose / Enlarged-LEX Baseline)
- **Overall Principal Dimensions (`T.O. 1F-5E-1` p. 13)**:
  - **Wingspan (including wingtip `AIM-9` launcher rails)**: `26 ft 8 in` (`8.128 m`)
  - **Overall Length (including nose pitot boom)**: `48 ft 2 in` (`14.681 m`) for single-seat `F-5E`; `51 ft 8 in` (`15.748 m`) for two-seat `F-5F`
  - **Overall Height (to vertical fin tip)**: `13 ft 4 in` (`4.064 m`)
  - **Main Landing Gear Tread**: `12 ft 6 in` (`3.810 m`)
  - **Wheelbase**: `16 ft 11 in` (`5.156 m`) for `F-5E`; `21 ft 2 in` (`6.452 m`) for `F-5F`
- **Signature Silhouettes Required Across `LOD0..LOD3`**:
  1. **Flattened Elliptical "Shark Nose" Radome (`NASA CR-158936` / `AFFDL-TR-78-94` Fig. 56)**: Distinct chined horizontal duckbill apex ahead of the twin `20 mm M39` nose gun troughs (`1` left gun only on `F-5F`), never a simple right-circular cone.
  2. **Area-Ruled ("Coke-Bottle") Mid-Fuselage & Side D-Inlets**: Pronounced splitter plates ahead of the wing root leading into twin side-by-side `J85-GE-21` tailpipes (`views/06`, `views/10`).
  3. **Sharp Wing Leading-Edge Extensions (`LEX`) & Low-Aspect-Ratio Tapered Wing**: `4%` thin supersonic wing with wingtip `LAU-100/101` Sidewinder launch rails (`views/02`, `views/04`).
  4. **Articulated DOF Nodes (`OCS-SIMG-025` & `OCS-MODG-002`)**: Nose gear (forward-retracting, 2-position hike strut), inward-retracting wide-track main gear, twin ventral belly speed-brake paddles ahead of main wheel wells, `CADC` auxiliary intake louvers aft of the wing trailing edge, leading/trailing-edge flaps, ailerons, all-movable low-set horizontal stabilators, rudder, and `7` store stations (`Tip_L`, `Outbd_L`, `Inbd_L`, `Station_CL`, `Inbd_R`, `Outbd_R`, `Tip_R`).

## 2. Multi-Angle Study View Map (`views/`)
| View File | Angle / Source | Key Dimensional & Silhouette Anchors |
| :--- | :--- | :--- |
| `views/01_manual_fig1_2_general_arrangement_300dpi.png` | 3-View Callout (`T.O. 1F-5E-1` Fig. 1-2) | Complete 29-item external component layout, aux intake doors, speed brake, guns, pitot |
| `views/02_nasa_cr158936_p011_f5f_geometry_300dpi.png` | Engineering 3-View (`NASA CR-158936` p. 11) | `F-5F` two-seat tandem canopy & stretched forward fuselage stations |
| `views/03_nasa_cr158936_p016_shark_nose_300dpi.png` | Cross-Section Plate (`NASA CR-158936` p. 16) | Exact Shark-Nose vs. conical radome planform & cross-section ellipses |
| `views/04_affdl_tr78_94_p017_f5_planforms_300dpi.png` | Planform Overlay (`AFFDL-TR-78-94` Fig. 1) | Exact `F-5A` vs `F-5E` vs `F-5F` wing, LEX, and nose length delta |
| `views/05_affdl_tr78_94_p083_shark_nose_sections_300dpi.png` | Aerodynamic Geometry (`AFFDL-TR-78-94` Fig. 56) | Shark-Nose fineness & ellipticity ratios |
| `views/06_photo_usmc_vmft401_f5n_flightline_pd.jpg` | Photo Front/3Q (`USMC VMFT-401`, PD) | Shark-nose chine highlight, splitter-plate gap, canopy bow, nose gear stance |
| `views/07_photo_usaf_527tftas_alconbury_f5e_pd.jpg` | Photo Side (`USAF 527th TFTAS` Alconbury, PD) | Authentic European Cold War Aggressor `F-5E` side silhouette & dorsal spine |
| `views/08_photo_usaf_f5f_2seat_stores_pd.jpg` | Photo Side (`USAF F-5F` `00889`, PD) | `F-5F` two-seat canopy line, intercockpit frame, and centerline/underwing stores |
| `views/09_photo_f5f_rollout_chute_pd.jpg` | Photo Side (`F-5F` Rollout, PD) | Extended landing gear stance, centerline store, and deployed drag chute |
| `views/10_photo_f5e_m39_nose_cannon_troughs.jpg` | High-Res Macro (`5616x3744` `F-5E` Nose) | Shark-Nose upper deck curvature and twin `M39` 20 mm cannon barrels / gas deflector troughs |
| `views/11_photo_f5e_main_gear_belly_speedbrakes.jpg` | High-Res Walkaround (`5616x3744` `F-5E` Belly) | Main landing gear struts, wheel doors, open ventral speedbrake paddles & aft fuselage |
| `views/12_photo_f5e_splitter_plate_lex_root.jpg` | High-Res Walkaround (`4608x2592` `F-5E` Port) | Boundary-layer splitter plate gap, side D-inlet lip, `LEX` root & forward fuselage |
| `views/13_photo_f5e_hikeable_nose_gear_strut.jpg` | Photo Macro (`F-5E` Nose Strut) | Two-position hikeable nose landing gear strut, torque links, and wheel fork *(ignore upper SSBD glove fairing)* |
