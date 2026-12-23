# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check all baked ground poses, keeping unloaded wheel spin and tyre compression distinct."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths10 import *
from fit10 import Assembly,Clip,pose
from mathutils import Vector
import math

root=work(sys.argv[-1])
a=Assembly(root/NEW[0])
c=Clip(root/NEW[2])
times=c.channels['F5E_1986','translation'][0]
assert len(times)==961
names={k for k,f in c.channels}
result=dict(file=digest(root/NEW[2]),timesteps=len(times),contact={})
steps=[pose(a,c,t,names) for t in times]
for name in ('Carcass_Nose','Carcass_Main_L','Carcass_Main_R'):
    vs=a.geom[name][0]
    dr=0.
    if name in a.morph:
        import bpy
        dr=bpy.data.objects[name].data.shape_keys.key_blocks[1].value
        vs=[v.lerp(u,dr) for v,u in zip(vs,a.morph[name])]
    w='Wheel_'+name[8:]
    height=[]
    travel=0.
    turn=0.
    prev=None
    for state in steps:
        mat=a.world(name,state)
        height.append(min(mat[2][0]*q.x+mat[2][1]*q.y+mat[2][2]*q.z+mat[2][3] for q in vs))
        pos=mat.translation
        rot=state[w].to_quaternion()
        if prev is not None:
            pt,last=prev
            travel+=(pos-pt).length
            turn+=2*math.acos(min(1.,abs(last.dot(rot))))
        prev=(pos,rot)
    result['contact'][name]=dict(lowest_mm=[min(height)*1000,max(height)*1000],
       distance_m=travel,absolute_spin_rad=turn,morph=dr,effective_radius_m=travel/turn)
print(result)
dump(root/'tyre.json',result)
