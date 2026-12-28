# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pass 3. Sweep the pilot rail, both beads, acrylic and fixed sill through one bend.
Distances in exported mm. z=0 is the joint under the pilot's shoulder.
"""
import numpy as np
from quadrants import Batch,join
from structure import SHELL,unit
from sill_fit import bodies,surface,strip
from rail_fittings import edge,GRAY,PAINT,RUBBER
PILOT='PilotCanopy_Frame'
SPAN=44.
ARC=np.linspace(-SPAN,SPAN,9)
SLOPE=35./110.
def path(z):
    if z>=SPAN:return z*SLOPE
    if z<=-SPAN:return 0.
    return SLOPE*(z+SPAN)**2/(4*SPAN)
def grade(z):
    if z<-SPAN:return 0.
    if z<=SPAN:return SLOPE*(z+SPAN)/(2*SPAN)
    if z<111:return .5*(SLOPE+.355)
    if z<311:return .5*(.355+.3)
    if z<391:return .15
    return 0.
def orient(n,g):
    return unit(np.c_[n[:,:2],-g*n[:,1]])
def ramp(v,n,t,s,d):
    p=v.copy()
    p[:,1]+=path(s)
    p[:,2]=s-d
    return p,orient(n,grade(s)),t.copy()
def between(a,b,u,w):
    # Stitch two rows with a shared order, including flattened runouts.
    # No split vertices or T junctions at the changes in sampling.
    i=j=0
    offset=len(u)
    f=[]
    while i+1<len(u) or j+1<len(w):
        if j+1==len(w) or (i+1<len(u) and u[i+1]<=w[j+1]):
            f.append([i,i+1,j+offset]);i+=1
        else:
            f.append([i,j+offset,j+1+offset]);j+=1
    return surface(*(np.vstack(pair) for pair in zip(a,b)),f)

def cross(b,mask,size,main):
    ids=np.unique(b.f[mask])
    ink=b.t[ids]
    ids=ids[(ink[:,1]>1400)&(ink[:,0]<(1831 if main else 2048))]
    rows=[]
    for v in np.unique(b.t[ids,1].round(3)):
        row=ids[abs(b.t[ids,1]-v)<.0006]
        if not main:continue
        ind=row[np.unique(b.t[row,0],return_index=True)[1]]
        assert len(ind) in (8,size)
        rows.append(tuple(k[ind] for k in (b.v,b.n,b.t)))
    if not main:
        for z in [-1328,-1306,-776,-666,-466,-386,5]:
            s=b.v[ids,2]
            row=ids[s<-1310 if z==-1328 else s>-20 if z==5 else abs(s-z)<.01]
            ind=row[np.unique(b.t[row,0],return_index=True)[1]]
            assert len(ind)==size
            rows.append(tuple(k[ind] for k in (b.v,b.n,b.t)))
    assert len(rows)==(11 if main else 7)
    return rows

def moving(a):
    b=Batch(a,(PILOT,SHELL))
    ids,count,lo,hi=bodies(b.v,b.f)
    for side in (-1,1):
        for size,cost in [(60,1108),(32,436),(26,352)]:
            group=(count==cost)&(lo[:,0]*side>395)&(hi[:,2]-lo[:,2]>1000)
            assert group.sum()==1
            allfaces=group[ids]
            main=size==60
            rows=cross(b,allfaces,size,main)
            k=4 if main else 2
            v0,n0,t0=rows[k]
            assert abs(v0[:,2]+776).max()<.001
            # Move the unnecessary last flat station into the bend. Maintain
            # the exact screw lands, paint bands, knife edges and end planes.
            rows=rows[:k-1]+[ramp(v0,n0,t0,z,776) for z in ARC]+rows[k+1:]
            spans=[]
            pieces=[]
            for i,(v,n,t) in enumerate(rows):
                z=v[:,2].mean()+776.
                if main:
                    pick=np.arange(size)
                    # The original flat terminations have 27 collinear points
                    # where the rain grooves have already faded to zero depth.
                    if len(v)==8:
                        pick=np.array([0,1,2,5,11,20,48,59])
                    elif i in (1,len(rows)-2):
                        pick=np.r_[0:21,21,34,47,48:60]
                        assert np.ptp(v[21:48,1])<.0001
                    elif abs(z)<SPAN+.01:
                        pick=np.delete(pick,[4,6,7,10,13,16,19,49,52,55,58])
                    if abs(z)<SPAN+.01:t[:,1]=1492+(z+634)*.376
                else:
                    # The two sub-mm bead fillets use their original tangents
                    # and an analytic midpoint, even at the inclined end.
                    groups=(size-2)//6
                    start=1+6*np.arange(groups)
                    pick=np.r_[0,np.c_[start,start+2,start+5].ravel(),size-1]
                    for p in start:
                        v[p+2]=.625*(v[p+2]+v[p+3])-.125*(v[p+1]+v[p+4])
                        t[p+2]=(t[p+2]+t[p+3])/2.
                        n[p+2]=unit(n[p+2]+n[p+3])
                    # One developed rubber chart over the whole bend. Keep the end grooves
                    # on the same patch, with no short repeated bands under raking light.
                    t[:,1]=np.interp(z,[-560,-44,44,110,310,390,796],[1892,1968,1982,1997,1892,1997,1892])
                n=orient(n,grade(z))
                if len(v)==8:
                    spans.append(((v,n,t),pick))
                else:
                    spans.append(((v[pick],n[pick],t[pick]),pick))
            for i,((p,u),(q,w)) in enumerate(zip(spans,spans[1:])):
                pieces.append(between(p,q,u,w))
                if main:
                    # The rivet face is a separate plane. Reuse the seam along
                    # the drip lip with independent normals on both shoulders.
                    v=np.vstack((p[0][[-1,0]],q[0][[-1,0]]))
                    # Develop the exposed metal between the seals in mm, with
                    # the long axis along U. Keep the casting grain isotropic
                    # across the turn, including the original flat land.
                    chart_x=np.interp(v[:,2]+776,[-552,-544,-539,-44,44,110,310,390,755,790],
                                      [1852,1865,1876,2022,1852,1980,1852,2010,1852,1918])
                    tc=np.c_[chart_x,1520+1.93*(v[:,1]-np.repeat(v[1::2,1],2))]
                    pieces.append(surface(v,np.tile([-side,0.,0.],(4,1)),tc,[[0,1,2],[1,3,2]]))
            mask=allfaces.copy()
            if main:
                mask &= (b.t[b.f,1]>1400).all(1)
                assert allfaces.sum()-mask.sum()==12
            else:
                for j,ax in ((0,-1),(-1,1)):
                    v=spans[j][0][0]
                    center=.7*np.mean(v,axis=0)+.3*v[0]
                    p=np.vstack((v,center))
                    uv=(p[:,:2]-center[:2])*[side*6,6]+[384 if size==32 else 553,128]
                    r=np.arange(len(v))
                    pieces.append(surface(p,np.tile([0.,0.,ax],(len(p),1)),uv,
                        np.c_[r,np.roll(r,-1),r*0+len(v)]))
            b.replace(mask,join(*pieces),0)
    b.end()

def acrylic(a):
    # The existing airflow chart and the next interior glass course remain
    # registered. Insert just the narrow boundary fan at the metal groove.
    b=Batch(a,(PILOT,'OCS_CANOPY_GLASS'))
    for side in (-1,1):
        v,n,t,f=b.v,b.n,b.t,b.f
        row=[int(np.where((abs(v[:,2]+776-z)<.01)&(v[:,0]*side>441.1))[0][0])
             for z in (-110.,0.,110.)]
        for j in range(2):
            i,k=row[j:j+2]
            sel=(f==i).any(1)&(f==k).any(1)
            assert sel.sum()==1
            tip,=[x for x in f[sel][0] if x!=i and x!=k]
            knots=(np.r_[-110.,ARC[ARC<=0]] if not j else np.r_[ARC[ARC>=0],110.])
            r=np.array(knots)
            u=((r-r[0])/(r[-1]-r[0]))[:,None]
            p,m,uv=[x[i]*(1-u)+x[k]*u for x in (v,n,t)]
            p[:,1]=v[row[1],1]+np.array([path(x) for x in r])
            p[[0,-1],2]=v[[i,k],2]
            p[-1 if j else 0]=v[k if j else i]
            ids=np.arange(len(p)-1)
            b.replace(sel,surface(np.vstack((p,v[tip])),unit(np.vstack((m,n[tip]))),
                np.vstack((uv,t[tip])),np.c_[ids,ids+1,ids*0+len(p)]),0)
        v[row[1],1]+=path(0.)
    b.end()

def gasket(a):
    # Retain the entire captured pressure pad section and hard seams.
    b=Batch(a,('Pilot_Panels',SHELL))
    ids,c,l,h=bodies(b.v,b.f)
    for side in (-1,1):
        body=(c==(126 if side<0 else 129))&(side*l[:,0]>410)&(h[:,2]-l[:,2]>2500)
        assert body.sum()==1
        z=b.v[b.f,2]
        take=body[ids]&(z.min(1)>-531)&(z.max(1)<111)
        assert take.sum()==40
        part=b.f[take]
        faces=part[b.v[part,2].min(1)<-100]
        pick=np.unique(part[abs(b.v[part,2])<.01])
        original=b.v[pick]
        # Map the forward half of the original ribbon onto each span.
        src=np.unique(faces)
        matches=np.linalg.norm((b.v[src,None,:2]-original[None,:,:2]),axis=2)<.001
        assert matches.any(1).all()
        out=[]
        for left,right in zip(np.r_[-530.,ARC],np.r_[ARC,110.]):
            p=b.v[src].copy()
            n=b.n[src].copy()
            t=b.t[src].copy()
            for flag,s in ((p[:,2]<-100,left),(p[:,2]>=-100,right)):
                p[flag,:2]=original[matches[flag].argmax(1),:2]+[0.,path(s)]
                p[flag,2]=s
                n[flag]=orient(n[flag],grade(s))
                t[flag,1]=np.interp(s,[-530,-44,44,110],[48.6667,70,111,128])
            out.append(surface(p,n,t,np.searchsorted(src,faces)))
        b.replace(take,join(*out),0)
    b.end()

def bedding(a):
    # The grooved extrusion ended at a blunt cap on the joint. Carry its
    # rolled edge and dark groove up to the identical instructor profile.
    from rail_fittings import lower_rail
    x=lower_rail(0,590)[0]
    pp=[]
    for v in x[x[:,1]==0][:,[0,2]]:
        if tuple(v) not in pp:pp.append(tuple(v))
    profile=np.array(pp)
    assert len(profile)==23
    norm=edge(profile)[0]
    front=Batch(a,('CockpitTub_Front',SHELL))
    rear=Batch(a,('CockpitTub_Rear',SHELL))
    wall=Batch(a,('Intercockpit_Bulkhead',SHELL))
    for b in (front,rear,wall):
        ids,c,l,h=bodies(b.v,b.f)
        for side in (-1,1):
            if b is wall:
                m=((c==(33 if side<0 else 30))&(l[:,0]*side>414)&(abs(h[:,2]-390)<.01))[ids]
                assert m.sum()==(33 if side<0 else 30)
                b.keep[m]=False
                continue
            m=((c==86)&(l[:,0]*side>415)&(abs(l[:,1]+236)<.01))[ids]
            assert m.sum()==86
            close=abs(b.v[:,2]-(0 if b is front else -1040))<.01
            cap=close[b.f].all(1)&m
            assert cap.sum()==21
            b.keep[cap]=False
            if b is front:
                idx=np.unique(b.f[m])
                pick=idx[close[idx]]
                b.v[pick,2]=-SPAN
    for side in (-1,1):
        pieces=[]
        # Paint and dark rubber share the same side view relief as the two
        # end extrusions. Keep material boundaries at the physical creases.
        levels=[(z,path(z)) for z in ARC]+[(110.,35.),(310.,106.),(390.,130.)]
        for ix,((s,h),(r,g)) in enumerate(zip(levels,levels[1:])):
            def rim(z,up,first,last,tone):
                pick=np.arange(first,last+1)
                if z not in (-SPAN,390.):
                    pick=np.intersect1d(pick,[0,1,2,3,4,7,8,9,11,14,16,18,19,20,21,22])
                q=profile[pick]
                p=np.c_[side*q[:,0],q[:,1]+up,np.full(len(q),z)]
                normal=orient(norm[pick]*[side,1],grade(z))
                u0,u1=(1965.,2024.) if tone==RUBBER else (1850.,2019.)
                u=u0+(u1-u0)*(pick-first)/(last-first)
                if tone==RUBBER:
                    ink=np.c_[u,np.full(len(q),tone+np.interp(z,[-44,44,110,310,390],[-27,65,2,73,-21]))]
                else:
                    s=np.interp(z,[-44,44,110,310,390],[1853,2021,1895,2021,1868])
                    arc=np.r_[0,np.maximum(.8,np.linalg.norm(np.diff(profile[first:last+1],axis=0),axis=1)).cumsum()]
                    ink=np.c_[np.full(len(q),s),tone+1.84*(arc[pick-first]-arc[-1]/2)]
                return (p,normal,ink),pick
            for start,end,tone in [(0,4,GRAY),(4,7,PAINT),(7,11,RUBBER),
                                    (11,14,GRAY),(14,19,PAINT),(19,22,GRAY)]:
                left,u=rim(s,h,start,end,tone)
                right,v=rim(r,g,start,end,tone)
                pieces.append(between(left,right,u,v))
            # Retain a solid web under the rising extrusion. Tie its heel to
            # the original underside rather than leaving an open sliver.
            for x,d in [(427.,-1),(457.,1)]:
                if not g:continue
                v=np.array([[side*x,-236+y,z] for y,z in [(0,s),(h,s),(g,r),(0,r)]])
                t=np.c_[138+v[:,1]*.42,45+v[:,2]*.39]
                f=[[0,2,3]] if not h else [[0,1,2],[0,2,3]]
                pieces.append(surface(v,np.tile([d*side,0.,0.],(4,1)),t,f))
            v=np.array([[side*x,-236,z] for z in (s,r) for x in (427,457)])
            t=np.c_[9+(abs(v[:,0])-427)*7,45+v[:,2]*.39]
            pieces.append(surface(v,np.tile([0.,-1.,0.],(4,1)),t,[[0,1,2],[2,1,3]]))
        wall.add(0,join(*pieces))
    for b in (front,rear,wall):b.end()

def backseams(a):
    # The narrow heel under each pressed liner is rolled twice into a
    # rubber contact strip. Join the two existing boundaries directly.
    # Preserve the exposed relief, perimeter, stamp, hardware and footprint.
    for name in ('CockpitTub_Front','CockpitTub_Rear','Pilot_Panels','Instructor_Panels'):
        b=Batch(a,(name,SHELL))
        ids,c,l,h=bodies(b.v,b.f)
        tub=name.startswith('CockpitTub')
        count,depth=(502,434.94) if tub else (838,426.12)
        groups=np.where((c==count)&(abs(l[:,0])>400))[0]
        assert len(groups)==(6 if tub else 2)
        for i in groups:
            x=abs(b.v[:,0])
            face=(ids==i)&(x[b.f].min(1)>depth-1.311)
            assert face.sum()==(144 if tub else 240)
            ids0=np.unique(b.f[face])
            def endplane(dx):
                r=ids0[abs(x[ids0]-dx)<.001]
                r=r[b.t[r,0].argsort()]
                return b.v[r],b.n[r],b.t[r]
            v,n,t=endplane(depth-1.31)
            w,m,u=endplane(depth)
            assert len(v)==len(w) and np.max(abs((t[:,0]-1850)/170-(u[:,0]-1962)/64))<.0001
            # Retain the narrow black bedding response with original roll
            # normals at the outer rim and a normal along the angled flank.
            direction=unit(np.mean(w-v,axis=0))
            inner=unit(m+direction*.48)
            b.replace(face,strip(v,w,n,inner,t,u*0+t+[0,12]),0)
        b.end()
