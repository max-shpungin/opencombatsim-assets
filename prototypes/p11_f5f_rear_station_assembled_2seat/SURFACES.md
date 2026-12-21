# P-11 surfaces, lights and optical checks

## Reading the delivery

The asset is the generated GLB. Open the [pilot view](_renders/p5bench/ue/interchange/pilot.png) or [instructor view](_renders/p5bench/ue/interchange/wso.png) to inspect its resting materials immediately after UE 5.9 Interchange import. The [forward panel](_renders/p5bench/ue/interchange/engines_glint.png) and [rear panel](_renders/p5bench/ue/interchange/aft_engines_glint.png) show the new cases in low sun. These files are local evidence. Their hashes, camera poses, lighting keys and source digest are in [stock.json](_renders/p5bench/ue/interchange/stock.json).

The first shots use the actual imported meshes, glTF material assignments and embedded textures. Lighting and scene exposure come from the comparison studio. The next [pilot](_renders/ue_pilot.png) and [instructor](_renders/ue_wso.png) pictures use the electronic controls, the temporary optical materials and the illumination rig. The gallery also includes WebGL2. Only the first set isolates the static import. Neither capture path measures headset frame rate.

| What travels in the GLB | What the host drives |
| --- | --- |
| Separate painted, rubber, nickel, plated, anodized, optical and mirror surfaces, embedded colour, ORM and normal charts | Lighting, exposure, view-dependent reflections, optional fine grain and display conversion |
| Fixed recesses and contact shading, restrained wear, independent attitude and standby globe prints, dark compass bowl | Moving shadows, self-reflection and glow, compass card and attitude poses |
| Physical indexer masks, filter case and recessed backing, passive dark lenses and per-lens signal colours | Aircraft power and test states, flight, engine, flood and utility circuits, optical alignment |
| KB-26A bore, plate, objective, prism and aperture drive, independent sight combiner | Pupil response to the aperture setting and collimated sight image |
| Mirror housings, calibrated surfaces, silvered finish and hood pivots | Correct reflected aircraft, environment, moving surfaces and other occupants per eye |

For the OCS/Unreal integration, bind the control and instrument identifiers to the proper station and aircraft state. Apply lamp duty to the individual masks. Update the sight from each tracked eye. Attach each reflection view to its physical mirror and moving hood, exclude the mirror surface from its own capture, and test the outside world, occluders and stereo motion on the target headset. This pass leaves the runtime implementation and performance decision open.

### Stationary contacts and packing

The generator projects stationary contact edges from the actual fitted hardware onto the main castings. The two 160 × 800 strips occupy previously unused space in the grip chart. Only the red channel of the ORM map carries that contact signal. The grip and bellows retain their own coordinates. Recess gradients are part of the stationary liner map. The algorithm excludes moving hands, actuators and illuminated masks from the contact source. The other channels and the tangent map describe the receiving finish. Global cast shadows remain a lighting calculation.

On the packed model, the pilot and instructor castings use 99 and 89 front-facing triangles. The nearest other chart is 21 texels away. Each of twelve RPM, temperature and nozzle gauges has 96 radial checks at 25.9 and 28.4 mm from its centre. Per-gauge medians rise from 145–151 near the contact to 207–211 outside it, on a scale where 255 means no contact darkening. In the two sidewall liners, the sampled recesses range from 199 at the edge to 255 inside. The narrowest casting faces keep their orientation when UVs are rounded to half precision.

The eight embedded sets cover 156,094 triangles. For the 91,617 without a colour chart, the export contains 40 distinct roughness and metalness pairs. For example, satin phenolic uses 0.40 and 0.06, black rubber 0.83 and 0.00, anodized edges 0.40 and 0.52, and plated steel 0.32 and 0.88. These are fitted values. Twenty-one image streams changed from Pass 4. The hardware paint, ORM and normal streams stayed byte-identical. The hand and heel polish, pedal crest, camera finish, globe prints and compass interior can be inspected with the electronics off. In all 107 materials carrying a signal colour, the stored rest emission is zero. Power is applied separately to the lamps.

The UE 5.9.0-61469031 import produced 185 material instances. All 988 slots retained the glTF sidedness. Of the 203 single-sided uses, 195 have closed shells and eight are enclosed or sealed. The 201 opaque uses account for 55,089 triangles. This is a count of faces eligible for culling. The actual savings vary by eye, pass and view.

Blender reports a shared sampler and two fitting meshes without calculated tangents. All 24 images use the same linear, mip-filtered sampler. Of 156,094 normal-mapped triangles, 155,906 have explicit tangents. The exceptions are 99 pilot and 89 instructor enamel triangles. All 256,000 texels on their normal chart strips read (128, 128, 255), so no directional detail depends on the missing basis. The occlusion data uses the independently checked UVs. Interchange builds the tangent basis on import. No triangle lost area or changed UV orientation at half precision. See [the exported basis audit](_renders/p5_lock3/basis.json).

### Gauge contrast in Unreal

These readings use the same camera projection and gauge footprints in the first Interchange images and in the inspection scene. For each dial, measure the difference between its 98th and 10th percentiles of displayed luminance in 8-bit codes. The table shows the median difference across complete faces. Larger numbers indicate greater separation of highlights and dark printing.

| Unreal view | Faces | Stock noon | Stock low sun | Inspection noon |
| --- | ---: | ---: | ---: | ---: |
| Pilot seated | 13 | 92.49 | 74.52 | 101.12 |
| Instructor seated | 12 | 84.05 | 71.69 | 92.96 |
| Pilot engine detail | 12 | 115.13 | 93.91 | 124.94 |
| Instructor engine detail | 6 | 110.99 | 95.01 | 121.83 |

The weakest whole-face result was 38.40 on the small aft hydraulic indicator at low sun. These measurements cover dial contrast. Distinguishing individual letters, seeing line widths under motion and setting an appropriate night exposure still require a headset.

## What the viewer drives

The target is a maintained USAF F-5F with the F-2 arrangement in 1986. The local references include the cockpit diagrams and lighting controls in T.O. 1F-5E-1, Figs 1-7, 1-13, 1-14, 1-57, 1-58 and 1-65 through 1-66, the camera in T.O. 1F-5E-34-1-1 Fig 1-27 and the staged F-2 photos. In particular o01, o03, o07, o08, o09 and o13 inform the finish of the panel, instrument mechanisms, sight camera and compass. The contact pattern on o06 and o29 helps locate touched edges on the throttle and toe castings. The disassembled hardware shows substantially more chipped finish and exposed metal than the service condition used here.

Open the offline packet, select a seated view and choose an environment. The samples set both seats to repeatable review inputs. Each knob, spring switch and illuminated button can then be operated separately. The crew station prefixes in the table follow the asset contract. The prefix for the pilot is empty and the instructor uses `rear_`.

| Lighting study | How to read it |
|---|---|
| Trim at night | Interior lighting and warning TEST start off. The separate reticle intensity is at its review midpoint. The dark samples switch the intensity and scope brightness knobs off. This tests an unlit visual state. No aircraft electrical start sequence runs. |
| Flight and engine instruments | Independent white internal illumination follows the markings, needles and indicators on the selected system. The pilot compass requires both its LIGHT switch and engine instrument intensity. |
| Console and armament | The console control lights the diffuser lettering on the vertical, console and pedestal plates. The armament control supplies the pilot armament plates. The sight panel needs its own PNL LT action with armament intensity available. The camera aperture plate and the LOAD LOCK slide remain passive. |
| Flood | Each station has two sources under the brow and four at the side walls. Fitted light apertures, axis, angle and output are visual estimates. They illuminate intervening hardware. There is no separate E-only storm-lamp installation. |
| DC only | Demonstrates the loss of AC with DC available. The engine knob enables the emergency flood response at its own station. Normal panel illumination is extinguished. The utility lamp remains available. |
| Utility lamp | The lens selects red spot, red flood, white spot and white flood. Its tilt follows the physical holder. The tail controls intensity. Holding the centre pushbutton commands full power. The four sample angles, optical throw and beam profiles are inferred. |
| Warning dim | The momentary interior-light switch latches the dim treatment with flight lighting on, the flood control below three o'clock and AC available. FIRE stays bright. Each station can test its own lights. FIRE also reports a test from the other station. Testing both inhibits the indexers. |
| Gear and hook | The six local push-to-test lenses, two handle diffusers and two hook buttons have individual illumination. Pressing a hook button and lighting its face are independent. Oxygen flow is a moving white indication with no self-emission. |

These are review inputs. The packet does not generate a radar sweep, threat returns, navigation solutions, oxygen flow, fault logic or calibrated lamp photometry. The viewing environments share a fixed display transfer. The proof records both unlit and lit conditions at each eye.

### Gear indication

T.O. 1F-5E-1, Fig 1-50, item 5 identifies the warning in the landing-gear lever as red. The warning-system description also distinguishes the three green position lights from that red warning and the yellow hook lamp. The staged lamp-check photograph 09 shows a small warm area under a broader red wheel. Camera exposure and the exact filament position are unknown.

The ruby diffuser is an annulus with radii of 10.03 and 14.67 mm. In the initial lighting study most of the high intensity fell inside the opaque axle. In `wheel.glsl`, both renderers now centre the radial distribution at 10.55 mm and concentrate it toward the free side of the wheel. A small hot region stays visible at the inner edge. A separate term on the clear casting varies across its real flutes, tapers toward the hub and leaves the narrow metal reflector visible. The lamp and its moulding follow the same command at each station. Their local frames differ by the socket pitch and a fixed translation, which keeps the light seated through the lever stroke. Neither the axle nor the fasteners get an emissive term. With the warning off, only the ordinary material and environment response remains.

In **Gear warning wheel** in the local gallery compare `wheel`, `wheel_alone`, `wheel_opposite`, the `_glint` and `_night` pairs, then the `_face` and `_oblique` pairs. Repeat with the `aft_` prefix. The tests compare isolated seat commands, the red-channel distribution on the actual diffuser, the response outside it and the centre of the axle. UE uses one fixed radiant scale of 0.46 on the two ruby diffusers and their mouldings. A bracket from 0.25 through 0.72 showed that the highest setting lost red detail in the bright area. At 0.46, mean red on the bright parts of the two lamps differs from the browser by at most six codes across the two original night close-ups and the front, oblique and low-sun test angles. This comparison uses pixels where switching on the model lamp raised red by more than 110 codes in the browser.

In **Gear indicator tests**, `aft_pushlights` preserves the original camera, which crops the right-hand lamp. The additional `rear_pushlights` view translates eye and aim 41 mm inboard. The six samples show all three instructor lenses at rest, during lamp test and dimming, and with one lens at a time pressed 2.2 mm. The visibility masks come from the corresponding first opaque surfaces. Compare the clear domes, legends and narrow gap to each stationary bezel as the lens travels.

### Round indicators and printed warnings

At the pilot’s IFF panel compare REPLY and TEST. At either station inspect FCR and the TACAN test lamp beneath the channel indicator. In **Round indicator lenses** the off, test and dim views share the same pose and visible surface. The two IFF lenses have a radius of 5.90 mm, the two TACAN lenses 3.49 mm and the two FCR lenses 3.40 mm. The distribution under each lens uses the measured local radius and optical axis, a broad diffuser and a brighter central area. It also varies with the viewing angle. Ordinary first-surface reflections remain visible with the lamps off. The two oxygen shutters, indexer symbols and printed warning windows use their own treatments.

The corresponding test in `surface_compare.py` estimates a projected ellipse from the visible pixels of each unlit lens. It compares the central quarter of the radius with a band at 82–90% of that radius, using the strongest component of the commanded light. In the first trial the median difference on the active lenses was at most one display code in WebGL. It is now 47–48 by day and 53–56 when dimmed at night. In UE the differences are 56–62 and 61–67 respectively. The selected component stays below full scale on every active lens. These are differences on the display, where the bright centre can approach the film shoulder in daylight.

Printed red warnings need headroom under the same exposure. The UE FIRE and LAUNCH stencils use a common radiant scale of 0.76. Before this change, 428 samples across the day, night and dim tests reached full scale when driven. At the closer of the two 20 px/degree views the four FIRE windows now have a displayed luminance spread of 71–78 codes by day and 56–63 by night. The earlier ranges were 72–80 and 59–65. This spread is the 95th minus the 5th percentile of Rec. 709 weighted RGB codes on each visible window. LAUNCH measures 98, 81 and 48 by day, at night and dimmed respectively. The FIRE windows stay bright under the dim command. The check covers both stations at once and again with each station tested separately.

### Utility lamp

The gallery includes views into each utility lamp and across the surface that it illuminates. Each set starts with the light off. The two red cases are `red` for spot and `rose` for flood. The white cases include the low rheostat position and a full-power press. The separate pool cameras also show the effect of tilting the holder.

The two direct UE views through the lenses use a radiant scale of 0.46 for both colours, with a softer central profile and lower green and blue transmission under the red filter. The profile acts on the nominal angular distribution before multiplying by moulded detail and rheostat power. The projected pools keep their original source power and colour. Keeping the two effects separate lets the lenses retain detail without changing the illumination on adjacent surfaces.

The comparison sums each positive channel change from the unlit frame. For the direct red spot and flood the ratio of red to the larger of green and blue is 3.89 and 3.23 in UE, 6.92 and 5.49 in WebGL. Relative to WebGL the total red increase in UE is 95% for red spot, 93% for red flood, 99% for white spot and 99% for white flood. The red filter appears less saturated in the UE film response. The direct and projected images under the full-power press match white flood pixel for pixel. No growing channel reaches 255 in these comparisons.

## The asset and the renderers

The GLB carries the physical parts, glTF metallic-roughness surfaces, 24 embedded maps, calibration, instrument drives and control metadata. Base colour uses sRGB. The linear packed channels are occlusion, perceptual roughness and metalness. Tangent normals use the glTF +Y convention. The fitter evaluates normal direction on the sphere, including a reconstructed blue channel. Browser uploads select the image format by use. Mip comparisons sample actual GPU level 2 against the independent linear mean of each 4 × 4 source patch. The measurement of local atlas density weights each triangle by its physical area and includes repeated and solid patches.

The importer uses the GLB scene hierarchy with Interchange and the Python plugin in UE 5.9. It requests full-precision UVs and high-precision tangent bases and builds Mikk tangents. The green channel is flipped for UE tangent space. The comparison records imported base colour and signed world normals before and after adding transient materials, including the two sides of the recessed groove. All transient material and image parameters come from the delivered mesh, embedded artwork and the current test commands.

Submillimetre details on hardware use the component's own coordinate frame. The procedure varies stipple, grain direction, relief height and roughness for different finishes. Its footprint fades with projected size. Painted contact areas on the grip, castings, pedal fin, roller, guide, webbing and other handled parts are authored in their own charts. The aperture on each sidewall lamp follows the original diffuser UVs. Each under-brow diffuser is a surface treatment located from the actual coaming. The mount check seats its centre and boundary on the solid. Its visible oval, aperture shape and internal lighting distribution are inferred. The viewer adds no switching hardware.

The browser computes a directional shadow field from the complete opaque scene. It tests each contributing sample against the local receiving plane at 2 mm spacing. The local lamps share a 1,792 × 1,024 depth atlas. It uses 7 MiB when allocated, up from 4 MiB in the initial trial. A source change clears it. Under unchanged projections, each tile is reusable only if every moving opaque surface lies outside that light's view at both its previous and current positions. Both eyes see the same light-space occluders.

The four lights under the instrument brows use separate 512 × 512 maps. Their horizontal rows follow aircraft X, parallel to most of the long edges that cast shadows on the panels. The depth camera shifts its field to include the original beam, keeping the source, optical aim and falloff fixed. For each lit receiver the shader integrates a three-texel square using up to 16 depth comparisons against the receiving plane. The eight side lights and two utility lamps use 256 × 256 maps and four comparisons each.

The main camera has an additional opaque depth and normal pass. Four local horizons and a spatial filter anchored to the same receiver attenuate indirect light near contact. This screen-space estimate loses offscreen geometry and can soften contact at a depth discontinuity. The UE review uses movable lights, scene shadows, a first-order opening for diffuse light and the engine's own response to the imported surface. The two approximations differ in indirect bounce, sky response, antialiasing and tone mapping.

The main WebGL2 path accumulates transmitted light and highlights with premultiplied coverage, resolves in a floating-point target and applies one display transform. The background is opaque throughout. The bench checks alpha across each native image. Coated instruments, the sight, moulded warning lenses and structural acrylic have different treatments. Small gauge surfaces receive an estimate of the sky visible through the cockpit opening. The harness does not simulate full internal refraction, multiple reflections, a lens prescription or liquid in the compass.

The KB-26A has a physically recessed prism and a forward objective. The two windows share the existing instrument charts and use a separate material from the oblique engraved plate. The review materials approximate the entrance pupil behind the windows. Its radius varies inversely with the selected f-number at 2.8, 5.6, 11 and 22. The virtual pupil depth, coatings and 1.52 glass index are estimates. The plate, slot and aperture ring retain their geometry. An axial witness in the local gallery complements the oblique views where the wall of the bore can hide the prism.

Without a floating-point colour attachment the reviewer uses a normalized sRGB target. The driver still blends linear light. The shaders store up to four units of radiance in that target and undo the scale at each read. This loses precision in deep shadows and clips strong highlights before display conversion. The dedicated fallback check suppresses that one extension for a separate comparison. The other benchmarks use the device's normal support. A WebGL context restoration rebuilds the programs, geometry streams, textures and lighting resources from the embedded asset. The original camera, control and instrument state stay in memory.

## Shaded metal and the raised rear cockpit

Look at `pilot_footwell` and `rear_footwell` in the local comparison gallery. Follow the thin steel run from the upper lug on the left, through the larger cylindrical adjuster, down to the floor. The upper and lower sections used to disappear into the shadow on the wall. The first browser approximation used the receiver’s own light level for both the nearby paint and the broad reflection. It also removed energy in proportion to perceptual roughness.

The metal fraction of each opaque browser surface now reflects an estimate of the opposing painted surface when structure blocks the sky. That estimate uses an 18% diffuse return under the sky and ground. The broad part of the reflection uses local irradiance. The shader estimates how much of the GGX lobe escapes after a single reflection and how much returns through further reflections. The test integrates the direct lobe with unit Fresnel at 32 roughnesses, 32 view angles and 96 × 96 halfway vectors. Its largest absolute difference from the fitted mean was 0.00385 or less. The fit describes a hemispherical average. It cannot predict the reflected image or the response of a specific alloy at a measured angle. UE uses its own material model and captured skylight.

At the divider, the browser evaluates the two fixed canopy openings separately. From 440 to 740 mm aft of the pilot datum, it blends their diffuse illumination and reflected sky visibility. This avoids a sharp change of illumination on a continuous casting. Each bank of utility and flood lights can also reach across the divider. The range, cone, surface orientation and actual shadow projection determine its contribution.

The **Inter-seat lighting** group compares the balance arm and two areas of the rear tub on each side at noon, under cloud, at low sun and at night with both floods on. The test projects a vertical line at 555 mm aft, rejects samples belonging to other parts and compares the two sides four screen pixels apart. At 1,200 × 800 the largest median brightness step in these 24 browser captures fell from 13.93 to 0.79 display codes. The largest 95th percentile was 1.00. These are engineering checks on eight-bit captures. A camera with a 3 mm near plane gives access to the detail and does not represent a seated eye position.

## Rearward views

Each operational mirror is tied to its own canopy frame. The harness moves the virtual pupil with the real eye and the physical hood. It fits a shifted sensor to the curved surface, uses scene depth to refine the reflected sample and clips to the plane just beyond the housing. Reflections use the current aircraft mesh, moving parts, glazing and the local environment. The browser renders only projected apertures into its reflection atlas. UE makes a transient shifted SceneCapture2D for each visible piece of silver. Other mirrors cannot re-enter an active capture. The surrounding review sky and ground only represent the external lighting. A flight scene, own-aircraft exterior, crew, tracked headset and a runtime stereo reflection scheduler remain outside this isolated cockpit test.

The mirror survey checks both pairs at the design centre, left and right 32 mm pupils, translated eyes and three raised-hood positions. It records colour separately from the first opaque return and the two legs of possible acrylic transmission. A physical BVH trace tests the actual sightlines and measures disagreement against the nearest silhouette of the reported object, including connected interior errors. A separate UE check samples the actual scene-depth attachment in the shifted cameras. It includes border areas outside the final aperture. Neither the depth samples nor the monochrome identity tests establish photographic appearance. Assess that in the corresponding colour frames.

Offline glTF viewers can display the base materials and rigid geometry. The live optics, moving lighting response and demonstration electronics run inside the dedicated review harnesses. A simulator integration would need to drive each marked interface and eye explicitly. Mathematical eye and field-of-view checks cannot establish headset comfort, practical acuity or frame rate.

## Earlier Pass 5 measurements

These are the earlier Pass 5 development measurements on GLB `cf2b66d01638`. They document experiments with the preview harness. The local input archive is [the 04:16 snapshot](_renders/lock_20261221_0416/evidence/). Paths named below refer to that study unless identified otherwise. Use the [latest Interchange report](ue5_import_report.json) and [issue register](P11_REFINEMENT.md) for the delivery.

### Surface detail

All 24 GLB images retain their Pass 4 dimensions and colour modes. The hardware normal and packed response maps and the grip normal remain RGB. For the six indexed normal images, the largest angular errors were 6.01° on the pilot console, 6.63° on the instructor console, 6.48° on the throttle quadrant, 3.54° on the seat, 5.14° on the instrument recesses and 4.07° on the shell. No sample exceeded 8°, including when reconstructing blue from the other two components. The surfaces with the largest residual count were on the quadrant, with 1,832 native texels above 4°. The importer requests full UV precision. A separate half-precision trial collapsed or reversed none of the 157,533 mapped triangles. It does not bound subtexel sampling drift.

The density columns give the square root of texel area per square millimetre at three area-weighted percentiles. Repeated, solid and stretched patches are included. The two final columns compare the green channel to an independent linear-light mean over each 4 × 4 source block. The sample selects blocks with at least 0.4 encoded range and 0.035 linear mean in green. Each column reports the median ratio across those blocks. A ratio of one is the intended response. The last column simulates averaging encoded samples before decoding them.

| Colour map | 5th | Median | 95th | GPU mip ratio | Encoded average ratio |
|---|---:|---:|---:|---:|---:|
| Instrument legends | 3.82 | 5.42 | 9.35 | 0.99989 | 0.59469 |
| Pilot console | 2.33 | 2.88 | 3.55 | 0.99975 | 0.56127 |
| Instructor console | 2.88 | 2.88 | 3.55 | 1.00056 | 0.59121 |
| Throttle quadrant | 3.91 | 8.50 | 16.00 | 1.00040 | 0.70278 |
| Seat | 1.02 | 1.50 | 7.13 | 0.99926 | 0.62976 |
| F-2 hardware | 1.04 | 4.35 | 13.65 | 0.99982 | 0.56406 |

See `surfaces/maps.json` for all images, the levels and the individual head angles at the magnetic compass. The fastener check covered 404 cross heads before visibility trimming and 395 in the delivered assembly. None met the axial alignment criterion. The rotation study applies to threaded heads. Indexed fasteners and quarter-turn locks keep their working orientations.

### Breaker panels and the headrest view

The narrow rule beside BAT BUS remains visible on `armament_bank`. The shelf is upright when viewed from `bus_access`. The 22 pilot port ratings retain the separate 10 A marking above IGNITION INVERTER POWER and the quarter-turn orientation of the DC caps. At the top of this panel, L ENG INST and AIR DATA have a 0.489 mm horizontal gap between their bounding boxes. The actual strokes clear by 1.282 mm. The instructor starboard DESIGNATOR and LG RLY NO3 clear by 0.611 mm.

The pilot starboard bank still reads tightly at 1,200 × 800. The descending tail of the Q in OXY QTY clears the next line by 0.219 mm. The top rule clears FRONT, R OIL & and CABIN by 0.256 mm. At the source pitch of 4.25 texels/mm these distances are 0.93 and 1.09 texels. Some tops of letters appear to touch the rule when projected. This is a layout and reading-distance concern even where the cap clearance test passes. The local study included all 281 printed rows on the four side banks and the service shelf. The engraved pedestal is checked separately.

The `headbox` frame from the software browser reveals two remaining shading issues. At the edge of the reflection on the pilot headrest, the canopy model changes rapidly with the sampled surface normal. Horizontal steps in luma reach 13.58 codes at the 99th percentile in WebGL2 and 2.00 in UE over 17,000 pixels. Across 4,750 pixels beside the instructor coaming seam, slight diagonal bands repeat at about 21 pixels. After removing the broad gradient their RMS contrast is 2.02 codes in WebGL2 and 0.85 in UE. Their spacing follows the alternating slopes of the actual triangles. The raised seam itself is a separate feature and remains visible in both images. See `INSPECTION_H.md` in the local bench for the sample locations and limits.

### KB-26A camera head

The `camera_head` view shows 35,834 pixels of the 35,860 projected on the control face. Only 684 of 1,850 prism pixels are visible through the bore from that angle. The 5.6 and 11 markings, slot edge and aperture bevel are visible in both noon captures. On the exposed face the difference between the 98th percentile and median luma is 97.43 codes in hardware WebGL2 and 118.52 in UE. In `camera_head_0_glint` the difference is 82.80 and 102.94. In `camera_head_night` it falls to 21.58 and 36.51. The unlit plate is intentionally hard to read in the dark. All three preserve the dark bore. The same measurements found no pixels at zero in every channel or at 254 or higher in every channel on that face.

The axial views isolate the response of each clear aperture over the four stops. The table shows the mean luma in 8-bit display codes at noon and the number of pixels changing by more than half a code between consecutive settings. The mask comes from the first visible surface in the exported geometry. Luma here is 0.2126 R + 0.7152 G + 0.0722 B.

| Window | Renderer | Pixels | f/2.8 | f/5.6 | f/11 | f/22 | Changed at each step |
|---|---|---:|---:|---:|---:|---:|---|
| Objective | WebGL2 | 209,132 | 55.15 | 56.12 | 56.39 | 56.46 | 81,344 / 21,658 / 6,465 |
| Objective | UE | 209,132 | 89.76 | 90.04 | 90.12 | 90.14 | 62,019 / 18,380 / 5,244 |
| Prism | WebGL2 | 132,992 | 22.89 | 26.74 | 27.86 | 28.18 | 55,146 / 15,085 / 4,665 |
| Prism | UE | 132,992 | 26.06 | 34.16 | 36.30 | 36.86 | 55,524 / 15,343 / 4,796 |

The dark circular pupil occupies less area as the ring closes. The affected pixel count falls at every step under both noon and low sun. The brighter surrounding reflection in UE is most evident on the objective. These are external views of an estimated optical assembly. They do not predict the exposure at a film plane.

For a direct historical comparison, `camera_head` uses the same 1,200 × 800 framing at `c7d69e7`. A patch beside the numbers spans x 666–700, y 355–384. The patch across 5.6 and 11 spans x 615–718, y 305–330. The coordinates include both endpoints and refer to the top left of the frame. The two columns below measure the median of the first patch and the difference between the 98th percentile and median of the second. The earlier engine image includes the older display transfer.

| Camera head | Face | Marking contrast |
|---|---:|---:|
| Previous software WebGL2, noon | 109.64 | 70.87 |
| Previous UE, noon | 180.55 | 59.16 |
| Software WebGL2, noon | 90.72 | 101.57 |
| Hardware WebGL2, noon | 90.65 | 101.57 |
| UE, noon | 100.71 | 125.42 |
| Hardware WebGL2, low sun | 39.95 | 88.80 |
| UE, low sun | 51.23 | 110.15 |
| Hardware WebGL2, night | 3.00 | 24.37 |
| UE, night | 6.72 | 39.51 |

### Magnetic compass

The external alloy band used to show through the bowl as a bright false marking. A dark inner sleeve now seats against the front flange. The measured minimum clearance to the rotating card is 2.472 mm. The sleeve overlaps the seat by 0.088 mm at the flange. These are model clearances. A measured cutaway of the instrument is unavailable.

`surface_compass.py` projects the actual housing onto a 0.25 mm grid through the glass from ten positions. At the same sample points in `c7d69e7`, the band accounted for 1,286 first returns in the close-up and 902 at the design eye. In the current assembly there are zero at all ten positions, including a conservative test with the entire card removed. Every sampled sightline still terminates inside the instrument. Across the 1,286 close-up positions, median displayed luminance is now 62.81 in WebGL2 and 51.84 in UE. The corresponding adjacent interior medians are 61.59 and 55.09. The normal dial shadow, float support and reflections remain visible.

Compare `mag_card_eng` and `mag_card_sw` with `mag_card_night`. The first two supply only the engine rheostat or only the local switch. The third drives both and lights the card. **Pass 5 control finding.** The switch travels to the wrong label. At command zero its tip rises 5.045 mm above the pivot. At command one the tip drops 5.045 mm toward OFF while allowing the rheostat to power the card. The packed switch range is −34° about X. The viewer also reverses two-position switches on that axis. This needs a local sign correction and a two-stop check against the lighting command before acceptance.

### Seated lamp tests

The local gallery’s **20 px per degree** series samples four directions per seat. For each direction the first eye is at the seat datum. The second moves 110 mm forward, 65 mm down and 27–108 mm toward the relevant panel. Each pair shows daylight, daylight test, night, night test and night dim. A separate pair at each deck position shows the unlit and exposed white oxygen shutter under the floodlights.

`surface_signal.py` projects each actual lens and identifies the visible regions using the first opaque surface. At the two viewing positions the 110 indications yield 220 records, including four oxygen shutter records. The 216 emitting records cover 98,487 visible samples per renderer for each of the three light-up comparisons. No channel that increased by more than two codes reached 255. The test also casts rays from each eye to the legend strokes or the lens. It found 87,520 clear paths among 88,186. All 83,618 rays to printed strokes were clear. The remaining obstructions include lamp rims, the gear-wheel axle and an oxygen lever.

The historic names of the AoA lens materials have misleading colour suffixes. Integration should use `ocs_lens_rgb` and the control’s `ocs_lens_color`. The upper V is red on `aoa_slow_lamp`, the centre circle green on `aoa_onspeed_lamp` and the lower chevron yellow on `aoa_fast_lamp`. The instructor has the same mapping with the `rear_` prefix.

A clear sightline does not guarantee legibility. The table reports projected line heights and the median length of horizontal and vertical runs through bright strokes in each source stencil. The 20 pixels per degree estimate uses the local projection at the centre of each lens. The strict stroke measure counts texels whose brightest component exceeds 128. The separate contour used for the shape and ray tests sets its threshold halfway from that stencil’s dark stock to its brightest mark.

| Printed legends | Height at datum | Height leaned | Bright stroke at datum | Bright stroke leaned |
|---|---:|---:|---:|---:|
| 42 caution tiles | 2.28–2.84 | 2.79–3.52 | 0.48–0.54 | 0.60–0.67 |
| Seven instructor fuel windows | 3.36–3.78 | 3.94–4.44 | 0.35–0.37 | 0.42–0.44 |
| Instructor COMPASS DIRECT GYRO | 3.80 | 4.37 | 0.54 | 0.62 |

The smallest strokes remain below one pixel even after this lean. The viewer keeps the scale, type and cap dimensions. A magnified view helps with checking a legend. A real headset still needs a separate test of resolution, filtering, glare, head motion and reading distance.

### Airspeed and attitude indicators

In `pilot_flight` and `rear_flight`, follow the inner airspeed blade to the tip of the white outer blade. The staged close-up 07 shows a fine dark index across the open Mach sector. On the model each 0.386 mm wide, 0.290 mm deep strip spans 11.032 mm. Its four corners at either end coincide with vertices of the adjacent blade in the exported GLB. The carrier, outer tip and hub rotate together while the scale moves behind them. The carrier is easy to miss against dark paint, particularly at night.

The paired check projects the strip in both stations in the daytime, turn, low-sun, overcast and night views. It takes only pixels whose centre and four sample positions fall inside the projected strip. Each image gives 65–86 such pixels. The comparison uses the average of the two flanks about three pixels away from each sampled point, perpendicular to the strip. The bright markings behind the hand affect individual readings. The median difference records dark-on-dark contrast at this inspection angle. At 20 pixels per degree, a 0.386 mm strip 700 mm away spans about 0.63 pixels at normal incidence. Visibility at a real seated eye depends on sampling and eye position.

Compare the same flight views to `fore_standby` and `aft_standby`. The main gyro has a continuous central scale. The standby has short marks and dashes. Both have a narrow contrasting insert and centre bead on the miniature aircraft. With `_turn`, inspect the independent horizon and bank motions. With `_offflag`, look for the actual shutter crossing the edge of the instrument. The main instrument trims its pitch strip. The standby miniature moves on its two guides.

### Panel shadows at night

Compare the lower lip of the FIRE windows in `rear_flight_night` and the right side of the trim fitting in `pilot_flight_night`. In the first WebGL setup the shadow of each lip wandered several pixels across the flat panel. Filtering alone softened the steps. Aligning the depth map horizontally and using finer sampling under the brow reduced the displacement as well.

At each scanline the test locates the midpoint between the local illuminated and shaded plate levels. It subtracts a line across the 217 columns under FIRE and a fourth-degree curve across the 124 rows beside the trim fitting. The peak-to-peak and RMS columns describe these residuals. The next two columns give the largest jump between neighbouring midpoints and the median width from 10% to 90% of the light step. All dimensions are pixels at 1,200 × 800.

| Edge and map | Peak to peak | RMS | Largest jump | Width |
|---|---:|---:|---:|---:|
| FIRE, 256 | 5.29 | 1.50 | 1.01 | 4.72 |
| FIRE, 512 | 0.67 | 0.12 | 0.34 | 7.05 |
| Trim, 256 | 9.06 | 1.65 | 6.10 | 5.29 |
| Trim, 512 | 3.50 | 0.77 | 1.22 | 8.40 |

The beam test in `surface_cache.mjs` projects 10,094 rays through the depth cameras and through the light-space coordinates used for the shader lookup. The maximum difference was 0.000044 texels. The cone cosines differed by at most 0.000000026. All 14 tiles were disjoint and the closest tested beam edge stayed 3.59 texels inside its map.

In the initial UE setup, the shaded interiors behind the trim and FIRE housings read 20.81 and 33.85 on the 8-bit display. Disabling the shadow maps produced exactly the same means. Testing the source radius and shadow resolution separately left the missing contacts unchanged. The selected shadow bias and slope bias are 0.10 and 0.13 on the fixed floods. The interiors now measure 6.15 and 7.21, beside exposed plate at 17.12 and 36.80. The movable utility lamps keep 0.34 and 0.39. Reducing their bias caused repeated dark stripes at grazing incidence on the wall. Local shadows and edge softness still depend on light distance, angle and the renderer’s depth resolution.

### UE texture filtering

The pilot and instructor views both place the lower right console near a grazing angle. The first transient material used each imported texture’s trilinear sampler. This softened the small labels even with the full mip chain present. The current material samples colour, packed response and tangent normal through the shared UE world sampler. All three maps retain repeat addressing in both directions. Mip selection follows the texture coordinates and their derivatives, including on moving strips. The test machine reported a maximum anisotropy setting of 8 and a global mip bias of 0.

Compare **Base colour → pilot** and **Base colour → wso** in the local gallery. The paired test measures the mean absolute difference between adjacent horizontal pixels on the same angled strip of lettering. The strap and instrument strips provide additional checks. The values below are display codes in the unlit base-colour pass.

| Strip | Original import | First transient sampler | Shared world sampler |
|---|---:|---:|---:|
| Pilot console | 5.744 | 3.201 | 5.747 |
| Instructor console | 5.372 | 3.031 | 5.375 |
| Seat warning stripes | 28.757 | 23.445 | 28.757 |
| Flight instruments | 18.779 | 18.540 | 18.779 |

In a separate test, restoring the original transient sampler reproduced the loss. With the observer translated sideways in seven steps spaced 0.15 mm apart, the mean absolute temporal second difference on the pilot strip was 0.607 codes for the import and 0.607 for the shared sampler. This is a short motion check. It cannot establish stability throughout head movement. The full base-colour images still differ in areas such as the silver, where the transient material supplies the reflection through a different path.

### UE display transfer and exposure

The older UE captures sent the display-encoded final image to another sRGB conversion. This made weak signals artificially bright and coarse. Applying a second sRGB conversion numerically to the single-transfer output reproduced all three channels of the old dark pilot and camera-head night images. It reproduced 99.08% of channels within one step in the daytime pilot view. The historical image files stay unchanged, so the differences in the gallery include this capture correction.

The current harness captures `SCS_FINAL_COLOR_LDR` into `RTF_RGBA8` with target gamma 2.2. UE applies its native display transfer once. The raw base-colour pass still writes linear albedo to a separate sRGB target. Signed normal, reflected scene and linear tone-curve measurements use floating-point targets. No offline colour adjustment is applied to any image.

The camera uses manual exposure, physical camera compensation off, +1 EV bias and a fixed native film toe of 0.15. The other film controls retain their defaults. This applies to every eye, close-up and lighting condition. The UE offscreen camera needed a persistent view state for the exposure override to take effect. Each independent still begins with a camera cut. That restored repeatability across a reordered sequence and reproduced the result of a fresh camera for each of eleven test images.

The meter compares neutral areas at the same locations in 13 daytime views. Opaque UE albedo must agree with the original import within three codes, have at most 16 codes between RGB components and vary by at most eight codes along both axes at one and three pixels. Every third pixel is tested and each group needs at least 60 samples per camera. The 105–132 albedo band brackets 18% reflectance. Exposure tests also check weak and bright surfaces, active warnings, both mirror pairs and the lower and upper walls of the relief groove. At +2 EV with the default toe, bright warning lights lost colour detail. The selected combination retains the fixed black level and more detail in the shaded material.

The values below are medians across camera medians of decoded display luminance. They describe this fixture and are independent of the per-camera exposure controls in an eventual simulator. The middle band showed a median log difference within 0.01 stops across matched cameras. Sky, white lettering and shaded steel still differ between renderers.

| Mean albedo code | Views | Hardware WebGL2 | UE single transfer before calibration | UE calibrated |
|---|---:|---:|---:|---:|
| 14–43 | 13 | 0.0108 | 0.0006 | 0.0149 |
| 78–103 | 13 | 0.0398 | 0.0063 | 0.0548 |
| 105–132 | 10 | 0.0638 | 0.0088 | 0.0650 |
| 183–245 | 7 | 0.2862 | 0.2259 | 0.3492 |

See `ue/physical.json` for the camera settings, raw 16-bit floating-point samples and repeat hashes. The comparison in `surfaces/paired.json` uses `SCS_FINAL_TONE_CURVE_HDR` at the same exposure. It compares each 28 × 9 window to the captured LDR bytes, and separately measures areas whose 3 × 3 neighbourhood has at most five codes of variation in each channel. The full error includes antialiasing differences near edges.

Across all eleven windows, the mean absolute RGB difference from the encoded floating-point samples was 0.668 codes, with a maximum of 28.81 in `pilot_night`. The 2,338 locally flat pixels had mean error 0.433 codes, 99th percentile 1.324 and maximum 1.605. Reversing the order of the eleven checks reproduced their original PNG hashes.

### WebGL2 fallback

With floating-point colour disabled, the 23 matched hardware views differed by 0.481–1.284 RGB codes on average per view. The peak difference in one channel was 22 codes. Across all 22,080,000 pixels, 111 changed by more than eight codes in any channel. Of these, 106 belong to `hero`, three to `aft_pushlights_test`, one to `wso_test` and one to `rear_flight`. This check uses the same device for the two formats. Another device may choose a different sample count or texture format.

### Transparent layers and background coverage

Every review camera starts with an opaque background, including those used for the mirrors. Glass adds reflected and emitted light and transmits the underlying colour. Its opacity belongs to the surface, while the image behind it already fills every pixel. The renderer keeps the destination alpha unchanged during the transparent pass. Colour still uses premultiplied blending with factors `ONE` and `ONE_MINUS_SRC_ALPHA`.

The original half-float blend sometimes stored alpha as 0.99951171875 on the Intel adapter. This is one representable step below one. It rounded to 255 in the comparison PNGs, but failed the direct layer check. In a ten-view comparison of the same solid-pointer geometry, that value appeared at 979,198 of 9,600,000 main pixels and 111,516 of 5,242,880 mirror atlas pixels. Preserving destination alpha gave exactly one at every pixel. Linear RGB and displayed RGBA matched byte for byte. The normalized fallback kept alpha 255 in both trials and all colour bytes matched there too.

The repeated hardware study matched 775 original PNGs exactly, including 478 colour views, 121 opaque masks, three images at each of 36 mirror positions, 23 fallback images and 45 canopy images. Both scene input files matched their originals byte for byte. The UE comparison uses those same inputs and the same GLB. The local evidence directory retains the earlier software and hardware captures separately.

### Rear canopy motion

At noon the gray rear casting sometimes has nearly the same brightness as the distant background. The original grayscale check missed three of twelve pairs. In the wide browser view, the closed casting averaged RGB (100, 105, 110) against (104, 100, 94) after lift. In the tight UE view, the casting averaged (81, 83, 83) against (63, 81, 101). Grayscale alone loses those differences.

The fixed 35° `crank_head` camera looks at the inboard cheek near the rear joint. The 52° `aft_rocker` looks down on its upper edge. In the closed pose all 441 samples around the projected centre in each view land on the gull gray casting of `TandemCanopy_Clamshell`. Neither camera sees the head on the opposite side. The nearby hardware in study views 11 and owner 33 supports a gray finish. The tandem exterior photographs do not resolve this detail.

The movement check uses the same joint positions and 21 × 21 windows in both renderers. It requires the standard deviation of the full-frame absolute grayscale difference to exceed five codes and at least 220 pixels in the window to differ by six or more. The complete grayscale measurement now runs with the ordinary **Overcast** preset in both renderers, at fixed exposure. The noon run keeps its full-frame grayscale check, reports all original grayscale counts and also requires at least 220 pixels to differ by six codes in the root mean square of the three RGB channel differences. Floating-point subtraction precedes squaring. The following counts are out of 441, in browser / UE order.

| Observation at the joint | Noon gray | Noon RGB | Overcast gray |
|---|---:|---:|---:|
| Tight, 0° to both raised | 441 / 62 | 441 / 441 | 441 / 441 |
| Tight, front raised to both raised | 441 / 62 | 441 / 441 | 441 / 441 |
| Wide, closed position | 69 / 441 | 441 / 441 | 441 / 441 |
| Wide, both at 19° | 412 / 441 | 441 / 441 | 441 / 441 |
| Wide, rear only at 38° | 333 / 400 | 441 / 428 | 441 / 441 |
| Wide, both at 38° | 333 / 400 | 441 / 428 | 441 / 441 |

The additional series contains 15 closed and 29 articulated views per renderer. Measured cameras and the six hood transforms are checked against the original view and motion records. When both hoods are up every triangle has cleared the tight camera. The resulting image matches a separate empty-scene render byte for byte on each renderer under overcast light. Noon retains its original browser sky check. The UE harness uses its project near plane of 1 mm and the browser uses 3 mm. The apertures are well beyond either plane. See `hatch_study.crank` and `hatch_study.diffuse` in `ue5_import_report.json` for the complete counts, projected centres, source hashes and calibration records.

### Mirror coverage

The 36 views produced 2,413,306 tested rays. The first opaque part differed from the BVH result at 10,433 pixels (0.4323%). The worst single view differed at 1.028%, and the largest difference in sky coverage was 0.411 percentage points. In four instructor views a second physical mirror was also in frame. The 14,550 samples belonging to that other aperture are listed separately. They are outside the tested single-mirror denominator.

The trace found 909 part differences more than one angular texel from the expected silhouette and 59 more than two. The largest connected group beyond two contained five pixels. On the reflected leg, the BVH found acrylic at 1,941,287 rays and the browser at 1,948,924. They disagreed at 8,113 pixels. Neither test detected a sheet on the way from the eye to the sampled silver. `surfaces/pupil_check.json` identifies the part pairs, error clusters and glazing for each view. Finite resolution and the approximation of a curved reflector with a shifted camera leave small disagreements at silhouettes and inside the reflection.

`surface_depth.py` separately tested UE reflected depth before reprojection. One sample in each 4 × 4 cell of all 36 off-axis 512 × 512 depth images gives 589,824 rays, including margins unused by the visible mirror. The actual pupil origins matched the geometric estimate to within 0.00021 mm. UE and the BVH each found sky on 429,702 rays, with two disagreements in location. Of the 160,121 common solid hits, five differed by more than 0.10 mm plus 0.105% of axial depth. The largest individual difference was 102.85 mm in `rearL_h0_eye5`. This measures depth selection across the sensor. It leaves final mirror colour and glazing to the separate image comparisons. See `ue/reflection_depth.json` for the distribution in each view.

A separate double-precision projection found all seven samples within 0.000714 texel of a triangle edge. Rounding the projected corners to 1/256 texel for coverage selected the UE surface in every case. Six locations lie outside the portion used for the initial lookup from the mirror, including the 102.85 mm jump at the rear seat edge. At the remaining location, pixel (142, 152) in `frontL_h0_eye0`, the instructor frame and sky compete. The depth choice shifts the final lookup by 0.4862 source pixel.
