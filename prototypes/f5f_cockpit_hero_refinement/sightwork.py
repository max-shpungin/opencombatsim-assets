# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""ASG-31 camera casting and F-2 stowage hardware. All dimensions in mm."""
import numpy as np
from forwardwork import swatch
from tread import bell,field,indexed,smooth
from generate import unit


def camera(a,sheet):
    # Owner 09. Keep the two actual apertures, front panel and mounting
    # dimensions. Run the normal around the casting at each existing course.
    v,n,t,f=a.unpack('Pilot_Fittings')
    x,y,z=v.T
    dx=x-np.clip(x,-105,105)
    dz=z-np.clip(z,-692,-570)
    r=np.hypot(dx,dz)
    levels=[-92.6,-57,-54.1,-53]
    ring=[(abs(y-h)<.001)&(abs(r-rad)<.001) for h,rad in zip(levels,[12,12,11.5,10])]
    for j in range(3):
        band=(ring[j]|ring[j+1])[f].all(1)&(np.ptp(y[f],axis=1)>.2)
        ids=np.unique(f[band])
        assert len(ids)==(76 if j==0 else 80) and not np.isin(ids,f[~band]).any()
        tilt=np.interp(y[ids],levels,[0,.04,.49,1.54])
        u=np.cos(tilt)/r[ids]
        n[ids]=np.c_[u*dx[ids],np.sin(tilt),u*dz[ids]]
        # Unroll each cheek and the return above the fascia. Split only
        # at the aft tangencies, retaining the original aft wall finish.
        on=band&(np.ptp(x[f],axis=1)<200)
        ids=np.unique(f[on])
        arc=105+12*np.arctan2(abs(dx[ids]),dz[ids])+np.clip(-570-z[ids],0,122)
        t[ids]=np.c_[473+.73*np.sign(x[ids])*arc,847+(-53-y[ids])*1.25]
        front=band&(np.ptp(x[f],axis=1)>200)&(z[f].mean(1)>-570)
        ids=np.unique(f[front])
        t[ids]=np.c_[473+.73*x[ids],847+(-53-y[ids])*1.25]
    lid=(abs(y+53)<.001)&(abs(x)<116)&(abs(z+631)<71.1)&(t[:,0]>2000)
    top=lid[f].all(1)
    ids=np.unique(f[top])
    assert len(ids)==40 and not np.isin(ids,f[~top]).any()
    t[ids]=np.c_[1248+.8*x[ids],568.5+.75*(z[ids]+631)]
    # Follow the same rounded corners down through the rolled lower seam.
    at=(abs(x)<118)&(abs(z+631)<74)&(r>8)&(r<12.1)&(y>=-95.401)&(y<=-92.599)
    seam=at[f].all(1)&(np.ptp(y[f],axis=1)>.2)
    ids=np.unique(f[seam])
    assert len(ids)==320 and not np.isin(ids,f[~seam]).any()
    end=np.interp(y[ids],[-95.4,-94.6,-93.94,-93.45,-92.6],[104,104.82,104.88,104.53,105])
    radial=unit(np.c_[x[ids]-np.clip(x[ids],-end,end),dz[ids]])
    n[ids[:,None],[0,2]]=radial*np.linalg.norm(n[ids][:,[0,2]],axis=1)[:,None]
    a.put('Pilot_Fittings',v,n,t,f)

    # Broken silvering along exposed corners. Fine stipple in the black
    # paint stops at the rubs on the rolled top and the optical slot.
    for cap in (False,True):
        if cap:
            y,x=np.indices((125,208),dtype=float)
            u,w=(x-103.5)/.8,(y-62)/.75
            perimeter=10-np.hypot(np.maximum(0,abs(u)-105),np.maximum(0,abs(w)-61))
            opening=np.hypot(np.maximum(0,abs(u)-55.5),np.maximum(0,abs(w-41)-3))-10
            edge=np.minimum(perimeter,opening)
            foot=np.maximum(abs(u)-84.5,abs(w+40.25)-27.75)
            screw=np.hypot(abs(u)-100,w-62)-3.5
            hinge=np.hypot(u+102.7,w+5)-8.15
            bed=bell(foot/3)+.62*bell((opening-1)/1.7)+.85*bell(screw/1.6)+bell(hinge/2.3)
            touch=bell((w-60)/12)*bell((u+8)/53)
            base=(1144,506)
        else:
            y,x=np.indices((71,410),dtype=float)
            u,w=(x-204.5)/.73,(y-12.5)/1.25
            edge=np.minimum(abs(w-1.2),abs(w-39.4))
            corner=bell((abs(u)-113)/4)
            # Corner rub is concentrated at the top and at the rolled seam.
            edge=np.minimum(edge,3.8*(1-corner)+.8+np.minimum(abs(w-7),abs(w-35))*.55)
            bed=bell((w-39.4)/1.7)
            touch=corner+.5*bell((abs(u)-168)/26)*bell((w-15)/10)
            base=(268,834)
        chip=field(x,y,1.8,103)
        coarse=field(x,y,11.,197)
        # Localized abrasion on the catch side, the service lip and where
        # fingers bear on the casting. Most of the perimeter stays intact.
        rub=bell((u+27)/18)+.82*bell((u-86)/11)+.48*bell((u+109)/9)
        wear=bell((edge-.23)/.73)*smooth(-.31+.66*chip+.22*coarse+.57*rub)
        tone=33+1.5*coarse+.62*chip+3*touch+68*wear-12*bed
        color=(4*np.rint(tone/4))[:,:,None]+[0,4,4]
        orm=np.dstack([252-88*bed,159+3*coarse-17*touch-50*wear,23+144*wear])
        swatch(a,sheet,base,color,orm,.021*chip-.18*wear-.13*bed,1.1)


def fittings(a,sheet):
    # Top of the pressed stiffener, two spring ends and the nickel hasp.
    # The latch and strap have their own small islands. Side and bottom
    # faces retain their original paint and their hard support normals.
    for rear,seat in enumerate(('Pilot_Panels','Instructor_Panels')):
        v,n,t,f=a.unpack(seat)
        x,y,z=v.T
        new=[]
        for starboard in (True,False):
            angle=np.deg2rad(8.5 if starboard else 15.25)
            s,c=np.sin(angle),np.cos(angle)
            u=x+(-355 if starboard else 355)
            w=(y+515)*s+z*c
            h=(y+515)*c-z*s
            if starboard:
                w-=(-113.775 if rear else 10.05)
                h-=4.6
                half=190.5 if rear else 152.4
                on=(abs(u)<61)&(abs(w)<half)&(h>-.8)&(h<10)
                rib=on&(abs(t[:,0]-1048)<3)&(u<13)
                ids=np.unique(f[rib[f].all(1)])
                assert len(ids)==(130 if rear else 122)
                length=np.interp(abs(w[ids]),[0,half-28,half-9],[0,53,96])
                t[ids]=np.c_[58+2*(u[ids]+9.2),1242+np.sign(w[ids])*length]
                band=on&(abs(t[:,0]-360)<3)
                hinge=on&(abs(t[:,0]-1048)<3)&(u>53)
                new.extend([(band,58+1.7*(u+28),1372+2*(w+half-33.6)),
                            (hinge,58+9*(u-55.22),1486+18*((w/(half-6)*4+.5)%1-.5))])
            else:
                w+=566.42
                h-=76.96
                latch=(abs(u-47)<14)&(abs(w)<12)&(abs(h-10)<6)&(abs(t[:,0]-883)<2)
                new.append((latch,58+3*(u-47),1428+2.5*w))
        # Split chart borders at the vertical returns. Preserve face
        # ordering so the material provenance stays identical.
        old=f.copy()
        p=v[old]
        normal=unit(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
        for on,U,V in new:
            select=on[old].all(1)
            select&=normal[:,1]>.52
            chart=np.c_[U,V]
            tri=chart[old].astype('float16').astype(float)
            d,e=(tri[:,1:]-tri[:,:1]).transpose(1,0,2)
            select&=abs(d[:,0]*e[:,1]-d[:,1]*e[:,0])>.5
            ids,inv=np.unique(f[select],return_inverse=True)
            assert len(ids)>10
            f[select]=len(v)+inv.reshape(-1,3)
            v,n,t=[np.vstack(pair) for pair in ((v,v[ids]),(n,n[ids]),(t,chart[ids]))]
        ids,inv=np.unique(f,return_inverse=True)
        a.put(seat,v[ids],n[ids],t[ids],inv.reshape(-1,3))

    y,x=np.indices((386,100),dtype=float)
    x-=49.5
    y+=1024.5
    grain=field(x,y,3,414)
    stain=field(x,y,20,175)
    # The long slot and the pressed flanks catch hands. The knuckle ends
    # retain a little graphite. Keep all three off the adjacent stencil.
    edge=bell((abs(x)-26)/5)
    well=bell((abs(x)-36)/4)
    slot=bell((np.maximum(abs(x)-6,abs(y-1138)-6))/2.2)
    rub=bell(x/18)*bell((y-1138)/24)
    paint=92+3*stain+.7*grain+9*edge-29*well-32*slot+7*rub
    rough=160-27*edge-24*rub+5*stain
    metal=18+23*edge
    ao=252-78*well-117*slot
    rgb=(4*np.rint(paint/4))[:,:,None]+[0,8,12]
    for origin,width,color,gloss,m in [(1268,12,[23,24,26],185,0),
                                        (1324,27,[158,155,147],110,194),
                                        (1382,5,[87,94,100],142,47)]:
        d=abs(y-origin)
        hit=d<22 if origin!=1324 else d<36
        rim=bell((d-width)/2.2)
        burn=bell((x+16)/12)*bell((y-origin)/18)
        wrinkle=4*np.rint((1.5*grain+4*stain+rim*(24+8*grain)+burn*16)/4)
        rgb[hit]=color+wrinkle[hit,None]
        rough[hit]=(gloss-23*burn-22*rim+7*grain)[hit]
        metal[hit]=m
        ao[hit]=255
    swatch(a,sheet,(8,1128),rgb,np.dstack([ao,rough,metal]),.023*grain-.19*slot,1)


def contact(a,sheet):
    # Both port lids share a stencil. Each starboard lid uses its own
    # scale and reuses the straight sections. Affect only the response
    # of bare paint. Leave colour, legends and all existing cuts intact.
    for i,rect,cx,cy,scale,half in [(4,(372,4,682,356),527.25,180,2.875,0),
            (4,(8,1308,337,1741),172.5,1524.5,2.325,95.25),
            (7,(9,262,416,962),212.5,612,2.875,123.825)]:
        pic=sheet(a,i)
        data=np.array(pic.crop(rect).convert('RGB'))
        y,x=np.indices(data.shape[:2])
        u=(x+rect[0]+.5-cx)/scale
        w=(y+rect[1]+.5-cy)/scale
        if half:
            rib=np.hypot(u+9.2,np.maximum(0,abs(w)-half+28))
            shadow=bell((rib-19)/2.8)+bell((u-54)/3.3)
            rub=bell((u+34)/8)*bell((w+half-33.6)/13)
            exposed=(abs(u-26)>7)&(abs(u)<60)
        else:
            catch=np.maximum(abs(u-38.3)-10.9,abs(w)-16.55)
            shadow=bell(catch/3.6)+bell((u+52)/3.2)
            rub=bell((u-43)/14)*bell(w/24)
            exposed=abs(u+1.56)>12
        valid=exposed&(data[:,:,0]==255)&(data[:,:,1]==148)
        grime=field(x,y,24,i+238)
        data[valid,0]=np.clip(255-16*np.rint(5*shadow[valid]),100,255)
        data[valid,1]=np.clip(148-12*np.rint((3*rub+.36*grime)[valid]),105,176)
        indexed(pic,data,*rect[:2])


def apply(a,sheet,repack):
    camera(a,sheet)
    fittings(a,sheet)
    contact(a,sheet)
