# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Correct the shared outward wall of the two rotating vent sleeves.

Rebuild the satin input with pass4/enamel.py first. The modified patch was
oriented inwards underneath the outlet at the datum. Sweeping the sleeve
about the real shaft brought it into view. No changes to topology or UVs.
"""
import hashlib, json, sys
from collections import Counter
from pathlib import Path
import numpy as np
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import layout
source=root/'_renders/pass2/clean.glb'
destination=root/'f5f_2seat.glb'
archive=root/'evidence/p4controls'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def inspect(model,part):
    v,n,uv,f=model.unpack(part)
    pts=v[f]
    centroid=pts.mean(1)
    face=np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0])
    face/=np.linalg.norm(face,axis=1)[:,None]
    assert np.all((n[f]*face[:,None,:]).sum(2)>.92)
    radial=(centroid[:,:2]*face[:,:2]).sum(1)
    # Wide skirt and annular lip. Inner throat normals must keep pointing in.
    outer=np.linalg.norm(centroid[:,:2],axis=1)>35.5
    assert outer.sum()==128 and len(f)==384
    backwards=np.flatnonzero(outer&(radial<0))
    corners=np.unique(f[backwards])
    assert not np.intersect1d(corners,f[np.setdiff1d(np.arange(len(f)),backwards)]).size
    welded=np.unique(v.round(4),axis=0,return_inverse=True)[1].ravel()[f]
    edges=Counter((a,b) for row in welded for a,b in zip(row,np.roll(row,-1)))
    unpaired=sum(t==2 for t in edges.values())
    return backwards,corners,unpaired
def build():
    raw=source.read_bytes()
    assert sha(raw)=='956f91f911da193254298173eb32adf1f111d3a2edf89f0192238ba58f248753'
    model=layout.decode(raw)
    parts=[('CabinAirAzimuth_'+s,'F2_hardware_Paint_PBR') for s in ('Front','Rear')]
    prim=model.parts[parts[0]]
    normal,indices=prim['attributes']['NORMAL'],prim['indices']
    assert set(k for k,p in model.parts.items() if p['attributes']['NORMAL']==normal or p['indices']==indices)==set(parts)
    for part in parts:
        p=model.parts[part]
        assert (normal,indices)==(p['attributes']['NORMAL'],p['indices'])
        faces,vertices,bad=inspect(model,part)
        assert (len(faces),len(vertices),bad)==(15,17,7)
    out=bytearray(raw)
    modified=[]
    def buf(accessor,ty,fmt):
        a=model.doc['accessors'][accessor]
        assert a['componentType']==ty and not a.get('byteOffset')
        v=model.doc['bufferViews'][a['bufferView']]
        assert not v.get('byteStride')
        modified.append(a['bufferView'])
        offset=len(raw)-len(model.blob)+v['byteOffset']
        return np.frombuffer(out,dtype=fmt,offset=offset,count=v['byteLength']//np.dtype(fmt).itemsize).reshape(-1,3)
    ix=buf(indices,5123,'<u2')
    vec=buf(normal,5126,'<f4')
    ix[faces]=ix[faces][:,[0,2,1]]
    vec[vertices]*=-1
    data=bytes(out)
    fixed=layout.decode(data)
    assert model.doc==fixed.doc
    changed=[i for i,v in enumerate(model.doc['bufferViews']) if
       (lambda a,b:model.blob[a:b]!=fixed.blob[a:b])(v['byteOffset'],v['byteOffset']+v['byteLength'])]
    assert set(changed)==set(modified) and len(modified)==2
    for part in parts:
        a,b,j=inspect(fixed,part)
        assert not len(a) and not len(b) and not j
    assert sha(destination.read_bytes()) in (sha(data),sha(raw))
    archive.mkdir(exist_ok=True)
    manifest=root/'asset_manifest.toml'
    text=manifest.read_text().replace('pass4/enamel.py','pass4/vent_sleeve.py')
    assert 'pass4/vent_sleeve.py' in text
    destination.write_bytes(data)
    manifest.write_bytes(text.encode())
    record=dict(source_sha256=json.loads((root/'pass3_approval.json').read_bytes())['candidate_sha256'],
        input_sha256=sha(raw),candidate_sha256=sha(data),modified_buffer_views=changed,
        bytes=len(data),instances=[p[0] for p in parts],reoriented_faces=faces.tolist(),
        reversed_normals=vertices.tolist(),inconsistent_edges_per_sleeve=[bad,0],
        position_uv_material_binding_changes=0)
    (archive/'change.json').write_bytes((json.dumps(record,indent=2)+'\n').encode())
    print(sha(data),changed)
if __name__=='__main__':build()
