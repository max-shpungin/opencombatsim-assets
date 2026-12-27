---
name: aircraft-texturing
description: Create and verify original OpenCombatSim cockpit and exterior PBR surfaces, legible markings, material response and wear. Use for UVs, native KTX2 maps, decals, canopy glass and lighting-dependent defects.
metadata:
  version: "1.1.0"
---

# Aircraft texturing

Work in the selected task against [ASSET_CONTRACTS.md](../../../ASSET_CONTRACTS.md), [ART_DIRECTION.md](../../../ART_DIRECTION.md) and the approved study and budget. Run the [history brief](../../../tools/asset_quality/WORKFLOW.md) first. Keep missing evidence and inferred markings visible in the handoff. Build every pixel from clean-room sources.

## Map the actual part

1. Confirm the final topology, tangent splits and material IDs. Inspect the same exported assembly in neutral clay and paint. Return shape and attachment failures to modeling before adjusting textures.
2. Measure glyph height, stroke width, local texel density and padding in the decoded native maps. Inspect the target view at native resolution and the next relevant mip. Use a chart or detachable marking layer with enough space where main-skin mapping cannot resolve text. Protect handed text and symbols from mirroring.
3. For planar plates, fit a single affine UV transform in the actual face plane and inspect residuals, texel-scale changes and derivatives across triangles. When an X or radial wedge appears, compare clay, base color, ambient occlusion, roughness, tangent normals and changing illumination. Check mip padding, bake coverage and light fittings separately. An evenly spaced circular UV ring on a long rectangular cap can distort a gradient. A flat normal map alone cannot exclude that fault.
4. For annular optics, check closure of positions, UVs, shading normals and tangents across the wrap. Use a continuous projection where appropriate. Inspect the native compressed maps in Unreal. On unbroken bowls register a [near-normal seam check](../../../tools/asset_quality/WORKFLOW.md#optical-surfaces) and compare the unmodified failure, a corrected capture and an oblique light. Check the mounted counterpart.
5. Project panel lines and stencil bounds onto the assembled surface. Trace closed contours, shared borders, clipped strokes and both ends of each run. Classify intended terminations against doors, chart edges and neighboring seams. Check both sides after compression and after any remesh. Check whether a nearby fitting cuts into an otherwise intact map.

## Match the environment

For a cockpit, check every seat at eye, lean and close range. Inspect powered and unpowered lighting, emissive atlas isolation, switch state, reflections at low incidence, glass depth, instrument contrast and the smallest operational strokes. Compare corresponding front and rear stations separately. Apply wear at real contact points and preserve important cues in low light.

For an exterior, inspect both flanks, upper and lower surfaces, grazing light and a differently lit quarter at the agreed distance. Separate metal jackets, painted skin, dielectric caps, rubber, recessed bays and glazing through material response. Check scale and direction of fasteners, heat staining and service wear against the references. Exercise replaceable identities with and without the mask when required. Look for rectangular backing, incorrect alpha, doubled labels and reversed numbers. Check the correct maps on every required LOD.

## Verify the export

Use the prescribed texture encoding, color space and channel orientation. Validate the native map files, their material slots and the actual UE imports through `$inspect-unreal`. Compare the portable packet against the native export for geometry, assignment and orientation. Disclose resolution differences. A viewer exposure discrepancy alone does not justify editing the shipping asset.

Report the exact texture and geometry digests, player distance, light and affected channel. Supply same-pose comparison evidence, including negative controls where a diagnostic changed. Return recurring failures and detector false positives to the task's log writer. Leave independent grading to the reviewer.
