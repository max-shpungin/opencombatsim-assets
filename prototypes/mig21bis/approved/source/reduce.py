# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Build three reduced installations with rigid joint bindings."""
from schedule import *
from partition import groups
def subset(q,sel):
 p,t,n,u=q
 v,r=np.unique(t[sel].ravel(),return_inverse=True)
 return [p[v],r.reshape(-1,3),n[v],u[v]]
def clip(q,planes):
 p,t,n,u=q;v=np.column_stack([p,n,u])
 sel=np.ones(len(t),bool)
 for axis,value,sign in planes:sel&=((p[t,axis]-value)*sign>1.e-8).any(1)
 result=[subset(q,~sel)]
 for tri in t[sel]:
  loop=v[tri]
  for ax,value,sign in planes:
   inside=[];outside=[]
   for i,a in enumerate(loop):
    b=loop[i-1];x=sign*(a[ax]-value);y=sign*(b[ax]-value)
    if x*y<0:
     pt=(a*y-b*x)/(y-x);outside.append(pt);inside.append(pt)
    if x>=0:inside.append(a)
    if x<=0:outside.append(a)
   if len(outside)>=3:
    z=V(outside);ids=V([[0,i,i+1] for i in range(1,len(z)-1)])
    a,b,c=z[ids,:3].transpose(1,0,2)
    keep=np.linalg.norm(np.cross(b-a,c-a),axis=1)>1e-8
    if keep.any():result.append(subset([z[:,:3],ids,unit(z[:,3:6]),z[:,6:]],keep))
   loop=inside
   if len(loop)<3:break
 return combine(result)
def tube(a,b,r,style,N,cap=False):
 q=rod(a,b,r,style,N)
 return q if cap else subset(q,slice(0,2*N))
def shell(a,i):
 q=a[F,0]
 t=q[1]
 keep=np.ones(len(t),bool)
 for lo,hi in {1:[(2736,3024),(12415,12459)],2:[(1570,1614)],3:[(238,250)]}[i]:keep[lo:hi]=False
 p=q[0]
 # retain the outer low hinge channel, carry the inboard wall to the rail
 edge=(p[:,0]>.31)&(p[:,0]<.33)&(p[:,1]>2.68)&(p[:,1]<3.56)&(abs(p[:,2]-(2.175 if i<3 else 2.16))<.001)
 if i<3:
  p[edge,2]=2.121
  lower=(p[:,0]>.333)&(p[:,0]<.365)&(p[:,1]>2.95)&(p[:,1]<3.51)&(abs(p[:,2]-2.135)<.001)
  p[lower,0]-=.064
  p[lower,2]+=.027
  inner=(p[:,0]>.318)&(p[:,0]<.326)&(p[:,1]>2.69)&(p[:,1]<3.56)&(p[:,2]<2.122)&(p[:,2]>2.12)
  p[inner,0]-=.032
 # Leave the original bevel clear. Turn a separate inboard backing
 # up behind the hinge knuckles rather than lifting the sloped return.
 if i<3:
  a['Canopy',0]=subset(a['Canopy',0],np.r_[0:92,160:240] if i==1 else np.r_[0:48,92:124])
  mirror=data['Canopy',0]
  if i==1:
   fitted=subset(mirror,np.r_[0:954,3126:3190])
  else:
   # Closed, tapered periscope with inset glass above a trapezoidal base.
   paint=V([.016,.965]);foot=[]
   spans=[(2.779,.024,2.591,2.616),(2.925,.079,2.609,2.702),(3.032,.068,2.626,2.721)]
   sections=[V([[-x,y,a],[x,y,a],[x*.83,y,b],[-x*.83,y,b]]) for y,x,a,b in spans]
   for near,far in zip(sections,sections[1:]):
    for j,d in enumerate([-Z,X,Z,-X]):
     m=(j+1)%4
     foot.append(quad([near[j],far[j],far[m],near[m]],d,paint))
   for p0,d in [(sections[0],-Y),(sections[-1],Y)]:foot.append(quad(p0,d,paint))
   lens=sections[-1].copy();lens[:,0]*=.83;lens[:,2]=2.673+(lens[:,2]-2.673)*.76
   foot.append(quad(lens+.001*Y,Y,steel))
   fitted=combine(foot)
  a['Canopy',0]=combine([a['Canopy',0],fitted])
 for lo,hi in {1:[(8895,8943),(10288,10336)],2:[(908,928),(1238,1258)],3:[]}[i]:
  ids=np.unique(t[lo:hi]);p[ids,1]-=.215
 for lo,hi in {1:[],2:[(882,902),(1212,1232)],3:[]}[i]:
  ids=np.unique(t[lo:hi]);p[ids,1]-=.148
 q=subset(q,keep)
 for h in (1,-1):
  q=clip(q,[(1,6.57,1),(1,7.49,-1),(0,h*.19,h),(0,h*.621,-h),(2,1.60,-1),(2,.91,1)])
  q=clip(q,[(1,6.862,1),(1,7.409,-1),(0,h*.448,h),(0,h*1.691,-h),(2,1.531,-1),(2,1.30,1)])
  J=np.diag([h,1,1])
  walls=[]
  def wall(x,n):walls.append(affine(quad(x,n,primer),J))
  wall([[.179,6.57,.986],[.179,7.49,.986],[.063,7.49,1.79],[.063,6.57,1.79]],X)
  wall([[.063,6.57,1.79],[.063,7.49,1.79],[.576,7.49,1.79],[.576,6.57,1.79]],-Z)
  for y,normal in [(6.57,Y),(7.49,-Y)]:
   wall([[.179,y,.986],[.063,y,1.79],[.576,y,1.79],[.597,y,1.42],[.434,y,1.15]],normal)
  q=combine([q,*walls])
 if i==2:
  z=q[0]
  for x in [1.831,2.42]:
   source=np.abs(z[:,0]);ids=(abs(source-x)<.04)&(z[:,2]<1.47)
   z[ids,0]+=np.sign(z[ids,0])*np.sign(source[ids]-x)*.013
 edgept=H(.292,2.695,2.118)
 contour=[edgept,edgept+.83*Y,H(.292,3.537,2.214),H(.292,2.707,2.214)]
 q=combine([q,quad(contour,X,steel),quad(V(contour)-.003*X,-X,steel)])
 if i<3:
  # Folded moving skirt. The two fixed inboard brackets cant toward
  # the backing rail to leave the hinge travel free.
  rail=[]
  skirt=[]
  for y in [2.707,3.54]:
   rail.append(V([[.386,y,2.156],[.39,y,2.156],[.39,y,2.205],[.386,y,2.205]]))
  paint=V([.016,.965])
  for j,d in enumerate([-Z,X,Z,-X]):
   r=rail[0];b=rail[1];l=(j+1)%4
   skirt.append(quad([r[j],b[j],b[l],r[l]],d,paint))
  a['Canopy',0]=combine([a['Canopy',0],*skirt,quad(r,-Y,paint),quad(b,Y,paint)])
 a[F,0]=q
def buildgear(a,i):
 def lod(*c):return c[i-1]
 for s,h in (('R',1),('L',-1)):
  J=np.diag([h,1,1]);leg='LandingGear_Main';main=a[leg+'_'+s,0]
  def setpart(k,*items):a[k+'_'+s,0]=affine(combine(list(items)),J)
  def piece(l,r):return affine(subset(main,slice(l,r)),J)
  def bar(a,b,r,style=primer):
   if i<3:return tube(a,b,r,style,lod(7,3,3))
   perp=unit(np.cross(b-a,unit(X+Y*.5+Z*.54)))*r
   axis=unit(np.cross(perp,b-a))
   return combine([quad([a-perp,a+perp,b],axis,style),quad([a-perp-.001*axis,a+perp-.001*axis,b-.001*axis],-axis,style)])
  # Corresponding pass 1 telescoping upper oleo and blister remain rigid.
  panels=[piece(*lod((244,272),(28,40),(16,20)))]
  if i==1:
   tags=json.loads((D/'ranges.json').read_bytes())[leg+'_R#0']
   use=np.concatenate([np.arange(l,r)for l,r,label in tags if label.startswith(('rail.housing','rail.end','leg_fairing.return','pivot.pin','brake.feed'))])
   panels.append(subset(readout(D/'mig21bis_lod0.glb')[leg+'_R'],use))
  if i<3:panels+=[piece(*lod((352,424),(60,84)))]
  boot=piece(*lod((272,296),(94,106),(26,32)))
  boot[0][:,0]+=.043
  setpart('Shoe',boot,bar(shoe,H(1.740,7.133,.472),.009))
  setpart('Carriage',bar(shoe,H(1.677,6.968,.753),.012))
  upper=piece(0,lod(104,16,8))
  if i>1:
   upper[0][:,2]=np.maximum(upper[0][:,2],.565)
   upper[0][:,0]=np.maximum(upper[0][:,0],np.interp(upper[0][:,2],[.565,1.45],[1.46,1.48]))
  if i==1:
   z=upper[0]
   z[:,0]-=.007*np.clip((1.55-z[:,0])/.07,0,1)*np.clip((z[:,2]-.61)/.12,0,1)
   panels.append(rod(top-.091*yaw,top+.119*yaw,.066,steel,8))
   panels.append(bar(H(1.465,7.135,.674),H(1.461,7.084,1.10),.009,steel))
  setpart(leg,upper,bar(carrier,H(1.516,7.215,.59),.053,silver),
          bar(lug,H(1.53,7.185,1.06),.018),bar(H(1.677,6.968,.706),H(1.677,6.968,1.126),.012,steel),
          bar(H(1.63,6.968,.706),H(1.679,6.968,.706),.011),*panels)
  if i==2:
   z=a[leg+'_'+s,0][0]
   z[:,0]+=h*np.interp(z[:,2],[.4,.6,1.45],[0,-.001,0])
   z[(abs(z[:,0])>1.65),0]-=.009*h
  boss=rod(H(1.451,7.26,.33),H(1.559,7.26,.33),.084,steel,10 if i==1 else 6) if i<3 else bar(H(1.448,7.26,.33),spindle,.072,steel)
  setpart('Kingpin',bar(spindle,carrier,.056 if i==1 else .054),boss)
  for k,l,b,e,r,depth,length in [('BraceBody','DragBrace',anchor,lug,.031,.365,.341),('DoorJack','JackRod',jack,eye,.019,.447,.438)]:
   d=unit(e-b)
   if k=='BraceBody':setpart('Extension',tube(b+.322*d,b+.643*d,.019,steel,7 if i==1 else 3))
   setpart(k,bar(b,b+depth*d,r))
   setpart(l,bar(e,e-length*d,r*(.40 if i==1 else .64),silver))
  # Recreate the two-sided leaf from the LOD0 neutral sheet in the open pose.
  b=a['MainDoor_'+s,0];b=affine(subset(b,slice(0,lod(60,60,14))),J);p,t,n,uv=b
  c=hinge-H(.61*math.sin(math.radians(278)),0,.61*math.cos(math.radians(278)))
  v=(p-c)*V([1,0,1]);g=unit(v);theta=np.arctan2(g[:,2],-g[:,0])
  p+=np.interp(theta,[-1,-.78,-.55,-.22,.05,.14],[0,.019,.034,.034,.006,0])[:,None]*g
  p+=np.cross(Y,g)*np.interp(theta,[-1.,-.895,-.807,.14],[.022,.016,0,0])[:,None]
  p[:,1]=np.clip(p[:,1],6.575,7.485)
  if i==3:
   p[:,0]-=.012
   p[:,2]-=.014
  p[:,2]+=np.interp(p[:,2],[.4,.48,.57],[.028,.012,0])


  if i==3:
   p[:,0]-=np.interp(p[:,2],[.45,.54,.69],[.018,.014,0])
  if i>1:p[:,0]-=np.interp(p[:,2],[.74,.84,1.0],[0,.005,.006])
  setpart('MainDoor',b,bar(eye,H(.188,6.615,.778),.014))
  cap=V([[1.447,7.358,1.385],[1.568,6.977,1.38],[1.695,6.928,1.432],[1.695,7.393,1.432]])
  angle=R(Y,-77)
  setpart('TipDoor',*[affine(quad(cap+t,d,style),angle,tip-angle@tip) for t,d,style in [(0,-Z,blue),(.006*Z,Z,primer)]])
  if i==1:
   tipq=subset(readout(D/'mig21bis_lod0.glb')['TipDoor_R'],slice(0,32))
   openp=move(states(1)['TipDoor'],tipq[0])
   tipq[0][abs(openp[:,0]-1.514)<.001]+=.005*(angle@X)
   setpart('TipDoor',tipq)
def controls(a,i):
 for s,h in (('R',1),('L',-1)):
  for key,delta in [('Aileron',.02),('Flap',.009)]:
   p=a[key+'_'+s,0][0]
   x=abs(p[:,0]);y=p[:,1]
   y+=delta*np.clip((9.24-y)/.4,0,1)
  p=a['Stabilator_'+s,0][0]
  p[:,0]+=h*np.maximum(.0,(.626-abs(p[:,0]))*.96)
  p=a['SpeedBrake_'+s,0][0]
  if i>1:p+=lodval[i]*H(h*.71,0,-.704)
 p=a['Rudder',0][0]
 if i<3:
  if i==1:p[:,1]+=.017+.035*np.clip((3.78-p[:,2])/1.38,0,1)
  p[:,2]=np.interp(p[:,2],[2.372,3.929],[2.393,3.918])
  if i==2:p[:,1]+=.046*np.clip((3.78-p[:,2])/1.38,0,1)
 aft=a['SpeedBrake_Aft',0]
 aft[0][:,2]-=[0,0,.005,.057][i]
 # Ventral fin extends through the centre relief.
 a['SpeedBrake_Aft',0]=clip(aft,[(0,-.041,1),(0,.041,-1),(1,8.743,1)])
 if i>1:
  for key in ('Wheel_L','Wheel_R','Wheel_Nose'):
   if i==2:
    q=a[key,0];p,t,n,u=q
    # Replace the two recessed wheel centre discs with flat polygon caps.
    c=(p.max(0)+p.min(0))/2;rad=np.ptp(p[:,2])/2
    drops=[]
    for sign in [-1,1]:
     ring=c+sign*np.ptp(p[:,0])*.434*X+rad*.78*V([Y*math.cos(t)+Z*math.sin(t)for t in np.arange(8)*math.pi/4])
     drops.append(quad(ring,sign*X,u[t[169]].mean(0)))
    a[key,0]=combine([subset(q,slice(0,168)),*drops])
 # Place the fork straps outside the tyre sidewall and offset the pivot
 # journals. Retain the nominal spindle line.
 q=a['LandingGear_Nose',0];p,t,n,u=q
 l,r=[None,(168,232),(32,56),(16,32)][i]
 ix=np.unique(t[l:r]);p[ix,0]=np.sign(p[ix,0])*((.12 if i==2 else .113)+(abs(p[ix,0])-.094)*.45)
 # Seat the axle ends inside the recesses of the simplified hub.
 if i<=2:
  j,k=((232,276) if i==1 else (16,32))
  q=subset(q,np.r_[0:j,k:len(t)])
  hubs=[]
  for h in (-1,1):
   hubs.append(tube(H(h*(.1002 if i==1 else .0785),2.55,.25),H(h*.127,2.55,.25),.032,silver,5 if i==1 else 3))
  a['LandingGear_Nose',0]=combine([q,*hubs])
 else:a['LandingGear_Nose',0]=subset(q,np.r_[0:8,16:32])

lodval=[0,0,.021,.041]
def serialize(a,i,bridge=False):
 d=json.loads((INPUTS/f'reduction{i}.json').read_bytes())['layout']
 d.update(nodes=copy.deepcopy(nodes[:-1]),meshes=[],accessors=[],bufferViews=[],skins=[])
 ns=d['nodes'];ns[0]['children'].remove(len(ns))
 idx={n['name']:j for j,n in enumerate(ns)}
 for n in ns:n.pop('mesh',None)
 b=bytearray();packed=defaultdict(list)
 for (k,m),q in a.items():
  j=idx[k];n=ns[j]
  if not bridge and (k!=F or i==3):
   packed[m].append((j,q));continue
  if 'mesh'not in n:n['mesh']=len(d['meshes']);d['meshes'].append(dict(name=k,primitives=[]))
  d['meshes'][n['mesh']]['primitives'].append(dict(mesh(d,b,k,q,poses[j]),material=m))
 if packed:
  joints=sorted(set(j for items in packed.values() for j,q in items))
  ib=np.tile(np.eye(4),(len(joints),1,1))
  for j,k in enumerate(joints):ib[j,3,:3]=(org-poses[k])[[0,2,1]]
  d['skins']=[dict(name='Rigid',joints=joints,skeleton=0,inverseBindMatrices=append(d,b,ib.reshape(-1,16).astype('<f4')))]
  ns[0]['children'].append(len(ns));ns.append(dict(name='Rigid_batch',mesh=len(d['meshes']),skin=0))
  ps=[]
  for m,items in packed.items():
   tags=[[joints.index(j),0,0,0]for j,q in items for _ in q[0]]
   ps.append(dict(mesh(d,b,'Rigid_batch',combine([q for j,q in items]),org,tags),material=m))
  d['meshes'].append(dict(name='Rigid_batch',primitives=ps))
 else:d.pop('skins')
 out=W/f'rigid{i}.glb' if bridge else D/f'mig21bis_lod{i}.glb'
 out.write_bytes(glb(d,b));return out
def upper(q,i):
 # Use the fully assembled shell so these corrections cannot bias the
 # earlier simplification or displace any vertices on its neighbours.
 p,t,n,u=q
 x,y,z=p.T
 remove=(np.abs(np.abs(x[t])-2.070)<.030).all(1)
 assert remove.sum()==[0,652,12,0][i]
 assert not np.intersect1d(t[remove],t[~remove]).size
 if remove.any():
  a=p[t[remove]]
  assert a[:,:,1].min()>6.42 and a[:,:,1].max()<7.65
  assert a[:,:,2].min()>1.49 and a[:,:,2].max()<1.67
 # The forward barrel has inherited a height-based UV at the crown.
 # Restore the angular development from the accepted full-detail loft.
 u=u.copy()
 angle=np.arctan2(abs(x),z-1.555)*185
 v=u[:,1]*4096-683
 barrel=(abs(x)<.335)&(z>2.09)&(y>.84)&(y<1.97)&(abs(v)<125)&(abs(v)>angle+4)&(u[:,0]<.17)
 assert barrel.sum()==[0,44,16,6][i],barrel.sum()
 u[barrel,1]=(683+np.sign(v[barrel])*angle[barrel])/4096
 if i<3:
  # The reduced barrel omits the raised 0.55 to 0.96 m probe saddle
  # return. Match its exposed dark width on the skin at that station.
  saddle=(y>.51)&(y<1.17)&(abs(x)<.255)&(z>2.01)&(abs(v)<125)&(u[:,0]<.11)
  widen=np.interp(y[saddle],[.52,.86,1.16],[.116,.174,.017])
  gain=np.interp(angle[saddle],[0,49,75,95],[0,.83,1,0])
  u[saddle,1]=(683+np.sign(v[saddle])*angle[saddle]*(1-widen*gain))/4096
 if i==3:
  # Keep the collapsed closing row inside the matte field. The gutter
  # beyond column 612 is occupied by mechanical charts.
  row=(y>1.94)&(y<1.97)&(abs(x)<.36)&(z>2.12)&(abs(v)<100)
  assert row.sum()==4
  u[row,0]=556/4096
  u[row,1]=(683+np.sign(v[row])*angle[row])/4096
 # The apron is a separate chart. Use padded matte paint all the way
 # through to the lower windscreen and leave the surrounding metal bare.
 apron=((y>=1.695)&(y<2.05)&(z>2.06)&(abs(x)<.365)&(u[:,0]<.024)&(u[:,1]>.95))[t].all(1)
 pieces=[subset([p,t,n,u],~remove&~apron)]
 if i<3:
  assert apron.sum()==(108 if i==1 else 40),apron.sum()
  a,b,c,f=subset(q,apron)
  xx,yy,zz=a.T
  width=np.interp(yy,[1.69,1.74,1.87,1.938,1.96,2.04],[.288,.296,.306,.29,.278,.171])
  col=460+(yy-1.69)*275
  land=np.interp(col,[460,500,550,560],[73.,77.,83.,84.])
  f=np.c_[col,683+xx*land/width]/4096
  pieces.append([a,b,c,f])
 if i==2:
  # One six-triangle closed wedge per wing, buried inside the chord.
  # Both upper corners follow the approved section at 2.925 m.
  a,b,c,d,e=V([[2.925,7.795,1.479],[2.9224,8.558,1.486],
                [2.9276,8.558,1.486],[2.925,7.956,1.611],[2.925,8.311,1.609]])
  vertices=V([a,b,c,d,e])
  for side in (-1,1):
   mirror=np.diag([side,1.,1.])
   for ids in [(0,1,2),(0,1,3),(0,2,3),(1,3,4),(2,3,4),(1,2,4)]:
    tri=vertices[list(ids)]
    pieces.append(affine(quad(tri,tri.mean(0)-vertices.mean(0),V([2657.,38.])/4096),mirror))
 return combine(pieces)


def build_level(i):
 a=reduction(i)
 shell(a,i);buildgear(a,i);controls(a,i)
 from coarsen import reduce_shell
 n=sum(len(q[1]) for q in a.values())
 if i>1:
  a[F,0]=reduce_shell(a[F,0],n-[0,30000,6000,900][i])
 q=a[F,0]
 # The two fin sides use the gray atlas block sampled at the first
 # change. Preserve the shape, dielectric patches and other charts.
 if i>=2:
  p,t,n,u=q
  mask=(np.abs(p[t][:,:,0]).max(1)<.025)&(p[t][:,:,1].min(1)>8.6)&(p[t][:,:,2].max(1)<1.2)
  assert mask.sum()==8
  ids=np.unique(t[mask])
  u[ids]=[.693,.963]+(p[ids,1:]-[10.3,.86])*.0024
 # Follow the wing taper over the leg and extend into the wheel bay.
 if i>1:
  q=reduce_shell(q,16-(6 if i==2 else 0))
 for h in (1,-1):
  J=np.diag([h,1.,1.])
  roof=V([[.528,6.833,1.612],[1.71,6.833,1.565],[1.71,7.43,1.565],[.528,7.43,1.612]])
  # Continue the liner into the bay jambs and under the last
  # reduced wing-root facets, inside the outer skin.
  roof[[0,3],1]=[6.496,7.573]
  if i==3:
   roof[:]=[[.474,6.49,1.601],[2.012,6.47,1.532],[2.012,7.58,1.532],[.474,8.344,1.601]]
  lower=roof.copy();lower[:,2]=1.481
  lower[1:3,2]=1.466
  pieces=[quad(roof,-Z,primer)]
  for j,d in enumerate([Y,-X,-Y]):
   pieces.append(quad([roof[j],roof[j+1],lower[j+1],lower[j]],d,primer))
  q=combine([q,affine(combine(pieces),J)])
 a[F,0]=q
 from interfaces import apply
 apply(a,i)
 a[F,0]=upper(a[F,0],i)
 n=sum(len(q[1]) for q in a.values())
 print('LOD',i,'triangles',n,'shell',len(a[F,0][1]))
 f=serialize(a,i)
 return a
if __name__=='__main__':
 for i in [1,2,3]:build_level(i)
