# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Close-up returns on the compass, pull pins, seat lead and its ferrules.
Use the production wet_card and enclosure dimensions. All units in mm.
"""
import numpy as np
from quadrants import Batch,join
from structure import SHELL,unit
from sill_fit import bodies,surface,strip
from turned_detail import spin
from hoodtrim import bridge
from compass_bowl import CENTER,BOW


def compass(a):
    b=Batch(a,BOW)
    idx,c,l,h=bodies(b.v-CENTER,b.f)
    pick=(abs(h-[30.1,30.1,28])<.002).all(1)&(abs(l-[-30.1,-30.1,16.5])<.002).all(1)
    assert pick.sum()==1
    # Work from the same superellipse and 48-point glass. Restore a
    # common developed seam on each course. A rounded edge hugs the glass.
    def contour(width,height,depth,order,tilt,count=144):
        theta=np.arange(count)*2*np.pi/count
        q=np.c_[np.cos(theta),np.sin(theta)]
        q[abs(q)<1.e-10]=0
        d=np.sign(q)*abs(q)**(2/order)
        p=np.c_[d*[width,height],theta*0+depth]+CENTER
        normal=unit(np.sign(d)*abs(d)**(order-1)/[width,height])
        t=np.deg2rad(tilt)
        return p,np.c_[normal*np.cos(t),np.sin(t)+0*theta]
    outer=[contour(30.1,30.1,z,2,0) for z in (16.5,22.5)]
    for ang in np.linspace(9.,90.,10):
        w=27.6+2.5*np.cos(np.deg2rad(ang))
        outer.append(contour(w,w,22.5+2.5*np.sin(np.deg2rad(ang)),2,ang))
    outer.append(contour(25,15.7,25,4,90))
    inner=[contour(25,11,16.5,4,158),contour(25,15.7,25,4,158)]
    front=[contour(*q) for q in ((25,15.7,25,4,0),(25,15.7,27.40,4,0),
              (24.92,15.62,27.70,4,30),(24.7,15.4,27.92,4,60),
              (24.4,15.1,28,4,90),(22.87,13.77,28,4,90),
              (22.61,13.51,27.89,4,135),(22.5,13.4,27.68,4,180,48),
              (22.5,13.4,25.5,4,180,48))]
    pieces=[]
    for rings,x,w,y in ((outer,1291,84,12),(inner,270,215,108),(front,270,215,42)):
        for i,((p,n),(q,m)) in enumerate(zip(rings,rings[1:])):
            def chart(v,k):
                u=np.arange(len(v)+1)
                return np.c_[x+(72-abs(72-u) if w==84 else w*u/len(v)),np.full(len(v)+1,y+k*7)]
            u=np.r_[np.arange(len(p)),0]
            v=np.r_[np.arange(len(q)),0]
            pieces.append(surface(np.vstack((p[u],q[v])),np.vstack((n[u],m[v])),
                np.vstack((chart(p,i),chart(q,i+1))),bridge(len(p),len(q))))
    body=join(*pieces)
    radius=np.linalg.norm(body[0][:,:2]-CENTER[:2],axis=1)
    assert radius.max()<=30.1001
    assert np.hypot(25.2,26.)-3.74-radius.max()>2.35
    b.replace(pick[idx],body,0)
    b.end()


def cable(a):
    # The transverse diaphragm and its lead both inherit the same rake.
    b=Batch(a,('InstructorCanopy_Frame',SHELL))
    ids,c,l,h=bodies(b.v,b.f)
    def mount(mesh):
        v,n,t,f=mesh
        v=v.copy()
        v[:,2]+=.28*(v[:,1]+15.7)
        n=n.copy()
        n[:,1]-=.28*n[:,2]
        return v,unit(n),t,f
    def selection(x,y,count):
        q=(abs((l[:,0]+h[:,0])/2-x)<.01)&(abs((l[:,1]+h[:,1])/2-y)<.01)&(c==count)
        assert q.sum()==1
        return q[ids]
    for x,y in [(-157,195),(-203,31)]:
        # Buried foot. The crimped edge rounds into the annular face.
        row=[(11,56.8,40,0),(11,51.48,40,-2),(10.94,51.02,40,-18),
             (10.65,50.51,40,-44),(8.45,49.05,40,-58),(7.91,48.84,40,-77),(7.43,48.8,40,-90)]
        boss=spin(row,1920,[x,y,0])
        face=spin([row[-1],(5.72,48.8,40,-90),(5.37,48.9,40,-113),(4.62,49.16,40,-118)],
                  (1920,128,13),[x,y,0])
        b.replace(selection(x,y,58),mount(join(boss,face)),0)
    path=np.array([[-157,195,50],[-157,195,42],[-157,190,36],[-155,181,34],
            [-155,153,34],[-155,101,34],[-162,72,34],[-179,47,34],
            [-197,33,36],[-203,31,42],[-203,31,51]],float)
    # Quadratic B-spline with clamped terminal tangents. Round elbows
    # stay concentric with ferrules and retain the straight clamp station.
    middle=(path[:-1]+path[1:])*.5
    pts=[path[0]]
    for j,control in enumerate(path[1:-1]):
        for t in np.arange(6)/6:
            pts.append((1-t)**2*middle[j]+2*t*(1-t)*control+t*t*middle[j+1])
    pts=np.vstack((pts,middle[-1],path[-1]))
    tangent=unit(np.gradient(pts,axis=0))
    lengths=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
    u=np.array([1.,0,0])
    theta=np.linspace(0,2*np.pi,25)
    rows=[]
    for i,(p,d) in enumerate(zip(pts,tangent)):
        u=unit(u-(u@d)*d)
        n=np.cos(theta[:,None])*u+np.sin(theta[:,None])*np.cross(d,u)
        n[-1]=n[0]
        uv=np.c_[525+theta*9,10+227*lengths[i]/lengths[-1]+0*theta]
        rows.append((p+4.8*n,n,uv))
    hose=join(*(strip(p,q,n,m,t,w) for (p,n,t),(q,m,w) in zip(rows,rows[1:])))
    pick=(c==160)&(abs(l[:,0]+207.644)<.02)
    assert pick.sum()==1
    b.replace(pick[ids],mount(hose),0)
    b.end()


def sleeve(a,lean=False):
    for rear,seat in enumerate(('Pilot','Instructor')):
        center=[383,-168+170*rear,-1220+92*rear]
        b=Batch(a,(seat+'Canopy_Frame',SHELL))
        idx,c,l,h=bodies(b.v-center,b.f)
        def zone(r,z0,z1):
            pick=(abs(l-[-r,-r,z0])<.001).all(1)&(abs(h-[r,r,z1])<.001).all(1)
            assert pick.sum()==1
            return pick[idx]
        # Original 16-point grip seat. Ease away from that joint before
        # turning the visible shoulder. Keep 0.55 mm radial running gap.
        wall=[(11.12,125.4,16,-25),(11.54,126.26,48,-25),(12.04,127.21,64,-18),
             (12.18,127.86,64,-2),(12.16,128.45,64,10),(12.03,129.,64,26),
             (11.81,129.51,64,42),(11.53,129.87,64,63),(11.33,130.,64,82)]
        if lean: wall=[(r,z,min(n,32),t) for r,z,n,t in wall]
        grip=join(spin(wall,384,center),
                  spin([wall[-1],(4.5,130,40,90)],(1664,128,8),center),
                  spin([(4.5,130,40,180),(4.5,113.8,40,180)],1664,center),
                  spin([(4.5,113.8,40,90),(0,113.8,1,90)],(384,128,12),center))
        b.replace(zone(12.18,113.8,130),grip,0)
        fillet=[(7.76+.69*np.cos(t),134.72+.72*np.sin(t),32 if lean else 64,np.degrees(t))
                for t in np.linspace(-np.pi/2,0,4 if lean else 6)]
        upper=[(r,274-z,k,-t) for r,z,k,t in fillet[::-1]]
        collar=join(spin([(4.39,134,40,-90),*fillet],1152,center),
                    spin([fillet[-1],upper[0]],1152,center),
                    spin([*upper,(4.89,140,40,90),(4.39,139.58,40,160)],1152,center),
                    spin([(4.39,139.58,40,180),(4.39,134,40,180)],1664,center))
        b.replace(zone(8.45,134,140),collar,0)
        b.end()


def apply(a):
    import finish
    for step in (compass,cable,sleeve):
        step(a)
        finish.refresh(a)


def rolled_lips(a,lean=False):
    # The split window and OFF flag determine the well geometry. Round only
    # the outer 0.82 mm edge of the two retainers and keep those cuts intact.
    from turning import solid
    for seat,small,large in [('Pilot',-182.5,-130),('Instructor',-126,-71)]:
        b=Batch(a,(seat+'_Fittings','F2_Finishes'))
        for center,outer,depth in [([small,-363],28.765,-691.96),([large,-197],40.05,-689.76)]:
            rad=np.linalg.norm(b.v[:,:2]-center,axis=1)
            mask=((b.t[:,0]>=1970)&(b.t[:,0]<=1972)&(rad<outer+.01)&
                  (rad>outer-.83)&(abs(b.v[:,2]-depth-.41)<.42))[b.f].all(1)
            assert mask.sum()==64
            old=b.v[np.unique(b.f[mask])]
            rows=[(outer-.82+.82*np.cos(t),depth+.82*np.sin(t),np.degrees(t))
                  for t in np.linspace(0,np.pi/2,5 if lean else 8)]
            v,n,t,f=solid([32,64,64,64,32] if lean else [32,96,96,96,96,96,96,32],rows,[*center,0],[1970,10])
            for sl in (slice(32),slice(-32,None)):
                d=np.linalg.norm(v[sl,None]-old[None],axis=2)
                assert d.min(1).max()<.001
                v[sl]=old[d.argmin(1)]
            b.replace(mask,(v,n,t,f),'SATIN_BLACK_PHENOLIC')
        b.end()


def post_paint(a,sheet):
    # The formed recess now has a real crowned head. Only the smaller
    # contact shadow at the base needs to remain on the stamped upright.
    from forward_saddle import FIX,ARM,OPEN,margin,patch,bell,smooth,field
    sheets=[sheet(a,i) for i in (21,22,23)]
    y,x=np.indices((256,172),dtype=float)
    x+=596.5
    y+=.5
    z=83-y
    # Edges of the stamped stiffener. Each screw has a small dished
    # shoulder and a contact ring, in the actual plate plane.
    u=(x-627)/.98
    center=np.interp(z,[-103,-81,-32,4,50,61,67,71,72.3],[351,353,362,370,379,381,382,382,382])
    d=np.minimum.reduce([np.hypot(u+center-i,(z-j)*np.hypot(1,(q-p)/(k-h)))
                      for i,j,h,k,p,q in FIX])
    side=x>649
    along=np.where(side,(x-669)/1.03,u)
    limit=np.where(side,10.4,12.1)
    edge=bell((abs(along)-limit)/1.28)
    tip=np.hypot(along,(z-60))
    sockets=np.where(side,bell((tip-7.2)/1.23),bell((d-4.57)/1.22))
    high=np.where(side,bell((tip-8.3)/1.13),bell((d-6.25)/1.16))
    dirt=smooth((-z-78)/18)
    # Rolled stiffening line down the post and coined lands at the screws.
    weight=smooth((z+94)/11)*smooth((51-z)/14)
    valley=bell((abs(along)-9.9)/1.41)*weight
    pocket=smooth((8.95-abs(along))/2.65)*weight
    shade=.22*sockets+.57*dirt+.36*valley
    wear=.54*edge+.18*high
    ht=.16*edge-.27*pocket-.090*sockets+.1*high
    base=np.where(side,92.,106.)-9*pocket
    w=49-(y-10)/1.08
    f=(x-721)/.74-497-.81*(w-33)
    cut=(y<194)&(x>=690)
    dist=margin(f,w,ARM)
    radius=np.hypot(f+497,w-33)
    rim=bell((dist-1.85)/1.33)
    fillet=bell(margin(f,w,OPEN)/1.32)
    seat=bell((radius-9.63)/1.13)+.39*smooth((-w-71)/18)
    wear[cut]=(.98*rim+1.22*fillet+.7*bell((radius-11.1)/1.2))[cut]
    shade[cut]=seat[cut]
    ht[cut]=(.15*rim+.13*fillet-.25*seat)[cut]
    base[cut]=121.
    haze=field(x,y,8.6,631)
    bits=field(x,y,1.43,944)
    rub=wear*np.clip(.87+.24*haze+.26*bits,.1,1.4)
    tone=base-32*shade+21*rub+1.85*haze+.98*bits
    rgb=tone[...,None]+[0,7,13]
    rgb[cut]=tone[cut,None]+[0,5,-5]
    patch(sheets,596,0,rgb,144+3*haze-33*rub+12*shade,
          53+77*rub+51*cut,255-48*shade,ht+.013*bits)
