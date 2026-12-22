# P-12c · F-5E exterior assembly

One 1986 USAF single-seat Tiger II with shark nose, enlarged extensions, Improved seat and seven hardpoints. The E tooling and the ground plane use metres, right, forward, up. All station distances start at the probe. Preserve the P-06 runtime fixture and the two original P-12 generators. This source milestone precedes the P-11s cockpit, crew fitting, finish, LODs and packaged texture work.

## Geometry authority

All 15 views in the local `f5e_f2_exterior_stores` pack were inspected. Numbers below refer to its manifest. Study images and overlays stay local in `_renders`.

* 01 (T.O. 1F-5E-1 Fig. 1-2), 03 (NASA CR-158936 Fig. 3), owner_01 and the pack inventory define plan, front, side, axes, low stabilators, dual exhausts, attachment layout and primary dimensions. Use the manual's 5.156 m wheelbase over the rounded NASA 5.17 m. Compare the silhouettes at a single scale per plate. The plate tanks, rails, wheel depictions and ground lines differ.
* 04–06 compare forebody, LEX and flattened sections. Test the 3.71 m ramp against 08 (527th TFTAS, stance and finish), 11 (paired troughs) and 13 (collar, pressure sill, swept splitter and lip). The port view and head-on view discriminate the splitter gap from paint. 07 is a later N used for open canopy and gear relationships only. 02, 09 and 10 distinguish the F stretch, single gun and second seat. No F shell or fences.
* 12 and owner_02 constrain gear, scissors, rack and ventral brake presentation. Owner_02 mixes operators and variants. Use it for construction only. The photo does not resolve the number of perforations. Keep P-12b's tested pattern. Loaded diagnostic solids establish only the envelope sampled at each actual shoe or rail. No production store geometry or release claim.
* Local USAF-TO-1F-5E-1-1984, Section I, “Nose Gear Strut Hike-Dehike” specifies 13 inches and dehike before entering the well. “Auxiliary intake doors” places the panels above the wing trailing edge and gives independent CADC opening near Mach 0.375 on descent and closing near 0.4 on acceleration. These are external state inputs. Photographs cannot establish the precise link curves.
* P-11a `cockpit_audit.json` interfaces and `protected.json` govern the front eye, pan, panel and sight. Use P-10a bow and sill geometry and P-10c Improved E seat source. A single-seat rear pressure wall and shelf replace the temporary tub. P-12-audit `measurements.json` and Track A B04 at 6ad30e1 govern part names, attachment frames, signed rotation and linkage testing. Recheck against the completed E cockpit in P-11d.

The target is an installed exterior viewed from 5 m. Sight and console forms represent the exterior installation. They have no interactive avionics. The original 4K paint and 2K transfer generators remain the pigment sources. No external mesh, material, reference pixels or baked manual art enter the aircraft.
