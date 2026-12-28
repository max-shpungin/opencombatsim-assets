# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Stamped drives on both sills, panel returns and overhead members.
Preserve original screw clocking, paint samples, axis and mounting land.
"""
import numpy as np
from structure import unit,SHELL
from quadrants import Batch,H,join
from sill_fit import bodies,surface,strip,Station
from layout import intercom
from turned_detail import spin


def screw(v,n,t,origin,lean=False):
    uv=t-origin
    r=np.linalg.norm(uv,axis=1)
    edge=r>.9*r.max()
    if (r.max()>120 or r.max()<60 or np.ptp(r[edge])>.015
        or np.any(r[~edge]>.01) or edge.sum()<8 or (~edge).sum()>1):return
    # Invert the original two texture axes, including rotated and mirrored dies.
    matrix=np.c_[uv[edge],np.ones(edge.sum())]
    M,_,_,_=np.linalg.lstsq(matrix,v[edge],rcond=None)
    if np.max(abs(v[edge]-matrix@M))>.001:return
    p,q,center=M
    if abs(unit(p)@unit(q))>.001 or abs(np.linalg.norm(p)-np.linalg.norm(q))>.001:return
    axis=unit(np.cross(p,q))
    if axis@n.mean(0)<0:axis=-axis
    height=.23 if not (~edge).any() else (v[~edge][0]-center)@axis
    if not .01<=height<=1.6:return
    radius=r.max()*np.linalg.norm(p)
    if not 1.75<radius<6.3:return
    count=24 if radius>=4 else 20
    if lean:count=20 if radius>=4. else 16 if radius>=3. else 12
    a=np.arange(count)*np.pi*2/count
    d=np.c_[np.cos(a),np.sin(a)]
    radial=unit(d@M[:2])
    j=np.arange(count)
    if lean:
        # One shallow crown. Keep the previous clocking, drive, diameter and rise.
        return surface(np.vstack((center+radius*radial,center+height*axis)),
                       np.vstack((unit(axis+radial*min(.36,3*height/radius)),axis)),
                       np.vstack((origin+d*r.max(),origin)),np.c_[j,(j+1)%count,j*0+count])
    K=.77
    # Leave the centre and circumference where they were. Separate the
    # rounded edge's response from the wide flat of the driver recess.
    t=origin+d*r.max()
    k=origin+K*d*r.max()
    w=center+radius*K*radial+.61*height*axis
    m=unit(axis+radial*min(.24,height/radius))
    z=unit(axis+radial*min(.66,4*height/radius))
    cap=surface(np.vstack((w,center+height*axis)),np.vstack((m,axis)),
                np.vstack((k,origin)),np.c_[j,(j+1)%count,j*0+count])
    return join(cap,strip(w,center+radius*radial,m,z,k,t,True))


def heads(a,lean=False):
    total=0
    for key in a.parts:
        if key[0] not in ('Pilot_Panels','Instructor_Panels','PilotCanopy_Frame',
            'InstructorCanopy_Frame','WindscreenBow_Front','CockpitTub_Front',
            'CockpitTub_Rear','Intercockpit_Bulkhead'):continue
        if key[1] not in [SHELL,H]:continue
        b=Batch(a,key)
        ids,c,l,h=bodies(b.v,b.f)
        for i in np.where((c>=8)&(c<=16)&((h-l).max(1)<13))[0]:
            mask=ids==i
            j=np.unique(b.f[mask])
            if key==('Pilot_Panels',H) and intercom(b.v[j],H).any():continue
            origins=([1928.,696.],) if key[1]==SHELL else ([1544.5,104.5],[1748.5,92.5])
            for origin in origins:
                part=screw(b.v[j],b.n[j],b.t[j],origin,lean)
                if part:
                    assert len(b.runs)==1
                    b.replace(mask,part,0)
                    total+=1
                    break
        if not b.keep.all():b.end()
    print('Re-turned fasteners',total)
    return total


def pull(a):
    # Both pull eyes retain the OD, inside diameter and round wire thickness.
    # Smooth the wire where it enters the collar, using its existing chart.
    for name in ('BreakerPin_Front','BreakerPin_Rear'):
        b=Batch(a,(name,SHELL))
        alpha=np.linspace(0.,2*np.pi,65)
        s,c=np.sin(alpha),np.cos(alpha)
        s[0]=s[-1]=s[32]=c[16]=c[48]=0
        rows=[]
        for j,beta in enumerate(np.linspace(0.,2*np.pi,17)):
            x=1.36*np.sin(beta) if 0<j<16 else 0.
            r=8.395-1.285*np.cos(beta)
            p=np.c_[s*0+x,r*s,15.5-r*c]
            n=unit(np.c_[s*0+x/1.36**2,-s*np.cos(beta)/1.285,c*np.cos(beta)/1.285])
            t=np.c_[880+2*j+s*0,232-208*alpha/(2*np.pi)]
            rows.append((p,n,t))
        pieces=[strip(p,q,n,d,t,u) for (p,n,t),(q,d,u) in zip(rows,rows[1:])]
        b.replace(b.keep.copy(),join(
            spin([(3.78,-27.6,40,0),(3.78,-.3,40,0)],896),
            spin([(3.78,-.3,40,-90),(6.29,-.3,30,-74)],(896,128,13)),
            spin([(6.29,6.26,30,17),(6.12,6.54,60,39),(5.6,7.02,60,57),
                  (5.17,7.22,60,80),(0,7.22,1,90)],(896,128,13)),*pieces),0)
        b.end()


def uprights(a):
    # Use the exact tower's eight edge courses, including the three
    # fastener lands. Recover the quarter turns between adjoining flats.
    import forward_saddle as saddle
    source=saddle.tower()
    p,n,t=source[:3]
    raw=p[:8*18].reshape(8,2,9,3)
    coords=t[:8*18].reshape(8,2,9,2)
    raw=raw[:,0].transpose(1,0,2)
    z=raw[:,0,2]
    # Two smooth transitions above the top bearing. The left and right
    # planes do not move below the upper edge of the retainer.
    rows=list(raw[:7])
    for i in [6,7]:
        start=raw[i]
        end=raw[i+1]
        u0=(end-start if i==6 else (end-raw[i-1])*.5)
        u1=((raw[i+2]-start)*.5 if i==6 else end-start)
        for q in np.linspace(.2,1,5):
            rows.append((1-3*q*q+2*q**3)*start+(3*q*q-2*q**3)*end
                    +q*(1-q)*((1-q)*u0-q*u1))
    rows=np.array(rows)
    top=rows[:,0,2]
    sections=[]
    for j in range(8):
        k=(j+1)%8
        if j%2:
            # Carry the old chart registration over the front and side flats.
            xy=coords[j]
            strips=np.stack([np.c_[np.interp(top,z,uv[:,0]),np.interp(top,z,uv[:,1])] for uv in xy],axis=1)
            sections.append((rows[:,[j,k]],strips))
        else:
            start,end=rows[:,j],rows[:,k]
            corner=start.copy()
            corner[:,j//2%2]=end[:,j//2%2]
            # Alternate between the two possible rectangular corners.
            for axis in (0,1):
                if abs(start[0,axis]-rows[0,j-1,axis])<.001:
                    corner[:,axis]=start[:,axis]
                    corner[:,1-axis]=end[:,1-axis]
            q=np.linspace(0,np.pi/2,7)
            band=corner[:,None]+(start-corner)[:,None]*np.cos(q)[None,:,None]+(end-corner)[:,None]*np.sin(q)[None,:,None]
            band[:,0]=start
            band[:,-1]=end
            chart=np.empty((len(top),7,2))
            chart[:,:,0]=1904+np.arange(7)*2
            chart[:,:,1]=12+1.21*(74-top[:,None])
            sections.append((band,chart))
    mesh=[]
    for v,tex in sections:
        dz=np.gradient(v,axis=0)
        normal=unit(np.cross(np.gradient(v,axis=1),dz))
        for r in range(len(top)-1):
            mesh.append(strip(v[r],v[r+1],normal[r],normal[r+1],tex[r],tex[r+1]))
    for i,axis in ((0,-1),(-1,1)):
        rim=np.vstack([v[i,:-1] for v,tex in sections])
        cap=np.vstack((rim,rim.mean(0)))
        uv=[1910,108]+cap[:,:2]-cap[-1,:2]
        j=np.arange(len(rim))
        mesh.append(surface(cap,np.tile([0.,0,axis],(len(cap),1)),uv,np.c_[j,np.roll(j,-1),0*j+len(j)]))
    st=Station(a,'Intercockpit_Bulkhead')
    for side in (-1,1):
        st.fit(st.match(side,335,398,-413,-354,-102.9,72.3),join(*mesh),side)
    st.b.end()
