# F-5E 49 · v9 production disposition

**Ready for independent examination. No acceptance decision issued.** This is the targeted follow-up to P-12d. Geometry, finish and movement each need the new director’s decision. P-12e remains closed.

[Matched v8/v9 evidence](_renders/acceptance-e53d495c40/F5E-v9-verification/COMPARISONS.md) · [Fresh checks](_renders/acceptance-e53d495c40/F5E-v9-verification/CHECKS.md) · [Reproduction](README.md)

## G1 · Inlet depth and masking

**Changed both sides after a port test.** The unchanged v8 rotor reference lay 8.010 m aft of the model’s probe tip. The port-only build retained v8 on the right. I inspected the axial and oblique views in UE, then carried the curved return to starboard and tightened its concealed clearance around surrounding structure.

[USAF general arrangement](../../../reference_docs/visual_refs/packs/f5e_f2_exterior_stores/views/01_manual_fig1_2_general_arrangement_300dpi.png), [the flight manual](../../../reference_docs/papers/USAF-TO-1F-5E-1-1984.pdf) figure 1-2 and printed p. 1-32 establish the rear installation and auxiliary air path. [Photo 13](../../../reference_docs/visual_refs/packs/f5e_f2_exterior_stores/views/13_photo_f5e_splitter_plate_lex_root.jpg) shows a thin return, splitter gap, perforated area and hidden stage from the port quarter. I found no dimensioned installation cut or calibrated axial photograph specific to 49. The [Gas Turbine Engines table, J85-GE-21 row](https://bemil.chosun.com/nbrd/data/10040/upfile/201012/20101222190829.pdf#page=3) lists a 117 in overall length. I used that figure as an envelope check only. The flight manual governs the engine description.

Taking 2.9718 m off the existing nozzle reference of 14.30 m gives roughly 11.33 m. The installation uses a centrebody tip at 11.299, guide leading edge near 11.403 and rotor datum at 11.490 m, aligned with the nozzles at ±0.222 m and height 1.660 m. The digit precision reproduces the model. The station, duct section, guide details and amount visible remain inferred. A measured section or an F-5E camera series looking down the bore could revise this estimate.

The D section turns inboard, rises over the well, then becomes circular. From axial to oblique, the inner wall first hides most of the stage, briefly reveals part of it and masks it again. The view changes with distance. The moving stage has its own rotor behind fixed vanes. All 3,842 triangles per side wholly forward of station 7.20 match the old positions. The remaining fixed fitting changes are confined to three engine materials.

**Evidence and limits.** Both sides have 1.5, 3 and 5 m sweeps in sky with apron return and in broad fill, plus unassisted sky stills. The original directional-only sky leaves a hard black band on the shaded starboard wall. The identical camera and mesh with apron bounce or broad fill resolve a continuous surface. Keep this as a lighting-integration risk. No paint or occluder hides the comparison. The silhouette of the throat and the wall shoulders can still read sharply up close. [Depth](_renders/acceptance-e53d495c40/F5E-v9-verification/Comparisons/02-Depth.png) · [Lighting control](_renders/acceptance-e53d495c40/F5E-v9-verification/Comparisons/03-Sky.png)

The reimported internal returns cleared the tested fixed neighbours, 18,930 moving comparisons including auxiliary leaves, speed brakes, struts, wheels and doors, and 11,552 rotor comparisons. These are sampled triangle tests. They provide no certified aircraft clearance.

## M1 · Painted metal and identity

**Reworked the existing maps.** After testing one wing root, I changed the pigment slightly, varied the gloss more strongly and used shallow normal relief at selected sheet boundaries. The filler, tread area, wing service covers, aft access panels and cap pick up the moving light. The clean base follows [Alconbury 49](../../../reference_docs/visual_refs/packs/f5e_f2_exterior_stores/views/08_photo_usaf_527tftas_alconbury_f5e_pd.jpg). Both marking atlases retain the original alpha at every pixel. The underlying relief carries through their printed colour. There is no new station load or ordnance.

The original 5 m sky and rake views and 8 m top view retain their respective cameras, lighting and receiver settings. The matched film uses 630 original and 630 new frames. The 420 wing, flap and fin frames correspond exactly to the requested intervals. The other 210 show the aft service area and seat. The 5 m pass shows the strongest separation when the highlight travels across the covers. From 8 m the pale paint still dominates. A short diagonal near the fin legend remains faint under grazing illumination. [Native-detail comparison](_renders/acceptance-e53d495c40/F5E-v9-verification/F5E-49-Registered-v9.mp4)

## G2 · Fixed compass and opening bow

**Added a fixed assembly and two moving mirrors.** The [manual](../../../reference_docs/papers/USAF-TO-1F-5E-1-1984.pdf) single-seat figure 1-6 and printed p. 1-92 locate the standby compass. Payerne 6147 and 6148 support the silhouette. No period exception surfaced for 49. The v8 low views showed no mirror faces or complete supports. The existing [single-seat generator](../../../tools/blender/f5e_cockpit/tub_canopy_pedals.py) supplied the instrument relationship to the eye and the hood mounting convention. The bracket feet and mirror stays are fitted to the exterior arch. The compass card is passive. Mirror highlights use the editor’s analytic ramp and sky. They do not reproduce a live rear scene.

The compass stays on the aircraft at the pilot’s upper right, with the mirror assemblies on the moving hood. Both mirrors seat on the trim and the compass feet meet the fixed structure. The inspection found no moving interference in 15,036 pair checks over 601 hood samples from closed through 38° and back. The sight, eye point, coaming, hood seals, clear panels, seat and existing panel geometry remain unchanged. [Open](_renders/acceptance-e53d495c40/F5E-v9-verification/Comparisons/07-Open.png) · [Travel](_renders/acceptance-e53d495c40/F5E-v9-verification/Comparisons/08-Lift.png)

## Other findings

| Finding | Action and evidence | Limit |
| --- | --- | --- |
| M2 · Headbox | Adjusted roughness on the existing shell, pad, webbing and welt. Checked [both shoulders](_renders/acceptance-e53d495c40/F5E-v9-verification/Comparisons/09-Seat.png) and the moving rake. | The approved shelf, anchor arrangement and lower harness stay intact. This is a finish pass. |
| M3 · Forward sill | Ended the crossing stroke at the joint and adjusted relief and local contrast below the lap. Rechecked rake, broad fill and the 1.5 m lateral move. [Pair](_renders/acceptance-e53d495c40/F5E-v9-verification/Comparisons/10-Sill.png) | Painted heads remain softer than separate frame hardware at native zoom. |
| M4 · Position lamps | The red and green primaries retain stronger falloff near the rim. Checked noon, dusk, FLASH and the 17.5 m orbit. [Pair](_renders/acceptance-e53d495c40/F5E-v9-verification/Comparisons/11-Lens.png) | UE inspection material. Colours, switch groups and pulse timing retained. |
| P1 · Underside flash | Reproduced the event under the original lamp rig. At 40.49 s it changed the high beam to the full low-beam spread while the lights were still high. UE now changes output immediately and opens the outer half-angle from 6.5° to 14° with the head travel. No GLB retiming. [Controls](_renders/acceptance-e53d495c40/F5E-v9-verification/Comparisons/12-Taxi.png) | A presentation model for the editor. Runtime integration must supply its own beam model. |
| E1 · Incidence vane | Fixed port camera at 1.5 m, source 21.70–26.25 s. The vane stayed on its boss and returned to rest. The 1,093 samples found no skin or fitting contact. Max pivot deviation was 0.017 mm. [Pair](_renders/acceptance-e53d495c40/F5E-v9-verification/Comparisons/13-Vane.png) | Retained the existing motion. The sampled nearest skin vertex is a diagnostic, not a minimum separation guarantee. |

For P1 the three cameras each have 15 matched on/off pairs from 40.35 to 41.25 s. At 40.52 s, comparing the v9 projection with the disabled condition leaves one pixel over eight code values of positive change in the port forebelly window and zero on the opposite side. The large bright pool in v8 disappears and the pavement responds as the heads tilt. V8 versus the disabled v9 control also includes the new lens and surface treatment. The decisive control is v9 on versus v9 off.

## Source and limits

The two fresh builds produced byte-identical parked, 118 s primary and 16 s turn GLBs. The old 329 and eight channels, respectively, retain target names, interpolation and exact key data. All seven station parents remain empty. The changed mesh streams are the two returns, two compressors and fixed engine fittings. The only new nodes are the compass and two mirrors. No change was made to the gear, aerials, exhaust geometry, hook, control surfaces, hinge timing or sockets.

The export has 608,712 triangles, 661,910 vertices, 1,455 primitives, 75 materials and 18 images. This is a high-detail source. Its cost exceeds the hero airframe LOD budget. Every primitive has UV0 and every mapped normal has a tangent. Only untextured sight glass omits tangents. All 382 nodes and 1,455 slots resolved in UE 5.9. The 1,758,744 corner checks cover the 365 static meshes. Three tyre morph meshes are checked separately through binding and playback. See [the import record](_renders/acceptance-e53d495c40/F5E-v9-verification/Technical/ue-1.json).

The evidence covers editor inspection and source repeatability. No packaged, headset, dynamic flight, live mirror or runtime-performance result is claimed. The historical v8 receipt and v7 and v8 artifacts remain in place. No queue, pins, commit, merge, push or LOD changes.
