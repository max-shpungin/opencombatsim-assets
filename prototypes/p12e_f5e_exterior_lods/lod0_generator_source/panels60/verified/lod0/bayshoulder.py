# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Fair the leading shoulder of the wheel opening into the wing root.
Keep the actual aperture, outer flange, ribs and all moving lands intact.
"""
from data49 import *
from scipy.interpolate import PchipInterpolator

def scarf(positions,faces,surface):
    # The fixed wing and the lower body meet at a hard crease near
    # 759 mm. Run a narrow tangent land along it before letting the
    # shoulder flatten. The moving aperture is aft of the whole patch.
    spans=np.abs(positions[:,0])*1000
    d=(positions[:,2]+7.3405)*1000
    i=np.flatnonzero(abs(spans-722.5)<.001)
    j=np.flatnonzero(abs(spans-760.0)<.001)
    i=i[d[i].argsort()][:5]
    j=j[d[j].argsort()][:6]
    keep=~np.isin(faces,np.r_[i,j]).all(1)
    assert np.count_nonzero(~keep)==9
    direction=np.sign(positions[j[0],0])
    # Span, station, vertical distance clear of the underlying skin.
    # Positive distances turn the cheek into the incoming slipstream.
    anchors=np.array([[757.6,8749.9,-1.65],[754.8,8763.,-.21],
                      [749.6,8779.,.79],[744.0,8807.,3.45],
                      [742.5,8838.,9.35],[741.2,8870.,21.05],
                      [741.2,8887.,30.27]])
    tags=np.arange(len(anchors))+len(positions)
    host=surface.sample(np.column_stack((anchors[:,0]*direction,anchors[:,1]-7340.5))*.001)
    host[:,1]-=.001*anchors[:,2]
    host[:,3:6]=normalize(host[:,3:6])
    positions=np.vstack((positions,host))
    k=tags.tolist()
    patch=[[i[0],k[0],k[1]],[i[0],k[1],k[2]]]
    for q in range(3):
        patch.extend([[i[q],k[q+2],i[q+1]],[i[q+1],k[q+2],k[q+3]]])
    patch.extend([[i[3],k[5],k[6]],[i[3],k[6],i[4]],[i[4],k[6],j[5]]])
    patch.extend([[k[0],j[0],k[1]],[k[1],j[0],j[1]],[k[1],j[1],k[2]]])
    for q in range(4):
        patch.extend([[k[q+2],j[q+1],j[q+2]],[k[q+2],j[q+2],k[q+3]]])
    patch=np.array(patch)
    if direction<0:patch=patch[:,::-1]
    faces=np.vstack((faces[keep],patch))
    # Carry the lower fuselage-to-wing crease into the leading few
    # millimetres of the fairing. Locate the actual crossing on the two
    # exterior meshes rather than merging their different tangents.
    low=np.array([.757,.757])
    high=np.array([.760,.760])
    leading=positions[j[:2],2]
    for _ in range(15):
        x=(low+high)*.5
        on_body=abs(surface.sample(np.c_[direction*x,leading])[:,3])>.4
        low=np.where(on_body,x,low)
        high=np.where(on_body,high,x)
    positions[j[:2],0]=direction*high
    positions[j[:2],1]=surface.sample(np.c_[direction*high,leading])[:,1]+[.00165,-.00425]
    base=surface.sample(positions[:,[0,2]])
    def roll(u):
        a=np.clip(u,0.,1.)
        return a*a*(3.-2.*a)
    depth=base[:,1]-positions[:,1]
    x=abs(positions[:,0])
    z=positions[:,2]+7.3405
    for q,ix in enumerate(k):
        u=(x[ix]-.7225)/.0375
        r=min(max(0,q-2),3)
        normal=positions[i[r+1],3:6]*(1-u)+positions[j[r+1],3:6]*u
        positions[ix,3:6]=normalize(normal)
    hit=np.isfinite(depth)&(x>.47)&(x<.99)&(z<9.04)&(depth<.024)
    width=np.where(x[hit]>.758,.016,.022)
    weight=roll((width-depth[hit])/(width-.002))*roll((9.044-z[hit])/.040)
    positions[hit,3:6]=normalize(positions[hit,3:6]*(1.-weight[:,None])+normalize(base[hit,3:6])*weight[:,None])
    # The narrow blend starts at zero radius at the junction of the
    # two host panels. Fair the outer tangent over the first 80 mm
    # as the crease rolls out. Match the angle-weighted shoulder where
    # the panel widens. Directions are in local airframe space.
    for ring,values in [
        (k,[(.905,.425,-.021),(.89,.447,-.018),(.861,.499,.02),
            (.76,.642,.13),(.512,.791,.337),(.409,.769,.490),(.355,.74,.565)]),
        (j,[(.015,1.,-.029),(.097,.987,.118),(.402,.854,.327)])]:
        for ix,(out,down,fwd) in zip(ring,values):
            positions[ix,3:6]=normalize(np.array([direction*out,-down,-fwd]))
    # Keep the forward section as two distinct surfaces and progressively
    # roll out into a common tangent at the third station.
    separate=positions[j[:2]].copy()
    separate[:,3:6]=normalize(np.array([[direction*.905,-.421,.021],[direction*.786,-.601,-.141]]))
    start=len(positions)
    positions=np.vstack((positions,separate))
    for q in range(2):
        region=faces[-len(patch):]
        region[region==j[q]]=start+q
    return positions,faces

def shoulder(r,m,surface,hand):
    p=r[:,:,:3]
    x=np.abs(p[:,:,0])*1000
    d=p[:,:,2]*1000+7340.5
    area=(m==9)&(x.min(1)>459.9)&(x.max(1)<1003)&(d.max(1)<9055.1)
    rows=r[area].reshape(-1,12)
    _,ix=np.unique(rows[:,:3],axis=0,return_index=True)
    v=rows[ix]
    span=np.abs(v[:,0])*1000
    station=v[:,2]*1000+7340.5
    sign=1 if hand=='R' else -1
    def old(a):
        q=np.flatnonzero(abs(span-a)<.01)
        return v[q[np.argsort(station[q])]].copy()
    # Sectioning keeps the lip vertices exactly on the released opening.
    # The underside rises faster inboard. Spread that turn forward toward
    # the incoming root instead of pinching the entire turn into one fan.
    # Width, leading station, elevations at three common stations in mm.
    table=[(497.5,None,None,None,None),(535,None,None,None,None),
           (572.5,None,None,None,None),(610,None,None,None,None),
           (647.5,8906,None,None,1121),(685,8821,None,1146,1126),
           (722.5,8778,1184,1163,1127),(760,8748,1207,1173,1128),
           (800,8744,1215,1178,1130),(840,8744,1217,1180,1132),
           (880,8744,1218,1180,1134),(920,8748,1218,1180,1136),
           (960,None,1217,1179,1139)]
    cols=[old(460)]
    for a,start,y1,y2,y3 in table:
        prior=old(a)
        front,rim=prior[[0,-1]]
        if start:
            front=surface.sample([[a*sign/1000,start/1000-7.3405]])[0]
            assert np.isfinite(front).all()
            front[1]+=.00165
            front[3:6]=normalize(front[3:6])
        t=front[2]*1000+7340.5
        assert abs(rim[2]+7.3405-9.055)<1.e-5
        if a<645:
            z=np.linspace(t,9055,5)
            u=(z-t)/(9055-t)
            y=front[1]+(rim[1]-front[1])*(3-2*u)*u*u
        else:
            inputs=[(t-5,front[1]*1000),(t,front[1]*1000),
                    (8850,y1),(8900,y2),(8951,y3),
                    (9055,1000*rim[1]),(9060,1000*rim[1])]
            pairs=np.array([b for b in inputs if b[1] is not None])
            model=PchipInterpolator(*pairs.T)
            z=np.linspace(t,9055,int(np.ceil((9055-t)/34))+1)
            if a==960:z=np.r_[z[:-1],prior[-2,2]*1000+7340.5,9055.]
            y=model(z)*.001
        col=np.zeros((len(z),12))
        col[:,0]=front[0]
        col[:,1]=y
        col[:,2]=z*.001-7.3405
        col[:,6:8]=front[6:8]+((z-t)/(9055-t))[:,None]*(rim[6:8]-front[6:8])
        col[[0,-1]]=front,rim
        if a==960:col[-2]=prior[-2]
        cols.append(col)
    # The reduction left slightly different outer column counts. Pick up
    # every existing edge there, including the single diagonal at the lip.
    right=old(1002.86)
    cols.append(right[:-1])
    faces=[]
    base=0
    for col,(a,b) in enumerate(zip(cols,cols[1:])):
        j=k=0
        na=len(a)-1 if col==len(cols)-2 else len(a)
        nb=len(b)
        while j+1<na or k+1<nb:
            i0=base+j
            i1=base+len(a)+k
            if k+1>=nb or (j+1<na and a[j+1,2]+a[j,2]<b[k+1,2]+b[k,2]):
                faces.append((i0,i1,i0+1))
                j+=1
            else:
                faces.append((i0,i1,i1+1))
                k+=1
        base+=len(a)
    faces.append((base-2,base+len(cols[-1]),base-1))
    # Winding is determined by projected area, even on the steep inboard
    # roll. One angle-weighted normal per interior vertex.
    positions=np.vstack([*cols,right[-1:]])
    faces=np.asarray(faces)
    if sign<0:faces=faces[:,::-1]
    q=positions[faces,:3]
    e=q[:,[1,2,0]]-q
    w=q[:,[2,0,1]]-q
    n=normalize(np.cross(e[:,0],w[:,0]))
    assert np.max(n[:,1])<-.1,q[n[:,1]>=-.1]
    weight=np.arccos(np.clip((normalize(e)*normalize(w)).sum(2),-1,1))
    normals=np.zeros_like(positions[:,:3])
    np.add.at(normals,faces,n[:,None]*weight[:,:,None])
    pick=np.linalg.norm(positions[:,3:6],axis=1)<.4
    positions[pick,3:6]=normalize(normals[pick])
    positions,faces=scarf(positions,faces,surface)
    tri=positions[faces]
    q=tri[:,:,:3]
    n=normalize(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]))
    assert np.min(-n[:,1])>.10
    min_dot=np.min((n[:,None]*tri[:,:,3:6]).sum(2))
    print('Bay shoulder',hand,'faces',area.sum(),'to',len(tri),'normal agreement',round(float(min_dot),4))
    assert min_dot>.25 and np.isfinite(tri).all()
    return np.vstack((r[~area],tri)),np.r_[m[~area],np.full(len(tri),9,m.dtype)]

