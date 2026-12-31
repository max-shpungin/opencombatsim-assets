# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Restore the bearing chain in the generated reductions and bind the five empty rails."""
from model import *
grey=V([.693,.963])
alloy=V([.385,.96435])
def cut(q,indices):
 p,t,n,u=q
 v,j=np.unique(np.delete(t,indices,axis=0).ravel(),return_inverse=True)
 return [p[v],j.reshape(-1,3),n[v],u[v]]
def journal(x0,x1,r,count,paint,end=False):
 q=rod(H(x0,12.212,1.649),H(x1,12.212,1.649),r,paint,count)
 return cut(q,np.arange(2*count,3*count-2 if end else 4*count-4))
def fairing():
 # The loading face is perpendicular to the existing stabilator pivot.
 sections=[]
 for y,x,r in [(10.685,.539,.011),(10.916,.570,.064),(11.474,.573,.087),(12.133,.573,.071),(12.256,.573,.061),(12.310,.516,.035)]:
  inner=np.interp(y,[10.68,11.47,12.31],[.494,.446,.411])
  sections.append(V([[inner,y,1.649-r],[x-.026,y,1.649-r],[x,y,1.649-r*.66],
                     [x,y,1.649+r*.66],[x-.026,y,1.649+r],[inner,y,1.649+r]]))
 parts=[quad(sections[0],-Y,grey),quad(sections[-1],Y,grey)]
 for a,b in zip(sections,sections[1:]):
  for j,d in enumerate([-Z,X-Z,X,X+Z,Z]):
   parts.append(quad([a[j],a[j+1],b[j+1],b[j]],d,grey))
 return combine(parts)
def middle():
 # Remove the buried inner side only. A changing section meets the inlet taper.
 q=V([[.413,10.708,1.649],[.555,10.708,1.649],[.409,12.303,1.569],[.409,12.303,1.729],
      [.565,12.303,1.592],[.565,12.303,1.706],[.571,11.29,1.569],[.571,11.29,1.729]])
 return combine([quad(q[idx],direction,grey) for idx,direction in [
 ([0,1,6],-Z),([0,1,7],Z),([1,6,7],X),([6,7,5,4],X),
 ([0,6,4,2],-Z),([0,7,5,3],Z),([2,3,5,4],Y)]])
def far(a):
 # The folded 547 m bearing meets a closed face on the separately moving foil.
 v=V([[.413,10.748,1.649],[.534,10.748,1.649],[.401,12.236,1.572],[.401,12.236,1.726],
      [.5875,12.236,1.625],[.5875,12.236,1.673]])
 return combine([quad(v[ids],d,grey)for ids,d in [([0,1,4,2],-Z),([0,1,5,3],Z),([1,4,5],X),([2,3,5,4],Y)]])
def rebuild_rails(q,i):
 p,t,n,u=q
 if i==1:
  for j in range(5):
   ids=t[13647+120*j:13655+120*j]
   v=np.unique(ids)
   assert len(v)==9 and np.ptp(p[v,2])<.000001 and np.all(n[v,2]<-.9999)
   u[v]=V([.817,.964])+(p[v,:2]-p[v,:2].mean(0))*.009
  # The five mating top caps are buried. Retain the outer ring and
  # retriangulate two planar fans with their original affine UVs.
  omitted=[];fixed=[]
  for j in range(5):
   for lower in [0,8]:
    start=13647+120*j+lower
    tri=t[start:start+8]
    omitted.extend(range(start,start+8))
    edge=tri[:,1]
    assert len(np.unique(edge))==8
    a,b,c=p[edge[:3]]
    if np.cross(b-a,c-a)@n[edge[0]]<0:edge=edge[::-1]
    fixed.append([p[edge],V([[0,k,k+1]for k in range(1,7)]),n[edge],u[edge]])
  return combine([cut(q,omitted),*fixed])
 if i==2:
  # Lower attachment bars have five-sided sections duplicated on the inside
  # of the cheek. Reduce the buried end of the sloping cheek to a four fan.
  remove=[];items=[]
  for j in range(5):
   offset=1658+80*j
   ids=np.arange(offset+52,offset+60)
   remove.extend(ids)
   # The sloping cheek ends under the wing or inside the lower fuselage.
   assert np.min(p[t[ids]][:,:,2])>(.999 if j==2 else 1.440)
   for k in [60,70]:
    start=offset+k
    rings=p[t[start:start+10]].reshape(-1,3)
    c=(rings.min(0)+rings.max(0))*.5
    axis=H(np.ptp(rings[:,0])*.5,0,0)
    assert .081<axis[0]<.087
    items.append(jointed_bar(c,axis))
    remove.extend(range(start,start+10))
  return combine([cut(q,remove),*items])
 # Retrace the uninterrupted upper panel above each well with the boundary
 # vertices of the same panel. Preserve the original lower openings in full.
 items=[];remove=[]
 for start,sign in [(411,1),(469,-1)]:
  remove.extend(range(start,start+12))
  ids=np.unique(t[start:start+12]);points=p[ids]
  perimeter=[]
  for x,y in [(.49,5.097),(1.99,6.3),(1.99,6.881),(1.99,8.042),(.49,8.418)]:
   j=np.argmin(np.linalg.norm(points[:,:2]-[x*sign,y],axis=1))
   perimeter.append(ids[j])
  v=V(perimeter)
  items.append([p[v],V([[0,1,2],[0,2,3],[0,3,4]])[:,::sign],n[v],u[v]])
 # The nozzle backing was a nearly coincident inner fan. Use the exact outer
 # polygon, remove the 2 mm hole and keep the projected boundary.
 remove.extend(range(158,168))
 ring=np.unique(p[t[158:168].ravel()],axis=0)
 ring=ring[ring[:,1]>12.35];ring=ring[np.unique(np.round(ring,5),axis=0,return_index=True)[1]];assert len(ring)==6
 ring=ring[np.argsort(np.arctan2(ring[:,2]-1.6,ring[:,0]))]
 items.append(quad(ring,Y,u[t[160]].mean(0)))
 # Use the two halves of each dark mounting surface in lieu of a lone face
 # on the transverse bar at the last level, below a single pixel at 547 m.
 for k in [172,180,188,195,203]:
  x=p[t[k],0].min()+.044;y=p[t[k],1].min()-.100;z=p[t[k],2].mean()
  remove.extend([k,k+1])
  items.append(quad([[x-.040,y,z],[x+.040,y,z],[x+.040,y+1.09,z],[x-.040,y+1.09,z]],-Z,alloy))
 return combine([cut(q,remove),*items])
def jointed_bar(c,axis):
 q=rod(c-axis,c+axis,.015,alloy,3)
 return cut(q,np.arange(6,8))
def return_edge(q,i):
 # The port camera looks into the rear wall at near-tangent incidence.
 # Trace actual shell stations instead of spanning their concavity.
 p,t,n,u=q
 r=p[t]
 walls=(abs(r[:,:,1]-7.49).max(1)<.000002)&(r[:,:,0].mean(1)<0)&(r[:,:,0].min(1)>-.6)&(r[:,:,2].max(1)>1.78)
 assert walls.sum()==(2 if i==3 else 3), np.where(walls)[0]
 def at(x,z):
  pt=H(-x,7.49,z);index=np.argmin(np.linalg.norm(p-pt,axis=1))
  assert np.linalg.norm(p[index]-pt)<.002
  return p[index]
 shape=[at(.063,1.79),at(.576,1.79)]
 if i==1:
  shape+=[at(x,z)for x,z in [(.601,1.458),(.573,1.355),(.528,1.259),(.467,1.172),(.392,1.097),(.305,1.036),(.209,.991)]]
 elif i==2:shape+=[at(.580,1.376),at(.493,1.206),at(.358,1.071),at(.353,1.068),at(.188,.984)]
 else:
  # Extend the outside top corner behind the fuselage. The jamb now
  # follows the same slope as the skin from .528 to .610.
  outer=at(.610,1.564)
  lip=at(.528,1.259)
  shape[1]=lip+(outer-lip)*(1.790-lip[2])/(outer[2]-lip[2])
  shape+=[lip,at(.305,1.036)]
 shape.append(at(.179,.986))
 repl=[quad(shape,-Y,primer)]
 if i==3:
  # Merge two slivers sharing an edge at the lower port well.
  v=at(.857,1.475)
  seam=np.where((abs(r[:,:,1]-7.409)<1.e-6).sum(1)==2)[0]
  seam=[k for k in seam if np.any(np.linalg.norm(r[k]-v,axis=1)<1.e-5) and r[k,:,0].min()>-1.1]
  assert len(seam)==2,seam
  walls[seam]=True
  L=np.unique(t[seam])
  for x in [.621,1.008]:
   q0=L[np.argmin(abs(p[L,0]+x))]
   assert abs(p[q0,0]+x)<.001
   if x<.8:a=p[q0]
   else:b=p[q0]
  repl.append(quad([a,v,b],-Z,u[t[seam[0]]].mean(0)))
 return combine([cut(q,np.where(walls)[0]),*repl])
def apply(a,i):
 base=return_edge(rebuild_rails(a[F,0],i),i)
 from rudder import fit
 a[F,0]=base
 fixed=[base,*fit(a,i)]
 for k,h in [('R',1),('L',-1)]:
  key='Stabilator_'+k,0
  mirror=np.diag([h,1.,1.])
  q=affine(a[key],mirror)
  if i==1:q=cut(q,np.arange(196,228))
  p,t,n,u=q
  root=p[:,0]<.621
  assert abs(p[root,0].mean()-.61984)<1e-6
  p[root,0]=.586
  if i==1:
   seat=combine([fairing(),journal(.526,.579,.045,8,alloy,True)])
   q=combine([q,journal(.575,.601,.033,8,alloy)])
  elif i==2:
   seat=combine([middle(),journal(.528,.579,.046,5,alloy,True)])
   q=combine([q,journal(.575,.601,.032,3,alloy)])
  else:
   seat=far(a)
   front=root&(p[:,1]<11.)
   p[front,2]=1.649
   cap=np.unique(p[root],axis=0);cap=cap[np.argsort(np.arctan2(cap[:,2]-1.649,cap[:,1]-11.755))]
   q=combine([q,quad(cap,-X,grey)])
  a[key]=affine(q,mirror)
  fixed.append(affine(seat,mirror))
 a[F,0]=combine(fixed)
