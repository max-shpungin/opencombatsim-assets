# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Form the original liner and inner pressings behind the three retained leaves."""
from kin import *
def relief(bins,doc,data,src,add,piece,quad,rod,primer,steel,blue):
 # Sighted on bis M03 M11 M20. Shape of the pressings inferred from
 # the Sidharta F-13 family closeups. No extra actuator or holes.
 for key in ('SpeedBrake_L','SpeedBrake_R','SpeedBrake_Aft'):
  aft=key.endswith('Aft')
  node=next(n for n in doc['nodes'] if n['name']==key)
  axis=V(node['extras']['ocs_axis'])[[0,2,1]]
  ctr=H(0,7,1.55)+V(node['translation'])[[0,2,1]]
  radial=np.cross(Y,axis)
  T=V([axis,Y,radial])
  def shade(q,ids,swatch=None):
   p,t,n,u=q
   a,b,c=p[t].transpose(1,0,2)
   face=unit(np.cross(b-a,c-a));norm=np.zeros_like(p)
   for j in range(3):np.add.at(norm,t[:,j],face)
   n[ids]=unit(norm[ids])
   if swatch is not None:
    u[ids]=((p[ids]-ctr)@T[:2].T-[0,.33])*.004+swatch
  # Cut an opening in the buried hull directly below the seat.
  for idx,(label,q) in enumerate(bins['Shell_fixed']):
   if label not in ('outer_panels.barrel_strips.265','shell'):continue
   p,t,n,u=q; local=(p-ctr)@T.T
   limits=[(0,-.124,1),(0,.124,-1),(1,.0212,1),(1,.666 if aft else .787,-1),(2,-.06,1),(2,.06,-1)]
   mask=np.ones(len(t),bool)
   for dim,start,sgn in limits:mask&=(((local[t,dim]-start)*sgn)>1.e-8).any(1)
   if not mask.any():continue
   v=np.column_stack([local,n,u]);lists=[v];faces=[t[~mask]];j=len(p)
   for face in t[mask]:
    loop=v[face]
    for dim,start,sgn in limits:
     inside=[];outside=[]
     for k,a in enumerate(loop):
      b=loop[k-1];x=sgn*(a[dim]-start);y=sgn*(b[dim]-start)
      if x*y<0:
       pt=(a*y-b*x)/(y-x);outside.append(pt);inside.append(pt)
      if x>=0:inside.append(a)
      if x<=0:outside.append(a)
     if len(outside)>=3:
      z=V(outside)
      for k in range(1,len(z)-1):
       a,b,c=z[[0,k,k+1],:3]
       if np.linalg.norm(np.cross(b-a,c-a))>1.e-8:faces.append(V([[j,j+k,j+k+1]]))
      lists.append(z);j+=len(z)
     loop=inside
     if len(loop)<3:break
   ix,r=np.unique(np.vstack(faces),return_inverse=True)
   v=np.vstack(lists)[ix]
   pts=v[:,:3]@T+ctr
   pts[ix<len(p)]=p[ix[ix<len(p)]]
   bins['Shell_fixed'][idx]=(label,[pts,r.reshape(-1,3),unit(v[:,3:6]),v[:,6:]])
  # A dished carrier runs between the two fixed rolled lands.
  for label,q in bins['Shell_fixed']:
   if label!='fishbed.brakes.1305':continue
   p,t,n,u=q;loc=(p-ctr)@T.T
   if np.linalg.norm(loc.mean(0))>1.:continue
   x,y,z=loc.T
   width=np.clip((.115-abs(x))/.049,0,1)
   middle=(abs(y-(.253 if aft else .409))<.006)
   p-=radial*(((.062 if aft else .069)*width*middle)[:,None])
   shade(q,np.arange(len(p)),primer)
   # A metal cross-pin on the two shoulders of the returned seat.
   # No added driven link. The pin is captured by the curved stamping.
   ypin=.245 if aft else .316
   inner=ctr+Y*ypin-radial*(.036 if aft else .028)
   add('Shell_fixed','brake_seat.pin',rod(inner-.098*axis,inner+.098*axis,.0105,steel,8))
   add('Shell_fixed','brake_seat.center',rod(inner-.032*axis,inner+.032*axis,.017,primer,7))
   for h in (-1,1):
    seat=inner+axis*h*(.072 if aft else .074)
    add('Shell_fixed','brake_seat.boss',rod(seat-.012*axis,seat+.012*axis,.019,blue,6))
  for l,h,s in src[key+'#0']:
   q=piece(key,l,h)
   if l==0:
    p,t,n,u=q;loc=(p-ctr)@T.T
    x,y,z=loc.T
    back=np.unique(t[len(t)//2:])
    width=np.clip((.055-abs(x))/.027,0,1)
    along=np.interp(y,[.03,.08,.251,.41,.46,.85],[0,.002,.021,.014,.003,0])
    if aft:along=np.interp(y,[.03,.075,.252,.32,.44],[0,.005,.011,0,0])*np.clip((.041-abs(x))/.021,0,1)
    dz=width*along
    if not aft:dz[abs(y-.41)<.005]=.022*width[abs(y-.41)<.005]
    if not aft:
     # Terminate the embossing on the third station within the seat.
     # The outer skin, trim row and moving perimeter are untouched.
     aftrow=back[(abs(y[back]-.925)<.003)&(abs(x[back])<.126)]
     off=np.clip((.124-abs(x[aftrow]))/.067,0,1)*.278
     p[aftrow]-=off[:,None]*(Y+.001*radial)
    p[back]-=radial*dz[back,None]
    shade(q,back)
    # Split the specular return along the narrow shoulders of the
    # pressed metal rather than stretching a reflective gradient.
    ix=np.where((np.arange(len(t))>=len(t)//2)&(abs(x[t].mean(1))<.088)&(y[t].mean(1)<(.26 if aft else .62)))[0]
    if aft:
     ix=np.where((np.arange(len(t))>=len(t)//2)&(abs(x[t].mean(1))<.088)&(y[t].mean(1)<.38))[0]
    v=t[ix].ravel()
    aa,bb,cc=p[t[ix]].transpose(1,0,2)
    returns=unit(np.cross(bb-aa,cc-aa))
    t[ix]=np.arange(len(p),len(p)+len(v)).reshape(-1,3)
    q=[np.vstack([p,p[v]]),t,np.vstack([n,np.repeat(returns,3,axis=0)]),np.vstack([u,u[v]])]
   add(key,s,q)
