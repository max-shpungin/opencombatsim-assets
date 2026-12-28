# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 pedal arches and shaded console floods, in local RFU millimetres.

Family studies 26/27/29 show the exposed gray return under the panels.
The small reflector, rolled seal and flute pitch are inferences. Preserve
the envelope and station data from enclosure.py and its console_flood.
"""
import numpy as np
from PIL import Image

from structure import Form, BAYS, HARDWARE, SHELL, FINISH, X, Y, Z, unit, run
from patina import vacant
from tread import bell, smooth, indexed
from cheekwork import triangulate


def diffuser(a,sheet):
    # The 22 x 13.97 pane previously cropped the larger round, detachable
    # lamp. Keep those pixels intact. Fit a complete seal around the glass.
    vacant(a,HARDWARE,16,1960,224,88)
    j,i=np.indices((88,224))
    x=(i+.5-112)*11/88
    y=(j+.5-44)*np.hypot(5.63,4.13)/35
    u=np.abs(x)-9.54
    v=np.abs(y)-5.52
    edge=1.08-(np.hypot(np.maximum(u,0),np.maximum(v,0))+np.minimum(np.maximum(u,v),0))
    lip=bell((edge-.03)/.24)
    glass=smooth((edge-.28)/.48)
    crown=bell(x/8.3)*bell(y/5.45)
    prism=np.cos(x*np.pi*12/10.6)
    # Fine vertical prisms behind the rolled edge. The lamp stays passive.
    groove=glass*smooth((edge-.8)/.58)
    light=glass*(89+58*crown)+groove*(5*prism+1.7*np.cos(x*7.11))
    color=np.array([27,29,30])+np.rint(light[...,None]*[1,.94,.79]+lip[...,None]*74)
    orm=np.stack((198+57*glass,134-71*glass-31*lip+6*groove*prism,20+109*lip),axis=2)
    relief=.19*lip+.35*glass+.12*crown+.039*prism*groove
    dy,dx=np.gradient(relief,np.hypot(5.63,4.13)/35,.125)
    normal=unit(np.stack((-dx,dy,np.ones_like(dx)),axis=2))
    for which,values in ((0,128+127*normal),(1,orm),(2,color)):
        data=np.clip(np.rint(values),0,255).astype('uint8')
        if which==2:
            indexed(sheet(a,which),data,16,1960)
        else:
            sheet(a,which).paste(Image.fromarray(data),(16,1960))


def returns(a,sheet):
    # A private strip for each draw depth. Avoid stretching the stamped
    # swatch across a shallow return. No contact marks repeated by station.
    vacant(a,SHELL,0,1080,32,960)
    y,x=np.indices((960,32))
    x=x+.5
    knee=y>=544
    socket=y>=836
    shoulder=bell((x-np.where(knee,7.9,9.4))/1.08)
    root=smooth((x-16.)/10.)
    color=83+6*shoulder-11*root
    rgb=color[...,None]+[0,8,16]
    orm=np.stack((255-49*root,148-16*shoulder+12*root,20+shoulder*9),axis=2)
    seat=bell((x-8.35)/2.05)
    rgb[socket]=[24,27,31]+(seat[socket]*61-8*root[socket])[:,None]
    orm[socket]=np.stack((241-64*root,142-36*seat,58+70*seat),axis=2)[socket]
    indexed(sheet(a,23),np.rint(rgb).astype('uint8'),0,1080)
    indexed(sheet(a,22),np.rint(orm).astype('uint8'),0,1080)
    indexed(sheet(a,21),np.full((*x.shape,3),[128,128,255],dtype='uint8'),0,1080)


def enamel(a,sheet,k):
    # Match the four independent projections from installed.walls. The
    # aft oxygen controls share a strip below one of these plates.
    x0,y0=152,949+274*k
    w,h=864,215
    for key in a.parts:
        if not isinstance(key,tuple) or key[1]!=FINISH:
            continue
        p,n,uv,f=a.unpack(key)
        q=uv[f]
        hits=((q.max(1)>[x0-5,y0-5])&(q.min(1)<[x0+w+5,y0+h+5])).all(1)
        if hits.any():
            assert key[0]==('Pilot_Panels' if k<2 else 'Instructor_Panels')
            assert (abs(p[f[hits],0]-(1 if k%2 else -1)*435)<.002).all()
    j,i=np.indices((h,w))
    y=(725-x0-i-.5)/.81
    z=(763+274*k-y0-j-.5)/.81
    mask=np.zeros((h,w))
    for left,right,sill,top,lo,hi,front,aft,_ in BAYS[k]:
        # Distance from the two tangent quadrants and exposed straight lands.
        length=np.where(y<lo,lo-left,right-hi)
        height=np.where(y<lo,aft,front)
        u=np.maximum(0,np.maximum(lo-y,y-hi))
        v=np.maximum(0,z-top+height)
        d=(np.hypot(u/length,v/height)-1)*np.minimum(length,height)
        mask=np.maximum(mask,smooth((69-abs(d))/46)*smooth((z-sill+24)/33))
    mask*=smooth(np.minimum.reduce((j,i,h-1-j,w-1-i))/10)
    rect=(x0,y0,x0+w,y0+h)
    color=np.asarray(sheet(a,29).crop(rect)).astype(float)
    orm=np.asarray(sheet(a,28).crop(rect)).astype(float)
    # Suppress broad, quantized blotches without erasing the darker
    # occlusion cast by actual fittings or their individual metal flecks.
    mix=mask*smooth((orm[:,:,0]-161)/53)*smooth((36-orm[:,:,2])/16)
    for idx,pic,goal in ((29,color,[84,92,99]),(28,orm,[248,151,18])):
        # Only the enamel retains the gentler falloff. Keep contact
        # shadows at the fittings and the rubbed metal on the face.
        w=np.rint(mix*3)/3 if idx==29 else (mix>.42).astype(float)
        data=pic+np.rint(.82*w[...,None]*(goal-pic))
        sheet(a,idx).paste(Image.fromarray(data.astype('uint8')),rect)


def opening(skin,optic,side,bay):
    a,b,sill,top,lo,hi,h,g,lamp=bay
    x,y,z=skin.p.T
    u,v=skin.uv.T
    strip=(abs(side*x-442)<7.2)&(y>a-.1)&(y<b+.1)&(z>=sill-.1)&(z<=top+.1)
    strip&=(u<=244)&(u>=12)&np.isin(v,[94,101,142])
    ids=np.flatnonzero(strip)
    assert len(ids)==84 and strip[skin.f].all(1).sum()==strip[skin.f].any(1).sum()==108
    ids=ids[np.lexsort((u[ids],v[ids]))].reshape(3,28)
    # The projected width follows the physical draw. Both sides of each
    # tangent share their shading normal.
    s=run(skin.p[ids[0]])
    skin.uv[ids,0]=np.array([7.,10.,25.])[:,None]
    skin.uv[ids,1]=1092+518*s/s[-1]
    theta=np.arange(13)*np.pi/24
    tangent=np.vstack(([0,0,1],np.c_[theta*0,-(b-hi)*np.sin(theta),h*np.cos(theta)],
                       np.c_[theta*0,-(lo-a)*np.cos(theta),-g*np.sin(theta)],[0,0,-1]))
    inward=unit(np.cross(X,tangent))
    skin.n[ids]=[unit(inward*.06-side*X),unit(inward-.46*side*X),unit(inward-.208*side*X)]

    # Locate the pane by its four original corners. Retain the exact
    # glass boundary and the outer crease, turning a keeper between them.
    origin=np.array([side*441.08,lamp,top-17.33])
    dx=unit(np.array([side*5.63,0,-4.13]))
    normal=unit(-side*4.13*X-5.63*Z)
    order=np.array([[1,-1],[1,1],[-1,1],[-1,-1]])
    corners=origin+order@np.array([np.hypot(5.63,4.13)*dx,11*Y])
    dist=np.linalg.norm(corners[:,None]-optic.p[None],axis=2)
    assert (dist.min(1)<.002).all() and (dist<.002).sum()==4
    glass=dist.argmin(1)
    lower=optic.p[glass]
    optic.uv[glass]=[128,2004]+order[:,::-1]*[88,35]
    aperture=(abs(side*x-441.5)<8.3)&(abs(y-lamp)<14.1)&(z<top-9)&(z>top-24.1)
    aperture&=(u>1550)&(u<1780)&(v<230)
    assert aperture[skin.f].all(1).sum()==aperture[skin.f].any(1).sum()==10
    rim=np.flatnonzero(aperture)
    dist=np.linalg.norm(lower[:,None]-skin.p[rim],axis=2)
    assert (dist.min(1)<.001).all() and (dist<.001).sum()==4
    seats=rim[dist.argmin(1)]
    outer=np.setdiff1d(rim,seats)
    assert len(outer)==6
    # Extend to the plane of the outer seat and leave a positive draft.
    depth=(skin.p[outer]-origin)@normal
    assert abs(depth-1.14).max()<.02
    upper=lower+depth.mean()*normal+.23*order@np.array([dx,Y])
    skin.p[seats]=upper
    skin.n[rim]=normal
    skin.uv[rim]=[1664,128]+(skin.p[rim]-origin)@np.array([dx,Y]).T*6
    # Dark throat with a narrow machined land around the glass.
    lengths=run(np.vstack((upper,upper[0])))
    for j in range(4):
        pair=[j,(j+1)%4]
        towards=unit(origin-lower[pair].mean(0))
        q=unit(towards+.19*normal)
        skin.grid([upper[pair],lower[pair]],q,
                  [np.c_[np.full(2,w),1928+98*lengths[j:j+2]/lengths[-1]] for w in (7,25)])


def knee(panel,side):
    # The visible flange is the 18 mm carrier at 684, ahead of the
    # independent inner return, the rounded cheek and the cable socket.
    old=np.array([(75,-511.8),(237,-511.8),(254,-514),(266,-521),(273,-533),
                  (276,-544),(276,-602),(283,-604),(286,-595),(286,-511),
                  (252,-504),(75,-504)])
    x,y,z=panel.p.T
    mask=(abs(y-693)<9.003)&(abs(x)<287)&(z<-503)&(x*side>74)
    near=np.flatnonzero(mask)
    d=np.linalg.norm(np.c_[side*x[near],z[near]][:,None]-old,axis=2)
    ids=np.full(len(x),-1)
    ids[near]=np.where(d.min(1)<.002,d.argmin(1),-1)
    index=ids[panel.f]
    flange=(index>=0).all(1)
    caps=flange&(np.ptp(y[panel.f],axis=1)<.002)
    strip=flange&~caps&(index<7).all(1)
    assert 19<=caps.sum()<=20 and strip.sum()==12
    panel.keep[caps|strip]=False

    # Cubic quarter bend. Its projected area, measured on the actual
    # twelve chords, matches the four-chord cutout to 0.001 square mm.
    t=np.linspace(0,1,13)[:,None]
    b=old[1]
    e=old[5]
    c=b+[.5494191153*39,0]
    d=e+[0,.5494191153*32.2]
    bend=b*(1-t)**3+3*c*t*(1-t)**2+3*d*t*t*(1-t)+e*t**3
    def area(q):
        return np.sum((q[:-1,0]+q[1:,0])*.5*np.diff(q[:,1]))
    assert abs(area(bend)-area(old[1:6]))<.001
    shape=np.vstack((old[:1],bend,old[6:]))
    path=shape[:15]
    tangent=unit((c-b)*(1-t)**2+2*(d-c)*t*(1-t)+(e-d)*t*t)
    tangent=np.vstack((tangent[0],tangent,tangent[-1]))
    inward=np.c_[side*tangent[:,1],np.zeros(len(path)),-tangent[:,0]]
    # Check clearance to the inner cutout for each 2.7 mm screw, including
    # the fastener above the bend and the one on the vertical leg.
    w=path[1:]-path[:-1]
    for centre in ([88,-508],[246,-508],[280,-566]):
        p=centre-path[:-1]
        frac=np.clip((p*w).sum(1)/(w*w).sum(1),0,1)
        assert np.linalg.norm(p-w*frac[:,None],axis=1).min()>3.7
    planes=[np.c_[side*shape[:,0],np.full(len(shape),j),shape[:,1]] for j in (684,702)]
    f=triangulate(shape)
    for flat,normal in zip(planes,(-Y,Y)):
        panel.piece(flat,normal,[9,9]+(shape-[75,-504])*[238/211,-238/100],f)
    lengths=run(path)
    wall=[q[:len(path)] for q in planes]
    panel.grid(wall,[unit(inward-.085*Y),unit(inward+.04*Y)],
               [np.c_[np.full(len(path),j),1636+266*lengths/lengths[-1]] for j in (7,25)])


def apply(a,sheet,repack):
    diffuser(a,sheet)
    returns(a,sheet)
    for rear,station in enumerate(('Front','Rear')):
        skin=Form(a,'CockpitTub_'+station)
        optic=Form(a,'CockpitTub_'+station,HARDWARE)
        panel=Form(a,'Instructor_Panels' if rear else 'Pilot_Panels')
        for side in (-1,1):
            k=rear*2+int(side>0)
            enamel(a,sheet,k)
            for bay in BAYS[k]:
                opening(skin,optic,side,bay)
            knee(panel,side)
        for part in (skin,optic,panel):
            part.finish(a,repack)
