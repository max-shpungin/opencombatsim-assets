# P-05 · UE5 switch and indicator round trip

Open [the offline review](review_packet.html) and pick a latency bar. Compare **Before**, **Queued** and **Applied**. The angled and side views show the two stops. **Inspect the miss** selects an off-target ray. The tick table and [JSON trace](switch_roundtrip_trace.json) include the second process's timings and hashes.

## What the test establishes

- In each of two headless UE 5.9 processes, 12 alternating clicks produced 12 commands. The off-target ray produced none. Both processes returned identical hashes, hit faces, impact coordinates and readbacks across all 13 trials.
- The click handler reads the existing Rust switch, asks for the opposite value and calls `ocs_unified_sim_actuate_switch`. It never writes to the lever or lights. The test reads the components immediately after the callback, polls Rust again before stepping, then takes exactly one step and refreshes. All 12 changes arrived on that step.
- The 42° pivot follows `ocs_unified_sim_get_switch`. The three UE point lights follow `ocs_unified_sim_get_cockpit_gauges().gear_down` together. There is one gear gauge. The test cannot establish independent wheel status. UE relative pitch is 0° at the authored down stop and −42° at the up stop.
- The first step claims the pilot seat on a live friendly entity discovered through the FFI. The second step tests the miss. Steps 3 through 14 apply clicks. The ABI exposes no tick getter, so the trace counts successful steps from creation and derives each target tick from the next-step contract.
- CPU time runs from the start of the visibility ray through component readback, including the intermediate checks. The summary excludes the miss. These unpaced numbers exclude physical mouse input, GPU work and display delay.

## Reproduce

From the repository root on Windows x64 with Python 3.11+, Rust, UE 5.9, the MSVC toolchain and the Windows and .NET Framework SDKs, run

```powershell
python tools/proto/ue5_env.py
python -B prototypes/p05_ue5_switch_roundtrip/run.py --check
node prototypes/p05_ue5_switch_roundtrip/test_packet.mjs
```

The runner resolves UE through `UE5_ROOT` first and uses P-04's existing AutoSDK cache if available and no override is set. It builds the locked release DLL under the task's ignored `_renders/`, builds the inherited Motion editor target through `Build.bat` and runs `UnrealEditor-Cmd.exe -run=OCSSwitch -nullrhi` twice. Omit `--check` to replace the measurements and regenerate the packet. To rebuild only the packet from the recorded JSON, run `python -B prototypes/p05_ue5_switch_roundtrip/packet.py`. The optional offline UI test uses Node 18+ and Chrome. Set `CHROME_EXE` to override the executable path.

## Geometry and scope

Clean-room OCS engineering. The fixture reads the inherited P-02 GLB directly. It extracts the gear handle and three lamp meshes to a temporary file, maps glTF positions into local UE centimeters and registers the handle's actual triangles for complex visibility queries. A scripted ray aims at the transformed grip center. On a hit, UE dispatches the left mouse click through the mesh component’s native delegate. This checks picking, command injection and component readback in a game world without an interactive desktop session.

The review builder embeds the same Gate 1D GLB, checked by SHA-256. A task-local template uses the builder's WebGL2 renderer to replay measured pitch and lamp masks. UI screenshots are local layout checks only. No Interchange comparison, new asset, audio or asset manifest is part of this task.
