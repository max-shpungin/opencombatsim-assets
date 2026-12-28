# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Re-form both inboard canopy rail edges and their two pressure beads.
Local glTF millimetres, with the original cap and hinge contact datums.
"""
import numpy as np
from quadrants import Batch,join
from structure import SHELL,unit
from sill_fit import bodies,surface


def rail(points,shape,side,style,rear,formed=False):
    # Corner lanes are ordered from the original f2_canopy.longeron and
    # enclosure.rail_clamps sections. Fit both raked end planes from the
    # exported trim so their continuous seal still lands on the actual shoe.
    shape=np.array(shape,float)
    points=points*[side,1,1]
    sections=[]
    for source,base in ((points[points[:,2]>-20],-12 if rear else -52),
                        (points[points[:,2]<(-1250 if rear else -1310)],-12 if rear else -182)):
        v=np.unique(source,axis=0)
        tgt=shape+[0,base]
        d=np.linalg.norm(tgt[:,None]-v[None,:,:2],axis=2)
        nearest=v[d.argmin(1)].copy()
        outside=d.min(1)>.01
        if outside.any():
            # The former reduction dropped one point of the aft black bead.
            assert style==1 and rear and list(np.where(outside)[0])==[5]
            nearest[5,:2]=tgt[5]
            nearest[5,2]=np.interp(tgt[5,1],v[v[:,1].argsort(),1],v[v[:,1].argsort(),2])
        sections.append(nearest)
    start,end=sections
    rows=[start]
    if not rear:
        for z,h in [(-386,-52),(-466,-76),(-666,-147),(-776,-182),(-1306,-182)]:
            rows.append(np.c_[shape+[0,h],np.full(len(shape),z)])
    rows.append(end)
    # A true corner radius between the broad painted flats. Leave the
    # underside drip and the heel untouched. Develop a continuous chart.
    if style==0:
        rows.insert(1,start-[0,0,18 if formed else 6])
        rows.insert(-1,end+[0,0,12 if formed else 6])
    lengths=([0,0,0,.91,2.1,2.4,2.65,2.64],[0,.56,.46,.68,.84,1.22,0],[0,.67,.57,.60,.54,0])[style]
    sign=-1 if style else 1
    def sweep(row,cap):
        curve=[]
        normal=[]
        owners=[]
        for k,(p,r) in enumerate(zip(row,lengths)):
            a=row[k-1]-p
            b=row[(k+1)%len(row)]-p
            u=-unit(a[:2])
            w=unit(b[:2])
            if r and not cap:
                for mu in np.linspace(0,1,6):
                    q=p+r*((1-mu)**2*a/np.linalg.norm(a[:2])+mu**2*b/np.linalg.norm(b[:2]))
                    curve.append(q)
                    normal.append(unit(u*(1-mu)+w*mu))
                    owners.append(k)
            else:
                curve.append(p)
                normal.append(w if k==0 else u if style and k==len(row)-1 else unit(u+w))
                owners.append(k)
            if formed and style==0 and k==5 and not cap:
                # Recess for the outer weather strip, drain, rolled inboard wear rail.
                # Keep both original ends and the fastener lands on the vertical face.
                # Each entry is x, height relative to the old flat, tangent in degrees.
                detail=[(442,0,0),(441.35,-.14,23),(440.83,-.54,53),
                        (440.62,-1.07,81),(440.46,-2.30,79),(440.13,-2.92,42),
                        (439.51,-3.18,0),(437.87,-3.18,0),(437.52,-3.,-54),
                        (437.2,-2.,-70),(436.62,-1.4,-28),(436.02,-1.27,0),
                        (433.03,-1.27,0),(432.39,-1.44,29),(431.92,-2.02,68),
                        (431.56,-2.98,54),(431.25,-3.18,0),(429.45,-3.18,0),
                        (429.01,-3.02,-41),(428.81,-2.47,-87),(428.69,-.49,-81),
                        (428.39,.25,-55),(427.87,.74,-30),(427.09,.94,-4),
                        (423.54,1.,0),(422.52,.86,16),(421.77,.48,37)]
                for x,h,alpha in detail:
                    blend=(446-x)/27
                    q=p*(1-blend)+row[6]*blend
                    q[1]+=h
                    curve.append(q)
                    normal.append(-np.array([np.cos(np.radians(alpha)),np.sin(np.radians(alpha))]))
                    owners.append(5 if x>432 else 6)
        d=np.array(normal)
        return np.array(curve),d[:,[1,0]]*[sign,-sign],owners
    steps=[sweep(row,style==0 and i in (0,len(rows)-1)) for i,row in enumerate(rows)]
    if formed and not style:
        for idx,offset in [(1,6),(-2,-5)]:
            p,n,ids=steps[idx]
            section=rows[idx].copy()
            section[:,2]+=offset
            first=ids.index(5)+6
            q=p.copy()
            q[:,2]+=offset
            m=n.copy()
            sel=slice(first,first+27)
            q[sel,1]=section[5,1]
            m[sel]=[0.,1.]
            j=1 if idx==1 else len(rows)-1
            steps.insert(j,(q,m,ids))
            rows.insert(j,section)
    pieces=[]
    for i,((p,n,idx),(q,m,jdx)) in enumerate(zip(steps,steps[1:])):
        # Longitudinal inclination gives the actual local slope of the sill.
        rise=np.mean(rows[i+1][:,1]-rows[i][:,1])/np.mean(rows[i+1][:,2]-rows[i][:,2])
        def row(v,d):
            s=np.r_[0,np.maximum(.78,np.linalg.norm(np.diff(v[:,:2],axis=0),axis=1)).cumsum()]
            ink=[1808,271,523][style]+s/s[-1]*[211,212,58][style]
            tc=np.c_[ink,128+.15*(v[:,2].mean()+630)+0*ink]
            if formed:
                if style==0:
                    # Monotone arc-length within each region of the extrusion.
                    j=np.argmax(v[:,0])
                    ink=np.interp(s,[0,s[j],s[-1]],[1684,1702,1830])
                    # Preserve registration of the wear strip for the full length.
                    if len(v)>8:
                        guide=[np.where(np.abs(v[:,0]-x)<.001)[0][-1]
                               for x in (442,440.46,437.87,436.02,433.03,431.25,429.45,427.09,423.54)]
                        ink=np.interp(np.arange(len(s)),np.arange(len(s))[[0,j,*guide,-1]],
                            [1684,1699,1730,1738,1747,1753,1766,1773,1781,1794,1804,1830])
                else:
                    ink=(1848 if style==1 else 1960)+s/s[-1]*(89 if style==1 else 64)
                tc=np.c_[ink,(1492+(v[:,2].mean()+1410)*.376 if not style
                               else 1892+105*(i%2))+0*ink]
            if formed and style:
                tc[:,1]=1892+105*(int(i+(v is q))%2)
            return v,unit(np.c_[d,-rise*d[:,1]]),tc
        if len(p)==len(q):
            j=np.arange(len(p)-1)
            f=np.vstack((np.c_[j,j+1,j+len(p)],np.c_[j+1,j+len(p)+1,j+len(p)]))
        else:
            assert style==0
            flip=len(p)>len(q)
            a,b=(jdx,idx) if flip else (idx,jdx)
            triangles=[]
            for j in range(len(b)-1):
                triangles.append([b[j],j+len(a),j+1+len(a)])
                if b[j+1]!=b[j]:
                    triangles.append([b[j],b[j+1],j+1+len(a)])
            f=np.array(triangles)
            if flip:f=(f+len(p))%(len(p)+len(q))
        pieces.append(surface(*(np.vstack((u,w)) for u,w in zip(row(p,n),row(q,m))),f))
        if not style:
            # Preserve the straight inboard plane and the dark underside crease.
            v=np.vstack((p[[-1,0]],q[[-1,0]]))
            t=np.c_[1830+(v[:,1]-np.repeat(v[1::2,1],2))*3,128+.15*(v[:,2]+630)]
            if formed:
                t=np.c_[1849+8*(v[:,1]-np.repeat(v[1::2,1],2)),np.repeat([1492+10*i,1502+10*i],2)]
            pieces.append(surface(v,np.tile([-1.,0,0],(4,1)),t,[[0,1,2],[1,3,2]]))
    if style:
        for index,ax in ((0,1),(-1,-1)):
            v=steps[index][0]
            # Keep the back edge open to its original inboard contact plane.
            # On the black profile the last point lies behind the inner lip.
            center=np.mean(v,axis=0)
            center[:2]=.7*center[:2]+.3*v[0,:2]
            j=np.arange(len(v))
            p=np.vstack([v,center])
            t=(p[:,:2]-center[:2])*6+[384 if style==1 else 553,128]
            pieces.append(surface(p,np.tile([0.,0,ax],(len(p),1)),t,np.c_[j,np.roll(j,-1),0*j+len(j)]))
    v,n,t,f=join(*pieces)
    return v*[side,1,1],n*[side,1,1],t,f[:,::side]


def apply(a,formed=False):
    for rear,frame in enumerate(('PilotCanopy_Frame','InstructorCanopy_Frame')):
        b=Batch(a,(frame,SHELL))
        ids,c,l,h=bodies(b.v,b.f)
        for side in (-1,1):
            group=((h-l)[:,2]>1000)&(np.sign(l[:,0])==side)&(np.sign(h[:,0])==side)
            for style,shape in enumerate((
                [(413,4),(417,2.2),(449,1.88),(451,4),(451,22),(446,29),(419,29),(413,23)],
                [(413.5,18.2),(410.4,18.5),(409.7,19.5),(409.7,21.3),(411.2,23.1),(414,24.8),(417,26.7)],
                [(413.6,4.1),(411.7,4.3),(410.8,5.5),(411,7.3),(412,8.4),(413.6,8.4)])):
                pick=group&(abs((h-l)[:,0]-[38,7.3,2.8][style])<.01)
                assert pick.sum()==1
                mask=pick[ids]
                points=b.v[np.unique(b.f[mask])]
                if not style:
                    z=b.v[b.f,2]
                    caps=(z.min(1)>-20)|(z.max(1)<(-1250 if rear else -1310))
                    mask=mask&~caps
                    assert (pick[ids]&caps).sum()==12
                b.replace(mask,rail(points,shape,side,style,rear,formed),0)
        b.end()
