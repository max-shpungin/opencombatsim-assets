# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Find a source surface under an RFU inspection camera."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit49 import *
def frame(a,t=0,index=0,only=None):
    pose=to_world(a.ob,a.keyframe(t,index))
    chunks=[];ids=[];total=0
    for n,p in a.rows.items():
        if only and n not in only:continue
        xyz=apply(p[:,:,:3],pose[a.driver[n]])
        chunks.append(xyz)
        ids.append((total,n));total+=len(p)
    pts=np.vstack(chunks).reshape(-1,3);tri=np.arange(len(pts)).reshape(-1,3).tolist()
    bvh=tree(pts,tri)
    def hit(start,axis,back=False,limit=1,skip=(21,),distance=22.):
        start=Vector(start);d=Vector(axis).normalized()
        m=0
        for k in range(40):
            pos,nrm,ix,r=bvh.ray_cast(start,d,distance)
            if pos is None:return
            idx,n=ids[bisect.bisect_right(ids,(ix,'~'))-1]
            j=ix-idx
            c=a.mat[n][j]
            if (back or nrm.dot(d)<0) and c not in skip:
                yield (n,j,int(c),np.array(pos),nrm.dot(d),float(r))
                m+=1
                if m>=limit:return
            start=pos+d*.000003
            distance-=r+.000003
            if distance<=0:return
    return hit
def sight(cam,i,j):
    x,y,z=np.array(cam['eye_rfu_mm'])*.001
    start=np.array([x,z,-y])
    p=math.radians(cam['pitch']);y=math.radians(cam['yaw'])
    d=np.array([math.sin(y)*math.cos(p),math.sin(p),-math.cos(y)*math.cos(p)])
    right=np.array([math.cos(y),0,math.sin(y)])
    up=np.cross(right,d)
    span=2*math.tan(math.radians(cam['hfov'])*.5)
    v=d+span*((i-.5)*right+(.5-j)*9/16*up)
    return start,v
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:]
    path,key=args[:2]
    cam=load(work/path/'detail/run.json')['frames'][key]
    for variant in (True,False):
        a=Ship(variant)
        hit=frame(a,cam['t'])
        print(a.sha[:9])
        for s in args[2:]:
            i,j=map(float,s.split(','))
            result=list(hit(*sight(cam,i,j),limit=2))
            print(s,' '.join(f'{n}[{ix}]:{m} '+str(((p+[0,0,7.3405])*1000).round(1).tolist()) for n,ix,m,p,b,r in result))
