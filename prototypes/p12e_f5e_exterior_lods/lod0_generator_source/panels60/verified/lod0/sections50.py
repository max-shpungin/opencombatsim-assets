# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Section the final exported aircraft in physical space, independently of the loft."""
from metric49 import *
from scipy.optimize import brentq

prior=task/'_renders/l0r3/review-29aeca6fa57b-06fa5f0861'
report=task/'_renders/inspection-29aeca6fa57b'
previous=prior/'runtime/f5e_exterior_lod0.glb'

class Stations:
    def __init__(self,p,axis=2):
        p=np.asarray(p,dtype=float)
        self.axis=axis
        self.axes=[i for i in range(3) if i!=axis]
        self.p=p
        self.lower=p[:,:,axis].min(1)
        self.upper=p[:,:,axis].max(1)

    def __call__(self,d):
        use=(self.upper>d)&(self.lower<=d)
        p=self.p[use]
        a=p[:,:,self.axis]
        b=np.roll(a,-1,axis=1)
        i,j=np.where((a>d)!=(b>d))
        e=p[i,j][:,self.axes]
        f=p[i,(j+1)%3][:,self.axes]
        return (e+(f-e)*((d-a[i,j])/(b[i,j]-a[i,j]))[:,None]).reshape(-1,2,2)

def cross(a,b):
    return a[...,0]*b[...,1]-a[...,1]*b[...,0]

def intersections(a,b):
    # All actual crossings between the two sets of directed cut segments.
    x,r=a[:,0,None],a[:,1,None]-a[:,0,None]
    y,s=b[None,:,0],b[None,:,1]-b[None,:,0]
    v=y-x
    det=cross(r,s)
    with np.errstate(invalid='ignore',divide='ignore'):
        t=cross(v,s)/det
        u=cross(v,r)/det
    i,j=np.where((t>=-1.e-7)&(t<1.0000001)&(u>=-1.e-7)&(u<1.0000001))
    return x[i,0]+t[i,j,None]*r[i,0]

def at(seg,value,k=0):
    v=seg[:,:,k]
    j=(v[:,0]!=v[:,1])&(v.min(1)<=value)&(v.max(1)>=value)
    r=v[j]
    z=seg[j,:,1-k]
    return z[:,0]+(z[:,1]-z[:,0])*(value-r[:,0])/(r[:,1]-r[:,0])

def cluster(ds,step=1.01):
    return [[round(float(s[0]),4),round(float(s[-1]),4),len(s)] for s in np.split(ds,np.where(np.diff(ds)>step)[0]+1) if len(s)]

def inspect(s,side,base=False):
    sign=-1 if side=='L' else 1
    def part(n,k=None):return surface(s,n,k)[0]*[sign*1000.,1000.,1000.]
    body=np.vstack([part('Airframe',[9,77]),part('Duct_'+side,[77,42])])
    body=body[body[:,:,0].max(1)>410]
    sheet=Stations(body)
    wing=part('WingBox_'+side)
    top=Stations(wing[(wing[:,:,0].min(1)<953)&(wing[:,:,1].max(1)>1249)&(np.cross(wing[:,1]-wing[:,0],wing[:,2]-wing[:,0])[:,1]*sign>0)])
    bot=Stations(wing[(wing[:,:,0].min(1)<953)&(wing[:,:,1].min(1)<1330)&(np.cross(wing[:,1]-wing[:,0],wing[:,2]-wing[:,0])[:,1]*sign<0)])
    def lip(d):
        e=sheet(d).reshape(-1,2)
        a=e[(e[:,0]>650)&(e[:,1]>1300)]
        x,y=a[a[:,1].argmin()]
        z=at(top(d),x).max()
        return [d,x,y,z,y-z]
    sample=np.array([lip(d) for d in np.r_[9400:9745,9744.99]])
    gaps=sample[sample[:,4]>0]
    crossing=brentq(lambda t:lip(t)[4],9400.,9744.99) if len(gaps) and sample[0,4]<0 else None
    ref=load(report/'C10-section.json')[side]
    if base:
        assert abs(crossing-ref['start_mm'])<.002
        assert abs(gaps[-1,4]-ref['max_at_last_sample_mm'])<.002
        assert np.max(np.abs(sample[np.r_[0:345:10,345]]-ref['sections']))<.002
    clearances=[]
    if len(gaps):
        all_faces=np.vstack([p for parts in s.values() for k,p,u in parts])*[sign*1000,1000,1000]
        local=Stations(all_faces[(all_faces[:,:,2].max(1)>9400)&(all_faces[:,:,2].min(1)<9745)&
                      (all_faces[:,:,0].max(1)>690)&(all_faces[:,:,0].min(1)<1040)&
                      (all_faces[:,:,1].min(1)<1480)&(all_faces[:,:,1].max(1)>1290)])
        for d,x,y,z,h in gaps:
            vector=np.array([1.,.075])
            mid=np.array([x,(y+z)/2])
            hits=intersections(np.array([[mid+200*vector,mid-12*vector]]),local(d))
            clearances.append(x-max(hits[:,0],default=x-13))
    clearances=np.array(clearances)
    # Include both sides of each cut and the spanwise end knots. At an
    # exact station the two coincident end walls have no section area.
    axis=np.sort(np.r_[6405.05,6406:10657,10656.45,
                np.array([7200,9055,9745,9976.26])[:,None].ravel()-.01,
                np.array([7200,9055,9745,9976.26])+.01])
    misses=[];lower=[];laps=[];coords=[];buried=[]
    def under(a,u):
        v=u.reshape(-1,2)
        return len(v)>0 and all(x<max(at(a,y,1),default=-1) for x,y in v)
    for d in axis:
        a=sheet(d)
        a=a[(a[:,:,0].max(1)>600)&(a[:,:,1].min(1)<1460)&(a[:,:,1].max(1)>1170)]
        t=top(d)
        hits=intersections(a,t)
        if not len(hits):
            if under(a,t):buried.append(d)
            else:misses.append(d)
        else:
            x,y=hits[hits[:,0].argmax()]
            laps.append([d,x-t[:,:,0].min()])
            coords.append([d,x,y])
        if d<9054.99 or d>9745.01:
            if not len(intersections(a,bot(d))) and not under(a,bot(d)):lower.append(d)
    # Over-wing wall width at the height and pitch of C07.
    outer=Stations(np.vstack([part('Airframe',[9,77]),part('Duct_'+side,[9,77,42])]))
    widths=[]
    for d in np.arange(6600.,10601.,25):
        v=outer(d).reshape(-1,2)
        widths.append(max(v[v[:,1]>1440,0].max(),max(at(outer(d),1440.,1))))
    widths=np.array(widths)
    if base:assert np.max(abs(widths-np.array(load(report/'C07-section.json')['samples'])[:,1 if sign<0 else 2]))<.002
    data=dict(top_sections=len(axis),wholly_covered_mm=buried,top_misses=cluster(np.array(misses)),lower_misses_outside_well=cluster(np.array(lower)),
              min_inboard_lap_mm=np.round(min(laps,key=lambda x:x[1]),4).tolist(),first_gap_mm=crossing,
              last_gap_mm=float(sample[-1,-1]),max_gap_mm=float(sample[:,4].max()),positive_sections=len(gaps),
              clear_through_lip=int((clearances>0).sum()),clear_to_12mm=int((clearances>12.).sum()),
              check_sections=np.round(sample[np.r_[0:345:10,345]],4).tolist(),
              width_mm=widths.round(3).tolist(),increasing_steps=int((np.diff(widths)>0).sum()))
    if base:
        assert data['clear_through_lip']==ref['clear_through_lip']
        assert data['clear_to_12mm']==ref['clear_to_12mm_inboard']
    print(side,{k:v for k,v in data.items() if k not in ('check_sections','width_mm')})
    return data

def run(path,base=False):
    data=dict(glb=digest(path),reference_run=base)
    if base:assert data['glb']==load(report/'C10-section.json')['files'][path.name]
    s=triangles(Read(path))
    for side in 'LR':data[side]=inspect(s,side,base)
    dump(scratch/('before-sections.json' if base else 'after-sections.json'),data)
    if not base:
        for side in 'LR':
            assert not data[side]['top_misses'] and not data[side]['lower_misses_outside_well'] and data[side]['positive_sections']==0
            assert data[side]['increasing_steps']>0

if __name__=='__main__':
    run(previous,True) if 'before' in sys.argv else run(runtime)
