# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Standalone GLB checks. Reuse the P-11 F-2 jig's bearing limits without mounting the grip."""
from pathlib import Path
import sys
import struct
import hashlib
import json
import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent/'p11_f5f_rear_station_assembled_2seat'), str(HERE)]
from hotas_checks import bearing_points
from trim_checks import bvh, turn
from master import COPY, SPEC

draft = '--draft' in sys.argv
root = HERE/'_renders' if draft else HERE
raw = (root/'b8_grip.glb').read_bytes()
magic,version,size,length,chunk = struct.unpack_from('<4sIII4s',raw)
assert (magic,version,size,chunk)==(b'glTF',2,len(raw),b'JSON')
doc = json.loads(raw[20:20+length])
assert doc['asset']['copyright']==COPY
assert len(doc['materials'])==1 and not doc['materials'][0]['doubleSided']
assert len(doc['textures'])==len(doc['images'])==3
assert doc['buffers']==[dict(byteLength=len(raw)-28-length)]
if not draft:
    assert raw==(HERE/'_renders/b8_grip.glb').read_bytes(), 'Compare two clean builds'

def read(k):
    a = doc['accessors'][k]
    view = doc['bufferViews'][a['bufferView']]
    w = {'VEC3':3,'SCALAR':1,'VEC2':2}[a['type']]
    dtype = {5123:'<u2',5126:'<f4'}[a['componentType']]
    offset = 28+length+view['byteOffset']
    buf = np.frombuffer(raw,dtype,w*a['count'],offset).reshape(-1,w)
    assert buf.nbytes==view['byteLength'] and np.isfinite(buf).all()
    return buf.astype(float) if w>1 else buf[:,0]

parts,origins,meta = {},{},{}
nodes = doc['nodes']
with (HERE.parent/'f5f_cockpit_polish/f5f_2seat.glb').open('rb') as f:
    f.seek(12)
    n = struct.unpack('<I4s',f.read(8))[0]
    contract = {node['name']:node.get('extras') for node in json.loads(f.read(n))['nodes']}

def visit(idx,origin):
    node = nodes[idx]
    key = node['name'].removeprefix('B8_')
    pivot = origin + 1000*np.asarray(node.get('translation',[0.,0.,0.]))
    origins[key] = pivot
    if key!='mould':
        meta[key] = node['extras']
        assert meta[key]==contract[key+'_Front']
        rear = dict(meta[key],ocs_control_id='rear_'+key,ocs_seat_id=1)
        if key=='stick_trigger':
            rear.update(ocs_inoperative=True,ocs_trigger_status='INOPERATIVE')
        assert rear==contract[key+'_Rear']
    if 'mesh' in node:
        a, = doc['meshes'][node['mesh']]['primitives']
        p, n, uv = (read(a['attributes'][k]) for k in ('POSITION','NORMAL','TEXCOORD_0'))
        assert np.max(abs(np.linalg.norm(n,axis=1)-1))<1e-5 and uv.min()>=0 and uv.max()<=1
        i = read(a['indices']).reshape(-1,3)
        tri = p[i]*1000+pivot
        normal = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        assert np.min(np.linalg.norm(normal,axis=1))>1.e-6
        assert np.min((normal[:,None,:]*n[i]).sum(-1))>0, key
        assert np.min(abs(np.linalg.det(uv[i[:,1:]]-uv[i[:,:1]])))>1.e-12
        parts[key] = tri
    for child in node.get('children',[]):
        visit(child,pivot)

visit(0,np.zeros(3))
assert len(meta)==6 and set(parts)==set(meta)-{'trim_pitch'}|{'mould'}
assert np.allclose(origins['trim_roll'],origins['trim_pitch'])
xyz = np.concatenate(list(parts.values()))
assert abs(xyz[:,:,1].max()-SPEC['overall_height_mm'])<.01 and xyz[:,:,1].min()==0
result = dict(sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),triangles=len(xyz),
              bounds_gltf_mm=np.round([xyz.min((0,1)),xyz.max((0,1))],4).tolist(),
              contacts={})
print(result,flush=True)
shell = parts.pop('mould')
tilt = np.array([0.,.88372,.468])
tilt /= np.linalg.norm(tilt)
for key,tri in parts.items():
    o = origins[key]
    mount = bvh(shell-o)
    others = bvh(np.concatenate([p for k,p in parts.items() if k!=key])-o)
    if key=='trim_roll':
        poses = [(turn(0,a)@turn(2,b)) for a in np.linspace(-7,7,17) for b in np.linspace(7,-7,17)]
    elif key in ('stick_trigger','radar_search'):
        poses = [turn(0,a) for a in (np.linspace(0,-8,17) if key=='stick_trigger' else np.linspace(-13,13,27))]
    else:
        stroke = 1000*np.array(meta[key]['ocs_travel_m'])
        poses = [np.eye(4) for _ in range(27 if key=='weapon_release' else 17)]
        for pos,t in zip(poses,np.linspace(0,1,len(poses))):
            pos[:3,3] = t*stroke
    contacts,points = [],[]
    for pos in poses:
        moved = (tri-o)@pos[:3,:3].T+pos[:3,3]
        tree = bvh(moved)
        assert not tree.overlap(others), key
        hits = tree.overlap(mount)
        if not hits:
            raise ValueError(f'{key} unseated')
        q = bearing_points(moved,shell-o,hits)
        points.append(q)
        if key=='stick_trigger':
            pin = (np.linalg.norm(q[:,1:],axis=1)<1.66)&(abs(q[:,0])<6)
            contacts.append(pin.any() and (~pin).any())
    q = np.concatenate(points)
    x,y,z = q.T
    r = np.linalg.norm(q,axis=1).max()
    ok = {'trim_roll':abs(q@tilt).max()<1.4 and r<12.7,
          'weapon_release': y.max()<0 and r<6,
          'stick_trigger': all(contacts) and abs(y).max()<3.5 and r<8,
          'radar_search':abs(y-.5).max()<.001 and np.hypot(x,z).max()<1.8,
          'nosewheel_steering':r<5.2}[key]
    result['contacts'][key] = dict(poses=len(poses),max_radius_mm=round(float(r),5),seated=bool(ok))
    print(key,ok,'r',round(r,4),q.min(0).round(3),q.max(0).round(3),'tilt',round(abs(q@tilt).max(),4),flush=True)
assert all(v['seated'] for v in result['contacts'].values())
(root/'isolated_checks.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
