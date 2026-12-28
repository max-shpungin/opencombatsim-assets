# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Pass 4 correction. Isolate rear heel UVs without changing any image, position or binding."""
import json,hashlib,struct
from pathlib import Path

root=Path(__file__).resolve().parents[1]
dest=root/'evidence/p4fix'
stage=root/'_renders/pass2'
def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def build():
    old=(stage/'fillet.glb').read_bytes()
    assert sha(old)==json.loads((root/'pass3_approval.json').read_bytes())['candidate_sha256']
    raw=bytearray(old)
    size=int.from_bytes(raw[12:16],'little')
    doc=json.loads(raw[20:20+size])
    node,=[n for n in doc['nodes'] if n['name']=='Instructor_Panels']
    part,=[p for p in doc['meshes'][node['mesh']]['primitives'] if doc['materials'][p['material']]['name']=='F2_Finishes']
    idx=part['attributes']['TEXCOORD_0']
    assert sum(p['attributes'].get('TEXCOORD_0')==idx for m in doc['meshes'] for p in m['primitives'])==1
    a=doc['accessors'][idx]
    v=doc['bufferViews'][a['bufferView']]
    assert a['type']=='VEC2' and a['componentType']==5126 and v.get('byteStride',8)==8
    start=28+size+v['byteOffset']+a.get('byteOffset',0)
    changes=[]
    for center in (1690,1920):
        selected=[]
        for i in range(a['count']):
            offset=start+8*i
            u,w=[s*2048 for s in struct.unpack_from('<ff',old,offset)]
            if abs(u-center)>96.01 or abs(w-1280)>603.01:continue
            assert abs(abs(u-center)-96)<.01 or abs(u-center)<.01
            # Leave eight texels at each side. Preserve the longitudinal rim projection exactly.
            new=(center+(u-center)*88/96,w)
            struct.pack_into('<ff',raw,offset,new[0]/2048,new[1]/2048)
            selected.append(i)
            changes.append(dict(index=i,offset=offset,original=[u,w],corrected=new))
        assert len(selected)==8,selected
    assert len(changes)==16
    proof=bytearray(raw)
    for row in changes:
        o=row['offset']
        proof[o:o+8]=old[o:o+8]
    assert proof==old
    dest.mkdir(exist_ok=True)
    target=stage/'heelwidth.glb'
    if target.exists():assert target.read_bytes()==raw
    else:target.write_bytes(raw)
    meta=dict(source_sha256=sha(old),candidate_sha256=sha(raw),uv_accessor=idx,changes=changes,
              changed_bytes=sum(x!=y for x,y in zip(old,raw)),model_bytes=len(raw))
    (dest/'change.json').write_bytes((json.dumps(meta,indent=2)+'\n').encode())
    m=(stage/'fillet_manifest.toml').read_text().replace('fillet.glb','heelwidth.glb').replace('build_fillet.py','pass4/heelguard.py').replace('Pass 3 curved canopy rails','Pass 4 heel plate UV correction')
    (stage/'heelwidth_manifest.toml').write_bytes(m.encode())
    print(sha(raw),meta['changed_bytes'],'bytes within 16 UV pairs, U only')

if __name__=='__main__':build()
