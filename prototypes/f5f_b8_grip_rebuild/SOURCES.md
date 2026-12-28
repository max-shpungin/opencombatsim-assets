# B-8 study and F-5F tandem cockpit | 1986 USAF F-2

One right-hand upper mould for the pilot and instructor. Neutral position. Local origin centred on the upper face of the ferrule. Blender right, forward, up in mm become glTF right, up, aft in metres. The standalone master and the single inventory member, F-5F tandem cockpit, share this interface.

## Form and finish

Reviewed all six local originals under `prototypes/p11_f5f_rear_station_assembled_2seat/_renders/owner_refs/abaec65/otto-b8`. Study only. Neither photographs nor sampled pixels enter the generator.

| Study | Used for | Cross-check |
| --- | --- | --- |
| 01 control side | Shell crown, trigger slot and pin, red plunger sleeve, relief along insert | 03 for blade thickness, 05 for spine |
| 02 worn grip | Release lands beside trim, gloss on handled edges | 01 and 05 govern maintained condition |
| 03 trigger profile | Flared lower blade, bottom return, three finger stations | 04 right checks width and curvature |
| 04 OTTO pair | Hand bow, low horizontal nosewheel housing, asymmetric shelf under little finger | 01, 05 and 06 |
| 05 thumb side | Left shoulder undercut, tapered switch tower and checked insert | 02 and 04 left |
| 06 palm side | Opposite insert, short shelf, right-hand crown break | Independent comparison against 04 right |
| 11-00751 Diagram.pdf, single exploded plate | Cross pin, nesting of T4-0204 and U2-016, switch options, cross bolt | No scale from exploded spacing |

Scale from `tools/blender/ocs_mil_std/specs/lamps_knobs_grips.toml` MS25451 envelope, 171.5 mm overall above the collar, nominal 44 by 36 mm palm and 11° forward rake. The tangent varies along the spine. The 30.2 mm adapter and ferrule origin (0, −30, 113) mm in the stick frame are protected. Photo perspective, unseen blend radii and lower cross-bolt depth are estimates. Omit bench couplings, seller markings, severe wear and generic optional switch configurations.

## Owner refinement

Max's pilot-view sketch exaggerates the lateral projection, especially on the release side. OTTO 04 through 06 show the brow rolling over the trigger and narrowing below the switch faces. The [approved studies](owner_approval.json) supply the amount of flare. The 64.7 mm head span and the local crown blend are visual estimates. No factory cross-section establishes those dimensions. Keep the release, trim and trigger seats and the 171.5 mm overall height fixed.

## Aircraft equipment

Read the spec, control inventory and all 23 numbered and 35 owner views in `f5e_f2_full_cockpit_2seat`. T.O. 1F-5E-1, Fig 1-54 and control stick text (07) govern the two stations. 01/02 and 09/10 establish context. Owner 24, 25 and 28 show a low black ribbed dogfight / resume search rocker in place of the generic middle red button. Retain red release, lower red steering plunger and red two-stage blade. Owner 26 and 29 place the approved stock and boot. Exclude retrofit radios.

P-11c at bf38410 supplies the binding contract and interface only. The approved stick pitch, roll, cutoff and its clevis below the grip stay on the stock. The six upper functions are trim pitch and roll, release, trigger, radar search and nosewheel steering. Per B05 in Track A replies and DECISIONS.md the rear trigger retains both mechanical stages but is electrically inoperative. Rear search stays live. Cockpit checks and the B06 hood policy apply after owner approval. Carry P-11 readiness, audit 4.136 / 6.21 and the owner override in P11_REFINEMENT.md. Keep 4.108 and 6.19–20 open for occupied and receiver checks.

## Installed assembly

After [approval](owner_approval.json), the [P-11c export](../f5f_cockpit_polish/f5f_2seat.glb) supplies the surrounding assembly and all hardware below the joint. Its [source record](../f5f_cockpit_polish/SOURCES.md) covers the retained cockpit, including the compass switch direction from owner 13. The new mould, switch geometry, inserts and surface maps come entirely from [master.py](master.py). [generate.py](generate.py) installs them at both stations. [Measurements](measurements.json) identify the input and output files and each embedded PNG by digest.
