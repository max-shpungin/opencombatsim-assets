# First family milestone · 1986 F-5E and F-5F

**Follow the next ready entry in [the queue](queue.toml). Stop after one slice.** Max rejected the P-11c grip. The next task is `f5f-b8-grip-rebuild`. Stop at the [owner review](#grip-approval-before-integration) before fitting the new grip to any cockpit. Keep other variants, livery packs, unrelated inventory expansion and browser feature work outside this milestone.

## Shared schedule

Track A froze the browser client at W3-8g for smoke tests. From W3-18 onward, all 3D integration goes through `OpenCombatSimUE5` (UE 5.9). Track B retains the locked offline packet as a secondary portability check. `ue5-packaged-ktx2-loader` (`P-16`) will verify packaged loading separately. Cockpit and exterior slices proceed before `ue5-packaged-ktx2-loader`.

Read the [decision ledger](DECISIONS.md), [exterior playbook](EXTERIOR_PLAYBOOK.md) (for exterior tasks), and the latest `../ocs-local/docs/TRACK_B_REPLIES.md`, especially B01, B02, B04, B05, B06 and P-12e-01. Keep the historical cockpit and exterior pins intact through early UE integration until `f5-family-fit` verifies the four candidates and Track A adopts the exact reviewed files.

| Slice (`legacy_id`) | Status & what it hands to the next session |
|---|---|
| `ue5-f5-baseline` (`P-UE1`) | `f041307` · `baseline.json` records the unchanged UE 5.9 baseline, import limits and visibility measurements. |
| `f5-cockpit-audit` (`P-11a`) | `520e1cc` · `cockpit_audit.json` identifies protected controls and datums, visual corrections and single-seat reuse. |
| `f5-exterior-audit` (`P-12-audit`) | `386a126` · `exterior_audit.json` reconciles the starter F-5E kits against the `probe-f5e-exterior-proxy` runtime fixture. |
| `f5e-exterior-assembly` (`P-12c`) | `eeaf8cb` · Reproducible F-5E assembly source, interface and fit checks. |
| `f5e-exterior-refinement` (`P-12d`) | `c76a395` (`preserve/p12d-v10` `d4cf2ac`) · Targeted exterior source refinements with matched UE evidence. |
| `f5e-exterior` (`P-12e`) | `70e69c5` (`preserve/f5e-lod0-generator`) · Finished 1986 IHQ single-seat F-5E four-level exterior candidate (`LOD0..LOD3`, `bcccc792e9e4` `LOD0` + 20 shared KTX2 maps). |
| `f5f-cockpit-batch` (`P-11b`) | `e9cd8fa` · Technical F-5F cockpit with both stations, shared lamp atlas and switchable radar hood. |
| `f5f-cockpit-polish` (`P-11c`) | `bf38410` · Preserve the cockpit and compass correction as the starting point. Max rejected the grip after the receipt. |
| `f5f-b8-grip-rebuild` | **Next** · Standalone B-8 master for Max's review. After approval, install in both seats and deliver the replacement tandem candidate. |
| `f5e-cockpit` (`P-11s`) | **Pending** · Use the approved `f5f-b8-grip-rebuild` master for the single-seat station. Validate E-specific equipment and the closed rear bulkhead. |
| `f5f-exterior` (`P-13`) | **Pending** · Two-seat 1986 IHQ F-5F shark-nose exterior candidate (`LOD0..LOD3`) reusing the approved `f5e-exterior` common kit, verified tandem differences, and the remodeled OTTO B-8 grip for its passive canopy interior. |
| `f5-family-fit` (`P-11d`) | **Pending** · Independent family acceptance of `f5e-cockpit + f5e-exterior` and `f5f-b8-grip-rebuild + f5f-exterior` together (including through-the-canopy passive grip continuity check). |

## Grip approval before integration

1. Build one standalone `b8_grip.glb` from a new cage or sculpt. Use the six OTTO photos and exploded drawing in the queue's `owner_study`. Use P-11c only for mounting dimensions, control requirements and the surrounding assembly. Preserve the fabric boot, base, shaft, pivot and installation.
2. Freeze the isolated master. Show Max matching views of the control side, palm, thumb, trigger profile and both three-quarter angles. Keep the source, SHA-256, views and pending decision in the task checkpoint. **Stop and wait for Max's explicit approval before putting the grip in either cockpit.** An independent review or the old P-11c receipt cannot authorize installation.
3. On approval, record Max's decision against those bytes as specified in [the delivery contract](ASSET_CONTRACTS.md). If the master changes, show the replacement and wait for new approval. Resume the same slice for installation in both F-5F seats, seated UE review and the full validation suite. Only its completed receipt releases `f5e-cockpit`.

## `f5f-cockpit-batch` · Technical cockpit checks

- Use the `f5-cockpit-audit` protected inventory and compare both stations with `ue5-f5-baseline`. Preserve the approved shape, all 456 bindings (including 31 backed by descendants), picking bounds, travel, clearances and 59 needles. The approved mounting hardware remains fixed through the B-8 rebuild.
- Follow [B01](DECISIONS.md#b01--cockpit-geometry-and-control-bindings) (`cockpit_gltf` `v2`: `<= 800` total prims, `<= 96` static prims, `<= 24` materials, 1 shared emissive lamp atlas with `ocs_atlas_id` <-> `extras.lens_channels` bijection; set `max_primitives = 800` in `asset_manifest.toml`). Keep canopy hardware, rails and sills visible from both seats and in mirrors. Report whole-file totals separately from visible draws.
- Apply the [B05 rear control and lamp checks](DECISIONS.md#b05--f-5ef-displays-and-rear-controls), including both paired dogfight indications. Preserve the pilot radar hood (`E3_RubberHood`) as a separately switchable part through batching and verify the hood-off 2D monitor default per [B06](DECISIONS.md#b06--monitor-play-and-cockpit-visibility).
- Check the GLB and locked packet sizes early. Label any diagnostic PNG maps used in the editor. Route texture or packet conflicts through [B02](DECISIONS.md#b02--textures-and-packaging).

## Exterior motion, passive cockpit inserts and attachments

Track A accepted `P-12-audit-01`, `P-12-audit-02`, `P-12d-01` and `P-12e-01` under B04. Use these checks alongside [EXTERIOR_PLAYBOOK.md](EXTERIOR_PLAYBOOK.md) and `tools/proto/verify_exterior.py` for `f5f-exterior` and `f5-family-fit`. Preserve the historical `probe-f5e-exterior-proxy` regression tests.

- Rotate `stabilator_l` and `stabilator_r` once each about the shared hinge. Leave `TailplanePivot` unrotated. Negative angles raise the trailing edge. Verify both world rotations at rest, intermediate travel, full travel and reset over −17° to +5° for the E and −20° to +5° for the F.
- Check candidate nose stow at 94°, main travel at 107°, clearances and the six-leaf door schedule in both directions. Verify all seven authored station frames loaded and unloaded at each delivered LOD.
- Preserve independent left and right aileron angles, physical speedbrake degrees, gun gas deflector (`GunGasDeflector_L` only on single-gun F-5F vs. L/R on twin-gun F-5E), and one grouped nozzle aperture per engine. Track A supplies the primary Rust states. UE solves the linked doors and rigid cylinder/sliding rod motion. Check pin alignment through full travel.
- The F-5E exterior's passive `StationView_GripInk` comes from `f5e-stick-boot-kit`. Source the F-5F passive grip from the approved `f5f-b8-grip-rebuild` master. At `f5-family-fit`, check both through the canopy and record whether the E needs a localized insert refresh before W5-1. Preserve the approved outer airframe and 4K skin maps.

## Baseline reproduction checklist (`ue5-f5-baseline`)

Use this protocol when reproducing a measurement from `f041307`.

1. **Repeatable import.** Record engine, GPU, renderer, command, source digests, units, camera poses, render scale, light rig and repeatability. Capture both stations and the assembled exterior in neutral and operational light. Show a stable outside reference, such as a horizon and runway. Check dimensions and orientation on reimport.
2. **Specific measurements.** Use the same camera and conditions when comparing costs. Keep small, purpose-built texture samples and diagnostic markers separate from aircraft source.
3. **Interpret and hand off.** Have a fresh reviewer assess the evidence and limitations. Retain representative clean-room UE frames and a replay command. Write `TRACK_A.md` in this task directory with B01/B02/B05/B06 results, source hashes and the recommended next actions.

| Key | Minimum useful evidence |
|---|---|
| geometry | Whole-file triangles, primitives, materials, geometry-backed controls and needles. Check the 456 bindings and 59 needles against `f5f-cockpit-proto`. Distinguish logical controls from separately rendered parts. |
| seat_cost | Front and rear normal and console views. Separate visible geometry, base scene and RHI draws. Verify visibility before crediting seat culling. |
| mirrors | Paired frozen and updating mirror samples at the same views with frame cost and draw deltas. Record any inability to reproduce an old scene. |
| textures | Verify embedded Basis Universal KTX2 and external native BC7 color/linear ORM and BC5 +Y normals separately. Record actual import support, swizzles, color space, mip residency, shared bytes, GLB and packet size risks. |
| displays | Validate the front optical image separately from the glass-bound radar scope and rear repeater. Compare B05 against the approved source revision. Check the disputed FCR lens tint and record the four rear mode IDs before any atlas changes. |
| monitor | The one-frame test below, with recommended settings or measured conflicts. |
| exterior | Matched exterior views, fit, ground contact and obvious integration risks. |

### One-frame monitor test

- Test pilot and instructor separately at 1920×1080, 2560×1440 and a representative ultrawide. In `f5-family-fit` include the F-5E (`f5e-cockpit`) separately. Retest 4K and 21:9/32:9 coverage in the native monitor integration. Record actual resolution, aspect, FOV axis, render scale, pitch and signed seat-relative eye offset in meters. Keep the physical design eye unchanged.
- Use one normal camera per test without head tracking. At native size check the outside horizon/runway, cockpit context, primary flight and engine readings, warnings, radar center, edges and scale, and sight where fitted **simultaneously**. Use unfamiliar readings to distinguish unreadable from hidden. Give each seat and resolution a pass/fail and the corresponding uncropped frame. Check contrast in day and night conditions.
- Preserve the unchanged `ue5-f5-baseline` reference. For the F-5F pilot and single-seat F-5E, test the optional radar hood (`E3_RubberHood`) **off by default in 2D** and compare with it fitted at the identical camera. Verify that toggling restores the original hood without hiding adjacent fittings or altering controls. Check **on by default in VR** and the off override separately in tracked VR. Distinguish scripted editor checks from live settings and headset results.
- Include `default_monitor_eye_offset_m`, `default_monitor_pitch_deg` and `default_monitor_hfov_deg` in the Track A handoff for passing settings. If no setting passes, record the conflicting constraints.

## Audit and delivery rules

- Each audit freezes the baseline, assigns bounded read-only visual reviews, then reconciles earlier findings. For each component record **preserve, optimize, refine or replace locally**, the evidence, risk and receiving slice. Keep administrative status separate from that artistic action. No changes to aircraft or shared generators during audits.
- `f5f-cockpit-batch`, `f5f-cockpit-polish`, `f5f-b8-grip-rebuild`, `f5e-cockpit`, `f5e-exterior` and `f5f-exterior` all require complete asset validation and locked packets.
- Compare the full applicable control inventory and protected dimensions before and after optimization. Bind `OCS_HUD` to `OpticalSight_CombinerGlass`, `OCS_RADAR_SCOPE` to `Dial_APQ159` and, on the F-5F, `OCS_RADAR_REPEATER` to `Rear_Dial_APQ159`. Rust provides authoritative aircraft-specific content and state. UE presents collimated optical and finite-plane display imagery with the correct brightness and switching. Keep Track A's live W5-1 / W6-3 work and packaged W6-5a/b and headset tests separately open.
- In `f5-family-fit` verify `f5e-cockpit + f5e-exterior` for the E and `f5f-b8-grip-rebuild + f5f-exterior` for the F. Recheck each manifest and reviewed digest against the merged files. Verify the design eye, seat, canopy, sill, socket, bay and interior/exterior fit. Repeat the monitor test and inspect transitions and deployed states. Record pass/fail per aircraft and unresolved limitations by owner. Include a hash-indexed candidate list, receipt references and explicit scope in `TRACK_A.md`. A failed required check blocks acceptance. Do not treat editor acceptance as live avionics, runtime performance or physical VR sign-off.
