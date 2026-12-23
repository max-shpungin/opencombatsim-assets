# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Split the two fixed formation-lamp locations at the material boundary.

T.O. 1F-5E-1 Fig 1-65. Dorsal pair white (6), port aft rail red and
starboard aft rail green (7). The wing auxiliary group (8) has its own switch.
The correction consumes the existing freeze, without regenerating hardware.
"""
import json
from copy import deepcopy
import numpy as np
from reader import OUT,digest,save,unpack
from inventory import array


def split(doc,payload):
    raw=bytearray(payload)
    materials={m['name']:i for i,m in enumerate(doc['materials'])}
    views=doc['bufferViews']
    stream=doc['accessors']
    def divide(i,first,indices=False,root=None):
        acc=stream[i]
        assert acc.get('byteOffset',0)==0 and 'sparse' not in acc
        view=views[acc['bufferView']]
        data=array(doc,raw,i)
        assert view['byteLength']==data.nbytes and data[:first].nbytes%4==0
        assert 0<first<len(data)
        other=deepcopy(acc)
        other['bufferView']=len(views)
        other['count']-=first
        acc['count']=first
        start=view['byteOffset']
        cut=data[:first].nbytes
        views.append(dict(view,byteOffset=start+cut,byteLength=view['byteLength']-cut))
        view['byteLength']=cut
        if indices:
            assert data[:first].max()<root==data[first:].min()
            data[first:]-=root
        if 'min' in acc:
            for target,values in ((acc,data[:first]),(other,data[first:])):
                target['min']=values.min(axis=0).tolist()
                target['max']=values.max(axis=0).tolist()
        stream.append(other)
        return len(stream)-1
    for side,tint in [('L','Lens_Red'),('R','Lens_Green')]:
        n=next(j for j in doc['nodes'] if j['name']=='Light_Form_'+side)
        prim=doc['meshes'][n['mesh']]['primitives']
        assert len(prim)==3
        p,=[q for q in prim if q['material']==materials['Lens_Form']]
        positions=array(doc,raw,p['attributes']['POSITION'])
        ix=array(doc,raw,p['indices']).reshape((-1,3))
        rail=np.flatnonzero(abs(positions[:,0])>3.9)
        first=int(rail.min())
        assert np.all(abs(positions[:first,0])<.20)
        assert np.array_equal(rail,np.arange(first,len(positions)))
        assert np.all(positions[first:,0]*(-1 if side=='L' else 1)>3.9)
        assert np.all(positions[first:,2]>3.15)
        assert ix.shape==(336,3)
        before={k:array(doc,raw,i)[ix] for k,i in p['attributes'].items()}
        second={k:divide(i,first) for k,i in p['attributes'].items()}
        rail_prim=dict(attributes=second,indices=divide(p['indices'],504,True,first),material=materials[tint])
        prim.append(rail_prim)
        for k,a in before.items():
            after=np.vstack([array(doc,raw,q['attributes'][k])[array(doc,raw,q['indices']).reshape((-1,3))]
                              for q in (p,rail_prim)])
            assert np.array_equal(a,after),(side,k)
    assert len(raw)==len(payload)
    return raw


def study(base,target):
    """Repeat the finish on each independent source, preserving the prior inspection."""
    src=base/'F5E.glb'
    assert digest(src)=='3e27a0c2e72d327563a6362c4bfbf822698e9d136a893da8bff3ce2915946378'
    data,buf=unpack(src)
    output=split(data,buf)
    target.mkdir(exist_ok=True,parents=True)
    end=target/src.name
    save(data,output,end)
    ink=json.loads((base/'ink.json').read_bytes())
    assert ink['sha256']==digest(src)
    # Source UVs, normals and pigments are byte-identical. Reissue the
    # coverage report only after validating all retained corner attributes.
    ink['sha256']=digest(end)
    (target/'ink.json').write_text(json.dumps(ink,indent=2))
    return digest(end)


if __name__=='__main__':
    dest=OUT/'formation'
    left=study(OUT/'review-3e27a0c2e7',dest)
    right=study(OUT/'preserved-3e27a0c2e7/reproduce',dest/'reproduce')
    assert left==right
    print('Repeatable finish',left)
