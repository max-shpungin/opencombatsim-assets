# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pressed covers on the triangulated aft body. Developed coordinates in mm."""
import numpy as np
from surface import Surface

def dense(poly,interval=3):
    path=[]
    p=np.asarray(poly)
    for a,b in zip(p,np.roll(p,-1,axis=0)):
        n=max(1,int(np.ceil(np.linalg.norm(b-a)/interval)))
        path.extend(np.linspace(a,b,n,endpoint=False))
    return np.array(path)

def patch(s,marks,openings=False):
    # One inverse map per texel. Use barycentrics, including at chart
    # kinks where the transverse density changes inside a single cover.
    a,b=np.floor(marks.min(0)-10).astype(int)
    c,d=np.ceil(marks.max(0)+10).astype(int)
    sl=np.s_[b:d,a:c]
    xyz=np.zeros((d-b,c-a,3))
    valid=np.zeros((d-b,c-a),bool)
    test=(s.uv.min(1)<[c,d]).all(1)&(s.uv.max(1)>[a,b]).all(1)
    for i in np.flatnonzero(test):
        tri=s.uv[i]
        u,v=np.maximum(np.floor(tri.min(0)),[a,b]).astype(int)
        end,stop=np.minimum(np.ceil(tri.max(0)),[c,d]).astype(int)
        y,x=np.mgrid[v:stop,u:end]
        pt=np.stack([x+.5,y+.5],axis=2)-tri[0]
        w=pt@s.inv[i]
        inside=(w.min(2)>=-1e-6)&(w.sum(2)<=1.000001)
        xyz[y[inside]-b,x[inside]-a]=s.xyz[i,0]+pt[inside]@s.vec[i]
        valid[y[inside]-b,x[inside]-a]=True
    if openings:return sl,xyz,valid
    assert valid.all()
    return sl,xyz

def relief(p,label,uv,bolts,coord,field,centres,sign=-1,inner=None):
    # All dimensions below are in physical space, including the seats.
    # Anisotropic antialiasing integrates across the actual pixel footprint.
    from coat49 import ramp
    sl,world=patch(p.skin,uv)
    q=coord(world)
    outer=field(q)
    own=outer<4.8
    layers=p.fields[:,sl[0],sl[1]]
    layers[:,own]=0
    def crease(d,amount):
        pitch=np.hypot(*np.gradient(d))
        aa=np.sqrt(1.+(.34*pitch)**2)
        tight=np.exp(-(d/aa)**2)/aa
        recess=np.exp(-(d/2.66)**2)
        lip=np.exp(-((abs(d)-3.12)/1.45)**2)
        p.cut[sl]+=amount*(.279*tight+.053*recess)
        p.z[sl]+=amount*(-.89*tight-.375*recess+.114*lip)
        p.polish[sl]+=.29*lip
        p.gloss[sl]+=11*recess
    mask=ramp(outer,1.2,-1.2)
    p.tone[sl]+=mask*sign*(6.5 if inner is not None else 4.52)
    p.gloss[sl]-=mask*sign*21.
    p.z[sl]+=mask*.185
    crease(outer,1.)
    if inner is not None:
        d=inner(q)
        mask=ramp(d,1.3,-1.3)
        p.tone[sl]+=mask*4.5
        p.gloss[sl]-=mask*32.
        p.z[sl]-=mask*.18
        crease(d,.84)
    # Lightly dished seats. The neighbouring hot jacket retains its
    # separate, shallower double row. Slot axes differ from head to head.
    for i,(u,v) in enumerate(centres):
        x=q[:,:,0]-u;y=q[:,:,1]-v
        radius=4.27
        theta=i*2.399+.48+.14*p.rh
        d=np.hypot(x,y)
        pitch=np.hypot(*np.gradient(d))
        half=np.sqrt(.72**2+(.345*pitch)**2)
        rim=np.exp(-((d-radius)/half)**2)/half
        face=ramp(d,radius+.36,radius-1.)
        mid=(np.sin(theta)*x+np.cos(theta)*y)
        bit=np.sqrt(.72**2+(.35*np.hypot(*np.gradient(mid)))**2)
        slot=np.exp(-(mid/bit)**2)/bit*ramp(d,4.25,2.45)
        p.cut[sl]+=.24*rim+.54*slot+.018*face
        p.z[sl]+=.192*face+.071*np.exp(-(d/3.8)**2)-.47*rim-.975*slot
        p.gloss[sl]+=16.*rim+31.*slot-7.2*face
        p.polish[sl]+=.5*face+.16*np.exp(-((d-5.23)/1.17)**2)
    p.audit.append(dict(part=label,perimeter=uv.tolist(),heads=bolts.tolist()))

def collar(p,label,count):
    s=p.skin
    if label=='pivot seat':
        y,d,r=1450.,13010.,82.
        assert count==8
    else:
        y,d,r=1504.,11980.36,64.5
        assert count==7
    x,v=s.side_uv([[y,d]])[0]
    i,m,origin=s.find(x,v)
    a,b=s.vec[i];b=b/np.linalg.norm(b)
    axis=a-(a@b)*b
    axes=np.array([axis/np.linalg.norm(axis),b])
    coord=lambda point:(point-origin)@axes.T
    project=s.disk(x,v,r)
    def ring(n,f):
        return np.array([project(t*2*np.pi/n,f) for t in range(n)])
    uv=ring(64,1.)
    bolts=ring(count,.842)
    centres=np.array([coord(s.find(*pt)[2]) for pt in bolts])
    field=lambda q:np.linalg.norm(q,axis=-1)-r
    inner=lambda q:np.linalg.norm(q,axis=-1)-r*.675
    relief(p,label,uv,bolts,coord,field,centres,inner=inner)
    p.audit[-1].update(inset=ring(64,.675).tolist(),origin=origin.tolist(),axes=axes.tolist(),radius_mm=r)

def hatch(p,label,sign):
    from skin10 import panel
    s=p.skin
    if label=='stabilator bearing access':
        d,h,w,t,r=13255.35,1495.5,208.,213.,13.45
        project=lambda xy:s.side_uv(np.c_[h-xy[:,1],d+xy[:,0]])
        coord=lambda point:np.stack([point[...,2]-d,h-point[...,1]],-1)
    else:
        # The underside has a pronounced change of UV density inline
        # with the hook. Use two fixed plan traces, shared by both hands.
        cover=label=='lower keel inspection'
        d,h,w,t,r=(11285.71,663.,249.,77.,11.) if cover else (12908.93,463.,271.,190.,14.)
        low=Surface(s.rows[(s.uv[...,1].max(1)>2260)&(s.uv[...,1].min(1)<2670)])
        project=lambda xy:low.sample(np.c_[s.hand*(h-xy[:,1]),d+xy[:,0]])[:,6:8]
        coord=lambda point:np.stack([point[...,2]-d,h-s.hand*point[...,0]],-1)
    uv=project(dense(panel(0,0,w,t,r)))
    a,b=w/2-17.5,t/2-14.75
    centres=[(i*a,j*b) for i in (-1,0,1) for j in (-1,1)]
    if t>128:centres.extend([(-a,0.),(a,0.)])
    bolts=project(np.array(centres))
    def field(q):
        e=abs(q)-[w/2-r,t/2-r]
        return np.linalg.norm(np.maximum(e,0.),axis=-1)+np.minimum(e.max(-1),0.)-r
    relief(p,label,uv,bolts,coord,field,centres,sign=sign)
    p.audit[-1].update(dimensions_mm=[w,t],station_mm=d,datum_mm=h)

def keel(rows,m):
    # The aft belly collapsed from nearly 4 mm per texel at the hook to
    # less than 1 mm at the flank. Redistribute V in that short station
    # interval only. Anchor the longitudinal lap and underside centreline.
    coord=rows[:,:,6:8]*4096.
    u,v=coord.transpose(2,0,1)
    def ease(x):
        a=np.clip(x,0.,1.)
        return a*a*(3.-2.*a)
    span=np.abs(rows[:,:,0])*1000
    target=2327.+np.maximum(0.,325.-.448*span)*ease((v-2327.)/47.)
    weight=ease((u-2820.)/275.)*ease((3561.-u)/227.)
    active=np.isin(m,[9,77])[:,None]&(v>2327.)&(v<=2652.1)&(weight>0.)
    uv=coord.copy()
    uv[:,:,1]+=active*weight*(target-v)
    for side in [9,77]:
        mask=active.any(1)&(m==side)
        det=lambda q:np.linalg.det(q[mask,1:]-q[mask,:1])
        ratio=det(uv)/det(coord)
        assert .13<ratio.min() and ratio.max()<2.1
    rows[:,:,7]=uv[:,:,1]/4096
