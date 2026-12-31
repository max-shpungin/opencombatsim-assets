# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Canonical links for the external player. World and parent-local spaces."""
from build import *
def quat(m):
 w,x,y,z=0,0,0,0
 tr=np.trace(m)
 if tr>0:
  a=2*math.sqrt(1+tr);w=.25*a;x=(m[2,1]-m[1,2])/a;y=(m[0,2]-m[2,0])/a;z=(m[1,0]-m[0,1])/a
 else:
  i=np.argmax(np.diag(m));j=(i+1)%3;k=(i+2)%3;s=2*math.sqrt(1+m[i,i]-m[j,j]-m[k,k])
  q=np.zeros(3);q[i]=.25*s;q[j]=(m[i,j]+m[j,i])/s;q[k]=(m[i,k]+m[k,i])/s;x,y,z=q;w=(m[k,j]-m[j,k])/s
 return unit(V([x,y,z,w]))
g=D/'mig21bis_lod0.glb'
doc=unpack(g)[0];nodes=doc['nodes']
def rest():
 poses={0:org};parent={}
 def visit(i):
  for z in nodes[i].get('children',[]):
   poses[z]=poses[i]+V(nodes[z].get('translation',[0,0,0]))[[0,2,1]];parent[z]=i;visit(z)
 visit(0)
 return poses,parent
poses,parent=rest()
def solve(f,spin):
 active={}
 for k,(r,v) in states(f,spin).items():
  for side,h in [('R',1),('L',-1)]:
   m=np.diag([h,1,1]);active[k+'_'+side]=(m@r@m,m@v)
 for i,node in enumerate(nodes):
  k=node['name']
  if k not in ['LandingGear_Nose','Wheel_Nose','NoseDoor_L','NoseDoor_R']:continue
  ext=node['extras'];t=max(0,(f-.8)*5) if 'Door' in k else spin if 'Wheel' in k else min(1,f/.8)
  mat=turn(poses[i],R(-V(ext['ocs_axis'])[[0,2,1]],t*ext['ocs_max_deg']))
  active[k]=mul(active['LandingGear_Nose'],mat) if k=='Wheel_Nose' else mat
 return active
def sample(f):
 mat=solve(f,f);T=V([[0,-1,0],[1,0,0],[0,0,1]]);G=np.eye(3)[[0,2,1]]
 actor={};local={}
 for i,node in enumerate(nodes):
  name=node['name']
  if name not in mat:continue
  r,b=mat[name];pt=move(mat[name],poses[i]);actor[name]=[*((T@(pt-org))*100),*quat(T@r)]
  base=nodes[parent[i]]['name'];rp,vp=mat.get(base,(np.eye(3),V([0,0,0])))
  local[name]=[*(G@rp.T@(pt-move((rp,vp),poses[parent[i]]))),*quat(G@rp.T@r@G)]
 return dict(f=f,actors=actor,local=local)
if __name__=='__main__':
 store('kinematics',dict(nodes=nodes,source=sha(g)))
 store('schedule',dict(fps=24,native=sha(g),axes='UE world cm xyzw and glTF parent local metres xyzw',frames=[sample(.5-.5*math.cos(i*math.tau/120)) for i in range(121)]))
