# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Diagnostic glTF motion. Use source hierarchy and the checked RFU solvers."""
import json
import math
import sys
from pathlib import Path
import numpy as np
from mathutils import Matrix,Vector

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'underside')]
from fit import Assembly
from reader import digest,unpack,save,OUT,MOVE,PARK

GL=Matrix(((1,0,0,0),(0,0,1,0),(0,-1,0,0),(0,0,0,1)))
RF=GL.transposed()
from events import FPS,DURATION,gear
from suspension import gear_pose
from hook_action import hook
from surfaces import equipment, controls


def parked(path):
    """Remove the hidden store fit gauges and removable safety pin. No mesh split or resampling."""
    doc,blob=unpack(path)
    def select(field,ids):
        keep=sorted(set(ids))
        values=doc[field]
        doc[field]=[values[i] for i in keep]
        return {k:i for i,k in enumerate(keep)}
    nodes=select('nodes',(i for i,n in enumerate(doc['nodes']) if not n['name'].startswith(('Gauge_','GroundSafety_','ServiceGauge_'))))
    for sc in doc['scenes']:
        sc['nodes']=[nodes[i] for i in sc['nodes']]
    meshes=select('meshes',(n['mesh'] for n in doc['nodes'] if 'mesh' in n))
    for n in doc['nodes']:
        if 'mesh' in n: n['mesh']=meshes[n['mesh']]
        if 'children' in n:
            k=[nodes[i] for i in n.pop('children') if i in nodes]
            if k: n['children']=k
    prim=[p for m in doc['meshes'] for p in m['primitives']]
    mats=select('materials',(p['material'] for p in prim))
    use=[]
    for p in prim:
        p['material']=mats[p['material']]
        use.extend([p['indices'],*p['attributes'].values()])
        for target in p.get('targets',[]): use.extend(target.values())
    acc=select('accessors',use)
    for p in prim:
        p['indices']=acc[p['indices']]
        for d in [p['attributes'],*p.get('targets',[])]:
            for k,v in d.items(): d[k]=acc[v]
    refs=[k for k in doc['accessors'] if 'bufferView' in k]+doc['images']
    for a in doc['accessors']:
        if 'sparse' in a: refs.extend(a['sparse'][k] for k in ('indices','values'))
    views=select('bufferViews',(a['bufferView'] for a in refs))
    for a in refs: a['bufferView']=views[a['bufferView']]
    payload=bytearray()
    for v in doc['bufferViews']:
        old=v.get('byteOffset',0)
        v['byteOffset']=len(payload)
        payload.extend(blob[old:old+v['byteLength']])
        payload.extend(bytes(-len(payload)%4))
    save(doc,payload,OUT/PARK)
    return doc,payload


def ease(t,a,b):
    f=max(0.,min(1.,(t-a)/(b-a)))
    return f*f*(3-2*f)


def ramp(t,a,b):
    f=max(0.,min(1.,(t-a)/(b-a)))
    return f**3*(10+f*(6*f-15))


def pose(a,t):
    lift=ease(t,.3,2.1)-ease(t,3.15,4.95)
    p=a.canopy(lift)[0]
    p.update(gear_pose(a,gear(t)))
    p.update(hook(a,t,p))
    p.update(equipment(a,t))
    p.update(controls(a,t))
    return p


def tracks(a):
    rows={}
    for i in range(FPS*DURATION+1):
        for name,m in pose(a,i/FPS).items():
            loc,q,sc=(GL@m@RF).decompose()
            if name=='Chute_Link':
                rows.setdefault((name,'scale'),[]).append(sc)
                continue
            assert all(abs(f-1)<1e-5 for f in sc),(name,sc)
            for path,v in (('translation',loc),('rotation',q)):
                dest=rows.setdefault((name,path),[])
                if path=='rotation':
                    if dest and dest[-1].dot(v)<0: v.negate()
                dest.append(v)
    for name in ('Carcass_Nose','Carcass_Main_L','Carcass_Main_R'):
        def state(t):
            return gear(t).unloaded[name[8:]]
        values=np.array([state(i/FPS) for i in range(FPS*DURATION+1)],dtype='<f4')
        ix=np.nonzero(values[1:]!=values[:-1])[0]
        ix=np.unique(np.r_[0,ix,ix+1,len(values)-1])
        yield name,'weights',np.asarray(ix/FPS,dtype='<f4')[:,None],values[ix,None]
    for (name,path),values in rows.items():
        assert len(values)==FPS*DURATION+1,name
        arr=np.asarray([(q.x,q.y,q.z,q.w) for q in values] if path=='rotation' else values,dtype='<f4')
        if np.abs(arr-arr[0]).max()<2e-7: continue
        changed=np.nonzero(np.any(arr[1:]!=arr[:-1],axis=1))[0]
        ix=np.unique(np.r_[0,changed,changed+1,len(arr)-1])
        yield name,path,np.asarray(ix/FPS,dtype='<f4')[:,None],arr[ix]


def build():
    a=Assembly()
    doc,payload=parked(OUT/'F5E.glb')
    index={n['name']:i for i,n in enumerate(doc['nodes'])}
    clip=dict(name='F-5E 49 | exterior inspection v8',channels=[],samplers=[])
    doc['animations']=[clip]
    clocks={}
    def append(rows):
        attr=dict(componentType=5126,count=len(rows),type={1:'SCALAR',3:'VEC3',4:'VEC4'}[rows.shape[1]],
                  bufferView=len(doc['bufferViews']),min=rows.min(0).tolist(),max=rows.max(0).tolist())
        doc['bufferViews'].append(dict(buffer=0,byteOffset=len(payload),byteLength=rows.nbytes))
        payload.extend(rows.tobytes())
        doc['accessors'].append(attr)
        return len(doc['accessors'])-1
    tally={}
    for name,kind,times,data in tracks(a):
        key=times.tobytes()
        if key not in clocks: clocks[key]=append(times)
        clip['channels'].append(dict(target=dict(node=index[name],path=kind),sampler=len(clip['samplers'])))
        clip['samplers'].append(dict(input=clocks[key],output=append(data),interpolation='LINEAR'))
        tally.setdefault(name,{})[kind]=len(times)
    save(doc,payload,OUT/MOVE)
    print('MOTION',DURATION,FPS,len(clip['channels']),len(tally),digest(OUT/MOVE))
    (OUT/'playback.json').write_text(json.dumps(dict(source=a.sha,parked=digest(OUT/PARK),
           animated=digest(OUT/MOVE),fps=FPS,duration=DURATION,keys=tally),indent=2))


if __name__=='__main__':
    build()
