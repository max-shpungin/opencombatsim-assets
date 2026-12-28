# What a finished Track B asset looks like

The test is what a player recognizes and believes from the intended camera in Unreal. A green budget, completed measurement, high triangle count or matching pair of screenshots is insufficient on its own. Preserve the specific aircraft, vehicle, person or place and its period. Make the object look built, used and maintained for its purpose.

## Establish the target

1. List the exact variants, operator, date, visible states and approved interfaces from the brief and Track A inventory. Cite the authority for each. Where the brief lists a family, confirm the exact members before claiming complete coverage. Keep a per-member checklist in the task directory. Ask Gemini to settle missing product choices. Never silently substitute an easier variant.
2. Read the assigned packs and inspect all views. For gaps, record study-only sources, figure/view identifiers, variant, supported features and remaining uncertainty in `SOURCES.md` before modeling. Use the local authorized manuals and catalog first. Request new catalog coverage via a main-branch governance change when needed. No guessed pack IDs, reference pixels, traced texture samples or imported geometry. Keep photos and comparison overlays local under ignored paths. Absence of a pack never waives reference review.
3. Identify what makes this subject recognizable. For each signature form choose a reference and a second angle that can disprove the interpretation. Mark reliable dimensions, landmarks, camera assumptions, hidden surfaces and conflicting variants. Match perspective before measuring ratios. Where possible hold one angle back to test the result. Record an uncertainty instead of treating a perspective photograph like an orthographic drawing.
4. Choose an approach that can reproduce the form. Original section lofts, hand-defined subdivision cages, direct vertex construction, mechanical generators and hybrids are all legitimate. Commit the reproducible source. If a silhouette still looks wrong after local edits, revisit the underlying mass and section flow before adding details.

## Spend effort where it shows

| Importance | Examples | Evidence |
|---|---|---|
| Signature | Nose and intake, main panel, sight, seat, stick, turret, shelter doors, regional roofline | Matched reference and neutral shape views, independent second angle, installed UE view. Individually assess each signature feature. |
| Prominent | Gear bays, instrument clusters, canopy frame, wheel kit, radars | Close assembly comparison and relevant deployed or powered states. |
| Supporting | Repeated clamps, screws, fittings, trim | Sample the shared family once, then inspect installed distribution and any visible outliers. |

Start with massing and negative space in neutral material. Check highlights at grazing angles to expose pinching, tubular approximations, abrupt shoulders and unsupported floating details. Test an isolated part in context before approving it. Reuse unchanged evidence tied to the same inputs. Correct the shared source of repeated defects. A new shader, extra rivets or favorable lighting cannot rescue incorrect geometry.

## Fidelity matrix

Use these ten checks alongside the performance limits in AGENTS. The review record uses the keys in the first column. State why a genuinely inapplicable check does not apply. Each applicable check needs an observation tied to a view, measurement or test.

| Key | What earns acceptance |
|---|---|
| dimensions | Documented datums, scale, section proportions and installation clearances agree with the selected variant within justified tolerances. |
| silhouette | Characteristic outline, negative spaces and section changes survive a matched view and an independent angle. |
| construction | Thickness, fillets, mating surfaces, transitions and curvature read as molded, pressed, sewn, cast or machined as appropriate. |
| completeness | Every required member, state, fitting and visible interior is accounted for. Differences between variants are demonstrated. |
| motion | Pivots, axes, directions, labels, stops and clearances hold at rest, intermediate and extreme positions. |
| materials | Distinct paint, metal, rubber, glass, cloth and emissive behavior under neutral, raking and operational light. |
| texture | Legible designated markings, sane texel density, controlled seams, correct handedness, stable normals and mip behavior. |
| authenticity | Period, operator, equipment fit, plausible wear and maintenance agree with references. No arbitrary grime or repeated damage stamps. |
| transitions | Inspect both sides of each LOD change in motion at relevant screen sizes, with no objectionable identity, shading or articulation jumps. |
| presentation | The installed UE candidate reads clearly from the real player positions, including movement and relevant lighting. State what was physically tested. |

## Viewing obligations by category

| Category | What to inspect in UE |
|---|---|
| Hero cockpit | Every seat at design eye, normal lean and roughly 40 cm close inspection. Check scan, readable unfamiliar settings, parallax, coamings, restricted motion, powered day/night and head clearance. |
| Hero airframe | 5 m orbit plus nose, intake, exhaust, canopy bay, gear wells, hinges, ground contact and store fit. |
| Fleet aircraft and helicopters | 3–8 m formation and orbit, glazed flight deck, seated crew and coaming depth, variant silhouette, gear, rotors or sweep in motion. |
| Ground and IADS | 3–8 m ground-level orbit, optics, suspension, tracks, launch geometry, deployed and damaged states. |
| Military structures | Approach and 5 m target view, open doors, visible interior, datum alignment and construction-specific collapse. |
| Civilian structures | Street, slope, neighborhood and low-level pass. Check roof pitch, facade rhythm, foundations, regional and era variation at scale. |
| Ordnance | 1.5–3 m weapon camera, seeker, fins, bands and pylon interface both mounted and isolated. |
| Aircrew and infantry | Seated through glazing and close by squad. Check anatomy, helmet, restraint, contacts, pose, role and equipment. |
| Foliage | Under-canopy, oblique and moving low-level views, seasonal silhouette, alpha coverage, overdraw, shadows and distant impostor. |
| Proxy | Recognizable scale and orientation for the declared test only. Never count toward finished inventory or claim representative performance silently. |

For exterior LOD assets also sample 50 m, 300 m and 2 km. Document FOV, resolution, projected size and camera pose so comparisons can be repeated. Use screen size to judge actual transitions. For families inspect a common-scale lineup plus the differences for every member.

## Review packet delivery

Save Max's review packets under `G:\My Drive\Game Stuff\OCS` in the matching aircraft and component folder, such as `F-5F Cockpit`. Link the delivered file in the handoff. For visual comparisons, use a compact side-by-side PDF named by aircraft and pass. Keep the technical checkpoint and required evidence in the task directory.

## Review packet camera controls

Every 3D review packet, including sandbox and intermediate reviews, must show the F-5F two-seat camera guide in the viewport and use the same bindings. Use the [shared packet builder](tools/asset_review/build_review_packet.py). Before handoff, check that the guide is visible and the camera responds in the 3D view.

| Keys | Camera movement |
|---|---|
| W / S | Fly forward / backward |
| A / D | Strafe left / right |
| Q / E | Turn left / right |
| C / V | Look up / down |
| Z / X | Move vertically up / down |
| Hold Shift / Alt | Faster / slower movement and turns |

## Monitor and VR acceptance

The same 3D cockpit must support monitor flight without a headset or head tracker. Check monitor and VR separately. In one uncropped normal flight frame at native display size, verify that a player can read the radar picture and scale, see the sight, scan primary flight instruments and critical warnings, and maintain a useful forward view of the horizon or runway and surrounding cockpit. Apply this to equipment fitted at each seat. A wide FOV that makes the instruments illegible fails. Needing a camera move, zoom, lean or overlay for that scan also fails. Free look and close inspection remain appropriate for secondary controls and fine print.

For the F-5E and each F-5F station, check the available equipment at 1080p and 1440p in 16:9 and a representative ultrawide view. Record resolution, FOV, eye position and actual render scale. Check daylight and night contrast, including unfamiliar readings. Confirm selectable controls remain accessible after moving the camera. Test transitions and return to the prior pose and zoom once the runtime bindings exist. Keep a proposed view preset distinct from a working player control.

For the radar, test the center and edges of the usable area with clearly labeled test marks and an unfamiliar scale setting. Record missing marks separately from unreadable ones. Use a lean or close-up only to diagnose obstruction versus resolution. Compare potential fixes in the full forward frame and retain the original geometry as the baseline. See B06.

## F-5E/F sight and radar

Treat the optical gunsight and radar scope as equally important signature features. Review each independently in UE at the seated eye, during a lean and under day and night lighting. Compare a sequence of changing states with the source-backed display table requested in [B05](DECISIONS.md). Judge readability, optical alignment, symbol shape and transitions. Distinguish static artwork, scripted demonstrations and live simulation output in the verdict.

## Independent review and decision

For aircraft and rotorcraft, follow the [exterior construction review](EXTERIOR_PLAYBOOK.md#exterior-construction-review) before every owner handoff. Verify the entire aircraft, including inherited hardware. Inspect the unpainted silhouette, thickness, attachment and visible depth of each assembly before committing to surface work. Keep planned secondary details explicit at clay review. Block visible stand-ins at construction review.

Freeze the exported candidate. Give a fresh reviewer the target configuration, references and a small named set of candidate images without the author's rationale or previous verdict. Ask which shapes or features give away the approximation, where, how confident they are and which view could disprove it. Then reveal prior findings, reconcile them and retest changed areas. For hero integration independently review the exact import, motion, bindings and evidence. A benchmark reviewer checks controls, methods, data and interpretation.

Use **accepted**, **rejected**, **unresolved**, **deferred** or **unverified** per finding. A verified measurement can document a failure. Reject visibly incorrect signature shapes and functional errors. Unknowns that affect acceptance remain open. Defer only nonessential limitations outside the promised scope, with impact, owner and next action. Carry earlier limitations explicitly until superseded by evidence. A receipt is for the claimed scope only. Physical VR and training readiness require their own evidence.

P-11 is the precedent. Its conditional readiness, night radio retest and open limitations live in [P11_READINESS.md](prototypes/p11_f5f_rear_station_assembled_2seat/P11_READINESS.md). The [owner follow-up](prototypes/p11_f5f_rear_station_assembled_2seat/P11_REFINEMENT.md#otto-b-8-grip-remodel) supersedes the old visual verdict. Preserve approved installation geometry. Historical browser work and historical pass counts are not templates for new tasks.
