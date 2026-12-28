# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Finish surfaces uncovered when the instructor crosshead is omitted."""
import numpy as np
from structure import SHELL,unit
from quadrants import Batch
from sill_fit import bodies,surface
from relief_cost import bridge


def apply(a,sheet,repack):
    # The entire grip roll belongs to E3 black rubber. Keep the chart
    # clear of the neighboring metal inlay, including its mip gutter.
    for name,y,z in [('Pilot',-168,-1220),('Instructor',2,-1128)]:
        k=(name+'Canopy_Frame',SHELL)
        v,n,t,f=a.unpack(k)
        p=v-[383,y,z]
        mask=(p[:,2]>125.39)&(p[:,2]<130.01)&(np.linalg.norm(p[:,:2],axis=1)>11)
        mask&=(t[:,0]>1359)&(t[:,0]<1457)
        assert mask.any() and np.array_equal(mask[f].any(1),mask[f].all(1))
        t[mask,0]-=1024
        a.put(k,v,n,t,f)
    # Terminate the existing tube at the former crosshead with an end cap.
    # The original joint's last loop was open on the removed block side.
    b=Batch(a,('EjectionSeat_Rear','Northrop_Albedo_PBR'))
    ids,count,lo,hi=bodies(b.v,b.f)
    body=(abs(hi[:,1]-538.699)<.02)&(count==125)
    assert body.sum()==1
    idx=np.unique(b.f[body[ids]])
    q=b.v[idx]
    u=np.array([1.,0,0])
    w=unit(np.array([0,1.,.12]))
    v=np.cross(w,u)
    p=q[(q@w)>(q@w).max()-.01]
    p=np.unique(p,axis=0)
    assert len(p)==10
    center=p.mean(0)
    angles=np.mod(np.arctan2((p-center)@v,(p-center)@u)+.01,2*np.pi)
    p=p[angles.argsort()]
    r=unit(p-center)
    assert np.allclose(np.linalg.norm(p-center,axis=1),20,atol=.001)
    t=np.arange(24)*np.pi/12.
    d=np.cos(t[:,None])*u+np.sin(t[:,None])*v
    def edge(h,r):
        return center+h*w+r*d
    def band(p,q,n,m,left,right):
        a1=np.arange(len(p));a2=np.arange(len(q))+len(p)
        uv=np.vstack((left,right))
        b.add(0,surface(np.vstack((p,q)),np.vstack((n,m)),uv,bridge(a1,a2)))
    def chart(d,r):
        return [1280,707]+np.c_[d@u,d@v]*r
    low,high,cap=edge(2.7,20.5),edge(13,20.5),edge(14.7,18.8)
    band(p,low,unit(r-.24*w),d,chart(r,109),chart(d,99))
    band(low,high,d,unit(d+.12*w),chart(d,99),chart(d,71))
    band(high,cap,unit(d+.12*w),unit(.16*d+w),chart(d,71),chart(d,62))
    band(cap,(center+14.7*w)[None,:],np.broadcast_to(w,cap.shape),w[None,:],
         chart(d,62),np.array([[1280.,707.]]))
    b.end()


def expand(raw):
    # The paired streams overlap in a compact export. Give both copies
    # independent buffer views before editing the rear seat only.
    import layout,finish,rebalance
    from compact import compact
    a=layout.decode(raw)
    chunks=[]
    offset=0
    for view in a.doc['bufferViews']:
        i,j=view['byteOffset'],view['byteLength']
        chunk=a.blob[i:i+j]+bytes(-j%4)
        view['byteOffset']=offset
        offset+=len(chunk)
        chunks.append(chunk)
    a.blob=b''.join(chunks)
    return a


def finalize(raw):
    import finish,rebalance
    from compact import compact
    a=expand(raw)
    before=rebalance.count(a)
    apply(a,finish.sheet,finish.repack)
    finish.refresh(a)
    assert rebalance.count(a)==before+154<=250000
    return clear(compact(a.encode()))

def access_skins(a):
    # The two flush skins per station sit a tenth of a millimetre off
    # the pressure wall. Remove the entire patch, keep the backing intact.
    from structure import rfu
    from finish import repack,refresh
    for site,d in [('Front',1072),('Rear',1022)]:
        k=('CockpitTub_'+site,SHELL)
        v,n,t,f=a.unpack(k)
        ids,count,lo,hi=bodies(rfu(v),f)
        access=(abs(lo[:,1]-d+.1)<.02)&(abs(hi[:,1]-d+.1)<.02)
        access&=(abs(lo[:,2]+479)<.1)&(abs(hi[:,2]+303)<.1)
        assert sorted(count[access])==[16,16]
        assert sorted(np.sign(lo[access,0]))==[-1.,1.]
        wall=(abs(lo[:,1]-d)<.01)&(abs(hi[:,1]-d-14)<.01)
        assert wall.sum()==1 and np.max(hi[access,0])<hi[wall,0].item()
        repack(a,k,v,n,t,f,~access[ids])
        refresh(a)


def clear(raw):
    import layout,rebalance
    from compact import compact
    a=expand(raw)
    before=rebalance.count(a)
    access_skins(a)
    assert rebalance.count(a)==before-64<=250000
    return compact(a.encode())
