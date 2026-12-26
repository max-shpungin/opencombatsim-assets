# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Fitted lower sheet returns at the two intersections. All dimensions are mm."""
import numpy as np
from returns59 import readbase,mirror,mm,Surface,datum,normalize,ease
from fold58 import line
def get(n,pick,hand):
    s=1 if hand=="R" else -1
    if n!='Airframe':n+='_'+hand
    a,m=readbase(n);a=mirror(a[np.isin(m,pick)],s)
    q=np.concatenate([mm(a),a[:,:,3:6],a[:,:,6:8]*4096.],axis=2)
    return q[(q[:,:,0].max(1)>0.)&(q[:,:,0].min(1)<1200.)&(q[:,:,2].min(1)<9100.)&(q[:,:,2].max(1)>6250.)&(q[:,:,1].min(1)<1450.)]
def wingroot(hand,d):
    body=get('Airframe',[9,77],hand)
    duct=get('Duct',[77,9],hand)
    wing=get('WingBox',[78],hand)
    w=Surface(wing)
    s=Surface(np.vstack([body,duct]),(1,2),1)
    x=np.full(len(d),955.)
    for i in range(9):
        u=w.sample(np.c_[x,d])
        v=s.sample(u[:,1:3])
        x=v[:,0]
    return w,s,u,v
def diagonal(hand,d):
    body=get('Airframe',[9,77],hand)
    web=get('Diverter',[77],hand)
    a=Surface(body);s=Surface(web)
    x=line(d)
    def gap(p):return a.sample(p)[:,1]-s.sample(p)[:,1]
    for i in range(6):
        p=np.c_[x,d]
        x=x-np.clip(gap(p)*.10/(gap(p+[.05,0])-gap(p-[.05,0])),-4,4)
    u=a.sample(np.c_[x,d])
    v=s.sample(np.c_[x,d])
    return a,s,u,v

outer_d=np.array([6582.,6606.,6640.,6682.,6738.,6789.,6848.,6910.,6982.,7069.,
                  7120.,7200.,7280.,7360.,7470.,7600.,7740.,7900.,8110.,8310.,8510.,8710.,8825.])
inner_d=np.array([6468.,6485.,6525.,6585.,6665.,6746.,6784.,6803.,6835.,6860.,6874.,6904.])

def rails(hand,outer,d):
    if outer:
        wing,hull,u,v=wingroot(hand,d)
        assert np.max(abs(u[:,0]-v[:,0]))<.001
        run=ease((d-6582.)/82.)*ease((8825.-d)/115.)
        wide=1.5+19.*run
        a=hull.sample(v[:,1:3]-np.c_[wide,0.*d])
        b=wing.sample(u[:,[0,2]]+np.c_[wide*1.08,0.*d])
        a[:,0]-=1.85+.49*((d>=6910.)&(d<=6982.))+.80*((d>=8510.)&(d<=8710.))
        b[:,1]+=1.85
    else:
        hull,web,u,v=diagonal(hand,d)
        assert np.max(abs(u[:,1]-v[:,1]))<.001
        run=ease((d-6468.)/87.)*ease((6904.-d)/44.)
        wide=1.+16.*run
        a=hull.sample(u[:,[0,2]]-np.c_[wide,0.*d])
        b=web.sample(v[:,[0,2]]+np.c_[wide,0.*d])
        a[:,1]+=1.85+.8*((d>=6746.)&(d<=6784.))
        b[:,1]+=1.85
    assert np.isfinite(a+b).all()
    # Continue the panel joints over the formed edges using the existing
    # straight riveted seam on the starboard chart. Each branch crosses
    # the lip at the same station as its parent panel line.
    rail=np.stack([a,b],axis=1)
    rail[:,:,3:6]=normalize(rail[:,:,3:6])
    if not outer:rail[:,:,3:6]=tangent_fit(hand,rail)
    return rail

def tangent_fit(hand,rail):
    # The final few millimetres of the fold are below the two mating sheets.
    # Solve for the normals at that buried edge from the normals on the
    # true visible intersections. Equal weighting of the two host sheets.
    d=rail[:,0,2]
    m=len(rail)
    a,b,_,_=diagonal(hand,d)
    z=np.arange(6513.,6904.,2.)
    i=np.clip(d.searchsorted(z)-1,0,m-2)
    f=((z-d[i])/(d[i+1]-d[i]))[:,None]
    t=np.linspace(0.,1.,91)[None,:]
    weight=np.stack([1.-np.maximum(f,t),np.maximum(0.,t-f),
                     np.maximum(0.,f-t),np.minimum(f,t)],axis=2)
    ids=2*i[:,None]+np.arange(4)
    p=weight@rail[:,:,:3].reshape(-1,3)[ids]
    uv=p[:,:,[0,2]].reshape(-1,2)
    side=a.sample(uv).reshape(len(z),-1,8)
    plate=b.sample(uv).reshape(len(z),-1,8)
    exposed=(p[:,:,1]<side[:,:,1])&(p[:,:,1]<plate[:,:,1])
    ok=exposed.sum(1)>=9
    v=rail[:,:,3:6].reshape(-1,3).copy()
    maps=[];targets=[]
    for host,q in [(side,exposed.argmax(1)),(plate,exposed.shape[1]-1-exposed[:,::-1].argmax(1))]:
        idx=np.flatnonzero(ok)
        rows=np.zeros((len(idx),len(v)))
        rows[np.arange(len(idx))[:,None],ids[idx]]=weight[idx,q[idx]]
        maps.append(rows)
        targets.append(normalize(host[idx,q[idx],3:6]))
    M=np.vstack(maps)
    goal=np.vstack(targets)
    regular=np.maximum(.1,.075*(M*M).sum(0))[:,None]
    r=v.copy()
    for _ in range(5):
        g=goal*np.linalg.norm(M@r,axis=1)[:,None]
        r=normalize(np.linalg.solve(M.T@M+np.diag(regular[:,0]),M.T@g+regular*v))
    def error(w):
        return np.arccos(np.clip((normalize(M@w)*goal).sum(1),-1.,1.))*180./np.pi
    print(hand,'inner fold vs mating surfaces median and 95th percentile degrees',
          np.percentile(error(v),[50,95]).round(2),np.percentile(error(r),[50,95]).round(2))
    return r.reshape(m,2,3)


def chart(rail,outer,aft=False):
    out=rail.copy()
    x,y,z=np.moveaxis(out[:,:,:3],2,0)
    span=np.linalg.norm(out[:,1,:3]-out[:,0,:3],axis=1)
    # Hold a small amount of overscan as the radius narrows into the
    # adjoining panels. UVs stay regular right to the buried end caps.
    across=np.maximum(span,14.)[:,None]*np.array([-.5,.5])
    if not outer:
        # The barrel seam hits the inboard face at x=369.5. Close
        # the access panel at 6873 and blend out in plain paint.
        out[:,:,6]=1859.+.802*(z-6873.) if aft else 305.-1.38*(x-369.5)
        out[:,:,7]=2370.+1.10*across
    elif not aft:
        # Existing diagonal transverse line on the lower wing.
        out[:,:,6]=1390.+.72*(z-7303.5-2.0*(x-823.33))
        out[:,:,7]=2370.-1.14*across
    else:
        # Do not stretch the panel at the landing light across the chine.
        out[:,:,6]=305.+.82*(z-7712.5)
        out[:,:,7]=2370.+1.14*across
    return out
def band(hand,outer):
    d=outer_d if outer else inner_d
    rail=rails(hand,outer,d)
    m=len(rail)
    grid=np.zeros((m,2,12))
    grid[:,:,:8]=chart(rail,outer)
    grid[:,:,:3]=(grid[:,:,:3]-datum)*.001
    grid[:,:,6:8]/=4096.
    # Front inside to front outside to rear outside has a downward normal.
    faces=[]
    for i in range(m-1):
        k=2*i
        faces.extend([[k,k+1,k+3],[k,k+3,k+2]])
    tri=grid.reshape(-1,12)[np.array(faces)]
    pick=d[:-1]>=(7470. if outer else 6650.)
    aft=chart(rail,outer,True)
    other=aft[:,:,6:8].reshape(-1,2)[np.asarray(faces)]/4096.
    tri[np.repeat(pick,2),:,6:8]=other[np.repeat(pick,2)]
    return mirror(tri,1 if hand=='R' else -1)
def finish(t,m):
    for outer,k in [(True,77),(False,77)]:
        b=np.vstack([band(h,outer)for h in 'RL'])
        t=np.vstack([t,b])
        m=np.r_[m,np.full(len(b),k,m.dtype)]
    return t,m
