# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Exact v10 inputs and binary mesh access. glTF coordinates throughout (right, up, aft)."""
from pathlib import Path
import os,sys,hashlib,json,struct
sys.dont_write_bytecode=True
here=Path(__file__).resolve().parent
root=next(q for q in (here,*here.parents,Path.cwd()) if (q/'queue.toml').exists())
task=root/'prototypes/p12e_f5e_exterior_lods'
work=task/'_renders/l0r6b'
control=task/'_renders/l0r5/review-ed0a8a648e65-1cf2379d4c'
# The D-series reference and C-series reference retain their original meanings.
parent=task/'_renders/l0r4/review-1c171ccd02d1-b12c8ff7cc'
notes=task/'_renders/inspection-1c171ccd02d1'
src=root/'prototypes/p12d_exterior_refinement/v10'
master=src/'_renders/review-00cfd15685/F5E-Director-v10'
files=[master/f'F-5E-1986-{k}-v10.glb' for k in ('Whole-Aircraft','Exterior-Motion','Ground-Turn')]
hashes=['00cfd15685e334008ab4fd356838734c22dbd610ed4244f476bac9e1e843039a','0f614c114559a12071e96992191370f6ae8ee1b44159e458c1a6bb7df4742d34','7ca490f4ae602ea677dd72ce9316e84ca5f406d3ca37d3bae441d32b8e8fb50e']
sys.path.insert(0,str(task/'_renders/deps'))
import numpy as np
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def check():
    for f,h in zip(files,hashes):assert digest(f)==h
def dump(f,x):f.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n',encoding='utf-8',newline='\n')
def load(f):return json.loads(f.read_bytes())
sz={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
dt={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}
class Read:
    def __init__(self,f=files[0]):
        raw=f.read_bytes()
        n=struct.unpack_from('<I',raw,12)[0]
        self.d=d=json.loads(raw[20:20+n])
        self.b=memoryview(raw)[28+n:]
        self.nodes={a['name']:a for a in d['nodes']}
        self.parents={d['nodes'][i]['name']:name for name,a in self.nodes.items() for i in a.get('children',[])}
        self.mesh={n:d['meshes'][a['mesh']] for n,a in self.nodes.items() if 'mesh' in a}
    def bytes(self,i):
        v=self.d['bufferViews'][i];p=v.get('byteOffset',0)
        return self.b[p:p+v['byteLength']]
    def arr(self,i):
        a=self.d['accessors'][i];s=sz[a['type']];t=np.dtype(dt[a['componentType']])
        if 'bufferView' in a:
            v=a['bufferView']
            x=np.ndarray((a['count'],s),dtype=t,buffer=self.bytes(v),offset=a.get('byteOffset',0),strides=(self.d['bufferViews'][v].get('byteStride',s*t.itemsize),t.itemsize))
        else:x=np.zeros((a['count'],s),dtype=t)
        if 'sparse' in a:
            a=a['sparse'];ix=a['indices'];val=a['values']
            sel=np.frombuffer(self.bytes(ix['bufferView']),dt[ix['componentType']],count=a['count'],offset=ix.get('byteOffset',0))
            x=x.copy();x[sel]=np.frombuffer(self.bytes(val['bufferView']),t,count=a['count']*s,offset=val.get('byteOffset',0)).reshape((-1,s))
        return x
    def tr(self,n):
        x=self.nodes[n]
        assert 'rotation' not in x and 'scale' not in x and 'matrix' not in x,(n,x)
        return np.array(x.get('translation',[0.,0.,0.]))+(self.tr(self.parents[n]) if n in self.parents else 0.)
    def count(self,p):return self.d['accessors'][p['indices']]['count']//3
if __name__=='__main__':
    ob=Read(files[1]);d=ob.d
    print(d.keys(),len(d['nodes']),len(d['meshes']),len(d['materials']),len(d['images']))
    print(d['asset'])
    for i,a in enumerate(d['images']):print(i,a.get('name'),len(ob.bytes(a['bufferView'])))
    print(' '.join(f"{i}:{a['name']}" for i,a in enumerate(d['materials'])))
    chans={d['nodes'][c['target']['node']]['name'] for c in d['animations'][0]['channels']}
    print(len(chans),'moving')
    for n,m in ob.mesh.items():
        pars=ob.parents.get(n,'-')
        print(n,pars if pars not in ['Scene','F5E','-'] else '',('*' if n in chans else ''),sum(map(ob.count,m['primitives'])),','.join(str(p['material'])+('+'+str(len(p['targets'])) if 'targets' in p else '') for p in m['primitives']))
    print(' '.join(n for n in chans if n not in ob.mesh))
    print(d['meshes'][0]['primitives'][0])

scratch=here/'temp' if here.parent!=task else work/'scratch_lod0'
scratch.mkdir(parents=True,exist_ok=True)
def normalize(a):
    return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-20)
def asrows(ob,p):
    a=p['attributes'];x=ob.arr(a['POSITION']);n=ob.arr(a['NORMAL'])
    t=ob.arr(a['TANGENT']) if 'TANGENT' in a else np.tile([1.,0,0,1],(len(n),1))
    u=ob.arr(a['TEXCOORD_0']) if 'TEXCOORD_0' in a else np.zeros((len(n),2))
    f=ob.arr(p['indices']).reshape(-1,3).astype(np.int32)
    return np.column_stack([x,n,u,t]+[ob.arr(z[k]) for z in p.get('targets',[]) for k in ('POSITION','NORMAL')]).astype('d')[f]
def save(d,b,f):
    d['buffers']=[dict(byteLength=len(b))]
    data=json.dumps(d,separators=(',',':'),allow_nan=False).encode()
    data+=b' '*(-len(data)%4)
    b+=bytes(-len(b)%4)
    f.write_bytes(struct.pack('<4sIII4s',b'glTF',2,len(data)+28+len(b),len(data),b'JSON')+data+struct.pack('<I4s',len(b),b'BIN\0')+b)
def view(doc,blob,buf):
    off=len(blob)
    doc['bufferViews'].append(dict(buffer=0,byteOffset=off,byteLength=len(buf)))
    blob.extend(buf)
    blob.extend(bytes(-len(buf)%4))
    return len(doc['bufferViews'])-1
def put(doc,blob,a,dtype=5126,mm=False,norm=False):
    a=np.ascontiguousarray(a,dtype=dt[dtype])
    num=a.size//len(a)
    key=next(k for k,v in sz.items() if v==num)
    record=dict(bufferView=view(doc,blob,a.tobytes()),componentType=dtype,count=len(a),type=key)
    if mm:
        record.update(min=a.reshape(-1,num).min(0).tolist(),max=a.reshape(-1,num).max(0).tolist())
    if norm: record['normalized']=True
    doc['accessors'].append(record)
    return len(doc['accessors'])-1
def uniquep(a):
    flat=np.ascontiguousarray(a.reshape(-1,a.shape[-1]))
    _,i,r=np.unique(flat.view('V'+str(flat.itemsize*flat.shape[1])),return_index=True,return_inverse=True)
    return flat[i],r.reshape(-1,3)
