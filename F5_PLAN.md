# First family milestone · 1986 F-5E and F-5F

**Follow the next ready entry in [the queue](queue.toml). Stop after one slice.** P-UE1, P-11a and P-12-audit are complete. Use their receipts and reports as the baseline for P-11b. Show Max the relevant UE views or measurements, the most important limitation and the next recommendation. Keep other variants, livery packs, unrelated inventory expansion and browser feature work outside this milestone.

## Shared schedule

Track A froze the browser client at W3-8g for smoke tests. From W3-18 onward, all 3D integration goes through `OpenCombatSimUE5` (UE 5.9). Track B retains the locked offline packet as a secondary portability check. P-16 will verify packaged loading separately. P-11b and P-12e can proceed before P-16.

Read the [decision ledger](DECISIONS.md) and the latest `../ocs-local/docs/TRACK_B_REPLIES.md`, especially B01, B02, B04, B05 and B06. Track A confirmed this delivery map in `6ad30e1` under B04. Keep the P-11 cockpit and P-06 exterior pins intact through early UE integration until P-11d verifies the four candidates and Track A adopts the exact reviewed files.

| Slice | What it hands to the next session |
|---|---|
| P-UE1 | `f041307` · `baseline.json` records the unchanged UE 5.9 baseline, import limits and visibility measurements. |
| P-11a | `520e1cc` · `cockpit_audit.json` identifies protected controls and datums, visual corrections and single-seat reuse. |
| P-12-audit | `386a126` · `exterior_audit.json` reconciles P-12a and P-12b against the P-06 runtime fixture. |
| P-11b | Technical F-5F cockpit candidate. Optimize the approved form, preserve motion and verify bindings against both seats. |
| P-11c | Targeted art corrections including both grips. This produces the F-5F cockpit candidate. |
| P-11s | Single-seat F-5E cockpit derived from the shared work. Check aircraft-specific equipment and close the rear boundary. |
| P-12c | Reproducible F-5E assembly source, interface and fit checks. |
| P-12d | Targeted exterior source refinements with matched UE evidence. |
| P-12e | Finished F-5E four-level exterior candidate from the approved master. |
| P-13 | F-5F exterior candidate using the common kit and verified tandem differences. |
| P-11d | Independent family acceptance of the four candidates together. No new modeling. |

If B01 blocks cockpit completion, preserve the P-11b checkpoint. The next session can explicitly select P-12c using the audited datums until the final fitted cockpit is available. Do not reopen the historical P-12c branch. Further families and scenery stay on the roadmap after this milestone.

## P-11b · Technical cockpit checks

- Use the P-11a protected inventory and compare both stations with P-UE1. Preserve the approved shape, all 456 bindings (including 31 backed by descendants), picking bounds, travel, clearances and 59 needles. Leave grip remodeling for P-11c.
- Follow [B01](DECISIONS.md#b01--cockpit-geometry-and-control-bindings) for batching and the shared 96-lamp atlas. Keep the canopy hardware, rails and sills visible from both seats and in mirrors. Report whole-file totals separately from visible draws. Checkpoint any remaining budget conflict with measured evidence.
- Apply the [B05 rear control and lamp checks](DECISIONS.md#b05--f-5ef-displays-and-rear-controls), including both paired dogfight indications. Preserve the pilot radar hood as a separately switchable part through batching. Follow [B06](DECISIONS.md#b06--monitor-play-and-cockpit-visibility) for mode defaults and report the inherited hood-on limit separately from any regression.
- Check the GLB and locked packet sizes early. Label any diagnostic PNG maps used in the editor. Route texture or packet conflicts through [B02](DECISIONS.md#b02--textures-and-packaging).

## Exterior motion and attachments

Track A accepted P-12-audit-01 and P-12-audit-02 under B04. Use these checks for P-12c through P-12e and P-13. Preserve the historical P-06 regression tests.

- Rotate `stabilator_l` and `stabilator_r` once each about the shared hinge. Leave `TailplanePivot` unrotated. Negative angles raise the trailing edge. Verify both world rotations at rest, intermediate travel, full travel and reset over −17° to +5° for the E and −20° to +5° for the F.
- The 90° nose-gear test belongs to P-06. Check candidate nose stow at 94°, main travel at 107°, clearances and the six-leaf door schedule in both directions. Verify all seven authored station frames loaded and unloaded at each delivered LOD.
- Preserve independent left and right aileron angles, physical speedbrake degrees and one grouped nozzle aperture per engine. Track A supplies the primary Rust states. UE solves the linked doors and rigid cylinder/sliding rod motion. Check pin alignment through full travel.

## P-UE1 · Baseline reproduction checklist

Use this protocol when reproducing a measurement from `f041307`. The baseline and audit receipts already satisfy the P-11b prerequisites.

Use Dedicated Astra with Extra High reasoning for test design and interpretation. No general-purpose viewer development. Reuse the headless UE harness and existing generators only as necessary to inspect current files. Keep the original P-11 and P-12a/b GLBs and their source untouched. Measure the installed kits together without baking a new aircraft. Use the current files' hashes. Historical timings and the previous pre-license-change hashes are comparison notes only.

1. **Repeatable import.** Record engine, GPU, renderer, command, source digests, units, camera poses, render scale, light rig and repeatability. Capture both P-11 seats and the assembled exterior in neutral and operational light. Show a stable outside reference, such as a horizon and runway. Check dimensions and orientation on reimport.
2. **Specific measurements.** Use the same camera and conditions when comparing costs. Keep small, purpose-built texture samples and diagnostic markers separate from aircraft source. Use this pass for the table below.
3. **Interpret and hand off.** Have a fresh reviewer assess the evidence and limitations. Retain representative clean-room UE frames and a replay command. Write `TRACK_A.md` in this task directory with B01/B02/B05/B06 results, source hashes and the recommended next actions. A measured failure is useful. Missing evidence must stay open.

The JSON report follows [ASSET_CONTRACTS.md](ASSET_CONTRACTS.md). For a queue row with `measurements`, include every listed key under the report's `measurements` object.

| P-UE1 key | Minimum useful evidence |
|---|---|
| geometry | Whole-file triangles, primitives, materials, geometry-backed controls and needles. Check the 456 bindings and 59 needles against P-11. Distinguish logical controls from separately rendered parts. |
| seat_cost | Front and rear normal and console views. Separate visible geometry, base scene and RHI draws. Verify visibility before crediting seat culling. |
| mirrors | Paired frozen and updating mirror samples at the same views with frame cost and draw deltas. Record any inability to reproduce an old scene. |
| textures | Verify embedded Basis Universal KTX2 and external native BC7 color/linear ORM and BC5 +Y normals separately. Record actual import support, swizzles, color space, mip residency, shared bytes, GLB and packet size risks. Native BC payloads are distinct from Basis streams. P-16 tests the packaged path later. |
| displays | Validate the front optical image separately from the glass-bound radar scope and rear repeater. Compare B05 against the approved source revision. Check the disputed FCR lens tint and record the four rear mode IDs before any atlas changes. Label static, scripted and live outputs. Record missing display bindings or reference conflicts. |
| monitor | The one-frame test below, with recommended settings or measured conflicts. |
| exterior | Matched P-12a/b views, fit, ground contact and obvious integration risks. Leave detailed artistic disposition to the audit. |

### One-frame monitor test

- Test P-11 pilot and instructor separately at 1920×1080, 2560×1440 and a representative ultrawide. In family acceptance include the F-5E separately. Retest 4K and 21:9/32:9 coverage in the native monitor integration. Record actual resolution, aspect, FOV axis, render scale, pitch and signed seat-relative eye offset in meters. Keep the physical design eye unchanged.
- Use one normal camera per test without head tracking. At native size check the outside horizon/runway, cockpit context, primary flight and engine readings, warnings, radar center, edges and scale, and sight where fitted **simultaneously**. Use unfamiliar readings to distinguish unreadable from hidden. Give each seat and resolution a pass/fail and the corresponding uncropped frame. Check contrast in day and night conditions.
- Compare the original geometry with plausible fixed eye offsets, pitch and FOV inside the physical headbox. On the front seat, test the full B06 sight ring and over-nose runway visibility in the same frame as the radar's upper range line. Report the remaining hood obstruction in pixels and physical units where possible. P-UE1 measured 11.67 mm (14.23% of the radar centerline height) hidden at the F-5F pilot's design eye. A lean, zoom, pop-out or combined stereo view cannot pass the test.
- Preserve the unchanged P-UE1 baseline. For the F-5F pilot and single-seat F-5E, test the optional radar hood **off by default in 2D** and compare with it fitted at the identical camera. Verify that toggling restores the original hood without hiding adjacent fittings or altering controls. Check **on by default in VR** and the off override separately in tracked VR. Distinguish scripted editor checks from live settings and headset results.
- Include `default_monitor_eye_offset_m`, `default_monitor_pitch_deg` and `default_monitor_hfov_deg` in the Track A handoff for passing settings. If no setting passes, record the conflicting constraints. The P-11 front view is not proof for the single-seat E.

## Audit and delivery rules

- Each audit freezes the baseline, assigns bounded read-only visual reviews, then reconciles earlier findings. For each component record **preserve, optimize, refine or replace locally**, the evidence, risk and receiving slice. Keep administrative status separate from that artistic action. In P-11a disposition the deferred register by ID, blocked physical fit check and later owner overrides. Preserve sealed areas unless new evidence justifies reopening them. No changes to aircraft or shared generators during audits.
- For P-12c/d keep local intermediate exports under ignored `_renders/`. Deliver the reproducible source and UE report. No production GLB, release packet or Track A adoption from these steps. P-12e must regenerate from the accepted source and pass the full hero-airframe contract. P-11b, P-11c, P-11s, P-12e and P-13 all require complete asset validation and locked packets.
- Compare the full applicable control inventory and protected dimensions before and after optimization. Bind `OCS_HUD` to `OpticalSight_CombinerGlass`, `OCS_RADAR_SCOPE` to `Dial_APQ159` and, on the F-5F, `OCS_RADAR_REPEATER` to `Rear_Dial_APQ159`. Rust provides authoritative aircraft-specific content and state. UE presents collimated optical and finite-plane display imagery with the correct brightness and switching. A recognized material alone proves no live behavior. Keep Track A's live W5-1 / W6-3 work and packaged W6-5a/b and headset tests separately open.
- In P-11d verify `P-11s` + `P-12e` for the E and `P-11c` + `P-13` for the F. Recheck each manifest and reviewed digest against the merged files. Verify the design eye, seat, canopy, sill, socket, bay and interior/exterior fit. Repeat the monitor test and inspect transitions and deployed states. Record pass/fail per aircraft and unresolved limitations by owner. Include a hash-indexed candidate list, receipt references and explicit scope in `TRACK_A.md`. A failed required check blocks acceptance. Do not treat editor acceptance as live avionics, runtime performance or physical VR sign-off.
