# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Additional UE views for a blind, whole-aircraft art review of frozen v7."""
from pathlib import Path
import importlib.util
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("director",HERE.parent/"underside"/"views.py")
inspection = importlib.util.module_from_spec(spec)
inspection.__file__ = __file__
inspection.capture = ("ue5","side","plan","front","open","nosegear","main","brakes","deflected",
                      "pitch","transit","hiked","tail","collar","aperture")
inspection.focused = {
    # Register existing named shots without duplicating their camera definitions.
    "catalog":[(key,) for key in ("deck_closed","deck_raised","windshield","glance",
                                   "flightline","clean","rear","wing_join","underside")],
    "bay":[("stance",(-.12,1.22,1.48),(-.84,1.28,-.10),48,15,1.72),
           ("metal",(.53,-2.90,1.59),(1,.32,.37),55,5,1.72)],
    "flush":[("bank",(0,-.16,1.67),(1,1.34,1.48),49,18,1.84)]
}
spec.loader.exec_module(inspection)
