# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Installed Northrop seat, Fig 1-70 and study views 31-35.

Work in the generator's eye-relative millimetres. Barrel centreline, pin
centres and cheek lands come from the installation. Collar sections, fillets,
fastening details and cover tension are visual fits, shared by both seats.
"""
import numpy as np
from PIL import Image
from generate import unit
from tread import field, bell, smooth, indexed

X,Y,Z=np.eye(3)
# Narrow developed swatches in the unused region above the U notch.
# Bright zinc, satin, black oxide, casting, cadmium, seal, journal, phosphate.
METAL=[
    ((191,196,196), 75,204), ((135,141,144),105,178),
    ((42,46,49),115,77), ((102,110,117),148,29),
    ((161,132,84),100,178), ((22,24,26),172,0),
    ((157,162,166),89,194), ((73,78,83),131,108)]


class Tools:
    def __init__(self):
        self.blocks=[]
        self.faces=[]
        self.size=0

    def patch(self,p,n,t,faces):
        self.blocks.append(np.column_stack((p,n,t)))
        self.faces.extend(self.size+np.asarray(faces))
        self.size+=len(p)

    def band(self,p,q,n,m,finish):
        # Shared radial normals through the seam. Use separate normals at a
        # shoulder so a highlight never runs straight through a change of cut.
        count,other=len(p)-1,len(q)-1
        if finish=='knurl':
            # Original Northrop diamond cut. Keep the teeth fine on a short grip.
            chart=np.column_stack([np.linspace(1032,1528,count+1),np.full(count+1,1422)])
            span=98
        else:
            chart=np.column_stack([np.linspace(403,621,count+1),np.full(count+1,14+20*finish)])
            span=12
        if count==other:
            a=np.arange(count)
            b=a+count+1
            faces=np.vstack([np.c_[a,a+1,b+1],np.c_[a,b+1,b]])
            top=chart+[0,span]
        else:
            # Stitch by angle along the straight journal. No buried walls,
            # mismatched seam or T-junction between two sampling densities.
            top=np.linspace(chart[0],chart[-1],other+1)+[0,span]
            faces=[]
            i=k=0
            while i<count or k<other:
                j=count+1+k
                if (2*i+1)*other<(2*k+1)*count:
                    faces.append([i,i+1,j])
                    i+=1
                else:
                    faces.append([i,j+1,j])
                    k+=1
        self.patch(np.vstack([p,q]),np.vstack([n,m]),np.vstack([chart,top]),faces)

    def turn(self,origin,axis,stations,coats,sides,cap=(None,None),flat=False,roll=(),clock=0.):
        # Roll only specified junctions. The long cylindrical journals retain
        # their true radial normals right to the beginning of the fillet.
        u=unit(np.cross(axis,Z if abs(axis@Z)<.9 else X))
        v=np.cross(axis,u)
        counts=np.broadcast_to(sides,(len(stations),))
        rings=[]
        rays=[]
        for (d,r),count in zip(stations,counts):
            angle=np.linspace(0,2*np.pi,count+1)+clock
            radial=np.outer(np.cos(angle),u)+np.outer(np.sin(angle),v)
            rays.append(radial)
            rings.append(origin+d*axis+r*radial)
        profile=np.diff(stations,axis=0)
        assert len(coats)==len(profile)
        for j,coat in enumerate(coats):
            def normal(k,adjacent):
                tangent=profile[j]
                if k in roll:
                    tangent=tangent+profile[adjacent]
                dz,dr=unit(tangent)
                return dz*rays[k]-dr*axis
            a,b=normal(j,j-1),normal(j+1,j+1)
            if flat:
                for i in range(counts[j]):
                    pair=slice(i,i+2)
                    plane=np.tile(unit(a[pair].sum(0)),(2,1))
                    self.band(rings[j][pair],rings[j+1][pair],plane,plane,coat)
            else:
                self.band(rings[j],rings[j+1],a,b,coat)
        for j,coat in zip((0,-1),cap):
            if coat is None:
                continue
            sign=1 if j else -1
            sides=counts[j]
            theta=np.linspace(0,2*np.pi,sides+1)+clock
            st=np.c_[np.cos(theta[:-1]),-np.sin(theta[:-1])]
            uv=[1648,1888]+61*st if coat=='stud' else [510,20+20*coat]+[85,6]*st
            self.patch(rings[j][:-1],np.tile(sign*axis,(sides,1)),uv,
                       [[0,i,i+1][::sign] for i in range(1,sides-1)])

    def lug(self,origin,u,v,outline,depth,bevel,coat,paint=False):
        # Offset a convex die normal to each tangent. Carry the rolled edge
        # continuously around the nose but leave the seating face flat.
        profile=np.array(outline,float)
        along=unit(np.roll(profile,-1,axis=0)-profile)
        edge=along[:,::-1]*[1,-1]
        before=np.roll(edge,1,axis=0)
        offset=(before+edge)/(1+(before*edge).sum(1)[:,None])
        plane=np.stack([u,v])
        w=np.cross(u,v)
        base=origin+profile@plane
        back=base-depth*w
        lip=base-bevel*w
        face=base-bevel*offset@plane
        count=len(base)
        first=len(self.blocks)
        normal=unit(offset@plane)
        for i in range(count):
            a=[i,(i+1)%count]
            n=normal[a].copy()
            # Retain a break at square corners where the ears enter the seat.
            n[(before[a]*edge[a]).sum(1)<.56]=edge[i]@plane
            self.band(back[a],lip[a],n,n,coat)
            self.band(lip[a],face[a],unit(n+w*.23),unit(n*.23+w),1)
        for sign,row in [(-1,back),(1,face)]:
            # Fit an affine chart to the physical face. The thin rail
            # corners retain positive UV area after half storage by using
            # short perimeter edges and an interior centre for the fan.
            centre=row.mean(0)
            local=(np.vstack([row,centre])-centre)@plane.T
            span=np.ptp(local,axis=0)
            mid=(local.min(0)+local.max(0))/2
            uv=[510,20+20*coat]+(local-mid)/span*[176,-12]
            self.patch(np.vstack([row,centre]),np.tile(sign*w,(count+1,1)),uv,
                       [[i,(i+1)%count,count][::sign] for i in range(count)])

        # The casting sides use quiet enamel, away from the lip wear.
        # Project the large rail and shell faces onto the original paint.
        for block in self.blocks[first:]:
            if paint or coat==3:
                centre=1280 if coat==2 else 1792
                uv=block[:,6:]
                lo=uv.min(0)
                block[:,6:]=[centre-160,204]+(uv-lo)/np.ptp(uv,axis=0)*[320,608]
            elif len(block)==4:
                block[:,6]=510+(block[:,6]-510)*.077

    def bolt(self,p,r,clock):
        # Form a dished washer under the wrench flats. Embed the shank end
        # in the washer, keeping the exposed crown clear of the contact ring.
        self.turn(p,X,[(-.28,r),(.61,r),(.85,r*.63)],[2,1],12,roll=(1,))
        self.turn(p,X,[(.46,r*.78),(2.68,r*.78),(3.14,r*.64)],[7,0],
                  6,(None,'stud'),flat=True,clock=clock)


def barrel(job,counts):
    axis=unit(Y+.06*Z)
    up=np.cross(X,axis)
    p=np.array([177.,-261.,-98.])
    # One continuous skin through the two trunnions. Each clamp has a dark
    # bedding ring and rolled shoulders. A shallow stepped plug closes the
    # original tip length. End details are fits, not visible in study 34.
    job.turn(p,axis,[(0,11),(2.6,15.9),(10.4,15.9),(13.4,14),
                     (17.1,14),(17.6,15.65),(18.7,16.95),(29.3,16.95),
                     (30.4,15.65),(30.9,14),(34,14),(36.7,17),
                     (60.1,17),(60.6,18.65),(61.7,19.95),(72.3,19.95),
                     (73.4,18.65),(73.9,17),(84.3,17),(87,16.2),(88,14),
                     (113.5,14),(121.8,8.4),(137.7,8.4),(140.,6.5),
                     (140.,4.28),(139.5,3.94),(140.7,3.28)],
             [1,2,0,1, 5,1,3,1,5, 1,4,2, 5,1,3,1,5, 2,4,0,
              6,7,'knurl',1,0,5,4],
             counts,(7,'stud'),
             roll=(1,2,5,6,7,8,13,14,15,16,18,21,22,23,24),clock=np.pi)

def actuator(job):
    axis=unit(Y+.06*Z)
    up=np.cross(X,axis)
    p=np.array([177.,-261.,-98.])
    barrel(job,[20]*4+[26]*6+[24]*2+[28]*6+[24]*4+[16]*6)
    for d,r,angle in ((24,14,.17),(67,17,.48)):
        # Arched mounting ears in the plane of the clamp. Their inboard
        # returns bury into the X=146 land and their toes enter the band.
        centre=p+d*axis-(r+1)*X
        arch=[(6.55*np.cos(t),18+7.65*np.sin(t)) for t in np.linspace(0,np.pi,9)]
        job.lug(centre,axis,up,[(-6.5,-6),(6.5,-6),*arch],34-r,1.03,3)
        job.bolt(centre+18*up,4.88,angle)

    # A continuous tapered link with a full-radius nose and rounded heel.
    # Keep both pin centres on the original seat cheek.
    nose=[(-166.25+11.25*np.cos(t),-120+11.25*np.sin(t))
          for t in np.linspace(-np.pi/2,np.pi/2,11)]
    heel=[(-210+7.8*np.cos(t),-126+7.8*np.sin(t))
          for t in np.linspace(np.pi,1.5*np.pi,6)]
    job.lug(np.array([161.,0,0]),Y,Z,[*heel,*nose,(-204,-110.3),(-211,-112.4),
            (-215.1,-115.9),(-217.2,-120.5)],9.15,1.22,7)
    for y,z,r,angle in ((-194,-119,5.85,.04),(-211,-127,4.72,.37)):
        pin=np.array([146.,y,z])
        job.turn(pin,X,[(-3.8,5.2),(6.55,5.2)],[4],8)
        job.bolt(pin+15*X,r,angle)


def services(job):
    # Turn each crimp down into its original rubber sleeve. Leave the
    # moving suit lid, hinge and the two hose routes exactly as installed.
    p=np.array([-181.,-56.,-314.])
    job.turn(p,Z,[(16.7,11.6),(17.9,13.94),(20.4,13.94),(21.45,10.)],
             [2,0,7],16,roll=(1,2))
    fwd=unit(Y+.12*Z)
    q=np.array([173.,-119-.12*508,-252.])+(12+11.74)*fwd
    job.turn(q,fwd,[(22.5,12.4),(23.8,16.45),(27.5,16.45),(29.2,12.4)],
             [2,1,4],16,roll=(1,2))


# Seat-back frame of ejection_seat.frame, in the installed 0.12-slope plane.
BACK=np.array([0.,-119-.12*279,-481.])
UP=unit(Z-.12*Y)
FWD=unit(Y+.12*Z)


def rails(job):
    # Keep the four straight lands and rear radii. Increase sampling where
    # the exposed tops turn and carry the edge normal through the crown.
    for x,w,h,r,off,depth,bevel,steps,coat in (
            (0,193,337,28,0,24,4,8,2),
            (-178,12,318,10,5,8,2,5,3),
            (178,12,318,10,5,8,2,5,3)):
        curve=[]
        for i,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            n=steps if sy>0 else steps//2
            for a in np.linspace(i,i+1,n+1)*np.pi/2:
                curve.append((sx*(w-r)+r*np.cos(a),sy*(h-r)+r*np.sin(a)))
        job.lug(BACK+x*X+off*FWD,-X,UP,curve,depth,bevel,coat,paint=True)


def chair(xyz,f,v):
    x,h,d=np.stack([X,UP,FWD])@(xyz-BACK).T
    # Match only the original die's corner vertices in its three planes.
    def corners(centre,w,h0,r,off,depth,bevel):
        dx=abs(abs(x)-centre)
        planes=(abs(d-off)<.01)|(abs(d-off+depth)<.01)|(abs(d-off+bevel)<.01)
        return (planes&(dx<=w+.01)&(dx>w-r-1)&(abs(h)<=h0+.01)&(abs(h)>h0-r-1))[f].all(1)
    shell=corners(0,193,337,28,0,24,4)
    ribs=corners(178,12,318,10,5,8,2)
    # Clear the 43 mm Adel shoe at h=138.3, keeping the countersunk rims
    # seated on the same rail face outside both ends of the flange.
    for height,shift in ((160,7),(116,-7)):
        stud=(abs(x-178)<3.6)&(abs(h-height)<3.6)&(abs(d-5)<1)
        assert stud[f].all(1).sum()==7 and not (stud[f].any(1)^stud[f].all(1)).any()
        v[stud]+=shift*UP[[0,2,1]]*[1,1,-1]
    assert shell.sum()==110 and ribs.sum()==116
    return shell|ribs


def assembly(a,repack):
    import restraints
    delta=0
    for station in ('Front','Rear'):
        key='EjectionSeat_'+station,'Northrop_Albedo_PBR'
        v,n,t,f=a.unpack(key)
        xyz=v[:,[0,2,1]]*[1,-1,1]+[0,-40,-760]
        job=Tools()
        actuator(job)
        services(job)
        rails(job)
        replacements=restraints.panels(job,xyz,t,f,station=='Front')
        restraints.hang(xyz,n,t,f,station=='Rear')
        v[:]=xyz[:,[0,2,1]]*[1,1,-1]+[0,760,-40]
        mesh=np.vstack(job.blocks)
        points=mesh[:,[0,2,1]]*[1,1,-1]+[0,760,-40]
        axes=mesh[:,[3,5,4]]*[1,1,-1]
        use=((xyz[f]>=[145.9,-262,-134.2])&(xyz[f]<=[195,-119,-65])).all((1,2))
        assert use.sum()==484 and not np.isin(f[use],f[~use]).any()
        use|=chair(xyz,f,v)|replacements
        delta+=len(job.faces)-use.sum()
        assert not np.isin(f[use],f[~use]).any()
        # The lumbar roll has its own grey cloth panel in 32 and 35.
        # Separate its developed chart from the vinyl, retain both welts.
        pillow=(t[:,0]<640)&(t[:,1]>1024)&(t[:,1]<1536)&(xyz[:,2]<-580)&(abs(xyz[:,0])<190)
        assert pillow[f].all(1).sum()>240
        t[pillow]=[374,184]+(t[pillow]-[16,1040])*[.456,.17]
        if station=='Rear':
            t[pillow,0]=1025-t[pillow,0]
        extra=('Northrop | Improved seat',len(v)+np.array(job.faces))
        repack(a,key,np.vstack([v,points]),np.vstack([n,axes]),np.vstack([t,mesh[:,6:]]),f,~use,extra)
    print('Northrop installed delta',delta)


def finish(a,sheet,x,y,rgb,rough,metal,height=None):
    if height is not None:
        dv,du=np.gradient(height)
        relief=128+127*unit(np.stack([-du,dv,np.ones_like(dv)],axis=-1))
        indexed(sheet(a,9),np.clip(np.rint(relief),0,255).astype('uint8'),x,y)
    response=np.stack([rough*0+255,rough,rough*0+metal],axis=-1)
    for key,data in [(10,response),(11,rgb)]:
        indexed(sheet(a,key),np.clip(np.rint(data),0,255).astype('uint8'),x,y)


def neutral(a,sheet,x,y,tone,ramp,offset):
    # Keep the material on one hue ramp through the softest transitions.
    # Nearest-colour lookup across unrelated cool metal and cotton cells
    # introduced blue-grey bands across the lumbar pad and headrest.
    pic=sheet(a,11)
    values=np.array(pic)
    pal=np.array(pic.getpalette()).reshape(-1,3)
    dest=[]
    free=list(np.setdiff1d(np.arange(256),np.unique(values)))
    for c in ramp:
        color=c+np.array(offset)
        match=np.flatnonzero(np.all(color==pal,axis=1))
        if len(match):
            dest.append(match[0])
        else:
            dest.append(free.pop())
            pal[dest[-1]]=color
    h,w=tone.shape
    i=np.rint((tone-ramp.start)/ramp.step).astype(int)
    values[y:y+h,x:x+w]=np.take(dest,i,mode='clip')
    pic.putpalette(pal.ravel().tolist())
    pic.paste(Image.frombytes('P',pic.size,values.tobytes()))


def hide(a,sheet):
    # The evaluated pad uses an X/Z plane on the face. Keep all contour
    # changes well inside the diagonal switch to the side projection.
    y,x=np.indices((512,640))
    u=(x-319.5)*330/607
    v=(255.5-y)*330/479-25
    contact=bell((u/57)**2+((v+8)/83)**2)
    fold=0.
    for sign in (-1,1):
        # Asymmetric short creases develop near each sewn return and
        # taper to nothing under the tension over the face of the pad.
        creases=([(-138,42,.3),(-129,26,.56),(-109,29,-.21),
                  (-76,16,.2),(-28,32,-.3),(39,22,.36),(52,14,.43)]
                 if sign<0 else
                 [(-133,28,-.41),(-112,32,.19),(-92,20,-.38),
                  (-51,32,.32),(9,19,.4),(33,29,.42)])
        for j,(level,length,slope) in enumerate(creases):
            d=79-.218*level-sign*u
            h=v-level-slope*d+.0042*d*d+3.5*np.sin(j*9+sign+u*.067)
            width=1.45+.65*np.cos(j)
            reach=bell((d-length*.27)/(length*.67))*smooth((d+11)/14)
            fold+=reach*(.52*bell((h-width*1.64)/(width*1.51))-bell(h/width))
    mottling=.4*field(u,v,25,108)+.22*field(u,v,9,402)
    # A broad, crushed grain over the contact zone and gentle polish from
    # use. No repeated square cell, no transferred source photograph.
    grain=field(u,v,3.2,738)*.024
    height=.72*fold+.065*mottling+grain*(1-.54*contact)
    tone=35.5+.76*mottling+3.8*contact+6.4*fold
    rough=143-24*contact+3.4*mottling-4*fold
    finish(a,sheet,0,1024,tone[:,:,None]+[0,3,6],rough,4,height)
    neutral(a,sheet,0,1024,tone,range(30,42),[0,3,6])


def castings(a,sheet):
    # The base finish formerly tiled the same 32 px draft over the whole
    # bucket and in each throat. Use broad, independent nonperiodic fields.
    for i,x in enumerate([1024,1536]):
        y,u=np.indices((1024,512))
        lay=field(u,y,107,447+i)+.45*field(u,y,34,904+i)
        value=(.47+i*.33)*lay
        colour=value[:,:,None]+([34,37,40] if i==0 else [96,102,107])
        finish(a,sheet,x,0,colour,156+2.4*lay,20,np.zeros_like(value))
        if not i:
            neutral(a,sheet,x,0,35+value,range(30,42),[0,3,6])
    # Machine each land from shoulder to shoulder. A darker, drier return
    # at the cut and interrupted rub across the rounded part of the lip.
    y,u=np.indices((20,240))
    for j,(col,r,m) in enumerate(METAL):
        # The clamp carries a dry dark seat, rubbed edges and small broken
        # patches of exposed metal. Use the same cuts on the paired parts.
        lay=field(u,y,14,245+j)
        contact=bell((y-4)/1.84)+.76*bell((y-16)/1.56)
        rub=smooth(.51+.45*field(u,y,8,184+j))
        if j==3:
            s=-6*contact+12*rub*contact+1.65*lay
            height=-.055*contact+.016*lay
            finish(a,sheet,392,10+20*j,col+s[:,:,None],r-13*contact*rub,
                   m+24*contact*rub,height)
            continue
        if j==6:
            # Turned sleeve. The seal wipes the end of the journal.
            cut=bell((y-6)/.85)+.43*bell((y-8)/.72)
            s=-28*contact-26*cut+13*bell((y-14)/2.2)+3.6*lay
            finish(a,sheet,392,10+20*j,col+s[:,:,None],r-.81*s,m,-.16*cut)
            continue
        s=-19*bell((y-3)/2.9)+11*bell((y-15)/1.7)+lay*3
        finish(a,sheet,392,10+20*j,col+s[:,:,None],r-.64*s,m,0*s)


def lumbar(a,sheet):
    # Short gathers on the return and broad depressions beneath the
    # descending webs. Keep the welt separate and fade before the cap seam.
    y,x=np.indices((97,296))
    cloud=field(x,y,24,538)+.41*field(x,y,9,954)
    wrinkles=0.
    for xx,yy,lift,slope,width,length in (
            (23,65,.74,-.52,2.2,21),(31,71,.51,-.21,2.7,14),
            (39,29,.55,.19,2.2,19),(263,38,.72,-.38,2.4,23),
            (275,51,.6,.23,1.9,16),(252,69,.44,.16,3.1,27)):
        t=x-xx
        d=y-yy-slope*t+.003*t*t+.84*np.sin(t/9)
        wrinkles+=lift*bell(t/length)*(.75*bell((d-1.7*width)/(1.5*width))-bell(d/width))
    bearing=bell((x-88-.32*(y-52))/17)+.78*bell((x-210+.25*(y-41))/18)
    bearing*=bell((y-52)/41)
    fall=smooth((np.minimum(x,295-x)-12)/16)*smooth((np.minimum(y,96-y)-7)/14)
    shade=130+1.6*cloud+fall*(9*wrinkles-7*bearing+1.6*np.cos(x*1.91))
    finish(a,sheet,365,176,shade[:,:,None]+[0,1,0],183-3*cloud-13*bearing,0,
           fall*(.61*wrinkles-.46*bearing)+.035*cloud)
    neutral(a,sheet,365,176,shade,range(121,140,3),[0,0,-3])


def webbing(a,sheet):
    # Unbleached sage tape. The load-bearing cords run along the strip.
    # A darker binding gathers the two edges under a visible lockstitch.
    y,x=np.indices((1024,384))
    border=np.minimum(x,383-x)
    warp=np.cos(np.pi*x/5)
    fill=np.sin(np.pi*(x+2*y)/6)
    channel=bell((border-47)/3.2)
    stitches=bell((border-47)/1.6)*smooth((.57+np.sin(.44*y))*4)
    # Preserve the box tack on each turn at the bar.
    old=np.asarray(sheet(a,11).crop((640,1024,1024,2048)).convert('RGB'))
    cross=(y>875)&(old[:,:,0]>166)&(border>53)
    stitch=stitches+cross
    rib=bell((border-30)/3.4)
    edge=smooth((41-border)/15)
    glaze=bell((x-159)/87)*(.38+.4*np.cos(y*np.pi/490))
    # A backed, subtly crowned centre and darker tensioned bindings.
    fullness=bell((x-172)/103)
    tone=121+8*warp+2*fill+8*glaze+9*fullness-22*edge-28*channel+57*stitch+17*rib
    height=.13*warp+.035*fill-.79*channel+.4*stitch+.93*rib+4*fullness
    rough=202-7*warp+11*edge-13*glaze-15*fullness
    finish(a,sheet,640,1024,tone[:,:,None]+[0,11,-2],rough,0,height)


def crown(a,sheet):
    # Rebuild the main contact cloth in the actual pan coordinates. Its
    # fine longitudinal ribs follow the grain visible in 32 and 35.
    y,x=np.indices((1024,1024))
    u=(x-511.5)*410/991
    v=110+(511.5-y)*410/991
    side=abs(u)
    dx,dy=side-160,abs(v-110)-135
    edge=np.hypot(np.maximum(dx,0),np.maximum(dy,0))+np.minimum(0,np.maximum(dx,dy))-21
    dx,dy=side-70,198-v
    notch=np.hypot(np.maximum(dx,0),np.maximum(dy,0))+np.minimum(0,np.maximum(dx,dy))-24
    distance=np.maximum(edge,-notch)
    seam=bell((distance+3.7)/.77)
    thread=bell((distance+5.8)/.64)*smooth((np.sin((x+y)*.73)+.62)*3)
    folds=0.
    for sign in [-1,1]:
        for j in range(6):
            reach=u*sign-153
            offset=v+12-48*j-7*np.sin(1.6*j+sign)
            curve=offset-reach*(j-2)*.27-2.1*np.sin(.084*u+j)
            folds+=bell(reach/31)*(bell((curve-3.6)/4.1)-1.21*bell(curve/2.5))
    w=side-88+.59*(v-183)+2*np.sin(v/15)
    folds+=(np.cos(w/2.45)*.58+np.sin(w/4.4)*.64)*bell((side-115)/42)*bell((v-175)/48)
    # The box-X and casts on the lap catch remain on their respective
    # meshes. Only die compression and dye wear belong on this cover.
    load=bell((u+3)/41)*bell((v-98)/28)+.51*bell((v-106)/22)*bell((side-97)/58)
    grain=np.cos(np.pi*x/3)+.25*np.cos(np.pi*(x-y)/4)
    mottling=field(u,v,49,347)+.43*field(u,v,17,129)
    base=148+4*np.rint((4*mottling-37*load+11*folds-12*bell(distance/9))/4)
    # Box latch and lap belts lie across the cloth. Match the 60 x 34 mm
    # latch back, flanking keepers and the contact above its release links.
    latch=bell(np.maximum(0,abs(u+3)-30)/6)*bell(np.maximum(0,abs(v-109)-16)/6)
    belts=bell(np.maximum(0,abs(v-105)-19)/7)*smooth((side-31)/13)*smooth((157-side)/48)
    tension=bell((side-56)/8)*bell((v-91)/25)
    tone=base+9*grain-24*seam+32*thread-24*latch-16*belts-10*tension
    height=.13*grain-1.3*seam+.73*thread+1.65*folds-.95*latch-.48*belts
    rough=213-11*load+4*grain
    finish(a,sheet,0,0,tone[:,:,None]+[0,-7,-29],rough,0,height)


def apply(a,sheet,repack):
    assembly(a,repack)
    crown(a,sheet)
    webbing(a,sheet)
    hide(a,sheet)
    castings(a,sheet)
    lumbar(a,sheet)
