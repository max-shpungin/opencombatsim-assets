# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Recover identifiable castings from before the two 250k contractions.
The final export can contain new, differently textured parts on the same
primitive. Only invert a connected change whose entire output still exists.
"""
import json
from hashlib import sha256
import numpy as np
import casting_history,finish,layout,rail_ends_p3,rear_trim
from structure import SHELL
from sill_fit import bodies
from quadrants import Batch
from wheel_backs import separate


def maps(key,t):
    if key[1]==SHELL:
        x,y=t[...,0],t[...,1]
        keep=(x>512)&(x<768)&(y<256)
        x[keep]=521+.27*(x[keep]-521)


def restore_aft(a):
    # Only the geometry consumed by this operation is part of the source kit.
    # Extracted with rear_trim.apply from the procedural sill assembly
    # a4480de824ec255ffe5d2c0444b15794cc9c605ec1bcbcac10d9757e7e6ab854.
    source=finish.HERE/'aft_castings.npz'
    assert sha256(source.read_bytes()).hexdigest()=='201043d9cf7f1ff08f06f076cf7ae2e979a8759687f6a9c8a91b1298640d3b2b'
    with np.load(source,allow_pickle=False) as data:
        for i,name in enumerate(json.loads(str(data['keys']))):
            key=tuple(name)
            v,n,t,f=(data[str(i)+attr] for attr in 'vntf')
            b=Batch(a,key)
            assert len(b.runs)==1
            if key[0]=='EjectionSeat_Rear':
                b.replace(b.keep.copy(),(v,n,t,f),0)
            else:
                maps(key,t)
                b.add(0,(v,n,t,f))
            b.end()
    finish.refresh(a)


def valid(data):
    v,n,t=data[:,:,:3],data[:,:,3:6],data[:,:,6:]
    cross=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
    length=np.linalg.norm(cross,axis=1)
    facing=np.sum(cross[:,None]*n,axis=2)
    def area(p):
        u,v,w=p.transpose(1,0,2)
        u,v=u-w,v-w
        return u[:,0]*v[:,1]-u[:,1]*v[:,0]
    return ((length>=.0001)&(facing.min(1)>.001*length)&
            (area(t)*area(t.astype('float16').astype(float))>0))


def piece(data):
    q=np.ascontiguousarray(data.reshape(-1,8),dtype='<f4')
    _,ids,back=np.unique(q.view('V32').ravel(),return_index=True,return_inverse=True)
    v=q[ids].astype(float)
    return v[:,:3],v[:,3:6],v[:,6:],back.reshape(-1,3)


def ids(data,offset=0):
    p=np.ascontiguousarray(np.rint(data[:,:,:3]*100+offset),dtype='<i4')
    return p.reshape(-1,9).view('V36').ravel()


def widen(a,key):
    idx=a.parts[key]['indices']
    spec=a.doc['accessors'][idx]
    if spec['componentType']!=5121:return
    assert not a.pending
    data=a.array(idx).astype('<u2').tobytes()
    view=a.doc['bufferViews'][spec['bufferView']]
    spec['componentType']=5123
    spec['bufferView']=len(a.doc['bufferViews'])
    a.doc['bufferViews'].append(dict(view,byteLength=len(data),byteOffset=len(a.blob)))
    a.blob+=data+bytes(-len(data)%4)


def recover(a):
    if not casting_history.CACHE.exists():
        casting_history.record()
    h=np.load(casting_history.CACHE)
    assert str(h['approved'])==finish.APPROVED
    seq=json.loads(str(h['keys']))
    log=[]
    for i,(stage,k,labels) in reversed(list(enumerate(seq))):
        key=tuple(k)
        orig=h[str(i)+'original'].astype(float)
        post=h[str(i)+'current'].astype(float)
        runs=h[str(i)+'runs']
        maps(key,orig[:,:,6:])
        maps(key,post[:,:,6:])
        b=Batch(a,key)
        now=np.c_[b.v,b.n,b.t][b.f]
        names=[r[0] for r in b.runs]
        if not len(post) or not set(labels)<=set(names):
            if len(orig)-len(post)>250:print('Skip',k,set(labels)-set(names))
            continue
        if names!=labels:
            runs=np.array([names.index(s) for s in labels])[runs]
        data=np.concatenate([orig,post])
        idx,c,lo,hi=bodies(data[:,:,:3].reshape(-1,3),np.arange(len(data)*3).reshape(-1,3))
        left,right=idx[:len(orig)],idx[len(orig):]
        use=np.bincount(right,minlength=len(c))>0
        use[left[~valid(orig)]]=False
        if k[0]=='Pilot_Panels' and k[1] in ('F2_Finishes','F2_hardware_Paint_PBR'):
            use[idx[layout.intercom(data[:,:,:3].reshape(-1,3),k[1]).reshape(-1,3).any(1)]]=False
        ok=np.zeros(len(post),bool)
        j=np.zeros(len(post),int)
        for shift in (0,.5,.24,.74):
            x,y=ids(now,shift),ids(post,shift)
            order=np.argsort(x)
            found=order[np.searchsorted(x[order],y).clip(0,len(order)-1)]
            diff=abs(now[found]-post)
            match=(diff[:,:,:3].max((1,2))<.00025)&(diff[:,:,3:].max((1,2))<.01)
            j[match]=found[match]
            ok|=match
            if ok.all():break
        use[right[~ok]]=False
        mask=use[left]
        drop=j[use[right]]
        if not mask.any():continue
        assert len(drop)==len(np.unique(drop))
        separate(a,[key],[z for z in a.parts if z!=key])
        widen(a,key)
        b.keep[drop]=False
        for run in np.unique(runs[mask]):
            b.add(run,piece(orig[mask&(runs==run)]))
        b.end()
        finish.refresh(a)
        log.append([stage,*k,int(mask.sum()-len(drop)),len(orig)-len(post)])
    return log
