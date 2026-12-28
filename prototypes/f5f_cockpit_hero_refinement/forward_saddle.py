# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Forward canopy saddles, RFU mm. Station locations from the F-2 installation.

Family photo 11 and owner 33 inform the rolled eye, cheek, pierced
web and contrasting pin end. Radii and pressings are estimates. All four
moving eyes and shafts stay on their approved axes, 0.6 mm off each land.
"""
import numpy as np
from structure import SHELL, unit
from sill_fit import Station, strip, surface, ears
from quadrants import join
from tread import field, bell, smooth
from pivot_metals import patch

# The foot spreads over the existing folded transverse deck. No loose
# hanging end below the small cheek. The internal slot follows the forged neck.
ARM=np.array([(-512,33),(-511,38.6),(-507.6,43.6),(-502.6,47),
    (-497,48),(-491.4,47),(-486.4,43.6),(-483.2,38.6),(-478,22),
    (-471,8),(-458,-10),(-428,-43),(-417,-50),(-395,-57),(-381,-68),
    (-374,-83),(-374,-101),(-399,-97),(-421,-85),(-446,-65),
    (-481,-29),(-501,-5),(-509,15)],float)
def slot(r):
    points=np.array([[-491,10],[-485,-3],[-476,-16],[-458,-36],[-440,-53]],float)
    a=np.arctan2(*np.gradient(points,axis=0)[:,::-1].T)
    def turn(p,b):
        return p+r*np.c_[np.cos(b),np.sin(b)]
    return np.vstack((turn(points[0],a[0]+np.linspace(np.pi,np.pi/2,5)),
          turn(points[1:-1],a[1:-1]+np.pi/2),
          turn(points[-1],a[-1]+np.linspace(np.pi/2,-np.pi/2,9)),
          turn(points[-2:0:-1],a[-2:0:-1]-np.pi/2),
          turn(points[0],a[0]-np.linspace(np.pi/2,np.pi,5)[:-1])))


OPEN=slot(6.6)
X=np.array([1.,0,0])
FIX=((375,29,4,50,-373,-383),(366,-14,-32,4,-363,-373),(355,-73,-81,-32,-354,-363))


def planar(p,normal,t):
    return surface(p,np.broadcast_to(normal,p.shape),t,ears(t))


def chart(q):
    y,z=q.T
    return np.c_[721+.74*(y+497+.81*(z-33)),10+1.08*(49-z)]


def triangulate(p,axis):
    # Flip shared diagonals inside convex quads to keep the top and bottom
    # arcs from forming thin fans against the opposite edge in half UV.
    t=chart(p[:,1:])
    f=ears(t)
    def quality(i,j,k):
        a,b=t[j]-t[i],t[k]-t[i]
        return (a[0]*b[1]-a[1]*b[0])/(a@a+b@b+(a-b)@(a-b))
    sign=np.sign(quality(*f[0]))
    for _ in range(len(f)*2):
        table={}
        for idx,(i,j,k) in enumerate(f):
            for u,w,v in ((i,j,k),(j,k,i),(k,i,j)):
                if (w,u) in table:
                    other,r=table[w,u]
                    old=min(sign*quality(u,w,v),sign*quality(w,u,r))
                    new=min(sign*quality(r,w,v),sign*quality(v,u,r))
                    if new>old+1.e-6:
                        f[idx]=r,w,v
                        f[other]=v,u,r
                        break
                table[u,w]=idx,v
            else:continue
            break
        else:break
    return surface(p,np.broadcast_to(axis,p.shape),t,f)


def casting():
    # A single pierced arm, with a true window through both cheeks.
    q=ARM
    s=unit(np.roll(q,-1,axis=0)-q)
    out=s[:,[1,0]]*[-1.,1.]
    m=unit(out+np.roll(out,1,axis=0))
    spread=m/np.sum(m*out,axis=1)[:,None]
    def row(w,points):
        return np.c_[np.full(len(points),w),points]
    p,b,h=row(362,q-1.26*spread),row(363.26,q),row(387.4,q)
    cut=slot(5.52)
    u,v,w=row(362,OPEN),row(363.18,cut),row(387.4,cut)
    def plate(p,u,axis):
        # Split through the crown of the bearing and the foot of the web.
        pieces=[]
        for i,j in ((np.arange(4,17),np.arange(12,-1,-1)),
                    (np.r_[16:len(p),0:5],np.r_[0,len(u)-1:11:-1])):
            piece=np.vstack((p[i],u[j]))
            pieces.append(triangulate(piece,axis))
        return join(*pieces)
    pieces=[plate(p,u,-X),plate(h,w,X)]
    def turn(p,b,h,m,ink):
        side=np.c_[np.zeros(len(m)),m]
        face=np.broadcast_to(-X,p.shape)
        arc=np.r_[0,np.linalg.norm(b-np.roll(b,-1,axis=0),axis=1).cumsum()]
        def uv(w):
            return np.c_[np.full(len(arc),w),13+228*arc/arc[-1]]
        idx=np.arange(len(p)+1)%len(p)
        pieces.append(strip(p[idx],b[idx],face[idx],side[idx],uv(ink),uv(ink+3)))
        pieces.append(strip(b[idx],h[idx],side[idx],side[idx],uv(ink+3),uv(ink+28)))
    turn(p,b,h,m,1901)
    turn(u,v,w,unit(cut-OPEN),1650)
    return join(*pieces)


def retainer(side,outer=False):
    # Retain the centre, replace the shallow cross decal with the
    # shouldered pin end and circlip die used on the opposite rocker.
    a=np.arange(24)*np.pi/12+(.86 if outer else .43)*side
    d=np.c_[np.cos(a),np.sin(a)]
    radial=np.c_[np.zeros(len(a)),d]
    root=np.array([362.22,-497,33])+9.36*radial
    face=np.array([360.28,-497,33])+8.28*radial
    if outer:
        root=np.array([362.23,-399,60])+6.93*radial
        face=np.array([360.77,-399,60])+6.16*radial
    t=[1551,1903]+d*38.1
    return join(strip(root,face,unit(radial-.21*X),unit(.27*radial-X),
                      [1551,1903]+d*41.,t,True),planar(face,-X,t))


def tower():
    # A stamped front face with a small rolled edge. Keep the three
    # original screw planes, including the angle of each countersink.
    rows=[]
    for z,a,e,b,c in ((-102.9,335,381,-377,-355),(-81,336,387,-378,-354),
            (-32,347,391,-394,-363),(4,354,397,-405,-373),
            (50,362,398,-413,-383),(61,362,398,-412,-385.5),
            (67,362,398,-410,-387.5),(71,368,395,-406,-391),
            (72.3,371,392,-403,-394)):
        r=2.65 if z<68 else 1.76
        rows.append([(x,y,z) for x,y in ((a,b+r),(a+r,b),(e-r,b),(e,b+r),
                    (e,c-r),(e-r,c),(a+r,c),(a,c-r))])
    p=np.array(rows)
    # Normals of broad flats stop at the formed corners. Do not average
    # a 40 mm panel and its 2.65 mm bevel as if they were one radius.
    dz=np.gradient(p,axis=0)
    q=[]
    def project(j):
        x,y,z=p[:,j].T
        return np.c_[627+.98*(x-np.interp(z,[-103,-81,-32,4,50,61,67,71,72.3],
                    [351,353,362,370,379,381,382,382,382])),9+(74-z)]
    def flank(j):
        x,y,z=p[:,j].T
        return np.c_[669+1.03*(y-np.interp(z,p[:,0,2],(p[:,0,1]+p[:,7,1])/2)),9+74-z]
    for j in range(8):
        k=(j+1)%8
        def normal(i):
            return unit(np.cross(p[:,(i+1)%8]-p[:,i],dz[:,i]))
        n=normal(j if j%2 else j-1)
        m=normal(j if j%2 else j+1)
        if j==5:
            u,v=project(j),project(k)
        elif j==7:
            u,v=flank(j),flank(k)
        else:
            u=np.c_[0*p[:,j,0]+1910,12+1.21*(74-p[:,j,2])]
            v=u+[4 if not j%2 else 28,0]
        q.append(strip(p[:,j],p[:,k],n,m,u,v))
    q.append(planar(p[0],[0,0,-1],[1910,108]+p[0,:,:2]-[355,-365]))
    q.append(planar(p[-1],[0,0,1],[1910,108]+p[-1,:,:2]-[380,-400]))
    return join(*q)


def drive(info,clock):
    x,z,h,k,y0,y1=info
    a=np.arange(14)*np.pi/7
    u,w=np.cos(a),np.sin(a)
    slope=(y1-y0)/(k-h)
    axis=unit(np.array([0.,1.,-slope]))
    center=np.array([x,y0+(z-h)*slope,z])
    across=np.c_[u,slope*w,w]*[1,1/np.hypot(1,slope),1/np.hypot(1,slope)]
    p=np.vstack((center+.43*axis,center+4.15*across))
    normal=np.vstack((axis,unit(axis+.12*across)))
    uv=np.vstack(([1928,696],[1928,696]+113*np.c_[np.cos(a+clock),-np.sin(a+clock)]))
    j=np.arange(1,15)
    return surface(p,normal,uv,np.c_[0*j,j,np.roll(j,-1)])
def margin(x,y,path):
    r=np.full_like(x,1.e3)
    for a,b in zip(path,np.roll(path,-1,axis=0)):
        u,v=b-a
        d=((x-a[0])*u+(y-a[1])*v)/(u*u+v*v)
        d=np.clip(d,0,1)
        r=np.minimum(r,np.hypot(x-a[0]-d*u,y-a[1]-d*v))
    return r


def paint(a,sheet):
    # The top-row generic rubber uses only two roughness codes and an
    # unmarked 5-level base. Pack its UVs into the same neutral stock,
    # keeping 12 px clear of the new pressings. No change to glazing.
    for key in a.parts:
        if key[1]!=SHELL:continue
        v,n,t,f=a.unpack(key)
        keep=(t[:,0]>512)&(t[:,0]<768)&(t[:,1]<256)
        if not keep.any():continue
        assert np.array_equal(keep[f].any(1),keep[f].all(1))
        t[keep,0]=521+.27*(t[keep,0]-521)
        a.put(key,v,n,t,f)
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
    shade=.92*sockets+.57*dirt+.36*valley
    wear=.54*edge+.54*high
    ht=.16*edge-.27*pocket-.38*sockets+.1*high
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


def apply(a,sheet,repack):
    from finish import refresh
    paint(a,sheet)
    refresh(a)
    st=Station(a,'Intercockpit_Bulkhead')
    for side in (-1,1):
        st.fit(st.match(side,335,398,-413,-354,-102.9,72),join(tower(),retainer(side,True)),side)
        st.fit(st.match(side,367,387.4,-512,-376,-100,47),casting(),side)
        st.b.keep[st.match(side,362,377,-512,-464,-56,45)]=False
        st.fit(st.match(side,361.62,362,-503.5,-490.5,26.5,39.5),retainer(side),side)
        for j,fix in enumerate(FIX):
            x,z=fix[:2]
            k=(abs(st.lo[:,0]+3.9-side*x)<.01)&(abs(st.hi[:,0]-3.9-side*x)<.01)
            k&=(abs(.5*(st.lo[:,2]+st.hi[:,2])-z)<.01)&(st.lo[:,1]>-390)&(st.hi[:,1]<-350)
            assert k.sum()==1
            st.fit(k[st.ids],drive(fix,.38+side*(.51+j*1.11)),side)
    st.b.end()
