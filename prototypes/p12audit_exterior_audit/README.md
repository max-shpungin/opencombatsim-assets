# P-12-audit · F-5 exterior

[5 m port view](evidence/ue5.png) · [Plan](evidence/plan.png) · [Front](evidence/front.png) · [Tandem fit study](evidence/tandem.png) · [Track A decisions](TRACK_A.md)

**Keep the E profile and gear stance. Build the next assembly from source.** The unmodified kits put a closed skin over the wells and two separate closures in front of each engine core. The lower image sequence shows exactly what disappears at each step. These are editor visibility tests on the same aircraft.

| Installed at 5 m | Hide temporary nozzles | Also hide the hull |
|---|---|---|
| [![Sleeves obscure petals](evidence/exhaust.png)](evidence/exhaust.png) | [![Petals visible but discs remain](evidence/uncapped.png)](evidence/uncapped.png) | [![Liners and flameholders exposed](evidence/cores.png)](evidence/cores.png) |
| Blank sleeves | Black shroud faces | Existing J85 hardware |

Rear probes hit the sleeve at 14.361 m and the hull at 14.282 m aft of the pitot. The engine centers first show geometry at 13.849 m along those probes. P-12c should set `nozzle_blanks=False` before installing the engines. Recheck the same camera with **all** installed surfaces visible.

## What to carry forward

| Priority | Evidence and next action |
|---|---|
| 1 · Occupied silhouette | The [E bay](evidence/ue5.png) is genuinely recessed. Fit a seat, coaming, shelf and rim in place of the temporary liner before tuning the glass. In the [F study](evidence/tandem.png) the E skin crosses the cockpit. The rear acrylic reaches 439 mm beyond a simple stretch of the E bay. Preserve the eyes and fit a separate rear opening and deck in P-13. |
| 2 · Ground and rear views | [Nose](evidence/nosegear.png) and [main](evidence/main.png) contact agree with the 3.810 m tread and 5.156 m wheelbase. Preserve the hubs and scissors. P-12b tested a purpose-cut hull. Use its well cuts and ventral aerial offset, then recheck the long nose doors and angular main cuffs. The [isolated underside](evidence/wells.png) shows hardware behind the skin. |
| 3 · Inlets and nose | Preserve the [ramp](evidence/nose.png), [gun recesses](evidence/guns.png) and [duct depth](evidence/inlet.png). Compare the [lip sweep and wing root](evidence/lip.png) from below. Half-width is 41 mm over the nominal station at 6.10 m but back on target by 6.40 m. The splitter bleed pattern needs a geometric recess. |
| 4 · Moving surfaces | Compare [rest](evidence/wing.png) with [deflection](evidence/deflected.png). Keep the 4 mm flap-to-aileron split. Recheck the hinge ends. The [brakes](evidence/brakes.png) have 32 real holes each and visible pinching. Check the web normals. Preserve the [low tail](evidence/tail.png) while correcting the pitch binding. |
| 5 · Stations and finish | [Gear up](evidence/racks.png) exposes seven bare mounts. Check lug frames and loaded clearance before using them. The 64 independent nozzle leaves exceed the entire 55-primitive LOD0 allowance. Preserve their motion through optimization. |

**An integration issue affects the first assembly step.** The current consumer maps a −17° pitch command to +5° on the P-12a tail parent. Both pinned P-06 leaves return −17°. Keep the existing pins. [Track A questions](TRACK_A.md) cover motion, endpoint tests and actuator state.

## Evidence and reproduction

[Component decisions and priorities](exterior_audit.json) · [Section samples and 21-name map](measurements.json) · [Camera and import record](captures.json) · [CPU replay](motion.json) · [Independent reviews](production_review.json)

The UE 5.9 editor imported the two unchanged E kits at a common origin. The tandem diagnostic locates P-11 against that aft tooling with only E glass and liner hidden. It establishes a space requirement. The 1986 F-5F exterior, loaded stores, swept clearance, LOD transitions, live controls, packaged runtime and headset fit remain for later tests. This receipt covers the audit only.

From the repository root on the task branch with P-UE1 merged, use Python with NumPy and the sibling Track A checkout at the recorded revision. The first command writes a new ignored capture folder. The checks compare retained evidence and replay data.

```powershell
python -B prototypes/p12audit_exterior_audit/inspect_exterior.py
python -B prototypes/p12audit_exterior_audit/measure.py --check
node prototypes/p12audit_exterior_audit/probe_motion.mjs --check
```
