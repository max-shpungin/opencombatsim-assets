# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Audit exact pre/post decimation deltas. The source is the original procedural
Pass 3 path from the locked Pass 2 model. Cache only changed triangle corners.
"""
from pathlib import Path
import json
import numpy as np
import finish,rebalance
from hashlib import sha256

CACHE=finish.OUT/'casting_history.npz'


def view(a):
    pieces={}
    for k in a.parts:
        if not isinstance(k,tuple) or k[1] not in rebalance.PAINT:continue
        v,n,t,f=a.unpack(k)
        data=np.ascontiguousarray(np.c_[v,n,t][f],dtype='<f4')
        runs=a.parts[k]['extras']['source_runs']
        indices=np.repeat(np.arange(len(runs)),[r[1] for r in runs])
        assert len(indices)==len(data)
        pieces[k]=(data,indices,[r[0] for r in runs])
    return pieces


def ids(q):
    return np.ascontiguousarray(q,dtype='<f4').reshape(-1,24).view('V96').ravel()


class Done(Exception):pass


def record():
    seq=[]
    data={}
    old={}
    def snapshot(a,stage):
        if stage=='before':
            old.clear()
            old.update(view(a))
            return
        now=view(a)
        net=0
        for k,(orig,src,labels) in old.items():
            post,dst,names=now[k]
            if len(orig)<=len(post):continue
            assert labels==names
            idx=str(len(seq))
            x,y=ids(orig),ids(post)
            added=~np.isin(x,y)
            gone=~np.isin(y,x)
            if added.sum()-gone.sum()!=len(orig)-len(post):
                print('Duplicate origin',k,flush=True)
                continue
            data[idx+'original']=orig[added]
            data[idx+'current']=post[gone]
            data[idx+'runs']=src[added]
            net+=len(orig)-len(post)
            seq.append([stage,k,labels])
        print('Budget audit',stage,len(seq),net,flush=True)
        if stage=='fit':
            data['keys']=np.array(json.dumps(seq))
            data['approved']=np.array(finish.APPROVED)
            np.savez_compressed(CACHE,**data)
            print('History',CACHE.stat().st_size,sha256(CACHE.read_bytes()).hexdigest(),flush=True)
            raise Done
    try:
        finish.build(False,history=snapshot)
    except Done:
        return
    raise RuntimeError('No recorded budget stages')


if __name__=='__main__':
    record()
