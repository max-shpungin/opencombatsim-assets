# P-01 · Fulda cockpit sightline

Open `review_packet.html` locally. Drag the view or use the arrow keys. Change the threshold distance with the slider. **Runway** and **Cockpit** isolate the two layers. **Inspect model** opens the GLB inspector. **Pilot Eye** restores the approach. The embedded Edge capture is available in the comparison tab and displays automatically if WebGL2 is unavailable.

The strip uses the 3,015 × 45 m dimensions and 08 designation of ETAR_08 in `data/theaters/fulda_gap/TheaterManifest.toml`. Its local forward axis follows the strip. The markings, surrounding landscape, airfield buildings, cockpit and camera path are procedural visual references. The five dials are static. No live simulation or UE5 connection is involved.

The browser loads the baked glTF meshes and the `PilotEye` node. The two cameras share rotation, aspect and focal scale. The compositor draws the outside world at 2.5–46,000 m, clears depth alone, then draws the cockpit at 0.04–8 m. Pavement, paint and grass use one surface to avoid coplanar decals.

## Rebuild

From the repository root with Python 3.11+, Cargo, Edge and Python Playwright available, run

```powershell
$task = "prototypes/p01_cockpit_sightline_runway"
python "$task/generate_sightline_blockout.py"
cargo run --release -p ocs-runner -- check-asset --manifest "$task/asset_manifest.toml"
node prototypes/browser_harness/test_dual_frustum.mjs
python "$task/verify_sightline.py" --capture
python "$task/build_sightline_review.py"
python "$task/verify_sightline.py"
```

Capture runs the source harness against local files in memory and writes `_renders/pilot.png`. The packet script runs `tools/asset_review/build_review_packet.py` with that image, embeds the same harness and shared compositor, and hashes the scripts and styles for the offline content security policy. When served over HTTP, `sightline_harness.html` loads the source modules and GLB directly. When opened from disk it uses the bundled packet.

The final test checks the whole cockpit against the depth planes throughout the permitted head movement. It compares WebGL pixels at 72, 96 and 480 m, including both head rotation limits. It also changes the equal-depth winner to expose overlapping surfaces. The test flags any tie on the runway, adjacent ties anywhere, or any difference between repeated normal renders. Isolated ties can occur where geometry meets.
