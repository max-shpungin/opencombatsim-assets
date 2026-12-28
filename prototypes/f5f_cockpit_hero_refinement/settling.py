# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Resting shape of the two F-2 restraints in seat-local millimetres."""
import numpy as np
from generate import unit
from tread import smooth,field,bell
from seatwork import finish,neutral


def drape(p,n,t,f,rear):
    x,y,z=p.T
    moved=np.zeros(len(p),bool)
    bias=1 if rear else -1
    for side in (-1,1):
        web=(t[:,0]>640)&(t[:,0]<1024)&(t[:,1]>1024)&(x*side>0)&(x*side<141)&(y<30)
        for lower,(lo,hi) in enumerate([(190,395 if side<0 else 368),(539 if side<0 else 512,732)]):
            # Only free lengths. Use the exact centres of unchanged terminal
            # rings at guide, adjuster and tang as boundary conditions.
            sel=web&(-z>lo)&(-z<hi)
            r,rev=np.unique(p[sel],axis=0,return_inverse=True)
            rows=np.argsort(-r[:,2]).reshape(-1,4)
            ends=np.unique(f[sel[f].any(1)])
            fixed=np.unique(p[ends[~sel[ends]]],axis=0)
            start,end=fixed[np.argsort(-fixed[:,2])].reshape(2,4,3).mean(1)
            def path(d):
                a=(d+start[2])/(start[2]-end[2])
                arc=np.sin(np.pi*a)
                if lower:
                    w=a**(2.35+.24*bias*side)
                    # The lower flight rolls onto the lumbar pad. Ease
                    # the rate of descent through both changes of slope.
                    h=np.array([-start[2],590,613,637,673,703,-end[2]])
                    k=np.array([start[1],-67,-47,-39,-32,-19,end[1]])
                    j=np.clip(h.searchsorted(d)-1,0,len(h)-2)
                    m=np.gradient(k,h)
                    b=(d-h[j])/(h[j+1]-h[j])
                    yy=k[j]+(k[j+1]-k[j])*smooth(b)
                    yy+=b*(1-b)*(h[j+1]-h[j])*((1-b)*m[j]-b*m[j+1])
                    yy+=(2.6+1.3*rear)*bell((d-635)/52)
                    angle=-side*arc*(.035+.028*bias)
                else:
                    w=.55*a+.45*smooth(a)
                    yy=start[1]+a*(end[1]-start[1])-arc*(10+side*3+2*bias)
                    angle=arc*(side*.046+bias*.051)
                return start[0]+w*(end[0]-start[0]),yy,angle
            for ids in rows:
                d=-r[ids,2].mean()
                cx,cy,angle=path(d)
                slope=(path(d+.5)[1]-path(d-.5)[1])
                thick=unit(np.array([-angle,1.,slope]))*1.2
                across=unit(np.array([1.,angle,0.]))*(17 if lower else 17.5)
                pairs=ids[r[ids,0].argsort()].reshape(2,2)
                for j,pair in enumerate(pairs):
                    order=pair[r[pair,1].argsort()]
                    r[order]=[cx,cy,-d]+(2*j-1)*across+np.array([-thick,thick])
            p[sel]=r[rev.ravel()]
            moved|=sel

    # A dished centre inside the padded welt, independently collapsed
    # below helmet height. The headbox and the sewn perimeter stay fixed.
    pad=(t[:,0]<640)&(t[:,1]>1024)&(t[:,1]<1536)&(z>-170)&(abs(x)<129)
    assert not (pad[f].any(1)^pad[f].all(1)).any()
    u,v=x[pad],z[pad]
    p[pad,1]-=(5.8+.9*bias)*bell((u-17*bias)/49)*bell((v+18+16*bias)/63)*smooth((74-.2*v-abs(u))/26)
    t[pad,0]=t[pad,0]*.5+320*int(rear)
    moved|=pad
    pan=(t[:,0]<1024)&(t[:,1]<1024)&(z<-700)
    pan&=~((t[:,0]>370)&(t[:,0]<657)&(t[:,1]>180)&(t[:,1]<271)&(y<-9))
    assert not (pan[f].any(1)^pan[f].all(1)).any()
    # Ease the upholstery up around the supported buckle and right web.
    # The left belt already sits within half a millimetre of the cloth.
    a,b,c=p[pan].T
    p[pan,2]+=smooth((c+762)/10)*bell((b-109)/43)*(.87*bell((a+6)/49)+1.1*bell((a-89)/44))
    moved|=pan
    t[pan]=[512*int(rear),276]+t[pan]*[.5,748/1024]
    # Preserve split edge normals while moving the smooth face fans.
    q=p[f]
    axis=unit(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]))
    accum=np.zeros_like(n)
    for j in range(3):
        np.add.at(accum,f[:,j],axis)
    n[moved]=unit(accum[moved])
    return moved


def covers(a,sheet,i):
    # Independent covers with different seam tension on the same patterns.
    s=2*i-1
    y,x=np.indices((512,320))
    u=(2*x-319.5)*330/607
    v=(255.5-y)*330/479-25
    contact=bell((u-s*17)/51)*bell((v+18+s*16)/68)
    folds=0.
    for side in (-1,1):
        levels=([[-128,-117,-81,-36,27,43],[-138,-90,-64,7,47]],
                [[-137,-104,-44,-27,12,43],[-126,-118,-73,-16,33]])[i][int(side>0)]
        for j,level in enumerate(levels):
            d=79-.218*level-side*u
            rise=np.sin(level*1.39)
            h=v-level-.43*rise*d+.004*d*d+2.3*np.sin(j+side+u*.067)
            reach=bell((d-7)/(18+7*rise))*smooth((d+11)/14)
            folds+=reach*(.58*bell((h-3.3)/3)-bell(h/1.86))
    cloud=field(u,v,24,711+i)+.42*field(u,v,9,575+i)
    tone=35+.39*cloud+4.2*contact+6.6*folds
    finish(a,sheet,i*320,1024,tone[:,:,None]+[0,3,6],145-26*contact+2*cloud,4,
           .71*folds+.04*cloud+.018*field(u,v,3.3,579+i)-1.6*contact)
    neutral(a,sheet,i*320,1024,tone,range(30,42),[0,3,6])

    # Use the original pan projection within each half. The first 276
    # rows are reserved for hardware and the lumbar pad.
    y,x=np.indices((748,512))
    u=(x*2-511.5)*410/991
    v=110+(511.5-y*1024/748)*410/991
    side=abs(u)
    dx,dy=side-160,abs(v-110)-135
    outer=np.hypot(np.maximum(dx,0),np.maximum(dy,0))+np.minimum(0,np.maximum(dx,dy))-21
    dx,dy=side-70,198-v
    inner=np.hypot(np.maximum(dx,0),np.maximum(dy,0))+np.minimum(0,np.maximum(dx,dy))-24
    seam=bell((np.maximum(outer,-inner)+3.7)/.82)
    folds=0.
    for sign in (-1,1):
        for j in range(6):
            d=156-u*sign
            angle=np.sin(2.63*j+s+sign)
            h=v+6-48*j-14*angle+d*(.52*angle)-1.8*np.sin(d/9+j)
            folds+=bell(d/(37+9*angle))*(.81*bell((h-4)/4.1)-bell(h/2.8))
        for j in range(2+i):
            d=u*sign-92
            h=v-184-j*(14+3*s*sign)+(.48+.24*sign*s+.09*j)*d+.004*d*d
            folds+=bell((d-17)/(29+7*sign*s))*(.61*bell((h-5)/4.7)-bell(h/3))
    latch=bell(np.maximum(0,abs(u+3)-30)/6)*bell(np.maximum(0,abs(v-109)-17)/6)
    belts=bell(np.maximum(0,abs(v-105-.1*np.maximum(side-92,0))-19)/6)*smooth((side-29)/14)*smooth((157-side)/33)
    sink=bell((v-105)/32)*bell((u+4)/59)
    load=bell((side-53)/7)*bell((v-92)/28)
    rib=np.cos(np.pi*x/2)
    cloud=field(u,v,42,770+i)
    tone=148+4*np.rint((4*cloud+9*folds-18*sink)/4)+8*rib-24*seam-49*latch-28*belts-18*load
    finish(a,sheet,i*512,276,tone[:,:,None]+[0,-7,-29],211-12*sink+4*rib,0,
           .093*rib-1.1*seam+1.04*folds-1.7*latch-.93*belts-.71*load)


def apply(a,sheet,repack):
    for i,station in enumerate(('Front','Rear')):
        key='EjectionSeat_'+station,'Northrop_Albedo_PBR'
        v,n,t,f=a.unpack(key)
        p=v[:,[0,2,1]]*[1,-1,1]+[0,-40,-760]
        axes=n[:,[0,2,1]]*[1,-1,1]
        moved=drape(p,axes,t,f,i)
        v[moved]=p[moved][:,[0,2,1]]*[1,1,-1]+[0,760,-40]
        n[moved]=axes[moved][:,[0,2,1]]*[1,1,-1]
        a.put(key,v,n,t,f)
        covers(a,sheet,i)
