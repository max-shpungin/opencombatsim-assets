# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Rigid optics, surface intersections and actual decoded finish after packing."""
from register50 import *
from atlas49 import chip
def unit(s,k,j):
    p,u=surface(s,'Fittings',[k])
    sel=(j*p[:,:,0].mean(1)>.84)&(abs(p[:,:,2].mean(1)-6.91)<.225)
    return p[sel]*1000.,u[sel]
def checklamps():
    original,s=[triangles(Read(f))for f in (previous,runtime)]
    old,new=Read(prior/'Bound.glb'),Read(scratch/'Bound.glb')
    data=dict(parent=digest(previous),revision=digest(runtime))
    # Use the signed RFU component with the same physical transforms.
    for name,sign,lens in [('L',-1,46),('R',1,47)]:
        pts=[];base=[]
        for k in (44,45,lens):
            p,u=unit(s,k,sign)
            p0,u0=unit(original,k,sign)
            assert np.array_equal(u,u0)
            pts.append(p)
            base.append(p0)
        x=np.vstack(base).reshape(-1,3)
        y=np.vstack(pts).reshape(-1,3)
        A,B=x-x.mean(0),y-y.mean(0)
        u,w,v=np.linalg.svd(A.T@B)
        e=np.linalg.norm(A@u@v-B,axis=1)
        assert e.max()<.001 and np.linalg.det(u@v)>.99999
        pts.append(unit(s,7,sign)[0])
        q=np.vstack(pts)*[sign,1,1]
        lo,hi=q[:,:,2].min(),q[:,:,2].max()
        light=Stations(q)
        wall=Stations(surface(s,'Duct_'+name,[77])[0]*[sign*1000.,1000.,1000.])
        missed=[];covered=[];visible=[];overlaps=[]
        for d in np.arange(lo+.13,hi,.25):
            a,b=light(d),wall(d)
            p=intersections(a,b)
            offsets=[]
            for x0,z0 in a[:,0]:
                edges=at(b,z0,1)
                offsets.append(x0-max(edges))
            if max(offsets)<=0.:
                covered.append(d)
                continue
            if len(p)==0:missed.append(d)
            visible.append(d);overlaps.append(-min(offsets))
        print(name,'span',lo,hi,'rigid max',round(e.max(),6),'contact',len(visible),'missed',len(missed),missed[:6],'under',len(covered),min(overlaps))
        data[name]=dict(low_mm=lo,high_mm=hi,rigid_error_mm=e.max(),rigid_faces=sum(map(len,pts[:3])),
                  outward_sections=len(visible),wholly_buried=len(covered),min_penetration_mm=min(overlaps),floating=missed)
    # Explicit GLB image bytes and BC sample comparison. Optical covers
    # are in Optics. The dark seal and reflector under them are in Lower.
    def imagebytes(b):
        return b.bytes(next(t['bufferView'] for t in b.d['images'] if t['name']=='F5E_Optics_Color'))
    assert imagebytes(old)==imagebytes(new)
    data['same_lenses']=hashlib.sha256(imagebytes(new)).hexdigest()
    for layer in ('Color','ORM','Normal'):
        a,b=[plane(book,'Lower',layer)for book in (old,new)]
        for k in [7,45,44]:
            x,y=chip(k);box=np.s_[y-38:y+38,x-38:x+38]
            if k!=44:assert np.array_equal(a[box],b[box])
            else:
                data[layer]=[(im[box].mean((0,1))/255).round(5).tolist() for im in (a,b)]
                print(layer,data[layer])
    dump(scratch/'lamp-check.json',data)
    assert all(not data[side]['floating'] for side in 'LR')
    assert .53<data['ORM'][1][1]<.66 and .27<data['ORM'][1][2]<.43

if __name__=='__main__':checklamps()
