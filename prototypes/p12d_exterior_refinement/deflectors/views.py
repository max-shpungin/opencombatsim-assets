# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""UE 5.9 Interchange check on the master with the gauges hidden for photography."""
import importlib.util
import json
import math
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT/"prototypes/ue5_harness"),str(ROOT/"tools/proto")]
spec = importlib.util.spec_from_file_location("p12c_ue",ROOT/"prototypes/p12c_f5e_hero_exterior/inspect_ue.py")
test = importlib.util.module_from_spec(spec)
test.__file__ = __file__
spec.loader.exec_module(test)
test.HARNESS = ROOT/"prototypes/ue5_harness"
states = json.loads((test.OUT/"doors.json").read_bytes())
assert states["sha256"] == test.SHA


def focus(rig):
    ue = rig.ue
    capture = rig.snap

    def shot(name,aim,direction,fov,state,light=1.):
        rig.light(light)
        x,y,z = direction
        eye = [1000*(a+5*v/math.hypot(*direction)) for a,v in zip(aim,direction)]
        pitch = math.degrees(math.atan2(-z,math.hypot(x,y)))
        yaw = math.degrees(math.atan2(-x,-y))
        rig.view(name,None,eye,pitch,fov,yaw=yaw)
        rig.data["frames"][name].update(aim_rfu_m=aim,range_m=5.,state=state)
        yield from capture(name)

    def snap(key):
        if key=="ue5":
            yield from capture(key)
        else:
            del rig.data["frames"][key]
        if key!="lip":
            return
        parts = {a.get_actor_label():a.get_component_by_class(ue.SceneComponent)
                 for a in rig.actors.get_all_level_actors()}
        rig.data["deflectors"] = {}
        for label,doors in states["visual_states"].items():
            errors = {}
            for name,pose in doors.items():
                c = parts[name]
                c.set_relative_rotation(ue.Quat(*pose["relative_ue_quat"]).rotator(),False,True)
                matrix = c.get_world_transform()
                axes = [rig.scene.position(ue.MathLibrary.transform_location(matrix,ue.Vector(*v)))
                        for v in ((0,0,0),(100,0,0),(0,-100,0))]
                errors[name] = max(math.dist(a,b) for a,b in zip(axes,pose["axes_cm"]))
            assert max(errors.values())<.002,errors
            rig.data["deflectors"][label] = errors
            yield from shot("quarter_"+label,(-.19,4.77,1.56),(-.77,.87,.38),14.,label,1.65)
            if label in ("closed","raised"):
                yield from shot("ramp_"+label,(0,4.8,1.56),(.12,1,.28),19.,label)
                yield from shot("grazing_"+label,(0,5.01,1.54),(-.024,1,-.035),13.,label,2.2)
                yield from shot("plan_"+label,(0,4.58,1.47),(-.16,.03,1),24.,label)
                yield from shot("side_"+label,(0,4.2,1.5),(-1,.72,.10),51.,label,1.65)
            if label == "raised":
                yield from shot("well_raised",(-.26,4.96,1.55),(.52,-.84,.92),6.6,label,1.6)
                yield from shot("lip_raised",(.26,4.95,1.53),(-.25,1,.82),6.8,label,1.6)
                yield from shot("orbit_raised",(0,4.69,1.54),(-1,.41,1.5),33.,label,1.35)
            if label in ("closed","half","raised"):
                yield from shot("port_"+label,(-.25,4.88,1.53),(.57,.68,1.35),9.5,label,1.7)
                yield from shot("inside_"+label,(.233,4.9,1.565),(-.89,1.18,.93),8.6,label,1.5)
            if label in ("closed","raised"):
                yield from shot("rim_"+label,(-.26,4.8,1.56),(-.6,1.,.07),7.6,label,1.75)
                yield from shot("deck_"+label,(0,4.84,1.5),(-.31,.68,.94),14.,label,1.45)
        rig.light(1.)

    rig.snap = snap
    yield from test.inspect(rig)


if "OCS_INSPECT" in os.environ:
    import inspection_editor as rig
    rig.iterator = focus(rig)
else:
    test.launch()
