# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Retest C03/C04. Join the compass carrier to the new inner arch and
lock the black windscreen lining to the same knots as the laminated edge."""
from cabin50 import *
from screen50 import toe,arc

def folded(folder):
    # Leave the complete instrument, switch, knob and control board on
    # their original datums. The parent bracket ended at D5080, ahead
    # of the slimmer arch. Carry a single rolled return to its new web.
    n='StandbyCompass'
    t,m=read(folder,n)
    select=[]
    for c in pieces(t):
        p=t[c,:,:3]
        if len(c) in (14,18) and abs(p[:,:,0].max()-380.02)<.04 and abs(p[:,:,1].min()-2096.)<.05:
            select.extend(c)
    assert len(select)==32
    keep=np.ones(len(m),bool);keep[select]=False
    # Inside face of the fixed channel at station 5098. The folded
    # tab seats between the channel shoulders, ahead of the seal.
    y=np.array([2096.,2124.,2154.,2181.])
    w=np.array([382.61,370.11,353.80,335.60])
    poly=np.stack([panel(w*0+284,y,5074.),panel(w-6.4,y,5074.),
        panel(w+3.6,y,5098.),panel(w+6.4,y,5111.6),
        panel(w-2.7,y,5111.6),panel(w-4.7,y,5099.),
        panel(w-10.5,y,5080.),panel(w*0+284,y,5080.)],axis=0)
    parts=[]
    # Clockwise when seen from +Y. Flanges keep their break normals.
    for j in range(len(poly)):
        parts.append(quad(poly[j],poly[(j+1)%len(poly)],1 if j in (0,6) else 2))
    for end in (0,-1):
        ids=np.array([[0,1,6],[0,6,7],[1,2,5],[1,5,6],[2,3,4],[2,4,5]])
        p=poly[ids,end]
        if end:p=p[:,::-1].copy()
        assert (normals(p)[:,1]*(1. if end else -1.)>.999).all()
        a=np.zeros((len(p),3,12));a[:,:,:3]=p;a[:,:,3:6]=normals(p)[:,None]
        parts.append((a,np.full(len(p),2,np.int32)))
    save(folder,n,*join(t[keep],m[keep],*parts))

def liner(folder):
    # Remove the old asymmetric, chordal top of the pressure tub. Give
    # the foot a single dark return. Use every glass knot and re-seat
    # the neighbouring bulkhead triangles on the new inner landing.
    from screen50 import line
    t,m=read(folder,'PressureBay')
    p=t[:,:,:3]
    x,y,d=np.moveaxis(p.copy(),-1,0)
    high=(abs(y-1960.)<.005)&(d<4879.)&(x> -206.)
    old=(m==7)&high.all(1)
    assert old.sum()==10,old.sum()
    inner=np.array([-5.,-4.,-3.,0.,3.,4.,5.,6.,8.,10.,13.,15.])
    lip=line(inner,-10.25,-3.)
    lip[-1]=[343.,1956.8,4733.]
    h=np.r_[-toe[:0:-1],toe];h=h[(h>=-8)&(h<=20)]
    edge=arc(h,0)
    def idx(v):return int(np.where(inner==v)[0][0])
    def port(v):return int(np.where(h==v)[0][0])
    def emit(a,k):
        c=np.zeros((len(a),3,12));c[:,:,:3]=a;c[:,:,3:6]=normals(c[:,:,:3])[:,None]
        return c,np.full(len(c),k,np.int32)
    bottom=[];top=[]
    tracked=old.copy()
    for a,b in zip([-8,-5,3,6,10,13,15],[-5,3,6,10,13,15,20]):
        outer=edge[port(a):port(b)+1]
        old0=(np.abs(p-outer[0])<.003).all(2)
        old1=(np.abs(p-outer[-1])<.003).all(2)
        span=(old0.any(1)&old1.any(1)&~old)
        assert span.sum()==1,(a,b,span.sum())
        low=p[span][0][np.argmin(y[span][0])]
        tracked|=span
        if a==-8 or b==20:
            top.extend([[r,low,s] for r,s in zip(outer,outer[1:])])
            if a==-8:top.append([outer[-1],low,lip[0]])
            else:top.append([lip[-1],low,outer[0]])
            continue
        for k in range(idx(a),idx(b)):
            strip=edge[port(inner[k]):port(inner[k+1])+1]
            near,far=lip[k:k+2]
            bottom.append([near,low,far])
            q=len(strip)//2
            top.extend([[r,near if j<q else far,s]for j,(r,s)in enumerate(zip(strip,strip[1:]))])
            top.append([near,far,strip[q]])
    # Reattach all side faces of the adjoining blocks to unchanged
    # knot identities below the rolled-in edge.
    for a in (-5,3,6,10,13,15):
        matched=(abs(p-edge[port(a)])<.003).all(2)
        p[matched]=lip[idx(a)]
    ret=t[~tracked].copy()
    changed=high[~tracked].any(1)&(m[~tracked]==0)
    ret[changed,:,3:6]=normals(ret[changed,:,:3])[:,None]
    dark=np.asarray(top);back=np.asarray(bottom)
    # The underside faces inwards. Keep the full gasket upper face up.
    direction=normals(dark)
    print('lining',len(dark),len(back),int(tracked.sum()),direction[:,1].min(),normals(back)[:,1].min())
    assert direction[:,1].min()>0 and normals(back)[:,1].min()>-.01
    facing,tag=emit(dark,7)
    save(folder,'PressureBay',*join(ret,m[~tracked],(smooth(facing),tag),emit(back,0)))
def fit(folder):
    liner(folder)
    folded(folder)
