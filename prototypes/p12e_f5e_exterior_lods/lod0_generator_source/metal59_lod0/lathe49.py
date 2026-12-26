# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Recover axisymmetric sections from v10 endpoints. Rebuild negative spaces explicitly."""
from scan49 import *
import math
def lathe_fit(t,m):
    # Every ring of a turned piece has a constant number of radial stations.
    # The two equal eigenvalues determine its axis even when a pin is oblique.
    pts,f=uniquep(t[:,:,:3])
    if len(pts)<10 or len(t)<12:return
    center=pts.mean(0)
    rel=pts-center
    eig,base=np.linalg.eigh(rel.T@rel)
    if eig[2]<1.e-12:return
    i=0 if abs(eig[1]-eig[2])<abs(eig[1]-eig[0]) else 2
    e=np.delete(eig,i)
    if abs(e[0]-e[1])>e[1]*.0026:return
    axis=base[:,i]
    if axis[abs(axis).argmax()]<0:axis=-axis
    a=rel@axis
    radius=np.linalg.norm(rel-a[:,None]*axis,axis=1)
    # Quantization in aircraft space is submicron. Cluster tightly before
    # assigning ring IDs, including profiles which return to their start.
    left=np.ones(len(a),bool)
    tag=np.full(len(a),-1)
    profile=[]
    while left.any():
        j=left.argmax()
        mask=left&(np.abs(a-a[j])<4.5e-6)&(np.abs(radius-radius[j])<4.5e-6)
        if mask.sum()<5:return
        tag[mask]=len(profile)
        profile.append([a[mask].mean(),radius[mask].mean()])
        left[mask]=False
    size=np.bincount(tag)
    if len(profile)<2 or not np.all(size==size[0]):return
    rings=tag[f]
    graph=[set() for _ in profile]
    samples={}
    for lo,hi in sorted(set(zip(rings.min(1),rings.max(1)))):
        sel=(rings.min(1)==lo)&(rings.max(1)==hi)
        if lo!=hi:
            graph[lo].add(hi);graph[hi].add(lo)
            if sel.sum()!=size[0]*2:return
        elif sel.sum()!=size[0]-2:return
        k=int(np.bincount(m[sel]).argmax())
        chosen=sel&(m==k)
        uv=t[chosen,:,6:8]
        if k==16 and uv[:,:,1].max()>1801/2048:
            # Sample the predominant original finish on the shoulder.
            # Averaging across a colour break picks an unrelated patch.
            xy=uv.mean(1)*2048
            col=np.rint((xy[:,0]-82)/170).astype(int)
            row=np.rint((xy[:,1]-1852)/126).astype(int)
            codes=col+12*row
            unique,counts=np.unique(codes,return_counts=True)
            uv=uv[codes==unique[counts.argmax()]]
        samples[lo,hi]=samples[hi,lo]=(k,uv.mean((0,1)))
    counts=list(map(len,graph))
    if any(x>2 or not x for x in counts):return
    closed=1 not in counts
    if closed:
        start=min(range(len(profile)),key=lambda k:profile[k][0]+profile[k][1]*.005)
    else:start=min((k for k,x in enumerate(counts) if x==1),key=lambda k:profile[k][0])
    order=[start]
    while len(order)<len(profile):
        eligible=graph[order[-1]]-set(order)
        if not eligible:return
        k=max(eligible,key=lambda j:profile[j][1]-profile[j][0])
        order.append(k)
    profile=np.array(profile)[order]
    a,b=order[0],order[-1]
    if closed:
        v,w=profile,np.roll(profile,-1,axis=0)
        if ((v[:,1]+w[:,1])*(w[:,0]-v[:,0])).sum()<0:
            profile=profile[np.r_[0,len(profile)-1:0:-1]]
            order=order[:1]+order[:0:-1]
    run=[samples[a,b] for a,b in zip(order,order[1:]+order[:1] if closed else order[1:])]
    caps=(samples.get((a,a)),samples.get((b,b)))
    axis_u=normalize(rel[0]-axis*(axis@rel[0]))
    z=Turn(center,axis,axis_u,profile,run,caps,closed,int(size[0]))
    if not closed:
        # An open collar can return on the back face. Match its winding
        # without changing ring numbering, which controls material selection.
        lo,hi=sorted(order[:2])
        j=((rings.min(1)==lo)&(rings.max(1)==hi)).argmax()
        p,q,r=pts[f[j]]
        arm=(p+q+r)/3-center
        ray=normalize(arm-axis*(axis@arm))
        dz,dr=profile[1]-profile[0]
        z.flip=np.cross(q-p,r-p)@(dz*ray-dr*axis)<0
    return z
class Turn:
    def __init__(self,center,axis,u,p,run,caps,closed,count):
        self.c,self.a,self.u=center,axis,u
        self.flip=False
        self.v=np.cross(axis,u)
        self.p,self.run,self.caps,self.closed,self.count=p,run,caps,closed,count
        self.rmin=float(p[:,1].min())
        self.rmax=float(p[:,1].max())
        self.length=float(np.ptp(p[:,0]))
    def info(self):
        return f"{'loop' if self.closed else 'open'} n{self.count} L{1000*self.length:.2f} R{1000*self.rmin:.2f}-{1000*self.rmax:.2f} ({len(self.p)})"
    def sleeve(self,count=7,shield=.998,marked=True):
        # Circumscribe the bore. A sparse *inscribed* polygon cuts across
        # its captive pin even when the nominal radius passes a point test.
        a,b=self.p[:,0].min(),self.p[:,0].max()
        edge=min(self.length*.2,(self.rmax-self.rmin)*.15)
        outside=self.rmax*shield
        inside=self.rmin/math.cos(math.pi/count)
        while inside>=outside-.00022:
            count+=1
            inside=self.rmin/math.cos(math.pi/count)
            if count>=64:break
        assert inside<outside,(inside,outside)
        profile=np.array([[a,inside],[a,outside],[b,outside],[b,inside]])
        areas=[]
        nextrow=np.roll(self.p,-1,axis=0)
        for t in (0,1,2,3):
            criterion=[-(self.p[:,0]+nextrow[:,0]),self.p[:,1]+nextrow[:,1],
                       self.p[:,0]+nextrow[:,0],-self.p[:,1]-nextrow[:,1]][t]
            areas.append(self.run[int(criterion.argmax())])
        return self.surface(profile,count,areas,True,None,bead=.125 if marked else .0)
    def sample(self,count,indices=None,bead=.0,cap=True,half=()):
        if indices is None:indices=list(range(len(self.p)))
        indices=[k%len(self.p) for k in indices]
        profile=self.p[indices]
        bands=[self.run[i] for i in (indices if self.closed else indices[:-1])]
        return self.surface(profile,count,bands,self.closed,self.caps if cap else None,bead,{i for i,j in enumerate(indices) if j in half})
    def surface(self,profile,count,bands,closed,caps=None,bead=.0,half=()):
        # The section supplies actual facet normals round the cylinder and
        # independent normals on each machined shoulder.
        theta=np.arange(count)*(math.tau/count)
        ray=self.u*np.cos(theta)[:,None]+self.v*np.sin(theta)[:,None]
        rows=self.c+profile[:,0,None,None]*self.a+profile[:,1,None,None]*ray
        last=np.arange(count);step=(last+1)%count
        for h in half:
            assert count%2==0
            rows[h,1::2]=rows[h,::2]
            # The collapsed span follows its even neighbor on both courses.
            # Front rim and lens seats retain all of their angular samples.
        faces=[];mats=[]
        def add(ixiy,ns,mat):
            k,uv=mat
            r=np.zeros((len(ixiy),3,12))
            r[:,:,:3]=ixiy;r[:,:,3:6]=ns
            r[:,:,6:8]=uv+np.array([[0,0],[.27,0],[0,.27]])/2048
            faces.append(r)
            mats.extend([k]*len(ixiy))
        center=.5*(profile[:,0].min()+profile[:,0].max())
        for j,finish in enumerate(bands):
            h=(j+1)%len(profile)
            w,s=profile[h]-profile[j]
            normal=normalize(w*ray-s*self.a)
            u=normalize(normal+bead*np.sign(profile[j,0]-center)*self.a) if abs(w)>abs(s) else normal
            v=normalize(normal+bead*np.sign(profile[h,0]-center)*self.a) if abs(w)>abs(s) else normal
            if j in half:
                u=u.copy();u[1::2]=u[::2]
            if h in half:
                v=v.copy();v[1::2]=v[::2]
            a,b=rows[j],rows[h]
            add(np.stack([a,a[step],b],1),np.stack([u,u[step],v],1),finish)
            add(np.stack([b,a[step],b[step]],1),np.stack([v,u[step],v[step]],1),finish)
        if not closed and caps:
            for j,cap in enumerate(caps):
                if cap:
                    xyz=rows[-j,::(1 if j else -1)]
                    if half and not j:xyz=rows[0,np.r_[0,count-1:0:-1]]
                    t=xyz[np.stack([np.zeros(count-2,int),last[1:-1],last[2:]],1)]
                    add(t,self.a*(1 if j else -1),cap)
        t=np.concatenate(faces)
        if self.flip and not closed:
            t=t[:,::-1].copy()
            t[:,:,3:6]*=-1
        mats=np.array(mats,np.int32)
        if half:
            keep=np.min(np.linalg.norm(t[:,:,:3]-t[:,[1,2,0],:3],axis=2),axis=1)>1.e-8
            return t[keep],mats[keep]
        return t,mats
def catalogue(names):
    ob=Read()
    known={}
    for n in names:
        r,m=get(ob,n)
        labels=[]
        for j,i in enumerate(pieces(r)):
            if len(i)<50:continue
            z=lathe_fit(r[i],m[i])
            if z:labels.append(str(j)+'/'+str(len(i))+': '+z.info())
        known[n]=labels
        print(n,' '.join(labels[:14]))
    return known
if __name__=='__main__':catalogue(sys.argv[1:])

def turn_part(key,t,m,goal,rank):
    # The captured mechanism matters even behind an access door. Give
    # through-bushings a true hole, with polygonal apothem >= design bore.
    if key=='Fittings_Hook' and len(t)==20 and np.ptp(t[:,:,2])>.15:return t,m
    if len(t)<24:return
    # Retain the pin shoulders and leave geometric space for the
    # captive hinge, flexible hose or telescoping polished rod.
    if key.startswith(('Purge_','PurgeBox_')):
        if len(t)==240:return lathe_fit(t,m).sleeve(5)
        if len(t)==76 and 17 in m:return lathe_fit(t,m).sample(6)
    if key.startswith('Flex_') and len(t)==192:return lathe_fit(t,m).sleeve(5)
    if key.startswith('ScissorFoot') and len(t)==188:return lathe_fit(t,m).sample(6)
    if key=='TrunnionDoor':
        z=lathe_fit(t,m)
        if z and len(t)==220:return z.sample(6,[0,2,3,4,5,7])
        if z and len(t)==216:return z.sleeve(6)
    if key in ('LandingGear_Main','NoseSlider','Stroke_Main','Stroke_Nose','LandingGear_Nose'):
        z=lathe_fit(t,m)
        if z and len(t)==440:
            z.p[[0,9],1]/=math.cos(math.pi/12)
            return z.sample(12,[0,1,3,4,5,6,7,9])
        if z and len(t)==572:
            return z.sample(12,[0,1,2,3,4,5,6,7,8,9,10,11])
        if z and len(t)==252 and z.length<.10:return z.sample(6,[0,2,3,4,5,7])
        if z and len(t)==220:return z.sample(6,[0,2,3,4,5,7])
    if key in ('NoseStage','NoseRam') and len(t)==240:
        z=lathe_fit(t,m);count=14
        z.p[5:,1]/=math.cos(math.pi/count)
        return z.sample(count,[0,1,3,5,6])
    if key=='Fittings_Hook' and len(t) in (384,140) and t[:,:,0].min()>.14:
        # Match the outer sleeve to the shallow domed end at the
        # exposed starboard end of the latch shaft.
        z=lathe_fit(t,m)
        assert z and z.closed==(len(t)==384)
        return z.sleeve(13) if z.closed else z.sample(13)
    if key=='Fittings_Hook' and len(t)==1008:
        # Three abutting collars around one through bore. Drop the
        # hidden coincident end caps between shoulders.
        center=uniquep(t[:,:,:3])[0].mean(0);center[0]=0
        num=10
        bore=.0107/math.cos(math.pi/num)
        p=np.array([[.060,bore],[.060,.022],[.066,.022],[.066,.020],[.099,.020],
                    [.099,.021],[.106,.021],[.106,bore]])
        bands=[(k,t[m==k,:,6:8].mean((0,1))) for k in [26,16,26,16,26,16,26,16]]
        z=Turn(center,np.array([1.,0,0]),np.array([0.,1,0]),p,bands,None,True,28)
        return z.sample(num,bead=.1)
    if key=='Hook_arm' and len(t)==380:return lathe_fit(t,m).sample(8,[0,2,3,4,5,6,7])
    if key=='Hook_latch' and len(t)==332:return lathe_fit(t,m).sample(9,[0,1,2,3,5])
    if key=='Canopy' and len(t)==156:
        z=lathe_fit(t,m)
        if z:
            return z.sample(8,[0,-1],.18)
    if key=='Hood_Link' and len(t)==108:return lathe_fit(t,m).sample(7)
    if key=='Light_Bay' and len(t)==56:
        z=lathe_fit(t,m)
        if z and z.rmax>.0026:
            # Low-profile hex head with exposed end intact. The bolt
            # tail is seated in the flange, facing away from the opening.
            return z.surface(z.p[[0,-1]],6,[z.run[0]],False,[z.caps[0],None],.12)
    if key=='Canopy' and len(t)==56:
        z=lathe_fit(t,m)
        if z and z.rmax>.0026:return z.sample(7,[0,-1],.12)
    if key=='VerticalFin':
        z=lathe_fit(t,m)
        if z and len(t)==136:return z.sample(14)
        if z and len(t)==316:return z.sample(16)
    if key=='Fittings_StarterDoor' and len(t)==1632:
        z=lathe_fit(t,m)
        return z.sample(23,[0,1,2,3,6,8,9,10,11,13,15,16,17],.15)
    if key=='Fittings_StarterDoor' and len(t)==576:
        z=lathe_fit(t,m)
        return z.sleeve(18)
    if key in ('J85_Feather','J85','PetalJack','PetalRod'):return
    if key in ('Light_Landing','Light_Form','Light_Wing'):
        if key=='Light_Landing' and len(t)==140:
            z=lathe_fit(t,m)
            if z and z.length>.07:return z.sample(10)
        return
    if key in ('Fittings','Bearings','LeadingEdgeFlap','TrailingEdgeFlap','Aileron','Light_Bay',
        'Hood_Link','Deck_Link','Starter_leaf','Chute_Lid','Chute_Bay','BrakeJack','BrakeRod',
        'SpeedBrake','Fittings_StarterDoor','MainBearing','NoseBearing','CuffBearing','InboardBearing',
        'Fittings_Hook','MainDoor_Inboard','MainDoor_Strut','NoseDoor_Forward','NoseDoor_Aft',
        'ScissorFoot_Main','ScissorFoot_Nose','ScissorTop_Main','ScissorTop_Nose','LowerSideBrace',
        'UpperSideBrace','SideBraceMount','LandingGear_Main','LandingGear_Nose','Stroke_Main','Stroke_Nose'):
        if len(t)<152 or len(t)>430:return
        z=lathe_fit(t,m)
        if z and z.closed and 4<=len(z.p)<=8 and z.rmax<.06:
            return z.sleeve(6 if z.rmax<.0125 else (7 if z.rmax<.024 else 9))
        if z and key in ('NoseDoor_Forward','NoseDoor_Aft','MainDoor_Inboard','MainDoor_Strut') and len(t)==220:
            return z.sample(6,[0,2,3,4,5,7])
        if z and key=='Chute_Bay' and len(t)==212:return z.sample(6)
    if key=='WingBearing' and len(t)>=150:
        z=lathe_fit(t,m)
        if z and len(z.p)==4:return z.sample(7)
        if z and len(z.p)==6:return z.sample(7,[0,1,2,5] if z.p[0,1]<z.p[-1,1] else [0,3,4,5])
    if key=='Stabilator' and len(t)==316:return lathe_fit(t,m).sample(10)
    if key in ('BrakeBearing','JackBearing','SpeedBrake') and len(t) in (252,316):
        z=lathe_fit(t,m)
        if z and len(z.p)==8:return z.sample(7,[0,2,3,4,5,7])
    if key=='Chute_Latch' and len(t)==188:return lathe_fit(t,m).sample(7)
    if key=='GunGasDeflector' and len(t)==176:return lathe_fit(t,m).sample(7)










