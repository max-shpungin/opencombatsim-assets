# Visual reference guide · F-5E 49

Open after recording first impressions. Use the original study material on the project workstation. The photographs and manual plates stay in the local reference library. All paths below start at the repository root. The [reference register](references.json) lists the exact files and their SHA-256 digests. Check the filenames before comparing a shape across variants.

## Airframe

The numbered views are in `reference_docs/visual_refs/packs/f5e_f2_exterior_stores/views/`.

| Views | Use | Limits |
| --- | --- | --- |
| 08 | Starboard view of aircraft 49 at Alconbury. Compare stance, relative proportions, colour boundaries and markings. | Raised canopy, lighting, personnel and camera position affect the comparison. |
| 01, 03 | General arrangement and NASA F-5E three-view | Compare stations and main proportions. These drawings span different configurations. |
| 04–06, 11 | Forebody research and the cannon deck | Distinguish sections in a research study from a photographed installation. |
| 07, 12, 13 | Flight line, underside on supports, inlet and wing root | Account for operator, load and ground state. |
| 10 | Chute on rollout | A two-seat example provides a motion context only. |

## Front compartment

See `reference_docs/visual_refs/airframes/f5e_tiger_ii/cockpit_front_e3/`. Payerne 6147, 6148 and 6150 and the lamp-check view show single-seat construction. The operator’s avionics can differ. The project’s panel reference is `prototypes/p08_f5e_front_main_panel_sight/f5e_front_main_panel.glb`. The exterior study presents a passive, unoccupied flight station.

## Manual plates

In `reference_docs/papers/USAF-TO-1F-5E-1-1984.pdf`, consult figures 1-2, 1-29, 1-49, 1-50, 1-59, 1-65, 1-66, 1-70 and 1-81. Printed pages 1-67 through 1-70, 1-113 through 1-117 and 3-30 describe gear and lighting functions. For the gun system use printed page 1-76 of `reference_docs/papers/USAF-TO-1F-5E-34-1-1-1980.pdf`. Distinguish documented functions from illustrative stops and timing.

## Conditions

The UE editor rig supplies a neutral plane, sky, directional lighting and several fill conditions. Below-aircraft shots can lower the plane to leave a clear camera path. The turn has a jointed pavement reference. Material and lighting supplements are described in [the movement guide](MOVEMENT.md). Use [the camera register](cameras.json) to distinguish angle, range, sun and fill changes. Mark any finding that depends on a single lighting condition.
