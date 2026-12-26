# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Close inspection takes for the handoff, separate from the unforced crossings."""
import math

from paths10 import dump
from itinerary import CENTER, point, HFOV, size_at

# Clip times are resampled to fit the review. Playback is not a timing spec.
TAKES = [
    ("hood", 0, 84, (0., 2.30, 2.01), (-1., .38, .40), 6., 46., 0., 5., False),
    ("aux", 1, 72, (-.68, -3.49, 1.65), (-1., .43, .1), 4.65, 34., 5., 11.5, False),
    ("nozzles", 1, 96, (0., -6.96, 1.66), (.09, -1., .08), 4.4, 33., 5.8, 11.2, False),
    ("wheels", 1, 120, (0., -1.7, 1.), (.18, 1., -.63), 8.7, 52., 15., 21., True),
    ("nose", 2, 96, (0., 3.47, 1.1), (-1., .23, -.39), 6.35, 44., 34.35, 40.6, False),
    ("roll", 2, 84, (0., -3.80, 1.68), (.18, -1., .2), 10.98, 55., 22.8, 22.8, False),
    ("limited", 1, 72, (-.412, -1.21, .89), (-1., -.31, -.39), 3.5, 35.2, 29.65, 0., True),
    ("full", 1, 72, (-.412, -1.21, .89), (-1., -.31, -.39), 3.5, 35.2, 29.65, 34.35, False),
    ("extend", 3, 96, (0., -.15, 1.5), (.78, .66, -.6), 18., 53., 34.35, 41., True),
    ("reset", 0, 72, (0., .44, 1.69), (-1., .83, .32), 16.5, 54., 118., 118., False),
]


def mechanical(cfg):
    for name,lod,count,aim,ray,d,lens,start,end,mount in TAKES:
        for j in range(count):
            u = j/(count-1.)
            s = (1.-math.cos(math.pi*u))*.5
            pose = dict(force=lod, take=name, sample=j, with_fixture=mount)
            t = start + u*(end-start)
            if name == "roll":
                pose["asymmetric"] = math.cos(2.*math.pi*s)
            if name == "limited":
                # Reverse the same actuator path after a short hold at 30°.
                r = min(1., min(u,1.-u)*2.6)
                t = start + (cfg["limited"]-start)*r
            x,y,z = ray
            if name in ("reset", "hood"):
                y += .38*(s-.5)
                z += .08*(s-.5)
            v = point(aim,(x,y,z),d,lens,t,"sky",1.76,name not in ("reset","hood"))
            yield f"motion_{name}_{j:03}",dict(v, **pose)


def measure_shells(rig, levels):
    # UE-local, pre-yaw centimetres. Record the actual *built* static buffers.
    results = {}
    for i,air in levels.items():
        mesh = air.parts["Shell_fixed"].static_mesh
        values = []
        for k in range(mesh.get_num_sections(0)):
            pts, *_ = rig.ue.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,k)
            values.extend([(p.x,p.y,p.z) for p in pts])
        results[i] = dict(vertices=len(values), bounds_cm=[[f(z) for z in zip(*values)] for f in (min,max)])
    dump(rig.out/"shells.json",results)


def retest(cfg):
    # Questions raised in the independent inspection. LOD0 and the maps
    # remain fixed. Use separate forced and at-threshold pairs.
    for k,tag,ray,t in [(1,"bay", (-1., .52, -.47),18.),
                        (2,"rear", (.001,-1.,.02),8.45),
                        (2,"probe", (-1.,-.09,-.19),22.),
                        (3,"plan", (-.000001,0.,1.),22.)]:
        for i in (k-1,k):
            v = point(CENTER,ray,size_at(1.)/cfg["limits"][k],HFOV,t,"sky",1.76,True)
            yield f"verify_{tag}_{i}",dict(v,force=i,view=tag,pair=k)
    for i in range(4):
        for side,sign in (("L",-1),("R",1)):
            v = point((sign*3.82,-2.24,1.33),(-.000001,0.,1.),4.6,42.,22.,"sky",1.76,True)
            yield f"adapter_{side}_{i}",dict(v,force=i)
    for i in (0,1):
        v = point((-.638,1.094,1.50),(-.245,1.,.027),4.4,25.,0.,"sky",1.62,True)
        yield f"splitter_{i}",dict(v,force=i,direction=(-330,960,150))
