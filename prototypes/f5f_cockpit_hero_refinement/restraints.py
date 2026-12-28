# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 restraint drape, headbox and crew service connections.

Retain the installed bars and motion axes in f2_harness and f2_services.
All fits in seat-relative eye millimetres, before conversion to glTF.
"""
import numpy as np
from PIL import Image
from generate import unit
from seatwork import X,Y,Z,UP,FWD
from tread import smooth,field,bell,indexed


def lips(a,sheet):
    # The roll is a separate extrusion on the casting. Give each one a
    # developed chart in the existing 752 x 816 tread tile. Keep the entire
    # embossed face through the 17 mm row and its original texel spacing.
    for k,(station,side) in enumerate((('Front','l'),('Front','r'),
                                       ('Rear','l'),('Rear','r'))):
        key='Brake_'+station+'_'+side,'E3_shell_Paint_PBR'
        v,n,t,f=a.unpack(key)
        lip=(t[:,0]<752)&(t[:,1]>980)&(t[:,1]<1063)&(abs(abs(v[:,0])-67.9)<.01)
        assert lip.sum()==10 and lip[f].all(1).sum()==8
        # Tuck the two rows of metal behind the roll into a quiet seam.
        behind=(t[:,0]<752)&(t[:,1]>980)&(t[:,1]<1072)&~lip
        assert behind.sum()==4
        t[behind,1]=np.interp(t[behind,1],[1019,1063],[975,979])
        left=376*(k%2)
        top=986+43*(k//2)
        t[lip]=[left+8,top+6]+(t[lip]-[9,987.99])*[360/734,31/72.62]
        if side=='r':
            # Left and right share a UV accessor in each baseline station.
            # Split UVs only. Leave vertex positions and index streams alone.
            attrs=a.parts[key]['attributes']
            original=a.doc['accessors'][attrs['TEXCOORD_0']]
            data=(t/2048).astype('<f4').tobytes()
            attrs['TEXCOORD_0']=len(a.doc['accessors'])
            a.doc['accessors'].append(dict(original,bufferView=len(a.doc['bufferViews'])))
            a.doc['bufferViews'].append(dict(buffer=0,byteOffset=len(a.blob),
                                              byteLength=len(data),target=34962))
            a.blob+=data
        else:
            a.put(key,v,n,t,f)
        iy,ix=np.indices((43,376))
        x=(ix-187.5)*135.8/360
        d=(iy-21)/2.3
        # Width and skew follow the side of the boot that polishes the
        # crown. Light satin persists over the full roll, even on a new lip.
        x0,width,skew,strength=[(12,33,.018,1.),(2,44,-.019,.87),
                                (-13,26,-.012,.65),(22,25,.026,.47)][k]
        pressure=bell((x-x0)/width)
        if k==2:
            pressure+=.53*bell((x-25)/13)
        lay=field(x*.37,d,1.29,318+k)
        stroke=field(x,d*.41,1.03,920+k)
        seat=smooth((68-abs(x))/10)
        rise=bell((d-.9)/4.4)
        polish=seat*bell((d-.8-x*skew+.23*lay)/(1.45+1.4*pressure))
        contact=polish*np.clip((.19+strength*pressure)*(.94+.11*stroke+.06*lay),0,1)
        seam=bell((d+6.6)/1.22)
        tone=84+seat*10+21*rise+77*contact-25*seam+3*lay
        color=np.minimum(170,tone)[:,:,None]+[0,5,8]
        orm=np.stack([209+46*seat-32*seam,159-65*contact+6*lay,
                      37+50*rise+94*contact],axis=-1)
        dv,du=np.gradient(.16*rise-.12*seam+.025*lay+.035*contact)
        normal=128+127*unit(np.stack([-du,dv,np.ones_like(du)],axis=-1))
        for layer,patch in zip([21,22,23],[normal,orm,color]):
            indexed(sheet(a,layer),np.clip(np.rint(patch),0,255).astype('uint8'),left,top)


def borders(a,sheet):
    # Keep every original glyph. Carry each outer rule around the actual
    # clipped corners of its plate. Cuts in texels taken from the eight
    # exported face vertices. The lower starboard cut is slightly longer.
    pic=sheet(a,11)
    for x0,y0,w,h,cut,stroke in [(16,1744,288,288,21,4),(1424,1552,400,240,25,3)]:
        image=np.asarray(pic.crop((x0,y0,x0+w,y0+h))).copy()
        y,x=np.indices(image.shape)
        u=np.minimum(x,w-1-x)
        v=np.minimum(y,h-1-y)
        edge=np.minimum(u,v)
        if w==400:
            cut=np.where((x>200)&(y>120),29,cut)
        diagonal=(u+v-cut)/np.sqrt(2)
        distance=np.minimum(edge,diagonal)
        area=(u+v<44)
        ink=image[7,65]
        paint=image[1,65]
        image[area]=paint
        inset=7 if w==288 else 6
        rule=(distance>=inset)&(distance<inset+stroke)
        image[area&rule]=ink
        pic.paste(Image.frombytes('P',(w,h),image.tobytes()),(x0,y0))


def cheek_paint(a,sheet):
    # Separate the developed headbox covers from the common grey casting.
    # The three seats follow the pressed face and both actual bend lines.
    from seatwork import finish
    row,col=np.indices((186,114))
    y=(col-56.5)/2.33-225.5
    z=(16.5-row)/1.23+87.5
    levels=[-42,-37,-22,8,43,84,87.5]
    aft=np.interp(z,levels,[-237,-241,-244,-242,-242,-245,-242])
    fore=np.interp(z,levels,[-211,-206,-206,-212,-213,-210,-213])
    edge=np.minimum.reduce([y-aft,fore-y,z+42,87.5-z])
    flange=bell((edge-1.05)/.91)
    lip=bell((edge-2.3)/.66)
    seat=0.
    for cy,cz,r in ((-236,76,3.2),(-218,76,3.2),(-227,38,4.1)):
        seat+=bell((np.hypot(y-cy,z-cz)-r)/.9)
    grain=field(y,z,9,419)
    tone=94+2.6*grain-26*flange+18*lip-32*seat
    finish(a,sheet,1026,2,tone[:,:,None]+[0,6,11],151-26*lip+4*grain,
           20+35*lip,.19*lip-.24*flange-.26*seat)


def apply(a,sheet,repack):
    cheek_paint(a,sheet)
    lips(a,sheet)
    borders(a,sheet)


def hang(xyz,n,t,f,rear):
    # Model two unsupported web spans on each side of each Koch release.
    # Keep 30 mm of tape at the roller and every sewn fold, eye and bar in
    # the original position. The loose runs on 32/35 have a slight turn
    # under load and a softer break where they land on the lumbar cushion.
    x,y,z=xyz.T
    use=(t[:,0]>640)&(t[:,0]<1024)&(t[:,1]>1024)&(abs(x)<140)&(z>-736)
    station=1 if rear else -1

    def deform(pts):
        x,y,z=pts.T
        side=np.sign(x)
        upper=smooth((-z-189)/86)*smooth((z+383-14*side)/72)
        lower=smooth((-z-533+14*side)/69)*smooth((z+738)/79)
        # Weight falls on one edge then the other as the lower web turns
        # from the lumbar roll toward the tang. No change at the latch.
        middle=side*(93-29*smooth((-z-605)/96))
        run=(-z-582)/81
        angle=lower*(.49*side*station*np.cos(2.6*run+.61*side)-.12)
        angle+=upper*(.22*station+.12*side)*np.cos((z+298)/44)
        dx=x-np.where(z<-490,middle,side*76)
        across=upper*(7*station+side*4.2)*np.cos((z+248)/58)
        across+=lower*(-9*side+6*station+4*np.sin(3*run+side))
        forward=upper*(7.5+3.1*side*station)
        forward+=lower*(2.9+9*bell((z+602+15*station*side)/25))
        # This dimension is fitted to each of the four parent drapes and
        # leaves approximately 1 to 2 mm over the visible padded surface.
        setback=np.where(side<0,.3 if rear else 15.2,16.2 if rear else 18.0)
        forward-=lower*setback*bell((z+641)/51)
        return np.c_[x+across+dx*(np.cos(angle)-1),y+forward+dx*np.sin(angle),z]

    pts=xyz[use]
    # Use the local deformation gradient for all four sides, including
    # the bias woven into the 2.4 mm selvedges before forming.
    deriv=np.stack([(deform(pts+.01*d)-deform(pts-.01*d))/.02 for d in (X,Y,Z)],axis=1)
    assert np.min(np.linalg.det(deriv))>.8
    normals=n[use][:,[0,2,1]]*[1,-1,1]
    normals=unit(np.linalg.solve(deriv,normals[:,:,None])[:,:,0])
    n[use]=normals[:,[0,2,1]]*[1,1,-1]
    xyz[use]=deform(pts)


def panels(job,xyz,t,f,front):
    # Select complete original dies by shape and location. Seat hardware
    # uses split normals at every return, so weld for selection only.
    _,idx=np.unique(xyz,axis=0,return_inverse=True)
    root=list(range(idx.max()+1))
    def parent(i):
        while root[i]!=i:
            root[i]=root[root[i]]
            i=root[i]
        return i
    for i,j,k in idx.ravel()[f]:
        root[parent(i)]=root[parent(j)]=parent(k)
    groups={}
    for i,h in enumerate(idx.ravel()[f[:,0]]):
        groups.setdefault(parent(h),[]).append(i)
    remove=np.zeros(len(f),bool)
    def replace(lo,hi,count):
        group,=[g for g in groups.values() if len(g)==count and
                np.max(abs(xyz[f[g]].min((0,1))-lo))<.03 and
                np.max(abs(xyz[f[g]].max((0,1))-hi))<.03]
        remove[group]=True

    def corners(w,h,r,steps):
        return [(sx*(w-r)+r*np.cos(a),sy*(h-r)+r*np.sin(a))
                for j,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
                for a in np.linspace(j,j+1,steps+1)*np.pi/2]

    # Form the die around the original placard and its countersunk screws.
    # Keep the mounting plane at -146 and the four 3.7 mm heads at -164.
    replace([-164,-249,-144],[-146,-191,-54],116)
    p=np.array([-164.,-220.,-99.])
    job.lug(p,-Y,Z,corners(28.4,44.4,13.6,5),17.1,5.4,3)
    job.lug(p+16.9*X,-Y,Z,corners(29,45,14,4),1.36,.65,2)
    # Lined clips and their two bolted 43 mm rail shoes. A mild rolled
    # shoulder gives the ferrule its own edge beyond the inset washer.
    for p,d,lo,hi,shoe0,shoe1 in [
            ([173,-104.38,-347.7],[0,-.173,-.985],
             [157.65,-119.9,-357.37],[188.35,-88.86,-338.03],
             [167.5,-168.54,-364.71],[188.5,-159.56,-321.66]),
            ([172.97,-102.32,-446.12],[-.005,.172,-.985],
             [157.61,-118.09,-455.8],[188.33,-86.55,-436.44],
             [167.5,-155.77,-471.07],[188.5,-146.8,-428.01])]:
        replace(lo,hi,76)
        replace(shoe0,shoe1,38)
        axis=unit(np.array(d))
        aft=-unit(Y-axis*axis[1])
        bolt=np.array(p)+23*aft
        foot=np.array([178,-119-.12*(bolt[2]+760),bolt[2]])+FWD*7
        job.lug(foot,-X,UP,corners(10.5,21.5,6,4),4,1,3)
        job.turn(np.array(p),axis,[(-7.4,12.3),(-6.5,15.35),(6.5,15.35),(7.4,12.3)],
                 [5,1,5],20,roll=(1,2))
    # The fairlead has a rolled bright throat and a dark grommet. The
    # opposing pipe enters a separate nut. Keep both line centres fixed.
    replace([38,-272.1,-53.41],[62,-267.6,-30.59],68)
    job.turn(np.array([50.,-268.6,-42]),-Y,
             [(-1,12),(1.4,12),(2.65,10),(3.5,6),(3.5,2.5)],
             [2,3,1,5],20,roll=(1,2))
    for x in (-20,22):
        job.turn(np.array([x,-269.1,-137.]),-Y,
                 [(-.25,9.5),(1.2,9.5),(1.64,7.34)],[2,1],12,roll=(1,))

    if front:
        # Only the front seat has this gas coupling. Preserve three ports
        # on 20 mm centres. An axial sleeve beds each line against its nut.
        replace([-211,-250,-224],[-176.5,-192,-196],42)
        replace([-210.84,-250,-231.39],[-176.84,-192,-223.39],20)
        replace([-206.07,-244.25,-192],[-199.77,-217.75,-167.93],140)
        p=np.array([-211.,-221.,-210.])
        job.lug(p,-Y,Z,corners(29,14,4.8,3),34.5,1.55,3)
        job.lug(p+.16*X-17.39*Z,-Y,Z,corners(29,4,2.8,2),34,.73,1)
        job.turn(np.array([-164.,-220.,-132.]),-X,
                 [(-.5,6.64),(1.55,6.64),(2.05,4.41)],[2,1],12,roll=(1,))
        for y in (-241,-221,-201):
            job.turn(np.array([-203.,y,-196.]),Z,
                     [(-.3,6.8),(1.32,6.8),(1.75,4.84)],[2,1],12,roll=(1,))
        # Continuous bent tube, tangential at both straight legs.
        angle=np.linspace(0,np.pi,12)
        arc=np.r_[0.,angle,np.pi]
        centre=np.c_[np.full(len(arc),-203.),-231-10*np.cos(arc),-181+10*np.sin(arc)]
        centre[[0,-1],2]=-192
        theta=np.linspace(0,2*np.pi,11)
        rings=[]
        for c,h in zip(centre,arc):
            r=np.outer(np.cos(theta),X)+np.outer(np.sin(theta),np.cos(h)*Y-np.sin(h)*Z)
            rings.append((c+3.25*r,r))
        for (p,n),(q,m) in zip(rings,rings[1:]):
            job.band(p,q,n,m,1)
    for sign in (-1,1):
        group,=[g for g in groups.values() if len(g)==71 and
                np.max(abs(xyz[f[g],0]*sign))<147 and
                np.min(xyz[f[g],0]*sign)>88 and np.min(xyz[f[g],2])>-43]
        ids=np.unique(f[group])
        y,z=xyz[ids,1:].T
        # Original shared y-z projection isolated from both turned edges.
        face=(abs(t[ids,0]-1792-(y+225.5)*5.75)<.01)&(abs(t[ids,1]-512+(z-22.75)*5.75)<.01)
        assert face.sum()==33 and not np.isin(f[~np.isin(np.arange(len(f)),group)],ids[face]).any()
        t[ids[face]]=np.c_[1083+2.33*(y+225.5),19+1.23*(87.5-z)][face]
    return remove
