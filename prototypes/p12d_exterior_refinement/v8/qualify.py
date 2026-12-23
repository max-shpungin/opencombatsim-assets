# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Verify a strictly bounded lens-only revision before fresh validation."""
from pathlib import Path
from shutil import copy2
import sys
import numpy as np
from reader import OUT,digest,unpack
from inventory import array
from records import dump,place,load
from custody import GLBS
from differences import delta

OLD=OUT/'review-3e27a0c2e7'
CHANGE=OUT/'formation'


def confirm(src,dest):
    diff=delta(src,dest)
    assert not diff['removed'] and not diff['added']
    assert diff['changed']==['geometry/Light_Form_L','geometry/Light_Form_R'],diff
    d,b=unpack(src)
    e,c=unpack(dest)
    assert all(d[k]==e[k] for k in ('asset','scene','scenes','nodes','materials','textures','samplers'))
    def view(doc,raw,p):
        ix=array(doc,raw,p['indices']).reshape(-1,3)
        return {k:array(doc,raw,i)[ix] for k,i in p['attributes'].items()}
    for sign,side,col in [(-1,'L','Lens_Red'),(1,'R','Lens_Green')]:
        n=next(j for j in d['nodes'] if j['name']=='Light_Form_'+side)
        def first(doc):
            return {doc['materials'][p['material']]['name']:p for p in doc['meshes'][n['mesh']]['primitives']}
        left=first(d)
        right=first(e)
        assert left.keys()|{col}==right.keys()
        for k,p in left.items():
            original=view(d,b,p)
            now=view(e,c,right[k])
            if k=='Lens_Form':
                rail=view(e,c,right[col])
                assert np.all(sign*rail['POSITION'][:,:,0]>3.9)
                assert np.all(abs(now['POSITION'][:,:,0])<.20)
                assert len(rail['POSITION'])==len(now['POSITION'])==168
                now={f:np.concatenate((a,rail[f])) for f,a in now.items()}
            assert now.keys()==original.keys()
            for field,a in now.items():assert np.array_equal(a,original[field]),(field,src,k)
    return diff


def certify():
    checks={name:confirm(OLD/name,CHANGE/name) for name in GLBS}
    dump(CHANGE/'delta.json',checks)
    assert digest(CHANGE/'F5E.glb')==digest(CHANGE/'reproduce/F5E.glb')
    for f in (CHANGE/'F5E.glb',CHANGE/'reproduce/F5E.glb'):
        assert load(f.parent/'ink.json')['sha256']==digest(f)
    assert (CHANGE/'response.json').exists()
    return checks


if __name__=='__main__':
    result=certify()
    print('Checked all vertices on both formation fittings and all stationary and moving data')
    if '--publish' in sys.argv:
        for name in GLBS:
            assert digest(OUT/name) in (result[name]['start'],result[name]['end'])
        for p in [*CHANGE.glob('*.glb'),*CHANGE.glob('*.json'),*CHANGE.glob('reproduce/*.glb'),
                  *CHANGE.glob('reproduce/*.json')]:
            target=OUT/p.relative_to(CHANGE)
            if target.exists():
                if digest(target)==digest(p):continue
                place(target,OUT/'preserved-3e27a0c2e7'/'staging'/p.relative_to(CHANGE))
            copy2(p,target)
            assert digest(target)==digest(p)
        print('Current inspection source',digest(OUT/'F5E.glb'))
