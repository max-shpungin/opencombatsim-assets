# P-12e · F-5E exterior · Pass 3 of 3

**26 December 2026 UTC · `proto/p-12e` · Max approved the four-level F-5E exterior.** The [approval record](APPROVAL.json) identifies the four GLBs, 20 shared maps and transition settings at `6e063f5ba59ffa70de0401178c60b7748c37bc3e`. It also records the exact Blender inspection, two UE videos and 14 comparison images in the review folder. No further visual decision is pending on these bytes.

**The slice is open.** The required completion check rejects the approved master’s four joint-driven flaps. There is no receipt or runtime adoption.

[Local review guide](_renders/pass3/review/Review.md) · [Transitions](_renders/pass3/review/Transitions.mp4) · [Articulation](_renders/pass3/review/Articulation.mp4) · [Overhead lineup](evidence/lineup.png) · [Reproduction](REPRODUCE.md) · [Review and hashes](production_review.json)

## Required next action

**[P-12e-02](TRACK_A.md) is open.** The ordinary finisher exits 4. Its specification audit follows meshes and their children. The four named flap nodes on Max’s approved LOD0 drive indexed triangles via skin 0 on `Batch_joint`. Each leading flap owns 740 triangles and each trailing flap owns 696. [Native UE views](_renders/pass3/review/Flaps-LOD0.png) and [measurements](evidence/flaps.json) confirm −24° leading, +20° trailing and 0° on reset at all four levels. The integration reviewer independently reproduced both the geometry counts and the four errors.

Preserve all four approved levels and their maps. Track A already plans to resolve the flap bones in W3-18a under P-12e-01. Reconcile the repository’s geometry check separately on main. After that decision, resume **P-12e · Persistent, High** on this branch. Check the [approved set](APPROVAL.json) and repeat the normal dry run. Only a genuine pass permits the local finisher. No additional modeling pass, pin, merge, push or P-13 is authorized by this record.

```powershell
$p = 'prototypes/p12e_f5e_exterior_lods'
python -B "$p/lods/approved.py" --check "$p"
python -B tools/proto/finish_task.py --id P-12e --summary "Built the three F-5E exterior levels from approved LOD0 bcccc792e9e4 and retained all twenty maps. UE 5.9 editor tests verified the moving controls, seven clearance gauges and both directions of each switch. Native KTX2 integration remains with Track A under B02." --dry-run
```

## Reviewed files

| File | SHA-256 prefix | Triangles / cap | UE sections / cap | Screen size | Change at 60° HFOV |
| --- | --- | ---: | ---: | ---: | ---: |
| [LOD0](f5e_exterior_lod0.glb) | `bcccc792e9e4` | 149,982 / 150,000 | 54 / 55 | 1.000 | Nearest |
| [LOD1](f5e_exterior_lod1.glb) | `01a2b63700a6` | 39,038 / 45,000 | 18 / 32 | 0.570 | 46.11 m |
| [LOD2](f5e_exterior_lod2.glb) | `83ee366313be` | 14,485 / 15,000 | 15 / 16 | 0.205 | 128.22 m |
| [LOD3](f5e_exterior_lod3.glb) | `47f1c7bebaf9` | 3,986 / 4,000 | 8 / 8 | 0.066 | 398.25 m |

The [manifest](asset_manifest.toml) and all four GLBs share [20 approved maps](maps/). The sibling SDK passes with headroom warnings on levels 0, 2 and 3. The Python reducer rebuilt the exact three lower GLBs under both Blender and standalone Python. The old task-root files were backed up in the [pre-install index](_renders/pass3/pre-install/index.json) before replacement. [LOD_PRODUCTION.md](LOD_PRODUCTION.md) records the starting state.

## UE editor review

- The two visual reviewers and the separate integration reviewer accepted corrected freeze `bcf6d63dce7d`. Retests confirmed the LOD2 probe and both rail adapters. The LOD3 adapters sit inside the open wing outline with visible continuity only. Hinge gaps are coarse at forced close range.
- At 1920 × 1080, 60° horizontal FOV and 100% render scale, the inspection script selected among four imports using the manifest and the same parked bounds. All three changes occurred once each way on each import path. The minimum projected overlap across seven matched views was 99.12%, 98.87% and 96.33%. [Full measurements](evidence/inspection.json) include five-metre inspection and 50, 300 and 2,000 m views.
- Both import paths returned 107 poses per level. The seven amber P-12c volumes are clearance gauges. Separate Blender sweeps found no contact in 7,668,245 selected part-pair tests. Actual stores, weapon release, a live loader, packaged performance and headset behavior remain untested.
- B02 remains open. Native UE Interchange bound no external KTX2 maps. Decoded controls use identical geometry and approved top mips with Unreal-generated lower mips. All 251 stored mips were verified independently. Shared compressed texture payload is 324,709,568 bytes. Track A owns external binding, accounting, part resolution and individual markings under [P-12e-01](TRACK_A.md).
- The [locked packet](review_packet.html) contains the correct files and fits the 20 MiB cap with 147,711 bytes spare. It stops on a folding gear brace before drawing the aircraft. [B02](TRACK_A.md#b02-and-runtime-limits) records the failure. The approval refers to the Blender and UE review set.

## LOD0 approval and history

Max first approved [LOD0 and the maps](approved-lod0/APPROVAL.json) at `b2b672a728ce216ad6eb19f6eefb3e4e45b6eff5`. His instruction to begin pass 3 superseded the earlier pause. The [four-level approval](APPROVAL.json) extends that decision without changing the original record or its 21 files. The [prior checkpoint](_renders/pass3/pre-install/CHECKPOINT.md), [frozen review](_renders/l0r7/panels60/verified/CHECKPOINT.md) and [sources](SOURCES.md) preserve the history.

| Approved identity or evidence | SHA-256 |
| --- | --- |
| LOD0 runtime GLB | `bcccc792e9e4beb71995d1f67865e1993bc6da77beae174bf28d2688feb85343` |
| [Standalone inspection GLB](_renders/exports/F-5E-1986-IHQ-LOD0-bcccc792e9e4-Inspection.glb), verified against Max’s BMS copy | `e4a7e8e2680981f6f9bd6db67d970247a36d936d7c5672e07a649ea06270da32` |
| [Frozen source and review snapshot](_renders/l0r7/panels60/verified/snapshot.json) · 813 entries | `201dfc5d3d0eb9bdaec314456e921d215bfeffbf42e8e96b2725f3fc711d2a11` |
| Approval record | `91a31f6414039247dbd2e5e0cbebd3c1851e8a6aecb954206c16036b875accd4` |
