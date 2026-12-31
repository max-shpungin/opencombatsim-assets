# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Serialize the LOD0 derivative. Preserve untouched accessors bit for bit."""
from model import *
import copy
org=origin*.001
def mesh(doc,raw,k,q,offset,joints=None):
 p,t,n,u=q
 attrs={s:append(doc,raw,w.astype('<f4')) for s,w in [('POSITION',(p-offset)[:,[0,2,1]]),('NORMAL',n[:,[0,2,1]]),('TEXCOORD_0',u)]}
 if joints is not None:
  attrs['JOINTS_0']=append(doc,raw,np.array(joints,'B'))
  attrs['WEIGHTS_0']=append(doc,raw,np.tile(np.array([1.,0,0,0],'<f4'),(len(p),1)))
 return dict(material=0,attributes=attrs,indices=append(doc,raw,t[:,::-1].ravel().astype('<u4' if len(p)>65535 else '<u2')))
def compact(d,b):
 raw=bytearray();acc=[];views=[];meshes=[]
 def use(i):
  a=d['accessors'][i];v=d['bufferViews'][a['bufferView']]
  raw.extend(bytes(-len(raw)%4));j=v.get('byteOffset',0);v2=dict(v,byteOffset=len(raw));raw.extend(b[j:j+v['byteLength']]);views.append(v2);acc.append(dict(a,bufferView=len(views)-1))
  return len(acc)-1
 for n in d['nodes']:
  if 'mesh' not in n:continue
  m=d['meshes'][n['mesh']];n['mesh']=len(meshes);meshes.append(m)
  for p in m['primitives']:
   p['attributes']={k:use(i)for k,i in p['attributes'].items()};p['indices']=use(p['indices'])
 for s in d.get('skins',[]):s['inverseBindMatrices']=use(s['inverseBindMatrices'])
 d.update(accessors=acc,bufferViews=views,meshes=meshes)
 return glb(d,raw)
def build():
 out,ranges=make(True);(D/'exterior_quality').mkdir(exist_ok=True);(D/'exterior_quality/route_checks.json').write_bytes((D/'route_checks.json').read_bytes());d,raw,_=unpack(base_mesh)
 nodes=d['nodes'];idx={n['name']:i for i,n in enumerate(nodes)}
 root=nodes[0];offsets={F:org};extras=[]
 attachments={'LandingGear_Main':top,'Kingpin':carrier,'Wheel':axle,'MainDoor':hinge,'BraceBody':anchor,'Extension':anchor,'DragBrace':lug,'Carriage':shoe,'Shoe':shoe,'DoorJack':jack,'JackRod':eye,'TipDoor':tip}
 # Each accessory is a separate fully rigid joint. The arm and wheel
 # rotate on the pin under the fixed trunnion. Rams are independent.
 for side,g in [('L',-1),('R',1)]:
  M=np.diag([g,1,1])
  main=nodes[idx['LandingGear_Main_'+side]];main['children']=[]
  for k,pt in attachments.items():
   key=k+'_'+side;offsets[key]=M@pt
   if key not in idx:
    idx[key]=len(nodes);nodes.append(dict(name=key,extras=dict(driven_by='LandingGear_Main_'+side)))
   node=nodes[idx[key]]
   parent={'Kingpin':'LandingGear_Main','Wheel':'Kingpin'}.get(k)
   p=nodes[idx[parent+'_'+side]] if parent else root
   if idx[key] not in p.setdefault('children',[]):p['children'].append(idx[key])
   node['translation']=((offsets[key]-(M@attachments[parent] if parent else org))[[0,2,1]]).tolist()
   if k in ['LandingGear_Main','Kingpin']:
    node['extras'].update(ocs_axis=(-(g*M@yaw)[[0,2,1]]).tolist(),ocs_max_deg=throw if k=='LandingGear_Main' else -87)
   if k in ['DragBrace','BraceBody','DoorJack','JackRod','Shoe','Carriage','Extension','Kingpin','Wheel','TipDoor']:
    extras.append(key);node.pop('mesh',None)
   if k=='DragBrace':node['extras'].update(link='telescopic',moving_pin=lug.tolist())
   node['extras']['pose_function']='kin.states.'+k
 for key,q in out.items():
  if key in extras:continue
  node=nodes[idx[key]]
  if key.startswith('SpeedBrake'):offsets[key]=org+V(node['translation'])[[0,2,1]]
  d['meshes'][node['mesh']]['primitives'][0]=mesh(d,raw,key,q,offsets[key])
 bind=[];joints=[]
 for i,k in enumerate(extras):
  m=np.eye(4);m[:3,3]=(org-offsets[k])[[0,2,1]];bind.append(m.T.ravel());joints.extend([[i,0,0,0]]*len(out[k][0]))
 d['skins']=[dict(name='MainGearLinks',joints=[idx[k] for k in extras],skeleton=0,inverseBindMatrices=append(d,raw,V(bind,dtype='<f4')))]
 prim=mesh(d,raw,'MainLinks',combine([out[k] for k in extras]),org,joints)
 root['children'].append(len(nodes));nodes.append(dict(name='MainLinks',skin=0,mesh=len(d['meshes'])))
 d['meshes'].append(dict(name='MainLinks',primitives=[prim]))
 for side in ['L','R']:
  a,b=idx['Wheel_'+side],idx['Kingpin_'+side]
  swap=lambda j:{a:b,b:a}.get(j,j)
  nodes[a],nodes[b]=nodes[b],nodes[a]
  for n in nodes:
   if 'children' in n:n['children']=[swap(i) for i in n['children']]
  d['skins'][0]['joints']=[swap(i)for i in d['skins'][0]['joints']]
 g=D/'mig21bis_lod0.glb';g.write_bytes(compact(d,raw));store('ranges',ranges)
 print('airframe',sha(g),len(g.read_bytes()),len(d['materials']),sum(len(m['primitives'])for m in d['meshes']))
def readout(f,bridge=None):
 raw=f.read_bytes();size=struct.unpack_from('<I',raw,12)[0];doc=json.loads(raw[20:20+size]);blob=bytearray(raw[28+size:]);nodes=doc['nodes']
 def get(i):
  a=doc['accessors'][i];v=doc['bufferViews'][a['bufferView']];return np.frombuffer(blob,dtype={5121:'B',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']],count=a['count']*{'VEC3':3,'VEC4':4,'SCALAR':1,'VEC2':2,'MAT4':16}[a['type']],offset=v.get('byteOffset',0)).copy().reshape(a['count'],-1)
 ref=read(f)[1];ret={k:q for (k,m),q in ref.items() if m==0 and k!='MainLinks'}
 packed=nodes[-1];assert packed['name']=='MainLinks'
 skin=doc['skins'][0];prim=doc['meshes'][packed['mesh']]['primitives'][0];attrs=prim['attributes']
 j=get(attrs['JOINTS_0'])[:,0];assert (get(attrs['WEIGHTS_0'])==[1,0,0,0]).all()
 p,t,n,u=ref['MainLinks',0]
 assert not np.any(np.ptp(j[t],axis=1))
 offsets={0:org}
 def visit(i):
  for z in nodes[i].get('children',[]):
   offsets[z]=offsets[i]+V(nodes[z].get('translation',[0.,0.,0.]))[[0,2,1]];visit(z)
 visit(0)
 for ix,(node,inv) in enumerate(zip(skin['joints'],get(skin['inverseBindMatrices']))):
  assert np.max(abs(offsets[node]-org+inv[[12,14,13]]))<1e-6
  sub=t[j[t[:,0]]==ix];v,b=np.unique(sub.ravel(),return_inverse=True)
  key=nodes[node]['name'];q=[p[v],b.reshape(-1,3),n[v],u[v]];ret[key]=q
  if bridge:
   nodes[node]['mesh']=len(doc['meshes']);doc['meshes'].append(dict(name=key,primitives=[mesh(doc,blob,key,q,offsets[node])]))
 if bridge:
  doc.pop('skins');nodes.pop();nodes[0]['children'].remove(len(nodes))
  bridge.write_bytes(compact(doc,blob));check=read(bridge)[1]
  max_error=0
  for k,(p,t,n,u) in ret.items():
   v,i,h,uv=check[k,0]
   assert (t==i).all() and (n==h).all() and (u==uv).all()
   max_error=max(max_error,np.max(abs(p-v)))
  assert max_error<1e-6
  print('Bridge max error (m)',max_error)
  store('bridge',dict(native=sha(f),bridge=sha(bridge),max_error_m=max_error,triangle_count=sum(len(q[1])for q in ret.values()),joints=[nodes[j]['name'] for j in skin['joints']]))
 return ret

if __name__=='__main__':
 W.mkdir(exist_ok=True,parents=True)
 build()
 readout(D/'mig21bis_lod0.glb',W/'rigid.glb')
