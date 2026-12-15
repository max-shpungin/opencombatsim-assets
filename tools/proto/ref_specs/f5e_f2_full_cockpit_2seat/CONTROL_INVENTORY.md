# Control Inventory & Two-Seat Architecture — `f5e_f2_full_cockpit_2seat` (`W5-1` Flagship #1)

## 1. Two-Seat `PlatformModule` Conformance Goals (`OCS-F5-001..022`, `OCS-MODG-001`)
- Proves OpenCombatSim's **zero-MFD, twin-engine, two-seat (`ocs_seat_id = 0` Front Pilot + `ocs_seat_id = 1` Rear Instructor/WSO)** `PlatformModule` contract ahead of single-seat digital `F-16C Block 50`.
- **Front Station (`Seat 0`)**:
  - **Main Panel (`Fig. 1-12`)**: `AN/ASG-31` Lead-Computing Optical Sight (`LCOS`) combiner glass + reticle depression drum, `AN/APQ-159` direct-view radar B-scope with rubber glare hood, `AVU-8` Airspeed/Mach (`3-1/8 in`), `ARU-20/A` Attitude Indicator (`3-1/8 in`) + `FAST-ERECT` button, `AAU-34/A` Altimeter (`3-1/8 in`), `HSI` (`3-1/8 in`), `AOA` gauge + left canopy-bow `AOA` Indexer, twin `2-1/4 in` (`MS33638`) `J85` engine cluster (`L/R RPM`, `L/R EGT`, `L/R Nozzle %`, `L/R Fuel Flow`, `AUX INTAKE DOORS`, dual `Oil/Hyd Pressure`, dual-pointer `Fuel Quantity`), Armament Control Panel (`7` station switches, `SELECT JETTISON` pull-to-unlock toggle, `EMERGENCY ALL JETTISON` red guarded button), and left-leg Landing Gear + `FLAPS` drum sub-panel (`f5e_e3_gear_flap_quadrant`).
  - **Left Console (`Fig. 1-24`)**: `MS25212` `5.750 in` rail bay hosting Twin `J85` Throttles (`E-3` grip controls), outboard `FLAPS` paddle, `L/R ENGINE START` buttons, guarded `L/R FUEL SHUTOFF`, `EXT FUEL` (`CL`/`PYLONS`), `AUTOBALANCE`/`CROSSFEED`, `PITCH/YAW DAMPER` & `RUDDER TRIM`.
  - **Right Console (`Fig. 1-26`)**: `BATT` & `L/R GEN` electrical switches, `AN/ARC-164` 20-channel UHF radio (`Fig. 1-60`), `AN/ARN-118` TACAN, `AN/APX-72/101` IFF, Oxygen regulator, and Console/Instrument/Flood lighting rheostats.
- **Rear Station (`Seat 1`, `F-5F` `F-2` Block)**:
  - Stepped `+130 mm` higher eye datum behind the intercockpit windshield/arch bulkhead (`views/10`, `views/11`) with dual rear-view mirrors, full flight/engine gauge suite (`Fig. 1-14`, no radar scope in rear), mechanical twin throttles (with spring-centered `AUTO/UP` override flap thumb switch per `T.O. 1F-5E-1` p. 88), `B-8` flight stick, and `COMM/NAV OVERRIDE` transfer panel (`Fig. 1-60`).

## 2. Study View Cross-Reference (`views/`)
- `views/01..08`: `300 DPI` technical layouts from `USAF T.O. 1F-5E-1` covering Front & Rear general cockpit arrangements (`Figs. 1-7, 1-8`), main panels (`Figs. 1-12, 1-14`), left/right consoles (`Figs. 1-24, 1-26`), `B-8` stick (`Fig. 1-54`), and `ARC-164`/Transfer panels (`Fig. 1-60`).
- `views/09`: Full-panel illuminated lampcheck photo (`Public Domain` Swiss `E-3` `F-5E`) grounding gauge layout, glare-shield overhang, and `ASG-31` sight proportions.
- `views/10..12`: `3744x5616` vertical `F-5E (E-3)` interior (`views/10`), `5616x3744` Northrop Improved Ejection Seat headbox/canopy thruster linkage macro (`views/11`), and Northrop twin throttle quadrant / left console 3D close-up (`views/12`).
- `views/13..14`: `4000x3000` port and starboard tandem `F-5F` cockpit/canopy walkarounds grounding front-to-rear seat elevation step, canopy rail sill height, and ejection seat headrest profiles.
