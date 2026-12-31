# MiG-21bis | 1986 Fishbed-N

![Occupied aircraft in Unreal Editor](evidence/port_aircraft.png)

Approved occupied aircraft with a removable seated pilot, neutral metal finish, replaceable markings and five empty stations. This is the completed exterior study, separate from the production queue and simulation integration.

## View the aircraft

- Download the [locked review packet](review_packet.html) and open it locally for the aircraft with pilot at four detail levels. The packet uses reduced textures.
- [Motion in Unreal Editor](motion.mp4) shows retraction, control surfaces, canopy, inlet cone and speedbrakes in sequence.
- [Distance changes in Unreal Editor](flight.mp4) shows independent pilot and aircraft transitions from both sides.
- [Final inspection PDF](evidence/MiG-21bis-Stage-5-Pass-7-Wing-fences-and-nose-paint.pdf) compares the wing fences and upper nose paint. The [opposite side](evidence/starboard_aircraft.png), [closed canopy](evidence/port_quarter_closed.png) and [open canopy](evidence/port_quarter_open.png) are full-size editor stills.

## Use the native files

Keep the [airframe](asset_manifest.toml) and [pilot](crew/asset_manifest.toml) beside their respective KTX2 maps. Each member has four levels. Attach `Pact86_Seated` to `PilotSocket_0` with zero local translation, identity rotation and unit scale. The occupied cockpit is part of the airframe. Choose the pilot and aircraft detail levels independently. Coordinates in glTF are metres, with X right, Y up and Z aft. The Unreal inspection used +90 degrees of yaw once on the parent.

The rigid links and control pivots are in the native GLBs. [Kinematics](kinematics.json) and the [gear cycle](schedule.json) give the node hierarchy and 121 sampled poses. Use the approved external textures for the full-resolution material set. The removable 21 and 7521 share `Identity_Color.ktx2`.

## Rebuild and verify

From this directory with Python 3.12, NumPy 2.5.5 and Pillow 13.0.0, run

```console
python -B build.py --preview
```

This checks the snapshot hashes, rebuilds the native pair at all four levels in `_renders/rebuild/` and writes the occupied animated GLB to `_renders/preview/mig21_preview.glb`. The preview has five clips and embedded maps up to 2048 pixels. It is a local inspection copy. Omit `--preview` to check only the native rebuild. See [source notes](SOURCES.md) for inputs and scope.

## Acceptance and limits

Stage 5, Pass 7 was approved on 30 December 2026 Pacific time. The [review record](review.json) includes the five approvals, independent findings and SHA-256 inventory. The candidate identifier covers the full local freeze. The snapshot includes selected stills, both films, the review packet and final comparison. Other review views are identified by digest.

Unreal Editor 5.9 and Blender 5.3.1 playback were checked. A small reflection break behind the cockpit remains at the first aircraft transition near 58 m. Brake linkage and door relief are simplified. Both forward speedbrakes are solid. Fourteen historical inspection flags concern retired hole locations. All eight meshes are near their triangle limits. Packaged runtime, interactive browser operation, headset performance and store fit were outside this review.

Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors. [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) applies to the original assets. Generator code is LGPL-3.0-only.
