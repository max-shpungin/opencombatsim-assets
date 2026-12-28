# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pass 3. Return the pressed liner into each flood pocket and fair the bow shoes.

Station RFU, mm. Old sheet dies and lens stations are the hard points. The
additional sections describe formed edges, not new fittings or attachments.
"""
import numpy as np
from hoodtrim import foot
from quadrants import Batch, join
from sill_fit import Station, strip, surface
from structure import BAYS, FINISH, HARDWARE, rfu, gltf, unit, X, Y, Z


def fan(batch, side, edge, missing=False):
    # Divide each bordering triangle at the true quadrant, not on its
    # old chord. Keep the original plane and affine paint registration.
    v=rfu(batch.v)
    sign=np.array([side,1,1])
    face=batch.f
    rows=np.flatnonzero((abs(v[:,0]-edge[0,0]*side)<.001)[face].all(1))
    tr=v[face[rows]]*sign
    runs=np.cumsum([r[1] for r in batch.runs])
    for j in [*range(1,25,2),*range(26,50,2)]:
        u,w,q=edge[j:j+3]
        select=(np.linalg.norm(tr-u,axis=2).min(1)<.002)&(np.linalg.norm(tr-q,axis=2).min(1)<.002)
        if missing and 17<=j<=23:
            # A removed fan in the instructor port skin leaves this arc
            # open all the way up to the common forward shoulder.
            assert not select.any()
            apex=np.array([435.,701.,-234.])
            p=np.vstack((u,w,q,apex))
            t=[725.,1311.]-.81*p[:,1:]
            run='FS_36231_DARK_GULL_GRAY'
        else:
            row,=rows[select]
            assert batch.keep[row]
            batch.keep[row]=False
            tri=v[face[row]]*sign
            other=np.argmax(np.minimum(np.linalg.norm(tri-u,axis=1),np.linalg.norm(tri-q,axis=1)))
            p=np.vstack((u,w,q,tri[other]))
            t=batch.t[face[row]]
            t=t[0]+(p[:,1:]-tri[0,1:])@np.linalg.solve(tri[1:,1:]-tri[0,1:],t[1:]-t[0])
            run=int(np.searchsorted(runs,row,side='right'))
        batch.add(run,surface(gltf(p*sign),gltf(np.tile(-side*X,(4,1))),t,[[0,1,3],[1,2,3]]))


def aperture(st,front,back,side,bay,missing):
    a,b,sill,top,lo,hi,h,g,_=bay
    old=st.match(side,435,448.5,a,b,sill,top)
    assert old.sum()==108
    t=np.linspace(0,np.pi/2,25)
    y=np.r_[b,hi+(b-hi)*np.cos(t),lo-(lo-a)*np.sin(t),a]
    z=np.r_[sill,top-h*(1-np.sin(t)),top-g*(1-np.cos(t)),sill]
    arc=np.r_[0,np.cumsum(np.hypot(np.diff(y),np.diff(z)))]
    # Steep rolled nose blending into a sloping reveal. Bottom flange
    # carries the same roll and both corners share the full course.
    section=np.array([[435.,0.,0.,7.],[435.11,.63,.62,8.],
                      [435.43,1.15,1.14,9.],[435.91,1.52,1.49,10.],
                      [436.5,1.71,1.64,11.],[446.75,4.12,1.64,22.],
                      [448.5,4.56,1.64,25.]])
    courses=[]
    ledges=[]
    for x,d,r,u in section:
        p=np.c_[y*0+x,y+d*(1-2*(y-a)/(b-a)),z-d*(z-sill)/(top-sill)]
        p[[0,-1],2]=sill+r
        courses.append((p,np.c_[y*0+u,1092+518*arc/arc[-1]]))
        floor=p[[0,-1]]*[side,1,1]
        uv=np.c_[1899.5+side*(x-441.75)*128/6.75+np.zeros(2),1748.5+80*(b-floor[:,1])/(b-a)]
        ledges.append((floor,uv))
    fan(front,side,courses[0][0],missing)
    fan(back,side,courses[-1][0])
    p,t=map(np.array,zip(*courses))
    d=unit(np.diff(p,axis=1))
    tang=unit(np.concatenate((d[:,:1],d),axis=1)+np.concatenate((d,d[:,-1:]),axis=1))
    tang[:,[0,1,25,26,50,51]]=np.array([Z,Z,-Y,-Y,-Z,-Z])
    n=unit(np.cross(np.gradient(p,axis=0),tang))
    n[0]=-X
    st.fit(old,join(*(strip(p[i],p[i+1],n[i],n[i+1],t[i],t[i+1]) for i in range(len(p)-1))),side)
    p,t=map(np.array,zip(*ledges))
    n=unit(np.cross(np.gradient(p,axis=0),Y))*side
    n[0]=-side*X
    n[4:]=Z
    x,y,z=rfu(back.v).T
    old=((abs(z-sill)<.002)&(x*side>434.9)&(x*side<449)&(y>a-.01)&(y<b+.01))[back.f].all(1)
    assert old.sum()==4
    back.replace(old,join(*(strip(gltf(p[i]),gltf(p[i+1]),gltf(n[i]),gltf(n[i+1]),t[i],t[i+1])
                            for i in range(len(p)-1))),0)


def interpolate(p,tangent,step,count):
    x=np.arange(count).reshape(-1,1,1,1)/count
    a,b=p[None,:-1],p[None,1:]
    m,n=tangent[None,:-1]*step,tangent[None,1:]*step
    q=a+(b-a)*x*x*(3-2*x)+x*(1-x)*((1-x)*m-x*n)
    return np.concatenate((q.transpose(1,0,2,3).reshape(-1,*p.shape[1:]),p[-1:]))


def shoe(st,rear,side):
    # The boot rolls under the flange. Preserve the two compressed,
    # nearly square bottom corners and every seal station. Limit slopes
    # fore and aft so the crown cannot bulge into the adjoining bow.
    rows=rfu(foot(rear)[0][:99,:3]).reshape(9,11,3)[:,:10]
    lo,hi=rows.min((0,1)),rows.max((0,1))
    old=st.match(side,lo[0],hi[0],lo[1],hi[1],lo[2],hi[2])
    dy=np.diff(rows[:,0,1])[:,None,None]
    slope=np.diff(rows,axis=0)/dy
    a,b=slope[:-1],slope[1:]
    m=np.divide(2*a*b,a+b,out=np.zeros_like(a),where=a*b>0)
    course=interpolate(rows,np.concatenate((slope[:1],m,slope[-1:])),dy,3)
    section=course.transpose(1,0,2)
    delta=np.diff(section,axis=0)
    g=unit(delta)
    tangent=np.concatenate((g[:1],unit(g[1:]+g[:-1]),g[-1:]))
    tangent[1]=g[0]
    p=interpolate(section,tangent,np.linalg.norm(delta,axis=2,keepdims=True),3).transpose(1,0,2)
    dr=unit(np.diff(p,axis=1))
    cross=np.concatenate((dr[:,:1],dr[:,:-1]+dr[:,1:],dr[:,-1:]),axis=1)
    n=unit(np.cross(np.gradient(p,p[:,0,1],axis=0),cross))
    # Develop the unchanged rubber die by true distance from the inner edge.
    s=np.c_[np.zeros(len(p)),np.cumsum(np.linalg.norm(np.diff(p,axis=1),axis=2),axis=1)]
    t=np.stack((388+1.2*(s-s[:,18:19]),29+1.76*(701-p[:,:,1])),axis=2)
    parts=[strip(p[i],p[i+1],n[i],n[i+1],t[i],t[i+1]) for i in range(len(p)-1)]
    floor=p[:,[0,-1]].copy()
    chart=np.stack((388+(floor[:,:,0]-420)*1.2,29+(701-floor[:,:,1])*1.76),axis=2)
    down=np.tile(-Z,(len(p),1))
    parts.append(strip(floor[:,0],floor[:,1],down,down,chart[:,0],chart[:,1]))
    for end,normal in ((p[0],-Y),(p[-1],Y)):
        j=np.arange(len(end))
        faces=np.c_[j,np.roll(j,-1),np.full(len(j),len(j))]
        end=np.vstack((end,.5*(end[3]+end[19])))
        uv=(end[:,[0,2]]-[411,-218])*2+[384,128]
        parts.append(surface(end,np.tile(normal,(len(end),1)),uv,faces))
    st.fit(old,join(*parts),side)


def apply(a,sheet,repack):
    for rear in (False,True):
        tub='CockpitTub_'+('Rear' if rear else 'Front')
        panel='Instructor_Panels' if rear else 'Pilot_Panels'
        st,boot=Station(a,tub),Station(a,panel)
        front=Batch(a,(panel,FINISH))
        back=Batch(a,(tub,HARDWARE))
        for side in (-1,1):
            for i,bay in enumerate(BAYS[rear*2+int(side>0)]):
                aperture(st,front,back,side,bay,rear and side<0 and i==1)
            shoe(boot,rear,side)
        for b in (st.b,boot.b,front,back):
            b.end()

