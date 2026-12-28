# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Wrench-flat collar around F-2 toggle sleeves, in glTF mm.

After fitting the eight distinct APX round sleeves, use the six full lower flats and the original twelve-sided boss with
a single turned shoulder between the two. Keep the bore and its seat,
and every edge defining the footprint. The front lip stays separate.
A closed safety cover passes under the long shoulder at each edge.
Keep the original stepped relief on those nine switches.
"""
from collections import Counter
import numpy as np
from generate import unit
from land_stock import groups,zip_sectors


def die(block,f,rows):
    lo,hi=1382.5,1712.5
    ids=np.unique(f[rows])
    u,v=block[ids,6:].T
    h=v.max()
    assert min(u)>lo-.002 and abs(max(u)-hi)<.002 and min(abs(h-1438.5),abs(h-1518.5))<.002
    cut=rows[np.any(abs(block[f[rows],7]-(h-17.90))<.011,axis=1)]
    assert len(cut)==30
    lower,upper=[],[]
    for to,z,count in ((lower,h-16.24,6),(upper,h-37.03,12)):
        for i in range(count+1):
            use=(abs(v-z)<.018)&(abs(u-(lo+(hi-lo)*i/count))<.003)
            q=block[ids[use]]
            assert len(q) and np.ptp(q[:,:3],0).max()<.0005
            to.append(q[0])
    lower,upper=map(np.asarray,(lower,upper))
    a0=lower[:-1,:3].mean(0)
    b0=upper[:-1,:3].mean(0)
    axis=unit(b0-a0)
    assert abs(np.linalg.norm(b0-a0)-2.2)<.003
    r=unit(lower[:,:3]-a0)
    q=unit(upper[:,:3]-b0)
    assert np.max(abs(r-q[::2]))<.001
    out=[]
    for triangle in zip_sectors(6,12):
        tri=[]
        for row,j in triangle:
            src=upper if row else lower
            radial=q[j] if row else r[j]
            normal=unit(radial+(1.12 if row else .68)*axis)
            tri.append(np.r_[src[j,:3],normal,src[j,6:]])
        out.append(tri)
    out=np.array(out)
    p=out[:,:,:3]
    N=unit(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
    dot=np.sum(out[:,:,3:6]*N[:,None],axis=2)
    assert dot.min()>.67,dot.min()
    return cut,out.reshape(-1,8),b0


def apply(a,sheet,repack):
    from check_pass3 import Export
    model=Export(a.encode(),read_art=False)
    guarded={}
    for node in a.doc['nodes']:
        key=node.get('extras',{}).get('ocs_control_id','')
        if key.endswith('_guard') and not key.endswith('chart_guard'):
            pose=model.transforms[node['name']]
            guarded[key]=1000*pose[:3,3]+19.25*pose[:3,2]
    assert len(guarded)==9
    kept=set()
    for name,total in (('Pilot',31),('Instructor',7)):
        k=name+'_Panels','F2_hardware_Paint_PBR'
        v,n,t,f=a.unpack(k)
        ids=groups(v,f)
        flags=np.ones(len(f),bool)
        add=[]
        original=np.c_[v,n,t]
        for i,count in Counter(ids.tolist()).items():
            if count!=62:
                continue
            cut,extra,top=die(original,f,np.flatnonzero(ids==i))
            mount=model.transforms[k[0]]
            center=top@mount[:3,:3].T+1000*mount[:3,3]
            matched=[key for key,p in guarded.items() if np.linalg.norm(p-center)<.001]
            if matched:
                assert len(matched)==1 and matched[0] not in kept
                kept.add(matched[0])
                continue
            flags[cut]=False
            add.append(extra)
        assert len(add)==total
        points,index=np.unique(np.vstack(add),axis=0,return_inverse=True)
        runs=a.parts[k]['extras']['source_runs']
        assert len(runs)==1
        extra=(runs[0][0],index.reshape(-1,3)+len(v))
        merged=np.vstack((original,points))
        repack(a,k,*np.split(merged,[3,6],axis=1),f,flags,extra)
        print('Turned collars',name,total,len(extra[1])-(~flags).sum())
    assert kept==set(guarded)
