# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 quadrant finish after reduction. Local glTF axes, millimetres.

Figure 1-31 controls the equipment split. Profile radii and transitions
are inferred from the two grip studies 05 and 06. Keep the stencil die,
left uncage seat, chaff button ferrule and captured slide unchanged.
"""
import numpy as np

from generate import unit
from quadrants import Batch, F, Q, BUTTON, join, pads, guides, patch
from tread import indexed


def legends(a,sheet):
    # Both legend runs occupy the same rectangle. The two stray strokes
    # are in the pigment alone. Do not threshold an antialiased glyph.
    pic = sheet(a,17)
    for rect,length in (((1811,1352,1864,1354),104),((1808,1539,1831,1540),23)):
        rgb = np.array(pic.crop(rect).convert('RGB'))
        line = (rgb==[40,43,46]).all(2)
        assert line.sum()==length and rgb.max()<=46
        rgb[line] = [28,30,33]
        indexed(pic,rgb,*rect[:2])

    # The previous 122 roughness gave the background its own reflection.
    # Use a free palette entry for the actual 173 response of the drum.
    # Keep the engraving response. Lose the vertical groove terminating
    # in open paint on both ends of the strip.
    orm = sheet(a,16)
    assert orm.size==(1024,1024) and sheet(a,28).getpixel((759,12))==(255,173,5)
    free = np.flatnonzero(np.bincount(np.asarray(orm).ravel(),minlength=256)==0)
    pal = np.asarray(orm.getpalette()).reshape(-1,3)
    pal[free[0]] = [255,173,5]
    orm.putpalette(pal.ravel().tolist())
    box = (850,596,944,1002)
    rgb = np.array(orm.crop(box).convert('RGB'))
    rgb[:,6:14] = [255,122,5]
    paint = (rgb==[255,122,5]).all(2)
    assert paint.mean()>.92
    rgb[paint] = [255,173,5]
    indexed(orm,rgb,*box[:2])
    pic = sheet(a,15)
    groove = (1712,1192,1728,2004)
    rgb = np.array(pic.crop(groove).convert('RGB'))
    rgb[:] = [128,128,255]
    indexed(pic,rgb,*groove[:2])


def left_palm(b,rear):
    # Keep the two caps including every vertex of the uncage bore.
    # Refine the long crown and rolled collar in the die plane. Hermite
    # midpoints follow the adjacent tangents of the non-circular grip.
    uv = b.t-([235,72] if rear else [711,662])
    skin = ((uv>=-.01)&(uv<=[305.01,65.01])).all(1)
    cut = skin[b.f].all(1)
    assert cut.sum()==306
    ids = np.where(skin)[0]
    ids = ids[np.lexsort((uv[ids,0],b.v[ids,0]))].reshape(10,18)
    points,bevels,texels,faces = [],[],[],[]
    for j,row in enumerate(ids):
        p,n,t = b.v[row],b.n[row],b.t[row]
        assert np.all(np.diff(t[:,0])>0) and np.allclose(p[0],p[-1])
        tangent = unit(np.c_[np.zeros(18),n[:,2],-n[:,1]])
        ring = []
        for k in range(18):
            ring.append(len(points))
            points.append(p[k])
            bevels.append(n[k])
            texels.append(t[k])
            if 0<j<9 and k not in (14,15,17):
                chord = np.linalg.norm(p[k+1]-p[k])
                mid = (p[k+1]+p[k])*.5+chord*(tangent[k]-tangent[k+1])*.125
                points.append(mid)
                bevels.append(unit(n[k]+n[k+1]))
                texels.append((t[k]+t[k+1])*.5)
        if j:
            for k in range(17):
                i,h = old[k:k+2]
                u,w = ring[k:k+2]
                if h-i==w-u:
                    for m in range(h-i):
                        faces.extend(((i+m,u+m,u+m+1),(i+m,u+m+1,i+m+1)))
                elif w-u==2:
                    faces.extend(((i,u,u+1),(i,u+1,h),(h,u+1,w)))
                else:
                    faces.extend(((i,u,i+1),(i+1,u,w),(i+1,w,h)))
        old = ring
    b.replace(cut,tuple(map(np.asarray,(points,bevels,texels,faces))),0)


def shell_z(b,rear,xy):
    # Interpolate the actual reduced cheek under the cast boss, including
    # the cheek's taper where it turns underneath the palm.
    uv = b.t-([644,-673] if rear else [0,0])
    cheek = ((uv>=[710,744])&(uv<=[1017,811])).all(1)
    tri = b.v[b.f[cheek[b.f].all(1)]]
    axes = tri[:,1:,:2]-tri[:,:1,:2]
    use = abs(np.linalg.det(axes))>1.e-7
    w = (xy[None]-tri[use,:1,:2])@np.linalg.inv(axes[use])
    w = np.dstack((1-w.sum(2),w))
    z = (w*tri[use,None,:,2]).sum(2)
    hit = np.where((w>=-1.e-6).all(2),z,-np.inf).max(0)
    assert np.isfinite(hit).all()
    return hit


def boss(b,prefix):
    # The former circular heel ended up to 5.4 mm above the casting.
    # Loft an oval footprint with a buried toe and curve into the same
    # inclined circular section 1.2 mm behind the button datum.
    node = next(n for n in b.a.doc['nodes'] if n['name']==prefix+BUTTON)
    _,s,_,c = node['rotation']
    R = np.array([[1-2*s*s,0,2*s*c],[0,1,0],[-2*s*c,0,1-2*s*s]])
    origin = np.array(node['translation'])*1000
    local = (b.v-origin)@R
    x = local[:,0]
    outer = (b.t[:,0]>1032)&(b.t[:,0]<1100)&(b.t[:,1]>1040)&(b.t[:,1]<1090)
    cut = (outer&(x<-1.19))[b.f].all(1)
    rim = np.flatnonzero(outer&(abs(x+1.2)<.001))
    rim = rim[np.argsort(b.t[rim,0])]
    assert len(rim)==29 and cut.sum()==138
    tip = b.v[rim]
    c,s = local[rim,1:].T/9.48
    # Pull the hidden lower arc back under the steel ferrule. Blend
    # into the surface at the exposed upper and lower shoulders.
    xy = np.c_[-3.2-14.6*s,68+11.45*c]
    toe = np.c_[xy,shell_z(b,prefix,xy)-.28]
    buried = np.clip((-s-.3)/.55,0,1)[:,None]
    toe = toe*(1-buried)+(tip-6.5*R[:,0])*buried
    toe[:,2] = np.minimum(toe[:,2],shell_z(b,prefix,toe[:,:2])-.28)
    under = (toe-origin)@R
    assert under[:,0].max()<-2.4
    p1 = toe+np.c_[1.95*s,-2.6*c,.56+np.maximum(s,0)*1.2]
    p2 = tip-(3.6+2.8*s[:,None])*R[:,0]
    pts = []
    for u in (0.,.19,.5,.8,1.):
        v = 1-u
        pts.append(v**3*toe+3*v*v*u*p1+3*u*u*v*p2+u**3*tip)
    pts = np.array(pts)
    around = np.roll(pts[:,:28],-1,axis=1)-np.roll(pts[:,:28],1,axis=1)
    along = np.gradient(pts[:,:28],axis=0)
    normals = unit(np.cross(around,along))
    normals = np.concatenate((normals,normals[:,:1]),axis=1)
    normals[-1] = b.n[rim]
    faces = []
    for j in range(4):
        for i in range(29*j,29*j+28):
            faces.extend(((i,i+1,i+29),(i+1,i+30,i+29)))
    uv = np.array([np.c_[b.t[rim,0],np.full(29,y)] for y in [1062,1066,1071,1077,1084]])
    skirt = pts.reshape(-1,3),normals.reshape(-1,3),uv.reshape(-1,2),np.array(faces)
    # Split the buried closing surface. Project on its own XY plane.
    bottom = np.vstack((toe[:28],[-3.2,68,20.]))
    end = np.array([(28,(i+1)%28,i) for i in range(28)])
    heel = bottom,np.tile([0.,0.,-1.],(29,1)),[1066,1051]+(bottom[:,:2]+[3.2,-68])*[1.6,.54],end
    b.replace(cut,join(skirt,heel),0)


def nickel(a,sheet):
    # Shared nickel tooling on the shoe and its guides. Darker oxide
    # at the root, satin shoulders and a polished line at thumb contact.
    # Do not disturb the original hook dimensions or the captured bed.
    from PIL import Image
    # The ACQ bush uses the same chart up to v=1304. Leave its gutter.
    rows = np.array([(1316,107,112,171),(1327,134,90,173),(1332,169,74,198),
                     (1337,147,84,184),(1342,91,106,153),(1353,38,138,73)])
    v,u = np.indices((37,76))
    y = v+1316.5
    c,r,m = (np.interp(y,rows[:,0],x) for x in rows.T[1:])
    land = np.exp(-((y-1332)/9)**2)
    polish = land*(np.exp(-((u-33)/20)**2)-.48)
    tone = c+16*polish
    base = np.dstack((tone,tone+1,tone+3))
    orm = np.dstack((np.full_like(r,255),r-20*polish,m+16*polish))
    for layer,image in ((28,orm),(29,base)):
        target = sheet(a,layer)
        # Existing rail stock has a uniform response across each row.
        old = np.array(target.crop((1028,1316,1104,1353)))
        assert np.all(old==old[:,:1])
        target.paste(Image.fromarray(np.rint(image).astype('uint8')),(1028,1316))


def returns(b):
    # Form each exposed lever shank through the two bends below the
    # grip. Both cockpit pairs have the same machined section, including
    # the 0.65 mm chamfer and the mounting faces at +/-4.60.
    x,y,z = b.v.T
    stock = ((abs(b.t[:,0]-1596)<7)&(abs(b.t[:,1]-410)<95)&
             np.isclose(abs(x[:,None]),[3.95,4.60],atol=.001).any(1))
    band = stock&(y>17)&(y<46)
    cut = band[b.f].all(1)
    assert cut.sum()==32 and np.where(cut)[0].max()<b.runs[0][1]
    # Original seam positions ordered around the section, in XZ.
    order = np.array([-3.95,3.95,4.6,4.6,3.95,-3.95,-4.6,-4.6])
    side = np.array([-1,-1,-1,1,1,1,1,-1])
    ix = np.argmax(np.isclose(x[:,None],order,atol=.001)&(np.sign(z[:,None])==side),1)
    sections = []
    gradients = []
    for row,(ahead,aft) in enumerate(((-.125,.21),(-.15,.25),(.10,-.05))):
        keep = band&(np.abs(y-(19,29,43)[row])<3.)
        section = []
        for j in range(8):
            use = keep&(ix==j)
            p = np.unique(b.v[use],axis=0)
            assert len(p)==1
            section.append(p[0])
        slope = np.where(side<0,ahead,aft)
        sections.append(np.array(section))
        gradients.append(slope)
    # Smooth the tangent through the top return without displacing
    # either end or the fastener seats on the flat side walls.
    h = sections[2][:,1]-sections[1][:,1]
    m = (sections[1]+sections[2])*.5
    m[:,2] += h*(gradients[1]-gradients[2])/8
    dm = 1.5*(sections[2][:,2]-sections[1][:,2])/h-(gradients[1]+gradients[2])*.25
    sections.insert(2,m)
    gradients.insert(2,dm)
    points,normals,uv,faces = [],[],[],[]
    for j,(ring,slope) in enumerate(zip(sections,gradients)):
        # A constant tangent across the width suppresses the diagonal
        # on each broad return. The narrow bevel rolls into both faces.
        flat = abs(order)>4
        n = unit(np.c_[np.where(flat,np.sign(order),0),np.where(flat,0,-slope*side),np.where(flat,0,side)])
        tex = np.c_[1586+4*np.arange(8),389+1.22*ring[:,1]+np.where(flat,0,18)]
        if j!=2:
            for k,pt in enumerate(ring):
                ids = band&(ix==k)&(abs(y-pt[1])<.01)
                b.n[ids] = n[k]
                b.t[ids] = tex[k]
        points.extend(ring)
        normals.extend(n)
        uv.extend(tex)
        if j:
            for k in range(8):
                u = 8*(j-1)+k
                v = 8*(j-1)+(k+1)%8
                faces.extend(((u,u+8,v),(v,u+8,v+8)))
    b.replace(cut,tuple(map(np.asarray,(points,normals,uv,faces))),0)


def lifts(a,side):
    # Re-form the rolled underside and ends. The previous end caps
    # flattened the whole wall and broke the highlight at the tip.
    # The full upper contact, with its own wear, remains registered.
    name = 'ThrottleFingerLift_'+side
    v,n,uv,f = a.unpack((name,Q))
    b = Batch(a,(name,F))
    w = 14.5 if side=='L' else 12.
    # Each section runs from the top of the inner lip down the outer
    # curl and underneath, then back over the short lip by the arm.
    middle = [(2.11,-31.89),(1.31,-32.48),(.37,-32.68),
              (-.78,-32.59),(-1.82,-32.21),(-2.68,-31.22),
              (-3.30,-29.04),(-3.83,-21.1),(-3.58,-17.64),
              (-2.82,-15.86),(-1.49,-15.),(.37,-15.21)]
    roll = [(1.83,-31.34),(1.02,-31.96),(.14,-32.18),
            (-.93,-32.05),(-1.94,-31.64),(-2.74,-30.60),
            (-3.13,-28.76),(-3.54,-21.31),(-3.33,-17.98),
            (-2.65,-16.12),(-1.46,-15.37),(.43,-15.60)]
    tip = [(1.01,-28.91),(.63,-29.57),(.08,-29.92),
           (-.67,-29.96),(-1.35,-29.72),(-1.89,-29.17),
           (-2.25,-27.64),(-2.68,-21.71),(-2.47,-19.28),
           (-2.06,-18.33),(-1.35,-17.82),(-.28,-17.80)]
    points = []
    ids = np.empty(len(v),int)
    size = len(middle)+5
    for j,x in enumerate(np.unique(v[:,0])):
        indices = np.where(v[:,0]==x)[0]
        indices = indices[np.argsort(-v[indices,2])]
        profile = (tip,roll,middle,middle,roll,tip)[j]
        if j in (0,5):
            top = np.array([[.65,-18.66],[1.06,-21.04],[.48,-23.71],
                            [.18,-26.10],[1.05,-27.75]])
            where = np.arange(5-len(indices),5)
        else:
            top = np.empty((5,2))
            where = np.arange(5)
        top[where] = v[indices,1:]
        ids[indices] = j*size+where
        points.extend((x,y,z) for y,z in np.vstack((top,profile)))
    # Close only cells missing from the untouched pressure face.
    occupied = set()
    for face in ids[f]:
        occupied.add(((face//size).min(),(face%size).min()))
    assert len(occupied)*2==len(f)
    faces = []
    for j in range(5):
        for k in range(size):
            if (j,k) in occupied:
                continue
            i = size*j+k
            h = size*j+(k+1)%size
            faces.extend(((i,i+size,h),(h,i+size,h+size)))
    # A narrow return after the pressure surface carries the roll all
    # the way to a planar cheek. In particular the lip no longer shares
    # its upward-facing normals with triangles stretching into the cheek.
    cheek = [(.28,-19.06),(.45,-21.10),(.01,-23.65),(-.23,-25.92),
             (.26,-27.89),(.22,-28.71),(.03,-29.03),(-.29,-29.24),
             (-.70,-29.29),(-1.14,-29.10),(-1.42,-28.69),(-1.62,-27.53),
             (-1.94,-21.75),(-1.78,-19.54),(-1.56,-18.90),
             (-1.23,-18.54),(-.54,-18.56)]
    close = [(0,1,13),(0,13,14),(0,14,15),(0,15,16),(1,2,12),
             (1,12,13),(2,3,12),(3,11,12),(3,4,11),(4,5,11),
             (5,10,11),(5,6,10),(6,9,10),(6,7,9),(7,8,9)]
    caps = []
    for j,sign in ((0,1),(5,-1)):
        start = len(points)
        # Leave the finger face registered. Crown the end of the die
        # within the same 0.34 mm allowance so the dark crease runs
        # gradually into the rounded nose.
        points.extend((-sign*(w+.34-.105*((z+23.65)/5.8)**2),y,z) for y,z in cheek)
        for k in range(size):
            h = (k+1)%size
            u,vv = j*size+k,j*size+h
            faces.extend(((start+k,u,start+h)[::sign],(start+h,u,vv)[::sign]))
        caps.extend(start+np.array(close)[:,::sign])
    points = np.asarray(points)
    faces,caps = np.array(faces),np.array(caps)
    all_faces = np.vstack((faces,caps,ids[f]))
    edges = np.vstack([all_faces[:,[i-1,i]] for i in range(3)])
    assert len(set(map(tuple,edges)))==len(edges)
    assert set(map(tuple,edges))==set(map(tuple,edges[:,::-1]))
    # Take tangents along the actual die section. The end tangent must
    # turn outboard even at the hollow under the rising lip.
    columns = points.reshape(-1,size,3)
    chords = unit(np.roll(columns,-1,axis=1)-columns)
    edges = unit(chords+np.roll(chords,1,axis=1))
    normal = np.empty_like(columns)
    for i,angle in enumerate((-54,-25,-6,6,25,54,-81,81)):
        tilt = np.full(size,float(angle))
        if i in (0,5):
            tilt[1:7] = np.sign(angle)*np.array([49,43,38,40,46,51])
        normal[i,:,0] = np.sin(np.radians(tilt))
        normal[i,:,1:] = edges[i][:,[2,1]]*[-1.,1.]*np.cos(np.radians(tilt[:,None]))
    normal = normal.reshape(-1,3)
    assert np.allclose(v,points[ids])
    a.put((name,Q),v,normal[ids],uv,f)
    # The side strips use the matching paint swatch. Affine end charts
    # keep shading and mip choice independent of the closing diagonals.
    swatch = np.array([[1766,182],[1767,183],[1768,186],[1769,191],[1770,185]])
    row,col = np.divmod(np.arange(len(points)),size)
    tex = swatch[(col+np.array([0,2,4,1,3,0,3,2])[row])%5]
    idx = np.arange(6*size,8*size)
    uv = [1772,188]+(points[idx,1:]+[.75,24])*[5.,2.]
    tex = tex.astype(float)
    tex[idx] = uv
    mesh = points,normal,tex,np.vstack((faces,caps))
    b.replace(np.arange(len(b.f))>=82,patch(mesh,mesh[3]),2)
    b.end()


def cage_switch(a):
    # The seven flats of the thumb switch describe its exact envelope.
    # Put a 0.34 mm break on the two exposed edges of the molded key.
    # The end lands, mounting plane and signed pivot stay in place.
    b = Batch(a, ('ThrottleRight_SightCageSw', F))
    shape = np.unique(b.v[:, 1:], axis=0)
    assert len(shape) == 7 and len(b.f) == 24
    y, z = (shape-shape.mean(0)).T
    edge = shape[np.argsort(np.arctan2(z, y))]
    step = np.roll(edge, -1, axis=0)-edge
    radial = unit(step[:, ::-1]*[1, -1])
    side = unit(radial+np.roll(radial, 1, axis=0))
    proj = (radial*side).sum(1)
    assert proj.min() > .62
    recess = edge-.34*side/proj[:, None]
    width = np.max(abs(b.v[:, 0]))
    assert abs(width-3.04) < .01
    v, n, f = [], [], []
    for j, (x, ring, slope) in enumerate(((-width, recess, -3.8), (-width+.34, edge, -.23),
                                           (width-.34, edge, .23), (width, recess, 3.8))):
        v.extend(np.c_[x+np.zeros(7), ring])
        n.extend(unit(np.c_[slope+np.zeros(7), side]))
        if j:
            for i in range(7):
                a0 = (j-1)*7+i
                a1 = (j-1)*7+(i+1)%7
                f.extend(((a0, a1, a0+7), (a0+7, a1, a1+7)))
    f.extend((0, i+1, i) for i in range(1, 6))
    f.extend((21, i+21, i+22) for i in range(1, 6))
    # Retain the switch's original neutral finish, including UV handedness.
    tri = b.t[b.f[0]]
    uv = np.tile(tri, (len(f), 1))
    corners = np.ravel(f)
    cloud = np.c_[np.asarray(v)[corners], np.asarray(n)[corners], uv]
    points, idx = np.unique(cloud, axis=0, return_inverse=True)
    assert np.array_equal(points[:, :3].min(0), b.v.min(0))
    assert np.array_equal(points[:, :3].max(0), b.v.max(0))
    b.replace(b.keep.copy(), (points[:, :3], points[:, 3:6], points[:, 6:8], idx.reshape(-1, 3)), 0)
    b.end()


def apply(a,sheet,repack):
    legends(a,sheet)
    cage_switch(a)
    nickel(a,sheet)
    for slide in (False,True):
        pads(a,slide,rounded=True)
    for prefix in ('','Rear_'):
        palm = Batch(a,(prefix+'ThrottleLever_L',F))
        returns(palm)
        left_palm(palm,bool(prefix))
        palm.end()
        right = Batch(a,(prefix+'ThrottleLever_R',F))
        returns(right)
        boss(right,prefix)
        guides(right,rounded=True)
        right.end()
    # Match the metal content of the two grip patches to their ends.
    sheet(a,28).paste((255,117,18),(1760,172,1785,207))
    for side in 'LR':
        lifts(a,side)
