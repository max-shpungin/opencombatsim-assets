# Control Inventory & Block 50 Baseline Filter — `f16c_blk50_full_cockpit` (`W5-6` Flagship #2)

## 1. Strict Single-Block Baseline (`USAF F-16CM Block 50 CCIP`, `<= 2010`)
OpenCombatSim ships **one** Viper study cockpit through `v1.0`: `USAF F-16C/CM Block 50` (`F110-GE-129`, `APG-68(V)5`, `CCIP` upfront/color displays, `AN/ASQ-213 HTS`, `Sniper XR`/`LANTIRN`). Never mix earlier block plates into this asset:
- **HUD**: Standard `MIL-STD-1787B` flat single-glass combiner on symmetric cast stanchions (**never** the Block 40/42 `LANTIRN WAR` wide-angle curved dual-element diffractive HUD).
- **MFDs**: Dual `4.0 × 4.0 in` Color `CMFD`s (`OCS_MFD_LEFT`, `OCS_MFD_RIGHT`), `20` tactile `OSB`s per bezel, with `Standby ADI / ASI / Altimeter` + `AOA` + `VVI` between/around the center pedestal (no post-2012 `Center Pedestal Display / CPD`).
- **Countermeasures (`CMDS`)**: Digital `AN/ALE-47` panel on the left auxiliary console (`RWR`, `JMR`, `MWS` switches, `O1/O2/CH/FL` switches + green LED quantity windows, `PRGM 1–4/BIT` knob, `MODE OFF/STBY/MAN/SEMI/AUTO/BYP` knob)—never the older analog `ALE-40` panel.
- **Sensor Power (`SNSR PWR`, Right Auxiliary/Console)**: Includes **both** `LEFT HDPT` (`Station 5L` `AN/ASQ-213 HTS` pod) and `RIGHT HDPT` (`Station 5R` `TGP`), plus `FCR` and `RDR ALT`.
- **Engine Instruments (Right Main Sub-Panel)**: `GE F110-GE-129` scales (`OIL`, `NOZ POS 0–100%`, `RPM`, `FTIT`) + `Fuel Flow` counter + `PFL` (`Pilot Fault List`) window.

## 2. Multi-Angle Study View Map (`views/`)
- `views/01..03`: `300 DPI` primary display & HUD geometry plates (`AFMAN 11-2F-16 Vol 5` & `MIL-HDBK-87213A`).
- `views/04..05`: `3072x2304` `Public Domain` digital `F-16C` cockpit full interior (`views/04`) and zoomed upfront macro (`views/05`) showing `ICP` keypad/DCS Dobber/thumbwheels, `HUD` stanchions, dual 20-OSB Color `MFD`s, left `LG` lever + `DN LOCK REL` + digital `ALE-47 CMDS`, standby pedestal, and force-sensing sidestick.
- `views/06`: Block 50/52 `CCIP` dual Color `CMFD`s, right-glareshield `DED` bezel, `MASTER ARM`, center standby cluster, and yellow `PULL TO EJECT` ring *(ignore two-seat aft repeater hood on glareshield top)*.
- `views/07`: Close-up macro of sculpted `F-16` force-sensing sidestick casting, transducer boot, right console `MS25212` panels, and canopy lock spider lever.
- `views/08..09`: Top-down in-situ view of the `30°` reclined `ACES II` ejection seat, green emergency `O2` cylinder, harness, sidestick, and `HUD` (`views/08`), paired with `Public Domain` USAF `ACES II` rear structural frame & guide-roller detail (`views/09`).
- `views/10`: `NMUSAF` Cold War Gallery F-16 front-panel datum reference *(caveat: museum airframe is an `F-16A`—use strictly for cockpit tub/glareshield sightline geometry, never for Block 50 `ICP`/`CMFD`/`CMDS` switches)*.
