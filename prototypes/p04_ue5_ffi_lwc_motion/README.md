# P-04 · UE5 large-world motion

Open [the offline packet](review_packet.html). **Motion** compares the measured UE actor displacement with the distance traveled if each position were held until the next tick. Choose a source and sample rate, then move the slider or click a plot. **Inspect peak** selects the most expensive sample. **Verification** includes all four runs and the complete [report](lwc_motion_verification.json). **3D blockout** opens the repository's separate two-seat WebGL2 inspector.

## What passed

The C++ commandlet ran the saved [pose tape](pose_tape.csv) first at 90 Hz and then at 120 Hz. It then opened a fresh simulation at each rate from the local CI theater manifest. Both live runs reproduced every tick hash and every previous and current transform bit for bit. Camera and actor readbacks matched across the two sources at each rate. Holding each 60 Hz position would have repeated 180 frames at 90 Hz and 360 at 120 Hz. Interpolation repeated none.

The first 120 Hz live sample took 9.10 ms against an 8.33 ms interval. In a second UE process the first samples took 13.03 ms at 90 Hz and 8.46 ms at 120 Hz. All later samples in both tests stayed within their intervals. Allow for startup work before presenting the first frame. Timings vary with hardware and load. The test measures CPU work on an unpaced sampling schedule in a headless UE world. It establishes motion accuracy. It cannot establish GPU frame pacing or headset performance.

## Reproduce

Use Windows x64 with Python 3.11+, the Rust workspace toolchain, UE 5.9, MSVC and the Windows and .NET Framework SDKs. The offline packet test uses Node 18+ and Edge. From the repository root run

```powershell
python tools/proto/ue5_env.py
python prototypes/p04_ue5_ffi_lwc_motion/run.py --check
node prototypes/p04_ue5_ffi_lwc_motion/test_packet.mjs
```

- The resolver prefers `UE5_ROOT`. The runner builds the release DLL with Cargo locked, builds the [isolated editor target](../ue5_harness/Motion/OCSMotion.uproject) through `Build.bat`, then invokes `UnrealEditor-Cmd.exe -run=OCSMotion -nullrhi`. The P-03 content-only project stays separate. Optional `EDGE_EXE` overrides the local browser path.
- The installed editor's SwarmInterface rules require the .NET Framework SDK in addition to UE's bundled .NET runtime. On the test machine the SDK was absent. The runner can also use Microsoft's `sdk_tools462.cab` from the Visual Studio catalog component `Microsoft.Net.4.6.2.SDK` in `_renders/`. It verifies the catalog SHA-256, extracts headers and x64 libraries under `_renders/AutoSDK/` and sets `UE_SDKS_ROOT` only for the build. No system installation or SDK files are included.
- `--check` repeats the test and checks parity against the saved report without overwriting its timings. Omit the flag to publish new measurements from the existing tape. Use `--record` only to replace the baseline intentionally. It captures a fresh native tape before playback. The ignored `_renders/` directory holds compiler artifacts, diagnostic CSV traces, logs, base HTML and browser test screenshots.

## Measurement details

Clean-room OCS engineering. No new art, audio, asset manifest or Interchange import is involved. The commandlet resolves five symbols from the absolute release DLL path using the generated C declarations. It follows one moving entity by ID through six seconds of preset 3 with seed 419. Each 60 Hz pair spans the previous and current tick. Samples include both endpoints, giving 541 and 721 transforms. The native loop rejects missing entities, failed result codes and mismatched live hashes or transforms. Playback deliberately negates every other current quaternion to exercise shortest-arc interpolation.

An actor with a movable scene root carries a camera component. The test uses a synthetic translation of (5000, −3200, 1200) km to expose float truncation and an asymmetric test camera mount of (83.125, −4.625, 114.75) cm. The mount is a numerical fixture. The camera is independent of the viewer's pilot-eye setting. The test reflects the down axis in both body and world frames and converts meters to centimeters.

`verify.py` compares readbacks with a separate double-precision interpolation, checks all three rotated axes, and evaluates the camera offset in the original frame. The displacement residual compares successive movement vectors with the expected movement, so ordinary changes in speed do not count as jitter. The position and frame displacement limits are 0.0001 cm, and the angular limit is 0.0000001 radians. The packet displays CPU costs including any newly needed tick, pose copy, interpolation and actor and camera readback. Each live run includes 360 tick-bearing samples. The other samples reuse the current pair. The CPU budget counters are diagnostic and remain visible even when all pose checks pass.
