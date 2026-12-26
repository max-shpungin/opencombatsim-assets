# First family milestone · 1986 F-5E and F-5F

**Follow the next ready entry in [the queue](queue.toml). Stop after one slice.** Max approved the rebuilt B-8. The next task is [F-5F hero cockpit refinement](#f-5f-hero-cockpit-refinement). Stop for Max's visual approval after each pass. Keep other variants, livery packs, unrelated inventory expansion and browser feature work outside this milestone.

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
| `f5f-b8-grip-rebuild` | `2b10824` · Max approved the revised crown and flare. Both stations use the same installed master. Preserve this receipt and its owner approval. |
| `f5f-cockpit-hero-refinement` | **Next** · Refine both stations in four passes. Max reviews each pass before work advances. This is the tandem candidate for family acceptance. |
| `f5e-cockpit` (`P-11s`) | **Pending** · Reuse the refined front station, shared finishes and approved grip. Validate E-specific equipment and the closed rear bulkhead. |
| `f5f-exterior` (`P-13`) | **Pending** · Two-seat 1986 IHQ F-5F shark-nose exterior (`LOD0..LOD3`) using the approved `f5e-exterior` kit. Match the passive cockpit to the refined tandem through the canopy. |
| `f5-family-fit` (`P-11d`) | **Pending** · Independent family acceptance of `f5e-cockpit + f5e-exterior` and `f5f-cockpit-hero-refinement + f5f-exterior` together, including passive grip continuity. |

## F-5F hero cockpit refinement

Start from `prototypes/f5f_b8_grip_rebuild/f5f_2seat.glb` at `2b10824` (SHA-256 `a64dd050fb0ae1bd3a2d3e2e5c4d05496a0ce72d866cead26c1442066c27cdef`). Read its review, measurements, owner approval and inherited P-11 limitations. Preserve both approved grips, boots, bases, shafts, pivots, compass correction, physical eyes, station datums and all 456 bindings and 59 needles. The baseline uses 249,856 of 250,000 triangles and all 24 materials. Reuse existing maps and rebalance geometry within the contract.

**At every pass boundary**, freeze the GLB and matched UE views. In `CHECKPOINT.md` record branch, pass, hashes, replay instructions, remaining issues and the pending decision. Show Max both stations and the affected details. Stop until he explicitly approves that version. Record the actual reply and evidence per [pass_approvals](ASSET_CONTRACTS.md#record-fields). Address requested changes within the same pass and present it again. Resume on the same branch. Approval to schedule the task or approval of the grip covers none of these passes. Only issue the receipt after pass 4 approval and all required checks.

1. **Lighting and glass.** Start on unchanged geometry. Compare the original editor rig against a shadowed scene with an outside reference, working instrument glass, combiner, canopy, reflections and full flight, engine and console lighting. Match cameras and exposure between corresponding comparisons. Check cold, day, dim and night. Synchronize the airspeed needle, Mach card and window, sight selector, counters and power flags with the scripted state. The prior monitor rig disabled key shadows and moved only selected needles. Separate presentation defects from asset changes.
2. **Sight, instruments and visibility.** Inspect the camera latch, lower lip, combiner edge, dial recesses, attitude sphere, pointer paint, tachometer subdials and scale clarity under the corrected lighting. Confirm instrument variants before changing markings. The rear glare shield hid about 17% of the lit MASTER lettering at +85 mm in the audit. Compare +70 mm and +85 mm with a representative front occupant, retaining the runway, horizon, primary instruments, repeater and complete warnings together. The +70 mm result is a geometry lead only. Preserve the B06 hood behavior and design eyes.
3. **Materials and construction.** Inspect the uniform gray panel paint, sidewalls, rails, fasteners and adjacent controls in raking light. Check the cabin guard against MAN COLD, jettison and breaker lettering, compass card edge, rear coaming, cushion edges, liners and webbing. Vary repeated heel scuffs between stations using plausible contact paths. Use the F-2 plates for equipment and shared-hardware photos for construction.
4. **Acceptance.** Freeze the export and repeat independent art and integration reviews, both eyes, lean, 40 cm inspection, B05 states and B06 native day/night scans. Repeat picking, travel, steering access, occupied thigh and head clearance and matched UE cost checks. The earlier assumed leg envelopes flagged 18 of 36 postures with up to 26.29 mm overlap. Distinguish modeled occupants from physical fit. Validate the manifest, shared lamp atlas, locked packet and limits. Keep live avionics, packaged performance and tracked VR separate.

## Grip approval before integration

1. Build one standalone `b8_grip.glb` from a new cage or sculpt. Use the six OTTO photos and exploded drawing in the queue's `owner_study`. Use P-11c only for mounting dimensions, control requirements and the surrounding assembly. Preserve the fabric boot, base, shaft, pivot and installation.
2. Freeze the isolated master. Show Max matching views of the control side, palm, thumb, trigger profile and both three-quarter angles. Keep the source, SHA-256, views and pending decision in the task checkpoint. **Stop and wait for Max's explicit approval before putting the grip in either cockpit.** An independent review or the old P-11c receipt cannot authorize installation.
3. On approval, record Max's decision against those bytes as specified in [the delivery contract](ASSET_CONTRACTS.md). If the master changes, show the replacement and wait for new approval. Resume the same slice for installation in both F-5F seats, seated UE review and the full validation suite. Its completed receipt releases `f5f-cockpit-hero-refinement`.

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
- `f5f-cockpit-batch`, `f5f-cockpit-polish`, `f5f-b8-grip-rebuild`, `f5f-cockpit-hero-refinement`, `f5e-cockpit`, `f5e-exterior` and `f5f-exterior` all require complete asset validation and locked packets.
- Compare the full applicable control inventory and protected dimensions before and after optimization. Bind `OCS_HUD` to `OpticalSight_CombinerGlass`, `OCS_RADAR_SCOPE` to `Dial_APQ159` and, on the F-5F, `OCS_RADAR_REPEATER` to `Rear_Dial_APQ159`. Rust provides authoritative aircraft-specific content and state. UE presents collimated optical and finite-plane display imagery with the correct brightness and switching. Keep Track A's live W5-1 / W6-3 work and packaged W6-5a/b and headset tests separately open.
- In `f5-family-fit` verify `f5e-cockpit + f5e-exterior` for the E and `f5f-cockpit-hero-refinement + f5f-exterior` for the F. Recheck each manifest and reviewed digest against the merged files. Verify the design eye, seat, canopy, sill, socket, bay and interior/exterior fit. Repeat the monitor test and inspect transitions and deployed states. Record pass/fail per aircraft and unresolved limitations by owner. Include a hash-indexed candidate list, receipt references and explicit scope in `TRACK_A.md`. A failed required check blocks acceptance. Do not treat editor acceptance as live avionics, runtime performance or physical VR sign-off.
