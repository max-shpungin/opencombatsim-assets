# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Assemble the occupied nonshipping preview from the native files."""
from parts import *
import io,math
from PIL import Image
D=ROOT
from movement import clips,commands
def digest(b):return hashlib.sha256(b).hexdigest()
def append(doc,blob,data):
 blob.extend(bytes(-len(blob)%4))
 doc['bufferViews'].append(dict(byteOffset=len(blob),byteLength=len(data),buffer=0))
 blob.extend(data)
 return len(doc['bufferViews'])-1
def embed(doc,blob,folder,limit):
 record={}
 for im in doc['images']:
  key=im.pop('uri')
  path=folder/key
  data=path.read_bytes()
  fmt,_,w,h=struct.unpack_from('<4I',data,12)
  j=max(0,int(math.log2(w//limit)))
  off,length,_=struct.unpack_from('<3Q',data,80+24*j)
  size=(w>>j,h>>j)
  bcn=data[off:off+length]
  if fmt==141:
   a=np.array(Image.frombytes('RGB',size,bcn,'bcn',(5,'BC5')))
   xy=a[:,:,:2].astype(float)/127.5-1
   a[:,:,2]=np.rint(127.5*(1+np.sqrt(np.maximum(0,1-(xy*xy).sum(2)))))
   image=Image.fromarray(a)
  else:
   image=Image.frombytes('RGBA',size,bcn,'bcn',(7,'BC7'))
   if im['name']!='Identity_Color':image=image.convert('RGB')
  out=io.BytesIO();image.save(out,'PNG',compress_level=6)
  png=out.getvalue();im.update(bufferView=append(doc,blob,png),mimeType='image/png')
  record[key]=dict(sha256=sha(path),mip=j,embedded_px=size,png_sha256=digest(png))
 return record
def installed(level,limit):
 f=D/f'mig21bis_lod{level}.glb'; crewfile=D/'crew'/f'pact86_lod{3 if level else 0}.glb'
 doc,blob,_=unpack(f);c,b,_=unpack(crewfile)
 old=bytes(blob)
 meta=embed(doc,blob,D,limit)
 meta.update(embed(c,b,crewfile.parent,limit))
 v=len(doc['bufferViews']);j=len(doc['accessors']);m=len(doc['materials']);msh=len(doc['meshes'])
 offset=len(blob)+(-len(blob)%4)
 blob.extend(bytes(offset-len(blob)));blob.extend(b)
 for view in c['bufferViews']:
  view['byteOffset']=offset+view.get('byteOffset',0)
 for ac in c['accessors']:ac['bufferView']+=v
 for mesh in c['meshes']:
  for p in mesh['primitives']:
   p['indices']+=j;p['material']+=m
   for k in p['attributes']:p['attributes'][k]+=j
 for tex in c['textures']:tex['source']+=len(doc['images'])
 for im in c['images']:im['bufferView']+=v
 for mat in c['materials']:
  for group in (mat,mat['pbrMetallicRoughness']):
   for k,val in group.items():
    if k.endswith('Texture'):val['index']+=len(doc['textures'])
 for k in ['bufferViews','accessors','meshes','textures','images','materials']:doc[k].extend(c[k])
 seat=next(n for n in doc['nodes'] if n['name']=='PilotSocket_0')
 seat['children']=[len(doc['nodes'])]
 c['nodes'][0]['mesh']+=msh
 doc['nodes'].extend(c['nodes'])
 assert blob.startswith(old)
 return doc,blob,dict(aircraft_sha256=sha(f),crew_sha256=sha(crewfile),maps=meta,seat=seat)
def animate(doc,blob):
 def acc(values):
  x=np.asarray(values,'<f4')
  row=dict(bufferView=append(doc,blob,x.tobytes()),componentType=5126,count=len(x))
  if x.ndim==1:row.update(type='SCALAR',min=[float(x[0])],max=[float(x[-1])])
  else:row.update(type='VEC'+str(x.shape[1]))
  doc['accessors'].append(row);return len(doc['accessors'])-1
 ids={n['name']:i for i,n in enumerate(doc['nodes'])}
 doc['animations']=[]
 for clip,count in clips.items():
  if clip=='gear_cycle':
   from channels import add_gear
   schedule=json.loads((D/'schedule.json').read_bytes())
   assert schedule['native']==sha(D/'mig21bis_lod0.glb')
   add_gear(doc,blob,schedule);continue
  anim=dict(name=clip,samplers=[],channels=[])
  doc['animations'].append(anim)
  frames=np.arange(count+1)
  time=acc(frames/24.)
  def channel(k,path,values):
   anim['channels'].append(dict(sampler=len(anim['samplers']),target=dict(node=ids[k],path=path)))
   anim['samplers'].append(dict(input=time,output=acc(values),interpolation='LINEAR'))
  for k in commands(clip,0):
   node=doc['nodes'][ids[k]];ex=node['extras'];a=np.array(ex['ocs_axis'])
   f=np.array([commands(clip,i)[k]for i in frames])
   if k=='ShockCone':
    channel(k,'translation',node['translation']+np.outer(f*ex['ocs_travel_m'],a))
    continue
   r=np.deg2rad(f*ex['ocs_max_deg'])
   channel(k,'rotation',np.c_[np.outer(np.sin(.5*r),a),np.cos(.5*r)])
   if k=='Canopy':
    link=doc['nodes'][ids['HoodStay']]['extras']['passive_link']
    pt=np.array(link['moving_local_m'])
    delta=node['translation']-np.array(link['fixed_local_m'])+np.outer(np.cos(r),pt)+np.outer(np.sin(r),np.cross(a,pt))+np.outer(1-np.cos(r),a*(a@pt))
    d=unit(delta);rot=unit(np.c_[np.cross([1.,0.,0.],d),1+d[:,0]])
    channel('HoodStay','rotation',rot)
    channel('HoodStay','scale',np.c_[np.linalg.norm(delta,axis=1)/link['length_m'],np.ones((len(r),2))])

if __name__ == '__main__':
    doc, blob, _ = installed(0,2048)
    animate(doc,blob)
    data = glb(doc,blob)
    expected = json.loads((ROOT/'review.json').read_bytes())['animated_preview_sha256']
    if digest(data) != expected:
        raise SystemExit('Preview hash mismatch. Check the versions in SOURCES.md.')
    path = ROOT/'_renders/preview/mig21_preview.glb'
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_bytes(data)
    print('Verified',path)
