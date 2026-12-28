# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 pedal metal. Both footwells retain the fitted pivots and tread.

Photo 29 shows a dark raised mark above a bright rubbed lower roll.
The division of finishes on the linkage is inferred. Only the four
developed lip charts receive individual boot wear. Dimensions in mm.
"""
import numpy as np
from tread import bell, field, smooth, indexed
from structure import SHELL, unit
from patina import vacant


def coat(a,sheet,x,y,value,rough,metal,ao=255.,height=None):
    # Reuse the installed palettes and the existing relief wherever possible.
    orm=np.stack(np.broadcast_arrays(ao,rough,metal,value)[:3],axis=2)
    maps=[(23,value[:,:,None]+[0,4,5]),(22,orm)]
    if height is not None:
        dv,du=np.gradient(height)
        maps.append((21,128+127*unit(np.stack([-du,dv,np.ones_like(du)],axis=2))))
    for layer,data in maps:
        indexed(sheet(a,layer),np.clip(np.rint(data),0,255).astype('uint8'),x,y)


def web(a,sheet):
    # Register the paint on tub_canopy_pedals.toe_relief's original lands.
    # Match its separable draft and leave the native tangent map untouched.
    from pedal_ink import draw_ms33558_text
    y,x=np.indices((730,752),dtype='f')
    x-=375.5
    z=407.5-y
    t=np.clip((z+161)/431,0,1)
    back=63-232*t+68*np.sin(t*np.pi)
    sail=(z>-161)&(z<270)&(x>back)&(x<back+112*(1-t)**.81)
    base=(abs(x)<248)&(z>-192)&(z<-155-25*(x/248)**4)
    mark=np.zeros_like(x)
    draw_ms33558_text(mark,x,z,'NORTHROP',0,-242,52,1,752,816,1.19)

    def draft(mask,r):
        value=mask.astype(float)
        for axis in (0,1):
            value=sum((r+1-abs(i))*np.roll(value,i,axis)
                      for i in range(-r,r+1))/(r+1)**2
        return value

    crest=draft(sail|base,5)
    foot=draft(base,5)
    name=draft(mark,2)
    u,h=x/5.32,(z+399)/5.39
    edge=69-abs(u)
    corner=bell(edge/5)+bell((h-149)/14)
    seat=bell((h-14)/4)
    # Broad boot contact over the hollow. No damage on this shared web.
    bloom=field(u,h,11,48)
    toe=bell((u-.09*(h-58))/42)*bell((h-74)/56)
    rub=toe*(.82+.12*bloom)
    grit=field(u,h,1.35,511)
    lay=field(.62*u,h,1.97,784)
    shade=98+19*rub-23*corner-24*seat+1.8*bloom+1.15*grit+.9*lay
    shade-=crest*(35-7*rub)+15*foot+56*name
    rough=152-36*rub+5*corner-11*crest+7*name+3*grit+2*lay
    metal=44+75*rub-24*crest-29*name+3*grit
    ao=255-37*corner-21*seat-32*bell((crest-.28)/.17)-27*bell((name-.25)/.16)
    coat(a,sheet,0,256,shade,rough,metal,ao)


def lips(a,sheet):
    # Keep the pressure skew, double contact and lay of restraints.lips.
    # Polish the loaded crown first, then the surrounding satin radius.
    y,x=np.indices((43,376))
    u=(x-187.5)*135.8/360
    d=(y-21)/2.3
    land=smooth((68-abs(u))/12)
    for k in range(4):
        i,j=376*(k%2),986+43*(k//2)
        old=np.asarray(sheet(a,23).crop((i,j,i+376,j+43)).convert('RGB'))[:,:,0].astype(float)
        contact=smooth((old-98)/67)
        satin=land*bell((d-.5)/5.4)
        turn=bell((d+6.5)/1.3)
        shade=.57*old+20+48*satin+13*contact-17*turn
        rough=146-40*satin-31*contact
        metal=58+33*satin+43*contact
        coat(a,sheet,i,j,shade,rough,metal,212+43*land-46*turn)


def roller(a,sheet):
    # Continuous around the 22 mm hinge. The shoulder and its grease
    # groove follow the existing relief, clear of the adjacent canopy web.
    y,x=np.indices((280,124))
    u=(y-139.5)*148.9/254
    c=np.cos((x-16.7)*np.pi/52)
    track=bell(u/59)*(.5-.5*c)
    end=smooth((abs(u)-60)/11)
    groove=bell((abs(u)-68.6)/1.16)
    rim=bell((abs(u)-71.5)/1.1)
    brush=field(u,c*2,1.8,160)
    tone=101+31*track-44*end-32*groove+69*rim+2*brush
    coat(a,sheet,192,1088,tone,130-25*track-41*rim-20*groove,
         101+48*track-66*end+108*rim,255-53*groove)


def yokes(a,sheet):
    # Both sides share a concentric bearing. Keep the retaining screws
    # separate from the dark oil film around the two rotating shoulders.
    y,x=np.indices((256,128))
    z,h=(x-63.5)/1.62,(215.5-y)/1.74
    top=np.hypot(z,h-78)
    bottom=np.hypot(z,h)
    stain=field(z,h,4.7,930)
    oil=np.maximum(bell((top-8.7)/5.6),bell((bottom-7.1)/3.2))
    core=smooth((10-bottom)/4)
    root=bell((top-26)/1.9)
    rim=bell((bottom-10.4)/.77)+bell((top-29.6)/1.06)
    tone=70+2.3*stain-37*oil-18*root+63*rim
    tone=tone*(1-core)+core*(25+2*stain)
    coat(a,sheet,768,1472,tone,154-57*oil-54*rim-28*core,
         24+27*oil+120*rim,255-40*oil-42*root)

    # One pair of satin arrises also carries the splayed tread cheeks.
    # Matching peak samples allow the two halves to meet at a UV split.
    y,x=np.indices((320,64))
    edge=abs(x-31.5)-16
    phase=(y-15.5)*2*np.pi/288
    stain=field(22*np.cos(phase),22*np.sin(phase),6,774)
    satin=.76+.16*bell(1.5*np.cos(phase-1.1))+.05*stain
    rub=bell(edge/3.2)*satin
    shoulder=bell(edge/6.9)
    coat(a,sheet,832,1728,66+19*shoulder+54*rub,157-63*rub,
         29+115*rub,255-16*(1-shoulder),.035*shoulder)


def returns(a,key):
    # Use each existing split at the crest. Leave the end caps, back,
    # tread and the name chart in their original coordinates.
    v,n,t,f=a.unpack(key)
    grid=(t-[1801,9])/[23.8,29.75]
    wall=(abs(grid-np.rint(grid))<.001).all(1)&(abs(v[:,0])>60.6)&(t[:,0]>1792)&(t[:,1]<255)
    side=wall[f].all(1)&(np.ptp(v[f,0],axis=1)<20)
    ids=np.unique(f[side])
    assert len(ids)==117 and side.sum()==128 and not np.isin(f[~side],ids).any()
    col=np.rint(grid[:,0]).astype(int)
    # Each half wraps from a root through its drafted wall to the peak.
    x=np.array([851,864,864,877,848,851,864,864,877,848,851])[col[ids]]
    inside=np.unique(f[side&np.isin(col[f].min(1),[3,8])])
    x[np.isin(ids,inside)&np.isin(col[ids],[4,9])]=880
    t[ids]=np.c_[x,2032-288*v[ids,1]/148]
    a.put(key,v,n,t,f)


def fittings(a,sheet):
    # The unoccupied corners alongside the narrow yoke stem. Stop 8 px
    # short of the next chart and keep all shell swatches unchanged.
    for left in (770,858):
        vacant(a,SHELL,left,1614,36,106)
    y,x=np.indices((106,36))
    d=45-abs(y-52.5)
    seat=smooth((8-d)/6)
    turned=bell((d-5.4)/1.2)
    score=bell((d-9.5)/.88)+.58*bell((d-12.1)/.76)
    grain=1.7*np.sin(.83*y)+1.5*np.sin(.46*y)
    tone=147-82*seat+54*turned-61*score+grain
    coat(a,sheet,770,1614,tone,104+16*seat-24*turned+27*score,
         139-67*seat+69*turned-45*score,255-31*seat-22*score,
         .16*turned-.18*score)
    # Blackened eye, lubricant along the keeper and a single turned land.
    d=x-7.5
    oil=bell(d/3.8)+.7*bell((d-20)/3)
    rim=bell((d-4.6)/1.22)
    coat(a,sheet,858,1614,63-34*oil+61*rim,141-52*oil-45*rim,
         34+118*rim,255-47*oil,.19*rim-.11*oil)

    for station in ('Front','Rear'):
        key='CockpitTub_'+station,SHELL
        v,n,t,f=a.unpack(key)
        x=abs(v[:,0])
        # Project the swages onto enclosure.pedal_bay's cable line.
        delta=v[:,1:]+[564,735]
        axis=unit(np.array([-273.,-81.]))
        run=delta@axis
        radius=np.hypot(x-272,delta@(axis[::-1]*[-1,1]))
        alloy=(t[:,0]>1024)&(t[:,0]<1280)&(t[:,1]<256)
        sleeve=alloy&(radius<5.11)&(run>6.9)&(run<277.1)
        wall=sleeve&(abs(t[:,1]-128)>10)
        assert (wall[f].any(1)==wall[f].all(1)).all()
        assert set(np.rint(run[wall]))=={7,9,17,19,121,123,175,177,262,264,275,277}
        t[wall,0]=788+(t[wall,0]-1152)*20/238
        t[wall,1]=np.interp(t[wall,1],np.linspace(9,247,4),[1622,1627,1707,1712])

        for center,r in (([564,735],10.4),([837,816],8)):
            radial=np.linalg.norm(v[:,1:]+center,axis=1)
            eye=(np.isclose(x,279)|np.isclose(x,268))&np.isclose(radial,r,atol=.0001)
            eye|=np.isclose(x,267)&np.isclose(radial,r-.9,atol=.0001)
            eye&=(t[:,0]>1792)&(t[:,1]<256)
            assert (eye[f].any(1)==eye[f].all(1)).all() and 68<=eye.sum()<=78
            t[eye]=np.c_[np.interp(t[eye,1],[9,128,247],[866,870,886]),
                         1667-(t[eye,0]-1920)*90/238]
        a.put(key,v,n,t,f)


def apply(a,sheet,repack):
    web(a,sheet)
    lips(a,sheet)
    roller(a,sheet)
    yokes(a,sheet)
    fittings(a,sheet)
    for station in ('Front','Rear'):
        for side in ('l','r'):
            returns(a,('Brake_'+station+'_'+side,SHELL))
