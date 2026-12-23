# P-12d-01 · Gun gas deflector state

**OPEN · Gemini · P-12e, P-13 and live UE integration**

Max requested separate moving doors ahead of the visible barrels. The [owner follow-up](deflectors/README.md) supersedes the earlier recessed muzzle interpretation. The 1980 manual, trigger table item 7 and Fig. 1-33 distinguish a prepared state from firing. With the guns enabled the doors can open on the first detent. Camera-only operation must not raise them. The separate purge doors underneath are outside this review.

The F-5E source tested in UE has two exterior nodes, `GunGasDeflector_L` and `GunGasDeflector_R`, provisionally named in `ocs_part` with mirrored local axes in `ocs_motion`. The shared group is `GunGasDeflectors`. The review export plays a deliberately slow illustrative clip. It has no electrical, hydraulic or weapons logic. The P-06 pin, SDK and sibling repo are untouched.

**Decision requested.** Confirm the part keys and the source of a normalized visual deployment state available before and during actual firing and on reset. I recommend a single simulation-owned state driving the two local rotations. Keep the sign in each axis. The audio firing flag alone cannot describe preparation. Confirm the separate tandem installation before P-13. No flight timing, engineering angles or runtime acceptance inferred from these views.
