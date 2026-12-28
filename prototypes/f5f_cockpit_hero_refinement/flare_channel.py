# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 front ALE-40 guard and contact finish on the red guards.

The control inventory specifies the programmer. Owner 19 shows the
slotted cover on the shared hardware. Its crown height, lip radius
and slot dimensions are estimates. Local glTF millimetres, +Z aft.
"""
import numpy as np
from PIL import Image
from generate import unit
from patina import unique_uv
from tread import bell,field,indexed,smooth

HARDWARE='F2_hardware_Paint_PBR'
FLARE=('flare_jettison_guard',HARDWARE)
RED=('radar_recon_override','comm_nav_override','cabin_press')
HEIGHT=7.5
WALL=1.6
ROLL=2.51


def station(y,z,angle,inside):
    # Cylindrical fold with a 1.60 mm gauge throughout the turn.
    theta=np.radians([-90,-45,0,0,45,90])
    r=ROLL-inside*WALL
    offset=ROLL-r*np.cos(theta)
    c,s=np.cos(angle),np.sin(angle)
    span=6.19*np.array([-1]*3+[1]*3)
    pos=np.c_[span+r*np.sin(theta),y-c*offset,z-s*offset]
    n=np.c_[np.sin(theta),np.cos(theta)*c,np.cos(theta)*s]
    return pos,n*(1-2*inside)


def aperture():
    # Rounded free end, small tool radii at the square hinge end.
    # The bat sweeps both ways independently of guard movement.
    path=[]
    for x,z,rad,start,end,count in [(0,29.2,4.1,0,180,11),
                                   (-3.45,8.1,.65,180,270,3),
                                   (3.45,8.1,.65,270,360,3)]:
        for angle in np.radians(np.linspace(start,end,count)):
            path.append((x,z,rad,np.cos(angle),np.sin(angle)))
    x,z,r,i,k=np.array(path).T
    for depth,margin,normal in [(0,.31,1),(.31,0,0),(WALL-.24,0,0),(WALL,.24,-1)]:
        p=np.c_[x+(r+margin)*i,HEIGHT-depth+0*x,z+(r+margin)*k]
        n=np.tile([0.,normal,0.],(len(p),1)) if normal else np.c_[-i,0.*i,-k]
        yield p,n


def projection(p,inside):
    # Develop each half of the roll out onto the side of the pressing.
    # The broad face and the two walls use undistorted planar coordinates.
    x,y,z=p.T
    r=ROLL-inside*WALL
    across=abs(x)
    for angle in (np.pi/4,np.pi/2):
        shoulder=6.19+r*angle
        fall=HEIGHT-ROLL+r*np.cos(angle)-y
        band=abs(abs(x)-(6.19+r*np.sin(angle)))<.001
        across[band]=shoulder+fall[band]*(2*angle/np.pi)
    return [1375.5+240*inside,1634.5]+4.85*np.c_[z-19.5,np.sign(x)*across]


def return_uv(p):
    # Coordinates run through the sheet thickness and along its edge.
    # Keep the short facets around the journal separate from the long hem.
    x,y,z=p.T
    if np.min(y)>2.92 and np.max(z)<.40:
        # The cut beside the hinge follows the two folded radii.
        radius=np.hypot(np.maximum(abs(x)-6.19,0),np.hypot(y-2.9276,z-.3934)).round(3)
        arc=np.arcsin(np.clip((abs(x)-6.19)/radius,0,1))
        return np.c_[1744+7*(ROLL-radius),1634+7*np.sign(x)*(np.minimum(6.19,abs(x))+1.71*arc)]
    length=1596+6*y if np.ptp(y)>np.ptp(z) else 1562+3.5*z
    return np.c_[1744+7*(8.7-abs(x)),length]


def channel(a,repack):
    v,n,_,f=a.unpack(FLARE)
    saved=(v[f,1]<10).all(1)
    assert len(f)==332 and saved.sum()==166
    # Preserve every original pin seat and the complete lower outline.
    datum={tuple(p.round(3)):p for p in v[v[:,1]<10]}
    faces=[]
    def add(p,norm,skin=None,uv=None):
        p=np.asarray([datum.get(tuple(q.round(3)),q) for q in np.asarray(p)])
        norm=np.broadcast_to(norm,p.shape)
        if uv is None:
            uv=return_uv(p) if skin is None else projection(p,skin)
        for ids in ([0,1,2],[0,2,3])[:len(p)-2]:
            q,m,t=p[ids],norm[ids],uv[ids]
            if np.dot(np.cross(q[1]-q[0],q[2]-q[0]),m[0])<0:
                q,m,t=q[::-1],m[::-1],t[::-1]
            faces.append(np.c_[q,m,t])
    for tri in f[saved]:
        # The two journal faces continue the cheek. Bore and cut edges
        # take the dark return, including the cut end beside the pin.
        x=v[tri,0]
        skin=int(abs(x[0])<8) if np.ptp(x)<.001 else None
        add(v[tri],n[tri],skin)

    # Keep the original hinge-end tangent and rolled cross section.
    # Bend to a flat crown and ease the toe over a longer radius.
    start=-np.arctan2(14.52,9.)
    radius=(HEIGHT-4.25)/(1-np.cos(start))
    origin=-1.74-radius*np.sin(start)
    course=[(HEIGHT+radius*(np.cos(t)-1),origin+radius*np.sin(t),t)
            for t in np.linspace(start,0,4)]
    course.extend((HEIGHT+7.5*(np.cos(t)-1),37.75+7.5*np.sin(t),t)
                  for t in np.radians([0,15,30]))
    throat=list(aperture())
    ends=[]
    for inside in (0,1):
        rows=[station(*sample,inside) for sample in course]
        for i,((p,m),(q,r)) in enumerate(zip(rows,rows[1:])):
            for j in range(5):
                if i==3 and j==2:
                    continue
                add([p[j],p[j+1],q[j+1],q[j]],[m[j],m[j+1],r[j+1],r[j]],inside)
        # Flat web from four outside corners to the punched slot.
        a0,a1=rows[3][0],rows[4][0]
        outer=[a0[3],a1[3],a1[2],a0[2]]
        lip=throat[-1 if inside else 0][0]
        normal=[0,1-2*inside,0]
        for corner,lo,hi in [(1,0,5),(2,5,10),(3,10,13),(0,13,len(lip))]:
            add([outer[corner-1],outer[corner],lip[lo]],normal,inside)
            for j in range(lo,hi):
                add([outer[corner],lip[j],lip[(j+1)%len(lip)]],normal,inside)
        # Four webs close against the unchanged cheek cuts.
        end=[]
        for side,col in ((-1,0),(1,5)):
            edge=[row[0][col] for row in rows]
            x=edge[0][0]
            edge.extend([[x,2.85,41.5],[x,-1.43,34.4],[x,-1.43,6.7]])
            end.append(edge[7])
            for j,k in enumerate((9,9,9,9,8,8,8)):
                add([edge[j],edge[j+1],edge[k]],[side*(1-2*inside),0,0],inside)
            add([edge[4],edge[8],edge[9]],[side*(1-2*inside),0,0],inside)
        ends.append(np.vstack([end[0],rows[-1][0],end[1]]))
    # The transverse free edge overhangs the small cheek returns.
    p,q=ends
    edge=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    edge=1550+168*edge/edge[-1]
    for j in range(7):
        direction=[0,.5 if j in (0,6) else -.5,np.sqrt(.75)]
        uv=np.c_[[1744,1744,1755.2,1755.2],edge[[j,j+1,j+1,j]]]
        add([p[j],p[j+1],q[j+1],q[j]],direction,uv=uv)

    # One developed UV strip all the way round the slot and both bevels.
    path=throat[1][0]
    edge=np.r_[0,np.cumsum(np.linalg.norm(path-np.roll(path,1,axis=0),axis=1))]
    edge=1550+168*edge/edge[-1]
    for (p,m),(q,r) in zip(throat,throat[1:]):
        for j in range(len(p)):
            points=np.array([p[j-1],p[j],q[j],q[j-1]])
            uv=np.c_[1744+7*(HEIGHT-points[:,1]),edge[[j,j+1,j+1,j]]]
            add(points,[m[j-1],m[j],r[j],r[j-1]],uv=uv)

    data=np.vstack(faces)
    # Exact edge incidence after the glTF conversion, including UV seams.
    points=(data[:,:3]*.001).astype('<f4')
    welded=np.unique(points,axis=0,return_inverse=True)[1].reshape(-1,3)
    edges=np.c_[welded.ravel(),np.roll(welded,-1,axis=1).ravel()]
    ids=np.unique(edges,axis=0)
    assert len(ids)==len(edges) and np.array_equal(ids,np.unique(edges[:,::-1],axis=0))
    values,index=np.unique(data,axis=0,return_inverse=True)
    group=a.parts[FLARE]['extras']['source_runs'][0][0]
    repack(a,FLARE,*np.split(values,[3,6],axis=1),f,np.zeros(len(f),bool),
           (group,index.reshape(-1,3)))


def paint(a,sheet,left,top,color,rough,metal,ao,depth):
    # Preserve the native indexed hardware colours and +Y tangent maps.
    indexed(sheet(a,2),np.rint(color).clip(0,255).astype('uint8'),left,top)
    dy,dx=np.gradient(depth)
    normal=128+127*unit(np.dstack([-dx,dy,np.ones_like(dy)]))
    orm=np.dstack([ao,rough,metal])
    for i,pic in enumerate((normal,orm)):
        values=np.clip(np.rint(pic/4)*4,0,255).astype('uint8')
        sheet(a,i).paste(Image.fromarray(values),(left,top))


def stripes(a,sheet):
    # Keep the old stripe centres on the broad face. Owner 19 shows
    # narrower black bands, a dark sheared edge, a rubbed inboard fold
    # and small angular losses of the yellow finish near the free end.
    for inner in (0,1):
        y,x=np.indices((196,240))
        z=(x-119)/4.85+19.5
        t=(y-98)/4.85
        phase=abs((z+.84*t+.63*21.2-31+6.35)%12.7-6.35)
        black=smooth((1.73-phase)/.35)
        if inner:
            rub=chip=np.zeros_like(black)
        else:
            grain=field(z,t,.47,420)
            rub=bell((t-8.3)/1.2)*bell((z-31)/10)+.6*bell((t+7.4)/1.8)*bell((z-12)/8)
            patch=bell((t-8.9)/.94)*bell((z-34)/6.3)
            patch+=bell((t+6.4)/.79)*bell((z-8.9)/1.74)
            patch+=bell((t-2.6)/1.33)*bell((z-41.3)/.68)
            chip=smooth(2.2*(patch*(1.28+grain)-.55))
        base=[213,153,39]+black[:,:,None]*[-184,-123,-12]
        color=base+chip[:,:,None]*([152,145,127]-base)
        rough=112+20*black+15*inner-31*rub-20*chip
        metal=24-12*black+148*chip
        paint(a,sheet,1256+240*inner,1536,color,rough,metal,252-11*inner-14*chip,
              .09*black-.29*chip)
    # Exposed rolled lip over darker oxide in the throat. Both webs
    # and the opposite side of the journal share only clean edge stock.
    y,x=np.indices((196,38))
    rim=bell((x-9.5)/1.84)+.48*bell((x-19)/1.5)
    paint(a,sheet,1736,1536,[37,35,33]+rim[:,:,None]*[65,56,36],
          143-41*rim,76+107*rim,221+29*rim,0.*rim)


def red(a,sheet):
    # The instructor overrides inherited the cabin cover UV accessor.
    # Split their crowns within that tile. Leave the arrow and four
    # shutoff charts alone, including the unmarked fuel guard tips.
    for layer in (0,1,2):
        atlas=sheet(a,layer)
        # Clear the obsolete wear around the fourth, unused quadrant.
        atlas.paste(atlas.getpixel((292,1624)),(224,1632,448,1728))
    for i,name in enumerate(RED):
        key=name+'_guard',HARDWARE
        v,n,uv,f=a.unpack(key)
        face=uv[:,0]<440
        assert face[f].any(1).sum()==face[f].all(1).sum()==60
        # Unroll the seven longitudinal stations and both shoulders.
        # Reference the witness to its original centre on the flat.
        rows=np.flatnonzero(face)
        order=rows[np.lexsort((v[rows,2],v[rows,0]))].reshape(6,7)
        centre=v[order[2]]
        s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(centre,axis=0),axis=1))]
        s+=centre[3,2]-s[3]
        mid=(s[0]+s[-1])/2
        t=np.array([-1,-1,-1,1,1,1])*(6.19+ROLL*np.pi/4*np.array([2,1,0,0,1,2]))
        left,top=(i%2)*224,1536+(i//2)*96
        uv[order,0]=left+112+3.8*(s-mid)
        uv[order,1]=top+48+3.8*t[:,None]
        if i<2:
            unique_uv(a,key,uv)
        else:
            a.put(key,v,n,uv,f)

        # Lift polish follows the finger at the free end. Owner 17
        # shows the pilot cabin guard with almost unbroken enamel.
        y,x=np.indices((96,224))+.5
        s=(x-112)/3.8+mid
        t=(y-48)/3.8
        brush=field(s,t,3.2,500+i)
        grain=field(s,t,.49,580+i)
        if i==0:
            rub=bell((s-38+.34*t)/6.6)*bell((t+4.6)/4.7)
            loss=bell((s-40.2+.31*t)/2.14)*bell((t+7.87)/.94)
        elif i==1:
            rub=bell((s-33-.49*t)/8.5)*bell((t-4.5)/4.4)
            loss=.77*bell((s-33.6)/3.13)*bell((t-8.26)/1.03)
        else:
            rub=.66*bell((s-37)/7.1)*bell((t-.8)/6.6)
            loss=np.zeros_like(rub)
        chip=smooth(1.75*(loss*(1.26+grain)-.61))
        base=1.72*brush+(6+1.37*grain)*rub
        color=[148,45,38]+base[:,:,None]+chip[:,:,None]*[-17,63,58]
        rough=120+1.43*brush-32*rub-16*chip
        metal=22+108*chip
        depth=.019*grain*rub-.27*chip
        d=np.hypot(s-36.28,t)
        rim=smooth((1.29-d)/.32)
        hole=smooth((.97-d)/.29)
        color+=rim[:,:,None]*([174,92,77]-color)
        color+=hole[:,:,None]*([38,25,24]-color)
        paint(a,sheet,left,top,color,rough+42*hole,metal+32*(rim-hole),
              252-191*hole,depth+.22*rim-.84*hole)


def check_tiles(a):
    # Different materials can still read the same hardware atlas.
    users={}
    for key,part in a.parts.items():
        if not isinstance(key,tuple):
            continue
        m=a.doc['materials'][part['material']]
        p=m['pbrMetallicRoughness']
        textures=[p.get('baseColorTexture'),p.get('metallicRoughnessTexture'),
                  m.get('normalTexture'),m.get('occlusionTexture')]
        if not any(a.doc['textures'][t['index']]['source'] in (0,1,2) for t in textures if t):
            continue
        uv,f=a.unpack(key)[2:]
        lo,hi=uv[f].min(1),uv[f].max(1)
        for x,y,w,h in [(0,1536,448,192),(1256,1536,518,196)]:
            used=((lo<[x+w,y+h])&(hi>[x,y])).all(1).sum()
            if used:
                users[key,x]=used
    expected={((name+'_guard',HARDWARE),0):60 for name in RED}
    expected[FLARE,1256]=332
    assert users==expected,users


def apply(a,sheet,repack):
    check_tiles(a)
    channel(a,repack)
    stripes(a,sheet)
    red(a,sheet)
