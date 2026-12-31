# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Author-frame reader with quaternion support for HoodStay."""
import sys, os, json, struct, hashlib
sys.dont_write_bytecode=True
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def unit(a):return a/np.maximum(1.e-15,np.linalg.norm(a,axis=-1,keepdims=True))
def read(path,pinned=None):
    raw=path if isinstance(path,bytes) else path.read_bytes()
    if pinned:assert hashlib.sha256(raw).hexdigest()==pinned
    size=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+size])
    def array(i):
        a=doc['accessors'][i]
        view=doc['bufferViews'][a['bufferView']]
        typ={5126:'f',5125:'I',5123:'H',5121:'B'}[a['componentType']]
        dim={'VEC3':3,'VEC2':2,'SCALAR':1}[a['type']]
        return np.frombuffer(raw,dtype=typ,count=a['count']*dim,offset=size+28+view.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,dim)
    transforms={0:np.zeros(3)}
    data={}
    for i,node in enumerate(doc['nodes']):
        offset=transforms.get(i,0)+np.array(node.get('translation',[0,0,0]))
        for j in node.get('children',[]):transforms[j]=offset
        assert not any(k in node for k in ('scale','matrix'))
        if 'mesh' not in node:continue
        for prim in doc['meshes'][node['mesh']]['primitives']:
            k=node['name'],prim['material']
            attrs=prim['attributes']
            p=(array(attrs['POSITION'])+offset)[:,[0,2,1]]+[0,7,1.55]
            n=array(attrs['NORMAL'])[:,[0,2,1]].astype(float)
            if 'rotation' in node:
                assert node['name']=='HoodStay'
                x,y,z,w=node['rotation']
                r=np.array([[1-2*y*y-2*z*z,2*x*y-2*w*z,2*x*z+2*w*y],[2*x*y+2*w*z,1-2*x*x-2*z*z,2*y*z-2*w*x],[2*x*z-2*w*y,2*y*z+2*w*x,1-2*x*x-2*y*y]])
                p=(array(attrs['POSITION'])@r.T+offset)[:,[0,2,1]]+[0,7,1.55]
                n=(array(attrs['NORMAL'])@r.T)[:,[0,2,1]]
            t=array(prim['indices']).reshape(-1,3)[:,::-1].astype(int)
            uv=array(attrs['TEXCOORD_0']) if 'TEXCOORD_0' in attrs else None
            data[k]=(p,t,n,uv)
    return doc,data
