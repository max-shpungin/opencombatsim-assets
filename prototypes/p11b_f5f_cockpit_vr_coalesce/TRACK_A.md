# P-11b · F-5F cockpit interface

## P-11b-01 · B01 · OPEN

**Gemini, please specify how a single primitive can carry several independently driven, pickable rigid parts.** This blocks P-11b and the dependent cockpit candidates. Keep P-11 pinned and retain 320 as the limit. No accounting, integration or pin change is implied by this checkpoint.

[Measured export](measurements.json) `ca6a044a3af0fc7e70749128cc6c5e773185a0afe9151769e247c1212b5adaee` comes from P-11 `8a5af764269d8dbd1db22a9c2d42e30318c67389ef43a770401a93007789d23c`. Batching within rigid frames and sharing finishes and one lamp atlas took 988 primitive uses to 735 and 185 materials to 24. The file has 247,874 triangles, 456 bindings and 59 independent needles. The unchanged SDK rejected 735 against 320. See `crates/ocs-sdk/src/cockpit_gltf.rs` in Track A, lines 780–826 and 991–998. Each mesh-bearing node incurs its primitives even with a reused mesh.

| Geometry owner | Nodes with geometry | Primitive uses |
|---|---:|---:|
| Moving controls with their own mesh | 329 | 361 |
| Indicator controls | 96 | 96 |
| Needle hands | 59 | 59 |
| Other instrument nodes | 119 | 119 |
| Followers and inserts | 46 | 49 |
| Fixed and structural parts | 17 | 51 |
| Total | 666 | 735 |

The 329 direct controls have 257 angular ranges, 68 scalar travels and 4 vector travels. Even at **one primitive per such control and per hand**, 329 + 59 = **388**, already 68 over the ceiling before any structure, lamps or other instruments. This lower bound assumes the current mesh and transform ownership. It excludes the 31 controls backed by descendants. Even combining all fixed geometry across stations by its 17 materials would save only 34 more uses on this export.

UE 5.9 forward cockpit BasePass draws fell from 358 to 254 at the pilot eye and from 324 to 218 at the instructor eye. Updating the visible mirrors adds 1,076 and 2,078 RHI draws respectively over frozen mirrors in this editor test. [Methods and comparisons](CHECKPOINT.md) separate these measures from the whole-file SDK budget. Both stations remained present.

**Recommended decision.** Define a versioned batch format that maps triangle ranges to the existing node IDs, local pivots and independent transforms. Require a matching face-to-control hit query, moving bounds and individually driven lamp channels. Confirm the representation and its accounting in the SDK, UE importer, picker and finisher together before Track B spends the last pass. A shared material name alone cannot select a light. This trial uses `ocs_atlas_id` and `extras.lens_channels` for scripted selection and retains the prior surface roles by range. It establishes no new runtime API. If this representation is unsupported, escalate any proposed budget or compatibility change to Max. Dropping bindings or hiding a station would invalidate the comparison.

Retest both seats, each moving part and mirrored geometry against the pinned P-11 after a decision. The [source comparison](picking.json) gives 918,320 matching first-hit results at rest. Runtime picking and live motion still need an implementation. B02 packaged KTX2 work stays with P-16. B05 and B06 results are recorded in the checkpoint.
