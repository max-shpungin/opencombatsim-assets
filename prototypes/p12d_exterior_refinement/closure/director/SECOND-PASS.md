# Second pass · challenges to resolve

Read after noting your independent first impression. These are challenges for review. Record whether you confirm, dismiss or need another view for each.

## Visual risks

1. **Canopy reflections and cockpit depth.** In [glance](UE/glance.png) the crown almost disappears into the background and the tint compresses the contrast between sight and seat. High confidence in the appearance, uncertain cause. Check a slow nose-to-port orbit at eye level with a broad light source reflected in the crown. A clean travelling reflection would point to presentation. A kink, flat patch or sudden loss of reflection warrants checking the glass surface and normals.
2. **Weathering and markings.** In [deflected](UE/deflected.png) and [rear](UE/rear.png), broad mottling repeats across the wing while the insignia looks much cleaner. Medium confidence. Look inboard from 5 m in crosslight. Check whether dirt follows panel joints, airflow and service access. Judge how convincingly markings sit in the same finish.
3. **Main gear and bay.** The tyre shoulder can look faceted. The [door interior](UE/main.png) loses relief in shade and the [well return](UE/bay_aft.png) is slightly paler than the belly. Compare daylight at axle height from both sides with photo 12. Decide whether silhouette, edge construction or lighting dominates. Medium confidence.
4. **Close seams.** Check the [rear seal](UE/seal_right.png) for daylight during closure, the [chute bedding](UE/cap_side.png) for a thin line ahead of the latch, the [inlet](UE/liner.png) for a hard darkness boundary and the [exhaust jacket](UE/pipes_skin.png) for stretched seams. Separate rubber, shadow and true holes by moving the camera.

## Motion limitations to decide

| Priority to check | Visible behaviour | Decision or retest |
| --- | --- | --- |
| Ground-level close-up | At [6 s](Motion/starter.png) the starter door opens over a solid dark backing. The hinge line is approximated. | Inspect from aft and below. Decide whether an actual recessed opening and interior surfaces are required before LOD baking. |
| Hook release | At [42 s](Motion/hook.png) the shoe reaches the tyre plane. The arm passes the fixed uplock. There is no animated release, load response, runway interaction or rebound. | Scrub the first and last 0.5 s of travel beneath the saddle. Judge the release and the [root pivot](Motion/hinge.png) independently. The angle is a visual stop determined from the shoe and tyre geometry. |
| Gear sequencing | Rotation, folding knees, staged doors and nose hike are visible. Wheels spin on a stationary aircraft. There is no taxi steering, rolling-distance coupling, loaded tyre deformation or landing compression cycle. | Inspect the [half-folded legs](Motion/swing.png), tight wheel and brake interfaces, door edges and [hike](Motion/nose.png). Record any visible penetration, sliding pivot or timing that disguises poor fit. |
| Engine, probes and controls | Rotor speed, independent nozzle timing, vane motion and all cycle rates are illustrative. Mechanical mating surfaces overlap at bearings and within the modelled brake and compressor assemblies. | Look down the intake and across the exhausts. Check for exposed interpenetration, apparent reversal, aliasing or light leaks. Evaluate control gaps at full travel. |
| Fixed equipment and effects | The chute housing stays shut. There is no cloth deployment, firing effect, gun purge cycle, emergency canopy release or lamp sequence. Empty stores stations and the pilot socket remain fixed. | Flag any missing exterior mechanism needed for the marquee experience. Record simulation, lighting and effects requests separately from source geometry. |

## What has been verified

The parked GLB is `f4ac2f57`. The motion copy is `bd6f2ae6`. Both retain 262,682 triangles and 14 embedded images. Seven subassemblies have been separated for review. Every nonzero-travel or solved motion definition is represented, along with the stays, hike stages, root stance and secondary moving parts. These added transforms are local to the review copy.

The 46-second clip has 129 animated nodes and 138 channels. The Blender reimport check sampled all 1,381 frames at 30 fps including both endpoints. It checked the full sweep of 105 direct joints and the alignment of the solved linkages. The two canopy stays use continuous orientation through vertical. The hook ground-contact retest covered 841 time samples. See [playback measurements](motion_review.json).

UE 5.9 editor captures use inspection source `1a058703`. The ten inherited tangent diagnostics and the two seat tangents that varied across source rebuilds warrant rechecking when baking the runtime LODs. The editor pose evidence does not establish in-engine playback of this clip. Shader response, sound, live actuation, packaged performance and VR remain unverified.

**Next recommended work if accepted** — P-12e, Persistent / High, four exterior LODs from the reviewed source. Preserve silhouette, part IDs, joint clearances, seven stations and the pilot socket. Use the motion copy as inspection evidence only.
