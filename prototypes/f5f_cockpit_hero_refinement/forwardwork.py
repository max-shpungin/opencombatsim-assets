# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Station-local F-2 panel edges, bedding rings and padded glare shields.
All dimensions in mm, +X starboard, +Y up, +Z toward the occupant. The
optional APQ rubber hood is a different assembly and is never selected.
"""
import numpy as np
from PIL import Image
from generate import unit
from tread import smooth,bell,field


def swatch(a,sheet,xy,color,response,height,scale):
    # OpenGL normals. The vertical image axis runs down the UV chart.
    dy,dx=np.gradient(height)
    normal=128+127*unit(np.stack([-dx*scale,dy*scale,np.ones_like(dx)],axis=2))
    for i,data,step in ((28,response,[10,10,9]),(29,color,4),(30,normal-128,10)):
        data=np.rint(data/step)*step+(128 if i==30 else 0)
        sheet(a,i).paste(Image.fromarray(np.clip(data,0,255).astype('uint8')),xy)


def finish(a,sheet):
    # Rolled black skin over foam, pressed seam, painted steel keeper and
    # matte underlining. One continuous chart around the entire return.
    y,x=np.indices((110,902),dtype=float)
    noise=field(x,y,1.1,574)
    wear=field(x,y,38,909)
    grain=field(x,y,3.4,454)
    upper=smooth((30-y)/2)
    shank=smooth((y-34)/10)*smooth((80-y)/8)
    throat=bell((y-31)/2.1)+.8*bell((y-82)/2)
    contact=shank*bell((y-52)/17)*smooth(.7+.47*wear)
    turn=bell((y-26)/1.15)*smooth(-.06+.46*grain+.43*wear)
    crease=bell((y-65+.55*grain)/1.3)
    # Slight pucker at the folded seam. The stitches are individual short
    # lengths of black thread with a depression at the end of each pass.
    seam=bell((y-68+.38*grain)/.97)
    d=(x+.4*wear)%6-3
    cord=seam*smooth((2.9-abs(d))*1.4)
    hole=seam*bell((abs(d)-2.58)/.66)
    soft=shank*(2*wear+2*noise+grain)
    g=24+8*upper+9*shank+soft+6*contact+47*turn-19*throat-14*crease+19*cord-14*hole
    g+=upper*(1.8*grain+2*noise+4*wear)-8*smooth((y-83)/14)
    color=np.stack((g,g+2-.9*shank,g+5-3*shank),axis=2)
    response=np.stack((255-113*throat-58*crease-84*hole,
        177-30*upper-25*contact+8*noise*shank-36*turn+14*crease,
        4+38*upper+109*turn),axis=2)
    height=.036*shank*noise+.045*grain*shank+.04*upper*noise-.5*throat-.27*crease+.22*cord-.18*hole
    swatch(a,sheet,(1118,1926),color,response,height,1.35)

    # Cross-drive heads on a dished shoulder. No screen-space decals.
    yy,xx=np.indices((96,96),dtype=float)
    x,y=(xx-47.5)/39,(yy-47.5)/39
    r=np.hypot(x,y)
    chip=field(xx,yy,4,638)
    cut=smooth((.103-np.minimum(abs(x),abs(y)))*27)*smooth((.53-r)*19)
    well=bell((r-.79)/.058)
    rim=bell((r-.69)/.087)
    z=.025*chip-.62*cut-.17*well+.05*rim
    for j,base in enumerate((64,113,43)):
        tint=base+chip*4-45*well+rim*(29+chip*12)-14*smooth((r-.85)*7)
        tint*=1-.86*cut
        color=np.stack([tint,tint+3,tint+6],axis=2)
        response=np.stack([255-143*cut-80*well,126+14*chip+55*cut-25*rim,85+59*rim-68*cut],axis=2)
        swatch(a,sheet,(1712+j*102,332),color,response,z,8)

    # Section of a black bedding ring and a blued sheet-metal edge.
    y,x=np.indices((160,304),dtype=float)
    p=field(x,y,4.8,615)
    wear=field(x,y,18,311)
    ridge=bell((y-44)/6)*smooth(.78+.43*p+.39*wear)
    seal=bell((y-24)/10)
    metal=smooth((y-73)/6)
    roll=bell((y-113)/6)*smooth(.78+.5*p+.42*wear)
    g=26+2*p+4*wear+26*ridge-12*seal+metal*(27+48*roll+20*bell((y-95)/14))
    color=np.stack([g,g+2,g+5],axis=2)
    response=np.stack([244-85*seal,164-29*metal-42*roll-32*ridge,
                       14+41*metal+98*roll+27*ridge],axis=2)
    swatch(a,sheet,(1712,444),color,response,.04*p+roll*.08,1.6)


def rivet(center,axis,radius,angle,cell=0,n=10):
    axis=unit(np.asarray(axis))
    across=unit(np.cross([0,1,0] if abs(axis[1])<.8 else [0,0,1],axis))
    up=np.cross(axis,across)
    theta=np.arange(n)*2*np.pi/n
    radial=np.outer(np.cos(theta),across)+np.outer(np.sin(theta),up)
    pos=np.vstack((center+radius*radial-.13*axis,center+radius*.38*axis))
    norm=np.vstack((unit(.78*radial+axis),axis))
    uv=np.vstack((np.array([np.cos(theta+angle),-np.sin(theta+angle)]).T,[0,0]))
    faces=np.array([[j,(j+1)%n,n] for j in range(n)])
    return pos,norm,[1760+102*cell,380]+39*uv,faces


def strip(rows,uv):
    # Each successive row is a course along an edge. Clockwise through
    # the depth of the lip, counter-clockwise around an instrument.
    w=len(rows[0])
    index=np.arange((len(rows)-1)*w).reshape(-1,w)[:,:-1].ravel()
    f=(index[:,None]+[0,1,w+1,w]).reshape(-1,4)
    f=np.concatenate([f[:,[0,1,2]],f[:,[0,2,3]]])
    v=np.vstack(rows)
    a,b,c=v[f].transpose(1,0,2)
    n=np.zeros_like(v)
    delta=unit(np.cross(b-a,c-a))
    for i in range(3):
        np.add.at(n,f[:,i],delta)
    n=unit(n)
    if np.linalg.norm(v[0]-v[w-1])<.0001:
        norm=n.reshape(-1,w,3)
        norm[:,0]=norm[:,-1]=unit(norm[:,0]+norm[:,-1])
    return v,n,np.vstack(uv),f


def roll(rows,levels):
    return strip(rows,[np.c_[np.linspace(1728,1996,len(r)),np.full(len(r),v+444)]
                       for r,v in zip(rows,levels,strict=True)])


def brow(a,seat,rear,repack):
    key=seat+'_Panels','E3_shell_Paint_PBR'
    v,n,t,f=a.unpack(key)
    # Read each transverse section from the hem anchor, including both
    # compressed shoes and the low spot under the instructor's indexer.
    studs=[]
    s=np.flatnonzero((abs(t[:,0]-9)<.01)&(t[:,1]>1060))
    s=s[np.argsort(v[s,0])]
    assert len(s)==(67 if rear else 56)
    row=np.full(len(v),-1,int)
    for i in s:
        x,h,d=v[i]
        bulk=np.clip((abs(x)-18)/45,0,1) if rear else 1.
        flare=smooth((421-abs(x))/52)
        high,low=(1+7.8*bulk)*flare,-5.5*flare-2.8
        scale=(high-low)/17.1
        z=h-high+2.7*scale
        rise=z+high
        # Reconstruct the courses of enclosure.brow_edge in glTF axes.
        heights=[z+high*.43,rise-.7*scale,rise,rise-1.6*scale,
                 rise-.1*scale,rise-.6*scale,h,rise-7.03*scale,
                 rise-14.27*scale,z+low+.65*scale,z+low,z+low+1.6*scale,
                 z+low+3*scale,z-4.4]
        depths=d+2-np.array([37,24,17,14,10,6,2,.1,.8,4,9,15,37,0])
        depths[-1]=-700.75
        on=np.flatnonzero(abs(v[:,0]-x)<.0001)
        for j,(y,depth) in enumerate(zip(heights,depths)):
            take=on[(abs(v[on,1]-y)<.001)&(abs(v[on,2]-depth)<.001)]
            assert len(take) or (abs(x)>410 and j>=8)
            row[take]=j
            # Recess the fastening groove and round out the padded roll
            # at the front without moving the deck or lower sight line.
            w=flare*bulk*smooth((abs(x)-121)/28) if not rear else flare*bulk
            v[take,2]+=w*np.interp(j,[0,1,2,3,4,6,7,8,9,10,13],[0,0,.65,-.2,.25,1.4,1.85,1.4,.5,0,0])
            v[take,1]+=w*np.interp(j,[0,1,2,3,4,6,8,9],[0,.18,.48,-.94,.12,.1,0,0])
        if min(abs(abs(x)-u) for u in [159.88,237.06,309.36,361.02])<.15:
            # A shallow countersunk button bears on the actual pressed slope.
            p=[v[(row==j)&(abs(v[:,0]-x)<.001)][0] for j in (1,2)]
            direction=unit(p[1]-p[0])
            s0,s1=s[np.searchsorted(v[s,0],x)+np.array([-1,1])]
            normal=unit(np.cross(direction,v[s1]-v[s0]))
            sink=.36 if not rear and 300<abs(x)<320 else .19
            studs.append(rivet((p[0]+p[1])/2-sink*normal,normal,3.78,x*.13,2))
    pick=(row[f]>=0).all(1)&(np.ptp(v[f,0],axis=1)>1)
    assert pick.sum()==(1672 if rear else 1356)
    ids,g=np.unique(f[pick],return_inverse=True)
    r=row[ids]
    uv=np.c_[1569+v[ids,0]*(-1 if rear else 1),1926+np.array(
        [8,17,26,31,35,40,46,54,64,69,75,82,90,101])[r]]
    repack(a,key,v,n,t,f,~pick)
    return [(v[ids],n[ids],uv,g.reshape(-1,3)),*studs]


def camera_bearer(side):
    # A folded steel shoe beneath each end of the camera bridge. Turn the
    # upper leg under the cassette and land the diagonal on the existing
    # bolted cheek. Leave the original bolt, optical bay and lock untouched.
    # Edge courses wrap a thin folded plate. Face strips follow the bend.
    outer=np.array([(68.3,-104.7),(86,-104.7),(90,-104.7),(95,-104.7),(98,-104.7)])
    inner=np.array([(68.3,-106.3),(86,-106.3),(90,-106.6),(95,-106.6),(98,-105.8)])
    def edge(p,z):
        q=np.c_[side*p[:,0],p[:,1],np.full(len(p),z)]
        return q[::side]
    ledge=roll([edge(inner,-635.4),edge(inner,-621.6),edge(inner+[0,.38],-620.7),
                edge(outer,-620.7)],[81,105,115,142])
    # Stamped brace behind the rolled edge, splayed off the cheek.
    a=np.array([(80,-116.3),(82.6,-111.4),(86.5,-108.3),(94,-106.15)])
    b=np.array([(80,-112.8),(81.1,-109),(84.6,-106.7),(86.5,-105.97)])
    cap=np.array([row[-1 if side==1 else 0] for row in ledge[0].reshape(4,5,3)])
    end=(cap,np.tile([side,0,0],(4,1)),[[1790,565],[1850,565],[1854,561],[1854,550]],
         np.array([[0,2,1],[0,3,2]])[:,::side])
    return [ledge,end,roll([edge(a,-636),edge(a,-626),edge(b,-625.6),edge(b,-636)],
                           [79,103,117,146])]


def insert(a,repack,key,extra,run):
    v,n,t,f=a.unpack(key)
    parts=[]
    for pos,norm,uv,tris in extra:
        parts.extend(tris+len(v))
        v,n,t=[np.vstack(pair) for pair in ((v,pos),(n,norm),(t,uv))]
    repack(a,key,v,n,t,f,np.ones(len(f),bool),(run,parts))
    return len(parts)


def landings(a,seat,rear):
    # Locate station-specific shoulders from the installed ATIs. The
    # gasket's inner edge coincides with the actual octagonal or turned
    # case, including the extra 0.005 mm half-width on the standby flange.
    v,n,t,f=a.unpack(seat+'_Fittings')
    x,y,z=v.T
    result=[]
    rectangular=([(-158,-197),(-71,-197),(-177,-285),(-90,-285),
                  (-192,-363),(-126,-363),(-60,-363),(6,-363),(7,-204)] if rear else
                 [(-217,-197),(-130,-197),(-217,-285),(-130,-285),
                  (-245,-363),(-182.5,-363),(-120,-363),(150,-147),(147,-363)])
    circular=([(u,-244-57*i) for i in range(3) for u in (266,322)] if rear else
              [(u,-195-56*i) for i in range(4) for u in (242,297)]+[(352,-307),(352,-363)])
    for i,(u,w) in enumerate(rectangular+circular):
        square=i<len(rectangular)
        dx,dy=x-u,y-w
        if square:
            dist=np.maximum(abs(dx),abs(dy))
            radius=42.07 if i<4 else 30.16
        else:
            dist=np.hypot(dx,dy)
            radius=25.4
        on=(abs(dist-radius)<.03)&(abs(z+700)<.002)
        loop=np.unique(v[on],axis=0)
        assert len(loop)==(8 if square else 32),(u,w,len(loop))
        order=np.argsort(np.arctan2(loop[:,1]-w,loop[:,0]-u))
        loop=loop[np.r_[order,order[0]]]
        direction=unit(loop[:,:2]-[u,w])
        if square:
            direction*=1.17
        # The foot bites 0.08 mm into the enamel. Keep the wet edge away
        # from adjacent shims, even in the 2.16 mm standby instrument gap.
        lower=loop+np.c_[.89*direction,np.full(len(direction),-.08)]
        upper=loop+np.c_[-.08*direction,np.full(len(direction),.87)]
        result.append(roll([lower,upper],[18,55]))
    return result


def edges(rear):
    # The lower end tucks behind the horizontal shelf. Hold the two
    # actual casting widths rather than stretching one cockpit to fit.
    span=370.28 if rear else 396.12
    hardware=[]
    for side in (-1,1):
        # Z increases toward the eye, so the exposed flange is the
        # middle course, with a dark reveal against the inboard edge.
        path=[(-4.6,-.15),(-4.25,.81),(-3.35,1.32),(-.9,1.32),
              (.18,.45),(.18,-1.64),(-.17,-2.1)]
        rails=[[(side*(span+dx),y,-700+u) for y in [-392,-206][::side]] for dx,u in path]
        hardware.append(roll(rails[::-1],[76,83,94,110,121,138,149]))
        # Return the exposed portion of the end grain to the plane.
        # The buried part of the channel needs no closing fan.
        for k,ny in enumerate((-1,1)):
            cut=np.array(rails)[:6,k]
            uv=[1840,563]+np.array(path[:6])*9
            tri=np.array([[0,j,j+1] for j in range(1,5)])
            if ny<0:
                tri=tri[:,::-1]
            hardware.append((cut,np.tile([0,ny*side,0],(6,1)),uv,tri))
        # Flush attachment heads grouped around the mounting lands.
        loc=([(-358,-239),(-358,-310),(-358,-382),(358,-239),(358,-310),(358,-382),
              (-223,-169),(-279,-188)] if rear else
             [(-378,-220),(-365,-245),(384,-293),(384,-354),(-339,-193),(328,-171)])
        for x,y in loc:
            if x*side>0:
                hardware.append(rivet([x,y,-700],[0,0,1],4.57,x*.061,1,11))
        if not rear:
            hardware+=camera_bearer(side)
    return hardware


def enamel(a,seat,rear,sheet):
    # The existing two grip-atlas enamel islands have separate local
    # projections. Match the visible milling edges to the actual seats,
    # without changing grip, gaiter or any engraved surface.
    v,n,t,f=a.unpack((seat+'_Fittings','B8_Albedo_PBR'))
    start=(1124,12+800*rear)
    tx=np.linalg.lstsq(np.c_[t-start,np.ones(len(t))],v[:,:2],rcond=None)[0]
    j,k=np.indices((776,157),dtype=float)
    x,y=(np.stack([k+.5,j+.5,np.ones_like(k)],axis=2)@tx).transpose(2,0,1)
    noise=field(x,y,9,546+rear)
    oxide=field(x,y,28,717+rear)
    grit=field(x,y,2.5,416+rear)
    upper=v[v[:,1]>-245,:2]
    top=upper[np.argsort(upper[:,0])]
    # Keep the chute socket out of the upper contour interpolation.
    upper=top[(top[:,0]>-274)|(top[:,0]<-301)|(top[:,1]>-155)]
    d=np.interp(x,upper[:,0],upper[:,1])-y
    depth=bell(d/37)
    edge=np.minimum((370.28 if rear else 396.12)-abs(x),398+y)
    rub=bell((edge-5.6)/1.8)*smooth(.59+.51*noise+.32*grit)
    q=np.minimum(abs(y+241),abs(y+330))
    # Thin pressed lips where opposing instrument cases leave the plate
    # exposed, intermittent rubbed peaks rather than a uniform outline.
    flight=smooth((x+(220 if rear else 262))/12)*smooth(((-46 if rear else -87)-x)/8)
    mark=bell(q/1.44)*flight
    wipe=bell((y+245)/55)*bell((x+264)/50)+bell((y+333)/53)*bell((x-301)/63)
    for layer in (19,20):
        pic=sheet(a,layer)
        region=np.asarray(pic.crop((*start,start[0]+157,start[1]+776))).astype(float)
        # Existing projected local contact remains registered to the
        # fixed bodies. Pull a fine dark line up to the foot of each one.
        if layer==20:
            contact=smooth((74-region[:,:,0])/22)
            shift=6+1.15*oxide+.95*noise+1.1*grit+3.7*wipe-23*depth-17*contact
            shift+=40*rub-25*bell((edge-4)/1.5)+16*mark
            region+=shift[:,:,None]
            region[:]=[84,92,99]+4*np.rint((region[:,:,0:1]-84)/4)
        else:
            region[:,:,1]=np.rint((region[:,:,1]+3*noise+3*grit-19*wipe+24*depth-35*rub)/11)*11
            region[:,:,2]+=np.rint((74*rub+22*mark)/14)*14
        pic.paste(Image.fromarray(np.clip(region,0,255).astype('uint8')),start)


def apply(a,sheet,repack):
    finish(a,sheet)
    count=0
    for rear,seat in enumerate(('Pilot','Instructor')):
        enamel(a,seat,rear,sheet)
        detail=landings(a,seat,rear)+edges(rear)
        count+=insert(a,repack,seat+'_Fittings',detail,'FS_36231_DARK_GULL_GRAY')
        sections=brow(a,seat,rear,repack)
        count+=insert(a,repack,seat+'_Panels',sections,'Black rubber')-len(sections[0][3])
    print('Forward section net triangles',count)
    assert count<=1800
