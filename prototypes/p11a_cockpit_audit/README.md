# P-11a · Cockpit audit

[Full pilot view](evidence/ue5.png) · [Instructor view](../pue1_ue5_inspection/evidence/station_A_1920.png) · [Tandem installation](evidence/hero.png) · [Grip](evidence/b8_hand.png) · [Compass](evidence/mag_card.png) · [Engine bank](evidence/engines.png)

**Keep the installation. Replace the handle and buttons on both sticks, and correct the pilot compass-light lever.** The most important visibility issue is still the pilot’s upper radar line. The existing hood hides 11.67 mm of the 82 mm center column, about 19 pixels at 1080p. P-UE1 found no passing pilot preset. Keep the original hood and eye. A separate reversible monitor aid study would need Max’s approval. The instructor framing works provisionally at 85 mm up with an empty front seat.

## What the next cockpit slices need

| Slice | Evidence and action |
|---|---|
| P-11b | [Frozen inventory](protected.json) lists all 456 control IDs, 59 needles and 703 nodes with local pivots and driver metadata. Preserve the 31 controls with geometry on descendants. Keep the [port and starboard linkages](../pue1_ue5_inspection/evidence/s1_normal_fixed.png) that [seat filtering removes](../pue1_ue5_inspection/evidence/s1_normal_culled.png). Resolve the whole-file budget, one-sided opaque faces and texture path. Isolate each radar face without changing the warning receiver. |
| P-11c | Compare the [shoulder and rocker](evidence/b8_port.png) and [trigger](evidence/rear_b8_reverse.png) against the owner study. Keep the base, boot, shaft, receiver, pivot and position. Fix the direction of `compass_light_sw` alone. Verify LIGHT above OFF at the two commanded stops. Preserve the approved gauge cases and restored night radio ink. Retest unfamiliar digits and the continuous scan. |
| P-11s | Reuse corrected shared parts with the E-3 panel, single clamshell, aft shelf and sealed rear wall. All 208 early IDs survive within the 267 front IDs. Do not transplant tandem linkage or crew-transfer functions. Use Fig. 1-29 for the E-3 pedestal. Check the installed E independently. |

[The audit](cockpit_audit.json) records each component, all 40 deferred findings, blocked headset check 6.06, owner overrides and ranked work. [The Track A note](TRACK_A.md) documents the rear trigger, sight-cage button and conflicting FCR lamp sources. B01, B02, B05 and B06 remain open. P-11d owns acceptance and Gemini owns adoption.

## Evidence boundary

The eleven new detail frames use one stock UE 5.9 editor import. The uncropped pilot frame and linked baseline views come from the identical P-UE1 aircraft. Scripted display marks establish visibility only. No packaged, live aircraft or physical headset session ran here. The single-seater was audited from its five source modules. No geometry changed.

Run these checks from the repository root. The second command prints a new ignored folder with the import report, poses and frames.

```powershell
python -B prototypes/p11a_cockpit_audit/inventory.py --check
python -B prototypes/p11a_cockpit_audit/inspect_details.py
```

[Baseline reproduction](../pue1_ue5_inspection/TRACK_A.md) · [Independent assessment](production_review.json) · [Original register](../p11_f5f_rear_station_assembled_2seat/P11_REFINEMENT.md)
