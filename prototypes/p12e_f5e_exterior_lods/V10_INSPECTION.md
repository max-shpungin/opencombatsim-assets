# Aircraft 49 · Max’s inspection of v10

[Session handoff](CHECKPOINT.md) · [Review and approval steps](LOD0_REVIEW.md)

**Review only.** Max supplied these images after receiving the verified v10 GLBs on 23 December 2026. Earlier v8 screenshots and the rejected reduction have no role in this list. Measurements use the original parked GLB `00cfd15685` and exterior animation `0f614c1145`. The linked UE 5.9 editor frames are existing baseline captures. No correction has been made or validated. Preserve v10. Work on a new LOD0 only when production resumes.

## Corrections for the working copy

### Fixed panel seam quality

[Max’s closed deflector close-up](_renders/v10-director-feedback/30-deflector-seam-quality.png) · [Port UE, open](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/gun_L.png) · [Starboard UE, open](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/gun_R.png) · [Moving edge](../p12d_exterior_refinement/deflectors/gun_deck.py) · [Fixed surround](../../tools/blender/f5e_exterior/paint.py)

**Max’s concern across the aircraft is that the fixed seams look “drawn on with a pencil.”** The skin should look assembled from closely fitted metal sheets. As a reflection crosses a joint, look for a fine highlight on one edge, a narrow shadow in the join and a change in which edge catches the light as the viewing angle changes. A perfectly aligned line can still look drawn on. Making it darker or sharper alone will leave that problem intact.

**Keep the v10 deflector seam as the standard for crispness.** Preserve its depth, contrast, hinge and travel. Let fixed sheet joints look shallower and tighter. For a quick diagnostic on the working copy, temporarily use a uniform paint color while retaining normals, roughness and geometry. Check whether the edge still catches light. Judge the final result with the complete finish restored.

The deflector has a formed lip, a stepped seat and a real shadowed recess. The fixed surround has a nominal one-texel groove with normal and material detail. On both sides of the exported 4K skin, one texel across the forward line at column 962 spans about 1.82 mm. Across the top line at row 184 it spans about 0.94–1.09 mm. The forward dark stroke is split across two columns while the top stroke concentrates in one row. This uneven softness exists in the maps. The 1.5 m UE views show the fixed surround with the doors open. A matched closed view remains to be checked.

- Use this surround as the first LOD0 test. Try a shallow beveled groove along the fixed plate’s outer perimeter. Leave the moving aperture and its seat untouched. Keep the existing material and avoid a through-gap. Remove any duplicate painted line under the modeled edge.
- For the wider aircraft, allocate more texture samples across critical joints within the existing atlas budget. Test a reusable strip with a narrow recess, gently rounded edges, opposing normals and subtle roughness variation. Keep width consistent on the curved surface and resolve the fasteners cleanly. Avoid darkening or sharpening every line.
- Compare v10 and the proposed finish in UE 5.9 on both sides, closed first, then through travel. At 1.5 m sweep a grazing light across the edges. At 5 m check that seams soften naturally without sparkling, thickening or vanishing abruptly in motion. Repeat with the final compressed maps and record the import path and cost before extending the treatment.

### Visible service wear

[UE soft daylight](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/sky_tarmac_5.png) · [Raking light](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/rake_tarmac_5.png) · [Wing roots](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/wing_step_3.png) · [Flaps](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/flaps_step_3.png) · [Canopy sill and markings](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/ramp_glance.png) · [Finish review M1](../p12d_exterior_refinement/v10-director-review/FINDINGS.md) · [Existing wear](../p12d_exterior_refinement/v10/skin10.py)

**Aircraft 49 should look regularly flown and well maintained.** Max finds v10 too factory fresh. The current maps already vary paint and roughness locally, yet broad wing areas still look very even in UE. Author the lasting signs of use in the LOD0 skin and decals before Max’s review. Keep them visible in the inspection GLB and the shipping 4K skin and 2K decal set. Use UE 5.9 to judge the finish. Changing conditions such as rain or fresh dirt belong to runtime effects outside this polish.

- Break up broad reflections with subtle differences in paint sheen and a few slightly fresher service covers. Replace the wing-root ovals with irregular, directional scuffing along plausible foot traffic. Add small touches of rubbed paint at the canopy sill, latch edges and often-opened covers. Leave quieter areas between them.
- At flap and aileron hinges, show a little dark lubricant in recesses, a polished contact arc and occasional short traces aft of hardware. Follow each part through travel. Both sides share flap textures in v10. Keep distinct stains off mirrored regions unless the existing atlas can separate them.
- Let the larger insignia and numbers share the skin’s mild fading and contact wear where appropriate. Preserve the shape and contrast of 49, the serial, national insignia and rescue markings. Keep small lettering legible. Avoid a common grunge overlay, chipped outlines around every marking or dark washes along every seam.

At 5 m in diffuse light, the finish should read as used while the livery remains the first thing the eye finds. At 1.5 m under moving light, each prominent mark should have a plausible cause. Compare both wings, the nose and the aft body with v10 at matched exposure. Check retracted and deployed flaps for sliding or duplicated wear.

### Intake shoulder and skin

[Return viewed from ahead](_renders/v10-director-feedback/02-intake-return.png) · [Upper seams](_renders/v10-director-feedback/03-shoulder.png) · [Lower run above the wing](_renders/v10-director-feedback/04-fairing-lines.png) · [Port UE](_renders/ue546250561/detail/arch_L_1.5_sky.png) · [Starboard UE](_renders/ue546250561/detail/arch_R_1.5_rake.png) · [Wider view](_renders/ue546250561/detail/arch_L_5_sky.png)

- Keep the bleed slot. The upper duct and splitter are separate surfaces. At the two transverse lines, about 6.47 and 6.87 m aft of the probe, their top edges differ in height by about 25 and 40 mm. Inspect the angular shoulders and exposed ledge in the frontal view. Fair any visible steps without closing the slot or changing the mouth.
- On each swept fuselage return, the narrow strip samples the nominal station while adjacent skin follows the displaced geometry. Maximum measured difference is 142.8 texels on the 4K sheet. It is a texture coordinate error on that strip. The offset seen across the open slot also varies with camera position.
- At the 7.20 m texture boundary, the aft line at (18, 2047) maps to (3742, 697) on the intake. The nearby forward run uses row 758. The upper run near row 399 also misses the continuation at row 304. Resolve matching cuts across the actual surfaces and end independent cuts on a convincing edge. Check fasteners, paint, relief and roughness together on both sides at 1.5 and 5 m with oblique and raking light. [Source layout](../p12d_exterior_refinement/v10/skin10.py) · [Inlet construction](../p12d_exterior_refinement/v10/trunks10.py)

### Flap clearances

[Port wing silhouette](_renders/v10-director-feedback/05-flap-ends.png) · [Root](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/root_plan_L.png) · [Tip at rest](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/tip_rest_L.png) · [Tip in motion](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/tip_work_L.png)

The inboard leading-edge flap skin starts 20 mm outboard of the fixed cuff on both sides. At the tip, the exposed spacing to the rail changes from 80 mm at station 9.55 m to 13 mm beside the adapter at 9.616 m. Aft of the adapter the aileron leaves 69 mm to the rail at 10.20 m. These are transverse sections of the parked mesh. Retain narrow working joints and cover visible daylight with properly fitted returns where needed. Preserve the neutral silhouette, axes, full travel, clearances and tip stations. Check both sides against bright and dark backgrounds.

### Wing root wear

[Forward view](_renders/v10-director-feedback/06-root-forward.png) · [Aft view](_renders/v10-director-feedback/07-root-aft.png) · [UE over the wing](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/wing_step_3.png)

Four overlapping oval wear marks under the port lettering darken the paint and reduce roughness from about 124 to 85–86 on a 255 scale. The sampled normals stay flat. Remove the fingerprint pattern from both color and material response. Check the two weaker starboard marks and equivalent wear elsewhere. Restore [wear from use](#visible-service-wear) in the working copy and check it under a moving highlight.

### Nose

[Number and service plates](_renders/v10-director-feedback/08-nose-number.png) · [Starboard ring](_renders/v10-director-feedback/09-nose-oval.png) · [Gun access and panel fit](_renders/v10-director-feedback/10-nose-gun.png) · [Port UE](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/gun_L.png) · [Starboard UE](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/gun_R.png)

The circular servicing mark centered at (1001, 793) spans approximately 126 × 56 mm on the real mesh. A nearby paired-cover fastener spans 15.5 × 6.7 mm. These measurements map the authored perimeter through exported UV triangles before view projection. Correct the local distortion, then register the panel boundaries and fittings on both sides around 49, the rescue markings, gun troughs and gear opening. Keep the identity, approved stencils and barrel geometry.

### Aft skin above the stabilator

[Diagonal and access panel](_renders/v10-director-feedback/12-aft-diagonal.png) · [UE profile](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/serial_L.png) · [Underside](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/hot_L.png) · [v10 panel notes, P02](../p12d_exterior_refinement/v10/PANELS.md)

Preserve the supported diagonal division. Its path is straight in texture space and changes slope over the curved shell. Inspect the turn, fastener spacing and branching seam in profile and oblique light. The bearing access panel’s forward edge falls at 13.0098 m, effectively coincident with the 13.010 m pivot station. Give the pivot a deliberate surround and clear panel boundary. Verify both sides through full stabilator travel. A hidden portion behind the moving tailplane alone does not establish clipping.

### Upper intake slot and lower returns

[Upper slot up close](_renders/v10-director-feedback/22-slot-close.png) · [Slot in context](_renders/v10-director-feedback/23-slot-context.png) · [Stretched underside](_renders/v10-director-feedback/16-inlet-belly.png) · [Both inlets](_renders/v10-director-feedback/17-inlet-both.png) · [Landing-light surround](_renders/v10-director-feedback/18-landing-seams.png) · [Port underside](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/bottom_L.png) · [Starboard underside](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/bottom_R.png)

- From above and ahead, a pointed dark sliver and stepped ledge appear near the back of the slot. Both ducts and both splitters have closed individual meshes when identical positions are joined. The exposed gap tapers sharply as the surfaces converge. On the port side at station 7.16 m, the duct crest stands about 47 mm above the splitter and only 17 mm outboard of the fuselage at that height. Inspect the termination as an assembly. Keep the open forward passage and make the aft return smooth, seated and free of an exposed pointed edge. Match Max's sightline on both sides.
- The splitter underside uses a side projection based on depth along the aircraft and height. On both sides an 82 mm transverse interval receives only 0.67 texel vertically on the 4K sheet. It crosses the line at row 1059. Unwrap the underside according to surface distance. Keep color, roughness and relief registered. Check the fastener aspect and the triangular ends from below.
- The aft underside line beside the light starts at the 7.20 m chart boundary. Its row 2370 maps to row 1020 on the inlet. The forward line is at 1059 and stops at column 3559. Check this jump, the hooked transverse ends and the relationship of all cuts to the lamp recess. Avoid bridging the physical slot or drawing over the lens surround. Verify the lamp in motion.

### Seams aft of the nose wheel

[Mirrored stops under the nose](_renders/v10-director-feedback/15-nose-belly.png) · [Source mask](../p12d_exterior_refinement/closure/metal.py)

The shared line at column 2342 ends at the mask boundary after row 1169 on both embedded sheets. This places the ends about 248 mm either side of the centerline at station 4.70 m. The skin continues. Resolve them at a credible joint or remove the unsupported ends. Check the adjacent rivet-only row independently.

### Metal between the nozzles

[From above](_renders/v10-director-feedback/13-nozzle-split-high.png) · [Aft view](_renders/v10-director-feedback/14-nozzle-split-aft.png) · [UE aft](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/tailhead.png) · [Closed lid](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/case_0.png) · [Open lid](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/case_2.png)

The [shroud](../../tools/blender/f5e_exterior/fuselage_empennage.py) rolls each side into a circular socket. The center vertices coincide and the two sides repeat the same texture coordinates. A pointed ridge, mirrored lines and steep reflection changes concentrate below the chute. Review the actual surface curvature and normals separately from mapped relief and heat tint. Fair the bridge and fit the two collar returns without altering exhaust spacing, petal travel or chute operation. Inspect from directly behind, high and low, with a moving reflection and the lid closed and open.

### Canopy heel and painted seam

[Rear frame](_renders/v10-director-feedback/19-canopy-aft.png) · [Rear lower corner](_renders/v10-director-feedback/20-canopy-sill.png) · [Doubled diagonal](_renders/v10-director-feedback/21-canopy-double.png) · [UE aft seal](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/at_seal_right.png) · [Port rail](_renders/ue546250561/detail/joint_sill_L.png) · [Starboard rail](_renders/ue546250561/detail/joint_sill_R.png)

- The rail ends in an abrupt corner and the dark seal changes width where it turns up the rear hoop. Seat the moving rail, pad and fixed sill with a continuous gasket and a deliberate metal edge. Remove the small pointed return, uneven step and stray line ends. Check closing, first lift, open and reset without losing articulation.
- Two drawing passes create the duplicate diagonal. The [original sill](../../tools/blender/f5e_exterior/paint.py) turns from (3026, 431) to (3110, 404). The [v10 course](../p12d_exterior_refinement/v10/skin10.py) runs from (3035, 436) to (3154, 399). Both strokes appear about eight texels apart in the embedded image. Continue one coherent lap with an aligned fastener row and reconcile the intersecting vertical near the catch. Preserve the distinct physical gasket above it.

### Closed front canopy joint

[Sightline between the frames](_renders/v10-director-feedback/24-bow-gap.png) · [UE port](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/joint_L.png) · [UE starboard](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/joint_R.png) · [Forward bow](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/front_pad_R.png)

In the parked export the fixed bow ends at 5.120 m and the moving metal starts at 5.125 m. Sideways checks at seven heights from 2.060 to 2.376 m found glass alone across that 5 mm strip. At 5.121 m the rays hit transparent canopy glass on both sides. A geometry check alone would miss this defect. Fit the seal to block the unintended view when shut. Retain the clear glazing and check the whole bow from both sides over bright and dark backgrounds. Verify unseating, 38° opening and full return without overlap or a strip of daylight.

### Fin cap and rudder head

[Fin seams](_renders/v10-director-feedback/25-fin-seams.png) · [UE cap port](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/cap_L.png) · [UE cap starboard](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/cap_R.png) · [Upper fin](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/fin_L_noon.png)

Preserve the lighter cap and its joint. The short trailing rows are fasteners only. Check the upright cuts at the swept edges, the interrupted rows beside the lights, and the apparent double line above the rudder. The lower horizontal at row 3439 crosses the footprint of the round fitting centered near (1568, 3433). Its radius covers about 18 texture rows. Clear surplus lines and fasteners under that fitting and seat the short return cleanly against the fixed frame. Check both faces and full rudder travel. Keep the real hinge clearance.

### Painted skin to engine jacket

[Underside at the paint boundary](_renders/v10-director-feedback/26-engine-jacket.png) · [UE low angle](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/hot_L.png) · [UE opposite side](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/hot_R.png) · [Metal finish](../p12d_exterior_refinement/closure/metal.py) · [Boundary](../p12d_exterior_refinement/whole_aircraft/scheme.py)

The shell spans the color change. The painted panel, exposed metal boundary and flared reinforcement are drawn separately. The flared end starts at column 3570 and the metal response starts at about 3572 there. The dark jacket joints at columns 3692 and 3874 remain visible across the long reinforcement between its fastener rows. That combination makes the fitting look printed through the underlying panels. In the LOD0 working copy, register the paint break and the seating edge. Give the reinforcement one coherent perimeter and suppress underlying cuts, highlights and fasteners where covered. Check both sides in profile and from underneath with moving reflections. Preserve the heat tint and brushed metal.

## Where to recover triangles

### Compressor faces behind the intakes

[Face detail](_renders/v10-director-feedback/31-compressor-face.png) · [Through the inlet](_renders/v10-director-feedback/32-compressor-inlet.png) · [Whole aircraft](_renders/v10-director-feedback/33-compressor-overall.png) · [UE straight ahead](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/inlet_L_3_hangar_0.png) · [6° outboard](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/inlet_L_3_hangar_3.png) · [21° outboard](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/inlet_L_3_hangar_7.png) · [Starboard close-up](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/rotor_R.png) · [UE motion](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/Films/06-Compressor-1x.mp4) · [Construction](../p12d_exterior_refinement/v10/trunks10.py) · [Cameras](../p12d_exterior_refinement/v10/angles10.py)

Max identified both recessed compressor faces as a place to recover triangles. Preserve the full duct depth and the rolled lips. At the 3 m inspection position the duct hides the blade ring straight ahead and at 21° outboard. At 6° about 71% is exposed on either side. This estimates sightlines through the duct alone, sampling the ring from radius 55 to 171 mm at station 11.448 m before the fixed guides. Keep the sense of moving blades in that view.

| Parked v10 geometry | Both sides |
|---|---:|
| 28 rotating blades per side | 4,256 triangles |
| Rotating drums | 632 |
| Fixed casings and hubs | 3,612 |
| Small case and hub fasteners | 1,152 |
| 13 fixed guides per side | 208 |
| **Total excluding both ducts** | **9,860** |

- First simplify the fasteners, concealed returns, rings and drums. Preserve the hub silhouette, dark backing and fixed guides. Keep 28 swept blades on each separate rotor with a narrow leading highlight, a subtle index blade and clear space behind the guides. Try four sections of four vertices per blade with closed ends. That would cost 28 triangles per blade, down from 76.
- A planning allowance of roughly 3,400–3,900 triangles for both assemblies would recover about 6,000–6,500 from v10. This assumes 40–48 sides on the casing, 24–28 around the hub, a simple 24-sided drum and no separate tiny fasteners. Measure the new export before spending any savings. Check tip clearance, case roundness and moving highlights.
- Keep `Compressor_L` and `Compressor_R` and their independent pivots and drive bindings. The exterior inspection clip turns each once, port at 4.95–12.35 s and starboard at 5.50–12.90 s. Keep that demonstration separate from the [game’s running-engine treatment](../p12d_exterior_refinement/v10-director-review/DECISION.md). Compare both sides at rest and moving in UE 5.9 from 1.5, 3 and 5 m. Hold the 6° view and walk past it. Watch for a flicker, apparent reversal or a flat disc.

### Starter-air service door and bay

[Closed door beside the hook](_renders/v10-director-feedback/28-service-door.png) · [Inside the bay](_renders/v10-director-feedback/29-service-interior.png) · [UE closed](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/starter_0.png) · [Opening](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/starter_1.png) · [Open at 6.1 s](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/starter_2.png) · [Reseated](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/starter_4.png)

Max identified the rarely seen interior as a good place to simplify. The parked v10 GLB uses 6,600 triangles for `Fittings_StarterDoor` and 2,240 for `Starter_leaf`. Of those 8,840 triangles, 3,952 belong to the recessed coupling, wire guard, fasteners and hose. These are source counts. Count only the net savings measured on the new LOD0 when allocating detail elsewhere.

- Reduce the concentric rings and buried surfaces first. Simplify the hose bends, clamps and bolt heads. Keep a recessed, round coupling with a distinct lip and a readable guard in shadow. Check its exposed appearance from below.
- Simplify the door and hinge interiors while protecting the flush perimeter, inset hatch, hinge silhouette and the clearance beside the hook. Retain the `StarterService` binding, coupling position and 0–94° stroke. Check closed, opening, open and reseated in UE 5.9 at 1.5 and 5 m. Recheck access and nearby moving parts.
- Spend available savings on visible fit, silhouette and motion first. Consider the auxiliary inlet detail below once the LOD0 costs are known.

## Optional detail if the budget permits

### Auxiliary inlet doors

[Max’s reference](_renders/v10-director-feedback/27-auxiliary-inlets.png) · [Closed](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/aux_L0.png) · [Moving](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/aux_L1.png) · [Open port](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/aux_L2.png) · [Open starboard](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/aux_R2.png) · [Source](../p12d_exterior_refinement/v10/bank10.py)

Max would like a glimpse of internal structure when these doors open. In the v10 exterior clip both banks are fully open at 8.5 s. The existing 73 mm recess has a central support and end walls, but the near-black backing loses detail between the blades. Try a pair of shallow recessed stiffening channels per side and a readable edge on each support. Let the edges catch light while the cavity stays dark. Reuse existing static geometry and materials. Allow roughly 40–80 additional triangles across the aircraft as a planning estimate. Available headroom has yet to be measured on the fresh LOD0.

At 32° open, the smallest sampled lateral distance from a blade vertex to the back wall was about 5.4 mm. The check sampled all 16 moving nodes in 1° increments. A full collision test is still needed for the candidate. Keep detail out of the swept volume and check the nearby duct. Preserve the six levels and all drive interfaces. Compare both banks at 1.5 and 5 m while opening, holding and closing. Keep added geometry only if the improvement reads through the openings and fits the budget.

## Features to preserve

- **Wing-root sweep.** [Port outline](_renders/v10-director-feedback/01-wing-sweep.png) · [NASA three-view](../../reference_docs/visual_refs/packs/f5e_f2_exterior_stores/views/03_nasa_cr158936_p049_f5e_3view_300dpi.png) · [Owner plan](../../reference_docs/visual_refs/packs/f5e_f2_exterior_stores/views/owner_01_f5e_3view_7station_stores.png) · [Station table](../../tools/proto/ref_specs/f5e_f2_exterior_stores/SPEC_SHEET.toml) · [UE plan](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/at_plan.png). Both drawings show a change of direction. The exported left and right wing edges turn from 26.33° to 10.40° relative to the centerline at 1.20 m outboard and 7.07 m aft. Both adjoining runs are straight. Keep the elbow and avoid extra facets in reduction. The drawings do not establish a precise corner radius.
- **Loaded tires.** [Contact patch](_renders/v10-director-feedback/11-main-tire.png) · [Port](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/ramp_wheel_L.png) · [Starboard](../p12d_exterior_refinement/v10/_renders/review-00cfd15685/F5E-Director-v10/UE/ramp_wheel_R.png). The parked mains compress 12 mm and the nose tire 9 mm. In the exterior animation the three `Airborne` shape weights reach 1 at 15 and 75 seconds. Applying the exported vertex deltas restores the main radius from 290 to 302 mm and nose from 205 to 214 mm. Preserve a planted footprint on the ground and a round tire without load. Recheck the contact transition with the actual runtime binding.
