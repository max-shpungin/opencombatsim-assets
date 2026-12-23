# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check changed assemblies on the actual parked mesh and keyed motion."""
import sys,math,itertools
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths10 import *
from fit10 import Assembly,Contacts,Vector,Clip,pose
import clearance
from mathutils import Matrix
from reader import interpolate
import bpy

def inspect(root,fast):
    a=Assembly(root/NEW[0])
    clip=Clip(root/NEW[1])
    results=dict(park=a.sha,motion=digest(root/NEW[1]))
    def report(name,c):
        results[name]=dict(pairs=c.count,hits=c.hits)
        print(name,c.count,sorted(c.hits),flush=True)
        dump(root/'sweep.json',results)
    def sweep(name,edges,start,end,hz):
        c=Contacts(a)
        movable={k for k,f in clip.channels}
        parts=set(sum([list(e) for e in edges],[]))
        fixed={k:a.tree(k) for k in parts-movable}
        steps=round((end-start)*(6 if fast else hz))
        for i in range(steps+1):
            t=start+(end-start)*i/steps
            p=pose(a,clip,t,parts&movable)
            trees=dict(fixed)
            for m,n in edges:c.pair(m,n,t,p,trees)
        report(name,c)
    for h in 'LR':
        leaf='SpeedBrake_'+h
        axle=a.world('Station_4',{}).translation
        from fit10 import region
        from mathutils.bvhtree import BVHTree
        mesh=bpy.data.objects[leaf].data
        verts,faces=a.geom[leaf]
        only=[f for f,t in zip(faces,mesh.loop_triangles)
              if t.normal.z<0 and .042<max(verts[k].x for k in f)-min(verts[k].x for k in f)<.069
              and max(verts[k].y for k in f)-min(verts[k].y for k in f)>.009]
        assert len(only)==144,len(only)
        tr=BVHTree.FromPolygons([a.world(leaf,{})@v for v in verts],only,all_triangles=True)
        m=a.world(leaf,{})
        hit=[]
        for x in (-.126,-.044,.04,.122):
            for i in range(8):
                q=m@Vector((x,-.043-.087*i,-.1))
                hit.append(int(tr.ray_cast(q,(0,0,1),.3)[0] is not None))
        coverage=[]
        for i in range(60):
            d=8.253+.0113*i
            left=.289+max(0,d-8.686)*.272
            for j in range(30):
                x=left+(.616-left)*(j+.5)/30
                q=Vector((x*(-1 if h=='L' else 1),7.3405-d,.82))
                coverage.append(int(tr.ray_cast(q,(0,0,1),.45)[0] is not None))
        print(h,hit,sum(coverage),flush=True)
        result={}
        for stop in (30,45):
            gap=5.
            for j in range(stop*2+1):
                matrix=a.world(leaf,{leaf:a.rotate(leaf,j/2)})
                for v in a.geom[leaf][0]:
                    q=matrix@v-axle
                    if abs(q.y)<2.05:gap=min(gap,math.hypot(q.x,q.z)-.225)
            result[str(stop)]=round(gap*1000,3)
        results['skin_'+h]=dict(probes=hit,skin_triangles=len(only),planned_rays=len(coverage),struck=sum(coverage),fixture_sample_min_mm=result)
        print(results['skin_'+h])
        aux=['Aux_'+h+'_'+str(i) for i in range(8)]
        sweep('tip_'+h,[('LeadingEdgeFlap_'+h,'Light_Wing_'+h)],26.5,32.2,45)
        sweep('landing_'+h,[('Light_Landing_'+h,n) for n in
            ['Light_Bay_'+h,'Light_White_'+h,'Airframe','Duct_'+h,'Diverter_'+h,
            'WingBox_'+h,'Fittings','BrakeWell_'+h,'Station_Inbd_'+h]],37.0,42.1,60)
        sweep('bank_'+h,list(itertools.combinations(aux,2))+[(l,n) for l in aux for n in
            ['Airframe','Duct_'+h,'WingBox_'+h,'Fittings','AuxBearing_'+h]],5,12.7,30)
        sweep('brake_'+h,[(leaf,n) for n in ['Airframe','BrakeBearing_'+h,'BrakeJack_'+h,
               'BrakeRod_'+h,'BrakeWell_'+h,'MainWell_'+h,'Station_CL','Duct_'+h,
               'MainDoor_Inboard_'+h,'MainDoor_Strut_'+h]],29.5,34.65,60)
    report('chute',clearance.chute(a,fast))
    report('flight',clearance.flight(a,fast))
    dump(root/'sweep.json',results)

if __name__=='__main__':inspect(work(sys.argv[-1]),'--quick' in sys.argv)
