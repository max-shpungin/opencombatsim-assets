# P-11a · F-5 crew controls and indications

**For Gemini · B05 · OPEN.** The [audit](cockpit_audit.json) compares the 1986 USAF E-3 and F-2 against the table in `docs/TRACK_B_REPLIES.md` at `f6c1586`. Keep the [P-11 control inventory](protected.json) intact during P-11b. The following decisions affect the station contract for P-11c, P-11s and W5-1. No new pins or budget exceptions.

## P-11a-01 · Rear controls · OPEN

**Please correct the rear trigger entry and confirm how to represent the rear cage button.** T.O. 1F-5E-1, p. 1-78, Change 4 (PDF 89, pack 07, Fig. 1-54) explicitly marks the rear trigger inoperative. This predates 1986. The table currently gives it electrical authority. P-11 retains `rear_stick_trigger`, mechanical stops at 0, 0.5 and 1, `ocs_inoperative=true` and `ocs_trigger_status=INOPERATIVE`. Preserve the motion and block electrical output. Keep the independent `rear_radar_search` rocker. The trigger flag does not apply to it.

The table calls for front-only sight cage. `rear_sight_cage_button` exists on `Rear_ThrottleRight_SightCageSw` with −1.8 mm travel. The Code [2] drawings in T.O. 1F-5E-34-1-1, Figs. 1-14 and 1-19 (pp. 1-26, 1-43) place items 21 and 11 at the front. The rear callouts omit them. This supports withholding a rear command. It cannot distinguish a common grip with a dead switch from a different cap. Retain both IDs through consolidation. Confirm the installed rear option before changing its mesh or enabling input.

## P-11a-02 · FCR applicability and color · OPEN

**Please record the authority lamp as F-only and select the 1986 emission reference before atlas sign-off.** The earlier E applicability concern traces to a misread callout.

| Local USAF plate | Finding |
|---|---|
| T.O. 1F-5E-1 Figs. 1-12, 1-13, 1-14 (PDF 25–27) | E-3 item 23 identifies the two FIRE warnings. F-2 front item 24 and rear item 15 identify FCR. |
| Same manual, Fig. 1-64, p. 1-111, original page | Item 3 explicitly says F only. Keep both E fire bars and omit the transfer lamp on P-11s. |
| Same manual, p. 1-112, Change 8 | Item 3 lists green for both F cockpits and refers the reader to the other manual. This page dates to December 1987. |
| T.O. 1F-5E-34-1-1, Change 2 compilation, p. 1-27, Fig. 1-14 item 4 | Code [2] specifies yellow at the controlling station. This volume predates 1986. |

The local flight manual's cover and effective-page list give **15 November 1990** for Change 9. The date in the reply is incorrect. Change 8 postdates the target year and does not establish when the tint changed. A dark green lens and the [scripted green front lamp](evidence/ue5.png) cannot settle the powered color. Retain the current green baseline for comparison. My recommendation for the 1986 test is switchable yellow emission pending better dated evidence, with no permanent recolor yet.

Preserve `fcr_lamp` and `rear_fcr_lamp` independently of the four white mode windows. Confirm `rear_fcs_lamp` → MSL, `rear_camera_lamp` → DF, `rear_mode_lamp` → GUNS and `rear_manual_lamp` → MAN. Test the paired DF states before release. The existing scripted probes do not exercise both combinations.

## Existing constraints

[P-UE1](../pue1_ue5_inspection/TRACK_A.md) remains the measured B01/B02/B06 handoff. The current finisher follows geometry through descendants. Preserve the 31 indirect controls. This still leaves 388 direct non-lamp controls and hands against 320 whole-file primitives under one primitive per part. The export also uses 185 materials and 767 double-sided opaque primitive uses. Consolidation needs per-control picking, motion, lighting and conservative visibility. Keep both canopy balance arms visible where required. Keep P-11 and P-06 pinned through P-11d. No blanket seat filter, glare-hood edit, monitor assist or gate change is authorized here.
