# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 grips and console returns. Applied after opaque casting simplification.

Local glTF axes and millimetres. Section estimates from Fig. 1-31 and
owner views 05, 06, 17-20. Keep the cheek, the actual moving shoes and
the engraved faces in their original frames. The instructor centre is bare.
"""
import numpy as np
from generate import unit
from tread import indexed, bell, smooth, field
from thumbwheel import bands, circle, BUTTON

F = 'F2_Finishes'
Q = 'Quadrant_Color_PBR'
H = 'F2_hardware_Paint_PBR'
PILOT, INSTRUCTOR = 'Pilot_Panels', 'Instructor_Panels'
OXIDE = 'Black oxide steel'


def printing(a, sheet):
    # A single black track behind all four legends. The old MAX/MIL
    # rectangles were in the base colour. The adjoining strip on the
    # shell is (29,30,33). Keep every antialiased letter and relief cut.
    p = sheet(a,17)
    rect = (1700,1192,1888,2004)
    ink = np.array(p.crop(rect).convert('RGB'))
    paint = ink[:,:,0] <= 34
    ink[paint] = (28,30,33)
    indexed(p,ink,*rect[:2])

    # Match the unmarked instructor insert to the continuous lacquer,
    # including its gutters. Same orientation at a +496,-736 offset.
    # Reject any overlap with a letter on the source or destination.
    key = ('Rear_ThrottleLever_R',Q)
    uv = a.unpack(key)[2]
    low,high = uv[-4:].min(0),uv[-4:].max(0)
    assert np.allclose(low,[1820.8,58.4]) and np.allclose(high,[1955.2,168.96])
    box = (1316,786,1468,914)
    original = np.asarray(p.crop(box).convert('RGB'))
    y,x = np.indices(original.shape[:2])
    # FXD plus index dot. None of the adjacent letters enter the patch.
    empty = (x>9)&(x<140)&(y>18)&(y<120)
    assert not (original[~empty,0]>=155).any()
    # Reconstruct the native paint only. The adjacent samples are from
    # this same die, 16 texels/mm. The outer rows match across the join.
    base = np.array([90,96,99])
    grain = np.rint((4*field(x,y,48,562)+3*field(x,y,7,81))/5)*5
    weight = smooth(np.minimum.reduce([x,151-x,y,127-y])/10)
    colour = original + weight[:,:,None]*(base+grain[:,:,None]-original)
    assert colour.max()<155
    indexed(p,np.rint(colour).astype('uint8'),1812,50)
    for layer,rgb in ((15,(128,128,255)),(16,(255,79,38))):
        # Preserve the neutral insert's original flat normal and response.
        pic = sheet(a,layer)
        div = 2048//pic.width
        m = np.array(pic.crop(tuple(v//div for v in (1821,59,1955,169))).convert('RGB'))
        assert np.max(abs(m.astype(int)-rgb))<=1


def emboss(a,sheet):
    # Both lids use a single 2.875 texels/mm tool. Keep the actual lid,
    # label and latch. Form a land with short die radii at its shoulder
    # and foot, both ends running out before reaching the printed strip.
    rect = (372,4,682,356)
    y,x = np.indices((352,310))
    u,w = (x+372.5-527.25)/2.875,(y+4.5-180)/2.875
    across = np.maximum(np.maximum(abs(u+2.25)-29.57,15.45-abs(u+1.56)),0)
    radius = np.hypot(across,abs(w)-28.16)
    land = smooth((abs(u+1.56)-10.4)/4.6)
    face = smooth((5.45-radius)/2.99)*land
    root = bell((radius-5.57)/.58)*land
    crest = bell((radius-2.59)/.73)*land
    dy,dx = np.gradient(2.875*(1.68*face-.125*root))
    mask = (radius<7.4)&(abs(u+1.56)>10.1)
    relief = unit(np.dstack((-dx,dy,np.ones_like(dx))))
    # Stamping changes relief and polish, never the passive grey pigment.
    # A warmer neutral over this land reads as lit stencil ink at night.
    assert (np.array(sheet(a,5).crop(rect).convert('RGB'))[mask,0]==119).all()
    for i in (3,4):
        pic = sheet(a,i)
        img = np.array(pic.crop(rect).convert('RGB'))
        if i==3:
            img[mask] = np.rint(128+127*relief[mask])
        elif i==4:
            img[mask,0] = np.rint((255-67*root-14*face)[mask])
            img[mask,1] = np.rint((148-28*crest-12*face+13*root)[mask])
        indexed(pic,img,*rect[:2])


def samples(a,sheet):
    # A narrow existing gap beside the heel pans. Verify entire triangle
    # bounds before authoring. Widely spaced profile stations give each
    # rolled highlight its own gutter, including lower precision UVs.
    for key in a.parts:
        if isinstance(key,tuple) and key[1]==F:
            _,_,t,f = a.unpack(key)
            p = t[f]
            assert not (((p.max(1)>[1028,1040])&(p.min(1)<[1104,1872])).all(1)).any(),key
    stops = [
        # Pale cast boss, rolled ferrule, oxide return and bore.
        (1040,129,145,16),(1063,153,131,20),(1090,163,102,32),
        (1101,149,123,36),(1111,108,118,73),(1121,71,120,95),
        (1133,111,88,133),(1142,48,136,95),(1156,18,186,22),
        # Deep well and burnished recess. Turned phenolic button.
        (1182,13,170,10),(1198,24,128,16),(1207,45,93,35),
        (1215,28,99,12),(1230,17,155,7),(1247,27,93,9),
        (1256,48,84,14),(1263,31,92,9),(1274,24,108,9),
        # Nickel hooks with a dark floor and rubbed contact lips.
        (1287,27,155,36),(1304,75,126,130),(1316,107,112,171),
        (1329,143,82,193),(1341,85,110,170),(1351,39,137,84),
        # Panel edge, enamel and the rolled dull alloy layer beneath.
        (1370,20,165,7),(1382,28,145,7),(1392,43,119,18),
        (1404,30,146,10),(1412,21,167,6),(1426,65,159,28),
        (1438,95,136,40),(1448,110,114,63),(1458,79,144,47),
        (1467,37,156,24),(1476,25,151,9),(1484,33,120,21),
        # Thumbwheel highlighting. Matte paddle and polished tip.
        (1504,59,142,117),(1514,93,116,126),(1523,124,96,130),
        (1534,146,91,150),(1546,112,115,140),(1558,86,124,109),
        (1578,149,142,10),(1594,175,113,12),(1608,186,93,10),
        (1620,162,122,12),(1640,137,144,15),
        # ACQ cap die and dark case back.
        (1654,118,148,8),(1670,181,114,7),(1687,202,78,9),
        (1702,191,91,9),(1728,183,102,6),(1768,27,165,13)]
    y = np.arange(1040,1872)+.5
    levels = np.array(stops)
    c,r,m = [np.interp(y,levels[:,0],col) for col in levels.T[1:]]
    base = np.c_[c,c+np.minimum(c*.045,3),c+np.minimum(c*.085,6)]
    orm = np.c_[np.full(len(c),255),r,m]
    button = (y>=1650)&(y<1740)
    base[button,1:] = base[button,:1]*[.17,.14]
    for layer,data in ((28,orm),(29,base)):
        pic = sheet(a,layer)
        for j,rgb in enumerate(np.rint(data).astype(int)):
            pic.paste(tuple(rgb.tolist()),(1028,1040+j,1104,1041+j))
    sheet(a,30).paste((128,128,255),(1028,1040,1104,1872))


def join(*parts):
    v,n,t,f = zip(*parts)
    offsets = np.cumsum([0]+[len(p) for p in v])
    return np.vstack(v),np.vstack(n),np.vstack(t),np.vstack([q+offsets[i] for i,q in enumerate(f)])


def place(mesh,frame,origin):
    v,n,t,f = mesh
    return v@frame.T+origin,n@frame.T,t,f


class Batch:
    """One write per stream. Each patch belongs to its physical source run."""
    def __init__(self,a,key):
        self.a,self.key = a,key
        self.v,self.n,self.t,self.f = a.unpack(key)
        self.runs = a.parts[key]['extras']['source_runs']
        self.keep = np.ones(len(self.f),bool)
        self.patches = [[] for _ in self.runs]

    def replace(self,mask,mesh,run):
        assert mask.any() and self.keep[mask].all()
        self.keep[mask] = False
        self.add(run,mesh)

    def add(self,run,mesh):
        if isinstance(run,str):
            run = next(i for i,row in enumerate(self.runs) if row[0]==run)
        self.patches[run].append(mesh)

    def end(self):
        # All co-indexed uses of these controls share the same data.
        parts = []
        start = 0
        for row,add in zip(self.runs,self.patches,strict=True):
            end = start+row[1]
            keep = self.keep[start:end]
            if keep.any():
                ids,back = np.unique(self.f[start:end][keep],return_inverse=True)
                parts.append((self.v[ids],self.n[ids],self.t[ids],back.reshape(-1,3)))
            parts.extend(add)
            row[1] = int(keep.sum()+sum(len(m[3]) for m in add))
            start = end
        assert start==len(self.f)
        a = self.a
        pr = a.parts[self.key]
        for mesh in a.doc['meshes']:
            for other in mesh['primitives']:
                if other['indices']==pr['indices'] and other is not pr:
                    assert other['attributes']==pr['attributes']
                    assert [x[0] for x in other['extras']['source_runs']]==[x[0] for x in self.runs]
                    other['extras']['source_runs'] = [r.copy() for r in self.runs]
        a.put(self.key,*join(*parts))


def spindle(rows,close=()):
    # Axial turn around local +x. Split the planar ends and develop the
    # meridian by angle using a distinct profile station per turned land.
    v,n,t,f = bands([(circle(count,x,r,roll),y-762) for count,x,r,roll,y in rows])
    t[:,0] = 1036+60*(t[:,0]-768)/228
    pieces = [(v,n,t,f)]
    for sign in close:
        count,x,r,_,y = rows[0 if sign<0 else -1]
        ring = v[:count] if sign<0 else v[-count-1:-1]
        uv = [1066,y]+ring[:,1:]*[28/r,3/r]
        faces = np.array([(0,i,i+1) for i in range(1,count-1)])
        pieces.append((ring,np.tile([sign,0.,0.],(count,1)),uv,faces[:,::sign]))
    return join(*pieces)


def cap(a,turned=36):
    # Run each cutter out into a smooth, circular shoulder. The old cap
    # ended in two flat chords at +/-5.76 mm. Axis and full stroke unchanged.
    z = np.arange(-18,19)*.32
    y = np.sqrt(5.94**2-z*z)
    phi = z*2*np.pi/1.28
    x = 4.89+.19*np.cos(phi)
    front = np.vstack((np.c_[x,-y,z],np.c_[x[::-1],y[::-1],z[::-1]]))
    d = np.c_[np.ones(len(x)),0*x,.79*np.sin(phi)]
    normals = unit(np.vstack((d,d[::-1]))+[0,.035,.035]*front*[0,1,1])
    # Meridian at the centre of a flute. The turned rim completely
    # surrounds the milled face. Use the original 5.75 texel/mm die.
    count = len(z)
    faces = []
    for i in range(count-1):
        j = len(front)-1-i
        faces.extend(((i,j,i+1),(j,j-1,i+1)))
    side = bands([(circle(16,-.25,6.38,0),78),(circle(turned,3.95,6.38,6),94),
                  (circle(turned,4.52,6.22,56),99),((front,normals),104)])
    back = side[0][:16]
    backface = np.array([(0,i+1,i) for i in range(1,15)])
    skirt = join(side,(back,np.tile([-1.,0,0],(16,1)),[714,874]+4*back[:,1:],backface))
    b = Batch(a,(BUTTON,F))
    b.replace(b.keep.copy(),skirt,0)
    b.add(1,(front,normals,[714,874]+5.75*front[:,[2,1]]*[1,-1],np.asarray(faces)))
    b.end()


def shoulder(b,prefix):
    # The old boss was missing triangles around its buried heel. Re-turn
    # the whole casting and close the bore at the original -2.36 stop.
    node = next(q for q in b.a.doc['nodes'] if q['name']==prefix+BUTTON)
    _,s,_,c = node['rotation']
    R = np.array([[1-2*s*s,0,2*s*c],[0,1,0],[-2*s*c,0,1-2*s*s]])
    origin = np.array(node['translation'])*1000
    v = (b.v-origin)@R
    rad = np.linalg.norm(v[:,1:],axis=1)
    mask = (v[:,0]>-21.01)&(v[:,0]<2.23)&(rad<10.01)&(rad>6.70)
    mask &= np.isclose(v[:,:1],[-21,-14,-2.36,-1.2,0,.56,1.91,2.22],atol=.001).any(1)
    cuts = mask[b.f].all(1)
    assert 405<=cuts.sum()<=480 and cuts.sum()==mask[b.f].any(1).sum()
    turn = [(12,-21,9.62,0,1050),(20,-14,10,1,1063),(24,-6.4,9.79,3,1070),
            (28,-1.2,9.48,11,1084),(28,-.13,8.99,24,1090),
            (28,.62,8.72,20,1101),(28,1.92,8.13,45,1111),
            (28,2.22,7.50,83,1121),(22,2.22,6.96,105,1133),
            (22,1.94,6.72,162,1142),(22,-2.36,6.72,180,1156)]
    # The 12.76 diameter piston cannot touch a chord of the bore, even
    # at maximum travel or at a crest. Check the actual metadata too.
    assert 6.72*np.cos(np.pi/22)-6.38>.26
    assert -.25+node['extras']['ocs_travel_mm']-turn[-1][1]>.30
    mesh = place(spindle(turn,(-1,1)),R,origin)
    # A single watertight turn. Keep the exterior and bore attributable
    # to the same two runs as the source, without an internal annulus.
    v,n,t,f = mesh
    edge = sum(r[0]+u[0] for r,u in zip(turn[:5],turn[1:6]))
    b.replace(cuts,patch(mesh,f[:edge]),0)
    b.add(OXIDE,patch(mesh,f[edge:]))


def patch(mesh,faces):
    v,n,t,_ = mesh
    ids,back = np.unique(faces,return_inverse=True)
    return v[ids],n[ids],t[ids],back.reshape(-1,3)


def mic(b):
    xyz = b.v-[22,72,-12.5]
    rad = np.linalg.norm(xyz[:,1:],axis=1)
    cap = (abs(xyz[:,0]-1.25)<1.251)&(abs(rad-5.)<.741)&(abs(b.t[:,0]-1112)<4)
    cuts = cap[b.f].all(1)
    assert cuts.sum()==72
    # Base, stepped collar and rolled aperture. Do not grow the collar
    # over the MIC leader. The moving nose retains the original cap length.
    # The last lit texel of the leader is 5.647 mm from this axis.
    # Preserve the full glyph and a narrow paint margin at the foot.
    turn = [(20,0,5.47,2,1188),(20,1.77,5.385,12,1198),(20,2.45,5.13,59,1207),
            (20,2.5,4.49,99,1215),(20,2.26,4.28,165,1221),(20,0,4.28,180,1230)]
    assert min(row[2]*np.cos(np.pi/row[0]) for row in turn)-4>.22
    b.replace(cuts,place(spindle(turn),np.eye(3),[22,72,-12.5]),OXIDE)


def microphone(a):
    b = Batch(a,('microphone_button',F))
    turn = [(16,1.93,4,0,1230),(20,5.45,4,9,1247),
            (20,5.97,3.69,54,1256),(16,6.21,3.19,87,1263)]
    b.replace(b.keep.copy(),spindle(turn,(-1,1)),0)
    b.end()


def track():
    c,s = np.cos(np.deg2rad(16)),np.sin(np.deg2rad(16))
    return np.array([[1,0,0],[0,c,s],[0,-s,c]])


def formed_pad(a,slide):
    # Keep the full cutter section over both shoulders. A collapsed
    # last pitch made a spear at every rib and a sharp V in the polish.
    # Index the curved profile by arc, the rail switch by its flat die.
    key = 'flap_thumb_switch' if slide else 'speed_brake_switch'
    b = Batch(a,(key,F))
    count = 9 if slide else 7
    stations = [(-4.11,.45),(-3.39,.56),(3.10,.91),(3.98,.79)] if slide else [
                (-4.88,1),(-4.15,1),(4.15,1),(4.88,1)]
    step = np.arange(4*count+1)
    h = step/4-count/2
    ridge = np.array([0.,.68,1.,.68])[step%4]
    slope = np.array([0.,1.,0.,-1.])[step%4]
    points,normals,texels,body,lands,caps = [],[],[],[],[],[]
    for i,(y,depth) in enumerate(stations):
        end = i in (0,3)
        sign = -1 if i<2 else 1
        # Maintain the groove spacing all the way around the return.
        # At the crest the thumb picks up a wider, polished contact.
        if slide:
            root = [(2.94,-7.94),(4.30,-8.06)]
            z = h*1.69
            x = 3+depth*(5.95-.036*z*z+.99*ridge)
            dx = np.ones_like(z)
            dz = depth*(.072*z-1.59*slope)
            level = 1299+ridge*(24 if end else 30)
            u = (1036,1043,1088,1096)[i]
            uv = (1287,1294,*level,1294,1287)
        else:
            root = [(17.05,-10.4),(19.85,-11.52)]
            angle = h*.136
            c,s = np.cos(angle),np.sin(angle)
            r = 24.14+1.49*ridge
            if end:
                r -= .65
            x,z = r*c,r*s
            dx,dz = c+1.31*s*slope,s-1.31*c*slope
            level = 392+ridge*(72 if end else 113)
            u = (1636,1640,1656,1660)[i]
            uv = (354,374,*level,374,354)
        if end:
            root = [(3.10,-7.37),(4.36,-7.90)] if slide else [(17.28,-10.1),(19.94,-11.19)]
        profile = root+list(zip(x,z))+[(x,-z) for x,z in root[::-1]]
        size = len(profile)
        first = len(points)
        points.extend((x,y,z) for x,z in profile)
        # Die tangents determine the shading independently of each
        # diagonal. Split the hidden rear face from the contact edge.
        tangents = np.array([(-.83,-.55),(.18,-.98),*zip(dx,dz),(.18,.98),(-.83,.55)])
        tangents[2] += [0,-.7]
        tangents[-3] += [0,.7]
        nx,nz = unit(tangents).T
        if end:
            normals.extend(np.c_[nx*.22,np.full(size,sign),nz*.22])
        else:
            normals.extend(np.c_[nx,np.full(size,-.12 if slide else 0.),nz])
        texels.extend((u,t) for t in uv)
        if i:
            for j in range(size-1):
                w = first+j
                u = w-size
                faces = lands if i==2 and 2<=j<size-3 and (j-2)%4 in (1,2) else body
                faces.extend(((u,w,u+1),(u+1,w,w+1)))
        if end:
            # Each scallop is triangulated at its own root. The remaining
            # convex land lies fully inside the section and is planar.
            triangles = []
            for j in range(first+2,first+2+4*count,4):
                triangles.extend(((j,j+1,j+2),(j,j+2,j+4),(j+2,j+3,j+4)))
            arch = [first+1,*range(first+2,first+3+4*count,4),first+size-2,first+size-1]
            triangles.extend((first,j,k) for j,k in zip(arch,arch[1:]))
            caps.extend(t if i==0 else t[::-1] for t in triangles)
    v,n,t = np.asarray(points),unit(np.asarray(normals)),np.array(texels)
    # Paint both complete end lands in physical coordinates. The back
    # wall uses the same oxide as the underside of the original shoe.
    corners = np.array([[i*size,i*size+size-1] for i in range(4)]).ravel()
    back = np.array([(j,j+1,j+2) if j%2==0 else (j,j+2,j+1) for j in range(6)])
    wall = (v[corners],np.tile([-1.,0.,0.],(8,1)),[1648,369]+v[corners,1:]*[2,.9],back)
    surface = v,n,t,None
    p,d,_,closing = patch(surface,np.array(caps))
    uv = [1066,1271.25]+p[:,[2,0]]*[4/1.69,6.1] if slide else [1648,245]+p[:,[2,0]]*[1.21,8]
    cap = p,np.sign(d[:,1,None])*[0.,1.,0.],uv,closing
    v,n,t,f = join(patch(surface,np.array(body)),wall,cap,patch(surface,np.array(lands)))
    if slide:
        v,n = v@track().T,n@track().T
    mesh = v,n,t,f
    # The first 28 faces are the actual captured shoe and remain exact.
    mask = np.arange(len(b.f)) >= (28 if slide else 0)
    b.replace(mask,patch(mesh,f[:-len(lands)]),0)
    b.add(1,patch(mesh,f[-len(lands):]))
    b.end()


def pads(a,slide,rounded=False):
    if rounded:
        return formed_pad(a,slide)
    # The full cuts run up the centre of the bow. Roll the ends out onto
    # a second, shallower shoulder. Index the coarse shoulders by the
    # matching valley of each tooth, avoiding a fan over the corrugations.
    from rockerwork import surface
    key = 'flap_thumb_switch' if slide else 'speed_brake_switch'
    b = Batch(a,(key,F))
    k = 9 if slide else 7
    rows = [(-4.11,.78,.42),(-3.91,.91,.48),(-3.29,1,.56),
            (2.95,1,.91),(3.73,.89,.92),(3.98,.75,.90)] if slide else [
            (-4.88,.88,1),(-4.66,.955,1),(-4.19,1,1),
            (4.19,1,1),(4.66,.955,1),(4.88,.88,1)]
    faces,tops,points,levels = [],[],[],[]
    for i,(y,width,depth) in enumerate(rows):
        middle = i in (2,3)
        m = 3 if middle else 1
        h = np.arange(k*m+1)/m-k/2
        tooth = np.arange(len(h))%m > 0
        if slide:
            root = [(2.94,-7.94),(4.30,-8.06)]
            z = h*1.69
            x = 9.92-.036*z*z+(-1.04+1.15*tooth if middle else -.52)
            centre = 3
            shine = 2
        else:
            root = [(17.05,-10.4),(19.85,-11.52)]
            angle = h*.136
            r = 23.99+1.78*tooth if middle else 24.18
            x,z = r*np.cos(angle),r*np.sin(angle)
            centre = 22
            shine = 0
        path = root+list(zip(x,z))+[(x,-z) for x,z in root[::-1]]
        start = len(points)
        points.extend((centre+(x-centre)*depth*width,y,z*width) for x,z in path)
        light = (3+8*tooth if middle else np.full(len(h),5))+shine
        levels.extend((1,3,*light,3,1))
        n = len(path)
        if i:
            for j in range(k+5):
                def indices(first,pitch):
                    def ix(p):
                        return first+p+(pitch-1)*np.clip(p-2,0,k)
                    return ix(j),ix(j+1) if j<k+4 else first
                u,v = indices(last,prev)
                w,z = indices(start,m)
                if v-u==3 and m==1:
                    faces.extend(((u,w,u+1),(u+1,w,u+2),(u+2,w,z),(u+2,z,v)))
                elif z-w==3 and prev==1:
                    faces.extend(((u,w,w+1),(u,w+1,v),(v,w+1,w+2),(v,w+2,z)))
                elif v-u==3 and z-w==3 and 2<=j<k+2:
                    # Each rib has a small polished land over its crown.
                    faces.extend(((u,w,u+1),(u+1,w,w+1),(u+2,w+2,v),(v,w+2,z)))
                    land = tops if i==3 else faces
                    land.extend(((u+1,w+1,u+2),(u+2,w+1,w+2)))
                else:
                    faces.extend(((u,w,v),(v,w,z)))
        if i in (0,5):
            for j in range(1,n-1):
                tri = (start,start+j,start+j+1)
                faces.append(tri if i==0 else tri[::-1])
        last,prev = start,m
    points = np.array(points)
    v,n,t,f = surface(points,faces+tops,levels)
    assert len(f)==len(points)*2-4
    if slide:
        v,n = v@track().T,n@track().T
    mesh = v,n,t,f
    # Keep the 28 captured-shoe faces of the slider, including its 0.08
    # mm slot-bed clearance and all four points of the sliding fit.
    mask = np.arange(len(b.f)) >= (28 if slide else 0)
    b.replace(mask,patch(mesh,f[:len(faces)]),0)
    b.add(1,patch(mesh,f[len(faces):]))
    b.end()


def guides(b,rounded=False):
    # Return both polished lips over the end stops. Keep the two internal
    # hooks at 1.91 and 2.8 and the outer faces inside the old envelope.
    R = track()
    origin = [22,65,5]
    local = (b.v-origin)@R
    x,y,z = local.T
    mask = (abs(b.t[:,0]-143)<2)&(abs(y)<4.32)&(abs(z)<13.68)&(x>.17)&(x<2.65)
    cut = mask[b.f].all(1)
    if rounded:
        # The second forming operation acts only on the existing rails.
        rail = (b.t[:,1]>1279)&(b.t[:,1]<1358)&(b.t[:,0]>1034)&(b.t[:,0]<1098)
        cut = rail[b.f].all(1)
        assert cut.sum()==120
    else:
        assert 30<=cut.sum()<=56
    # Closed cross section. The L is triangulated along its reflex turn.
    shape = np.array([(.18,3.54),(1.91,3.54),(1.91,2.8),(2.37,2.8),
                      (2.64,3.15),(2.64,4.06),(2.39,4.31),(.18,4.31)])
    cap = [(0,1,7),(1,6,7),(1,5,6),(1,4,5),(1,3,4),(1,2,3)]
    pieces = []
    for side in (-1,1):
        stations = [(-13.675,.87),(-12.7,1),(12.7,1),(13.675,.87)]
        if rounded:
            stations = [(-13.675,.57),(-13.26,.90),(-12.7,1),
                        (12.7,1),(13.26,.90),(13.675,.57)]
        seq = np.arange(9)%8
        p,d,uv,faces = [],[],[],[]
        for j,(z,r) in enumerate(stations):
            # The stock beyond 12.7 mm is outside the shoe travel.
            sx,sy = shape[seq].T
            bend = np.clip((sx-1.91)/.73,0,1)
            width = np.sign(z)*(abs(z)-(.40 if r<1 else 0)*bend)
            if rounded:
                width = np.sign(z)*(abs(z)-.56*(1-r)*bend)
                sy = 3.6+(sy-3.6)*(1-.4*(1-r))
            p.extend(np.c_[sx-(1-r)*bend,sy*side,width])
            nx,ny = np.array([(-.7,-.7),(-.7,-.7),(-.72,-.69),(.42,-.91),
                              (.98,-.24),(.97,.24),(.38,.92),(-.7,.7)])[seq].T
            d.extend(np.c_[nx,ny*side,np.sign(z)*bend*(1-r)*8])
            u = 1066+width*2
            if rounded:
                u[:] = (1035,1037,1039,1093,1095,1097)[j]
                finish = (1287,1298,1304,1321,1332,1336,1344,1351,1357)
            else:
                finish = (1287,1298,1304,1316,1329,1341,1347,1351,1357)
            uv.extend(np.c_[u,np.array(finish)])
            if j:
                for i in range(9*(j-1),9*j-1):
                    faces.extend(((i,i+1,i+9),(i+9,i+1,i+10)))
        end = np.array(cap)
        last = 9*(len(stations)-1)
        f = np.vstack([faces,end[:,::-1],last+end])[:,::side]
        v,n,t = np.asarray(p),unit(np.asarray(d)),np.asarray(uv)
        # Split the closing faces to avoid dragging the rail normals
        # and the glint down into the dark stop.
        vtx = np.r_[0:8,last:last+8]
        normals = np.repeat([[0,0,-1],[0,0,1]],8,axis=0)
        planar = [1050,1301]+v[vtx,:2]*[9,4.6]
        f[-12:] = np.vstack([len(v)+end[:,::-1],len(v)+8+end])[:,::side]
        pieces.append((np.vstack((v,v[vtx])),np.vstack((n,normals)),np.vstack((t,planar)),f))
    assert 12.7>7.90+4.2/R[1,1]
    b.replace(cut,place(join(*pieces),R,origin),'CADMIUM_CHROMATE_STEEL')


def palm(b):
    # Ease the fold where the last narrow section doubles back by
    # 0.10 mm, keeping both end caps and the wide cheek unchanged.
    ids = np.where((abs(b.v[:,0]+17.85)<.001)&(abs(b.t[:,0]-880.008)<.01))[0]
    assert len(ids)==1
    b.v[ids,2] += .22


def boxes(rear):
    if not rear:
        yield (407.5,-487,-360.2),16,37.9,73
        yield (-432.5,-451.8,-477),-12,23.8,93
    yield (-432.5,-451.8,-426 if rear else -356),-12,23.8,90


def plate_frame(angle):
    c,s=np.cos(np.deg2rad(angle)),np.sin(np.deg2rad(angle))
    return np.array([[c,0,-s],[s,0,c],[0,-1,0]])


def edge(w,h,sections,base):
    # Perimeter with correctly oriented corner tangents. The upper light
    # plate alone ends on the exact four existing engraved corners.
    v,n,t,f = [],[],[],[]
    start = 0
    for index,(z,bevel,r,angle,colour) in enumerate(sections):
        b = np.deg2rad(angle)
        count = 8 if r else 4
        for i in range(count+1):
            j = i%count
            corner = j*4//count
            u = (2*corner+1)*np.pi/4
            turn = u+((j%2)-.5)*np.pi/2 if r else u
            x,y = np.cos(turn),np.sin(turn)
            v.append((np.sign(np.cos(u))*(w-bevel-r)+r*x,
                      np.sign(np.sin(u))*(h-bevel-r)+r*y,z))
            n.append((np.cos(b)*x,np.cos(b)*y,np.sin(b)))
            t.append((1036+56*i/count,colour))
        if index:
            for i in range(count):
                a,p = prev+i*(8//count),start+i
                if r:
                    f.extend(((a,a+1,p),(a+1,p+1,p)))
                else:
                    f.extend(((a,a+1,p),(a+1,a+2,p+1),(a+1,p+1,p)))
        elif base:
            # Normal of the closing face points away from the backing.
            f.extend((0,k+1,k) for k in range(1,count-1))
        prev = start
        start += count+1
    p,d,uv,faces = map(np.asarray,(v,n,t,f))
    if not base:
        return p,d,uv,faces
    # Planar back with a single affine chart, independent from the lip.
    p = np.vstack((p,p[:8]))
    d = np.vstack((d,np.tile([0.,0.,-1.],(8,1))))
    uv = np.vstack((uv,[1066,1833]+p[:8,:2]*[27/w,30/h]))
    faces[:6] += start
    return p,d,uv,faces


def panels(b,rear):
    # Individual light plate, thin alloy return and case. Existing side
    # shoe, zinc head and gauge-test tab register to these three lands.
    for origin,angle,w,h in boxes(rear):
        R = plate_frame(angle)
        q = (b.v-origin)@R
        x,y,z = q.T
        for u,material,sections in (
            (758,'FS_37038_INSIGNIA_FLAT_BLACK',
             [(-5.5,.83,1.84,-14,1370),(-1.15,.8,1.82,9,1382),
              (-.38,1.14,1.31,48,1392),(0,1.95,0,90,1404)]),
            (1046,'FS_36231_DARK_GULL_GRAY',
             [(-7.1,.59,2.36,-90,1426),(-6.86,0,1.61,-18,1438),
              (-5.88,0,1.61,18,1448),(-5.5,.83,1.84,80,1458)]),
            (1110,OXIDE,
             [(-17.74,1.79,1.92,-74,1467),(-17.31,.92,2.23,-34,1476),
              (-16.54,.59,2.36,-8,1484),(-7.10,.59,2.36,0,1476)])):
            half = np.array([w,h])/2
            pick = (abs(b.t[:,0]-u-1.5)<1.6)&(abs(x)<=half[0]+.01)&(abs(y)<=half[1]+.01)
            pick &= np.isclose(z[:,None],[-17.74,-16.54,-6.46,-7.1,-5.5,-1.15,0],atol=.0002).any(1)
            pick &= (abs(x)>half[0]-2.)&(abs(y)>half[1]-2.)
            cut = pick[b.f].all(1)
            assert cut.sum() in ((16,) if u==758 else (12,) if u==1046 else range(20,29))
            part = edge(*half,sections,u==1110)
            if u==758:
                # Copy the actual float32 perimeter. The installed legend
                # mesh itself, including its UVs and draw order, is frozen.
                k = (abs(z)<.001)&pick
                corners = np.unique(b.v[k],axis=0)
                assert corners.shape==(4,3)
            part = place(part,R,origin)
            if u==758:
                rim = part[0][-5:]
                delta = np.linalg.norm(rim[:,None]-corners,axis=2)
                assert delta.min(1).max()<.001
                rim[:] = corners[np.argmin(delta,axis=1)]
            b.replace(cut,part,material)


def acquisition(a):
    # Red momentary control. Keep original travel, 3.92 radius and
    # groove depth. The short land clears the clinched ACQ socket.
    b = Batch(a,('radar_acq_btn',F))
    rows = [(14,.62,3.92,0,1654),(20,4.01,3.92,8,1670),
            (20,4.53,3.59,53,1687),(16,4.84,2.33,88,1702)]
    b.replace(b.keep.copy(),spindle(rows,(1,)),0)
    b.end()

    # Retain the original through pin and 2.29 radius bore. The old
    # reducer kept the outer crests but deleted every alternating valley.
    b = Batch(a,('radar_elev_wheel',F))
    n = 32
    rings = [(12,-3.6,2.29,-138,1504),(18,-3.6,8.94,-63,1514),
             (n,-3,9.65,-14,1523),(n,3,9.65,14,1534),
             (18,3.6,8.94,63,1546),(12,3.6,2.29,138,1558)]
    v,d,t,f = spindle(rings)
    for x in (-3,3):
        ids = np.flatnonzero(np.isclose(v[:,0],x))
        assert len(ids)==n+1
        valleys = ids[1::2]
        v[valleys,1:] *= 9.33/9.65
        t[valleys,1] -= 2
    start = len(v)-13
    side = []
    for i in range(12):
        side.extend(((i+start,i+1+start,i),(i,i+1+start,i+1)))
    assert 2.29*np.cos(np.pi/12)>1.91+.28
    b.replace(b.keep.copy(),(v,d,t,np.vstack((f,side))),0)
    b.end()


def hand_controller(b):
    # The elevation well has two 0.1 mm undercut ends with an abrupt
    # transition from a wall to a flat return. Split the return, sharing
    # positions with both lands so the bore cannot change size.
    ids = np.flatnonzero(((b.t[b.f,0]<170)&(b.t[b.f,1]>650)&(b.t[b.f,1]<817)).all(1))
    assert len(ids)>=522
    q = b.v[b.f[ids]]
    geometric = unit(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]))
    tips = (np.abs(abs(q[:,:,0]+395)-4.5)<.12).all(1)&(abs(geometric[:,0])>.95)
    tips &= ((geometric[:,None]*b.n[b.f[ids]]).sum(2)<0).any(1)
    assert tips.sum()==2
    take = b.f[ids[tips]]
    offset = len(b.v)
    b.v = np.vstack((b.v,b.v[take].reshape(-1,3)))
    b.t = np.vstack((b.t,b.t[take].reshape(-1,2)))
    b.n = np.vstack((b.n,np.repeat(geometric[tips],3,axis=0)))
    b.f[ids[tips]] = np.arange(offset,offset+6).reshape(-1,3)
    # Give the broad cheek a direct projection to the existing enamel.
    # Keep the independent ACQ ink in its original, unmirrored patch.
    cheek = (abs(b.v[:,0]+357.8)<.001)&(b.n[:,0]>.99)&(b.t[:,0]<170)
    assert cheek.sum()>=10
    uv = [85,734]+(b.v[cheek,1:]+[480,194])[:,::-1]*[1.61,-1.78]
    assert (uv>[15,659]).all() and (uv<[160,813]).all()
    b.t[cheek] = uv


def selectors(a):
    # The four radar selectors share a stream. The countersink normals
    # once interpolated across the entire flat cheek, making a dark X.
    # Keep the cheek on the die plane and the steep cut on its own split.
    key = ('radar_range_knob',F)
    v,n,t,f = a.unpack(key)
    die = (t[:,0]>1010)&(t[:,0]<1100)&(t[:,1]>210)&(t[:,1]<300)
    angle = np.deg2rad(20)
    u = np.array([np.cos(angle),0,np.sin(angle)])
    w = np.array([np.sin(angle),0,-np.cos(angle)])
    r = np.linalg.norm(t-[1055,255],axis=1)/4
    for side in (-1,1):
        mask = die&(v@u*side>3)
        face = (mask&(r>1.9))[f].all(1)
        assert face.sum()==12
        ids,remap = np.unique(f[face],return_inverse=True)
        axis = unit(u*side+.061*np.array([0,1,0])+.052*w)
        f[face] = len(v)+remap.reshape(-1,3)
        v,t,n = (np.vstack((v,v[ids])),np.vstack((t,t[ids])),
                 np.vstack((n,np.tile(axis,(len(ids),1)))))
        die = np.r_[die,np.zeros(len(ids),bool)]
        r = np.r_[r,r[ids]]
    ids,back = np.unique(f,return_inverse=True)
    a.put(key,v[ids],n[ids],t[ids],back.reshape(-1,3))


def toggles(a,sheet):
    # Every unsleeved MS24523 shares the same bat. Use the real taper
    # and the 3.05 mm spherical end, keeping the collar seat, pivot and
    # full length. The boosted pair has a separate position stream.
    key = ('pitch_damper_sw',F)
    v,n,t,f = a.unpack(key)
    radius = np.linalg.norm(v[:,[0,2]],axis=1)
    y = v[:,1]
    slope = np.where(y<14.5,-.079,(y-14.45)/np.maximum(radius,.001))
    n = unit(np.c_[v[:,0],slope*radius,v[:,2]]+np.outer(radius<.01,[0,1.,0]))
    a.put(key,v,n,t,f)
    # Draw the polished region continuously around the spherical end.
    row = np.arange(89)
    h = (row-17)/3.24
    curve = smooth((h-3)/11)
    satin = bell((h-14.4)/2.3)
    for layer,channels in ((29,(96+59*curve+18*satin)+np.array([1,3,6])[:,None]),
                           (28,np.array([195+60*curve,116-34*curve-17*satin,187+41*curve]))):
        pic = sheet(a,layer)
        for j,rgb in enumerate(np.rint(channels.T).astype(int)):
            pic.paste(tuple(rgb.tolist()),(146,76+j,226,77+j))


def mounts(b,rear):
    # Retain the original six wrench flats, bolt diameter, aperture and
    # urethane gasket (COMM ANT). Split the flat upper land from the
    # threaded barrel. Use the installed thread chart end to end.
    fittings = []
    for origin,angle,w,h in boxes(rear):
        offset = {-360.2:-2.6,-477:1}.get(origin[2],2.5)
        fittings.append((np.array(origin)-[0,0,offset],plate_frame(angle),1438.5))
    if not rear:
        sw = next(n for n in b.a.doc['nodes'] if n['name']=='comm_antenna_sw')
        s,_,_,c = sw['rotation']
        R = np.array([[1,0,0],[0,2*s*c,1-2*s*s],[0,2*s*s-1,2*s*c]])
        fittings.append((1000*np.array(sw['translation'])-4.2*R[:,2],R,1518.5))
    for origin,R,top in fittings:
        local = (b.v-origin)@R
        r = np.linalg.norm(local[:,:2],axis=1)
        fit = (r<8.251)&(local[:,2]>1.99)&(local[:,2]<4.21)
        fit &= (abs(b.t[:,1]-top+39)<26)&(abs(b.t[:,0]-1547.5)<166)
        cut = fit[b.f].all(1)
        assert cut.sum()==62
        rings = [(6,2,8.25,83,top-16.242),(12,2,5.955,86,top-17.901),
                 (16,3.98,5.955,11,top-34.9),(16,4.2,5.65,66,top-37.025),
                 (12,3.92,2.68,102,top-62)]
        v,d,t,f = spindle(rings)
        t[:,0] = 1382.5+330*(t[:,0]-1036)/60
        # Split the normal at the foot of the threaded wall.
        wall = np.arange(7,20)
        d[wall] = unit(v[wall]*[0,1,1]+[-.34,0,0])
        u = wall
        f[:18] = np.where(f[:18]>=7,f[:18]+len(v)-7,f[:18])
        mesh = (np.vstack((v,v[u])),np.vstack((d,np.tile([1.,0,0],(len(u),1)))),
                np.vstack((t,t[u])),f)
        mesh = place(mesh,R[:,[2,0,1]],origin)
        # Snap the full base ring back to the unmodified hex.
        points = mesh[0]
        edge = b.v[fit&(r>8)]
        delta = np.linalg.norm(points[:7,None]-edge,axis=2)
        assert delta.min(1).max()<.001
        points[:7] = edge[delta.argmin(1)]
        b.replace(cut,mesh,0)


def paddle(a):
    # Smooth discontinuous normals around the ivory paddle ends,
    # retaining the original silhouette, axle, tuck and travel limits.
    key = ('flap_lever',F)
    v,n,t,f = a.unpack(key)
    take = f[(abs(t[f,0]-328)<4).all(1)]
    assert len(take)==80
    ids = np.unique(take)
    xyz,idx = np.unique(v[ids],axis=0,return_inverse=True)
    faces = idx.ravel()[np.searchsorted(ids,take)]
    p = xyz[faces]
    flat = unit(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
    smooth = np.zeros_like(xyz)
    for i in range(3):
        d,e = unit(p[:,i-1]-p[:,i]),unit(p[:,(i+1)%3]-p[:,i])
        weight = np.arccos(np.clip((d*e).sum(1),-1,1))
        np.add.at(smooth,faces[:,i],flat*weight[:,None])
    blend = unit(smooth)[idx.ravel()]
    n[ids] = unit(.68*blend+.32*n[ids])
    a.put(key,v,n,t,f)


def apply(a,sheet,repack):
    printing(a,sheet)
    emboss(a,sheet)
    samples(a,sheet)
    cap(a)
    microphone(a)
    for slide in (False,True):
        pads(a,slide)
    acquisition(a)
    selectors(a)
    toggles(a,sheet)
    paddle(a)
    for i,(prefix,station) in enumerate((('',PILOT),('Rear_',INSTRUCTOR))):
        grip = Batch(a,(prefix+'ThrottleLever_R',F))
        shoulder(grip,prefix)
        palm(grip)
        mic(grip)
        guides(grip)
        grip.end()
        deck = Batch(a,(station,F))
        panels(deck,i)
        hand_controller(deck)
        deck.end()
        hardware = Batch(a,(station,H))
        mounts(hardware,i)
        hardware.end()
