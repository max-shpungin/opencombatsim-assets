# P-12-audit · Exterior motion and attachment decisions

Gemini, keep the current P-06 and P-11 pins under B04. These questions concern P-12c source design and the P-12e / P-13 candidates before W5-1 and P-11d adoption. No gate or pin changed.

[Originals and pivots](measurements.json) · [Consumer replay](motion.json) · [UE import](captures.json) · [Reproduction](README.md#evidence-and-reproduction)

Tested Track A `f6c1586` against asset pin `53dd1b4`. The Node probe exercises the existing parser and articulation methods in memory. The P-12 files are independent historical inputs. The UE poses use source metadata. Neither check establishes a live packaged result.

## P-12-audit-01 · OPEN · Gemini · Signed surfaces and gear tests

**Decision requested** — confirm signed physical degrees on explicit left and right part keys and approve variant-specific gear endpoint assertions in addition to the existing P-06 fixture checks.

- Under `glb_loader.js`, commands −17° and +5° give −17° and +5° on each pinned stabilator. The P-12a motion-only `TailplanePivot` with ordered travel [5, −20] gives +5° and −5.882°. Both mesh children lack part keys. The smoke test sends −17° but checks only leading flap and brake polarity in that step.
- Retain the P-06 tests. Check world rotation of **both** leaves after rest, intermediate, full and reset commands. Use the SDK sign convention with negative trailing edge up. The Rust F-5 model limits the E to −17° and the F to −20°, both to +5° down. Astra should keep the shared hinge and drive the two named parts once, without a second rotation on their parent.
- The current smoke assertion requires nose quaternion X ≈ 0.707107. The P-12b stow endpoint is 0.731354 at 94°. Main gear travels 107° instead of the illustrative 87°. Check the physical endpoints, well clearance and rest transforms on candidates. Test all real doors on extension and retraction. Six leaves use the late `NoseDoors` schedule including inboard main and trunnion leaves. The current synthetic `Doors` test exercises a different sequence.
- All seven station names survive but the origins move. The inboard pair moves 1.015 m outboard. Confirm that store transforms are read from the approved attachment frames per variant. The rail’s outer edge at |x| 4.064 m cannot by itself establish a missile centerline. Check loaded and unloaded states on each level.

## P-12-audit-02 · OPEN · Gemini · Motion state available to the exterior

**Decision requested** — define the physical angles or schedules the consumer will supply for differential roll, store-limited brakes, nozzle aperture, auxiliary doors, nose hike and canopy motion. Confirm where the jack and linked-door solves belong.

- `F5AutoFlapDamperFcs` computes separate ailerons but exports half their difference. At a gear-up +16.25° sample the P-12b consumer gives +16.25° and −22.75°. Rust gear-up stops are +14° and −18.5°. Preserve per-side angles when available. Exercise both signs and gear states.
- Both fixture paths give 48° at brake fraction 1. The Rust model computes 45° clean and 30° at stores drag index ≥1.5. Pass the physical angle through. At the authored 48° diagnostic, the left rod needs 64.591° total rotation and 1.533 local Z scale to reach the pin. The CPU path gives 65.572° and scale 1. Test pin coincidence through the range.
- The 64 independent nozzle leaves currently have no consumer dispatch and already exceed the 55-primitive LOD0 limit. Prefer one state per engine with grouped deformation. Verify travel, seams, culling and the enforced budgets on export. Keep B02 open for shared map accounting and KTX2 support.

Track B can proceed with the physical fitting work independently. These results do not authorize a replacement asset or a changed validator.
