# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Bilateral checks on the real, float32, reduced faces. Millimetres, original stations."""
from metric49 import surface,triangles
from seed58 import *
from belly58 import flat
def raw(mesh,n,k=None):
    q=surface(mesh,n,k)[0]*1000
    return q
def nearby(a,b):
    lo,hi=b.min(1),b.max(1)
    x,y=a.min(1),a.max(1)
    pick=np.flatnonzero(((hi>=x.min(0))&(lo<=y.max(0))).all(1))
    chunks=[]
    for off in range(0,len(a),50):
        hit=((hi[pick]>=x[off:off+50,None])&(lo[pick]<=y[off:off+50,None])).all(2)
        i,j=np.where(hit)
        chunks.append(np.c_[off+i,pick[j]])
    return np.vstack(chunks)
def proper(p,q,tol=.00025):
    # Strictly transverse edge through triangle interior. Reject coplanar
    # contact and endpoints on the other piece's shared mating edge.
    x=q[:,0]
    a=q[:,1]-x;b=q[:,2]-x
    n=normalize(np.cross(a,b))
    d=((p-x[:,None])*n[:,None]).sum(2)
    end=np.roll(d,-1,1)
    i,k=np.nonzero((d*end<0)&(abs(d)>tol)&(abs(end)>tol))
    if not len(i):return np.array([],dtype='i')
    t=d[i,k]/(d[i,k]-end[i,k])
    y=p[i,k]+t[:,None]*(p[i,(k+1)%3]-p[i,k])
    line=np.roll(q[i],-1,axis=1)-q[i]
    cross=np.cross(normalize(line),y[:,None]-q[i])
    check=(cross*n[i,None]).sum(2)
    return i[(check>tol).all(1)]
def overlap(a,b=None):
    same=b is None
    if same:b=a
    pairs=nearby(a,b)
    if same:pairs=pairs[pairs[:,0]<pairs[:,1]]
    p,q=a[pairs[:,0]],b[pairs[:,1]]
    return pairs[np.union1d(proper(p,q),proper(q,p))]
def study(f):
    geo=triangles(Read(f))
    res={}
    for hand in 'RL':
        h=1 if hand=='R' else -1
        s=raw(geo,'Diverter_'+hand)
        body=raw(geo,'Airframe',[77 if h==1 else 9])
        d=raw(geo,'Duct_'+hand)
        m=raw(geo,'MainWell_'+hand,[9])
        base=raw(geo,'MainWell_'+hand,[16,49,81])
        bank=body[(body[:,:,1].min(1)<1350.)&(body[:,:,2].max(1)>6150.)&(body[:,:,2].min(1)<8410.)]
        tests=dict(div=overlap(s),div_duct=overlap(s,d),body=overlap(bank),well=overlap(m),wall=overlap(m,base))
        print(hand,[(n,len(v))for n,v in tests.items()])
        res[hand]={k:v.tolist() for k,v in tests.items()}
    return res
if __name__=='__main__':
    path='runtime/f5e_exterior_lod0.glb'
    results={name:study(src/path) for name,src in [('control',archive),('trial',scratch)]}
    dump(scratch/'crossings.json',results)
    for k,v in results['trial']['R'].items():
        added=set(map(tuple,v))-set(map(tuple,results['control']['R'][k]))
        print(k,len(added),sorted(added)[:8])
