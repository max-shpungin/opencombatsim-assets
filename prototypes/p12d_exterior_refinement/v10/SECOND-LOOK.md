# 01549  /  Second look

**Production checkpoint. Creative Director decision pending.** The three independent visual reviewers and the separate integration reviewer found the candidate ready to examine, with qualifications. The review does not advance the queue.

## Compare the evidence

1. Start with [49 in profile](Comparisons/01-side.jpg), [5272 at an oblique angle](Comparisons/02-oblique.jpg) and [the transverse and plan drawings](Comparisons/03-section.jpg). See [fit inputs and residuals](Comparisons/landmarks.json). The profile carries more weight than the oblique for longitudinal position.
2. Check [tail and engine bay](Comparisons/04-tail.jpg), [wing and underside](Comparisons/05-underside.jpg) and [gun deck and cockpit](Comparisons/06-nose.jpg). The [reference register](../../../SOURCES.md) includes the original brake spread, manuals and installation photographs. Use [the assembly register](../../../PANELS.md) for the status of P01 through P10 and service callouts.
3. Compare matched v9 on the left and v10 on the right. The [earlier full-size stills](V9/) use the same filenames as [the candidate](../F5E-Director-v10/UE/). All 270 matched cameras, times, light rigs, fields of view and dimensions were checked before assembly.

| Area | Matched sheets |
|---|---|
| Geometry | [Intake and light](Comparisons/07-entry.jpg) · [Fin, aft skins and lid](Comparisons/08-aft.jpg) · [Brakes, doors and starter](Comparisons/09-mechanics.jpg) |
| Construction and paint | [Four roots](Comparisons/10-root.jpg) · [Wing and gear](Comparisons/11-skin.jpg) · [Surface response](Comparisons/12-colour.jpg) · [Service and exhaust](Comparisons/13-access.jpg) |
| Installation | [Cockpit](Comparisons/14-cabin.jpg) · [Position lights](Comparisons/15-light.jpg) · [Overall regression](Comparisons/16-wide.jpg) |

[Production QA](../../../QA.md) records the scope of each blind review and retest, preserved work, measurement methods and evidence limits. The [motion index](../F5E-Director-v10/TIME-INDEX.md) gives the exact times for both playback rates. Use the fixed-camera compressor chapter to separate rotor travel from parallax. The closed chute end face, exact auxiliary leaf count and unseen service schedule are still historical uncertainties. The paint and lens response are open to visual judgement.

## Technical record

- [Export identity and deltas](Technical/identity.json), [geometry and stream audit](Technical/streams.json), [page assignments and normal tests](Technical/surface.json)
- [UE editor run](Technical/UE/run.json), [transforms and bindings](Technical/UE/check.json), [UV readback](Technical/UE/uv_precision.json), [triangle and corner comparison](Technical/UE/render_mesh.json), [pose readback](Technical/UE/readback.json)
- [Clearance sweeps](Technical/sweep.json), [bow, inlet and vane](Technical/fit.json), [ground travel](Technical/tyre.json), [motion clocks](Technical/replay.json), [decode comparison](Technical/Decode/rates.json)
- [Reference digests](Technical/reference-digests.json), [candidate iterations](Iterations/), [production record](../../../production_review.json), [reproduction](../../../README.md), [archived source](Source/)

The adjacent Director package stands alone. Keep this local comparison directory with the repository for access to the original reference library. Archived source paths assume the original v10 location. The SHA-256 manifests seal the actual packet contents, including copies of the production notes.
