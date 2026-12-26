# P-12e · F-5E LOD0 geometry decision · 25 December 2026

Max agreed to retain the revised inlet and shoulder geometry of **1986 IHQ F-5E `72fbe1625439`** on `proto/p-12e`. Use this shape for any further work. This resolves the width question in the [frozen review](_renders/l0r6d/review-72fbe1625439-d02b0e50db/REVIEW.md). The task-root `65940f9f5030` and the comparison baseline `ed0a8a648e65` are historical.

[Open the standalone inspection GLB](_renders/exports/F-5E-1986-IHQ-LOD0-72fbe1625439-Inspection.glb) · [Overhead](_renders/l0r6d/review-72fbe1625439-d02b0e50db/output/Plate-01.png) · [Photo comparison](_renders/l0r6d/review-72fbe1625439-d02b0e50db/output/Plate-02.png) · [Upper inlet join](_renders/l0r6d/review-72fbe1625439-d02b0e50db/output/Plate-04.png)

## Geometry to preserve

Use **1.9845 m across both inlet fairings** at model station 6.956 m for this revision. Preserve the local shoulder width, the narrower waist at station 9.401 m and the return through the auxiliary doors. Each complete door bank and its eight hinges moved 48.828125 mm outward. Keep the outer roof smooth above the recessed connector, the swept lower lip, the existing nose and overall scale, and both aft receiver fairings. These dimensions describe the [measured model](_renders/l0r6d/review-72fbe1625439-d02b0e50db/evidence/both-sides.json). The reference photograph establishes proportions.

The shared [exterior control inventory](../../reference_docs/visual_refs/packs/f5e_f2_exterior_stores/CONTROL_INVENTORY.md) still specifies about 1.76 m with a 1.90 m ceiling. Carry the agreed local width into a separate update on main before production acceptance. Leave the read-only source pack and archived reviews intact.

## Exact files

| File | SHA-256 |
| --- | --- |
| [Reduced LOD0](_renders/l0r6d/review-72fbe1625439-d02b0e50db/runtime/f5e_exterior_lod0.glb) with [20 external maps](_renders/l0r6d/review-72fbe1625439-d02b0e50db/runtime/maps/) | `72fbe1625439a86495224fc50aab411276c55f8c95111b888fb74c12c5255a23` |
| [Standalone animated inspection](_renders/l0r6d/review-72fbe1625439-d02b0e50db/F-5E-1986-IHQ-LOD0-Inspection.glb) with 20 embedded PNGs | `d02b0e50db7f4f38743cee29d1609ea57ce3d6fcd6c1fb1aae76c2323e086cfa` |
| [Archive register](_renders/l0r6d/review-72fbe1625439-d02b0e50db/snapshot.json) including generator, maps and evidence | `785d2b53c4c719a597cb40776fff938c85f4b66a0f37c7bb4bd47d47f3ba5f6e` |

The inspection file shares the reduced mesh and adds decoded textures and three playback clips. Preserve the local archive under `_renders` during cleanup. Git ignores that directory. From the repository root, verify the saved files before resuming.

```powershell
$d = 'prototypes/p12e_f5e_exterior_lods/_renders'
$r = "$d/l0r6d/review-72fbe1625439-d02b0e50db"
if ((Get-FileHash -LiteralPath "$r/snapshot.json").Hash -ne '785d2b53c4c719a597cb40776fff938c85f4b66a0f37c7bb4bd47d47f3ba5f6e') { throw 'Archive register changed' }
if ((Get-FileHash -LiteralPath "$d/exports/F-5E-1986-IHQ-LOD0-72fbe1625439-Inspection.glb").Hash -ne 'd02b0e50db7f4f38743cee29d1609ea57ce3d6fcd6c1fb1aae76c2323e086cfa') { throw 'Inspection copy changed' }
python -B "$r/verify_review.py" --baseline --decode
if ($LASTEXITCODE) { throw 'Check the saved review before continuing' }
```

**Hold in pass 2 for Max’s inspection.** This decision covers geometry only. Complete LOD0 and map sign-off, lower levels and integration remain pending. For further checks, [resume P-12e](_renders/l0r6d/review-72fbe1625439-d02b0e50db/REPRODUCE.md) from a copy of this revision in Persistent mode with High effort to preserve the fitted joints and registration.
