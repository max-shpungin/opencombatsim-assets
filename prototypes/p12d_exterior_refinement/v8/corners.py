# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Preserve the UV at each position within a triangle across UE vertex reordering."""
from hashlib import sha256
from collections import Counter
import sys,struct
import numpy as np
from inventory import array
from reader import unpack
from records import *


def sections(raw):
    pos=0
    while pos<len(raw):
        n,i,nv,ni=struct.unpack_from('<4I',raw,pos)
        pos+=16
        name=raw[pos:pos+n].decode('utf8')
        pos+=n
        vals=np.frombuffer(raw,'<f4',nv*5,pos).reshape(-1,5)
        pos+=20*nv
        ids=np.frombuffer(raw,'<u4',ni,pos)
        pos+=4*ni
        assert ni%3==0 and ids.max()<nv and np.isfinite(vals).all()
        yield name,i,vals,ids
    assert pos==len(raw)


def signature(values,ids):
    # Compare UE centimetres in IEEE single precision. Keep copies of
    # coincident vertices per triangle, even when UVs or positions repeat.
    samples=np.ascontiguousarray(values[ids],dtype='<f4')
    samples[samples==0]=0
    packed=samples.view('V20').reshape(-1,3)
    packed.sort(axis=1)
    triangles=packed.view('V60').ravel()
    triangles.sort()
    return sha256(triangles.tobytes()).hexdigest()


def check(path,src):
    d,b=unpack(src)
    byname={n['name']:d['meshes'][n['mesh']]['primitives'] for n in d['nodes'] if 'mesh' in n}
    wanted={(k,i) for k,group in byname.items() if not k.startswith('Carcass_') for i in range(len(group))}
    total=Counter()
    raw=path.read_bytes()
    out={}
    bad=[]
    for key,i,v,idx in sections(raw):
        wanted.remove((key,i))
        p=byname[key][i]
        a=p['attributes']
        position=array(d,b,a['POSITION'])[:,[0,2,1]]*100
        uv=array(d,b,a['TEXCOORD_0'])
        q=np.column_stack((position,uv))
        ids=array(d,b,p['indices']).ravel()
        assert len(ids)==len(idx)
        before=signature(q,ids)
        after=signature(v,idx)
        n=len(ids)//3
        mat=d['materials'][p['material']]['name']
        if before!=after:bad.append([key,i,mat,n])
        total.update(triangles=n,sections=1,corners=len(ids))
        out.setdefault(key,[]).append([i,mat,n,before,after])
    assert not wanted
    return dict(source=digest(src),buffer=digest(path),summary=dict(total,meshes=len(out)),
                comparison='Per-section sorted triangles, sorted XYZcm UV0 float32 corner tuples. Signed zero normalized.',
                omitted=['Carcass_Main_L','Carcass_Main_R','Carcass_Nose'],unmatched=bad,sections=out)


def verify(jobs):
    src=OUT/'F5E.glb'
    report=None
    for k in jobs:
        p=folder(k)
        run=load(p/'run.json')
        assert run['sha256']==digest(src)
        r=check(p/'uv_corners.bin',src)
        print(k,r['summary'],len(r['unmatched']),r['unmatched'][:10])
        if report is None:
            report=r
            r['jobs']={}
        else:assert report['sections']==r['sections']
        report['jobs'][k]=dict(case=run['case'],buffer=r['buffer'])
    assert not report['unmatched']
    dump(OWNER/'Technical'/'corners.json',report)


if __name__=='__main__':
    verify(sys.argv[1:])
