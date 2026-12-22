# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Matched UE 5.9 views of the working surfaces and their attachment points."""
import importlib.util
import json
import math
from pathlib import Path
from types import SimpleNamespace
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
views = {
    "bay": [
        ("joint",(-.38,1.22,2.125),(-1,.16,.055),11,5,2.15),
        ("seam",(-.39,.96,2.193),(-1,.14,.15),10,5,2.15),
        ("bearing",(.457,-.952,1.055),(.16,.55,-1),8,4,2.1),
        ("shoes",(.034,-1.088,.86),(.54,.13,-1),9,4,2.1),
        ("outer_gear",(1.824,-2.05,.79),(1,.33,-.19),23,5,2.0),
        ("main_detail",(-1.64,-2.06,.77),(.6,.88,-.34),22,5,2.1),
        ("nose_detail",(-.1,3.49,.866),(.72,-.47,-.36),24,5,2.15),
        ("walkaround",(-.87,-2.,.91),(.36,.64,-.56),35,4,2.35),
        ("rack",(-2.405,-2.13,1.047),(-1,.2,-.36),10,3.5,2.2),
        ("hinge_cover",(1.758,-2.07,1.105),(-.7,.67,-.48),10,3.6,2.35),
        ("hub",(-1.82,-2.06,.32),(.98,.34,-.09),32,2,1.95),
        ("gear",(-1.53,-2.04,.65),(.84,-.74,-.11),38,3.9,2.2),
        ("elbow",(-1.46,-1.98,1.01),(.69,-1,-.38),21,3.4,2.25),
        ("neutral_edge",(2.56,-3.05,1.318),(-.34,-1,-.065),15,4.5,1.94),
        ("brace",(-1.49,-1.995,.977),(.21,1,-.32),20,3.5,2.2),
        ("bogie",(-1.62,-2.01,.683),(.47,1,-.18),34,4,2.1),
        ("hangers",(-2.405,-2.13,.988),(.56,1,-.4),15,3.5,2.25),
        ("scissors",(-1.719,-2.12,.88),(.85,-.6,-.17),13,3.6,2.2),
        ("stance",(-.12,1.22,1.48),(-.84,1.28,-.10),48,15,1.72),
    ],
    "brakes": [
        ("brake_open",(.47,-1.15,.84),(.55,.88,-.54),15,5,2.3),
        ("jack",(-.455,-1.25,.979),(-.54,-1,-.37),13,5,2.2),
        ("edges",(2.03,-2.9,1.32),(.48,-1,.13),34,5,2.1),
        ("tail_edge",(-1.36,-5.76,1.44),(-.82,-1,.13),26,5,2.1),
        ("aileron",(2.59,-2.9,1.299),(.58,-1,.12),14,3.5,2.0),
        ("end_rib",(2.56,-3.08,1.276),(-.59,-1,-.07),14,3.7,2.1),
        ("stabilator",(-1.83,-6.01,1.426),(-.87,-1,-.19),16,3.5,2.1),
        ("paddle",(.45,-1.145,.815),(0,1,-1),24,4,2.2),
    ],
    "transit":[("fold",(-1.25,-2.04,.89),(-.31,.53,-.8),29,5,2.2),
               ("bend",(-1.34,-1.99,1.05),(.13,1,-.45),22,3.6,2.3)],
    "doors":[("panels",(-.92,-2.08,1.04),(.17,.11,-1),27,5,2.15)],
    "flush":[("brake_closed",(.336,-1.23,1.04),(.47,.64,-1),15,5,2.25)],
}


def apply_brace(rig,components,state,source):
    # The hiked view inherits the parked links with a rotated aircraft root.
    key = state if state in ("mid","doors","stowed") else "parked"
    log = rig.data.setdefault("braces",{})
    if state in log or state=="hiked":
        return
    data = json.loads((HERE/"_renders"/"braces.json").read_bytes())
    assert source == data["sha256"]
    parts,ue = components(),rig.ue
    errors = {}
    for name,pose in data["poses"][key].items():
        c = parts[name]
        local = pose["local"]
        c.set_relative_location(ue.Vector(*local[:3]),False,True)
        c.set_relative_rotation(ue.Quat(*local[3:]).rotator(),False,True)
        matrix = c.get_world_transform()
        points = [rig.scene.position(ue.MathLibrary.transform_location(matrix,ue.Vector(*v)))
                  for v in ((0,0,0),(100,0,0),(0,100,0))]
        errors[name] = max(math.dist(a,b) for a,b in zip(points,pose["world"]))
    assert len(errors)==4 and max(errors.values())<.002,errors
    log[state] = errors


if "focused" in globals():
    views = focused
spec = importlib.util.spec_from_file_location("whole_views",HERE.parent/"whole_aircraft"/"views.py")
inspection = importlib.util.module_from_spec(spec)
inspection.__file__ = __file__
inspection.focus_views = SimpleNamespace(views=views,apply=apply_brace,keep=globals().get(
    "capture",("ue5","nosegear","main","brakes","racks","deflected","pitch","open")),
    names={row[0] for group in views.values() for row in group})
spec.loader.exec_module(inspection)
