# Independent production checks · 49

Three fresh, read-only checks covered the same parked aircraft beginning `e53d495c40` and its two companion clips. Reviewers received separate bounded sets of source references, UE imagery or import evidence without earlier decisions. This is a production record for the owner. The independent Creative Director decision remains open.

## Surface and equipment

The visual reviewer examined flight-line, top, sky and rake views, wing, flap and fin angles, low inner bow, open panel, mirror support, forward sill and shelf. References included 08, Payerne 6147 and 6148 and the single-seat layout.

The reviewer found the pale finish and wing markings continuous, identified both mirrors and the starboard instrument, and noted the relative simplicity of the arch and compass plate. A fine diagonal at the fin legend appeared to terminate short. The shared panel identifies its radio call as 00306. Exterior 49 and tail 01549 read consistently.

**Reconciliation.** The new [grazing view](../F5E-Director-v9/UE/cap_L.png) shows the short diagonal and the [starboard profile](../F5E-Director-v9/UE/side_R_29.png) separates the insignia from the wing. The diagonal is faint, including on the [v8 cap](V8/cap_L.png). The [low oblique](../F5E-Director-v9/UE/shallow_R.png) resolves the case depth, screws, switch and mount. The inner arch remains smooth. The [internal diagnostic](../F5E-Director-v9/UE/bow_close.png) includes the inherited radio-call plate. The panel generator explicitly labels it 00306. We have no period cockpit image establishing the plate carried by 49. Preserve the specified existing panel, and check this legend against airframe-specific records before a dedicated interior build. A radio-call placard and exterior serial alone cannot settle this question.

## Propulsion

The second visual reviewer examined 16 views covering 1.5, 3 and 5 m plus reference 13 and the manual layout. The initial read was a curved passage with a recessed stage. After reading the earlier G1 observation, the reviewer compared the original views and found the short-housing impression gone. The sharp throat outline and small wall shoulders are still visible at selected angles. Their real shape remains uncertain.

**Reconciliation.** In the starboard 3 m axis view, the original directional-only sky produces a black band. At pixel (789,862), the sky treatment reads RGB 0/0/0 and the apron version 51/55/59. Both sessions use the same GLB. Compare [sky](../F5E-Director-v9/UE/inlet_R_3_sky_0.png), [apron](../F5E-Director-v9/UE/apron_R_3_0.png) and [broad fill](../F5E-Director-v9/UE/inlet_R_3_hangar_0.png). The technical and art checks support a lighting dependency. Keep the unassisted sky plates available to the lighting team. The full [camera series](../F5E-Director-v9/F5E-49-Inlets-v9.mp4) covers the combinations absent from the reviewer’s sample.

## Integration

The independent integration reviewer checked the three files in both builds and the review directory, resolved mesh and material bindings, reconstructed resting bounds and contact height, inspected the design eye and compared UE section records. The reviewer also sampled the hood, vane and beam footage and checked both elapsed clocks.

- The three binaries match their own recorded hashes across both rebuilds. The 382 nodes include 129 motion tags and 16 part tags. All 1,455 ordered slots resolved. The 1,446 static sections retained their position and UV associations. The 22,464 tyre triangles across three morph meshes are outside the static audit.
- The 118 s primary clip has 329 channels with 13,489 readbacks at 41 times. The 16 s turn has eight channels with 1,120 at 140 times. Maximum translation error was below 0.000213 mm and quaternion distance below 0.0000008. Hood and vane return to zero. The 45 on/off pairs preserve lamp timing and camera.
- The two 35-cut runs recorded 12,924 and 50,632 increasing source samples. The quarter-speed pass includes a 70.39 ms wall interval at source 7.53265–7.55024 s. This is 17.596 ms on the source clock. The elapsed runs store one witness per cut. The films use a separate 30 Hz sampling path. Neither procedure establishes steady game performance.
- The nominal 1.5 m sill pan varies from 1.465 to 1.538 m to its fixed aim. The 1.5 m vane replay is locked. Several surface cuts move the camera or key around a held pose. These are identified by the [time index](../F5E-Director-v9/CHAPTERS.md).

**Limit of the conclusion.** The driver samples GLB animation into the UE editor. Native animation-player behaviour, packaged performance, physics, headset response and runtime rendering remain untested. No acceptance, optimization or production receipt follows from these checks.
