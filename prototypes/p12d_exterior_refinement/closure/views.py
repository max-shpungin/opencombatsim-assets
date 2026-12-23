# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Matched views of the parked hook, canopy closure and gear well returns."""
from pathlib import Path
import importlib.util
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("inspection_v6",HERE.parent/"underside"/"views.py")
inspection = importlib.util.module_from_spec(spec)
inspection.__file__ = __file__
inspection.capture = ("ue5","racks")
inspection.focused = {
    "bay":[
        ("vanes",(-.736,-3.546,1.564),(-1,.37,.24),18,4,2.1),
        ("vents",(.736,-3.546,1.564),(1,-.48,.13),18,4,1.86),
        ("intake",(.647,1.002,1.495),(.44,1,.16),20,5,1.85),
        ("liner",(-.64,.945,1.495),(-.41,1,-.04),17,5,2.05),
        ("intake_axis",(.609,.4,1.496),(.031,1,.008),14,6,2.08),
        ("joint",(-.38,1.22,2.125),(-1,.16,.055),11,5,2.15),
        ("seal_left",(-.435,1.307,2.092),(-1,.16,.055),7,3,2.1),
        ("seal_right",(.435,1.307,2.092),(1,-.45,-.09),7,3,2.1),
        ("jaw",(-.01,-4.916,1.01),(-1,-.33,-.43),9,3.5,2.25),
        ("shoe",(0,-4.93,1.016),(.65,-1,-.85),9,3.2,2.25),
        ("throat",(0,-4.946,1.007),(.84,.7,-.27),7,3.6,2.2),
        ("installation",(0,-4.18,1.033),(-.44,-.55,-1),26,5,2.15),
        ("cap",(-.03,-6.61,1.989),(-.94,-1,.47),13.5,3.9,1.83),
        ("cap_side",(.01,-6.52,1.977),(1,-.2,.02),12,5,1.95),
        ("pipes_skin",(-.343,-6.555,1.712),(-1,-.81,.46),16,4.1,1.95),
        ("cases",(0,-6.61,1.776),(.44,-1,.58),24,5.3,1.97),
        ("direct",(0,-6.82,1.88),(0,-1,.075),13,4.2,1.93),
        ("shoulder",(.42,-6.59,1.85),(1,-.32,.51),13.5,3.9,1.98),
        ("bay_aft",(.92,-2.05,1.161),(-.31,-1,-.24),25,4,2.3),
        ("bay_front",(-.92,-2.05,1.161),(.29,1,-.24),25,4,2.3),
        ("gear",(-1.53,-2.04,.65),(.84,-.74,-.11),38,3.9,2.2),
        ("rim",(.66,-2.284,1.13),(-.26,-1,-.21),16,3.3,2.35),
    ],
    "open":[("lift",(-.38,1.22,2.165),(-1,.31,.17),18,3.6,1.95),
            ("inlets",(-.736,-3.546,1.564),(-1,.37,.24),18,4,2.1)],
    "transit":[("swing",(1.05,-2.05,1.03),(-.32,-.72,-.8),27,4.5,2.25)],
    "flush":[("lands",(-.975,-2.07,1.108),(.04,-.46,-1),30,4.6,2.1)],
}
spec.loader.exec_module(inspection)
