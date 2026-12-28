# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Four F-2 canopy catches. Local station right, forward, up, in mm.

Keep the tongue lift, cross-pin stations, clevis spacing and fastener axes
of enclosure.catch_base and catch_tongue. Figure 1-68 and views 13,14,
27,30,32 establish the sill and opening, not individual tool dimensions.
The corner dies, relief over the seal, hardware finish and rubs are fits.
"""
import numpy as np
from PIL import Image
from cheekwork import triangulate
from patina import vacant
from structure import Form, SHELL, HARDWARE, X, Y, Z, run, unit
from tread import bell, smooth, field, indexed

# The rear notch seats over the rail but clears the continuous black bead.
# Inboard, the straight face extends under the complete retaining head.
TONGUE = np.array([
    (413.60,-200), (406.3,-200), (403.5,-200.41), (401.36,-201.53),
    (400.28,-202.9), (400,-204.16), (400,-238.4), (400.36,-241.44),
    (401.08,-242.90), (402.28,-241.80), (404.28,-240.44),
    (407,-239.94), (409.72,-240.44), (411.72,-241.80),
    (412.95,-242.90), (413.75,-242.10), (414,-239.56),
    (414,-224.9), (410.2,-214.27), (410.2,-209.27), (413.60,-207.25)])
EAR = np.array([
    (419.48,-260), (412.3,-259.65), (407.2,-258.35),
    (403.42,-256.72), (400.64,-253.76), (399.19,-250.13),
    (399,-246.27), (399.53,-242.22), (401.18,-238.63),
    (404.27,-235.74), (408.33,-234.29), (414.5,-234.55),
    (419.48,-237.1)])
PLATE = np.array([
    (203,-240), (204.26,-236.94), (207.49,-235.5), (289.52,-235.5),
    (292.52,-236.76), (294,-240.16), (290.51,-258.3), (288.36,-261.68),
    (282.65,-266.05), (279.36,-267), (215,-267), (208.46,-264.86),
    (205.78,-262.52), (204.92,-259.80)])

# Each developed wall ends at the first knot. Keep the seam off the exposed
# inboard edge. The flat stock beside it is mapped in its own physical plane.
WALL = (1640,160,208,54)
SIDE = (1640,214,56,98)
EYE = (1696,214,56,68)
ARC = (1752,214,96,40)
EDGE = (1696,282,152,30)
BED = (1744,1480,166,68)
PIN = (1910,1480,70,68)
BARREL = (1980,1480,68,68)
HEAD = (1956,1956,92,92)


def mid(box):
    return np.array(box[:2])+.5*np.array(box[2:])


def pixel(box):
    y,x=np.indices(box[2:][::-1],float)+.5
    return x-box[2]/2,y-box[3]/2


def span(path):
    return run(np.vstack([path,path[:1]]))


def paint(a,sheet):
    def surface(box,value,ao,rough,metal,height):
        x,y,w,h=box
        vacant(a,HARDWARE,*box)
        # Preserve the base palette, with the smallest repeatable tonal
        # step on the hardware. No painted specular reflections.
        base=2*np.rint(value[:,:,None]/2)+[0,4,7]
        indexed(sheet(a,2),np.clip(base,0,255).astype('uint8'),x,y)
        orm=np.dstack(np.broadcast_arrays(ao,rough,metal))
        dy,dx=np.gradient(height)
        normal=128+127*unit(np.dstack([-dx,dy,np.ones_like(dx)]))
        for idx,pic,scale in [(1,orm,4),(0,normal-128,4)]:
            buf=np.rint(pic/scale)*scale+(128 if idx==0 else 0)
            sheet(a,idx).paste(Image.fromarray(np.clip(buf,0,255).astype('uint8')),(x,y))

    def margin(x,y,path):
        d=np.full_like(x,np.inf)
        for p,q in zip(path,np.roll(path,1,axis=0)):
            u,v=q-p
            t=np.clip(((x-p[0])*u+(y-p[1])*v)/(u*u+v*v),0,1)
            d=np.minimum(d,np.hypot(x-p[0]-t*u,y-p[1]-t*v))
        return d

    # Cross recess with tapered walls, a dished centre and burnished rim.
    x,y=pixel(HEAD)
    r=np.hypot(x,y)
    blade=np.maximum(np.maximum(abs(x),abs(y))-20.3,np.minimum(abs(x),abs(y))-3.31)
    cut=smooth(.53-.37*blade)
    seat=bell((r-32.7)/1.14)
    high=bell((r-29.94)/1.65)
    edge=bell((r-35.4)/1.73)
    grain=field(x,y,4.35,72)
    shade=(99+27*high+30*edge-56*seat-6*bell(r/15)+1.21*grain)*(1-.72*cut)
    surface(HEAD,shade,255-137*cut-78*seat,118-25*high-26*edge+37*cut,
            161+20*high-99*cut, .33*high-.64*seat-2.4*cut-.37*bell(r/15))

    x,y=pixel(BARREL)
    chamfer=bell((y-11)/4.1)
    foot=bell((y+18)/5.2)
    surface(BARREL,84+40*chamfer-22*foot,255-62*foot,123-32*chamfer,160,.17*chamfer)
    x,y=pixel(PIN)
    edge=bell((abs(x)-18.7)/1.35)
    bush=bell((abs(x)-25)/4.3)
    shoe=smooth((18.4-abs(x))/3.)
    surface(PIN,55+19*shoe+20*edge-19*bush,255-65*bush,
            137-28*shoe-19*edge+13*bush,162+20*edge,.08*edge-.07*bush)

    x,y=pixel(BED)
    u,v=248+x/1.62,-251-y/1.64
    radius=np.hypot(abs(u-248)-35,v+251)
    land=bell((radius-4.1)/.83)
    base=bell((abs(u-248)-19)/4.2)*smooth((11.5-abs(v+248))*.6)
    rim=bell((margin(u,v,PLATE)-.42)/1.06)
    tone=field(x,y,7.8,215)
    surface(BED,84+1.13*tone+21*rim-28*land-23*base,255-81*land-70*base,
            154-31*rim+14*base,29+61*rim,.15*rim-.25*land-.19*base)

    for box,path,center,density in [(EYE,EAR,[409,-247],1.95),
                                     (SIDE,TONGUE,[407,-221.5],1.94)]:
        x,y=pixel(box)
        u,v=center[0]+x/density,center[1]-y/density
        lip=bell((margin(u,v,path)-.35)/.80)
        if box==EYE:
            line=np.hypot(u-407,v+247)-6.1
            bed=bell(line/1.07)
            polish=bell((line-1.0)/.61)
            foot=bell((u-419.3)/1.7)
        else:
            bed=bell((v+212)/2.4)*bell((u-412)/4)
            polish=bell((v+241)/1.7)
            foot=bell((u-414)/2.)
        surface(box,113+15*lip+19*polish-26*bed-19*foot,255-45*foot-58*bed,
                144-30*lip-38*polish+14*bed,73+79*polish+51*lip,.17*lip-.24*bed-.17*foot)

    for box,path,half in [(WALL,TONGUE,11),(ARC,EAR,3),(EDGE,PLATE,3.12)]:
        x,y=pixel(box)
        seq=span(path)
        s=seq[-1]*(.5+x/(box[2]-16))
        b=y*half/(box[3]/2-7)
        cut=bell((abs(b)-half+.36)/(.7 if box==WALL else .43))
        if box==WALL:
            # This coordinate lies on the straight pressure face under
            # the retaining screw. Follow the track down into the saddle.
            ring=np.hypot(s-seq[5]-6.84,b)
            bed=bell((ring-6.47)/.73)
            lip=bell((ring-7.38)/.57)
            toe=bell((s-seq[11])/5.76)
            shoulder=bell((s-seq[3])/3.5)
            wear=toe+.51*shoulder
            face=109+17*cut+35*wear-39*bed+15*lip
        elif box==ARC:
            wear=.7*bell((s-seq[6])/8.5)
            bed=bell(s/3.)+bell((s-seq[-2])/3.2)
            lip=0.
            face=117+16*cut+28*wear-24*bed
        else:
            lip=0.
            wear=.33*bell((s-seq[7])/11.)
            bed=smooth((b-1.12)*1.5)
            face=83+18*cut+21*wear-16*bed
        surface(box,face,255-80*bed,142-31*cut-41*wear+9*bed,
                (44 if box==EDGE else 82)+83*wear+36*cut,.14*cut-.22*bed+.09*lip)


def press(batch,path,U,V,N,start,end,chart,wall,uv,relieve=False):
    # A developed edge and a separate true-plane chart on the cut ends.
    # The tongue has two additional diagonal courses along the inboard
    # edges. Keep the entire pressure face flat underneath the screw.
    width=end-start
    xy=path.copy()
    levels=np.tile(np.array([start,end],float),(len(path),1))
    if relieve:
        levels[4:9]+=[.94,-.94]
        xy[4:9,0]+=[.59,.98,.98,.68,.29]
        xy[8,1]+=.53
    basis=np.array([U,V])
    d=unit(np.roll(path,-1,axis=0)-path)
    g=unit(d+np.roll(d,1,axis=0))[:,::-1]*[1,-1]
    if np.sum(path[:,0]*np.roll(path[:,1],-1)-path[:,1]*np.roll(path[:,0],-1))<0:
        g=-g
    normal=g@basis
    # Keep the tangencies at the inner face, both heel radii and the die
    # return. Limit smoothing to this wall and the narrow eased shoulder.
    if relieve:
        normal[5:7]=-U
    at=path@basis
    seq=span(path)
    s=wall[0]+8+(wall[2]-16)*seq/seq[-1]
    loop=np.arange(len(path)+1)%len(path)
    bands=[]
    uvband=[]
    cap_uv=uv(xy)+mid(chart)
    for i,(plane,axis) in enumerate(((start,-N),(end,N))):
        side=at+levels[:,i,None]*N
        bands.append(side[loop])
        y=wall[1]+7+(wall[3]-14)*(levels[:,i]-start)/width
        uvband.append(np.c_[s,y[loop]])
        cap=xy@basis+plane*N
        if relieve:
            # Edges at the ends of the bevel are single triangles.
            p=np.vstack((side[3:10],cap[4:9]))
            n=np.vstack((unit(normal[3:10]+.30*axis),unit(.31*normal[4:9]+axis)))
            t=np.vstack((uvband[-1][3:10],uvband[-1][4:9]+[0,(2*i-1)*2.55]))
            j=np.arange(1,5)
            f=np.vstack(([0,1,7],np.c_[j,j+1,j+6],np.c_[j+6,j+1,j+7],[5,6,11]))
            batch.piece(p,n,t,f)
        if path is PLATE and i==1:
            continue  # hidden plane set into the liner
        batch.piece(cap,axis,cap_uv,triangulate(xy))
    batch.grid(bands,normal[loop],uvband)


def screw(batch,p,normal,r,count,height,angle):
    # A turned steel shoulder tapers into the actual cross-recess chart.
    # The two smaller plate screws instead use a low pressed dome.
    theta=np.arange(count)*2*np.pi/count
    U=np.roll(abs(normal),1)
    V=np.cross(normal,U)
    radial=np.c_[np.cos(theta),np.sin(theta)]@np.array([U,V])
    ring=p+r*radial-.043*normal
    if height>1:
        top=p+(r-.74)*radial+height*normal
        uv=np.linspace(BARREL[0]+7,BARREL[0]+BARREL[2]-7,count+1)
        loop=np.arange(count+1)%count
        batch.grid([ring[loop],top[loop]],
                   [unit(radial[loop]+.08*normal),unit(.71*radial[loop]+normal)],
                   [np.c_[uv,np.full(count+1,y)] for y in (1494,1534)])
    else:
        top=ring
    theta+=np.deg2rad(angle)
    direction=np.c_[np.cos(theta),np.sin(theta)]
    j=np.arange(count)
    cap=p+(height+.10 if height>1 else height)*normal
    batch.piece(np.vstack((top,cap)),np.vstack((unit(normal+.24*radial),normal)),
                mid(HEAD)+np.vstack((36.5*direction,[0.,0.])),
                np.c_[j,np.roll(j,-1),j*0+count])


def fixed(batch,sign,rear):
    U=sign*X
    press(batch,PLATE,Y,Z,U,419,425.2,BED,EDGE,
          lambda xy:(xy-[248,-251])*[1.62,-1.64])
    pin=407*U+248*Y-247*Z
    for d in (-1,1):
        press(batch,EAR,U,Z,d*Y,248*d+16,248*d+22,EYE,ARC,
              lambda xy:(xy-[409,-247])*[1.95,-1.95])
        angle=19+sign*13.+d*16.+rear*32.
        screw(batch,pin+22*d*Y,d*Y,6,16,1.42,angle)
        screw(batch,419*U+(248+35*d)*Y-251*Z,-U,4,14,.38,48.-angle)
    phase=np.linspace(0.,2*np.pi,19)
    rays=np.c_[np.cos(phase),np.sin(phase)]@np.array([U,Z])
    rays[-1]=rays[0]
    batch.grid([pin+6*rays+d*16.10*Y for d in (-1,1)],rays,
               [np.c_[np.full(len(phase),mid(PIN)[0]+d*26),
                      np.linspace(1488,1540,len(phase))] for d in (-1,1)])


def moving(batch,sign):
    U=sign*X
    press(batch,TONGUE,U,Z,Y,237,259,SIDE,WALL,
          lambda xy:(xy-[407,-221.5])*[1.94,-1.94],True)
    screw(batch,400*U+248*Y-211*Z,-U,6.4,20,2.,-13.+17*sign)


def widen(a,key):
    # The two tub hardware batches originally addressed fewer than 256
    # vertices. Widen those same streams before moving the catches into
    # the vacant hardware charts. No accessor, node or draw is added.
    prim=a.parts[key]
    index=a.doc['accessors'][prim['indices']]
    if index['componentType']==5123:
        return
    assert index['componentType']==5121
    raw=a.array(prim['indices']).astype('<u2').tobytes()
    assert len(raw)%4==0
    view=a.doc['bufferViews'][index['bufferView']]
    off=view['byteOffset']
    old=view['byteLength']
    assert old%4==0 and len(raw)==old*2
    for v in a.doc['bufferViews']:
        if v['byteOffset']>off:
            assert v['byteOffset']>=off+old
            v['byteOffset']+=old
        elif v is not view:
            assert v['byteOffset']+v['byteLength']<=off
    a.blob=a.blob[:off]+raw+a.blob[off+old:]
    index['componentType']=5123
    view['byteLength']=len(raw)
    a.doc['buffers'][0]['byteLength']=len(a.blob)


def apply(a,sheet,repack):
    paint(a,sheet)
    for rear,frame,origin in ((False,'PilotCanopy_Frame',(0,-776,-36)),
                              (True,'InstructorCanopy_Frame',(0,-684,-206))):
        tub='CockpitTub_'+('Rear' if rear else 'Front')
        widen(a,(tub,HARDWARE))
        for name,offset in [(frame,origin),(tub,(0,0,0))]:
            stock=Form(a,name,SHELL,offset)
            metal=Form(a,name,HARDWARE,offset)
            x,y,z=stock.p.T
            for sign in (-1,1):
                if name==frame:
                    pick=(x*sign>397.99)&(x*sign<414.01)&(abs(y-248)<11.01)&(z>-243.01)&(z<-199.99)
                    stock.drop(pick,76)
                    moving(metal,sign)
                else:
                    pick=(x*sign>398.98)&(x*sign<425.21)&(abs(y-248)<46.01)&(z>-267.01)&(z<-234.19)
                    stock.drop(pick,250)
                    fixed(metal,sign,rear)
            stock.finish(a,repack)
            metal.finish(a,repack)
