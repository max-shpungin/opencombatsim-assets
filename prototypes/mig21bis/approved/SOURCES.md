# MiG-21bis source and reproduction notes

## Reference use

This original procedural model follows the single-seat 1986 MiG-21bis exterior study. The owner study pack supplied the Izdeliye 75 dimensions, three-view and photographs. Side and upper views informed the intake, pitot joint, canopy framing, metal seams and delta wing. Opposing views informed the wheel wells, doors, aft fairings, exhaust and five station mounts. The final inspection used the M03, M04, M13, C07 and C16 views for the outer wing fences and T09, M10 and T11 for the nose paint boundary. Worn ZSh-5 helmet and KM-34 mask studies informed the pilot. These references were used for observation only. No reference imagery, third-party meshes or baked photographs are included.

The study uses a 15.76 m length including the probe, 7.154 m span, 4.125 m height, 4.71 m wheelbase and 2.69 m track. These are visual modeling targets. The neutral finish, 21 and 7521 are interchangeable study markings. Internal supports, motions and concealed detail are visual approximations.

## Reproduction scope

The final generator starts from original authored component meshes and finished KTX2 maps. The mesh inputs are stored in [source/inputs](source/inputs) as named NumPy arrays with JSON layouts, part ranges and route landmarks. The source directory has the final modeling, reduction, rigid binding, pose, crew fitting and preview code with file access adapted to this standalone layout. Earlier authoring workspaces, texture painting history, private studies and intermediate exports stay local.

- [Airframe](source/model.py) and [rigid bindings](source/build.py) assemble the shell, doors and landing gear. [Forming](source/forming.py) and [brake seats](source/brake_seats.py) fit the well and brake surfaces.
- [Reductions](source/reduce.py) build the three lower detail levels, including the outer fences and upper nose mapping. [Pilot fitting](source/levels.py) builds the seated pilot and adjusts the first reduced level. Run `python -B crew/fitted.py` for the pilot alone.
- [Gear motion](source/kin.py) and [sampling](source/schedule.py) produce the local and editor poses. [Preview assembly](source/preview.py) mounts the pilot, decodes the maps, and binds the five clips. The locked packet and Unreal captures are retained acceptance outputs.
- [Movie checks](movie_checks.json), [packet checks](review_export.json), [Blender playback](playback.json) and the [fit measurements](fitted_crew.json) record the approved checks. Frame register digests identify retained local evidence. The published subset is enumerated in [review.json](review.json).

The rebuild was checked on 64-bit Windows with CPython 3.12.10, NumPy 2.5.5 and Pillow 13.0.0. Preserve file bytes when checking out the snapshot. Floating-point and PNG encoder differences on other platforms may change hashes. The source arrays are numerical data and load without pickle. The original authorship and licensing terms for the meshes also apply to the input mesh data.
