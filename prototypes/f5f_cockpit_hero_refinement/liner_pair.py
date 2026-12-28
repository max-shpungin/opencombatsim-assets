# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Pass 3. Pressed port reveal and two canopy crank assemblies, RFU mm.
The die offsets and fillets are inferred. Preserve the instrument lands,
flood pocket, gear pull, spindle fit and both original lever axes.
"""
import numpy as np
from structure import rfu,gltf,unit,X,FINISH
from quadrants import Batch,join
from sill_fit import Station,strip,surface,ears
from rail_fittings import radii,edge,chart,GRAY

SEATS=[('Front','Pilot_Panels',433,-444),('Rear','Instructor_Panels',496,-398)]


def wheel(v,n,t):
    count=len(v)
    j=np.arange(count)
    return surface(np.vstack((v,v.mean(0))),np.tile(n,(count+1,1)),
                   np.vstack((t,t.mean(0))),np.c_[j,(j+1)%count,j*0+count])


def closed(v):
    return np.vstack((v,v[0]))


def pocket(a):
    # True boundary on the panel face. Split the original planar fans
    # on the curved perimeter so the rolled edge has no T junctions.
    st=Station(a,'CockpitTub_Front')
    old=st.match(-1,435,448.5,565,685,-479.35,-307)
    assert old.sum()==236
    p=np.array([(683,-477),(684,-411),(685,-336),(680,-318),(669,-310),
                (658,-307),(621,-307),(600,-312),(588,-323),(577,-351),
                (567,-396),(565,-449),(566,-468),(569,-477),
                (575,-479.35),(677,-479.35)],float)
    b=Batch(a,('Pilot_Panels',FINISH))
    actual=rfu(b.v)
    runs=np.cumsum([r[1] for r in b.runs])
    d=unit(np.roll(p,-1,0)-p)
    m=unit(d+np.roll(d,1,0))
    m[[5,6]]=[-1,0]
    m[[14,15]]=[1,0]
    m[[0,1,2]]=d[0]
    arc=[]
    for j,count in enumerate([1,1,5,4,3,1,3,3,2,2,2,2,2,3,1,3]):
        k=(j+1)%len(p)
        t=np.linspace(0,1,count+1)[:,None]
        curve=p[j]+t*t*(3-2*t)*(p[k]-p[j])+t*(1-t)*np.linalg.norm(p[k]-p[j])*(
            (1-t)*m[j]-t*m[k])
        arc.extend(curve[:-1])
        if count==1:continue
        ends=np.c_[[-435.,-435.],p[[j,k]]]
        dist=np.linalg.norm(actual[:,None,:]-ends,axis=2)
        row,=np.flatnonzero((dist[b.f].min(1)<.002).all(1))
        tri=actual[b.f[row]]
        apex=tri[dist[b.f[row]].min(1).argmax()]
        pts=np.vstack((np.c_[t*0-435,curve],apex))
        u=b.t[b.f[row]]
        uv=u[0]+(pts[:,1:]-tri[0,1:])@np.linalg.solve(tri[1:,1:]-tri[0,1:],u[1:]-u[0])
        i=np.arange(count)
        part=surface(gltf(pts),np.tile(X,(len(pts),1)),uv,np.c_[i,i+1,i*0+count+1])
        b.replace(np.arange(len(b.f))==row,part,int(np.searchsorted(runs,row,side='right')))
    b.end()

    # Follow the same nose radius, depth and enamel strip as the
    # starboard flood-light opening. Retain the as-built port blank.
    q=np.array(arc)
    run=np.r_[0,np.cumsum(np.linalg.norm(np.diff(closed(q),axis=0),axis=1))]
    rings=[]
    tex=[]
    for x,d,r,u in [(435,0,0,7),(435.11,.63,.62,8),(435.43,1.15,1.14,9),
                    (435.91,1.52,1.49,10),(436.5,1.71,1.64,11),(448.5,4.56,1.64,25)]:
        y,z=q.T
        s=(z+479.35)/172.35
        rings.append(np.c_[x+0*y,y+d*(625-y)/60,z-d*s+r*(1-s)])
        tex.append(np.c_[run*0+u,1092+518*run/run[-1]])
    v=np.array(rings)
    tangent=unit(np.roll(v,-1,1)-v)
    tangent=unit(tangent+np.roll(tangent,1,1))
    n=unit(np.cross(np.gradient(v,axis=0),tangent))
    n[0]=-X
    pieces=[strip(closed(v[i]),closed(v[i+1]),closed(n[i]),closed(n[i+1]),tex[i],tex[i+1])
            for i in range(len(v)-1)]
    pieces.append(wheel(v[-1],-X,[1463,93]+(v[-1,:,1:]-[625,-392])*[.66,-.67]))
    st.fit(old,join(*pieces),-1)
    st.b.end()


def course(x,r,angle,phase,center=(0.,0.)):
    u=phase*np.pi/8
    radial=np.c_[np.cos(u),np.sin(u)]
    radial[abs(radial)<1.e-12]=0.
    normal=np.radians(angle)
    return (np.c_[x+0*u,center+r*radial],
            np.c_[0*u-np.cos(normal),np.sin(normal)*radial])


def land(first,second,paint,v0,v1):
    # Loft regular profiles, including unequal joins on hidden-side shoulders.
    v,n=first
    w,m=second
    def tex(p,k):
        return np.c_[np.linspace(paint-96,paint+96,len(p)),np.full(len(p),k)]
    t,u=tex(v,v0),tex(w,v1)
    if len(v)==len(w):return strip(v,w,n,m,t,u)
    # Merge monotonically around the axle. Inboard arc and web are
    # sampled independently so the crank still closes on the old web.
    def stations(p):
        if len(p)==27:return np.r_[np.arange(6),np.linspace(6,16,21)]/16
        return np.linspace(0,1,len(p))
    q,h=stations(v),stations(w)
    i=j=0
    faces=[]
    while i<len(v)-1 or j<len(w)-1:
        if j==len(w)-1 or (i<len(v)-1 and q[i+1]<=h[j+1]):
            faces.append((i,i+1,len(v)+j))
            i+=1
        else:
            faces.append((i,len(v)+j,len(v)+j+1))
            j+=1
    return surface(np.vstack((v,w)),np.vstack((n,m)),np.vstack((t,u)),faces)


def registered(piece,s,mask):
    # Stitched joins use the exact exported float of the surviving ring.
    v=piece[0]
    orig=s.v[np.unique(s.b.f[mask])]
    dist=np.linalg.norm(v[:,None]-orig,axis=2)
    near=dist.min(1)<.001
    v[near]=orig[dist[near].argmin(1)]
    return piece


def bearings(a):
    for _,name,y,z in SEATS:
        s=Station(a,name)
        old=s.match(1,404.1,433.1,y-20,y+20,z-20,z+20)
        x=s.v[:,0]
        r=np.linalg.norm(s.v[:,1:]-[y,z],axis=1)
        # Leave the inserted stub in its original bore.
        old&=(r[s.b.f].max(1)>6.14)
        assert old.sum()==192
        def row(x,r,angle,k=32):
            return course(x,r,angle,np.linspace(0,16,k+1),(y,z))
        steps=[(418.4,13.37,0,24),(419.18,14.4,78,24),
               (421.02,14.67,66,24),(425.54,19.28,56),(427.4,19.98,88),(433.1,20,90)]
        parts=[land(row(414.38,6.13,0,16),row(414.38,9.86,0,16),1664,32,77),
               land(row(414.38,9.86,90,16),row(418.4,9.86,90,16),896,77,111),
               land(row(418.4,9.86,0,16),row(*steps[0]),1664,104,127)]
        for i,(l,h) in enumerate(zip(steps,steps[1:])):
            parts.append(land(row(*l),row(*h),1664,127+16*i,143+16*i))
        s.fit(old,registered(join(*parts),s,old),1)
        s.b.end()


def mounts(a):
    for seat,_,y,z in SEATS:
        s=Station(a,'CockpitTub_'+seat)
        old=s.match(1,433.1,435,y-29,y+28,z-30,z+28)
        q=radii([[-29,13],[-28,-30],[22,-30],[28,-23],[28,19],[20,28],[-18,28]],3.4,3)
        normal,spread=edge(q)
        def rim(x,inset,angle,u):
            pts=q-inset*spread
            t=np.radians(angle)
            n=np.c_[np.full(len(q),-np.cos(t)),np.sin(t)*normal]
            return (np.c_[np.full(len(q),x),pts+[y,z]],n,
                    np.c_[np.linspace(1820,2020,len(q)+1),np.full(len(q)+1,u)])
        V,N,T=map(list,zip(rim(433.1,.95,0,60),rim(433.52,.16,66,84),rim(435,0,90,116)))
        uv=chart(q-.95*spread,GRAY)
        parts=[surface(V[0],N[0],uv,ears(uv))]
        for j in range(len(V)-1):
            parts.append(strip(closed(V[j]),closed(V[j+1]),closed(N[j]),closed(N[j+1]),T[j],T[j+1]))
        s.fit(old,join(*parts),1)
        s.b.end()


def fair(s,old):
    # Re-space the original blade stations, keeping both the root and
    # grip axes. Blend the corner normals of the cast shoulder across
    # the wide facets instead of leaving a sharp boundary at each flat.
    v=s.v.copy()
    n=rfu(s.b.n)
    f=s.b.f[old]
    D=np.array([0,np.sin(np.pi/8),np.cos(np.pi/8)])
    U=np.array([0,D[2],-D[1]])
    along=v@D
    use=np.unique(f)
    for src,w,h,d,tw,th in [(16.44,6.02,10.03,17.8,5.22,9.12),
                            (21.3,4.23,8.12,26.6,4.04,7.83)]:
        i=use[abs(along[use]-src)<.001]
        assert len(i)>0
        v[i]=d*D+np.outer(v[i,0]*tw/w,X)+np.outer((v[i]@U)*th/h,U)
    # Angle-weighted corner normals, including the boundary of the
    # opened quadrant. Preserve the turned lip below the blade.
    j=np.unique(f)
    pos,index=np.unique(v[j],axis=0,return_inverse=True)
    ids=np.zeros(len(v),int)
    ids[j]=index.reshape(-1)
    normals=np.zeros_like(pos)
    blade=(along[f].max(1)>15)&(along[f].min(1)<23)
    ff=f[blade]
    for k in range(3):
        i,l,m=np.roll(ff,k,axis=1).T
        a,b=unit(v[l]-v[i]),unit(v[m]-v[i])
        theta=np.arccos(np.clip((a*b).sum(1),-1,1))
        np.add.at(normals,ids[i],unit(np.cross(a,b))*theta[:,None])
    for src in (16.44,21.3):
        i=j[abs(along[j]-src)<.001]
        n[i]=unit(.66*unit(normals[ids[i]])+.34*n[i])
    keep=old.copy()
    keep[old]=blade
    i,back=np.unique(s.b.f[keep],return_inverse=True)
    s.fit(keep,(v[i],n[i],s.b.t[i],back.reshape(-1,3)),1)
    return n


def handles(a):
    for seat,_,_,_ in SEATS:
        s=Station(a,'CanopyHandle_'+seat)
        x,y,z=s.v.T
        r=np.hypot(y,z)
        f=s.b.f
        old=s.count[s.ids]==308
        normal=fair(s,old)
        front=old&(x[f].max(1)<-6.29)&(r[f].max(1)<14.01)
        angle=np.arctan2(z[f].mean(1),y[f].mean(1))*8/np.pi
        cyl=old&(abs(r[f]-14)<.001).all(1)&((angle<0)|(angle>6))
        assert front.sum()==46 and cyl.sum()==20
        # Match the six web-side segments and split the exposed arc.
        phase=np.r_[np.arange(6),np.linspace(6,16,21)]
        a0=course(-8,12.7,0,np.linspace(0,16,33))
        a1=course(-7.54,13.64,53,np.linspace(0,16,33))
        a2=course(-6.3,14,90,phase)
        a3=course(6.3,14,90,np.arange(6,17))
        # Match boundary normals to the adjoining cast web.
        for i in range(1,6):
            index=np.where(np.linalg.norm(s.v-a2[0][i],axis=1)<.001)[0]
            a2[1][i]=unit(normal[index].mean(0))
        v=a0[0][:-1]
        pieces=[wheel(v,-X,[1152,128]+v[:,1:]*[4,-4]),
                land(a0,a1,1152,64,78),land(a1,a2,1152,78,91),
                land(tuple(k[6:] for k in a2),a3,1152,91,175)]
        s.fit(front|cyl,registered(join(*pieces),s,front|cyl),1)
        washer=s.match(1,-10,-8,-7.2,7.2,-7.2,7.2)
        phase=np.linspace(0,16,25)
        v=course(-10,7.2,0,phase)[0][:-1]
        s.fit(washer,join(wheel(v,-X,[1664,128]+v[:,1:]*[8,-8]),
                           land(course(-10,7.2,90,phase),course(-8,7.2,90,phase),1664,110,146)),1)
        screw=s.match(1,-11.15,-10,-5,5,-5,5)
        ids=np.unique(f[screw])
        ids=ids[s.b.t[ids,0]>1800]
        # Preserve the exact phase of each engraved cross drive.
        chartmap=np.linalg.lstsq(np.c_[s.v[ids,1:],np.ones(len(ids))],s.b.t[ids],rcond=None)[0]
        phase=np.linspace(0,16,21)
        nose=course(-11.15,4.3,59,phase)
        tip=nose[0][:-1]
        t=np.c_[tip[:,1:],np.ones(len(tip))]@chartmap
        s.fit(screw,join(wheel(tip,-X,t),
                          land(nose,course(-10,5,59,phase),896,44,174)),1)
        s.b.end()
