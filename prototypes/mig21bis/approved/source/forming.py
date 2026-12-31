# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Formed main well routing. Re-turn the final machined rim for each affine run."""
from parts import *
def transform(label):
 h=1 if label.startswith('right') else -1
 eye=np.eye(3)
 if any(k in label for k in ['forward_tube','aft_tube']):return eye,np.zeros(3)
 if 'jack_' in label:return eye,V([-h*85,84,0])
 if any(k in label for k in ['roof_','inner_keeper']):return eye,V([-h*170,377,0])
 M=V([[.52,-h*.39,0],[.48*h,2,0],[0,0,1.]])
 return M,V([h*41,-370,0])-M@V([h*133,-352,0])
def project(label,p):
 a,b=transform(label)
 return a@p+b
def form(q):
 p=q[0];v=((p-origin*.001)[:,[0,2,1]])*1000
 y=np.flatnonzero((np.abs(v[:,0])<1640)&(abs(v[:,2])<502)&(abs(v[:,1])<600))
 registry=json.loads((INPUTS/'routes.json').read_bytes())
 group=registry['groups'][0]
 landmarks=group['landmarks_mm']
 for k,pt in list(landmarks.items()):landmarks[k]=[*project(k,pt[:3]),pt[3]]
 moved=[]
 for end in group['ends']:
  k=end['part'];M,b=transform(k)
  c=V(end['center_mm']);axis=V(end['axis']);r=end['radius_mm']
  o=M@c+b;newM=np.linalg.inv(M)
  basis=axis@newM;scale=np.linalg.norm(basis);normal=basis/scale
  if not np.allclose(M,np.eye(3)):
   d=(v[y]-o)@newM.T
   rim=y[(abs(d@axis)<.002)&(abs(np.linalg.norm(d,axis=1)-r)<.002)]
   off=v[rim]-o
   # Polar decomposition in the original terminal plane.
   u=unit(np.cross(axis,np.eye(3)[np.abs(axis).argmin()]));a=np.stack([u,np.cross(axis,u)],axis=1)
   U,S,Vt=np.linalg.svd(M@a,full_matrices=False)
   coords=unit(off@newM.T@a)
   newr=r*min(S)*.98
   o-=normal*max(0,.42/scale-.34)
   v[rim]=o+coords@(U@Vt).T*newr
   moved.extend(rim.tolist())
   r=float(newr)
  end.update(center_mm=o.tolist(),axis=normal.tolist(),radius_mm=r)
 for k,pt in list(landmarks.items()):
  # Stable source witness moved only at re-turned end rings.
  search=v[y];ix=np.argmin(np.linalg.norm(search-pt[:3],axis=1))
  assert np.linalg.norm(search[ix]-pt[:3])<12,(k,pt,search[ix])
  landmarks[k]=[*search[ix],pt[3]]
 p[y]=v[y][:,[0,2,1]]*.001+origin*.001
 # Refit shading to the actual turned transition and the first
 # stationary ring. Preserve split normals at the end plane.
 t=q[1];n=q[2]
 faces=t[np.isin(t,moved).any(1)]
 near=np.unique(faces);adj=t[np.isin(t,near).any(1)]
 a,b,c=p[adj].transpose(1,0,2)
 fn=unit(np.cross(b-a,c-a));acc=np.zeros_like(p)
 for i in range(3):np.add.at(acc,adj[:,i],fn)
 n[near]=unit(acc[near])
 return registry
