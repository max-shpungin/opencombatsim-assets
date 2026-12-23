# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""UE 5.9 whole-aircraft inspection at the v3 camera and light positions."""
import importlib.util
import json
import math
import os
import sys
from pathlib import Path
sys.dont_write_bytecode=True
here=Path(__file__).resolve()
if "--match-canopy" in sys.argv:
    os.environ["OCS_MATCH_CANOPY"]="1"
joins=globals().get("canopy_review",False) or os.environ.get("OCS_MATCH_CANOPY")=="1"
focus=globals().get("focus_views")
root=here.parents[3]
base=root/"prototypes/p12c_f5e_hero_exterior/inspect_ue.py"
sys.path[:0]=[str(root/"tools/proto"),str(root/"prototypes/ue5_harness")]
spec=importlib.util.spec_from_file_location("p12c_ue",base)
test=importlib.util.module_from_spec(spec)
test.__file__=str(here)
spec.loader.exec_module(test)
test.HARNESS=root/"prototypes/ue5_harness"
doors=json.loads((test.OUT/"doors.json").read_bytes())
assert test.SHA==doors["sha256"]


def review(rig):
    original=rig.snap
    ue=rig.ue
    def components():
        return {a.get_actor_label():a.get_component_by_class(ue.SceneComponent)
                for a in rig.actors.get_all_level_actors()}

    def snap(key):
        f=rig.data["frames"][key].copy()
        if focus:
            focus.apply(rig,components,f["state"],test.SHA)
        if key in (focus.keep if focus else ("ue5","bay","side","open","return_closed","tail","front","aperture","pitch","plan")):
            yield from original(key)
        else:
            del rig.data["frames"][key]
        def add(n,a,d,h,r=5.,light=1.4):
            if focus and n not in focus.names:
                return
            if joins and n not in ("windshield","glass","open_ramp","nose_match","glance",
                                    "deck_raised","clean","rear_frame","head_on","shoulder","open_frame",
                                    "open_profile","heel","apron"):
                return
            rig.light(light)
            eye=[1000*(v+r*u/math.hypot(*d)) for v,u in zip(a,d)]
            x,y,z=d
            rig.view(n,None,eye,math.degrees(math.atan2(-z,math.hypot(x,y))),h,yaw=math.degrees(math.atan2(-x,-y)))
            rig.data["frames"][n].update(aim_rfu_m=a,range_m=r,state=f["state"])
            yield from original(n)
        if focus:
            for args in focus.views.get(key,()):
                yield from add(*args)
        if key=="bay":
            yield from add("glass",(.08,1.87,2.14),(1,.25,.18),38)
            yield from add("pipes",(0,-6.98,1.68),(-.39,-1,.12),26,5,2.)
            yield from add("fin",(0,-5.98,2.66),(1,-.78,.54),51)
            yield from add("fin_detail",(0,-5.56,3.48),(1,-.42,.17),22,5,1.7)
            yield from add("windshield",(0,2.9,1.93),(-.55,1,.64),34,5,1.95)
        if key=="lip":
            parts=components()
            rig.data["deflectors"]={}
            for label,state in doors["visual_states"].items():
                errors={}
                for name,pose in state.items():
                    c=parts[name]
                    c.set_relative_rotation(ue.Quat(*pose["relative_ue_quat"]).rotator(),False,True)
                    matrix=c.get_world_transform()
                    axes=[rig.scene.position(ue.MathLibrary.transform_location(matrix,ue.Vector(*v)))
                          for v in ((0,0,0),(100,0,0),(0,-100,0))]
                    errors[name]=max(math.dist(a,b) for a,b in zip(axes,pose["axes_cm"]))
                assert max(errors.values())<.002,errors
                rig.data["deflectors"][label]=errors
                if label in ("closed","raised"):
                    f["state"]=label
                    yield from add("deck_"+label,(0,4.84,1.5),(-.31,.68,.94),14.,5,1.45)
                    yield from add("nose_"+label,(0,4.2,1.63),(.55,.78,1),51.,5,1.6)
        if key=="open":
            if joins:
                yield from add("open_frame",(0,1.26,2.24),(-1,.42,.23),22,5,1.95)
                yield from add("open_profile",(0,1.85,2.36),(-1,0,0),14,12,1.95)
            yield from add("tub",(0,1.88,2.07),(.6,.5,1),33,5,1.95)
            yield from add("alcone",(0,0,2.02),(1,0,.027),21,44,1.8)
            yield from add("tail_match",(0,-5.87,2.35),(1,0,.027),18,18,1.8)
            yield from add("open_ramp",(.1,2.,2.),(.96,.49,.22),47,5,1.85)
        if key=="side":
            if joins:
                yield from add("rear_frame",(-.14,1.265,2.235),(-1,.18,.115),15,5,2.15)
                yield from add("head_on",(0,2.94,1.924),(0,1,0),10,14,1.85)
                yield from add("shoulder",(0,3.04,1.906),(-.34,1,.30),18,5,2.15)
                yield from add("heel",(-.36,1.29,2.12),(-1,-.48,-.012),12,5,2.15)
                yield from add("apron",(0,2.14,1.99),(-1,.48,-.035),29,5,2.15)
            yield from add("nose_match",(0,3.98,1.62),(1,.025,.027),21,18,1.8)
            yield from add("glance",(0,2.,2.07),(-1,.32,.12),38,5,2.15)
            yield from add("flightline",(0,.34,1.65),(1,.58,.08),48,17.5,1.7)
        if key in ("side","pitch"):
            yield from add("fixed_"+f["state"],(0,-5.65,3.),(1,0,0),27,9,1.8)
        if key=="flush":
            parts=components()
            poses=json.loads((test.OUT/'poses.json').read_bytes())['samples']
            def set_subset(pose):
                for name,val in poses[pose]['local'].items():
                    if name.startswith(("Rudder","Aileron_","J85_Feather_","Stabilator_")):
                        parts[name].set_relative_rotation(ue.Quat(*val[3:]).rotator(),False,True)
            set_subset('parked')
            f["state"]="stowed with neutral controls and equal nozzle openings"
            yield from add("neutral_chase",(0,-.7,1.5),(.58,-1,.21),58,12)
            yield from add("above",(0,0,1.55),(.33,-.49,1),55,22)
            yield from add("rear",(0,-.3,1.72),(.63,-1,.37),56,15.7)
            yield from add("clean",(0,.05,1.8),(-1,.95,.23),53,15)
            yield from add("wing_join",(-.65,-2.34,1.6),(-.53,-.9,.52),57)
            yield from add("underside",(0,-1.72,1),(.1,.26,-1),83,6.5,2.)
            yield from add("rudder",(0,-5.7,2.62),(1,-.82,.02),45,5,1.7)
            set_subset('stowed')
        rig.light(f["light"])
    rig.snap=snap
    yield from test.inspect(rig)

if "OCS_INSPECT" in os.environ:
    import inspection_editor as rig
    rig.iterator=review(rig)
else:
    test.launch()
