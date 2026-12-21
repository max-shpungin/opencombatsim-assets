"""Check packed data, original binocular measurements and retained reference views.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import Counter
import base64
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE/'_renders'
sys.path.insert(0,str(HERE))
import gzip
import needle_wells


def fields(row,*keys):
    return {k:v for k,v in row.items() if k not in keys}


class Snapshot:
    def __init__(self,path):
        self.path = path
        self.raw = path.read_bytes()
        self.digest = sha256(self.raw).hexdigest()
        magic,v,n,size,t = struct.unpack_from('<4sIII4s',self.raw)
        assert (magic,v,n,t)==(b'glTF',2,len(self.raw),b'JSON')
        self.doc = json.loads(self.raw[20:20+size])
        self.bin = memoryview(self.raw)[28+size:]
        assert self.doc['buffers']==[dict(byteLength=len(self.bin))]

    def data(self,index):
        view = self.doc['bufferViews'][index]
        base = view.get('byteOffset',0)
        assert 'byteStride' not in view and not base%4
        chunk = self.bin[base:base+view['byteLength']]
        assert len(chunk)==view['byteLength']
        return chunk

    def array(self,index):
        a = self.doc['accessors'][index]
        width = {'VEC4':4,'VEC3':3,'VEC2':2,'SCALAR':1}[a['type']]
        dtype = {5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
        assert not a.get('byteOffset') and 'sparse' not in a
        array = np.frombuffer(self.data(a['bufferView']),dtype).reshape(a['count'],width)
        assert all(np.isfinite(array.ravel()))
        return array

    def triangles(self,p):
        a = self.array(p['indices'])
        assert a.dtype.kind=='u' and a.max()<np.iinfo(a.dtype).max
        assert a.max()<len(self.array(p['attributes']['POSITION']))
        return a.reshape(-1,3)


def compare(before,after,proof,edits,*,caps=False):
    """Compare actual bytes at *indexed* corners after both permutations."""
    skip = ('meshes','images','accessors','buffers','bufferViews')
    A,B = before.doc,after.doc
    assert fields(A,*skip)==fields(B,*skip)
    for left,right in zip(A['images'],B['images'],strict=True):
        assert fields(left,'bufferView')==fields(right,'bufferView')
        assert before.data(left['bufferView'])==after.data(right['bufferView'])
    pending = {(i,j):removed for i,j,removed in edits}
    assert len(pending)==len(edits)
    fixed = {'Pilot_Panels','Pilot_Fittings','Instructor_Panels','Instructor_Fittings',
             'WindscreenBow_Front','CockpitTub_Front','CockpitTub_Rear',
             'Intercockpit_Bulkhead','EjectionSeat_Front','EjectionSeat_Rear'}
    counts = Counter()
    by_node = Counter()
    protected = set(map(tuple,proof['sealed']+proof['closed']))
    pointers = {r['mesh']:r['name'] for r in proof['needle_wells']['checks']}
    if caps:
        assert edits==proof['needle_wells']['edits']
        assert len(pointers)==len(edits)
    for i,(left,right) in enumerate(zip(A['meshes'],B['meshes'],strict=True)):
        assert fields(left,'primitives')==fields(right,'primitives')
        users = [n for n in A['nodes'] if n.get('mesh')==i]
        for j,(a,b) in enumerate(zip(left['primitives'],right['primitives'],strict=True)):
            assert fields(a,'attributes','indices')==fields(b,'attributes','indices')
            assert a['attributes'].keys()==b['attributes'].keys() and a.get('mode',4)==4
            ref = before.triangles(a)
            used = after.triangles(b)
            counts['before'] += len(users)*len(ref)
            counts['after'] += len(users)*len(used)
            counts['draws'] += len(users)
            drop = pending.pop((i,j),None)
            if drop:
                user, = users
                mat = A['materials'][a['material']]
                if caps:
                    assert pointers.pop(i)==user['name']
                    assert j==0 and [i,j] in proof['sealed'] and [i,j] not in proof['closed']
                else:
                    assert user['name'] in fixed and (i,j) not in protected
                assert mat.get('doubleSided') is (not caps)
                assert mat.get('alphaMode','OPAQUE')=='OPAQUE'
                assert drop==sorted(set(drop)) and 0<=drop[0]<=drop[-1]<len(ref)
                by_node[user['name']] += len(drop)
                ref = np.delete(ref,drop,axis=0)
            assert ref.shape==used.shape and len(used)>0
            for key,s in a['attributes'].items():
                e = b['attributes'][key]
                skip = ('count','max','min','bufferView')
                assert fields(A['accessors'][s],*skip)==fields(B['accessors'][e],*skip)
                x,y = before.array(s),after.array(e)
                assert x[ref].tobytes()==y[used].tobytes(),(i,j,key)
                counts[key] += len(users)*used.size
    assert not pending and counts['before']-counts['after']==sum(by_node.values())
    if caps:
        assert not pointers and sum(by_node.values())==proof['needle_wells']['triangles']
    else:
        assert by_node==proof['survey']['by_node']
        assert proof['survey']['removed']==sum(by_node.values())
    assert counts['POSITION']==counts['NORMAL']==counts['TEXCOORD_0']==3*counts['after']
    print('Replayed every retained indexed corner',dict(counts),flush=True)
    return dict(indexed=counts,removed=by_node,images=len(A['images']),
                nodes=len(A['nodes']),materials=len(A['materials']))


def stereo(before,after):
    import verify_eyes
    import verify_neck
    def read(name):
        report = json.loads((OUT/(name+'.json')).read_bytes())
        assert report['sha256']==after.digest
        return report
    eyes = read('eyes')
    neck = read('neck')
    prior = OUT/'eyes_previsibility.json'
    verify_eyes.measure(before.path,output=prior)
    baseline = json.loads(prior.read_bytes())
    assert baseline['sha256']==before.digest
    keys = ('sight','aperture','turn','crown_mm','pad_mm','sweep','upper_dials','horizon')
    for key in keys:
        assert baseline[key]==eyes[key],key
    extra = verify_neck.evaluate(before.raw)
    prior = OUT/'neck_previsibility.json'
    prior.write_text(json.dumps(extra,indent=2)+'\n','utf8')
    previous = json.loads(prior.read_bytes())
    for key,value in neck['cases'].items():
        other = previous['cases'][key]
        assert value==other,(key,[k for k,v in value.items() if v!=other[k]])
    return dict(verified=keys,eyes=sum(r['eyes'] for r in eyes['sweep'].values()),
                neck_cases=len(neck['cases']),
                neck_eyes=sum(r['counts']['eyes'] for r in neck['cases'].values()))


def comparison_copy(before,after,target='previsibility.html'):
    """Make a private copy of the same harness, changing the GLB and script digest only."""
    def payload(s):
        return base64.b64encode(gzip.compress(s.raw,mtime=0)).decode()
    page = (HERE/'review_packet.html').read_text('utf8')
    # Blender and the packet builder may embed different zlib versions.
    # Check the actual decoded model, including the entire binary tail.
    head = 'id="ocs-review-payload" type="application/json">'
    assert page.count(head)==1
    meta = json.loads(page.split(head,1)[1].split('</script>',1)[0])
    lod, = meta['lods']
    marker = lod['b64']
    assert page.count(marker)==1
    assert gzip.decompress(base64.b64decode(marker,validate=True))==after.raw
    page = page.replace(marker,payload(before),1)
    block = page.split('<script>',1)[1].split('</script>',1)[0]
    digest = base64.b64encode(sha256(block.encode()).digest()).decode()
    page,n = re.subn("script-src 'sha256-[^']+'","script-src 'sha256-"+digest+"'",page)
    assert n==1
    (OUT/target).write_bytes(page.encode())
    # Keep the camera grid identical to the packing survey, including
    # its additional view looking back across the port sill.
    from visibility_trim import viewpoints
    return viewpoints()


def verify():
    solid = Snapshot(OUT/'before_needles.glb')
    before = Snapshot(OUT/'before_visibility.glb')
    after = Snapshot(HERE/'f5f_2seat.glb')
    proof = json.loads((OUT/'geometry.json').read_bytes())
    plan = json.loads((OUT/'visibility.json').read_bytes())
    assert proof['survey']==plan['survey']
    assert proof['survey']['input_sha256']==before.digest and proof['sha256']==after.digest
    result = compare(before,after,proof,plan['edits'])
    from mesh_contract import verify_sides
    for artifact in (before,after):
        needle_wells.verify(artifact.raw,proof,solid.raw)
        assert verify_sides(artifact.doc,artifact.bin,proof)==proof['sidedness']['packed']
    result['pointers'] = compare(solid,before,proof,proof['needle_wells']['edits'],caps=True)
    result['pointers']['solid_sha256'] = solid.digest
    comparison_copy(solid,after,'solid_needles.html')
    result.update(input_sha256=before.digest,sha256=after.digest,stereo=stereo(before,after),
                  cameras=comparison_copy(before,after))
    assert len(result['cameras']) == proof['survey']['grid_views']
    (OUT/'retained.json').write_text(json.dumps(result,indent=2)+'\n','utf8')
    print('Retained eye and neck geometry',result['stereo'])


if __name__=='__main__':
    verify()
