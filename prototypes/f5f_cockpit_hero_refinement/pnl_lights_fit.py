# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pilot ASG-31 stacked castings and two backlit lens tiles.

Owner 09 shows the separate amber-grey PNL LT and 1-BIT-2 faces, dark
carrier and polished contact lip. Owner 27 shows the stacked left edge.
The instructor has a separate repeater. No second light strip is fitted.
Radii, tile thickness and surface wear are estimates. Local glTF mm.
"""
import numpy as np
from PIL import Image
from generate import unit
from patina import vacant
from quadrants import Batch, F, join
from tread import bell, field, smooth
from turning import band

PILOT = ('Pilot_Fittings', F)
BEZEL = ('Pilot_Panels', 'E3_Legends_PBR')
BUTTON = ('sight_panel_light_btn', F)
BLACK = 'FS_37038_INSIGNIA_FLAT_BLACK'
UPPER = 'CAST_GRIP_WRINKLE_BLACK'
LOWER = 'SATIN_BLACK_PHENOLIC'
FRAME = 'Blue black anodized edges'
PARK = 'Parkerized steel'
TICKS = 'MOLDED_PHENOLIC_IVORY'

BOXES={
 'base':(1786,665,38,520),
 'lower':(1659,105,273,71),
 'rim':(2016,690,32,564),
 'shelf':(2016,1262,32,464),
 'upperface':(128,856,124,82),
 'lowerface':(1610,1883,211,51),
 'shelfface':(1786,1194,38,235),
 'cap':(1962,593,86,82),
 'socket':(1745,200,84,98),
 'socketside':(1996,430,52,150),
}


def select(b, run, low, high, count):
    names = np.repeat(*zip(*b.runs))
    box = ((b.v >= np.array(low)-.001) & (b.v <= np.array(high)+.001)).all(1)
    take = (names == run) & box[b.f].all(1)
    assert take.sum() == count, (run, count, take.sum())
    return take


def rounded(w, h, r, cuts):
    """Counter-clockwise, starting at the top of the right hand edge."""
    corners = np.array([[1., 1.], [-1., 1.], [-1., -1.], [1., -1.]])
    phase = (np.arange(4)[:, None]+np.linspace(0., 1., cuts+1)).ravel()*np.pi/2
    radial = np.c_[np.cos(phase), np.sin(phase)]
    return np.repeat(corners, cuts+1, axis=0)*([w/2, h/2]-np.array([r, r]))+r*radial, radial


def fan(v, n, t, back=False):
    k = len(v)
    shift = np.arange(k)
    center = np.array([0., 0., -1. if back else 1.])
    f = np.c_[shift, (shift+1) % k, np.full(k, k)]
    return (np.vstack([v, v.mean(0)]), np.vstack([n, center]),
            np.vstack([t, t.mean(0)]), f[:, ::-1] if back else f)


def boxes(b):
    for run, low, high, count in [
            (BLACK, (-67,-194,-700),(67,-105,-643),24),
            (UPPER, (-68,-194,-644),(68,-105,-631),38),
            (LOWER, (-68,-238,-700),(68,-194.5,-638),30),
            (FRAME, (-67,-213,-638),(67,-195,-633),30),
            (PARK, (-52.36,-232.36,-638),(-37.64,-217.64,-634.8),80),
            (TICKS, (-54,-151,-631),(-20,-138,-630.87),190)]:
        yield select(b,run,low,high,count),run


def swatch(a, sheet, slot, base, tint, rough, metal, ao, height):
    """Diffuse undertone and linear ORM stay independent of the lighting."""
    x, y, w, h = BOXES[slot]
    if slot != 'upperface':
        vacant(a, F, x, y, w, h)
    tone = base+np.rint(tint/4)[:, :, None]*4
    orm = np.stack(np.broadcast_arrays(ao, rough, metal), axis=2)
    orm = np.rint((orm-[255, 148, 4])/[10, 8, 10])*[10, 8, 10]+[255, 148, 4]
    dy, dx = np.gradient(height)
    normal = unit(np.dstack([-dx, dy, np.ones_like(dx)]))*127
    normal = np.clip(8*np.rint(normal/8)+128, 0, 255)
    for i, layer in [(29,tone), (28,orm), (30,normal)]:
        assert layer.shape == (h,w,3)
        sheet(a,i).paste(Image.fromarray(np.clip(layer,0,255).astype('uint8')), (x,y))


def wrap(v, n, uv):
    # Repeat one station after the wrap for a single developed strip.
    rows, count = len(v), v.shape[1]
    index = np.arange(rows*(count+1)).reshape(rows,-1)
    j = index[:-1,:-1].ravel()
    f = np.vstack([np.c_[j,j+1,j+count+1],np.c_[j+1,j+count+2,j+count+1]])
    def seam(p):
        return np.concatenate([p,p[:,:1]],axis=1).reshape(-1,3)
    return seam(v), seam(n), uv.reshape(-1,2), f


def rolled(a, sheet, slot, w, h, cy, radius, z0, z1, bevel, cuts, seed):
    outline, normal = rounded(w,h,radius,cuts)
    count = len(outline)
    edge = np.linalg.norm(np.roll(outline,-1,axis=0)-outline,axis=1)
    run = np.r_[0.,np.cumsum(edge)]
    depth = z1-z0
    p = [np.c_[outline,np.full(count,z)] for z in (z0,z1-bevel)]
    n = [np.c_[normal,np.zeros(count)] for _ in range(2)]
    axial = [0.,depth]
    if bevel:
        p.append(np.c_[outline-normal*bevel,np.full(count,z1)])
        n[1] = unit(n[1]+[0.,0.,.205])
        n.append(unit(.22*n[0]+[0.,0.,1.]))
        axial = [0.,depth-bevel,depth]
    v = np.array(p)+[0.,cy,0.]
    n = np.array(n)
    x,y,tw,th = BOXES[slot]
    transpose = slot == 'lower'
    u0,v0 = (y,x) if transpose else (x,y)
    width,length = (th,tw) if transpose else (tw,th)
    su,sv = (width-8)/depth,(length-10)/run[-1]
    u = np.rint(4+su*np.array(axial))
    if bevel:
        u[-2] = min(u[-2],u[-1]-2)
    t = np.stack(np.broadcast_arrays(u0+u[:,None], v0+5+np.rint(run*sv)), axis=2)
    if transpose:
        t = t[:,:,::-1]
    sides = wrap(v,n,t)
    # A narrow handling polish runs around the exposed radius. Material
    # remains darker toward the clamped side, particularly under the lip.
    j,i = np.mgrid[:th,:tw]+.5
    if transpose:
        i,j = j,i
    angle = (j-5)%(length-10)
    d = (i-4)/su
    def continuous(step, key):
        blend = smooth((angle-(length-46))/36.)
        return (1.-blend)*field(angle,i,step,key)+blend*field(angle-(length-10),i,step,key)
    tooth = continuous(1.9,seed)
    bloom = continuous(9.5,seed+20)
    boundary = bell((d-.2)/(1.3/su))
    rim = bell((d-depth+.65*bevel)/(1.35/su))
    exposed = .15+.85*bell(np.sin(np.pi*(angle/(length-10)-.66))/.68)
    rub = smooth(.18+.42*tooth+.36*bloom)*exposed*rim
    scar = smooth(-.43+.49*tooth+.47*bloom)*exposed*rim
    fold = bell((d-depth+3.1)/1.32) if slot in ('base','lower') else 0.
    base = dict(base=[28,29,32],rim=[38,40,43],lower=[30,31,35],shelf=[40,42,45])[slot]
    tint = (.64+.82*rim)*tooth+2.4*bloom-12*boundary-7*fold+9*rim+30*rub+47*scar
    rough = 156+(.72+1.8*rim)*tooth+1.8*bloom-24*rim-21*rub-30*scar+10*boundary
    swatch(a,sheet,slot,base,tint,rough,14+112*rub+49*scar,255-84*boundary-26*fold,
           .012*tooth+.013*bloom-.093*scar-.126*fold-.041*rim)
    if slot == 'base':
        # This open end beds directly on the reverse of the larger face.
        return sides
    parts = [sides]
    if slot == 'rim':
        # Project the matching blind return in the same enamel. Only
        # a one-millimetre shoulder extends beyond the adjoining base.
        t0 = [200,904]+(v[0,:,:2]-[0.,cy])*[-.91,-.9]
        parts.append(fan(v[0],np.tile([0.,0.,-1.],(count,1)),t0,True))
    parts.append(plate(a,sheet,slot,v[-1],cy,w,h,radius,bevel,seed))
    return join(*parts)


def plate(a,sheet,slot,v,cy,w,h,r,bevel,seed):
    name = dict(rim='upperface',lower='lowerface',shelf='shelfface')[slot]
    x,y,tw,th = BOXES[name]
    transpose = slot == 'shelf'
    su,sv = ((th-10)/w,(tw-10)/h) if transpose else ((tw-10)/w,(th-10)/h)
    if slot == 'lower':
        # Avoid rounded half-UVs collapsing the transverse tangent at
        # the first 30-degree arc on the four small corner shoulders.
        su,sv = 1.499,.959
    uv = (v[:,:2]-[0.,cy])*[su,-sv]
    uv = (uv[:,::-1] if transpose else uv)+[x+tw/2,y+th/2]
    j,i = np.mgrid[:th,:tw]+.5
    u,q = i-tw/2,th/2-j
    if transpose:
        u,q = -q,-u
    u,q = u/su,q/sv
    dx,dy = abs(u)-w/2+r,abs(q)-h/2+r
    gap = r-bevel-(np.hypot(np.maximum(dx,0.),np.maximum(dy,0.))+
                   np.minimum(np.maximum(dx,dy),0.))
    edge = bell((gap-.25)/.88)
    tooth = field(i,j,1.5,seed+211)
    mist = field(i,j,7.,seed+136)
    if slot == 'rim':
        nearest = np.hypot(abs(u)-60,abs(q)-35.5)-3.4
        # Match the upper engraving field exactly across separate plates.
        mask = np.maximum(smooth((5-gap)*.62),smooth((4.-nearest)*.45))
        tint = [38,40,43]
    elif slot == 'lower':
        nearest = np.hypot(np.minimum(abs(u),abs(abs(u)-23)),q+8.75)-2.5
        nearest = np.minimum(nearest,np.hypot(abs(u)-45,q+8.75)-7.38)
        mask = 1.
        tint = [30,31,35]
    else:
        nearest = np.maximum(abs(abs(u)-45)-15.,abs(q+1)-4.5)
        mask = 1.
        tint = [40,42,45]
    root = bell(nearest/1.2)
    wear = edge*smooth(.25+.4*mist+.45*tooth)
    gain = mask*((.85+.77*edge)*tooth+1.7*mist+3*edge+16*wear-10*root)
    swatch(a,sheet,name,tint,gain,148+mask*((1.8+1.1*edge)*tooth-25*wear-12*edge+13*root),
           4+37*wear,255-91*root,mask*(.015*tooth-.18*root-.046*wear))
    return fan(v,np.tile([0.,0.,1.],(len(v),1)),uv)


def bearing(a,sheet,cap):
    # Real bore through the socket. The exposed face, shoulder and
    # bearing are separate stations on a continuous periodic strip.
    count = 20
    if cap:
        slot = 'socketside'
        steps = [(5.07,0.,0.),(5.07,5.50,18.),(4.47,6.,76.)]
        base = [0.,0.,0.]
        mark = [6,38,46]
        color = [27,28,31]
    else:
        slot = 'socket'
        steps = [(7.35,0.,0.),(7.35,2.50,16.),(6.71,3.20,72.),
                 (5.41,3.20,132.),(5.41,.20,180.)]
        base = [-45.,-225.,-638.]
        mark = [6,32,44,57,78]
        color = [68,71,74]
    phase = 2*np.pi*np.arange(count)/count
    ray = np.c_[np.cos(phase),np.sin(phase)]
    v = np.array([np.c_[ray*r,np.full(count,z)] for r,z,g in steps])+base
    n = np.array([np.c_[ray*np.cos(np.deg2rad(g)),np.full(count,np.sin(np.deg2rad(g)))]
                  for r,z,g in steps])
    x,y,tw,th = BOXES[slot]
    period = th-10
    t = np.stack(np.broadcast_arrays(x+np.array(mark)[:,None],
                 y+5+np.rint(period*np.arange(count+1)/count)),axis=2)
    strip = wrap(v,n,t)
    j,i = np.mgrid[:th,:tw]+.5
    tau = 2*np.pi*(j-5)/period
    noise = field(13*np.cos(tau),13*np.sin(tau)+i*.52,3.4,952)
    if not cap:
        turned = .24*np.cos(tau+.1)+.46*np.sin(3.*tau)+.27*np.cos(4.*tau)+.54*noise
        rim = bell((i-42)/4.5)+.63*bell((i-55)/3.3)
        root = bell((i-6)/5.)
        inner = smooth((i-55)/7)
        gain = 4*turned+rim*(31+6*turned)-30*inner-26*root
        swatch(a,sheet,slot,color,gain,129-25*rim+12*inner+4*turned,
               148+41*rim-76*inner,255-107*inner-108*root,.027*noise+.09*rim)
        return strip
    ridge = bell((i-41.5)/4.2)
    root = bell((i-10.)/5.7)
    swatch(a,sheet,slot,color,1.7*noise+15*ridge-9*root,
           145+4*noise-32*ridge,12+18*ridge,255-86*root,.014*noise)
    # Slightly burnished thumb pad on the phenolic plunger.
    x,y,tw,th = BOXES['cap']
    uv = v[-1,:,:2]*[7.2,-7.2]+[x+tw/2,y+th/2]
    j,i = np.mgrid[:th,:tw]+.5
    u,q = (i-tw/2)/7.2,(th/2-j)/7.2
    r = np.hypot(u,q)
    pore = field(i,j,2.2,491)
    crest = bell((r-4.38)/.36)
    thumb = bell(np.hypot(u+.82,q-.55)/2.9)
    swatch(a,sheet,'cap',color,1.62*pore+5*thumb+9*crest,
           140+4*pore-26*thumb-12*crest,11+9*crest,255+0*r,.024*pore+.036*crest)
    return join(strip,fan(v[-1],n[-1],uv))


def tick_marks(b,sel):
    # The five existing selector ticks retain their exact octagonal caps,
    # height, base contours and material. Single 0.13 mm edge per inlay.
    parts = []
    for step in range(-60,61,30):
        center = np.array([-37.,-157.])+17.6*np.array([np.sin(np.deg2rad(step)),
                                                       np.cos(np.deg2rad(step))])
        ids = np.unique(b.f[sel])
        q = b.v[ids]
        p = np.unique(q[np.linalg.norm(q[:,:2]-center,axis=1)<1.5],axis=0)
        assert len(p)==24
        sections=[]
        for level in [-631.,-630.87]:
            ring=p[np.abs(p[:,2]-level)<.001]
            assert len(ring)==8
            diff=ring[:,:2]-center
            sections.append(ring[np.argsort(np.arctan2(diff[:,1],diff[:,0]))])
        root,end=sections
        tangent=unit(np.roll(root,-1,axis=0)-root)
        normal=unit(np.cross(tangent+np.roll(tangent,1,axis=0),end-root))
        corners=np.arange(8)
        sideuv=np.c_[110+2*(corners%2),np.zeros(8)]
        uv=np.vstack([sideuv+[0,10],sideuv+[0,14]])
        tipuv=sideuv+[0,10]
        tipuv[0]=[111,14]
        top=np.c_[np.zeros(6,int),corners[1:7],corners[2:]]
        parts.append((np.vstack([root,end,end]),
                      np.vstack([normal,unit(normal+[0.,0.,.46]),np.tile([0.,0.,1.],(8,1))]),
                      np.vstack([uv,tipuv]), np.vstack([band(8,8),top+16])))
    return join(*parts)


def artwork(a):
    b = Batch(a,BEZEL)
    # The darker insert at each end is a separate light tile, not a
    # rectangular tint in the casting. Keep every lit stroke on its
    # registered plane and chart. The unworn edges use its own gutter.
    run = 'F-2 sight backlit artwork'
    for x,u in [(-45.,1478.),(45.,1668.)]:
        take = select(b,run,(x-15.,-209.5,-632.88),(x+15.,-200.5,-632.88),2)
        edge,radial = rounded(30.,9.,1.25,2)
        face = np.c_[edge,np.full(12,-632.88)]+[x,-205.,0.]
        base = face+np.c_[radial*.32,np.full(12,-.73)]
        normal = np.c_[radial,np.full(12,.23)]
        tip = unit(normal+[0.,0.,1.84])
        uv = edge*[6.,-6.]+[u,1915.]
        foot = uv+radial*[12./5,-12./5]
        shell = np.vstack([base,face]),np.vstack([unit(normal),tip]),np.vstack([foot,uv]),band(12,12)
        b.replace(take,join(shell,fan(face,np.tile([0.,0.,1.],(12,1)),uv)),run)
    # The existing recess chart is centred on the actual screw axis.
    # Do not rotate or resample the cross slots, including their gutters.
    run = 'F-2 mechanical inscriptions'
    for y,depth,radius,amount,xs in [
            (-114.,-631.,3.4,16,(-60,60)),(-185.,-631.,3.4,16,(-60,60)),
            (-225.,-638.,2.5,12,(-23,0,23))]:
        for x in xs:
            take = select(b,run,(x-radius,y-radius,depth-.06),
                          (x+radius,y+radius,depth+1.05),10 if amount==16 else 8)
            q = np.unique(b.f[take])
            tip = q[np.argmax(b.v[q,2])]
            assert np.linalg.norm(b.v[tip]-[x,y,depth+1.05])<.001
            old = q[np.argmax(b.t[q,0])]
            contrast = b.v[old,:2]-[x,y]
            angle = np.arctan2(*contrast[::-1])
            phi = np.arange(amount)*2*np.pi/amount
            radial = np.c_[np.cos(phi+angle),np.sin(phi+angle)]
            v = np.c_[radius*radial,np.full(amount,-.06)]+[x,y,depth]
            uv = [1984.,1440.]+48*np.c_[np.cos(phi),-np.sin(phi)]
            # Infer the actual handedness from the installed chart.
            m = np.linalg.lstsq(b.v[q,:2]-[x,y],b.t[q]-[1984.,1440.],rcond=None)[0]
            if np.linalg.det(m)>0:
                uv[:,1] = 2880.-uv[:,1]
            assert abs(uv-((v[:,:2]-[x,y])@m+[1984.,1440.])).max()<.01
            n = unit(np.c_[radial*1.11,np.full(amount,radius)])
            pos,norm,tex,tri = fan(v,n,uv)
            pos[-1]=b.v[tip]
            b.replace(take,(pos,norm,tex,tri),run)
    b.end()


def apply(a,sheet,repack):
    b = Batch(a,PILOT)
    old = dict((run,sel) for sel,run in boxes(b))
    for run,section in [
            (BLACK,('base',134,89,-149.5,6.,-700.,-644.,0.,3,807)),
            (UPPER,('rim',136,89,-149.5,4.,-644.,-631.,1.48,3,872)),
            (LOWER,('lower',136,43.5,-216.25,3.,-700.,-638.,.88,3,841)),
            (FRAME,('shelf',134,18,-204.,2.,-638.,-633.55,.71,2,893))]:
        b.replace(old[run],rolled(a,sheet,*section),run)
    b.replace(old[PARK],bearing(a,sheet,False),PARK)
    b.replace(old[TICKS],tick_marks(b,old[TICKS]),TICKS)
    b.end()
    b = Batch(a,BUTTON)
    assert len(b.f)==78
    b.replace(np.ones(78,bool),bearing(a,sheet,True),0)
    b.end()
    artwork(a)
