# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Trace the identity of the park, two baked inspections and v9 source material."""
from paths10 import *
from reader import Clip
from inventory import array,collect
import numpy as np

def h(x):return hashlib.sha256(x).hexdigest()
def fingerprint(path):
    d,b=unpack(path)
    assert d['asset']==unpack(PUBLIC/OLD[0])[0]['asset']
    assert all(m.get('alphaMode')=='BLEND' or not m.get('doubleSided') for m in d['materials'])
    names=[n['name'] for n in d['nodes']]
    assert len(names)==len(set(names))
    parents={names[j]:n['name'] for n in d['nodes'] for j in n.get('children',[])}
    graph={}
    shapes={}
    motion={}
    images={}
    for i in d['images']:
        v=d['bufferViews'][i['bufferView']]
        start=v.get('byteOffset',0)
        images[i['name']]=h(b[start:start+v['byteLength']])
    materials={i['name']:i for i in d['materials']}
    def acc(k):
        def resolve(a):
            if isinstance(a,dict):return {k:(storage(v) if k=='bufferView' else resolve(v)) for k,v in a.items()}
            return a
        def storage(idx):
            v=d['bufferViews'][idx]
            off=v.get('byteOffset',0)
            return h(b[off:off+v['byteLength']])
        return h(json.dumps(resolve(d['accessors'][k]),sort_keys=True).encode())
    for n in d['nodes']:
        name=n['name']
        graph[name]=dict(parent=parents.get(name),**{k:v for k,v in n.items() if k not in ('name','children','mesh')})
        if 'mesh' not in n:continue
        parts=[]
        for p in d['meshes'][n['mesh']]['primitives']:
            q=dict(material=d['materials'][p['material']]['name'],indices=acc(p['indices']))
            q.update({k:acc(v) for k,v in p['attributes'].items()})
            q['targets']=[{k:acc(v) for k,v in t.items()} for t in p.get('targets',[])]
            parts.append(q)
        shapes[name]=parts
    for anim in d.get('animations',[]):
        for row in anim['channels']:
            t=row['target']
            k=names[t['node']]+'/'+t['path']
            s=anim['samplers'][row['sampler']]
            assert k not in motion
            motion[k]=[acc(s['input']),acc(s['output']),s.get('interpolation','LINEAR')]
    return dict(nodes=graph,meshes=shapes,materials=materials,pictures=images,motion=motion)

def changes(x,y):
    return {k:[n for n in x[k] if x[k][n]!=y[k][n]] for k in x}

def compare(tag,repeat):
    preflight()
    root=work(tag)
    old=fingerprint(PUBLIC/OLD[0])
    new=fingerprint(root/NEW[0])
    diff=changes(old,new)
    print('Deltas',diff)
    added={k:sorted(set(new[k])-set(old[k])) for k in new}
    print('Additional',added)
    assert added['nodes']==[] and added['meshes']==[] and not diff['materials']
    surfaces=['Diverter','WingBox','Duct','BrakeBearing','SpeedBrake','LeadingEdgeFlap','Aileron','TrailingEdgeFlap']
    assert set(diff['meshes'])==({'Airframe','PressureBay','Fittings','Chute_Lid','Chute_Bay','Light_Wing_L','Light_Wing_R','Markings'}|
          {f'Aux_{h}_{j}' for h in 'LR' for j in range(8)}|{f'{n}_{h}' for n in surfaces for h in 'LR'})
    assert len(new['nodes'])==len(old['nodes'])
    assert diff['nodes']==[f'Aux_{h}_{j}' for h in 'LR' for j in range(1,8)]
    for n in diff['nodes']:
        assert {k:v for k,v in new['nodes'][n].items() if k!='translation'}=={k:v for k,v in old['nodes'][n].items() if k!='translation'}
    for name in diff['meshes']:
        a,b=old['meshes'][name],new['meshes'][name]
        print(name,len(a),len(b),sorted({k for x,y in zip(a,b) for k in x if x[k]!=y.get(k)}))
    files={}
    for j,n in enumerate(NEW):
        test=root/n
        assert digest(test)==digest(work(repeat)/n),n
        doc=fingerprint(test)
        tracks=doc['motion']
        if j:
            src=fingerprint(PUBLIC/OLD[j])
            assert tracks==src['motion']
            assert Clip(test).channels==Clip(PUBLIC/OLD[j]).channels
            assert dict(doc,motion={})==new
        files[n]=dict(sha256=digest(test),bytes=test.stat().st_size,channels=len(tracks))
    counts=collect(root/NEW[0])
    print(counts['totals'])
    for k in ('geometry_zero','small','bad_normal','opposed_normals','inward_corners','bad_basis',
              'bad_handedness','null_bitangent','bad_unit_length','uv_zero','normal_uv_tiny'):
        assert not counts['totals'][k],k
    dump(root/'streams.json',counts)
    dump(root/'identity.json',dict(old=EXPECTED,changes=diff,additions=added,files=files,repeat=repeat,
                bank_nodes={k:new['nodes'][k] for k in diff['nodes']},
                seed_derivatives_identical=True))
    dump(root/'streams-digest.json',new)
    print(files)
if __name__=='__main__':compare(*sys.argv[1:])
