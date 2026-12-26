# P-12e · F-5E LOD0 · Review checkpoint

Branch `proto/p-12e` · 25 December 2026 · [Visual review](../NEXT.md)

| Product | SHA-256 |
| --- | --- |
| Previous reduced | `c53466429bb829a2b6d19db86b04bfa417ac5bcef67706bad270af4c98911caf` |
| New reduced | `bcccc792e9e4beb71995d1f67865e1993bc6da77beae174bf28d2688feb85343` |
| Editor binding | `b7e0defc13834be19088ceb359d1a3fab58937b341809eb782fe8ff1de8e9b73` |
| Standalone | `e4a7e8e2680981f6f9bd6db67d970247a36d936d7c5672e07a649ea06270da32` |

The reviewed inputs live in `lod0`. [layout60.py](lod0/layout60.py) lays out the revised panel lines on the fixed lower surfaces and [build60.py](lod0/build60.py) recomputes tangents. The new candidate reuses the complete set of formed meshes and maps. Neither the control tree nor the fitted surfaces changed.

Run from the assets repository root with the P-12e prerequisites and prior local review archives in place.

```powershell
$study = 'prototypes/p12e_f5e_exterior_lods/_renders/l0r7/panels60'
python -B "$study/methods/check60.py"
```

This checks the snapshot, paired UE evidence, control and material identity, reduced and standalone geometry, decoded texture bytes and the positions of the installed seams. A separate `python -B "$study/methods/stage60.py"` creates a fresh replay folder. It rebuilds the previous model first, verifies its products, regenerates this candidate and compares every entry in [repeat.json](../evidence/repeat.json). The recorded [replay](../evidence/replay.log) passed. Temporary replays can be discarded.

The control, motion and SDK checks are retained under `lod0/temp`. The previous review and this inspection remain separate. No adoption or completion receipt. Wait for Max's visual review before any further changes. No new Track A decision.
