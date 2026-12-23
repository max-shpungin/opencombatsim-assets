# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Compare payloads by node, primitive and channel, independent of buffer order."""
import json
import sys
import hashlib
from reader import OUT,PARK,MOVE,digest,unpack

def inventory(source):
    d,blob=unpack(source)
    def view(i):
        spec=d['bufferViews'][i]
        start=spec.get('byteOffset',0)
        end=start+spec['byteLength']
        return hashlib.sha256(blob[start:end]).hexdigest()
    def accessor(i):
        a=dict(d['accessors'][i])
        if 'bufferView' in a:
            a['buffer']=view(a.pop('bufferView'))
        if 'sparse' in a:
            a['sparse']=json.loads(json.dumps(a['sparse']))
            for p in ('values','indices'):
                q=a['sparse'][p]
                q['buffer']=view(q.pop('bufferView'))
        return a
    scene={}
    model=d['nodes']
    clean=lambda v:{k:x for k,x in v.items() if k not in ('mesh','children')}
    for node in model:
        name=node['name']
        scene['transform/'+name]=(clean(node),[model[i]['name'] for i in node.get('children',[])])
        if 'mesh' not in node:continue
        m=d['meshes'][node['mesh']]
        if 'weights' in m:scene['default/'+name]=m['weights']
        primitives=m['primitives']
        scene['geometry/'+name]=[dict(mat=d['materials'][p['material']]['name'],
            attributes={k:accessor(i) for k,i in p['attributes'].items()},indices=accessor(p['indices']),
            targets=[{k:accessor(i) for k,i in t.items()} for t in p.get('targets',[])]) for p in primitives]
    for mat in d['materials']:
        scene['material/'+mat['name']]=mat
    for t in d.get('images',[]):
        scene['image/'+t['name']]=view(t['bufferView'])
    for anim in d.get('animations',[]):
        for row in anim['channels']:
            target=row['target']
            n=model[target['node']]['name']
            u=anim['samplers'][row['sampler']]
            scene['motion/'+n+'/'+target['path']]=[u.get('interpolation'),accessor(u['input']),accessor(u['output'])]
    return scene

def delta(a,b):
    l,r=inventory(a),inventory(b)
    return dict(start=digest(a),end=digest(b),removed=sorted(l.keys()-r.keys()),
                added=sorted(r.keys()-l.keys()),count=len(l),
                changed=sorted(k for k in set(l)&set(r) if l[k]!=r[k]))

if __name__=='__main__':
    root=OUT/('review-'+sys.argv[1])
    from taxi import TURN
    result={name:delta(root/name,OUT/name) for name in ('F5E.glb',PARK,MOVE,TURN)
            if (root/name).is_file()}
    (OUT/'delta.json').write_text(json.dumps(result,indent=2))
    for name,row in result.items():
        print(name,row['count'],row['removed'],row['added'],row['changed'][:30])
