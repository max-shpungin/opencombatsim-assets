# OpenCombatSim — Browser Prototyping Harness (`prototypes/browser_harness/`)

Clean-room WebGL2 helpers for parallel cockpit look-dev and sightline prototyping (`P-01+`) without modifying production `web/console/flyable3d.js`.

## Dual-Frustum Near-Cockpit Pass (`dual_frustum_cockpit_pass.js`)

Production OTW rendering in `web/console/flyable3d.js` uses `[2.5 m .. 46,000 m]` so distant Fulda terrain and runways retain strong depth precision, which clips cockpit geometry closer than `2.5 m`. `DualFrustumCockpitCompositor` solves this cleanly in two passes:

1. **Pass 1 (OTW World)**: Clears `COLOR_BUFFER_BIT | DEPTH_BUFFER_BIT` and renders sky, terrain, buildings, and runways with `[2.5 m .. 46,000 m]`.
2. **Pass 2 (Near Cockpit)**: Preserves OTW color pixels, clears **`DEPTH_BUFFER_BIT` only**, and renders the cockpit shell, switches, canopy bows, and translucent `OCS_HUD` combiner glass with `[0.04 m .. 8.0 m]` using the exact same `fovYRad` and `aspect` ratio.

Run the standalone Node verification test:

```bash
node prototypes/browser_harness/test_dual_frustum.mjs
```
