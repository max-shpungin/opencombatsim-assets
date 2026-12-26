# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Preserve the ribs, pierced webs and service pipes of the accepted wheel wells."""
from lathe49 import *
def web(t,m,axis):
    # The outer flange, bends, panel and all eight points of each opening
    # retain their full shape. The turned-in far edge is under the sheet.
    alt=t[:,:,axis]
    sel=abs(np.ptp(alt,axis=1)-.012)>.00001
    assert sel.sum()==(44 if len(t)==92 else 32)
    rows=t[sel].copy()
    # Carry the rim response to the surviving edge of each opening.
    p,ix=uniquep(t[:,:,:3])
    n=np.zeros_like(p)
    np.add.at(n,ix[~sel],t[~sel,:,3:6])
    rows[:,:,3:6]=normalize(rows[:,:,3:6]+normalize(n[ix[sel]])*.39)
    # Unwrap each pierced rectangular land by its physical length and
    # width. Reproduce the darker roll on a new padded island and retain
    # an open, eight-sided hole. The far sheet still shows through it.
    k=(np.ptp(rows[:,:,axis],axis=1)<.000001)
    size=np.ptp(rows[:,:,:3],axis=(0,1))
    long=np.argmax(size)
    short=3-long-axis
    groups=(3 if len(t)==92 else 2)
    low=rows[:,:,long].min()
    width=size[long]/groups
    mid=.5*(rows[:,:,short].min()+rows[:,:,short].max())
    j=np.floor((rows[k,:,long].mean(1)-low)/width)
    u=rows[k,:,long]-(low+(j[:,None]+.5)*width)
    v=rows[k,:,short]-mid
    r=np.hypot(u,v)
    land=(r<.014)
    assert land.sum()==20*groups,(land.sum(),groups)
    for a,component,delta in [(long,u,.51/.62-1),(short,v,.51/.62-1)]:
        rows[k,:,a]+=np.where(land,delta*component,0.)
        component[land]*=.51/.62
    rows[k,:,6]=(1810+u*1190)/4096
    rows[k,:,7]=(1780+v*1190)/4096
    ids=m[sel].copy()
    ids[k]=81
    return rows,ids
def pipe(t,m):
    p,ix=uniquep(t[:,:,:3])
    assert len(p)==36
    main=np.ptp(p,axis=0).argmax()
    rings=p[p[:,main].argsort().reshape(6,6)]
    center=rings.mean(1)
    tangent=normalize(np.gradient(center,axis=0))
    u=normalize(np.cross(tangent,np.eye(3)[(main+1)%3]))
    v=np.cross(tangent,u)
    phi=np.arange(3)*math.tau/3
    ray=u[:,None]*np.cos(phi)[None,:,None]+v[:,None]*np.sin(phi)[None,:,None]
    # Preserve the original polygon's clocking. The main tire comes
    # within a fraction of a millimetre of the forward pipe. A new
    # circular envelope at that station would intersect it.
    original=normalize(rings-center[:,None])
    pick=np.einsum('ijk,ilk->ijl',ray,original).argmax(2)
    if main==0:
        toward=np.sign(9.4-7.3405-center[:,2].mean())
        # Of the two alternate triples, put the broader side toward
        # the tire so that the pipe stays within the original hull.
        along=original[:,:,2]*toward
        start=np.argmin(along,axis=1)
        alpha=np.take_along_axis(original,start[:,None,None],axis=1)[:,0]
        beta=np.cross(tangent,alpha)
        arc=np.arctan2((original*beta[:,None]).sum(2),(original*alpha[:,None]).sum(2))
        order=np.rint(arc*3/math.pi).astype(int)%6
        pick=np.argsort(order,axis=1)[:,::2]
    assert all(len(set(k))==3 for k in pick)
    rows=np.take_along_axis(rings,pick[:,:,None],axis=1)
    ray=normalize(rows-center[:,None])
    r=np.zeros((6,3,12))
    r[:,:,:3]=rows
    r[:,:,3:6]=ray
    a,b=r[:-1],r[1:];c,d=np.roll(b,-1,axis=1),np.roll(a,-1,axis=1)
    arr=np.stack([a,d,b,b,d,c],axis=2).reshape(-1,3,12)
    arr[:,:,6:8]=t[:,:,6:8].mean((0,1))+np.array([[0,0],[1,0],[0,1]])/2048
    return arr,m[:len(arr)]
def lap(folder,side):
    # Match the reflected highlight where the rolled skin meets the
    # lower foil. Lock the entire aperture and the hydraulic backland.
    from surface import Surface
    def read(n):
        f=np.load(folder/(n+'.npz'))
        return f['r'],f['m']
    n='MainWell_'+side
    r,m=read(n)
    ref=[]
    for k in ('Airframe','WingBox_'+side):
        t,_=read(k);p=t[:,:,:3]
        ref.append(t[(p[:,:,2].min(1)<2.8)&(p[:,:,2].max(1)>1.22)&(p[:,:,1].min(1)<1.6)])
    outer=Surface(np.vstack(ref))
    ids=m==9
    t=r[ids].reshape(-1,12)
    at=t[:,[0,2]]
    target=outer.sample(at)
    gap=target[:,1]-t[:,1]
    valid=np.isfinite(gap)&(gap<.054)&(gap>-.007)&(t[:,7]*4096>705)
    # Blend both position and normal. End the skirt just inside the
    # underlying panel. The two faces roll to the same slope at contact.
    blend=np.clip((.048-gap[valid])/.045,0,1)
    blend=blend**2*(3-2*blend)
    t[valid,1]+=np.where(gap[valid]<0,(gap[valid]+.00125)*.97,0.)
    t[valid,3:6]=normalize(t[valid,3:6]*(1-blend[:,None])+target[valid,3:6]*blend[:,None])
    r[ids]=t.reshape(-1,3,12)
    from bayshoulder import shoulder
    r,m=shoulder(r,m,outer,side)
    np.savez(folder/(n+'.npz'),r=r,m=m)

def fit(t,m,simplify):
    size=np.ptp(t[:,:,:3],axis=(0,1))
    if len(t) in (92,64) and abs(size.min()-.020)<.00001:return web(t,m,size.argmin())
    if len(t) in (120,140):
        z=lathe_fit(t,m)
        if z:return z.sample(6)
    if len(t)==70:
        # Each cross member follows the roof, including the slope break.
        return t,m
    if len(t)==60 and size.max()>.23:return pipe(t,m)
    if len(t)==2570:
        p,ix=uniquep(t[:,:,:3])
        fixed=np.zeros(len(p),bool)
        fixed[ix[m==16].ravel()]=True
        e,c=np.unique(np.sort(np.column_stack([ix.ravel(),ix[:,[1,2,0]].ravel()]),axis=1),axis=0,return_counts=True)
        fixed[e[c!=2].ravel()]=True
        return simplify(t,m,458,lambda p:fixed,2,.00027,.000002)


