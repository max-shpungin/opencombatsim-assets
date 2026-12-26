# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
from scan49 import *
def volumes(r):
    p,f=uniquep(r[:,:,:3].astype('f'))
    # Paired oriented edges, not just even multiplicity.
    edges=np.column_stack([f.ravel(),np.roll(f,-1,axis=1).ravel()])
    pairs,count=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
    bad=np.bincount(f.ravel(),minlength=len(p))<1
    bad[pairs[count!=2].ravel()]=True
    closed=(~bad[f]).all(1)
    for i in pieces(r):
        if not closed[i].all():continue
        t=r[i,:,:3]
        v=t-t.mean((0,1))
        volume=np.einsum('ij,ij->',np.cross(v[:,0],v[:,1]),v[:,2])/6.
        yield i,volume
def angles(r):
    x=r[:,:,:3];a,b,c=x.transpose(1,0,2)
    e=np.cross(b-a,c-a)
    return (e*r[:,:,3:6].mean(1)).sum(1),np.linalg.norm(e,axis=1)
def report(ob,local):
    out={};negvol=Counter()
    for n in ob.mesh:
        if local:
            z=np.load(scratch/'formed'/(n+'.npz'));r,m=z['r'],z['m']
        else:r,m=get(ob,n)
        wrong=[(len(i),round(-v*1e9,3),np.unique(m[i]).tolist()) for i,v in volumes(r) if v<-1e-13]
        if wrong:out[n]=wrong;negvol[family(n)]+=sum(k[0] for k in wrong)
    print(negvol.most_common(38))
    dump(scratch/('hand-'+('local' if local else 'master')+'.json'),out)
if __name__=='__main__':
    for k in (True,False):report(Read(),k)
