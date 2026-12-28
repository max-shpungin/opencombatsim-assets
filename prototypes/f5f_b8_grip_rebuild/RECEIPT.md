# Prototype Completion Receipt — f5f-b8-grip-rebuild: F-5F OTTO B-8 grip rebuild with Max's approval before installation

- **Status**: `completed`
- **Delivery stage**: `candidate`
- **Branch**: `proto/f5f-b8-grip-rebuild` (base `main` @ `a67893d5e01eaca8a3a3e635a4703c25416fd260`)
- **Completed (UTC)**: `2026-12-28T20:18:45+00:00`
- **Asset Class**: `cockpit`
- **Validator (`check-asset`)**: `PASSED`
- **Review Packet**: `prototypes/f5f_b8_grip_rebuild/review_packet.html` (20460.6 KB)

## Plain-English Summary
Applied Max's approved crown and asymmetric flare to the standalone master and both F-5F stations. UE 5.9 editor checks verified the original mounts, all 456 control bindings, 59 needles, displays and lamps.

## Owner Notes & Findings
The grip head is 64.7 mm wide. Steering still needs a left lean. Possible thigh contact affects the same 18 of 36 assumed postures as before, with up to 26.29 mm nominal overlap. Right thigh overlap rose from 5.081 to 8.559 mm in the long/148 case. Minimum modeled shin clearance is 13.227 mm. Occupied fit, live avionics, packaging and tracked VR remain open.

## Files Recorded on Branch
- `prototypes/f5f_b8_grip_rebuild/.gitattributes`
- `prototypes/f5f_b8_grip_rebuild/PUBLICATION.md`
- `prototypes/f5f_b8_grip_rebuild/RECEIPT.json`
- `prototypes/f5f_b8_grip_rebuild/RECEIPT.md`
- `prototypes/f5f_b8_grip_rebuild/REVIEW.md`
- `prototypes/f5f_b8_grip_rebuild/SOURCES.md`
- `prototypes/f5f_b8_grip_rebuild/asset_manifest.toml`
- `prototypes/f5f_b8_grip_rebuild/audit_install.py`
- `prototypes/f5f_b8_grip_rebuild/b8_grip.glb`
- `prototypes/f5f_b8_grip_rebuild/check_grip.py`
- `prototypes/f5f_b8_grip_rebuild/evidence/A_3440.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/B_1920.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/DG_1.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/DM_1.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/MAN_0.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/cleared_1.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/compass_lit.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/compass_off.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/day_1920.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/day_2560.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/fault_1.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/fitted_day_1920.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/grip0_profile.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/grip0_thumb.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/grip1_pair.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/grip1_palm.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/hand0.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/hand1.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/night_1920.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/pilot.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/radio0_seat.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/radio1_seat.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/shape3.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/shoulder.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/steer0.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/steer1.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/sweep0_0.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/sweep1_2.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/thumb.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/track_0.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/track_lean0.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/track_lean1.png`
- `prototypes/f5f_b8_grip_rebuild/evidence/ue5.png`
- `prototypes/f5f_b8_grip_rebuild/f5f_2seat.glb`
- `prototypes/f5f_b8_grip_rebuild/fit.json`
- `prototypes/f5f_b8_grip_rebuild/generate.py`
- `prototypes/f5f_b8_grip_rebuild/inspect_candidate.py`
- `prototypes/f5f_b8_grip_rebuild/inspect_grip.py`
- `prototypes/f5f_b8_grip_rebuild/isolated_checks.json`
- `prototypes/f5f_b8_grip_rebuild/leg_fit.json`
- `prototypes/f5f_b8_grip_rebuild/master.py`
- `prototypes/f5f_b8_grip_rebuild/measurements.json`
- `prototypes/f5f_b8_grip_rebuild/owner_approval.json`
- `prototypes/f5f_b8_grip_rebuild/picking.json`
- `prototypes/f5f_b8_grip_rebuild/picks.py`
- `prototypes/f5f_b8_grip_rebuild/production_review.json`
- `prototypes/f5f_b8_grip_rebuild/proofs.py`
- `prototypes/f5f_b8_grip_rebuild/rebuild/f5f_cockpit_polish/generate.py`
- `prototypes/f5f_b8_grip_rebuild/rebuild/f5f_cockpit_polish/mould.py`
- `prototypes/f5f_b8_grip_rebuild/rebuild/f5f_cockpit_polish/verify.py`
- `prototypes/f5f_b8_grip_rebuild/rebuild/p11a_cockpit_audit/protected.json`
- `prototypes/f5f_b8_grip_rebuild/rebuild/p11b_f5f_cockpit_vr_coalesce/generate.py`
- `prototypes/f5f_b8_grip_rebuild/rebuild/p11b_f5f_cockpit_vr_coalesce/pack.py`
- `prototypes/f5f_b8_grip_rebuild/rebuild/p11b_f5f_cockpit_vr_coalesce/winding.py`
- `prototypes/f5f_b8_grip_rebuild/review_packet.html`
- `prototypes/f5f_b8_grip_rebuild/verify.py`
