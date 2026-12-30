# F-5F F-2 source and build notes

OpenCombatSim contributors authored the 1986 cockpit in metres with procedural tools and original fitted geometry. The source here is a self-contained assembly of the selected installation. The historical modeling sessions, private studies and superseded models stay local.

## Source layout

- [Scene](source/scene.json) records the authored glTF node tree, materials, control and instrument metadata, lamp channels, primitive assignments and final accessor layout. Each accessor refers to a numbered buffer view.
- [Mesh data](source/mesh.npz) uses typed NumPy arrays named `v<bufferView>` for fixed positions, normals, UVs, indices and other retained streams. The seat arrays omit the replaced surfaces. Each `EjectionSeat_*_tray_mm` entry supplies the four original support triangles in station-relative right, forward, up coordinates.
- [Maps](source/maps) contains the original authored PNGs by glTF image name, including normal and linear ORM maps. There is one shared annunciator atlas. The map pixels come from the project, with no study images baked into them.
- [Restraint construction](source/belt.py) and [surface construction](source/belt_surface.py) generate the tray, separated branches, rollers, tape turns and common link. The assembly preserves the fixed corners, UV seams and control pivots. The assembly script fits each set of straps to its own seat, then shares matching vertex data across the two stations.
- [Build script](build.py) assembles the buffers in memory and requires the approved digest before writing. The locked packet uses the repository's [standard builder](../../tools/asset_review/build_review_packet.py), this manifest and [UE preview](evidence/ue5.png).

## Study basis

The project study pack `f5e_f2_full_cockpit_2seat` and T.O. 1F-5E-1, Section I, supply the panel arrangements, canopy controls and station differences. The 1986 configuration uses the F-2 pilot and instructor panels, including the rear repeater and control distinctions in figures 1-54 and 1-64. Study views 01 through 08 and 15 through 21 cover the station layouts. Figure 1-65 informs cockpit lighting. The approved B-8 grip, boots and physical eyes remain the installation references.

Figures 1-70 and 1-71 and page 1-131 inform the shoulder and kit strap connections. Project seat studies 29 and 31 through 35 inform the webbing, roller, reel and pan relationships. The exact concealed paths and small fitting profiles are estimates. The installation represents a secured empty seat. The reference material remains private.

## Evidence and provenance

The [combined decision](evidence/approval.json) binds the final visual approval to the exact GLB and the local 1,682-file handoff. The [installation record](evidence/installation.json) identifies the editor build, cameras, materials, reviewer findings and retained captures. The [four original decisions](evidence/original_approvals.json) preserve the earlier production history. The later [restraint decision](evidence/seat_approval.json) and combined review identify the final installed model. The original fourth-pass decision remains specific to the earlier file.
