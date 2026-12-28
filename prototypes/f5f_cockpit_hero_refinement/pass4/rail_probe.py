# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Trace the far-forward pad inspection and project its mounting point to the instructor eyes."""
import hashlib
import sys, json, struct, collections, pathlib
from pathlib import Path
b=Path('f5f_2seat.glb').read_bytes()
l=struct.unpack_from('<I',b,12)[0]
d=json.loads(b[20:20+l])
n=d["nodes"]
c={k['extras']['ocs_control_id']:k['extras'] for k in n if 'ocs_control_id' in k.get('extras',{})}
idx={k['extras']['ocs_control_id']:i for i,k in enumerate(n) if 'ocs_control_id' in k.get('extras',{})}
import numpy as np
p={j:i for i,k in enumerate(n) for j in k.get('children',[])}
def mat(i):
 k=n[i]; x,y,z,w=k.get('rotation',[0.,0.,0.,1.]); r=np.array([[1-2*y*y-2*z*z,2*(x*y-w*z),2*(x*z+w*y),0],[2*(x*y+w*z),1-2*x*x-2*z*z,2*(y*z-w*x),0],[2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y),0],[0,0,0,1]])
 r[:3,3]=k.get('translation',[0.,0.,0.]);return (mat(p[i])@r if i in p else r)

assert not any(k.get('matrix') or k.get('scale') for k in n)
result={}
def data(i,t):
 a=d['accessors'][i];v=d['bufferViews'][a['bufferView']];o=28+l+v.get('byteOffset',0)+a.get('byteOffset',0)
 return np.frombuffer(b,dtype={5121:'<u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']],offset=o,count=a['count']*t).reshape(-1,t)
def cast(fname,loc):
 f=json.loads(Path('control_review.json').read_bytes())['run']['frames'][fname]
 eye=np.array(f['eye_rfu_mm'])
 yaw,pitch,fov=np.radians([f['yaw'],f['pitch'],f['hfov']])
 w,h=f['size']
 size=w/(2*np.tan(fov/2))
 side=np.array([np.cos(yaw), -np.sin(yaw), 0])
 fw=np.array([np.sin(yaw)*np.cos(pitch), np.cos(yaw)*np.cos(pitch), np.sin(pitch)])
 up=np.cross(side,fw)
 if isinstance(loc,np.ndarray):
    p0=loc-eye;s=[round(float(v)) for v in (p0@np.array([side,-up]).T*size/(p0@fw)+[w/2,h/2]-.5)]
    if p0@fw<0 or min(s)<0 or s[0]>=w or s[1]>=h: result[fname]=dict(outside=s);return
    loc=[tuple(s)]
    pass
 if not loc:
    ray=fw+(76.5-w/2)/size*side-(530.5-h/2)/size*up
    return eye+ray/np.linalg.norm(ray)*411
 hits={k:[] for k in loc}
 for i,k in enumerate(n):
    if 'mesh' not in k: continue
    m=mat(i)
    for prim in d['meshes'][k['mesh']]['primitives']:
        ps=data(prim['attributes']['POSITION'],3)
        tri=data(prim['indices'],1).reshape(-1,3)
        pts=((ps@m[:3,:3].T+m[:3,3])[:,[0,2,1]]*[1000,-1000,1000]-eye)
        dis=pts@fw
        if dis.max()<0:continue
        x0,y0=loc[0]
        pt=pts@np.array([side,-up]).T*size+[0,0]
        screen=pt/dis[:,None]+[w/2,h/2]
        S=screen[tri]
        inds=(S[:,:,0].min(1)<x0+50)&(S[:,:,0].max(1)>x0-50)&(S[:,:,1].min(1)<y0+50)&(S[:,:,1].max(1)>y0-50)&(dis[tri].max(1)>0)
        if not np.any(inds):continue
        vec=pts[tri[inds]]
        norm=np.cross(vec[:,1]-vec[:,0],vec[:,2]-vec[:,0])
        for x,y in loc:
            ray=fw+(x+.5-w/2)/size*side-(y+.5-h/2)/size*up;ray/=np.linalg.norm(ray)
            signs=np.cross(vec,np.roll(vec,-1,axis=1))@ray
            for j in np.flatnonzero((signs<=0).all(1)|(signs>=0).all(1)):
                distance=(norm[j]@vec[j,0])/(norm[j]@ray)
                if distance>0:hits[(x,y)].append([round(float(distance),2),k['name'],d['materials'][prim['material']]['name'], 'F' if norm[j]@ray<0 else 'B'])
 result[fname]={f'{x},{y}':sorted(hits[(x,y)])[:4] for x,y in loc}

land=cast('probe_day_padCheck1',[])
cast('probe_day_padCheck1',[(76,530),(76,527),(76,525),(76,534),(78,529),(63,530),(88,530),(116,530),(42,530)])
for key in ['monitor','wide','eye','leanL','leanR','eyeR','eyeL']:
 k='study_day_'+key+'1'
 if k in json.loads(Path('control_review.json').read_bytes())['frames']:cast(k,land)

base=json.loads(Path('control_review.json').read_bytes())
prior=json.loads(Path('satin_review.json').read_bytes())
assert base['candidate_sha256']==hashlib.sha256(b).hexdigest()
assert base['frames']['probe_day_padCheck1']==prior['frames']['probe_day_padCheck1']
assert result['probe_day_padCheck1']['76,530'][0][-1]=='B'
for key in ['monitor','wide','eye','leanL','eyeR','eyeL']:
    hits=next(iter(result['study_day_'+key+'1'].values()))
    assert hits[0][-1]=='F' and hits[0][1]=='Pilot_Panels'
out=dict(candidate=base['candidate_sha256'],observation='Small opening in the forward pad diagnostic where the port upright meets the sill. Same PNG as the satin version. The sample hits only a back-facing surface.',method='Exported rest pose, RFU mm and pixel centers. Project a point on the center ray near the neighboring front faces at 411 mm to seated views. Tests one location, not the complete seam.',point_rfu_mm=land.tolist(),columns=['ray_mm','node','material','front_F_or_back_B'],samples=result)
Path('evidence/p4controls/rail_probe.json').write_bytes((json.dumps(out,indent=2)+'\n').encode())
print('Port return sample at six seated positions behind painted front faces. Outside right lean.')
