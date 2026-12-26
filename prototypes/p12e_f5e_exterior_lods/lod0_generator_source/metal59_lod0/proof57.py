# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Separate acceptance measurements for Max's requested auxiliary relocation.
The historical master-pivot and predecessor equality tests run unchanged.
"""
from verify49 import *
from copy import deepcopy
from slotcheck51 import ranges
from retain52 import cross,shaped
from scipy.spatial.transform import Rotation
prior57=task/'_renders/l0r6c/review-0666caf60838-5c961d136c'
earlier57=task/'_renders/l0r6c/fair/lod0/temp'
def origin57():
    orig=prior57/'runtime'/runtime.name
    assert digest(orig)==digest(earlier57/'runtime'/runtime.name)=='0666caf60838439dc2d6ad47012f86d8a1bfb9d589ffaff7a0095542be829083'
    assert digest(prior57/review.name)=='5c961d136c7302d14c06472f1e6b2d5fee9db6384274ba9f57aafcf287dd96d3'
    return orig

def bank():
    return {f'Aux_{hand}_{index}':sign*.048828125 for hand,sign in [('L',-1),('R',1)] for index in range(8)}

def tracking(o,m,ref):
    # Inspect the complete scene graph, including all socket/metadata nodes.
    src=Read()
    assert len(src.nodes)==382
    assert len(o.d['nodes'])==len(o.nodes)==384
    assert set(src.nodes)|{'Shell_fixed','Batch_joint'}==set(o.nodes)
    assert list(o.nodes)==list(ref.nodes) and o.parents==ref.parents
    assert set(k for k in o.d if o.d[k]!=ref.d[k])=={'nodes','meshes','accessors','bufferViews','buffers'}
    steps=bank()
    g=globals_at(o)
    transforms={}
    for n,base in ref.nodes.items():
        expected=deepcopy(base)
        if n in steps:
            assert ref.parents[n]=='TigerII' and not base.get('children')
            expected['translation'][0]+=steps[n]
            transforms[n]=dict(from_m=base['translation'],to_m=expected['translation'],
                dx_mm=1000*steps[n],motion=json.loads(base['extras']['ocs_motion']))
        assert o.nodes[n]==expected,n
        if n not in src.nodes:continue
        assert o.parents.get(n)==src.parents.get(n)
        a=deepcopy(src.nodes[n])
        if n in steps:a['translation'][0]+=steps[n]
        for k in ('translation','scale','rotation','extras'):assert a.get(k)==o.nodes[n].get(k),(n,k)
        glob=globals_orig[n].copy()
        if n in steps:glob[0,3]+=steps[n]
        assert np.max(abs(g[n]-glob))<1.e-10,n
    assert len(transforms)==16
    skins=o.d['skins']
    assert len(skins)==1 and skins==ref.d['skins']
    sk=skins[0];ii=sk['inverseBindMatrices']
    mat=ref.arr(ii).copy()
    expected=set()
    for i,k in enumerate(sk['joints']):
        n=o.d['nodes'][k]['name']
        if n in steps:
            assert np.array_equal(mat[i].reshape(4,4).T[:3,:3],np.eye(3))
            mat[i,12]-=steps[n];expected.add(n)
            assert np.allclose(o.arr(ii)[i].reshape(4,4).T@g[n],np.eye(4),atol=1e-8,rtol=0.)
    assert expected==set(steps) and np.array_equal(o.arr(ii),mat)
    # Check the original keys and every padding key. Then compare every
    # sampler with both earlier frozen inspection animations.
    source=[clip(Read(u))for u in files[1:]]
    keys=set(source[0])|set(source[1])
    old=[Read(folder/review.name) for folder in (control,prior57)]
    assert len(m.d['animations'])==3 and len(keys)==329
    counts=[]
    for i,a in enumerate(m.d['animations']):
        for earlier in old:
            b=earlier.d['animations'][i]
            assert b['channels']==a['channels'] and a['name']==b['name']
            assert len(a['samplers'])==len(b['samplers'])==329
            for sa,sb in zip(a['samplers'],b['samplers']):
                assert sa['interpolation']==sb['interpolation']
                for k in ('input','output'):
                    assert m.arr(sa[k]).tobytes()==earlier.arr(sb[k]).tobytes()
        one=Read.__new__(Read)
        one.d=dict(m.d,animations=[a]);one.b=m.b
        tracks=clip(one)
        assert set(tracks)==keys
        end=[118,16,1][i];must=source[i] if i<2 else {}
        for key,(t,x) in tracks.items():
            n,k=key
            if n in steps:assert k=='rotation'
            assert np.all(np.diff(t)>0) and t.min()>=0 and t.max()<=end+.0001
            if key in must:
                u,v=must[key]
                assert np.array_equal(t,u) and np.array_equal(x,v),key
            else:
                rest=np.array(src.nodes[n].get(k,standard[k]),'f')
                assert np.array_equal(t,[0.,end]) and (x==rest).all(),key
            if k=='rotation':assert np.max(abs(np.linalg.norm(x,axis=1)-1))<2e-5
        counts.append(dict(name=a['name'],tracks=len(tracks),source_tracks=len(must),padded_rest=len(tracks)-len(must),
             duration_s=end,keys=sum(len(x)for x,v in tracks.values())))
    return dict(preserved_nodes=len(src.nodes)-16,source_nodes=len(src.nodes),animation=counts,
        auxiliary=transforms,joints=len(mat),translated_inverse_binds=len(expected))

def run():
    check()
    o,f,m,ref=map(Read,(runtime,bound,review,origin57()))
    out=dict(identities=check_files(o,f,m),**tracking(o,m,ref),**chart(o))
    print(out['summary'],out['geometry'],flush=True)
    out['interfaces']=interfaces(m)
    assert out['interfaces']==load(earlier57/'export-check.json')['interfaces']
    out['part_interfaces']=[n for n,x in o.nodes.items() if x.get('extras',{}).get('ocs_part')]
    assert len(out['part_interfaces'])==16
    out['maps']=check_maps(o,f)
    print({k:v for k,v in out['maps'].items()if k!='external_maps'})
    dump(scratch/'export-check.json',out)

if __name__=='__main__':run()
