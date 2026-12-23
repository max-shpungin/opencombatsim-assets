# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read exported data, after triangulation, material splitting and indexing."""
from collections import Counter
import json
from pathlib import Path
import sys
import numpy as np
from reader import OUT,OLD,PARK,MOVE,digest,unpack

COMP={5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1',5122:'<i2',5120:'i1'}
WIDTH={'VEC2':2,'VEC3':3,'VEC4':4,'SCALAR':1}


def array(doc,data,i):
    a=doc['accessors'][i]
    v=doc['bufferViews'][a['bufferView']]
    offset=v.get('byteOffset',0)+a.get('byteOffset',0)
    assert not v.get('byteStride') and not a.get('sparse')
    size=WIDTH[a['type']]
    return np.frombuffer(data,dtype=COMP[a['componentType']],count=a['count']*size,
                         offset=offset).reshape(-1,size)


def collect(file):
    doc,data=unpack(file)
    rows=[]
    report=Counter()
    materials={}
    for node in doc['nodes']:
        if 'mesh' not in node:continue
        name=node['name']
        for prim in doc['meshes'][node['mesh']]['primitives']:
            mat=doc['materials'][prim['material']]
            kw=prim['attributes']
            normal='normalTexture' in mat
            texture=normal or 'baseColorTexture' in mat.get('pbrMetallicRoughness',{})
            tri=array(doc,data,prim['indices']).reshape(-1,3)
            vs={k:array(doc,data,a).astype(float) for k,a in kw.items()}
            assert all(np.isfinite(v).all() for v in vs.values())
            v=vs['POSITION'][tri]
            n=vs['NORMAL']
            da,db=v[:,1]-v[:,0],v[:,2]-v[:,0]
            face=np.cross(da,db)
            area=np.linalg.norm(face,axis=1)
            oppose=int(((face*n[tri].mean(1)).sum(1)<0.).sum())
            corners=int(((face[:,None]*n[tri]).sum(2)<=0.).sum())
            count=Counter(inward_corners=corners,opposed_normals=oppose,primitives=1,triangles=len(tri),vertices=len(n),
                      geometry_zero=int((area==0).sum()),small=int((area<2e-11).sum()),
                      bad_normal=int((abs(np.linalg.norm(n,axis=1)-1)>.001).sum()))
            if 'TANGENT' in vs:
                tang=vs['TANGENT']
                t=tang[:,:3]
                count.update(tangent_streams=1,tangents=len(n),bad_unit_length=int((abs(np.linalg.norm(t,axis=1)-1)>.001).sum()),
                    bad_handedness=int((abs(tang[:,3])!=1).sum()),
                    bad_basis=int((abs((t*n).sum(1))>.001).sum()),
                    null_bitangent=int((np.linalg.norm(np.cross(t,n),axis=1)<.0001).sum()))
                if not normal:count.update(tangent_without_normal_map=16*len(n),no_normal_streams=1)
            if 'TEXCOORD_0' in vs:
                v=vs['TEXCOORD_0'][tri]
                (x,y),(u,l)=(v[:,1]-v[:,0]).T,(v[:,2]-v[:,0]).T
                ar=abs(x*l-y*u)
                count.update(uv_streams=1,uv=len(n),uv_zero=int((ar==0).sum()),
                      mapped_zero=int((ar==0).sum()) if texture else 0,
                      normal_uv_zero=int((ar==0).sum()) if normal else 0,
                      normal_uv_tiny=int(((ar<1e-12)&(area>0.)).sum()) if normal else 0)
                if not texture:count.update(uv_without_image=8*len(n),no_texture_streams=1)
            assert 'TANGENT' in vs or not normal
            report.update(count)
            materials.setdefault(mat['name'],Counter()).update(count)
            rows.append(dict(node=name,mat=mat['name'],normal=normal,texture=texture,**count))
    return dict(file=file.name,sha256=digest(file),bytes=file.stat().st_size,nodes=len(doc['nodes']),
          meshes=len(doc['meshes']),materials=len(doc['materials']),images=len(doc['images']),
          totals=report,split=materials,primitives=rows)


if __name__=='__main__':
    specs={'source':OUT/'F5E.glb','baseline':OLD/'F5E.glb','parked':OUT/PARK,'motion':OUT/MOVE,
           'repeat':OUT/'reproduce'/'F5E.glb'}
    for name in sys.argv[1:] or ['source']:
        record=collect(specs[name])
        print(name,record['totals'])
        print([(k,v['normal_uv_zero']) for k,v in record['split'].items() if v['normal_uv_zero']])
        (OUT/('counts_'+name+'.json')).write_text(json.dumps(record,indent=2))
