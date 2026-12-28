# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 liner pressings, sill hardware and two opening canopy frames.

Coordinates here are right, forward, up in mm, local to the station for
the tubs and in pilot coordinates for the opening hoods. Drawing 1-68,
F-5F photos 13/14 and family photographs 11, 26, 27, 30, 32 and 33 inform
the folded edges, journals and side plates. Fillets and finishes are fits.
Preserve the two four-bar interfaces, the optic planes and the real flats.
"""
import numpy as np
from PIL import Image

SHELL='E3_shell_Paint_PBR'
HARDWARE='F2_hardware_Paint_PBR'
FINISH='F2_Finishes'
GRAY,BLACK,RUBBER,STEEL,ALLOY,GRIP,SHADOW,TRIM=range(8)
X,Y,Z=np.eye(3)


def unit(v):
    return v/np.maximum(1e-10,np.linalg.norm(v,axis=-1,keepdims=True))


def rfu(v):
    return v[:,[0,2,1]]*[1,-1,1]


def gltf(v):
    return v[:,[0,2,1]]*[1,1,-1]


def quad_indices(rows,cols):
    a=np.arange(rows*cols).reshape(rows,cols)[:-1,:-1].ravel()
    return np.vstack((np.c_[a,a+1,a+cols],np.c_[a+1,a+cols+1,a+cols]))


def tri_normals(p):
    return unit(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))


def cell(i,xy):
    return [128+256*i,128]+xy


def run(curve):
    return np.r_[0,np.cumsum(np.linalg.norm(np.diff(curve,axis=0),axis=1))]


class Form:
    """Keep each replacement within its original material source run."""
    def __init__(self,a,name,mat=SHELL,origin=(0,0,0)):
        self.key=name,mat
        v,n,self.uv,self.f=a.unpack(self.key)
        self.origin=np.array(origin)
        self.p=rfu(v)+self.origin
        self.n=rfu(n)
        self.keep=np.ones(len(self.f),bool)
        self.fresh=[]
        self.pieces=[]
        self.size=len(v)
        self.coat='FS_36231_DARK_GULL_GRAY' if mat==FINISH and name.endswith('Panels') else (
            a.parts[self.key]['extras']['source_runs'][0][0])

    def drop(self,verts,lo,hi=None):
        mask=verts[self.f].all(1)
        assert lo<=mask.sum()<=(lo if hi is None else hi),(self.key,lo,hi,mask.sum())
        assert self.keep[mask].all(),self.key
        self.keep[mask]=False
        return mask

    def piece(self,v,n,t,f):
        v=np.asarray(v,float)
        n=np.broadcast_to(n,v.shape)
        f=np.asarray(f,int)
        g=tri_normals(v[f])
        dots=(n[f]*g[:,None,:]).sum(2)
        assert (dots.prod(1)!=0).all() and np.min(dots.min(1)*dots.max(1))>0,(self.key,dots.min(1).argmax(),dots[np.where(dots.min(1)*dots.max(1)<=0)[0][:4]])
        q=dots[:,0]<0
        f=f.copy()
        f[q]=f[q,::-1]
        self.pieces.append(np.c_[v,n,t])
        self.fresh.append(self.size+f)
        self.size+=len(v)

    def grid(self,v,n,t):
        v=np.asarray(v,float)
        self.piece(v.reshape(-1,3),np.broadcast_to(n,v.shape).reshape(-1,3),
                   np.asarray(t).reshape(-1,2),quad_indices(*v.shape[:2]))

    def cap(self,v,n,t):
        j=np.arange(1,len(v)-1)
        self.piece(v,n,t,np.c_[j*0,j,j+1])

    def face_toward(self,q,direction):
        # A flipped triangle can pass a winding test if its stored normals
        # are also flipped. Check the direction relative to the installed seat.
        f=self.f[q]
        bad=tri_normals(self.p[f])@direction<0
        f[bad]=f[bad,::-1]
        self.f[q]=f
        self.n[np.unique(f)]=direction

    def finish(self,a,repack):
        rows=np.vstack([np.c_[self.p,self.n,self.uv],*self.pieces])
        v,n,t=rows[:,:3],rows[:,3:6],rows[:,6:]
        # Retain separate UV and hard-normal seams, sharing identical chart vertices.
        _,ix,rev=np.unique(np.c_[((v-self.origin)*.001).astype("f"),n.astype("f"),t.astype("f")],
                           axis=0,return_index=True,return_inverse=True)
        index=ix[rev.ravel()]
        extra=None
        if self.fresh:
            f=np.vstack(self.fresh)
            # Check the actual float32 positions and half precision UVs.
            tri=((v-self.origin)*.001).astype('f').astype(float)[f]*1000
            area=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
            assert np.min(np.linalg.norm(area,axis=1))>.0001,self.key
            assert ((unit(area)[:,None,:]*n[f]).sum(2)>.001).all(),self.key
            uv=t.astype('f2').astype(float)[f]
            b=uv[:,1:]-uv[:,:1]
            det=b[:,0,0]*b[:,1,1]-b[:,0,1]*b[:,1,0]
            assert np.all(abs(det)>.001),(self.key,(det==0).sum(),uv[det==0][:1])
            extra=(self.coat,index[f])
        repack(a,self.key,gltf(v-self.origin),gltf(n),t,index[self.f],self.keep,extra)


# a,b are the straight flanks, then sill, crown, endpoints of the upper
# flat, quadrant heights and lamp station. Check each against the export.
BAYS=(
 ((105,256,-492,-365,177,195,51,72,187),(298,544,-475,-312,431,452,83,125,452)),
 ((136,300,-493,-367,204,228,71,62,216),(528,677,-470,-315,611,626,56,79,618)),
 ((100,245,-494,-368,170,185,53,70,183),(340,546,-476,-310,440,457,72,108,448)),
 ((145,304,-492,-376,202,227,65,55,214),(541,675,-462,-321,604,622,52,63,612)))


def aperture(skin,wall,base,side,k,bay):
    a,b,sill,top,lo,hi,h,g,lamp=bay
    def draw(x,d):
        t=np.arange(13)*np.pi/24
        y=np.r_[b,hi+(b-hi)*np.cos(t),lo-(lo-a)*np.sin(t),a]
        z=np.r_[sill,top-h*(1-np.sin(t)),top-g*(1-np.cos(t)),sill]
        return np.c_[np.full_like(y,side*x),
                     y+d*(1-2*(y-a)/(b-a)),z-d*(z-sill)/(top-sill)]
    lip,shoulder,rear=draw(435,0),draw(436.5,1.71),draw(448.5,4.56)
    edge=np.r_[0,1:14:2,14:27:2,27]
    # Double the angular samples on each tangent quadrant, retaining
    # all the original straight edges and the affine physical projection.
    x,y,z=wall.p.T
    u,v=wall.uv.T
    old=(abs(x-side*435)<.001)&(v>934+274*k)&(v<1190+274*k)&(u>140)&(u<1036)
    ids=np.flatnonzero(old)
    plane=old[wall.f].all(1)
    wall.face_toward(plane,-side*X)
    for j in np.r_[1:13:2,14:26:2]:
        distance=np.linalg.norm(wall.p[ids,None]-lip[None,[j,j+2]],axis=2)
        assert np.max(np.min(distance,axis=0))<.002
        near=distance.min(1)<.002
        match=plane&(np.isin(wall.f,ids[near]).sum(1)==2)
        row,=np.flatnonzero(match)
        assert wall.keep[row]
        wall.keep[row]=False
        p=wall.p[wall.f[row]]
        far=np.max(np.min(np.linalg.norm(p[:,None]-lip[None,[j,j+2]],axis=2),axis=1))
        assert far>2
        other=p[np.argmax(np.min(np.linalg.norm(p[:,None]-lip[None,[j,j+2]],axis=2),axis=1))]
        p=np.vstack((lip[j:j+3],other))
        uv=[725,763+274*k]-.81*p[:,1:]
        wall.piece(p,-side*X,uv,[[0,1,3],[1,2,3]])
    x,y,z=skin.p.T
    original=np.vstack((lip[edge],shoulder[edge],rear[edge]))
    near=(side*x>=434.99)&(side*x<=448.51)&(y>=a-.1)&(y<=b+.1)&(z>=sill-.1)&(z<=top+.1)
    hit=np.zeros(len(x),bool)
    hit[near]=(np.linalg.norm(skin.p[near,None]-original[None],axis=2).min(1)<.002)
    skin.drop(hit,60)
    tangent=unit(np.gradient(lip,axis=0))
    inward=unit(np.cross(X,tangent))
    # An unbroken rolled highlight along the edge, with a much steeper
    # return into the shaded pocket. The old seams faced in both directions.
    normals=[unit(inward*.11-side*X),unit(inward-side*X*.39),unit(inward-side*X*.19)]
    s=run(lip)
    uv=[np.c_[12+232*s/s[-1],np.full(len(s),j)] for j in (94,101,142)]
    skin.grid([lip,shoulder,rear],normals,uv)
    # One planar backing including a tail hidden by the lower flange.
    x,y,z=base.p.T
    sel=(abs(side*x-448.5)<.002)&(y>a)&(y<b)&(z> -512)&(z<top)&(base.uv[:,0]<1752)
    base.drop(sel,16)
    p=np.vstack((rear,[side*448.5,a+4.56,-511],[side*448.5,b-4.56,-511]))
    uv=np.c_[1552.5+196*(p[:,1]-a)/(b-a),2016.5-268*(p[:,2]+511)/(top+511)]
    # Fan from the centre instead of triangulating across collinear flanks.
    c=np.array([side*448.5,(a+b)/2,(top+sill)/2])
    j=np.arange(len(p))
    base.piece(np.vstack((p,c)),-side*X,np.vstack((uv,uv.mean(0)+(c[1:]-p.mean(0)[1:])*[196/(b-a),-268/(top+511)])),
               np.c_[j,np.roll(j,-1),j*0+len(p)])
    shade(skin,side,lamp,top)


def shade(skin,side,y,z):
    # The existing tilted glass and all four vertices stay put. Form
    # a folded lip and narrow the front of the bezel above the optic.
    x,u,h=skin.p.T
    old=(abs(x*side-440.6)<8)&(abs(u-y)<14.1)&(h<z-8)&(h>z-24)
    skin.drop(old,24)
    def ring(w,top=False,bevel=False):
        q=[(-1,-1),(-1,1),(.77,1),(1,.84),(1,-.84),(.77,-1)]
        out=[]
        for i,j in q:
            if top:
                # The short end of the rolled arch sits below its centre.
                # Leave a continuous metal seat behind both upper corners.
                out.append([side*(440.6-7.9*i),y+j*w,z-7.35-1.65*i-(.46 if i==-1 else 0.)])
            else:
                d=.62 if bevel else 0.
                out.append([side*(440.6-(7.9-d)*i),y+j*w,z-18+(5.8-d*.73)*i-(.39 if bevel else 0.)])
        return np.array(out)
    a=ring(14,True)
    b=ring(14)
    c=ring(13.42,bevel=True)
    # Terminate the back directly on the metal sheet at X = 448.5.
    d=np.array([[side*446.71,y-11,z-21.46],[side*446.71,y+11,z-21.46],
                [side*435.45,y+11,z-13.2],[side*435.45,y-11,z-13.2]])
    n=unit(Z-side*.209*X)
    skin.cap(a,n,cell(1,(a[:,:2]-[side*440.6,y])*5))
    normal=unit(np.array([[0,-1,0],[0,1,0],[-.45*side,1,0],
                          [-side,.3,0],[-side,-.3,0],[-.45*side,-1,0]]))
    order=[1,2,3,4,5,0]
    s=run(a[order])
    skin.grid([a[order],b[order]],normal[order],
              [cell(1,np.c_[3*s-79,h[order]*4-5]) for h in (a[:,2]-z,b[:,2]-z)])
    down=unit(-side*.73*X-Z)
    outside=unit(normal+.34*down)
    outside[:2]=unit(outside[:2]+side*X)
    order=[0,1,2,3,4,5,0]
    s=run(b[order])
    skin.grid([b[order],c[order]],[outside[order],unit(.23*outside+down)[order]],
              [cell(7,np.c_[s*2.1-80,np.full(len(s),q)]) for q in (-20,0)])
    # Keep the 22 mm inner opening rectangular so the lens is seated.
    p=np.vstack((c,d))
    faces=[[0,1,6],[1,7,6],[1,2,7],[2,3,8],[2,8,7],
           [3,4,8],[4,9,8],[4,5,9],[5,6,9],[5,0,6]]
    skin.piece(p,down,cell(6,(p[:,:2]-[side*440.6,y])*6),faces)

def turn(part,centre,axis,profile,count,tile,cap=None,slots=False):
    # Each station is axial run, radius, and normal angle from the
    # radial direction. Use separate charts on the two sides of a lip.
    axis=np.asarray(axis)
    u=np.roll(abs(axis),1)
    b=np.cross(axis,u)
    angle=np.arange(count+1)*2*np.pi/count
    xy=np.c_[np.cos(angle),np.sin(angle)]
    xy[-1]=xy[0]
    radial=xy@np.array([u,b])
    rows=[]
    normals=[]
    tex=[]
    for i,(d,r,q) in enumerate(profile):
        t=np.deg2rad(q)
        rows.append(centre+axis*d+radial*r)
        normals.append(np.sin(t)*axis+np.cos(t)*radial)
        tex.append(np.c_[np.linspace(13,243,count+1)+tile*256,
                         np.full(count+1,24+184*i/(len(profile)-1))])
    part.grid(rows,normals,tex)
    if cap is not None:
        uv=cell(cap,91*xy[:-1]) if not slots else [1928,696]+108*xy[:-1]
        part.cap(rows[-1][:-1],axis,uv)


def screw(part,p,axis,r):
    u=np.roll(abs(axis),1)
    b=np.cross(axis,u)
    theta=np.arange(12)*np.pi/6
    xy=np.c_[np.cos(theta),np.sin(theta)]
    radial=xy@np.array([u,b])
    j=np.arange(12)
    part.piece(np.vstack((p+r*radial-.019*axis,p+.42*axis)),np.vstack((unit(axis+.23*radial),axis)),
               np.vstack(([1928,696]+105*xy,[1928,696])),np.c_[j,np.roll(j,-1),j*0+12])


def plate(shape,p,q,axis,body,paint,lip):
    # Two planar caps on a continuous developed side. True planes on
    # the bearing lands, variably radiused bends around the free end.
    from cheekwork import triangulate
    a=np.asarray(shape)
    u=np.roll(abs(axis),1)
    v=np.cross(axis,u)
    start=a@np.array([u,v])
    s=run(np.vstack((a,a[:1])))
    w=np.diff(np.vstack((a,a[:1])),axis=0)
    normals=unit(w[:,::-1]*[1,-1])@np.array([u,v])
    if np.sum(a[:,0]*w[:,1]-a[:,1]*w[:,0])<0:
        normals=-normals
    ns=unit(normals+np.roll(normals,1,axis=0))
    n=np.vstack((ns,ns[:1]))
    sides=[np.vstack((start,start[:1]))+at*axis for at in (p,q)]
    body.grid(sides,n,[cell(lip,np.c_[212*s/s[-1]-106,np.full(len(s),d)]) for d in (-28,28)])
    uv=cell(paint,(a-a.mean(axis=0))*94/np.max(abs(a-a.mean(axis=0))))
    indices=triangulate(a)
    for h,d in ((p,-1),(q,1)):
        body.piece(start+h*axis,axis*d,uv,indices)


def wells(skin,rear):
    from cheekwork import triangulate
    x,y,z=skin.p.T
    u,v=skin.uv.T
    depth=1014 if rear else 1064
    plates=(u>1090)&(v>1075)
    for side in (-1,1):
        face=plates&(abs(x*side-285.875)<.002)
        skin.face_toward(face[skin.f].all(1),-side*X)
        # The top return is an extrusion. Replace the three straight
        # chords with a tangent bend and a small rolled cockpit edge.
        q=(x*side>74)&(x*side<298)&(y>704)&(y<924)&(z>=-595.01)&(z<=-498.9)&(u>1544)&(u<1784)
        skin.drop(q,35,50)
        t=np.linspace(0,np.pi/2,10)
        xz=np.vstack(([74.8,-506],np.c_[249+31*np.sin(t),-538+32*np.cos(t)],[282,-595]))
        n=np.vstack(([0.,-1.],unit(np.c_[-32*np.sin(t),-31*np.cos(t)]),[-1.,0.]))
        points=np.c_[xz[:,0]*side,xz[:,0]*0,xz[:,1]]
        normals=np.c_[n[:,0]*side,n[:,0]*0,n[:,1]]
        lengths=run(points)
        rows=[points-normals*1.8+705*Y,points+707*Y,points+923*Y]
        s=12+232*lengths/lengths[-1]
        skin.grid(rows,[unit(.09*normals-Y),unit(normals-.18*Y),normals],
                  [np.c_[s+SHADOW*256,np.full(len(s),j)] for j in (10,15,236)])
        # Complete the outer flange and the hidden return at the far end.
        for j,d in ((0,-1),(-1,1)):
            pts=np.vstack((rows[j],[[297*side,rows[j][0,1],-595],[297*side,rows[j][0,1],-499],
                                    [74.8*side,rows[j][0,1],-499]]))
            uv=cell(GRAY if j==0 else SHADOW,(pts[:,[0,2]]-[186*side,-547])*.96)
            skin.piece(pts,d*Y,uv,triangulate(pts[:,[0,2]]))
        profile=np.array([[282*side,-595],[297*side,-595],[297*side,-499],[74.8*side,-499],[74.8*side,-506]])
        a0=profile.copy()
        a0[0,0]+=1.8*side
        a0[-1,1]+=1.8
        def pts(xz,d):
            return np.c_[xz[:,0],np.full(len(xz),d),xz[:,1]]
        path=[pts(a0,705),pts(profile,707),pts(profile,923)]
        normals=[-Z,side*X,Z,-side*X]
        for i,normal in enumerate(normals):
            qq=np.array([p[i:i+2] for p in path])
            if i in (1,2):qq=qq[[0,2]]
            skin.grid(qq,normal,[cell(SHADOW,np.array([[-65,h[0,1]-812],[65,h[1,1]-812]])) for h in qq])
    skin.drop(plates&(y>970),14,44)
    # Restore both full cover faces. The earlier cull left only a single
    # triangle on one rear plate. Keep the projected countersinks affine.
    scale=(444/440 if rear else 211.4/276)
    for s in (-1,1):
        j=np.repeat(np.arange(4),4)
        t=np.pi/2*j+np.tile(np.linspace(0,np.pi/2,4),4)
        xy=np.c_[np.cos(t),np.sin(t)]
        centre=np.sign(np.c_[np.cos(j*np.pi/2+.5),np.sin(j*np.pi/2+.5)])
        xz=centre*[71*scale-18,70]+18*xy
        p=np.c_[s*174*scale+xz[:,0],np.full(len(xz),depth+7.9),xz[:,1]-391]
        skin.cap(p,-Y,[1568,1560]+xz*[471/(71*scale),-479/88])
    # Seat each end on its vertical hat section. Previously the flat bars
    # projected past the outer uprights into empty space.
    outer=np.max(abs(x[(abs(y-depth)<.002)&(abs(z+855)<.002)]))-8.25
    assert abs(outer-(278.51 if rear else 211.4))<.05
    for height in (-263,-518,-806):
        old=(abs(z-height)<10.55)&(abs(y-depth+3)<3.02)&(u>1544)&(u<1784)
        skin.drop(old,4,12)
        # The outer face has a relieved edge. Keep the full-height
        # rear bearing surface in contact with the four vertical ribs.
        profile=np.array([(0,-10.5),(-4.8,-10.5),(-6,-9.3),(-6,9.3),(-4.8,10.5),(0,10.5)])
        plate(profile+[depth,height],-outer-7.8,outer+7.8,X,skin,SHADOW,GRAY)
        for s in (-1,1):
            screw(skin,np.array([outer*s,depth-6,height]),-Y,3.68)


def catches(skin,side):
    x,y,z=skin.p.T
    u,v=skin.uv.T
    # Preserve the tongue slot of 32 mm, and both ends of the 12 mm
    # cross-pin. Only the outer cap and the fixed cheeks are re-formed.
    for direction in (-1,1):
        dist=(y-248)*direction
        old=(x*side>398)&(x*side<420)&(z< -231)&(z> -262)&(dist>15.98)&(dist<22.02)&(u>1030)&(u<1273)
        skin.drop(old,20,28)
        # A tangent return around the pin and a flat foot on the liner.
        t=np.linspace(0,np.pi,9)
        face=np.vstack(([419.3,-260],[411.9,-259.5],[406.4,-257.9],
                        np.c_[408.2-9.2*np.sin(t),-246+11.8*np.cos(t+np.pi)],
                        [414.8,-234.2],[419.3,-236.8]))
        # Cross-plane axes are up and right. Pin radius and cap radius
        # fit within the footprint of either handed bracket at both faces.
        assert np.min(np.linalg.norm(face-[407,-247],axis=1))>7
        a,b=sorted((248+16*direction,248+22*direction))
        plate(face[:,::-1]*[1,side],a,b,Y,skin,TRIM,ALLOY)
        cap=(abs(x*side-407)<6.02)&(abs(z+247)<6.02)&(dist>=21.99)&(dist<23.6)
        skin.drop(cap,20,22)
        turn(skin,np.array([side*407,248+22*direction,-247]),direction*Y,
             [(0,6,3),(1.42,5.11,57)],14,STEEL,STEEL,True)


def paint_pocket(a,sheet):
    # Only the eight lamp backs reference this cell. Deepen the upper
    # rebate, the toe and the two sheltered edges on the physical chart.
    from tread import indexed
    y,x=np.indices((285,213))
    u=(x-106)/98
    v=(y-8)/268
    shoulder=np.exp(-np.maximum(0,1-abs(u))*21)
    upper=np.exp(-np.maximum(0,v)*6.9)
    lower=np.exp(-np.maximum(0,1-v)*12)
    dust=np.exp(-((v-.77)/.17)**2)
    well=np.clip(.56*shoulder+.84*upper+.7*lower,0,1)
    paint=42-19*well+6*dust
    rough=162+15*well+8*dust
    ao=234-88*well
    rgb=np.rint(paint[:,:,None]/3)*3+[0,4,8]
    orm=np.rint(np.stack((ao,rough,np.full_like(ao,21)),axis=2)/7)*7
    indexed(sheet(a,2),rgb.astype('uint8'),1544,1740)
    sheet(a,1).paste(Image.fromarray(orm.astype('uint8')),(1544,1740))



def arm(body,x,dy,dz,span,neck_h,h):
    # Moving links in their own pivot space. Keep the two station
    # centres, true bore and 7 mm bearing widths. Lay each web flat
    # on its paint, and develop the narrow return around the shoulder.
    assert len(body.f)==368
    body.keep[:]=False
    end=Y*dy+Z*dz
    reach=np.linalg.norm(end)/2
    t=np.arange(11)*np.pi/10+np.pi/2
    arc=h*np.c_[np.cos(t),np.sin(t)]
    shape=np.vstack(([reach,0],[reach,span],[19,neck_h],arc,[19,-neck_h],[reach,-span]))
    edge=np.r_[0:3,3+np.rint(np.arange(7)*10/6).astype(int),14:17]
    # Triangulate the flats out from the unchanged 12-point hole.
    faces=[]
    for i in range(12):
        j=(i+1)%12
        faces.append((edge[i],16+i,16+j))
        for k in range(edge[i],edge[i+1]):
            faces.append((k,(k+1)%16,16+j))
    alpha=np.arange(13)*np.pi/6
    bore=np.c_[np.cos(alpha),np.sin(alpha)]
    bore[-1]=bore[0]
    assert 5.45*np.cos(np.pi/12)-4.75>.51
    s=run(shape[1:])
    for side in (-1,1):
        for foot,u in ((np.zeros(3),unit(end)),(end,-unit(end))):
            basis=np.array([u,np.cross(X,u)])
            outer=shape@basis
            hole=bore@basis
            profile=np.vstack((outer,hole[:-1]*5.45))
            p=foot+X*side*x
            levels=np.stack((profile+p,profile+p+7*side*X))
            # Flat from end to end. The chart has no radial fan or
            # specular break on the plane at the halfway join.
            for level,d in zip(levels,(-1,1)):
                body.piece(level,d*side*X,cell(GRAY,(level[:,1:]-end[1:]/2)*.51),faces)
            radial=unit(np.vstack(([0.,1.],[0.,1.],arc,[0.,-1.],[0.,-1.])))@basis
            body.grid(levels[:,1:16],radial,[cell(TRIM,np.c_[214*s/s[-1]-107,np.full(len(s),v)])
                                            for v in (-5,5)])
            body.grid(levels[:,np.r_[16:28,16]],-hole,
                      [cell(SHADOW,np.c_[np.linspace(-106,106,13),np.full(13,v)]) for v in (-21,21)])


def grab(frame):
    # The rear bow has a round tube set on two flats. Derive the
    # bearing station from the actual feet and resolve both elbows.
    x,y,z=frame.p.T
    u,v=frame.uv.T
    hit=(abs(x)<68.5)&(abs(y+864)<6.05)&(z>247)&(z<289)&(u>=1800)&(v>100)&(v<155)
    sel=frame.drop(hit,248)
    levels=z[frame.f[sel]]
    heel,low=levels.max(),levels.min()+6.04
    width=399*np.sin(np.pi/20)
    radius=13.55
    run_x=width-radius
    centre=[[-width,-864,heel]]
    bend=[-np.pi/2]
    for side in (-1,1):
        t=np.linspace(0,np.pi/2,7)+(side-1)*np.pi/4
        for q in t:
            centre.append([side*run_x+radius*np.sin(q),-864,low+radius*(1-np.cos(q))])
            bend.append(q)
    centre.append([width,-864,heel])
    bend.append(np.pi/2)
    alpha=np.arange(13)[None,:]*np.pi/6
    t=np.asarray(bend)[:,None]
    n=np.stack(np.broadcast_arrays(-np.sin(alpha)*np.sin(t),np.cos(alpha),np.sin(alpha)*np.cos(t)),axis=-1)
    p=np.array(centre)[:,None]+6.04*n
    p[:,-1]=p[:,0]
    n[:,-1]=n[:,0]
    s=run(np.array(centre))
    tex=np.stack(np.meshgrid(np.linspace(-23,23,13),218*s/s[-1]-109),axis=-1)
    frame.grid(p,n,cell(TRIM,tex))


def socket(bow,centre):
    # Empty detachable lamp socket. The recess ends on the backplate,
    # the bright chamfer has a rolled corner then a dark cylindrical bore.
    x,y,z=(bow.p-centre).T
    r=np.hypot(y,z)
    near=np.min(abs(r[:,None]-[7.46,6.84,5.28]),axis=1)<.005
    bow.drop(near&(x>=-7.41)&(x<.01),106)
    turn(bow,centre,-X,[(0,7.46,1),(4.93,7.46,7),(7.4,6.84,52),(7.4,5.28,96)],20,ALLOY)
    turn(bow,centre,-X,[(7.4,5.28,155),(.7,5.28,180)],20,SHADOW,SHADOW)


def outlet(fixed,bell,vane,rear):
    # Rebuild both brushed bands in their original charts. Preserve
    # the hidden 16-sided back skirt which touches the shadow plate.
    pivot=np.array([-405.7,-1040 if rear else 390,-75 if rear else -205])
    x,y,z=(fixed.p-pivot).T
    front=(fixed.uv[:,0]>1000)&(np.abs(np.hypot(y,z)-19.78)>.01)
    fixed.drop(front,96)
    count=24
    t=np.linspace(0,2*np.pi,count+1)
    c,s=np.cos(t),np.sin(t)
    s[-1]=0
    radial=np.outer(c,Y)+np.outer(s,Z)
    def band(body,p,q,m,n,lo,hi):
        u,v=(1068.5,1904.5) if body is fixed else (437.5,509.5)
        tex=[np.c_[np.linspace(u,u+222,len(t)),np.full(len(t),v-156*r)] for r in (lo,hi)]
        body.grid([p,q],[m,n],tex)
    roll=unit(radial+.32*X)
    edge=unit(.66*radial+X)
    end=unit(X-.39*radial)
    p,q,r,h=[pivot+d*X+radius*radial for d,radius in ((0,20.64),(4.08,19.37),(4.23,18.2),(1.26,18.2))]
    band(fixed,p,q,roll,edge,0,.39)
    band(fixed,q,r,edge,end,.39,.56)
    band(fixed,r,h,unit(-radial+.31*X),-radial,.85,1.)
    # Circle-to-polygon clearance and positive capture at every setting.
    assert 18.2*np.cos(np.pi/count)-17.32>.72
    assert 18.91*np.cos(np.pi/count)-18.2>.54
    assert len(bell.f)==206 and len(vane.f)==10
    bell.keep[:]=False
    a=np.deg2rad(24)
    axis=np.cos(a)*X-np.sin(a)*Y
    tangent=np.cos(a)*Y+np.sin(a)*X
    slant=np.outer(c,tangent)+np.outer(s,Z)
    p,q,r=[h*X+radius*radial for h,radius in ((.49,18.91),(1.24,17.32),(5.23,17.32))]
    lip,rim,mouth,well=[h*axis+radius*slant for h,radius in ((13.9,14.3),(14.9,13.43),(14.91,11.3),(7.2,11.3))]
    # The oblique transition changes inclination around the perimeter.
    start=unit(np.cross(-np.outer(s,Y)+np.outer(c,Z),lip-r))
    last=unit(np.cross(-np.outer(s,tangent)+np.outer(c,Z),lip-r))
    mean=unit(start+radial)
    bevel=unit(slant+.92*axis)
    shoulder=unit(last+bevel)
    land=unit(bevel+axis)
    band(bell,p,q,unit(X+.47*radial),unit(X+.47*radial),.91,.99)
    band(bell,q,r,radial,mean,.04,.23)
    band(bell,r,lip,mean,shoulder,.23,.43)
    band(bell,lip,rim,shoulder,land,.43,.56)
    band(bell,rim,mouth,land,unit(axis-.13*slant),.56,.65)
    band(bell,mouth,well,unit(-slant+.33*axis),-slant,.65,.97)
    bell.cap(well[:-1],axis,[747.5,417.5]+64*np.c_[c[:-1],-s[:-1]])
    # Seat the vane at each of the new flats. The control axis, datum
    # and diameter stay fixed, including the 24 degree delivery angle.
    u=np.abs(vane.p@tangent)
    assert np.max(abs(abs(vane.p[:,2])+u*np.tan(np.pi/16)-11.3))<.001
    vane.p[:,2]=np.sign(vane.p[:,2])*(11.3-u*np.tan(np.pi/count))


def rocker(body,side):
    # Closed-end torque link. Carry a smooth radius around the upper
    # pin and the long cored slot without moving the heel or the ears.
    x,y,z=body.p.T
    body.drop((x*side>=373.99)&(x*side<=387.41)&(y>-1842)&(z>=-149.01)&(z<=36.01),92)
    land=np.array([(-1839,-149),(-1818,-148),(-1805,-107),(-1793,-68),
                   (-1736,6),(-1730,27),(-1737,36),(-1750,35),
                   (-1762,21),(-1813,-54),(-1822,-72),(-1836,-121)])
    slot=np.array([(-1808,-65),(-1804,-64),(-1799,-59),(-1790,-47),
                   (-1757,-4),(-1754,5),(-1757,8),(-1761,7),
                   (-1768,-1),(-1803,-51),(-1808,-58),(-1809,-62)])
    def blend(p):
        # Two short flats either side of each tangent, rolling over the eye.
        f=.225
        r=p[3:10]
        core=np.stack((p[4:9]*(1-f)+r[:-2]*f,p[4:9]*(1-f)+r[2:]*f),axis=1)
        return np.vstack((p[:4],core.reshape(-1,2),p[9:]))
    outer,inner=blend(land),blend(slot)
    j=np.r_[0:17,0]
    def xyz(a,d):
        return np.column_stack((np.full(len(a),d*side),a))
    for row,d in [(374,-1),(387.4,1)]:
        p=np.array([xyz(a[j],row) for a in (outer,inner)])
        body.grid(p,X*d*side,cell(GRAY,(p[:,:,1:]-[-1780,-54])*1.04))
    for loop,sgn,paint in ((outer,1,TRIM),(inner,-1,SHADOW)):
        tangent=unit(np.diff(loop[j],axis=0))
        n=unit(tangent+np.roll(tangent,1,axis=0))[:,::-1]*[sgn,-sgn]
        normals=np.c_[np.zeros(len(j)),n[j]]
        s=run(loop[j])
        body.grid([xyz(loop[j],x) for x in (374,387.4)],
                  [unit(normals-.19*side*X),unit(normals+.19*side*X)],
                  [cell(paint,np.c_[214*s/s[-1]-107,np.full(len(s),v)]) for v in (-8,8)])


def pressure_cheek(frame,side):
    # The aft pressure frame is raked. Re-form the raised flange, the
    # machined chamfer, the bore and its seat in un-raked coordinates.
    x,y,z=frame.p.T
    y=y+440+.28*(z+91.7)
    x,z=side*x-278,z-6
    ellipse=abs(np.hypot((x+34*z/81)/51,z/81)-1)<.0001
    r=np.hypot(x,z)
    rim=ellipse&((abs(y+1730.9)<.002)|(abs(y+1716)<.002))
    seat=((abs(r-24)<.002)&((abs(y+1718)<.002)|(abs(y+1730.35)<.002)))
    rim|=(abs(r-26)<.002)&(abs(y+1716)<.002)
    frame.drop(rim|seat,176)
    angle=np.linspace(0,2*np.pi,29)
    c,s=np.cos(angle),np.sin(angle)
    s[-1]=0
    def ring(y,r=0):
        x,z=(r*c,r*s) if r else (51*c-34*s,81*s)
        return np.c_[side*(278+x),y-440-.28*(z+97.7),z+6]
    a,b,h,k,m=ring(-1730.9),ring(-1716),ring(-1716,26),ring(-1718,24),ring(-1730.35,24)
    def rake(v):
        return unit(v+np.outer(v[:,1]*.28,Z))
    cast=np.c_[side*81*c,0*c,51*s+34*c]
    radial=np.c_[side*c,0*c,s]
    front=unit(Y+.28*Z)
    edge=rake(unit(cast)+.19*Y)
    inner=rake(Y-.31*radial)
    lip=rake(.27*Y-radial)
    bore=rake(-radial)
    def wrap(plane,paint):
        s=run(plane[0])
        d=105*np.linalg.norm(plane[0][0]-plane[1][0])/s[-1]
        return [cell(paint,np.c_[218*s/s[-1]-109,np.full(len(s),v)]) for v in (-d,d)]
    frame.grid([a,b],[rake(cast),edge],wrap([a,b],TRIM))
    frame.grid([b,h],[unit(.13*edge+front),inner],
               [cell(GRAY,(p[:,[0,2]]-[278*side,6])*1.28) for p in (b,h)])
    frame.grid([h,k],[inner,lip],wrap([h,k],GRAY))
    frame.grid([k,m],[lip,bore],wrap([k,m],SHADOW))
    frame.cap(m[:-1],front,cell(RUBBER,90*np.c_[side*c[:-1],s[:-1]]))


def apply(a,sheet,repack):
    paint_pocket(a,sheet)
    for name,args in (('PilotCanopy_Balance',(388,-279,-69,19,15,13.4)),
                      ('PilotCanopy_Stay',(398.6,-313,-78,8.5,9.5,11.5)),
                      ('InstructorCanopy_Balance',(388,-372,-101,12,11,12.5))):
        link=Form(a,name)
        arm(link,*args)
        link.finish(a,repack)
    torque=Form(a,'TandemCanopy_Clamshell',origin=(0,-1833,-218))
    bow=Form(a,'WindscreenBow_Front')
    socket(bow,np.array([377.05845,574,-149.96598]))
    for rear,station in enumerate(('Front','Rear')):
        name='Instructor' if rear else 'Pilot'
        skin=Form(a,'CockpitTub_'+station)
        wall=Form(a,name+'_Panels',FINISH)
        base=Form(a,'CockpitTub_'+station,HARDWARE)
        origin=(0,-2114,-76) if rear else (0,-776,-36)
        fixed=Form(a,name+'Canopy_Frame',HARDWARE,origin)
        bell=Form(a,'CanopyAir_'+station,FINISH)
        vane=Form(a,'CanopyAir_'+station)
        outlet(fixed,bell,vane,rear)
        if rear:
            frame=Form(a,'InstructorCanopy_Frame',origin=origin)
            grab(frame)
            socket(frame,np.array([383.50526,-864,-12.61247]))
            for side in (-1,1):
                rocker(torque,side)
                pressure_cheek(frame,side)
            frame.finish(a,repack)
        for side in (-1,1):
            k=rear*2+int(side>0)
            for bay in BAYS[k]:
                aperture(skin,wall,base,side,k,bay)
            catches(skin,side)
        wells(skin,rear)
        for part in (skin,wall,base,fixed,bell,vane):
            part.finish(a,repack)
    torque.finish(a,repack)
    bow.finish(a,repack)
