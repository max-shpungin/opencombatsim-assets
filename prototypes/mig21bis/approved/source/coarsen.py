# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Local quadric endpoint collapses. Restrict to the fixed mesh, avoid changing silhouette extrema."""
import numpy as np
from silhouette import project
import math
def covered(v):
 # Triangles carrying opaque exterior silhouette samples at switch.
 out=[]
 for angle in [0,.62,math.pi/2,math.pi,math.pi-.62]:
  tri=project(v.reshape(-1,3),2,angle).reshape(-1,3,2)
  lo=np.ceil(tri.min(1)-.5).astype(int);size=np.maximum(0,np.floor(tri.max(1)+.5).astype(int)-lo)
  num=size.prod(1);rows=np.repeat(np.arange(len(tri)),num)
  off=np.arange(len(rows))-np.repeat(np.cumsum(num)-num,num);w=size[rows,0]
  x,y=(lo[rows]+np.column_stack([off%w,off//w])).T
  x0,y0=tri[:,0].T
  u,b=(tri[:,1]-tri[:,0]).T;w,h=(tri[:,2]-tri[:,0]).T
  dx=x+.5-x0[rows];dy=y+.5-y0[rows]
  a=h[rows]*dx-w[rows]*dy;d=u[rows]*dy-b[rows]*dx;c=(u*h-b*w)[rows]-a-d
  keep=(a<=0)&(d<=0)&(c<=0)&((a+d+c)<0)
  out.append((rows[keep],x[keep]+1600*y[keep]))
 return out
def reduce_shell(q,drop):
 p,t,n,u=[a.copy() for a in q]
 while True:
  if drop<=0:break
  v,ix=np.unique(np.round(p,6),axis=0,return_inverse=True)
  f=ix[t];a,b,c=v[f].transpose(1,0,2)
  normals=np.cross(b-a,c-a)
  area=np.linalg.norm(normals,axis=1)
  norms=normals/np.maximum(area[:,None],1e-12)
  planes=np.c_[norms,-(norms*a).sum(1)]
  tri=np.zeros((len(v),4,4))
  for j in range(3):
   np.add.at(tri,f[:,j],planes[:,:,None]*planes[:,None,:]*np.maximum(area,.001)[:,None,None])
  edge=np.vstack([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]])
  edge,count=np.unique(np.sort(edge,axis=1),axis=0,return_counts=True)
  x,y=np.vstack([edge,edge[:,::-1]]).T
  a=v[x];b=v[y];delta=np.linalg.norm(b-a,axis=1)
  h=np.c_[b,np.ones(len(b))]
  cost=(h[:,None,:]@tri[x]@h[:,:,None]).ravel()+delta**2*.0001
  boundary=np.zeros(len(v),bool);boundary[edge[count==1].ravel()]=True
  cost[boundary[x]]+=delta[boundary[x]]**2*.005
  cost[np.any((a==v.min(0))|(a==v.max(0)),axis=1)]=1e3
  inner=(abs(a[:,0])<1.8)&(a[:,1]>6.54)&(a[:,1]<7.52)&(a[:,2]<1.72)
  cost[inner]*=.25
  guard=(abs(a[:,0])>1.35)|(a[:,2]>2.55)|((a[:,1]<2.8)&(a[:,2]>1.8))|(a[:,1]>10)
  cost[guard]*=3
  if len(t)<800:
   protected=np.zeros(len(x),bool)
   # For each possible remove->retain edge compare the projected
   # initial and proposed triangles. Lock any lost outline samples.
   inc=[[]for _ in v]
   for z,row in enumerate(f):
    for idx in row:inc[idx].append(z)
   tri=[inc[n0]for n0 in x]
   owners=np.repeat(np.arange(len(x)),[len(k)for k in tri])
   source=f[np.concatenate(tri)]
   target=np.where(source==x[owners,None],y[owners,None],source)
   for before,after in zip(covered(v[source]),covered(v[target])):
    m,pixels=before;n2,a2=after
    z=owners[m]*2000000+pixels;w2=owners[n2]*2000000+a2
    protected[np.setxor1d(z,w2)//2000000]=True
   cost[protected]*=100.
  updated=set();kill=np.zeros(len(t),bool);prev=drop
  for j in np.argsort(cost):
   if x[j]in updated or y[j]in updated:continue
   links=np.flatnonzero((f==x[j]).any(1))
   stay=links[(f[links]!=y[j]).all(1)]
   if len(stay)==0:continue
   vv=v[f[stay]].copy();vv[f[stay]==x[j]]=b[j]
   av,bv,cv=vv.transpose(1,0,2)
   nr=np.cross(bv-av,cv-av)
   if ((nr*norms[stay]).sum(1)<.42*np.linalg.norm(nr,axis=1)+2e-7).any():continue
   p[ix==x[j]]=b[j]
   remove=links[(f[links]==y[j]).any(1)]
   kill[remove]=True
   updated.update(f[links].ravel());drop-=len(remove)
   if drop<=0:break
  assert drop<prev
  t=t[~kill];k,w=np.unique(t.ravel(),return_inverse=True)
  p,n,u=p[k],n[k],u[k];t=w.reshape(-1,3)
 return [p,t,n,u]
