# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""F-2 floor finishing in the actual heel and pedal coordinate system.
The common pressing and the four separate wear paths share a paint formula.
All fields in mm. Interior is +x on each mirrored floor, forward is +y.
"""
import numpy as np
from PIL import Image
from generate import unit


def smooth(x):
    t=np.clip(x,0,1)
    return t*t*(3-2*t)


def bell(x):
    return np.exp(-np.minimum(32,x*x))


def field(x,y,step,seed):
    rng=np.random.default_rng(seed)
    grid=rng.standard_normal((64,64))
    u,v=(.89*x+.456*y)/step,(-.456*x+.89*y)/step
    i=np.floor(u).astype(int)
    j=np.floor(v).astype(int)
    a,b=smooth(u-i),smooth(v-j)
    def line(q):
        return grid[(j+q)%64,i%64]*(1-a)+grid[(j+q)%64,(i+1)%64]*a
    return line(0)*(1-b)+line(1)*b


def hardware(x,y):
    # Flush rivets in countersunk bores. Separate dished shoulders, trough,
    # two radii of the head, and the narrow shadow where the head seats.
    along=y-25*np.clip(np.rint(y/25),-12,12)
    ends=x-15*np.clip(np.rint(x/15),-4,4)
    dd=np.minimum(np.hypot(abs(x)-72,along),np.hypot(ends,abs(y)-329))
    # Pedal clearance pressing, tread seam and radiused rear corners.
    p,q=abs(x)-43,abs(y-263)-32
    pocket=np.hypot(np.maximum(0,p),np.maximum(0,q))+np.minimum(0,np.maximum(p,q))-13
    # Same four corner centres and rolled radius as footwell.form.
    p,q=abs(x)-44,abs(y-48)-152
    edge=np.hypot(np.maximum(0,p),np.maximum(0,q))+np.minimum(0,np.maximum(p,q))-13.06
    groove=bell((edge-.32)/.52)
    raised=smooth(.4-edge/1.38)
    recess=smooth(.5-pocket/2.3)
    shoulder=bell(pocket/1.95)
    reveal=bell((edge-1.1)/1.72)
    step=bell((edge+.68)/.39)
    height=.98*raised-.48*groove-1.52*recess-.29*shoulder
    tint=3*raised-56*groove-21*reveal-42*recess-11*shoulder+23*step
    ao=255-108*groove-39*reveal-91*shoulder-25*recess
    rough=153-6*raised+16*recess+10*groove-37*step
    metal=22+8*raised+57*step
    # Flush rings with distinct paint around heads. The fasteners on the
    # seam are smaller than the outer row and follow the arc around the toe.
    heads=np.hypot(abs(x)-61.3,y-20*np.clip(np.rint(y/20),-5,10))
    dd=np.minimum(dd,heads*1.32)
    stud=smooth((2.15-dd)/.45)
    seat=bell((dd-2.21)/.36)
    ring=bell((dd-2.76)/.38)
    crown=np.clip(1-(dd/2.1)**2,0,1)
    centre=bell(dd/.58)
    shoulder=bell((dd-1.64)/.24)
    height+=.53*crown-.42*seat+.12*shoulder-.12*centre
    tint+=11*stud-68*seat+17*ring+18*crown-13*bell((dd-3.38)/.88)+27*shoulder-38*centre
    ao-=89*seat+71*centre
    rough-=stud*59+17*shoulder
    metal+=stud*108+57*ring
    rim=np.minimum(83-abs(x),339-abs(y))
    tint-=23*bell(rim/3.5)
    ao-=66*bell(rim/4.)
    return height,tint,ao,rough,metal


def heel(x,y,k):
    # Four histories of boot movement in the common heel channel, looking
    # forward. The outer rivet lands stay clean. Photos 26 and 29 establish
    # zinc chromate flashes beside dark scuffs, and one pivoted heel.
    # A stroke specifies the loaded edge of a sole, not a painted scratch.
    def stroke(x0,y0,x1,y1,width):
        length=np.hypot(x1-x0,y1-y0)
        u=(x1-x0)/length
        v=(y1-y0)/length
        run=(x-x0)*u+(y-y0)*v
        normal=(y-y0)*u-(x-x0)*v
        return bell((normal+.55*chip)/width)*bell((run-.5*length)/(.46*length))

    bed=field(x,y,12,165+k)
    chip=field(x,y,2.4,275+k)
    tooth=field(x,y,.84,449+k)
    margin=smooth((31-abs(x))/10)*smooth((192-abs(y))/31)
    if k==0:
        # Pilot port. A heavily travelled forward push on the inside edge,
        # worn through to the primer, then a pair of short heel shuffles.
        load=bell((x-5-.079*y)/20)*bell((y-52)/70)
        skid=stroke(3,11,16,93,6)+.64*stroke(-3,29,5,95,3)
        heel=stroke(-12,37,11,26,2.2)+.83*stroke(-11,33,2,29,2)
        heel+=.77*stroke(6,-45,17,-22,4)+.43*stroke(-10,-62,-3,-37,2)
        polish=load+.33*bell((x+1)/18)*bell((y+34)/50)
    elif k==1:
        # Pilot starboard. Long, narrow drag and a separate, broader
        # outboard plant. No cut across the centre of the contact land.
        load=bell((x+9+.11*y)/14)*bell((y+6)/86)
        skid=.94*stroke(5,-19,-5,66,1.8)+.66*stroke(9,-2,6,51,1.1)
        heel=.91*stroke(-19,-65,-7,-89,5.2)+.56*stroke(-12,-56,4,-80,3)
        heel+=.49*stroke(-14,16,-21,58,2.2)
        polish=.71*load+.48*bell((x-5)/10)*bell((y-28)/49)
    elif k==2:
        # Instructor port. Intermittent pivot on the back of the boot.
        # The incomplete U, with a chipped leading corner, occurs here only.
        u=x+2
        d=y+55-.26*u
        load=bell(u/24)*bell(d/40)
        skid=.59*stroke(-21,-31,-14,-18,3.3)
        heel=bell((np.hypot(u,d)-18+.63*chip)/3.36)*smooth((8-d)/25)
        heel+=.77*stroke(11,-58,18,-38,2.4)+.53*stroke(-6,-21,-3,3,5)
        polish=.77*load+.25*bell((x-6)/16)*bell((y-2)/48)
    else:
        # Instructor starboard. Light diagonal scuff and smoother toe
        # pressure further forward. Most of this pan retains its enamel.
        load=bell((x-.32*(y-48))/18)*bell((y-48)/38)
        skid=.29*stroke(8,66,15,91,4)
        heel=.85*stroke(-18,21,-1,42,2.4)+.45*stroke(-9,20,8,38,2)
        heel+=.56*stroke(16,102,12,113,4.1)
        polish=.64*load+.36*bell((x-9)/14)*bell((y-99)/31)
    brush=field(x,y*.12,2.4,371+k)
    polish=margin*np.clip(polish*(.94+.13*bed+.12*brush),0,1)
    pressure=margin*(heel+skid+.22*load)
    fracture=.24*chip+.20*tooth+.09*brush
    worn=smooth((pressure+.82*fracture-.40)/.47)*smooth(pressure/.43)
    gouge=worn*smooth((heel+.21*skid+fracture-.48)/.36)
    primer=worn-gouge
    alloy=gouge*smooth((tooth+.18*brush-.44)/.97)
    transfer=polish*smooth((.14-bed+.21*brush)*.8)
    tint=10*polish-20*transfer-65*gouge+90*alloy+3*primer
    rough=-49*polish+28*transfer+13*worn-56*alloy
    metal=17*polish+24*gouge+96*alloy
    return tint,rough,metal,-.068*worn-.057*gouge,primer,polish


def finish_pan(x,y,ppm,k=None):
    relief,tint,ao,rough,metal=hardware(x,y)
    # Cool enamel and contact with the raised rim. A second, quieter
    # variation in gloss carries the edge when the light is behind the seat.
    tint+=1.15*field(x,y,43,73)*smooth((206-y)/58)
    shade=np.rint(tint/2)*2
    primer=0
    if k is not None:
        c,r,m,h,primer,polish=heel(x,y,k)
        assert max(abs(np.diff(polish*25,axis=d)).max() for d in (0,1))<6
        shade+=np.rint(c/3)*3
        rough+=r
        metal+=m
        relief+=h
    rgb=np.stack([86+shade+12*primer,94+shade+10*primer,101+shade-38*primer],axis=-1)
    orm=np.stack([ao,np.rint(rough/4)*4,np.rint(metal/5)*5],axis=-1)
    dy,dx=np.gradient(relief,1/ppm)
    normal=128+127*unit(np.stack([-dx,dy,np.ones_like(dx)],axis=-1))
    return [np.clip(np.rint(q),0,255).astype('uint8') for q in (rgb,orm,normal)]


def pans(a,sheet):
    # Unused atlas gutters keep the existing trim and pedal tread islands.
    ppm=958/339
    row,col=np.indices((976,480))
    for u,v in [(272,1081),(816,2039)]:
        x=(col+.5-240)/ppm
        y=(v-row-1072.5)/ppm
        for layer,values in zip([23,22,21],finish_pan(x,y,ppm)):
            indexed(sheet(a,layer),values,u-240,1072)
    for k in range(4):
        row,col=np.indices((1236,220))
        for layer,values in zip([29,28,30],finish_pan((col+.5-110)/3,(618-row-.5)/3,3,k)):
            sheet(a,layer).paste(Image.fromarray(values),(1120+230*k,662))


def indexed(pic,values,x,y):
    pal=np.array(pic.getpalette()).reshape(-1,3).astype(float)
    flat=values.reshape(-1,3).astype('uint32')
    _,first,index=np.unique(flat[:,0]*65536+flat[:,1]*256+flat[:,2],return_index=True,return_inverse=True)
    colors=flat[first].astype(float)
    levels=[]
    for i in range(0,len(colors),512):
        levels.append(np.sum((colors[i:i+512,None]-pal)**2,axis=2).argmin(1))
    data=np.concatenate(levels)[index.ravel()].astype('uint8')
    pic.paste(Image.frombytes('P',values.shape[1::-1],data.tobytes()),(x,y))
