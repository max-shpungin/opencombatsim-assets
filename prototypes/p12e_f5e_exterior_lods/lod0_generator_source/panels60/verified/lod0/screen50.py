# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""C04. Single-seat forward light and a narrow rolled, painted landing.
Fit a short flattened toe and two fair turns in plan. This is a local
loft estimate guided by the two views, not an aircraft dimension chart.
"""
from cabin50 import *
from stations50 import rim,cdt,inside

# Index runs from centre to the base of the arch.
j=np.arange(27);angle=np.pi/52
aft=5092.
front=CubicSpline(j,[4310.,4310.62,4312.64,4317.65,4333.,4362.,4398.,4435.,4473.,
                4511.,4549.,4587.,4625.,4663.,4700.,4735.,4768.,4799.,4827.,4853.,
                4878.,4904.,4932.,4965.,5003.,5046.,aft],bc_type=((1,0.),(1,46.4)))
half=441.19
# Additional samples on each turn are matched at the glass, gasket,
# outside corner, and painted coaming. Keep the original airflow UV.
toe=np.sort(np.r_[j,2.5,3.25,3.5,3.75,4.25,4.5,4.75,5.5])
def turns(core,h,a):
    keep=[];patch=[]
    for tri,r,b in zip(core,h,a):
        if b.min()>.125 or min(abs(r))<2 or max(abs(r))>6:
            keep.append(tri)
            continue
        for i in range(3):
            k=(i+1)%3
            if b[i]!=b[k] or b[i]>.125:continue
            knots=np.sort(np.r_[-toe[:0:-1],toe])
            lo,hi=sorted([r[i],r[k]])
            pts=knots[(lo<knots)&(knots<hi)]
            if r[i]>r[k]:pts=pts[::-1]
            line=[tri[i]]
            for v in pts:
                x=tri[i]+(tri[k]-tri[i])*((v-r[i])/(r[k]-r[i]))
                x[:3]=arc(v,b[i])
                x[3:6]=direction(v,b[i])
                line.append(x)
            line.append(tri[k])
            for prev,nxt in zip(line,line[1:]):patch.append([prev,nxt,tri[(k+1)%3]])
            break
        else:keep.append(tri)
    return np.array(keep+patch)
def elevation(d):return 1960.+1.85*ease((d-4940)/152.)
def arc(h,t):
    a=h*angle
    u=np.cos(a)
    w=np.sin(a)
    station=front(abs(h))
    # The correction blends out toward the bow. The optical surface is
    # tangent through the centre plane, with no centre pole in plan.
    d=aft-782*u*(1-t)+(station-aft+782*u)*(1-t)**2
    z=elevation(station)+u*t*(2377.6-elevation(station)+67*(1-t))
    return panel(half*w,z,d)
def direction(h,t):
    a=arc(h+.001,t)-arc(h-.001,t)
    b=arc(h,t+.00005)-arc(h,t-.00005)
    return normalize(np.cross(b,a))

def line(h,off=0.,rise=0.):
    h=np.array(h,dtype=float)
    p=arc(h,0)
    a=front(abs(h),1)*np.sign(h)
    b=half*np.cos(angle*h)*angle
    r=np.hypot(a,b)
    return p+panel(off*a/r,rise,-off*b/r)

def backstop(t,m,n):
    # Follow the altered boundary with the bonded liner and the eyebrow
    # ahead of the instruments. Displace demisting slots with their base.
    place=Read().tr(n)*1000
    p=t[:,:,:3]+place
    x,y,d=np.moveaxis(p,-1,0)
    c=np.clip(abs(x)/441.,0.,1.)
    h=np.arcsin(c)/angle
    power=np.sqrt(np.maximum(1.e-8,1-c*c))
    a0=5060.-750.*power
    k=(5060-d)/(750.*power)
    # The panel stays on datum. Increase support toward the lip; the
    # whole defroster grille is carried with its parent, including vanes.
    exposed=(d<5060.1)&(d>4150)&(y>1890)
    strength=ease((y-1890)/39.)*np.clip(k,0.,1.)**2
    on=exposed&(abs(y-1960.)<.01)&(np.abs(a0-d)<.02)&(n=='PressureBay')
    shift=np.where(exposed,strength*(front(h)-a0),0.)
    # A slat or the narrow flange of a demister is locally planar.
    # Carry the entire grille with an affine fit so its rails stay straight.
    if n=='PressureBay':
        for side in (-1,1):
            for l,h0 in ((4530.,4670.),(4708.,4880.)):
                use=(x*side>64.)&(d>l)&(d<h0)&(y>2020.)
                q=np.column_stack([x[use],d[use],np.ones(use.sum())])
                shift[use]=q@np.linalg.lstsq(q,shift[use],rcond=None)[0]
    t[:,:,2]+=shift
    t[:,:,0]+=np.where(exposed,x*(half/441.-1.)*strength,0.)
    t[:,:,1]+=np.where(exposed,(elevation(front(h))-1960)*strength,0.)
    if on.any():t[on,:3]=arc(np.rint(h[on])*np.sign(x[on]),0.)-place
    changed=(abs(shift)>.00001).any(1)
    # Correct the tangent planes of the reshaped backing. Preserve the
    # split normals on seams and carry narrow inner corners with their face.
    a=normals(t[:,:,:3]);z=changed&((a[:,None]*t[:,:,3:6]).sum(2).min(1)<.24)
    t[z,:,3:6]=a[z,None]
    return t,m

def pane(folder):
    t,m=read(folder,'Glazing')
    core=t[m==21];p=core[:,:,:3]
    x,y,d=np.moveaxis(p.copy(),-1,0)
    h=np.rint(np.arcsin((x/441.).clip(-1,1))/angle).astype(int)
    u=np.cos(h*angle)
    a=np.rint(np.where(abs(h)==26,0.,1-(5060.-d)/(750.*np.maximum(u,1.e-8)))*16.)/16
    assert np.all((a>=0)&(a<=1))
    p[:]=arc(h,a)
    n=direction(np.clip(h,-25.99999,25.99999),np.where(abs(h)==26,.5,a))
    assert (n[:,:,1].mean()>0)
    core[:,:,3:6]=n
    core=turns(core,h,a)
    p=core[:,:,:3];n=core[:,:,3:6]
    agreement=(normals(p)[:,None]*n).sum(2)
    assert agreement.min()>.2,agreement.min()
    # Follow the true perimeter with the visible thickness of the
    # green laminated edge. Retain the original optical material.
    strips=[]
    for end,a0 in enumerate((.013,.982)):
        h=np.r_[-toe[:0:-1],toe] if not end else np.arange(-26,27.)
        l=arc(h,a0)
        n=direction(np.clip(h,-25.9999,25.9999),a0)
        b=quad(l-n*.5,l-n*6.35,24,axis=(0,-1,0) if not end else (0,0,1))
        strips.append(b)
    t,m=join(core,np.full(len(core),21,np.int32),*strips)
    assert len(t)==1952,len(t)
    save(folder,'Glazing',t,m)
    for name in ('Glareshield_Front','PressureBay'):
        save(folder,name,*backstop(*read(folder,name),name))

# The outside corner of the foot passes continuously into the new
# coaming. The black line is a seal against the glass, not a chrome edge.
def rimlines(hand):
    h=toe*hand
    return [line(h),line(h,2.15,1.26),line(h,6.65,1.05),line(h,8.25,-.94)]

def split(front):
    # The parent reduction has a few extremely long triangles reaching
    # from 3273 to 4292 mm. Slice these in their own planes and retain
    # the entire original surface ahead of the new windscreen landing.
    keep=[];reform=[]
    for tri in front:
        hi=[];lo=[]
        for a,b in zip(tri,np.roll(tri,-1,axis=0)):
            if a[2]<4287.5:lo.append(a)
            else:hi.append(a)
            if (a[2]<4287.5)!=(b[2]<4287.5):
                x,y=sorted([a,b],key=lambda v:v[2])
                vertex=x+(y-x)*((4287.5-x[2])/(y[2]-x[2]))
                vertex[2]=4287.5
                vertex[3:6]/=np.linalg.norm(vertex[3:6])
                hi.append(vertex)
                lo.append(vertex)
        for f,v in [(keep,lo),(reform,hi)]:
            for j in range(2,len(v)):f.append([v[0],v[j-1],v[j]])
    return np.array(keep),np.array(reform)
def forward(t,side):
    sign=-1 if side==9 else 1
    old,edges=rim(t)
    # Walk the retained frontier and replace only the inner perimeter.
    p=old[:,:3]
    idx=np.flatnonzero((p[:,1]<1958.55)&(p[:,2]>3000))
    path=edges[np.isin(edges,idx).all(1)]
    seq=[idx[np.argmin(abs(p[idx,0]))]]
    while len(path):
        sel=(path==seq[-1]).any(1)
        assert sel.sum()==1
        a,b=path[sel][0]
        seq.append(a if b==seq[-1] else b)
        path=path[~sel]
    assert len(seq)==len(idx)
    boundary=old[seq]
    stop=boundary[-1]
    assert abs(stop[2]-4695.45)<.1
    # Symmetric receiving curve projected onto the forebody map.
    skin=rimlines(sign)[-1]
    us=fore(skin[:,2])
    vs=22+384*(.35*toe/26+.65*np.sin(toe*angle))
    # Reserve room across the rather steep outboard face as it
    # approaches the longitudinal seam beneath the arch.
    vs-=21.*ease((toe-12)/11.)*ease((26-toe)/3.)
    q=np.zeros((len(skin),12));q[:,:3]=skin;q[:,6:8]=np.c_[us,vs]/4096
    # One knuckle on the receiving strip at the foot of the bow.
    q=np.vstack((q[:-1],q[-1]))
    a=np.concatenate([boundary,q[::-1]])
    # Sample the camber on both sides of the deck. The retained
    # forebody samples control the forward silhouette.
    def coord(v):return v[:,6:8]*4096
    border=coord(a)
    loop=np.column_stack([np.arange(len(a)),np.roll(np.arange(len(a)),-1)])
    points=[]
    for k in (2,4,6,8,10,12,14,16,18,20,22,24):
        k=np.flatnonzero(toe==k)[0]
        _,z,end=skin[k]
        for step in (54.,154.,294.,446.,598.):
            d=end-step
            if d<4300:continue
            x=abs(skin[k,0])
            depth=step*(.171+.056*ease((k-13)/10.)+.00006*step)
            # Increase roundness and meet the rising shoulder toward the rim.
            w=x+(458.-x)*.58*ease((k-8)/12.)*ease(step/378.)
            points.append([sign*w,z-depth,d,fore(d),vs[k]])
    points=np.array(points)
    inside0=inside(border,loop,points[:,3:5])
    points=points[inside0]
    # Fit a thin plate through the preserved leading and side knots and
    # the entire new perimeter. The old edge had different samples per side.
    from scipy.interpolate import RBFInterpolator
    surf=RBFInterpolator(border*[1.,.9],a[:,:2],kernel='thin_plate_spline')
    fit=surf(points[:,3:5]*[1.,.9])
    # Match the side wall tangent from the top of the arch. This last
    # turn still sits on the painted skin and must not curl under it.
    h=points[:,2]
    theta=(points[:,4]-22.)/384.
    rear=ease((h-4660.)/270.)*ease((theta-.72)/.14)
    w=449.32+np.maximum(0.,1960.-fit[:,1])*.074
    fit[:,0]=sign*(np.abs(fit[:,0])*(1-rear)+rear*w)
    points[:,:2]=fit
    a=np.vstack([a,np.column_stack([points[:,:3],np.zeros((len(points),3)),points[:,3:5]/4096,np.zeros((len(points),4))])])
    coords=coord(a)
    def close(f):
        f=np.array(f)
        f=f[inside(border,loop,coords[f].mean(1))]
        t=a[f]
        v=t[:,:,6:8];det=np.linalg.det(v[:,1:]-v[:,0:1])
        if np.mean(det)*sign<0:t=t[:,::-1].copy()
        p=t[:,:,:3]
        n=normals(p)
        print('deck',side,len(t),'outward',round(float(np.min(n[:,0]*sign+n[:,1])),3))
        t=smooth(t)
        # Same normal on each duplicate of the cut and its unmodified
        # side. In particular, avoid a false transverse shading line.
        for b in boundary:
            meet=(abs(t[:,:,:3]-b[:3])<.0001).all(2)
            t[meet,3:6]=b[3:6]
        centre=abs(t[:,:,0])<.0001
        t[centre,3]=0.
        t[centre,3:6]=normalize(t[centre,3:6])
        assert np.min(n[:,0]*sign+n[:,1])>.85
        return t
    return [coords.tolist(),loop.tolist()],close

def deck(t,m):
    p=t[:,:,:3];x,y,d=np.moveaxis(p,-1,0)
    v=t[:,:,7]*4096
    rim=np.isin(m,[6,7,11])&(d.min(1)>4291.9)&(d.max(1)<5060.1)&(y.min(1)>=1958.49)&(y.max(1)<1965.1)
    upper=(d.max(1)>4291)&(d.max(1)<5060.1)&(v.max(1)<406.1)&(d.min(1)<5059)&np.isin(m,[9,77])
    assert rim.sum()==206 and upper.sum()==93
    retain,turn=zip(*[split(t[upper&(m==k)]) for k in [9,77]])
    skin=cdt([forward(part,k) for k,part in zip([9,77],turn)])
    extra=[(p,np.full(len(p),k,np.int32)) for p,k in zip(retain,[9,77])]
    for k,sign,sheet in zip([9,77],[-1,1],skin):
        extra.append((sheet,np.full(len(sheet),k,np.int32)))
        l=rimlines(sign)
        for z,mat in enumerate([7,k,k]):
            # The windscreen landing and narrow bow share a dedicated
            # neutral painted strip. No fastener doubles on the lip.
            u=168.+toe*37.
            def mapped(v):return np.column_stack([u,np.full_like(u,v)])
            extra.append(quad(l[z],l[z+1],mat,axis=(.28*sign,1,-.22),
                         uv=(mapped(2692+z*23.),mapped(2715+z*23.)) if z else None))
    use=~(rim|upper)
    return join(t[use],m[use],*extra)
