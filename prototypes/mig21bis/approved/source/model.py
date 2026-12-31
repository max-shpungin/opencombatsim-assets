# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Authored in metre station coordinates. Source labels are immutable triangle spans."""
from parts import *
from kin import *
from collections import defaultdict
base_mesh=streams('airframe')
F='Shell_fixed'
doc,data=read(base_mesh)
src=json.loads((INPUTS/'ranges.json').read_bytes())
def combine(entries):
 sumv=0;tris=[]
 for p,t,n,u in entries:tris.append(t+sumv);sumv+=len(p)
 a=[np.vstack(x) for x in zip(*entries)];a[1]=np.vstack(tris);return a
def piece(key,l,h=None):
 p,t,n,u=data[key,0];idx=t[l:h] if h!=None else t[l]
 v,i=np.unique(idx,return_inverse=True)
 return [p[v],i.reshape(-1,3),n[v],u[v]]
def affine(q,M,c=0):
 p,t,n,u=q
 return [p@M.T+c,t if np.linalg.det(M)>0 else t[:,::-1],unit(n@np.linalg.inv(M)),u]
def quad(points,normal,style):
 pts=V(points); ids=np.arange(len(pts))
 if np.cross(pts[1]-pts[0],pts[2]-pts[0])@normal<0:ids=ids[::-1]
 ix=V([[ids[0],ids[i],ids[i+1]] for i in range(1,len(pts)-1)])
 ns=np.zeros_like(pts)
 for tri in ix:
  a,b,c=pts[tri];ns[tri]+=unit(np.cross(b-a,c-a))
 e=unit(pts[1]-pts[0]);f=unit(np.cross(unit(ns.sum(0)),e));uv=pts@V([e,f]).T
 uv=(uv-uv.mean(0))*.0005/max(np.ptp(uv,axis=0).max(),1e-7)
 return [pts,ix,unit(ns),uv+style]
def rod(a,b,r,style,N=10,inside=0):
 axis=unit(b-a);u=unit(np.cross(axis,np.eye(3)[abs(axis).argmin()]));v=np.cross(axis,u)
 e=V([u*math.cos(i*math.tau/N)+v*math.sin(i*math.tau/N) for i in range(N)])
 entries=[]
 for k,w in [(r,1),(inside,-1)]:
  if not k:continue
  vs=np.vstack([a+k*e,b+k*e]);ix=np.arange(N);t=np.roll(ix,-1)
  fac=np.vstack([V([ix,t,t+N]).T,V([t+N,ix+N,ix]).T])[:,::w]
  entries.append([vs,fac,np.vstack([e,e])*w,np.column_stack([(vs-a)@u,(vs-a)@axis])*.0007+style])
 for p,d in [(a,-1),(b,1)]:
  if not inside:entries.append(quad(p+r*e,d*axis,style));continue
  for i in range(N):entries.append(quad([p+r*e[i-1],p+r*e[i],p+inside*e[i],p+inside*e[i-1]],d*axis,style))
 return combine(entries)
def swatch(key,i):
 p,t,n,u=data[key,0];return np.mean(u[t[i]],axis=0)
primer=swatch(F,13291);steel=swatch('LandingGear_Main_R',1770);silver=swatch('LandingGear_Main_R',504);blue=swatch('MainDoor_R',29)
def trim(q):
 # Clip wing root and the barrel to the working end of the leg tunnel.
 p,t,n,u=q
 v=np.column_stack([p,n,u])
 z=p[t].copy();z[:,:,0]=abs(z[:,:,0])
 hit=np.all(z.max(1)>[.435,6.89,1.291],axis=1)&np.all(z.min(1)<[.742,7.19,1.593],axis=1)
 vertices=[v];indices=[t[~hit]];idx=len(p)
 for tri in t[hit]:
  loop=v[tri];sign=np.sign(loop[:,0].mean())
  for dim,value,d in [(1,6.89,1),(1,7.19,-1),(2,1.593,-1),(2,1.291,1),(0,sign*.435,sign),(0,sign*.742,-sign)]:
   inside=[];outside=[]
   for i,a in enumerate(loop):
    b=loop[i-1];x=d*(a[dim]-value);y=d*(b[dim]-value)
    if x*y<0:
     pt=(a*y-b*x)/(y-x)
     outside.append(pt);inside.append(pt)
    if x>=0:inside.append(a)
    if x<=0:outside.append(a)
   if len(outside)>=3:
    vertices.append(V(outside))
    indices.append(V([[idx,idx+i,idx+i+1] for i in range(1,len(outside)-1)]))
    idx+=len(outside)
   loop=inside
   if len(loop)<3:break
 v=np.vstack(vertices);t=np.vstack(indices)
 p=v[t,:3];keep=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)>1e-9
 j,ix=np.unique(t[keep].ravel(),return_inverse=True)
 return [v[j,:3],ix.reshape(-1,3),unit(v[j,3:6]),v[j,6:]]
def make(register=False):
 bins=defaultdict(list)
 def add(k,name,q):bins[k].append((name,q))
 def fixed(k,q):add(F,k,q)
 originals=src[F+'#0']
 for l,h,s in originals:
  if (5924<=l<19346) or (57610<=l<58122):continue
  q=piece(F,l,h)
  if s.startswith(('outer_panels.barrel_strips','fishbed.wing_socket.1836','fishbed.wing_socket.1837','fishbed.foil.1909','fishbed.foil.1884','undercarriage.shoulder.683')):
   z=q[0][q[1]].copy();z[:,:,0]=abs(z[:,:,0])
   hit=np.all(z.max(1)>[.435,6.89,1.291],axis=1)&np.all(z.min(1)<[.742,7.19,1.593],axis=1)
   if hit.any():
    if s.startswith('undercarriage.shoulder.683'):
     # Inboard shoulder follows barrel taper above the main gear envelope.
     # Seat the lower edge in the buried wing web at both ends. Never
     # modify the outboard rail or the shared wing and fuselage meshes.
     p,t,n,u=q;inside=abs(p[:,0])<.8
     side=np.sign(p[inside,0].mean())
     shear=np.array([[1.,-side*.060/.623,0.],[0.,1.,0.],[0.,-.013/.623,.056/.086]])
     start=V([side*.645,6.834,1.534132])
     p[inside]=(p[inside]-start)@shear.T+V([side*.625,6.834,1.632])
     n[inside]=unit(n[inside]@np.linalg.inv(shear))
    else:q=trim(q)
  if s.startswith(('undercarriage.shoulder.668','undercarriage.shoulder.67')) and not s.endswith('.678'):
   g=1 if q[0][:,0].mean()>0 else -1
   j=np.diag([g,1,1])
   m=j@swing(Y,yaw)@j
   q=affine(q,m,j@top-m@j@top)
  if s=='undercarriage.shoulder.670':
   p=q[0];p[p[:,1]<7,1]-=.019
  fixed(s,q)
 for side,sign in [('R',1),('L',-1)]:
  right=sign==1
  J=np.diag([sign,1,1])
  def put(k,s,q):add(k+'_'+side if k!=F else F,s,affine(q,J))
  def pin(k,s,a,b,r,style=primer,N=10,bore=0):
   if s.startswith(('ram.gland',)):N=8
   if s.startswith(('jack.block','pivot.web','boot.angle','boot.link','ram.eye','boot.pickup','pivot.bearing','pivot.pin','brake.feed','brace.support')):N=min(N,8)
   if s in ('boot.rail_foot',):N=6
   if s in ('pivot.web','boot.angle','boot.link','boot.pickup','brace.support','brake.feed'):N=7
   put(k,s,rod(a,b,r,style,N,bore))
  def wall(s,v,n,style=primer):put(F,s,quad(v,n,style))
  def existing(k,l,h):return affine(piece(k if k==F else k+'_'+side,l,h),J)
  # Replace the shallow pressed tank by a deeper formed liner. The
  # outer barrel stations at the two ends stay fixed.
  baseline=13051 if right else 5924
  shift=baseline-13051
  A=V([[.52,0,-.39],[0,1.,0],[.48,0,2.00]])
  offset=H(.041,0,1.18)-A@H(.133,0,1.198)
  def liner(q):return affine(q,A,offset)
  def project(x,y,z):return A@H(x,y,z)+offset
  for l,h,s in originals:
   if l<baseline or l>=(19346 if right else 13051):continue
   q=existing(F,l,h)
   lo=l-shift
   if s=='fishbed.bays.458' or 13287<=lo<15328:q=liner(q)
   elif s=='fishbed.bays.461' or s=='fishbed.bays.463' or s=='undercarriage.well.560':continue
   elif lo<15664:q[0]+=H(-.085,0,.084)
   elif lo<16198:q[0]+=H(-.17,0,.377)
   elif l<(18674 if right else 12389):q=liner(q)
   elif s=='undercarriage.well.610':continue
   elif s=='undercarriage.bar.152':q[0][:,0]-=.016*np.clip((q[0][:,2]-.994)/.06,0,1)
   elif s=='undercarriage.well.613':q[0]+=jack-H(.509,6.603,1.35)
   put(F,s,q)
  topR=project(.38309,0,1.49645)
  lowR=project(.13305,0,1.19846)
  fore,aft=6.57,7.49
  yz=[hinge*V([1,0,1]),lowR]
  wall('liner.keel',[yz[0]+fore*Y,yz[1]+fore*Y,yz[1]+aft*Y,yz[0]+aft*Y],X)
  end=H(.566,0,1.79)
  wall('liner.crown',[topR+fore*Y,end+fore*Y,end+aft*Y,topR+aft*Y],-Z)
  for y,dir in [(fore,1),(aft,-1)]:
   rim=existing(F,13143+shift,13199+shift)[0];rim=rim[abs(rim[:,1]-y)<.001]
   center=H(.36,y,1.39)
   inner=rim[rim[:,0]**2+(rim[:,2]-1.565)**2<.24]
   outer=rim[rim[:,0]**2+(rim[:,2]-1.565)**2>.24]
   boundary=[*outer[np.argsort(outer[:,2])],end+y*Y,*[A@v+offset for v in inner[np.argsort(-inner[:,2])]]]
   for a,b in zip(boundary,boundary[1:]+boundary[:1]):
    if np.linalg.norm(a-b)>.0001:wall('liner.end',[center,a,b],dir*Y)
  # Fixed dark returns immediately behind heel and corner reveals.
  for y,d in [(6.57,1),(7.49,-1)]:
   angle=np.deg2rad([101,105,111,118,125,133,142,150,159])
   rim=[H(.557*math.sin(k),y,1.565+.557*math.cos(k))for k in angle]
   for i in range(1,len(rim)):
    a,b=rim[i-1:i+1];depth=.017+max(0,4-i)*.024
    if i in [5,6] and d>0:continue
    wall('return.corner',[a,b,b+Y*d*depth,a+Y*d*depth],X-Z,primer)
  wall('return.heel',[H(x,y,z)for x,z,y in [(.176,1.034,6.57),(.199,1.028,6.57),(.199,1.028,7.49),(.176,1.034,7.49)]],-Z)
  # Rolled end of the forward jamb. Match the outer edge of the
  # curved pressing, then taper into the existing barrel at station 6.524.
  contour=V([[.209,.991],[.246,1.0],[.304,1.010],[.363,1.034],[.418,1.063],[.474,1.113],[.520,1.167],[.567,1.239],[.588,1.293],[.605,1.351],[.612,1.386],[.615,1.416],[.603,1.458]])
  for j in range(1,len(contour)):
   aa,bb=contour[j-1:j+1]
   def endrow(pt,y,d):
    x,z=pt
    c=H(0,y,1.565);v=H(x,0,z-1.565)
    return c+unit(v)*d
   a,b=[endrow(pt,6.5697,np.linalg.norm(pt-[0,1.565])-.002)for pt in (aa,bb)]
   c,d=[endrow(pt,6.524,.604)for pt in (bb,aa)]
   e,f=[endrow(pt,6.5697,.589)for pt in (bb,aa)]
   wall('return.jamb',[a,b,c,d],X-Z,blue)
   wall('return.flange',[a,b,e,f],Y,primer)
  # Both fixed lines now terminate on a service block at the jamb.
  for x,z in [(.39,1.348)]:
   pin(F,'jack.block',H(x,6.567,z),H(x,6.633,z),.013,primer,8)
  pin(F,'jack.return',H(.39,6.578,1.348),H(.263,6.578,1.632),.006,steel,7)
  pin(F,'jack.return',H(.209,6.57,1.17),H(.219,6.65,1.17),.008,steel,6)
  pin(F,'jack.leg',H(.219,6.65,1.17),H(.31,6.65,1.155),.007,steel,6)
  # Grounded wing bearing and brace.
  for l,h,s in originals:
   if (57866 if right else 57610)<=l<(58122 if right else 57866):put(F,s,affine(existing(F,l,h),np.eye(3),anchor-H(.612,6.946,1.466)))
  main='LandingGear_Main';fork='Kingpin'
  for l,h,s in src[main+'_'+side+'#0']:
   q=existing(main,l,h);p,t,n,u=q;lo=l if right else l-(1 if l>1500 else 0)
   if l==0:
    # Re-terminate the chrome oleo at the carrier journal.
    p[:,2]=np.interp(p[:,2],[.33,.57,1.5],[.428,.57,1.5])
   elif l==686:q=affine(q,swing(Y,yaw),top-swing(Y,yaw)@top)
   elif s.startswith(('undercarriage.main_leg.45','undercarriage.main_leg.46')):put(fork,s,q);continue
   elif l<2746:continue
   elif l<(4614 if right else 4618):
    if p[:,2].min()<.45:continue
   elif s.startswith(('undercarriage.leg_cover.372','undercarriage.leg_cover.373','undercarriage.leg_cover.374')):continue
   if (4870 if right else 4874)<=l<(5468 if right else 5474):
    q[0][:,0]+=.043
    put('Shoe',s,q);continue
   if l>=(5714 if right else 5720):q[0]+=lug-H(1.453,7.151,1.061)
   put(main,s,q)
  # Folded outer return on the leg fairing. Match both free edges
  # of the approved stamped panel to the actual recessed wing throat.
  shell=states(.8)[main];inv=shell[0].T
  outer=V([[.614,6.852,1.433],[.722,6.824,1.436],[.950,6.826,1.435],[1.266,6.845,1.431],[1.501,6.864,1.428],[1.648,6.886,1.426],[1.685,6.94,1.426],
   [1.687,7.37,1.426],[1.642,7.435,1.428],[1.483,7.451,1.428],[1.255,7.454,1.437],[.951,7.463,1.441],[.719,7.462,1.451],[.615,7.415,1.452]])
  inner=V([[.722,6.967,1.402],[.784,6.973,1.4],[.96,6.975,1.403],[1.26,6.971,1.412],[1.385,6.961,1.41],[1.455,6.952,1.412],[1.486,6.975,1.409],
   [1.427,7.295,1.353],[1.402,7.309,1.35],[1.302,7.29,1.358],[1.199,7.26,1.356],[.95,7.19,1.362],[.777,7.163,1.37],[.721,7.141,1.375]])
  outer[:,0]=np.clip(outer[:,0],.644,1.518)
  outer[5:9,0]=[1.53,1.54,1.54,1.53]
  outer[4,1]=6.90
  outer[5,1]=6.911
  outer[6,1]=6.975
  outer[7:11,1]=[7.353,7.367,7.372,7.399]
  outer[6:9,0]=[1.512,1.448,1.423]
  outer[9,0]=1.379
  outer[5,0]=1.51
  outer[6:8,0]+=.003
  outer[6:8,2]+=.002
  # Match the main wheel leaf at the actual 118-degree closed stop.
  # The hinge arc clears the rolled edge as the door comes up.
  outer[[0,-1],0]=.604
  outer[[0,-1],2]=1.447
  # Perimeter fold, a return and the visible inside face.
  for i in range(len(outer)):
   a,b=outer[i-1],outer[i];c,d=inner[i],inner[i-1]
   for pts,normal,style in [([a,b,c,d],-Z,blue),([a+.005*Z,b+.005*Z,c+.005*Z,d+.005*Z],Z,primer),([a,b,b+.005*Z,a+.005*Z],np.cross(b-a,Z),blue)]:
    put(main,'leg_fairing.return',affine(quad(pts,normal,style),inv,-inv@shell[1]))
  # Fixed socket flashing follows the crown above the two returns.
  for (x1,x2,y1,y2,z) in [(.615,1.493,6.826,6.887,1.452),(.646,1.392,7.399,7.468,1.459),(1.392,1.647,7.345,7.467,1.452)]:
   pts=V([[x1,y1,z],[x2,y1,z],[x2,y2,z],[x1,y2,z]])
   wall('return.flash',pts,-Z,blue)
   wall('return.flash',pts+.004*Z,Z,primer)
   for j,v in enumerate(pts):wall('return.flash',[v,pts[j-1],pts[j-1]+.004*Z,v+.004*Z],np.cross(v-pts[j-1],Z),blue)
  # Keep shading continuous along the two nearly flat outer returns.
  active=[q for s,q in bins[main+'_'+side] if s=='leg_fairing.return']
  for a,b in [(active[18],active[21]),(active[19],active[22])]:
   for i,j in zip(*np.where(np.linalg.norm(a[0][:,None,:]-b[0][None,:,:],axis=-1)<1e-6)):
    a[2][i]=b[2][j]=unit(a[2][i]+b[2][j])
  # Outer fairing hinged to the last wing rib, carried outboard in park.
  cap=V([[1.425,7.452,1.389],[1.468,7.357,1.385],[1.558,6.976,1.38],[1.556,6.87,1.38],[1.658,6.880,1.410],[1.695,6.929,1.432],[1.695,7.397,1.432],[1.653,7.448,1.410]])
  # Joggle the cam leaf under the trunnion pressing, taper the
  # overlap at the rear. Preserve the two original hinge knuckles.
  cap[:4,0]=[1.407,1.442,1.514,1.523]
  cap[:4,2]=[1.394,1.400,1.399,1.382]
  angle=R(Y,-77)
  for sheet in [quad([cap[i-1]+off,v+off,cap.mean(0)+off],d,style)for i,v in enumerate(cap)for off,d,style in [(0,-Z,blue),(.006*Z,Z,primer)]]+[quad([cap[i-1],v,v+Z*.006,cap[i-1]+Z*.006],np.cross(v-cap[i-1],Z),primer)for i,v in enumerate(cap)]:
   put('TipDoor','tip.skin',affine(sheet,angle,tip-angle@tip))
  for y in [6.976,7.333]:
   c=tip.copy();c[1]=y
   pin(F,'tip.pin',c-.039*Y,c+.039*Y,.011,steel,7)
   pin('TipDoor','tip.eye',c-.025*Y,c+.025*Y,.015,primer,7)
  pin(fork,'pivot.foot',spindle,carrier,.038)
  pin(fork,'pivot.journal',carrier-.05*yaw,carrier+.05*yaw,.043,steel,12)
  pin(main,'pivot.pin',carrier-.079*yaw,carrier+.079*yaw,.015,silver)
  for d in [-1,1]:
   a=carrier+d*.063*yaw
   pin(main,'pivot.bearing',a-.010*yaw,a+.010*yaw,.038,primer)
   pin(main,'pivot.web',a,carrier+.12*Z+.027*d*yaw,.021)
  pin(main,'brace.support',lug,H(1.53,7.185,1.06),.018)
  for y,d in [(6.962,-1),(7.381,1)]:
   # Folded sliding channel with a recessed open inboard lip.
   edge=V([[1.63,y+.019*d,.693],[1.685,y+.020*d,.693],[1.698,y+.012*d,.693],[1.698,y-.014*d,.693],[1.687,y-.022*d,.693]])
   # Relieve the inboard end around the last few degrees of door motion.
   edge[:,2]+=.024
   rise=Z*.421
   for i in range(1,len(edge)):
    a,b=edge[i-1:i+1];norm=unit(np.cross(Z,b-a))*d
    for shift,direction in [(0,1),(-.002*norm,-1)]:
     put(main,'rail.housing',quad(V([a,b,b+rise,a+rise])+shift,norm*direction,blue))
   for t in [1]:
    put(main,'rail.end',quad(edge+t*rise,Z*(2*t-1),blue))
   pin(main,'boot.track',H(1.677,y,.706),H(1.677,y,1.126),.007,steel,8)
   for z in [.706,1.126]:
    pin(main,'boot.rail_foot',H(1.628,7.226+(y-7.226)*.50,z),H(1.634,y,z),.008,primer,7)
    pin(main,'boot.rail_head',H(1.634,y,z),H(1.697 if z>1 else 1.677,y,z),.008,primer,7)
   # The lower flange lands on the fixed gusset off the runner path.
   pin(main,'boot.guard_lug',H(1.647,y,.706),H(1.647,y+.019*d,.741),.006,primer,4)
   pin('Carriage','boot.runner',H(1.677,y,.733),H(1.677,y,.771),.015,primer,9,.009)
   pin('Carriage','boot.angle',H(1.677,y-d*.017,.753),H(1.677,7.226+d*.136,.653),.006,steel)
   pin('Carriage','boot.axle',H(1.677,7.226+d*.139,.653),H(1.677,7.226+d*.112,.653),.007,silver)
  pin('Shoe','boot.pickup',shoe-.091*Y-.016*Z,H(1.740,7.133,.472),.011,steel)
  pin('Shoe','boot.link',H(1.740,7.133,.472),H(1.675,7.237,.653),.011,steel)
  pin(main,'brake.feed',H(1.465,7.135,.674),H(1.509,7.202,.452),.009,steel)
  # Parallel bearing inserts and independently travelling ram.
  for mainbody,slide,a,b,r,depth,length in [('BraceBody','DragBrace',anchor,lug,.031,.365,.341),('DoorJack','JackRod',jack,eye,.019,.447,.438)]:
   e=unit(b-a)
   if slide=='DragBrace':
    pin('Extension','ram.extension',a+.322*e,a+.643*e,.019,steel,12,.013)
   pin(mainbody,'ram.sleeve' ,a,a+depth*e,r,primer,12,r*.68)
   pin(mainbody,'ram.gland',a+(depth-.026)*e,a+depth*e,r*1.17,steel,12,r*.71)
   pin(slide,'ram.rod',b,b-length*e,r*(.36 if slide=="DragBrace" else .49),silver,12)
   pin(slide,'ram.eye',b-.011*Y,b+.011*Y,r*.75,steel)
  for l,h,s in src['MainDoor_'+side+'#0']:
   q=existing('MainDoor',l,h);p,t,n,u=q
   # Reverse the pressing about the cylindrical neutral sheet, retain
   # the bearing and the inward pointing ram mount.
   if l<272 or (376<=l<824):
    c=hinge-H(.61*math.sin(math.radians(278)),0,.61*math.cos(math.radians(278)))
    v=(p-c)*V([1,0,1]);r=np.linalg.norm(v,axis=1,keepdims=True);g=unit(v)
    theta=np.arctan2(g[:,2],-g[:,0])
    swell=np.interp(theta,[ -1.0,-.78,-.55,-.22,.05,.14],[0,.019,.034,.034,.006,0])
    p[:,1]+=np.interp(p[:,1],[6.583,6.6,7.46,7.477],[-.012,0,0,.012])
    tiptrim=np.interp(theta,[-1.,-.895,-.807,.14],[.018,.014,0,0])
    p+=(2*(.61-r)+swell[:,None])*g
    p+=np.cross(Y,g)*tiptrim[:,None]
    n=unit(n-2*np.sum(n*g,axis=1,keepdims=True)*g)
    # Draw the hinge-side hem back towards its own pivot. It travels
    # with the leaf and clears the wheel throughout the retraction.
    if l in (0,48,158):
     m=states(1)['MainDoor']
     v=move(m,p)
     for start,stop,x,z in ((.21,.230,.2117,.9918),(.230,.240,.2094,.9902)):
      mask=(v[:,0]>start)&(v[:,0]<stop)
      v[mask,0]=x;v[mask,2]=z
     p=(v-m[1])@m[0]
    q=[p,t[:,::-1],n,u]
   put('MainDoor',s,q)
 from brake_seats import relief
 relief(bins,doc,data,src,add,piece,quad,rod,primer,steel,blue)
 out={};ranges=dict(src)
 for k,entries in bins.items():
  out[k]=combine([q for s,q in entries]);rows=[];i=0
  for s,(p,t,*_) in entries:
   rows.append([i,i+len(t),s]);i+=len(t)
  ranges[k+'#0']=rows
 for side in ['L','R']:out['Wheel_'+side]=data['Wheel_'+side,0]
 count=sum(len(q[1])for q in out.values())+sum(len(q[1])for (k,m),q in data.items() if m or k not in out)
 print('total',count,flush=True)
 from forming import form
 registry=form(out[F])
 if register:store("route_checks",registry)
 return out,ranges
if __name__=='__main__':make()
