# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Measure UV0 on the actual LOD0 editor buffers independently of the glTF data."""
import json,struct,hashlib
from pathlib import Path
from reader import digest,unpack
from collections import Counter


def stream(doc,data,num):
    a=doc['accessors'][num]
    v=doc['bufferViews'][a['bufferView']]
    assert not v.get('byteStride') and not a.get('sparse')
    size={5121:'B',5123:'H',5125:'I',5126:'ff'}[a['componentType']]
    offset=v.get('byteOffset',0)+a.get('byteOffset',0)
    end=offset+a['count']*struct.calcsize('<'+size)
    return list(struct.iter_unpack('<'+size,memoryview(data)[offset:end]))


def signature(uv,index):
    # Reordering triangles, splitting vertices and reversing the winding
    # may all be legitimate. Keep all three UV pairs grouped by triangle.
    points=[struct.pack('<ff',u or 0.,v or 0.) for u,v in uv]
    triangles=[b''.join(sorted([points[a],points[b],points[c]]))
               for a,b,c in zip(index[::3],index[1::3],index[2::3],strict=True)]
    return hashlib.sha256(b''.join(sorted(triangles))).hexdigest()


def discrepancy(u,v,src,idx):
    def triangles(x,q):
        return Counter(tuple(sorted((x[a],x[b],x[c]))) for a,b,c in
                       zip(q[::3],q[1::3],q[2::3],strict=True))
    original=triangles(u,src)
    received=triangles(v,idx)
    return dict(original=list((original-received).elements()),
                received=list((received-original).elements()))


def inspect(rig,doc,parts):
    ue=rig.ue
    records={}
    groups=Counter()
    path=Path(rig.data['file'])
    assert digest(path)==rig.data['sha256']
    src,raw=unpack(path)
    assert src==doc
    fingerprints={}
    # Keep the actual vertex association for a separate, position-aware
    # audit. Baking this data out once avoids any dependence on UE Python
    # having NumPy or SciPy installed.
    corners=bytearray()
    unmatched=[]
    for n in doc['nodes']:
        if 'mesh' not in n:continue
        name=n['name']
        c=parts[name]
        if not isinstance(c,ue.StaticMeshComponent) or not c.static_mesh:continue
        sections=[]
        fingerprints[name]=[]
        for i,p in enumerate(doc['meshes'][n['mesh']]['primitives']):
            xyz,idx,_,uv,_=ue.ProceduralMeshLibrary.get_section_from_static_mesh(c.static_mesh,0,i)
            uv=[(u.x,u.y) for u in uv]
            idx=list(idx)
            label=name.encode('utf8')
            corners.extend(struct.pack('<IIII',len(label),i,len(xyz),len(idx)))
            corners.extend(label)
            for pos,tex in zip(xyz,uv,strict=True):
                corners.extend(struct.pack('<5f',pos.x,pos.y,pos.z,*tex))
            corners.extend(struct.pack(f'<{len(idx)}I',*idx))
            mat=doc['materials'][p['material']]
            active='normalTexture' in mat or 'baseColorTexture' in mat['pbrMetallicRoughness']
            count=len(idx)//3
            assert count==doc['accessors'][p['indices']]['count']//3
            src_uv=stream(doc,raw,p['attributes']['TEXCOORD_0'])
            src_idx=[k for k, in stream(doc,raw,p['indices'])]
            before,after=signature(src_uv,src_idx),signature(uv,idx)
            fingerprints[name].append([mat['name'],before,after])
            if before!=after:
                unmatched.append([name,i,mat['name'],discrepancy(src_uv,uv,src_idx,idx)])
            flat=0
            for j in range(0,len(idx),3):
                a,b=uv[idx[j]]
                c0,d=uv[idx[j+1]]
                e,f=uv[idx[j+2]]
                if (c0-a)*(f-b)==(d-b)*(e-a):flat+=1
            sections.append([mat['name'],count,flat,active])
            groups.update(triangles=count,flat=flat,active=count*int(active),active_flat=flat*int(active))
        records[name]=sections
    (rig.out/'uv_precision.json').write_text(json.dumps(dict(totals=groups,sections=records,
        source=rig.data['sha256'],unmatched=unmatched,uv_triangles=fingerprints),indent=1))
    (rig.out/'uv_corners.bin').write_bytes(corners)
    rig.data['static_uv0']=dict(groups)
