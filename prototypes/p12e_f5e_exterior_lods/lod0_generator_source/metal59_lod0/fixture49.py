# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Disposable P-12c clearance volumes. No source for production geometry."""
from build49 import *
def prepare():
    file=task.parent/'p12c_f5e_hero_exterior'/'_renders/F5E.glb'
    assert digest(file)==load(file.parent.parent/'exterior_assembly.json')['inputs']['working_export_sha256']
    q=Read(file);r=Read(runtime)
    base=globals_at(q);dst=globals_at(r)
    d=dict(asset=dict(q.d['asset'],generator='P-12e temporary P-12c station clearance gauges only'),
        scene=0,scenes=[dict(nodes=[0])],nodes=[dict(name='FitVolumes',children=list(range(1,8)))],
        meshes=[],accessors=[],bufferViews=[],
        materials=[dict(name='Gauge_amber',pbrMetallicRoughness=dict(baseColorFactor=[.83,.315,.041,1.],metallicFactor=.15,roughnessFactor=.48))])
    b=bytearray()
    for j in range(1,8):
        tag='Gauge_'+str(j);station='Station_'+str(j)
        assert q.parents[tag]==station and np.allclose(base[tag],dst[station],atol=1.e-7,rtol=0)
        assert 'rotation' not in q.nodes[tag] and 'translation' not in q.nodes[tag]
        d['nodes'].append(dict(name=tag,mesh=j-1))
        mesh={'name':tag,'primitives':[]}
        for p in q.mesh[tag]['primitives']:
            a={key:put(d,b,q.arr(i),mm=key=='POSITION') for key,i in p['attributes'].items()}
            mesh['primitives'].append(dict(attributes=a,indices=put(d,b,q.arr(p['indices']),5123),material=0))
        d['meshes'].append(mesh)
    save(d,b,scratch/'Gauges.glb')
    print('station gauge sha256',digest(scratch/'Gauges.glb'))
if __name__=='__main__':prepare()
