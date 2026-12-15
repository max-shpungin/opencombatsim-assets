# Exterior & Block 50 Identification Guide — `f16c_blk50_exterior_lods`

## 1. Mandatory `F-16C/CM Block 50` External Visual Identifiers
1. **`MCID` ("Big Mouth" Modular Common Inlet Duct)**: Wider, flatter oval lip geometry (`views/03`) with internal navigation lights mounted on the inlet lip flanks (unlike NSI "small mouth" Block 15/25/32/42 intakes).
2. **`General Electric F110-GE-129` Exhaust Nozzle**: Overlapping dark carbon-composite / metallic outer turkey-feather petals (`views/04`, `views/05`)—distinct from Pratt & Whitney `F100-PW-220/229` exposed actuator links.
3. **Blended Wing-Body (`BWB`) Chine & `W3Enlarged` Strake (`NASA TP-1538` Fig. 2)**: Continuous smooth chine blending from the radome tangent line into the forebody strake and wing root (`views/01`, `views/02`, `views/07`)—must be generated via smooth multi-station fuselage/wing lofting (`ocs_loft`), never sharp box intersections.
4. **Frameless Forward Polycarbonate Bubble Canopy**: Zero forward windshield arch bow (`views/02`); single aft structural canopy bow behind the `ACES II` headrest.
5. **11 Hardpoint Nodes (`Stations 1..9` + `5L` `AN/ASQ-213 HTS` + `5R` `Sniper XR`/`LANTIRN`)**: `LAU-129` missile rails on wingtips (`1`, `9`) and outer stations (`2`, `8`), `M61A1` 20 mm rotary cannon port on upper-left strake root, twin ventral fins, and aft split-clamshell speedbrakes flanking the `F110` tailpipe.

## 2. Multi-Angle Study View Map (`views/`)
- `views/01_nasa_tp1538_p101_f16_3view_300dpi.png`: `NASA TP-1538` Fig. 2 3-view general arrangement (`300 DPI`).
- `views/02_photo_f16cm_52fw_spangdahlem_blk50_3q_pd.jpg`: `6708x4472` (`30 MP`) `Public Domain` USAFE `52nd FW` Spangdahlem `F-16CM Block 50` (`MCID` wide-mouth intake, `AN/ASQ-213 HTS` on `5L`, `Sniper` pod on `5R`, full 9-station stores, and extended landing gear).
- `views/03_photo_f16cm_52fw_91_0418_port_side.jpg`: `4096x2304` USAFE `52nd FW` Spangdahlem `F-16CM Block 50` (`91-0418`) port profile showing `HTS` pod, `MCID` mouth, `M61A1` gun port, `LAU-129` wingtip rail, and ventral fins.
- `views/04_photo_f16cm_canopy_birdslicers_top_pd.jpg`: `3306x2200` `Public Domain` USAF `F-16CM Block 50` top-front view showing seamless bubble canopy, `4` `APX-113` `"Bird Slicer"` AIFF blades, `HUD` combiner, and `ACES II` headbox.
- `views/05_photo_f16cm_canopy_sill_chine_pd.jpg`: `Public Domain` `F-16CM` bubble canopy sill, forebody chine, `AoA` vane, and radome seam.
- `views/06_photo_f16cm_f110_ge129_engine_pd.jpg`: `6048x4024` `Public Domain` USAF `148th FW` `F110-GE-129` turbofan & divergent nozzle assembly beside Block 50 `F-16CM`.
- `views/07_photo_f16_chin_intake_diverter_nosegear.jpg`: `3222x2736` macro of chin air intake lip, boundary-layer diverter, internal strut, and nose landing gear drag brace.
- `views/08_photo_f16_exhaust_nozzle_petals.jpg`: `3176x2736` macro of variable exhaust nozzle turkey-feather petals and titanium shroud.
- `views/09_photo_f16_m61_cannon_muzzle_trough.jpg`: `1814x1613` macro of port-strake `M61A1` 20 mm Vulcan rotary cannon muzzle trough and gas purge louvers.
