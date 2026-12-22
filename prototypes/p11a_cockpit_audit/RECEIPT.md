# Prototype Completion Receipt — P-11a: F-5 cockpit reconciliation audit

- **Status**: `completed`
- **Delivery stage**: `audit`
- **Branch**: `proto/p-11a` (base `main` @ `c7cdbed598ea118146e51d2f9223ae0fed0adcee`)
- **Completed (UTC)**: `2026-12-22T01:13:38+00:00`
- **Asset Class**: `prop`
- **Validator (`check-asset`)**: `N/A / skipped`
- **Review Packet**: `None`

## Plain-English Summary
Audited the unchanged F-5F tandem cockpit and five F-5E sources. Reconciled 40 deferred findings and the blocked headset check. Protected 456 control IDs and mapped the grip, compass and monitor issues to follow-up work.

## Files Recorded on Branch
- `prototypes/p11a_cockpit_audit/README.md`
- `prototypes/p11a_cockpit_audit/RECEIPT.json`
- `prototypes/p11a_cockpit_audit/RECEIPT.md`
- `prototypes/p11a_cockpit_audit/TRACK_A.md`
- `prototypes/p11a_cockpit_audit/cockpit_audit.json`
- `prototypes/p11a_cockpit_audit/evidence/aft_hood.png`
- `prototypes/p11a_cockpit_audit/evidence/b8_hand.png`
- `prototypes/p11a_cockpit_audit/evidence/b8_port.png`
- `prototypes/p11a_cockpit_audit/evidence/camera_head.png`
- `prototypes/p11a_cockpit_audit/evidence/engines.png`
- `prototypes/p11a_cockpit_audit/evidence/headbox.png`
- `prototypes/p11a_cockpit_audit/evidence/hero.png`
- `prototypes/p11a_cockpit_audit/evidence/mag_card.png`
- `prototypes/p11a_cockpit_audit/evidence/rear_b8_reverse.png`
- `prototypes/p11a_cockpit_audit/evidence/seat.png`
- `prototypes/p11a_cockpit_audit/evidence/seat_load.png`
- `prototypes/p11a_cockpit_audit/evidence/ue5.png`
- `prototypes/p11a_cockpit_audit/inspect_details.py`
- `prototypes/p11a_cockpit_audit/inventory.py`
- `prototypes/p11a_cockpit_audit/production_review.json`
- `prototypes/p11a_cockpit_audit/protected.json`
- `prototypes/pue1_ue5_inspection/RECEIPT.json`
- `prototypes/pue1_ue5_inspection/RECEIPT.md`
- `prototypes/pue1_ue5_inspection/TRACK_A.md`
- `prototypes/pue1_ue5_inspection/baseline.json`
- `prototypes/pue1_ue5_inspection/evidence/dark0.png`
- `prototypes/pue1_ue5_inspection/evidence/day0_2560.png`
- `prototypes/pue1_ue5_inspection/evidence/day0_3440.png`
- `prototypes/pue1_ue5_inspection/evidence/day0_limit.png`
- `prototypes/pue1_ue5_inspection/evidence/night0_1920.png`
- `prototypes/pue1_ue5_inspection/evidence/night0_2560.png`
- `prototypes/pue1_ue5_inspection/evidence/night0_3440.png`
- `prototypes/pue1_ue5_inspection/evidence/quarter_neutral.png`
- `prototypes/pue1_ue5_inspection/evidence/quarter_sun.png`
- `prototypes/pue1_ue5_inspection/evidence/s0_console_fixed.png`
- `prototypes/pue1_ue5_inspection/evidence/s1_console_fixed.png`
- `prototypes/pue1_ue5_inspection/evidence/s1_normal_culled.png`
- `prototypes/pue1_ue5_inspection/evidence/s1_normal_fixed.png`
- `prototypes/pue1_ue5_inspection/evidence/side_neutral.png`
- `prototypes/pue1_ue5_inspection/evidence/static0.png`
- `prototypes/pue1_ue5_inspection/evidence/static1.png`
- `prototypes/pue1_ue5_inspection/evidence/station_A_1920.png`
- `prototypes/pue1_ue5_inspection/evidence/station_A_2560.png`
- `prototypes/pue1_ue5_inspection/evidence/station_A_3440.png`
- `prototypes/pue1_ue5_inspection/evidence/station_B_1920.png`
- `prototypes/pue1_ue5_inspection/evidence/station_B_2560.png`
- `prototypes/pue1_ue5_inspection/evidence/station_B_3440.png`
- `prototypes/pue1_ue5_inspection/evidence/station_C_1920.png`
- `prototypes/pue1_ue5_inspection/evidence/track0.png`
- `prototypes/pue1_ue5_inspection/evidence/ue5.png`
- `prototypes/pue1_ue5_inspection/production_review.json`
- `prototypes/ue5_harness/inspect_f5.py`
- `prototypes/ue5_harness/inspection_displays.py`
- `prototypes/ue5_harness/inspection_editor.py`
- `prototypes/ue5_harness/inspection_maps.py`
- `prototypes/ue5_harness/reduce_f5.py`
