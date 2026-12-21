# First family milestone · 1986 F-5E and F-5F

**Start with P-UE1. Stop after one queue entry.** The first run measures the current aircraft in Unreal and leaves both models intact. Show Max an uncropped flight view, the most important limitation and the recommended next step. No other variants, livery packs, unrelated inventory expansion or browser feature work in this milestone. Later sessions follow the next ready queue entry.

## Shared schedule

Gemini can continue W3-8g in parallel. Its inputs, audio, adjustable camera, collimation, picking foundations and provisional monitor defaults can use existing pins. Keep final seated camera values and F-5 visibility acceptance open until the corresponding station is measured. Track A owns its browser flight client. Track B spends no art time on browser features.

Read the [decision ledger](DECISIONS.md) and the Track A reply in `../ocs-local/docs/TRACK_B_REPLIES.md`, especially B01, B02, B05 and B06. The reply at `f5bf82b` predates this split. **The new delivery map supersedes the old P-11b and P-12c adoption pointers on the Track B side.** Preserve the existing P-11 cockpit and P-06 fallback pins until Track A adopts verified replacements. No inferred approval for a new limit, altered geometry or changed pin.

| Slice | What it hands to the next session |
|---|---|
| P-UE1 | A reusable UE 5.9 baseline and a short measured answer for Gemini. |
| P-11a | Cockpit audit covering the front-station sources and the P-11 tandem assembly. |
| P-12-audit | Independent inspection of P-12a and P-12b together. P-06 supplies the current runtime behavior for comparison. |
| P-11b | Validated technical tandem candidate. Preserve geometry and motion while optimizing. |
| P-11c | Targeted art corrections including both grips. This produces the F-5F cockpit candidate. |
| P-11s | Single-seat F-5E cockpit derived from the shared work. Check aircraft-specific equipment and close the rear boundary. |
| P-12c | Reproducible F-5E assembly source, interface and fit checks. |
| P-12d | Targeted exterior source refinements with matched UE evidence. |
| P-12e | Finished F-5E four-level exterior candidate from the approved master. |
| P-13 | F-5F exterior candidate using the common kit and verified tandem differences. |
| P-11d | Independent family acceptance of the four candidates together. No new modeling. |

Order follows the queue. The audits can proceed independently after P-UE1. If B01 holds the cockpit, preserve the checkpoint and select P-12c explicitly after both audits. P-12c uses audited datums until the final fitted cockpit is available. Do not reopen the historical P-12c branch. Further families and scenery stay on the roadmap after this milestone.

## P-UE1 · first run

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
- Compare the original geometry with plausible fixed eye offsets, pitch and FOV inside the physical headbox. On the front seat, test the full B06 sight ring and over-nose runway visibility in the same frame as the radar's upper range line. Report the remaining hood obstruction in pixels and physical units where possible. Gemini's front-seat 14% estimate is a hypothesis. A lean, zoom, pop-out or combined stereo view cannot pass the test. No hood change without Max's approval.
- Include `default_monitor_eye_offset_m`, `default_monitor_pitch_deg` and `default_monitor_hfov_deg` in the Track A handoff for passing settings. If no setting passes, record the conflicting constraints. The P-11 front view is not proof for the single-seat E.

## Audit and delivery rules

- Each audit freezes the baseline, assigns bounded read-only visual reviews, then reconciles earlier findings. For each component record **preserve, optimize, refine or replace locally**, the evidence, risk and receiving slice. Keep administrative status separate from that artistic action. In P-11a disposition the deferred register by ID, blocked physical fit check and later owner overrides. Preserve sealed areas unless new evidence justifies reopening them. No changes to aircraft or shared generators during audits.
- For P-12c/d keep local intermediate exports under ignored `_renders/`. Deliver the reproducible source and UE report. No production GLB, release packet or Track A adoption from these steps. P-12e must regenerate from the accepted source and pass the full hero-airframe contract. P-11b, P-11c, P-11s, P-12e and P-13 all require complete asset validation and locked packets.
- Compare the full applicable control inventory and protected dimensions before and after optimization. Bind the front `OCS_HUD` and `OCS_RADAR_SCOPE`, plus `OCS_RADAR_REPEATER` for the tandem cockpit. Rust provides authoritative aircraft-specific content and state. UE presents collimated optical and finite-plane display imagery with the correct brightness and switching. A recognized material alone proves no live behavior. Keep Track A's live W5-1 / W6-3 work and packaged W6-5a/b and headset tests separately open.
- In P-11d verify `P-11s` + `P-12e` for the E and `P-11c` + `P-13` for the F. Recheck each manifest and reviewed digest against the merged files. Verify the design eye, seat, canopy, sill, socket, bay and interior/exterior fit. Repeat the monitor test and inspect transitions and deployed states. Record pass/fail per aircraft and unresolved limitations by owner. Include a hash-indexed candidate list, receipt references and explicit scope in `TRACK_A.md`. A failed required check blocks acceptance. Do not treat editor acceptance as live avionics, runtime performance or physical VR sign-off.
