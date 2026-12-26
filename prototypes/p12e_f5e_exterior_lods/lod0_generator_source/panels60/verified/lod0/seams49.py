# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""A pressed, closed shallow joint on either gun deck. Leave the door, seat and hinge alone."""
from data49 import *
import subprocess
from scipy.spatial import cKDTree
plate=np.array([[952,398],[952,184],[1344,184],[1344,347]],float)
mm=np.array([1.816,1.06])
def locate(faces,q):
    a=faces[:,:,6:8]*4096
    p=a[:,0]; v=np.linalg.inv((a[:,1:]-p[:,None]).transpose(0,2,1))
    idx=[];weights=[]
    for k in range(0,len(q),80):
        h=(q[k:k+80,None,:]-p)
        z=np.einsum('nij,bnj->bni',v,h)
        w=np.dstack((1-z.sum(2),z))
        fit=w.min(2)
        best=fit.argmax(1)
        pick=w[np.arange(len(best)),best]
        assert pick.min()>=-3.e-2,(q[k+np.argmin(pick.min(1))],pick.min())
        idx.extend(best)
        weights.extend(pick)
    return np.array(idx),np.array(weights)
def band(source,side):
    contour=plate*mm
    u=source[:,:,6:8]*4096
    z=source[:,:,2]+7.3405
    norm=source[:,:,3:6].mean(1)
    mask=(u.min(1)<[1400,430]).all(1)&(u.max(1)>[910,125]).all(1)&(norm[:,1]>.28)&(norm[:,0]*side>.1)&(z.min(1)<3.32)
    ids=np.where(mask)[0]
    mats=source[ids]
    mdl=mats[:,:,6:8]*4096
    near=np.zeros(len(mats),bool)
    for c,r in zip(contour,np.roll(contour,-1,axis=0)):
        near|=((mdl.min(1)*mm<=np.maximum(c,r)+6).all(1)&(mdl.max(1)*mm>=np.minimum(c,r)-6).all(1))
    ids=ids[near];mats=mats[near];mdl=mdl[near]
    edge=np.roll(contour,-1,axis=0)-contour
    t=normalize(edge)
    b=t[:,::-1]*[-1,1]
    joint=normalize(np.roll(b,1,axis=0)+b)
    joint/=np.sum(joint*b,axis=1,keepdims=True)
    rail=[]; width=[]
    for i,(a,d) in enumerate(zip(contour,edge)):
        n=max(1,round(np.linalg.norm(d)/(16 if i in (0,2) else 36)))
        for j in range(n):
            rail.append(a+d*j/n)
            width.append(joint[i] if not j else b[i])
    touched=np.zeros(len(mats),bool)
    for a,d,normal in zip(contour,edge,b):
        along=(mdl*mm-a)@(d/np.linalg.norm(d))
        across=(mdl*mm-a)@normal
        # Overlap against all five separating axes of triangle vs rectangle
        hit=(along.max(1)>-2.8)&(along.min(1)<np.linalg.norm(d)+2.8)&(across.max(1)>-2.8)&(across.min(1)<2.8)
        for k in range(3):
            v=np.column_stack([across[:,k]-across[:,k-1],along[:,k-1]-along[:,k]])
            center=(np.linalg.norm(d)/2-along[:,k])*v[:,0]-across[:,k]*v[:,1]
            extent=np.abs(v[:,0])*(np.linalg.norm(d)/2+2.8)+np.abs(v[:,1])*2.8
            third=(along[:,k-2]-along[:,k])*v[:,0]+(across[:,k-2]-across[:,k])*v[:,1]
            hit&=(center*np.sign(third)>=-extent-1.e-7)
        touched|=hit
    block=mats[touched].reshape(-1,12)
    _,ind,ix=np.unique(block[:,:3],axis=0,return_index=True,return_inverse=True)
    ix=ix.reshape(-1,3);x0=block[ind]
    # Only the untouched rim remains fixed. Weld the new band exactly there.
    e=np.concatenate([ix[:,[k,(k+1)%3]] for k in range(3)])
    links,counts=np.unique(np.sort(e,1),axis=0,return_counts=True)
    rim=links[counts==1]
    rem,i=np.unique(rim,return_inverse=True)
    rim=i.reshape(-1,2)
    x=x0[rem]
    uv=x[:,6:8]*4096*mm
    assert len(np.unique(uv,axis=0))==len(uv)
    n=len(rail)
    offsets=[-1.47,-.29,.29,1.47]
    samples=np.vstack([np.asarray(rail)+s*np.array(width) for s in offsets])
    idx,w=locate(mats,samples/mm)
    add=np.einsum('ij,ijk->ik',w,mats[idx])
    add[:,3:6]=normalize(add[:,3:6])
    add[n:3*n,:3]-=add[n:3*n,3:6]*.00057
    add[:,8:11]=normalize(add[:,8:11])
    add[:,11]=np.sign(add[:,11])
    chain=np.arange(len(samples)).reshape(-1,n)+len(x)
    rails=np.column_stack([chain.ravel(),np.roll(chain,-1,axis=1).ravel()])
    # Corresponding mitres join in section on each corner.
    spine=np.column_stack((chain[:-1].ravel(),chain[1:].ravel()))
    points=np.vstack([uv,samples])
    request=[points.tolist(),np.vstack([rim,rails,spine]).tolist()]
    def solve(f):
        f=np.array(f)
        q=points[f].mean(1)
        start,end=points[rim[:,0]],points[rim[:,1]]
        a,b=q[:,0,None],q[:,1,None]
        crosses=((start[:,1]>b)!=(end[:,1]>b))&(a<start[:,0]+(b-start[:,1])*(end[:,0]-start[:,0])/(end[:,1]-start[:,1]+1.e-23))
        f=f[crosses.sum(1)%2==1]
        ids2=(f-len(x))//n
        if side==-1:f=f[:,::-1]
        result=np.vstack((x,add))[f]
        # Shoulder normals turn into the slot. A dark land is an actual
        # recessed floor, lit by the same material as the rest of the skin.
        inside=ids2.min(1)>=0
        floor=inside&(ids2.min(1)==1)&(ids2.max(1)==2)
        flank=inside&~floor&(ids2.min(1)!=ids2.max(1))
        assert sum(floor)==2*n and sum(flank)==4*n,(sum(floor),sum(flank),n)
        xyz=result[flank,:,:3]; nn=normalize(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]))
        smooth=result[flank,:,3:6]
        avg=normalize(smooth.mean(1))
        assert np.min((nn*avg).sum(1))>.5
        result[flank,:,3:6]=normalize(smooth+(nn-avg)[:,None]*.94)
        result[floor,:,6:8]=np.array([[16,16],[24,16],[24,24]])/4096
        
        newe=np.concatenate([f[:,[k,(k+1)%3]] for k in range(3)])
        z0,k=np.unique(np.sort(newe,1),axis=0,return_counts=True)
        assert set(map(tuple,z0[k==1]))==set(map(tuple,rim)) and k.max()==2
        print('joint',side,sum(touched),'to',len(f),'floor',sum(floor))
        return np.concatenate([np.delete(source,ids[touched],axis=0),result])
    return request,solve
def form(pair):
    cases=[band(src,s) for s,src in zip((-1,1),pair)]
    path=scratch/'pressed.json'
    dump(path,[r for r,k in cases])
    subprocess.run(['blender','-b','--factory-startup','--python-exit-code','1','-P',str(here/'triangulate49.py'),'--',str(path)],check=True,stdout=sys.stdout,stderr=sys.stderr)
    return [fn(f) for (_,fn),f in zip(cases,load(path.with_suffix('.solved')))]
if __name__=='__main__':
    ob=Read()
    form([asrows(ob,p) for p in ob.mesh['Airframe']['primitives'][:2]])







