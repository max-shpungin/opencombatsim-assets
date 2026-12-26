# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Fixed chute boot. Fit the lead-in to the *reduced* spine. Keep the
machined opening, moving half, hinge, stops and internal guides in place.
"""
from scan49 import *
from surface import Surface

def housing(folder):
    file=folder/'Chute_Bay.npz'
    a=np.load(folder/'Airframe.npz')
    p,m=a['r'],a['m']
    sel=np.isin(m,[9,77])&(p[:,:,2].min(1)>12.1-7.3405)&(p[:,:,2].max(1)<14.18-7.3405)&(p[:,:,1].max(1)>1.90)
    body=Surface(p[sel],(0,1),1)
    with np.load(file) as f:x,g=f['r'],f['m']
    old=x[g==9];tube=old[pieces(old)[0]].reshape(-1,12)
    # Reuse every vertex of the actual rolled rim, including the reduced
    # asymmetry at the clocked edges. Keep the side joint in the same UV.
    end=np.unique(tube[abs(tube[:,2]-(13.954-7.3405))<.00005,:3],axis=0)
    assert len(end)==34
    y=end[:,1]-1.986
    angle=np.arctan2(y/np.where(y>0,.098,.0425),end[:,0]/.098)
    angle=(angle+.14)%(2*np.pi)-.14
    far=end[angle.argsort()]
    angle=np.sort(angle)
    low=angle>np.pi+.14
    radius=far[:,:2]-[0.,1.986]
    radial=normalize(np.c_[radius[:,0],radius[:,1]*np.where(low,(.098/.0425)**2,1),np.zeros(len(far))])
    # Align the junction with the folded apron, removing the crease that
    # appeared where a separate sheet began halfway down the cylinder.
    left=np.where(~low)[0][-1];right=0
    assert abs(far[left,1]-far[right,1])<1.e-6
    bottom=[right,left]
    radial[bottom]=normalize(np.array([[1.,.043,0.],[-1.,.043,0.]]))
    def sweep(end,n,amp):
        root=body.sample(end[:,:2])
        assert np.isfinite(root).all()
        start=root[:,:3]
        ns=normalize(root[:,3:6])
        rise=np.minimum(.0032,np.maximum(0.,(2.084-end[:,1])*.24))*amp
        # The joint lies on a shallow fillet. Bury its foot, match the
        # skin tangent at emergence and approach the arc tangentially.
        hi=start+np.c_[n[:,:2]*rise[:,None],np.zeros(len(end))]
        foot=start-[0,0,.034]-np.c_[ns[:,:2],np.zeros(len(ns))]*.004
        forward=start+[0,0,.078]
        xyz=np.array([foot,hi,forward,end])
        norms=np.array([ns,normalize(ns*.79+n*.21),n,n])
        return xyz,norms
    u,v=sweep(far,radial,~low)
    # True continuous bevel on both open flanks. Use the upper tangent
    # as a rail, then roll back to the turbine jacket.
    parts=[];labels=[]
    def develop(s,n,h,mat,reverse=False,cycle=False):
        count=s.shape[1]
        a=np.arange(3)[:,None]*count+np.arange(count-1)
        b=a+1
        i=np.stack([a,b,b+count,b+count,a+count,a],axis=-1).reshape(-1,3)
        if reverse:i=i[:,::-1]
        data=np.zeros((4,count,12))
        data[:,:,:3]=s;data[:,:,3:6]=n
        data[:,:,6]=(2060+400*(s[:,:,2]+7.3405-13.10))/4096
        data[:,:,7]=h/4096
        tris=data.reshape(-1,12)[i]
        if cycle:
            wrap=np.ptp(tris[:,:,7],axis=1)>.04
            tris[wrap,:,7]+=(tris[wrap,:,7]<.24)*274/4096
        parts.append(tris);labels.extend([mat]*len(i))
    # The undersurface ahead of the stop now lies inside the closed
    # fairing. The two lower skirts meet the full retained pocket rim
    # at one transverse bulkhead instead of crossing the old cylinder.
    develop(u[:,~low],v[:,~low],880+angle[~low]%(2*np.pi)*274/(2*np.pi),9,cycle=True)
    side={}
    from shape49 import plain
    for sign,i in ((1,right),(-1,left)):
        edge=np.array([[sign*x*.001,z*.001,13.954-7.3405] for x,z in
                      [(99.1,1966),(100.6,1951.7),(102.8,1940),(106.4,1933)]])
        norms=normalize(np.c_[np.full(4,sign),[.08,.118,.29,.74],np.zeros(4)])
        q,w=sweep(edge,norms,np.ones(4))
        q=np.concatenate([u[:,i:i+1],q],axis=1)
        w=np.concatenate([v[:,i:i+1],w],axis=1)
        # Continue the bottom land into the barrel, never out in the air.
        lip=q[:,-1].copy()
        lip[:,0]+=sign*.0063
        lip[:,1]-=.0162
        q=np.concatenate([q,lip[:,None]],axis=1)
        w=np.concatenate([w,np.broadcast_to(normalize(np.array([sign*.4,1.,.03])),(4,1,3))],axis=1)
        develop(q,w,np.linspace(1024,1080,6),9,reverse=sign>0)
        side[sign]=q[-1].copy()
    # The back wall follows the rolled rim and ends inside the jacket.
    perimeter=np.vstack([side[1][::-1],far[low][::-1],side[-1]])
    order=list(range(len(perimeter)));tri=[]
    while len(order)>2:
        for j,b in enumerate(order):
            face=[order[j-1],b,order[(j+1)%len(order)]]
            pts=perimeter[face,:2]
            v0=pts[1:]-pts[0]
            if np.linalg.det(v0)<1.e-11:continue
            q=(perimeter[[i for i in order if i not in face],:2]-pts[0])@np.linalg.inv(v0)
            if np.any((np.min(q,axis=1)>-1e-8)&(q.sum(1)<1+1e-8)):continue
            tri.append(face);order.remove(b);break
        else:raise AssertionError('chute bulkhead')
    cap=plain(perimeter[np.array(tri)])
    assert np.all(cap[:,:,5]>.99)
    parts.append(cap);labels.extend([15]*len(cap))
    r=np.vstack(parts)
    normal=normalize(np.cross(r[:,1,:3]-r[:,0,:3],r[:,2,:3]-r[:,0,:3]))
    assert np.min((normal[:,None]*r[:,:,3:6]).sum(2))>.045
    print('Chute boot',len(old),'to',len(r))
    np.savez(file,r=np.vstack([x[g!=9],r]),m=np.r_[g[g!=9],np.array(labels,'i')])

