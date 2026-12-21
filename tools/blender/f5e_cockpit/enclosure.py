"""Pressed, bolted and upholstered F-2 interior structure. Dimensions are mm.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Station parts use the local eye as origin. The canopy, its seal lands and
the divider are in the pilot frame and share the assembled shell's datum.
"""
from math import cos, sin, pi, tau, radians, tan
import numpy as np
from mathutils import Vector
from ocs_mil_std.pbr_bake import heightfield_to_opengl_normal_rgb8, pack_orm_rgb8
from .tub_canopy_pedals import (
    GRAY, BLACK, SHADOW, GRIP, RUBBER, ALLOY, STEEL, TRIM, PEDAL,
    Batch, rounded_outline, panel_arch)


def heel_contact(x,y,finish,ao,depth):
    """Heel rub in two overlapping arcs. Most of the paint stays intact."""
    q = x+5*np.cos((y+88)*.021)+2*np.sin(y*.08)
    streak = np.sin(.25*x+.007*y)*np.cos(.055*y+.21*x)
    polish = np.exp(-((q+5)/30)**2-((y-149)/146)**2)
    finish(.70*polish,(106,113,117),.36,.25,0)
    # The narrow high spots get through the finish to primer, then alloy.
    noise = .11*np.sin(.94*x-.022*y)+.07*np.sin(.061*y+.55*x)
    contact = np.clip(1.2*polish-.46+.27*streak+noise,0,1)
    finish(.60*contact,(129,133,108),.45,.11,-.024)
    finish(np.clip(3*(contact-.63),0,.85),(148,150,145),.29,.65,-.035)
    for i,(u,v) in enumerate(((-4,32),(11,192),(-16,234),(23,148),(9,18),(-22,81))):
        line = (x-u-(y-v)*(.03-.015*i)+.5*np.sin(.08*y))/(.8+.12*i)
        mark = np.clip(1-line*line-((y-v)/(6+2*i))**2,0,1)
        finish(mark*.58,(43,49,54),.47,.14,-.07)
    # Sparse, interrupted rubs. Break through the paint at a few high
    # spots while keeping the dominant contact effect in the gloss.
    grit = np.random.default_rng(1986).random(x.shape,dtype='f')
    for u,v,length,width,slope in ((-11,68,23,3,-.07),(18,-89,26,1,.25),
                 (9,145,13,4,.30),(6,79,12,2.5,.2),(-17,-38,14,3,-.38)):
        across = x-u-slope*(y-v)+1.3*np.sin(.33*y)
        d = (across/width)**2+((y-v)/length)**2
        f = np.clip(1.2-d+.29*np.sin(.57*y),0,1)
        finish(.57*f*grit,(138,140,83),.51,.06,-.042)
        finish(.68*f*np.clip((grit-.64)*3,0,1),(54,54,52),.56,.1,-.082)
    # Rounded pressed recess under the moving crank. The shell is closed.
    a,b = abs(x)-43,abs(y-263)-32
    d = np.hypot(np.maximum(0,a),np.maximum(0,b))+np.minimum(0,np.maximum(a,b))-13
    finish(.61*np.clip(1-d/2,0,1),(43,48,52),.6,.09,-.42)
    ao -= .37*np.clip(1-abs(d)/3,0,1)
    depth -= .25*np.clip(1-abs(d)/1.2,0,1)


def trim_tile(key,w,h):
    """Longitudinal strips nested between pressure-floor islands."""
    row,col = np.mgrid[:h,:w].astype('f')
    x,z = col+.5-w/2, row+.5-h/2
    rgb = np.empty((*x.shape,3),'f')
    relief = np.zeros_like(x)
    ao = np.ones_like(x)
    if key=='land':
        rgb[:] = (94,101,106)
        rough,metal = np.full_like(x,.55),np.full_like(x,.14)
        d = np.hypot(x,(z+48)%96-48)
        channel = np.clip((abs(x)-13)*.22,0,1)
        rgb -= channel[:,:,None]*23
        relief -= channel*.78
        ao -= .32*channel
        relief += .14*np.clip(1-(d/6)**2,0,1)
        for r,color,dz,rho,m in ((7.2,(46,52,56),-.26,.66,.04),
                                 (5.6,(157,162,164),.32,.34,.65)):
            weight = np.clip((r-d)*1.4,0,1)
            rgb += (np.array(color)-rgb)*weight[:,:,None]
            relief += weight*dz
            rough += (rho-rough)*weight
            metal += (m-metal)*weight
    else:
        # The soft seam follows the aft edge. A separate black clamping
        # strip with flush heads runs along the glass and coaming lands.
        rgb[:] = (34,33,33) if key=='hem' else (35,40,44)
        rough,metal = np.full_like(x,.53),np.full_like(x,.055)
        if key=='hem':
            groove = np.clip(1-abs(x-1.5)/2,0,1)
            relief -= .23*groove
            rgb -= (groove*11)[:,:,None]
            dash = np.clip(1-((x+1.5)/1.5)**2-(((z+8)%16-8)/6.6)**2,0,1)
            rgb += dash[:,:,None]*21
            relief += .16*dash
            rough += .06*dash
        else:
            d = np.hypot(x,(z+60)%120-60)
            rgb[d<4.8] = (12,14,16)
            rgb[d<3.9] = (114,121,124)
            relief[d<4.8] -= .18
            relief[d<3.9] += .30
            rough[d<3.9], metal[d<3.9] = .41,.56
        ao -= .25*np.clip((abs(x)-3.5)/2,0,1)
    return (np.rint(rgb).astype('B'),pack_orm_rgb8(ao,rough,metal),
            heightfield_to_opengl_normal_rgb8(relief,2.4))


def strip(body, rows, key, return_to=None):
    """Map an open ribbon by distance along it, independent of taper."""
    rings = [body.ring(row) for row in rows]
    distance = [0]
    for a,b in zip(rings,rings[1:]):
        distance.append(distance[-1]+(body.points[b[0]]-body.points[a[0]]).length)
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        lo,hi = distance[i]/distance[-1],distance[i+1]/distance[-1]
        body.face([*a,*b[::-1]],key,[(0,lo),(1,lo),(1,hi),(0,hi)])
    if return_to:
        path = [ring[0] for ring in rings]+[ring[1] for ring in rings[::-1]]
        buried = body.ring(body.points[i]+Vector(return_to) for i in path)
        body.bridge(path,buried,BLACK)


def flat(body, vertices, key, uv=None):
    body.flat_faces.add(len(body.faces))
    body.face(vertices,key,uv)


def stamped(body, axis, lo, hi, profile, key, face=None):
    """Pressed plate with its back seated in a parent surface."""
    def span(t):
        for a,b in profile:
            xyz = [a,b]
            xyz.insert(axis,t)
            yield xyz
    _,rim = body.loft([span(lo),span(hi)],key,cap=False)
    flat(body,rim,key if face is None else face)


def socket(body, center, axis, sign, outer, inner, length, key=TRIM, n=12):
    """A turned ferrule with an actual dark well and a closed bottom."""
    body.turn(center,axis,[(0,outer),(length*sign,outer),
              (length*sign,inner),(.16*length*sign,inner)],key,n,SHADOW,
              caps=(False,True),bands={2:SHADOW})


def conduit(body, path, radius, key, count=8,*,round_wire=False):
    """Clamped leads with tangent-matched bends and square end cuts."""
    pts = [Vector(v) for v in path]
    rows = []
    for i,p in enumerate(pts):
        d = (pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
        u = d.orthogonal().normalized() if not i else (u-d*u.dot(d)).normalized()
        v = d.cross(u)
        rows.append([p+radius*(u*cos(j*tau/count)+v*sin(j*tau/count)) for j in range(count)])
    rings=body.loft(rows,key,cap=False)
    if round_wire:
        for center,section in zip(pts,rings):
            for i in section:
                body.vertex_normals[i]=(body.points[i]-center).normalized()


def brow_edge(body, contour, top, *, front):
    """One padded rim with an integral hem and a return to the instrument casting.

    The last 50 mm of each end compress onto the rubber shoes. A sight
    recess on the pilot side and an indexer land on the instructor side
    interrupt the padding without a loose cord across the opening.
    """
    assert len(top)==len(contour)
    rows = []
    for (x,z),anchor in zip(contour,top,strict=True):
        span = abs(x)
        t = min(1,max(0,(421-span)/52))
        flare = t*t*(3-2*t)
        y = 607+44*(span/421)**2
        # The middle span is set back from the arch. Carry the deck's
        # measured shoulder into the roll on the same horizontal stations.
        if front:
            y += float(np.interp(span,(121,156,290,377,400),(0,14,16,4,0)))
        else:
            y += float(np.interp(span,(18,76,220,355,400),(0,19,22,6,0)))
        # The forward-facing skin runs under the mounting foot of the
        # indexer. The padded section flattens into a hard return below.
        bulk = (1 if front else min(1,max(0,(span-18)/45)))
        high = (1+7.8*bulk)*flare
        low = -5.5*flare-2.8
        rise = z+high
        # Scale the return radii with the whole section. With unscaled
        # radii the top and bottom turn back through one another at the
        # very ends of the compressed roll.
        scale = (high-low)/17.1
        profile = [(y+37,z+high*.43),(y+24,rise-.7*scale),
                   (y+17,rise),(y+14,rise-1.6*scale),(y+10,rise-.1*scale),
                   (y+6,rise-.6*scale),(y+2,rise-2.7*scale),
                   (y+.1,rise-7.03*scale),(y+.8,rise-14.27*scale),
                   (y+4,z+low+.65*scale),(y+9,z+low),(y+15,z+low+1.6*scale),
                   (y+37,z+low+3*scale),(700.75,z-4.4)]
        row = [anchor,*body.ring((x,v,h) for v,h in profile)]
        rows.append(row)
    arc = [0]
    for a,b in zip(rows,rows[1:]):
        arc.append(arc[-1]+(body.points[b[6]]-body.points[a[6]]).length)
    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        for j in range(1,len(a)):
            key = BLACK if j<4 or j>=13 else SHADOW if j in (4,12) else GRIP
            uv = None
            if j in (3,8):
                key = 'hem' if j==8 else 'tack'
                s,t = arc[i]/arc[-1],arc[i+1]/arc[-1]
                uv = [(0,s),(1,s),(1,t),(0,t)]
            body.face([a[j-1],a[j],b[j],b[j-1]],key,uv)
    flat(body,rows[-1],BLACK)
    flat(body,rows[0],BLACK)
    return rows


def front_brow(cowl, side, half, edge):
    path = [(side*x,z) for x,z in half[:-1]]+[(side*419,-220.3)]
    brow_edge(cowl,path,edge,front=True)
    # The rolled ends alongside the ASG-31 cassette drop below the camera
    # foot, turn inboard under it, then butt into the sight control head.
    # Maintain a visible groove between the trim and the metal cassette.
    coords = ((122,-82,0,608),(120,-83,0,610),(118.4,-85,0,614),
              (118.4,-91,0,619),(118.4,-98,0,635),
              (118.1,-101,12,648),(117.4,-103.5,30,657),
              (116,-105.3,55,661),(113,-106,76,662),
              (108,-106.2,90,662),(97,-106.3,90,658),
              (90,-106.8,90,653),(83,-108,90,647),(76,-109.4,90,644))
    section = []
    for x,z,theta,y in coords:
        u,v = cos(radians(theta)),-sin(radians(theta))
        section.append([(side*(x+d*u),y+t,z+d*v) for d,t in
                        ((0,33),(0,4),(.7,1.7),(2,0),(4.8,0),
                         (7,1.6),(8,3.6),(8,33))])
    cowl.loft(section,GRIP)
    # A folded black return carries the cheek back to the main casting.
    cowl.plate(0,side*119,side*122.5,[(612,-88),(612,-102),
                (696,-102),(701,-99),(706,-84),(625,-83)],BLACK)
    # The camera bridge is narrower than the cassette at the lower edge.
    # Carry the inboard ends against a stepped metal bracket under the base.
    cowl.plate(1,635,679,[(side*x,z) for x,z in
               ((66,-104.8),(82,-104.8),(82,-114),(80,-119),
                (75,-121),(70,-120),(66,-116))],SHADOW)
    cowl.flush_screw((side*74.5,635,-113.6),1,-1,3.6)
    brow_shoe(cowl,side)


def pressed_return(body,rows):
    """Form the aft coaming down to its straight, folded lower edge.

    Carry every station on the padded lip and the curved shoulders.
    A constant-height return need not inherit all the shoulder stations.
    Join the courses explicitly to avoid any T junction at the bends.
    """
    last=len(rows)-1
    ids=[]
    for j in range(10):
        knots=[]
        for i,row in enumerate(rows):
            x,y,z=row[j]
            if i not in (0,last) and j:
                # The underside has no curvature across the entire
                # installation. Keep intermediate support every 6 spans.
                if j in (7,8):
                    assert (y,z) in ((1044,-267),(718,-268))
                    if i%6:
                        continue
                elif abs(x)<76 and x not in (-31,0,31):
                    assert rows[i-1][j][1:]==row[j][1:]==rows[i+1][j][1:]
                    continue
            knots.append(i)
        ids.append(dict(zip(knots,body.ring(rows[i][j] for i in knots))))
    for j,(left,right) in enumerate(zip(ids,ids[1:])):
        a=b=0
        for k in sorted(left.keys()|right.keys())[1:]:
            # Same UV strip and winding as the longitudinal loft. One
            # triangle where only one side needs another station.
            path=[(j,a),(j+1,b)]
            if k in right:
                b=k
                path.append((j+1,b))
            if k in left:
                a=k
                path.append((j,a))
            body.face([ids[h][i] for h,i in path],BLACK,[(h/9,i/last) for h,i in path])
    body.face([s[0] for s in ids[::-1]],BLACK)
    body.face([s[last] for s in ids],BLACK)
    return list(ids[0].values())


def aft_brow(s):
    body = Batch(s,'Glareshield_'+s.suffix)
    half = panel_arch(tandem=True,rear=True)[:-2]+[(421,-220)]
    path = [(-x,z) for x,z in reversed(half)]
    path += [(x,-96.5) for x in (-76,-62,-56,-31,-18,0,18,31,56,62,76)]
    path += half
    rows = []
    for x,z in path:
        # Radius the far edge into the windblast deck. A slight lateral
        # crown drains the tray either side of the centered indexer shoe.
        h = -176+(z+84)*.39
        rows.append([(x,y,t) for y,t in ((704,z-1),(726,z-1.8),
            (825,.76*z+.24*h),(999,h+4),(1031,h),(1038,h-3),
            (1044,h-10),(1044,-267),(718,-268),(718,z-10))])
    lip = pressed_return(body,rows)
    brow_edge(body,path,lip,front=False)
    # One inset channel for the centrally mounted angle-of-attack indexer.
    body.plate(1,659,694.4,[(-21,-97),(-19,-93.5),(-15,-93),
        (15,-93),(19,-93.5),(21,-97),(21,-99.5),(-21,-99.5)],SHADOW)
    # Left and right service-panel seams follow the actual ruled skin.
    # The run just ahead of the repeater pivots out to clear its housing.
    def deck_z(x,y):
        j = next(k for k,p in enumerate(path) if p[0]>=x)
        a,b = path[j-1],path[j]
        u = (x-a[0])/(b[0]-a[0])
        z = a[1]*(1-u)+b[1]*u
        h = -176+(z+84)*.39
        return {726:z-1.8,825:.76*z+.24*h,999:h+4}[y]
    for sign,mid in ((-1,124),(1,174)):
        strip(body,[[(x,y,deck_z(x,y)+.42) for x in (sign*(mid-4),sign*(mid+4))]
                     for y in (726,825,999)],'tack',return_to=(0,0,-.76))
        def shoe(y,x):
            # Keep the fillet inside the flat at the bed, even at the
            # taper where the upright and the end of the flat converge.
            # A constant 5 mm lap twisted the underside across itself.
            flash=min(5.,.82+.52*(424.-x))
            return [(sign*u,y,h) for u,h in (
                (x,-224),(x+1,-220.5),(min(x+3,426.5),-218.5),(427,-218.5),
                (432,-220),(435,-224),(435,-235.8),(425,-236),
                (x+flash,-233.8),(x+1,-229))]
        body.loft([shoe(y,x) for y,x in ((601,424),(614,421),(630,414),
                   (646,407),(671,404),(690,405),(703,410),(733,416),
                   (966,420),(1039,422))],BLACK)
        body.plate(0,sign*420,sign*436,[(701,-235),(717,-270),
                   (1037,-270),(1037,-229),(733,-229)],BLACK)
        brow_shoe(body,sign)
    return body.emit()


def liner_openings(rear,sign):
    """Local millimetres aft to forward. Liner thickness and radii are fits.

    Item 1 in Fig 1-65 shows two banks per wall. Photos 10 and owner 26,
    Binder's right quarter and the left quarter show the lower rim above
    the console. The thin arch over the switches is separate from the
    pressed relief under the yellow alternate gear handle.
    """
    # aft, forward, sill, crown, start and end of short top land,
    # height of leading and trailing quadrant, position of light
    if sign<0:
        if rear:
            return [(100,245,-494,-368,170,185,53,70,183),
                    (340,546,-476,-310,440,457,72,108,448)]
        return [(105,256,-492,-365,177,195,51,72,187),
                (298,544,-475,-312,431,452,83,125,452)]
    if rear:
        return [(145,304,-492,-376,202,227,65,55,214),
                (541,675,-462,-321,604,622,52,63,612)]
    return [(136,300,-493,-367,204,228,71,62,216),
            (528,677,-470,-315,611,626,56,79,618)]


def console_flood(shell,sign,y,h):
    """Shaded console flood head on the outboard skin. White when lit.

    Fig 1-65 and pp 1-116 to 1-118 establish the locations. The small
    housing and recessed, inclined lens are visual estimates. Use the
    optical tile on the fixed hardware atlas, independent of the torch.
    """
    # The aperture faces down and in. Its surface is behind the eyebrow.
    shell.group = 'console flood'
    def ring(x,z,u,v,w):
        return shell.ring((sign*(x-i*u),y+j*w,h+z+i*v)
                          for i,j in ((-1,-1),(-1,1),(1,1),(1,-1)))
    rim=ring(440.6,-18.,7.9,5.8,14.)
    top=ring(440.6,-8.73,7.9,0.,14.)
    shell.face(top,BLACK)
    for j in (0,2,3):
        shell.face([top[j-1],top[j],rim[j],rim[j-1]],BLACK)
    inner=ring(440.6,-18.,5.91,4.34,11.4)
    lens=ring(441.08,-17.33,5.63,4.13,11.)
    shell.bridge(rim,inner,SHADOW)
    shell.bridge(inner,lens,BLACK)
    shell.face(lens,'optic',[(.19,.33),(.81,.33),(.81,.67),(.19,.67)])
    shell.group = 'liner'


def recess(shell,sign,window):
    a,b,sill,crown,lo,hi,front,aft,lamp = window
    # Two independent tangent quadrants. A small draw gives a real
    # sheet edge and a narrow return, even at grazing incidence.
    curve=[(b,sill)]
    for j in range(7):
        t=j*pi/12
        curve.append((hi+(b-hi)*cos(t),crown-front*(1-sin(t))))
    for j in range(7):
        t=j*pi/12
        curve.append((lo-(lo-a)*sin(t),crown-aft*(1-cos(t))))
    curve.append((a,sill))
    def section(x,draw):
        return [(sign*x, y+draw*(1-2*(y-a)/(b-a)),
                 z-draw*(z-sill)/(crown-sill)) for y,z in curve]
    rows = [section(435,0.),section(436.5,1.71),section(448.5,4.56)]
    yz=np.asarray(rows)[:,:,1:]
    for outer,inner in zip(yz,yz[1:]):
        quads=np.stack((outer[:-1],outer[1:],inner[1:],inner[:-1]))
        edges=np.roll(quads,-1,axis=0)-quads
        after=np.roll(edges,-1,axis=0)
        turn=edges[:,:,0]*after[:,:,1]-edges[:,:,1]*after[:,:,0]
        assert turn.min()>8.,(sign,a,b,turn.min())
    rings=shell.loft(rows,GRAY,cap=False,closed=False)
    first,last=rings[0],rings[-1]
    back=last+shell.ring([(sign*448.5,a+4.56,-511),(sign*448.5,b-4.56,-511)])
    # The backing continues below the opening behind its straight sill.
    # Keep the backing independent from the Z=-511 console joint.
    flat(shell,back,'pocket',[((shell.points[i].y-a)/(b-a),
             (shell.points[i].z+511)/(crown+511)) for i in back])
    floor=[r[0] for r in rings]+[r[-1] for r in reversed(rings)]
    flat(shell,floor,'pocket_edge')
    flat(shell,[first[-1],first[0],*shell.ring([(sign*435,b,-511),
                                               (sign*435,a,-511)])],GRAY)
    console_flood(shell,sign,lamp,crown)
    return [(b,-511),*curve,(a,-511)]


def gear_relief(shell):
    """Broad, painted pressing under LG DOWN. No open cut edge here."""
    sill,top=-477.,-307.
    outer=[(683,sill),(684,-411),(685,-336),(680,-318),
           (669,-310),(658,top),(621,top),(600,-312),
           (588,-323),(577,-351),(567,-396),(565,-449),
           (566,-468),(569,sill)]
    def draw(x,dx,dz):
        return [(-x,y+dx*(1-2*(y-565)/120),z-dz*(z-sill)/(top-sill))
                for y,z in outer]
    # The shallow ramp catches light continuously along its aft side.
    rows=[draw(435,0,0),draw(437.5,5.1,4.1),draw(448.5,15.35,15.9)]
    rings=shell.loft(rows,GRAY,cap=False,closed=False)
    back=rings[-1]+shell.ring([(-448.5,rows[-1][-1][1],-511),
                                (-448.5,rows[-1][0][1],-511)])
    flat(shell,back,GRAY)
    flat(shell,[r[0] for r in rings]+[r[-1] for r in reversed(rings)],GRAY)
    flat(shell,[rings[0][-1],rings[0][0],*shell.ring([(-435,683,-511),
                                                      (-435,569,-511)])],GRAY)
    return [(683,-511),*outer,(569,-511)]


def formed_liner(shell,sign,stop):
    """Thin, folded sill with two backed console lamp bays on each wall."""
    s = shell.s
    shell.group = 'liner'
    start = s.aft+12
    windows=liner_openings(s.seat,sign)
    outline = [(start,-234),(stop,-234),(stop,-505),(stop-6,-511)]
    profiles=[]
    if sign<0 and not s.seat:
        profiles.append(gear_relief(shell))
    for window in reversed(windows):
        profiles.append(recess(shell,sign,window))
    for curve in profiles:
        outline+=curve
    outline.append((start,-511))
    # There is one top sheet at the console joint. None of the cutout
    # ends has a separate, coplanar transverse cap.
    _,rim=shell.loft([[(sign*x,y,z) for y,z in outline] for x in (439,435)],
                     GRAY,cap=False,buried=range(4,len(outline)))
    flat(shell,rim,GRAY)
    shell.loft([[(sign*x,y,z) for x,z in ((448.5,-511),(429.48,-511),
                 (429.11,-511.6),(429.1,-514.1),(434,-516.3))]
                for y in (start,stop-6)],TRIM,cap=False,closed=False)
    # The pad around the bearing runs into the overlapping sill cover.
    if sign>0:
        y,z = (496,-398) if s.seat else (433,-444)
        stamped(shell,0,435,433.1,[(y+d,z+h) for d,h in
                ((-28,-30),(22,-30),(28,-23),(28,19),(20,28),
                 (-18,28),(-29,13))],TRIM)
        for d,h in ((-23,-22),(19,-22),(18,19)):
            shell.flush_screw((433.1,y+d,z+h),0,-1,3.2)
    else:
        # Overlapping sheet above the switch cutout with a shallow
        # return under its two fastening points (10, owner 26).
        stamped(shell,0,-435,-432.8,[(422,-277),(610,-276),(611,-290),
                (581,-303),(570,-318),(559,-326),(548,-328),
                (437,-309),(422,-300)],GRAY)
        for y,z in ((435,-291),(553,-305)):
            shell.flush_screw((-432.8,y,z),0,1,3.9)
    # Continuous upper fold at the panel seam. The attachment heads
    # are on solid sheet, clear of the scallops and the lever seat.
    shell.loft([[(sign*x,y,z) for x,z in ((435,-509.6),(432.3,-509.6),
                  (432.8,-506.6),(435,-504.7))] for y in (-214,stop-12)],
               TRIM,closed=False,cap=False)
    for y in (-203,windows[0][0]-21,windows[0][1]+17,windows[1][0]-15,688):
        shell.flush_screw((sign*435,y,-484),0,-sign,3.5)
    # The cap on the cockpit sill is a folded sheet, with a step down
    # beside the shoulder and a second flange above the forward bay.
    for a,b,h in ((-223,7,-321),(165,326,-310),(513,681,-297)):
        seat = 426.2
        edge = [(a,-270),(a+6,min(-273,h+29)),(a+21,h+23),(a+27,h+20),
                (a+32,h+8),(a+37,h+2),(a+48,h),(b-32,h),
                (b-22,h+3),(b-14,h+12),(b-10,h+22),
                (b-4,-279),(b,-270)]
        # Keep the lower lip inboard of the side liner and seat the top
        # of the pressing under the rail. The lower edge rolls into it.
        shell.loft([[(sign*x,y,z+d) for y,z in edge] for x,d in
                    ((434.5,-.7),(seat+.6,-.7),(seat,1.5))],
                    TRIM,cap=False,closed=False)
        flat(shell,shell.ring([(sign*seat,y,z+1.5) for y,z in edge]),TRIM)
        for y in (a+43,b-34):
            shell.flush_screw((sign*seat,y,h+11),0,-sign,3.4)
    # The shoulder swivel and its fixed wire anchors are part of this land.
    if sign>0:
        from .f2_trim import stow
        stow(shell)


def catch_base(shell, sign):
    """Two cheeks, a radiused receiver and the stationary cross pin."""
    y = 248
    shell.group = 'canopy catch'
    # Recessed clevis under the moving tongue. The outboard wall seats
    # against the longeron. Both turned ends are part of the fixed pin.
    stamped(shell,0,sign*425.2,sign*419,[(y+v,h) for v,h in
            ((-45,-239),(-43,-235.5),(43,-235.5),(46,-239),
             (42,-261),(33,-267),(-33,-267),(-43,-262))],GRAY)
    for direction in (-1,1):
        shell.flush_screw((sign*419,y+direction*35,-251),0,-sign,4)
        shell.plate(1,y+direction*16,y+direction*22,
            [(sign*x,h) for x,h in ((419.3,-261),(405,-260),(399,-253),
              (399,-241),(403,-234),(407,-232),(416,-232),(419.3,-236))],ALLOY)
    shell.turn((sign*407,y,-247),1,[(-16.1,6),(16.1,6)],SHADOW,14,caps=(False,False))
    for direction in (-1,1):
        shell.turn((sign*407,y,-247),1,[(22*direction,6),(23.5*direction,5)],
                   STEEL,8,'screw',caps=(False,True))
    shell.group = 'fixed'


def catch_tongue(lid, sign, y, h):
    """The saddle clears the cross pin and pulls vertically out of the fork."""
    lid.group = 'tongue'
    section = [(414,18),(406,18),(401,15),(400,12),(400,-21),
               (401,-25),(402,-24),(404,-22.5),(407,-21.95),
               (410,-22.5),(412,-24),(413,-25),(414,-23),
               (414,-7),(411,2),(414,6)]
    lid.plate(1,y-11,y+11,[(sign*x,h+z) for x,z in section],TRIM)
    lid.turn((sign*400,y,h+7),0,[(0,6.4),(-sign*2,6.4)],STEEL,10,
             'screw',caps=(False,True))
    lid.group = 'frame'


def brow_shoe(body,sign):
    """Flare the cast foot upward into the end of the leather roll."""
    body.group = 'shoe'
    sections = []
    # Both land on the standard rail. Follow the instructor's lower,
    # straighter shoulder without a tab protruding above the padded rim.
    levels = ((-218,-216,-213,-210,-207,-208,-211) if body.s.seat else
              (-218,-215,-207,-196,-191,-192,-196))
    studs = ((603,416),(622,408),(637,403),(650,398),
             (662,397),(694,398),(701,400))
    for (y,x),h in zip(studs,levels,strict=True):
        sections.append([(sign*u,y,z) for u,z in (
            (x,h),(x+2,h+.6),(x+4,h-1),(max(411,x+4.7),-220),
            (426,-225),(426,-236.2),(423,-236.2),
            (.34*x+.66*423,-233),(x+1,-224),(x-1,-221))])
    body.loft(sections,BLACK)
    body.group = 'shoe land'
    # A returned alloy flange closes the square joint under the black
    # capping. Its projecting toe reaches the panel just above the leg.
    stamped(body,0,sign*426,sign*418.2,
            [(577,-237),(702,-236.7),(702,-268),
             (673,-268),(668,-265),(648,-264),(637,-258),
             (596,-257),(581,-247)],GRAY)
    for y in (604,639,678):
        body.flush_screw((sign*418.2,y,-248),0,-sign,3.5)
    body.group = 'fixed'


def pedal_bay(shell,sign):
    """Rigid pedal well, outboard cable seat and slotted foot bracket.

    The shoe and the eye at the lower end of the cable seat stay fixed.
    The pedal crank turns on the cross shaft independently of the brake.
    """
    x = 176*sign
    shell.group = 'pedal trunk'
    # The panel's exposed lower edge turns into the well. Taper and
    # close the outboard cheek behind the return into the pressure frame.
    shell.loft([[(sign*u,y,z) for u,z in
        ((74.8,-506),(249,-506),(263,-511),(273,-521),(280,-538),
         (282,-595),(297,-595),(297,-499),(74.8,-499))]
        for y in (705,785,923)],SHADOW)
    shell.plate(0,sign*281,sign*293,[(530,-649),(530,-706),(539,-796),
                (562,-842),(914,-842),(926,-811),(926,-544),
                (694,-531),(680,-639)],GRAY)
    # An actual folded rib forms the inner cheek. The diagonal leg braces
    # the link mount, outside the 16° crank and 13° toe envelopes.
    stamped(shell,0,sign*282.5,sign*277,[(563,-646),(680,-643),
          (693,-554),(705,-540),(752,-540),(760,-549),(758,-567),
          (721,-617),(708,-647),(675,-677),(583,-682),(565,-670)],TRIM)
    for y,z in ((589,-663),(687,-646),(720,-555)):
        shell.flush_screw((sign*277,y,z),0,-sign,3.8)
    # The striker at the lower fitting lies just behind the pedal guide.
    # Aim both boots along the instantaneous connector axis, with the
    # lower clamp carried on the floor lug and the upper on the cheek.
    shell.group = 'cable'
    upper = Vector((sign*272,735,-564))
    lower = Vector((sign*272,816,-837))
    direction = (lower-upper).normalized()
    width = Vector((1,0,0))
    normal = width.cross(direction)
    for center,radius in ((upper,10.4),(lower,8)):
        shell.turn(center,0,[(sign*7,radius),(-sign*4,radius),
                   (-sign*5,radius-.9)],TRIM,12 if shell.s.tandem else 14,'screw',caps=(False,True))
    shell.plate(0,sign*268.5,sign*278,
             [(806,-853),(826,-853),(826,-837),(821,-831),(811,-831),(806,-838)],TRIM)
    def span(length,r):
        p = upper+length*direction
        return [p+r*(width*cos(tau*i/8)+normal*sin(tau*i/8)) for i in range(8)]
    shell.loft([span(6,1.65),span((lower-upper).length-4,1.65)],STEEL,cap=False)
    # Swaged eyes and the cylindrical adjuster on the stationary cable.
    for start,end in ((7,19),(121,177),(262,277)):
        shell.loft([span(start,3.4),span(start+2,5.1),span(end-2,5.1),
                    span(end,3.4)],ALLOY)
    # Form the short pressed lip round the bearing pad under the roller.
    shell.group = 'heel return'
    shell.loft([[(x+u,771+v,z) for u,v in rounded_outline(43+r,32+r,r,3)]
                for z,r in ((-849.15,16),(-847.7,14),(-849,12))],TRIM,cap=False)
    # A stationary flange extends from the fixed lug along each edge of
    # the opening and stops short of the console. No centre-floor caps.
    stamped(shell,2,-857.1,-853,
            [(sign*u,y) for u,y in ((265,552),(273,541),(286,541),
               (291,558),(291,868),(282,877),(265,877))],SHADOW)
    for y in (558,702,855):
        shell.flush_screw((sign*272,y,-853),2,1,3.75)
    shell.group = 'fixed'


def crank_arm(crank,sign):
    """Webbed bellcrank on the outboard side of each rudder bar."""
    crank.group = 'outboard crank'
    # Turn the quadrant with the lower journal. The inner reinforcing rib
    # lands on the curved end of the casting at the toe pivot.
    def yz(a,r):
        return (PEDAL+r*sin(radians(a)),-819+r*cos(radians(a)))
    # A broad cast cheek and its relieved, darkened central web.
    outline = [(PEDAL+8,-740),(PEDAL+3,-735),(PEDAL-6,-736),
               yz(-28,56),yz(-49,46),yz(-67,38),yz(-79,25),
               yz(-87,12),(PEDAL-11,-823),(PEDAL+6,-820)]
    crank.plate(0,sign*259,sign*263.5,outline,TRIM)
    stamped(crank,0,sign*259.1,sign*258.5,
            [yz(-12,59),yz(-33,46),yz(-56,35),
             yz(-65,23),yz(-38,20),yz(-11,28)],SHADOW)
    crank.turn((sign*261,PEDAL-25,-792),0,[(sign*3,5.4),(-sign*4,5.4)],
               STEEL,10,'screw')
    crank.group = 'toe bearing'


def rack_support(body):
    """Fastened plinth, shear webs, lower kick plate and backed radio wells."""
    body.group = 'rack foot'
    from .front_consoles_pedestal import F2_RACK_ADVANCE_MM as run
    # Pressure skirt seats on the boot face at Y 505.5 + run. Its recessed
    # centre is removable without releasing the folded floor angles.
    outline = [(u,-799+v) for u,v in rounded_outline(58,41,8,2)]
    stamped(body,1,run+505.8,run+504.6,outline,SHADOW)
    plate = [(u,-799+v) for u,v in rounded_outline(55.5,38.5,6.5,2)]
    stamped(body,1,run+504.65,run+503.1,plate,GRAY,'sheet')
    for sign in (-1,1):
        for z in (-827,-771):
            body.flush_screw((sign*46,run+503.1,z),1,-1,3.25)
        body.plate(0,sign*62.5,sign*71.5,
                [(run+y,z) for y,z in ((508,-752),(535,-752),(537,-850),(496,-850),
                 (496,-840),(501,-833),(501,-767))],TRIM)
        # Returned rail cheeks and a continuous lap joint on the skirt.
        stamped(body,0,sign*71,sign*74,[(run+y,z) for y,z in ((525,-827),(538,-674),
                (551,-661),(679,-661),(690,-671),(690,-828),
                (681,-837),(537,-837))],TRIM,'sheet')
        for y,z in ((542,-821),(556,-677),(674,-821),(674,-677)):
            body.flush_screw((sign*74,run+y,z),0,-sign,3.6)
        body.group = 'well'
        # Rolled flange under the carrier with an arc instead of a
        # rectangular corner. It joins the rack and sidewall at both ends.
        shape = [(75,-511.8),(237,-511.8),(254,-514),(266,-521),(273,-533),
                 (276,-544),(276,-602),(283,-604),(286,-595),(286,-511),
                 (252,-504),(75,-504)]
        body.plate(1,684,702,[(sign*x,z) for x,z in shape],GRAY)
        for x,z in ((88,-508),(246,-508),(280,-566)):
            body.flush_screw((sign*x,684,z),1,-1,2.7)
        # The lower edge returns into the continuous console rail.
        body.group = 'rack foot'
    body.group = 'fixed'


def rail_clamps(aft,fore,sign,stations,split,delta,rake,land):
    """Separate pressure beads and end shoes on the two moving frames."""
    aft.group = fore.group = 'seal retainer'
    data = [*stations[1:-1],(551.5,-218)]
    for key,profile in (
            (RUBBER,((413.6,4.1),(411.7,4.3),(410.8,5.5),
                     (411,7.3),(412,8.4),(413.6,8.4))),
            (BLACK,((413.5,18.2),(410.4,18.5),(409.7,19.5),
                    (409.7,21.3),(411.2,23.1),(414,24.8),(417,26.7)))):
        aft.loft([[(sign*x,-1734.6-delta-rake(-88+z),-88+z) for x,z in profile],
                  [(sign*x,split(-88+z)-.21,-88+z) for x,z in profile]],key,closed=False)
        fore.loft([[(sign*x,split(-88+z)+land(-88+z)+.21,-88+z) for x,z in profile]]+
                  [[(sign*x,y,h+z) for x,z in profile] for y,h in data],key,closed=False)
    # The inboard angle irons sit across the inner lip. A thickened
    # haunch takes the force from the angled hoop to each rail, with one
    # through bolt at the bend and two screws in the horizontal leg.
    for y,h,direction in ((-1720,-88,1),(-865,-88,-1),(540,-218,-1)):
        lid = fore if y>0 else aft
        start = len(lid.points)
        lid.group = 'bow shoe'
        stamped(lid,0,sign*413.4,sign*406.8,[(y+direction*u,h+dz) for u,dz in
                ((-6,8),(-2,6),(47,6),(53,8),(56,12),(54,15),
                 (51,17),(32,18),(22,21),(14,27),(5,32),(-6,30))],TRIM)
        for u in (22,46):
            lid.flush_screw((sign*406.8,y+direction*u,h+12.5),0,-sign,3.65)
        rows = []
        for z,x,deep,r in ((7,406,415,7.5),(20,403.3,415,9.7),
                           (27,401.6,417,9.3),(39,399.5,415,8),
                           (53,396.6,410,6.7),(68,393.7,404,5.6)):
            rows.append([(sign*u,y+v,h+z) for u,v in
                    ((x+1.7,-r),(x,-r+1.7),(x,r-1.7),(x+1.7,r),
                     (deep,r),(deep,-r))])
        lid.loft(rows,BLACK)
        lid.turn((sign*405,y,h+28),0,[(0,7),(-sign*5,7),(-sign*6.2,6)],
                 TRIM,14,'screw',caps=(False,True))
        if y==-1720:
            for v in lid.points[start:]:
                v.y -= delta+rake(v.z)
    aft.group = fore.group = 'frame'


def hinge_casting(lid,bed,pins,sign):
    """Slotted return on the original outboard shaft, inboard upper arm."""
    lid.group = bed.group = 'hinge'
    pivot = (sign*435,-1833,-218)
    # Leave room below the aft sill and turn inboard through the access
    # cavity before rising past the aft side of the service shelf.
    outside = ((-1843,-210),(-1823,-210),(-1815,-170),(-1816,-151),
               (-1821,-146),(-1839,-147),(-1845,-157),(-1847,-185))
    inside = ((-1835,-193),(-1829,-193),(-1825,-170),(-1827,-163),
              (-1829,-161),(-1834,-162),(-1836,-168),(-1838,-185))
    def web(a,b,out,hole):
        rims = []
        for x,shape in ((a,out),(b,out),(b,hole),(a,hole)):
            rims.append(lid.ring((sign*x,y,z) for y,z in shape))
        for i,key in enumerate((GRAY,GRAY,TRIM,SHADOW)):
            lid.bridge(rims[i-1],rims[i],key)
    web(427,442,outside,inside)
    journal = lid.turn(pivot,0,[(-9,7.5),(-9,14),(9,14),(9,7.5)],TRIM,20,caps=(False,False))
    lid.bridge(journal[-1],journal[0],SHADOW)
    # Short transverse torque link, a real cast shoulder at each end.
    lid.plate(0,sign*373,sign*439,[(-1841,-152),(-1838,-158),
              (-1826,-158),(-1820,-153),(-1820,-143),(-1826,-139),
              (-1836,-139),(-1841,-142)],GRAY)
    lid.flush_screw((sign*442,-1830,-153),0,sign,4.1)
    upper = ((-1839,-149),(-1818,-148),(-1805,-107),(-1793,-68),
             (-1736,6),(-1730,27),(-1737,36),(-1750,35),
             (-1762,21),(-1813,-54),(-1822,-72),(-1836,-121))
    opening = ((-1808,-65),(-1804,-64),(-1799,-59),(-1790,-47),
               (-1757,-4),(-1754,5),(-1757,8),(-1761,7),
               (-1768,-1),(-1803,-51),(-1808,-58),(-1809,-62))
    web(374,387.4,upper,opening)
    bed.plate(0,sign*409,sign*425,
              [(-1850,-232),(-1780,-256),(-1780,-184),
               (-1826,-201),(-1846,-205),(-1850,-211)],GRAY)
    # The foot continues into the fixed frame. No separate hydraulic
    # cylinder or speculative powered actuator on the manually raised lid.
    bed.plate(0,sign*418,sign*430,[(-1812,-203),(-1801,-188),
              (-1784,-183),(-1784,-253),(-1804,-245),(-1812,-235)],TRIM)
    for z in (-203,-233):
        bed.flush_screw((sign*430,-1803,z),0,sign,4.15)
    pins.turn(pivot,0,[(-25*sign,7),(25*sign,7)],STEEL,16)
    pins.turn(pivot,0,[(9.25*sign,11.5),(12*sign,11.5)],SHADOW,16)
    pins.turn(pivot,0,[(12.1*sign,10),(21*sign,10),(22.5*sign,9)],
              ALLOY,6,caps=(False,True))
    lid.group = 'frame'


def toe_casting(toe,x,rows):
    """Single web and splayed cheeks with a continuous rolled heel."""
    profiles = []
    for h,dy,w in rows:
        rim = 9+16*sin(pi*h/148)
        # Cast-in draft on both faces of each flange. Preserve the width at
        # the root and the contact face. Taper into a rounded lip. A parallel
        # wall here collapses to a subpixel sliver at glancing angles.
        inner = w-1+(rim-2)*tan(radians(1.5))
        outer = w+4-(rim+3)*tan(radians(2.5))
        assert outer-inner>3
        cheek = [(w-1,0),(inner,2-rim),(w+1,-rim),(outer,3-rim),(w+4,6)]
        section = [(1-w,0)]+cheek+[(-u,d) for u,d in reversed(cheek[1:])]
        # The heel return rolls into the *outside* of the 22 mm
        # sleeve, short of its through-bore even under the cheeks.
        def wall(d):
            return dy+d if h else -9.95+min(0,d)+max(0,d)*.228
        profiles.append([(x+u,PEDAL+wall(d),-741+h) for u,d in section])
    first = len(toe.faces)
    toe.loft(profiles,TRIM)
    for i,((h0,_,_),(h1,_,_)) in enumerate(zip(rows,rows[1:])):
        toe.props[first+10*i+1] = ('fin',[(0,h0/148),(1,h0/148),
                                          (1,h1/148),(0,h1/148)],'fixed')
    for section,width,key in (
            (((17,145),(14,146),(14,148),(17,150),(23,150),(23,146)),60.5,TRIM),
            (((-11,4),(-15,6),(-16,9),(-15,12),(-11,14),(-9,8)),67.9,ALLOY)):
        first=len(toe.faces)
        toe.plate(0,x-width,x+width,[(PEDAL+d,-741+h) for d,h in section],key)
        if key==ALLOY:
            # Parameterise the rolled aluminium lip along the actual
            # bend. The polished strip follows the contacting boot.
            samples=(.003,.029,.048,.067,.094)
            for i,(a,b) in enumerate(zip(samples,samples[1:]),1):
                toe.props[first+i]=('fin',[(0,a),(0,b),(1,b),(1,a)],'fixed')


def windblast(bed):
    """Folded transverse sill under the headbox. Retain its flanking shelf webs."""
    bed.group = 'divider'
    bed.plate(0,-386,386,[(-370,-97.3),(-365,-95),(-361,-95),
              (-359,-97.5),(-359,-101),(-362,-103.5),(-362,-116),
              (-365,-119),(-368.6,-119)],BLACK)
    strip(bed,[[(x,-361.65,z) for z in (-104,-116)] for x in
          (-373,0,373)],'land',return_to=(0,-.65,0))
    for sign in (-1,1):
        foot = [(379,-66),(385,-65),(389,-73),(390,-91),(395,-104),
                (395,-118),(388,-127),(353,-123),(337,-117),(336,-105),
                (341,-101),(365,-100),(375,-96),(377,-88)]
        stamped(bed,1,-368.15,-356.8,[(sign*x,z) for x,z in foot],SHADOW)
        for x,z in ((382.6,-80),(346,-110),(382,-112)):
            bed.flush_screw((sign*x,-356.8,z),1,1,3.6)
        # Form the removable dark access skin and reinforce its outboard
        # edge. The generous lower radius lands on the fixed diaphragm.
        edge = [(144,-132),(151,-127),(313,-127),(326,-131),(334,-141),
                (352,-187),(351,-200),(341,-207),(155,-207),(144,-201)]
        stamped(bed,1,-368.2,-365,[(sign*x,z) for x,z in edge],RUBBER)
        inset = [(149,-135),(154,-131),(311,-131),(321,-134),(330,-143),
                 (348,-187),(347,-197),(338,-203),(157,-203),(149,-199)]
        stamped(bed,1,-365.2,-363.9,[(sign*x,z) for x,z in inset],SHADOW)
        for x,z in ((163,-138),(309,-139),(164,-196),(334,-195)):
            bed.flush_screw((sign*x,-363.9,z),1,1,3.65)
        # Channel section in elevation picks up the frame shoe and the
        # underlying pressure member at the two ends of the web.
        wedge = []
        for z,x,y in ((-120,354,-362),(-129,359,-355),
                      (-185,380,-351),(-216,382,-361),(-221,382,-366)):
            wedge.append([(sign*(x+dx),v,z) for dx,v in
                          ((-17,-368.3),(-8,y),(10,y),(29,-368.3))])
        bed.loft(wedge,GRAY,closed=False,buried=(1,))
        strip(bed,[[row[1],row[2]] for row in wedge],'land')
    bed.group = 'fixed'


def tail_frame(lid,bed):
    """Aft pressure return. Maintain distinct fixed and lifting sections.

    The transverse toe and the perforated cheeks belong to the moving
    diaphragm. Both leads have their two ends on the same rigid piece.
    Nothing bridges the pressure split or sweeps through the seat rail.
    """
    lid.group = bed.group = 'deck return'
    lid.plate(0,-387,387,[(-1730.9,-89.5),(-1722,-89.5),(-1720,-87.5),
             (-1720,-76),(-1725,-72),(-1730.9,-72)],TRIM)
    bed.plate(0,-384,384,[(-1730.9,-95.5),(-1726,-96),(-1724,-99),
             (-1724,-105),(-1727,-111),(-1730.9,-112)],SHADOW)
    # A deep, stepped curved doubler just inside the arch. Its dark outer
    # shoulder gives the return a continuous witness line in grazing light.
    rows = []
    for i in range(29):
        a = pi*i/28
        rows.append([(w*cos(a),-1727,-82+h*sin(a)) for w,h in
                     ((392,325),(374,307))])
    strip(lid,rows,'land',return_to=(0,-4,0))
    for sign in (-1,1):
        # The load spreads out above the pin into the arch doubler, and
        # down to the lower crosspiece. The window opens into the depth
        # between this cheek and the unbroken pressure diaphragm.
        cheek = [(195,79),(187,163),(192,176),(202,181),(225,181),
                 (234,173),(250,102),(267,61),(260,40),(221,40)]
        stamped(lid,1,-1730.8,-1721.6,[(sign*x,z) for x,z in cheek],TRIM)
        lid.flush_screw((sign*202,-1721.6,165),1,1,4.2)
        def ring(y,r):
            for i in range(20):
                c,s = cos(tau*i/20),sin(tau*i/20)
                dx,dz = (r*c,r*s) if r else (51*c-34*s,81*s)
                yield (sign*(278+dx),y,6+dz)
        first = len(lid.props)
        rims = lid.loft([ring(-1730.9,0),ring(-1716,0),ring(-1716,26),
                         ring(-1718,24),ring(-1730.35,24)],GRAY,cap=False)
        for i in range(first+60,first+80):
            lid.props[i] = (SHADOW,lid.props[i][1],lid.group)
        flat(lid,rims[-1],RUBBER)
        # A short flanged link rises above the cheek and seats against
        # its upper strap. The end cap turns in to expose the washer
        # and the flats of the journal retainer inside the rim.
        link = [(207,139),(211,146),(225,148),(235,142),(238,124),
                (241,112),(266,65),(267,54),(262,44),(250,39),
                (241,39),(232,44),(227,54),(222,104),(219,119)]
        stamped(lid,1,-1722,-1712.4,[(sign*x,z) for x,z in link],TRIM)
        rib = [(222,129),(227,132),(233,126),(236,110),(253,76),
               (243,73),(235,77),(230,91),(228,107)]
        stamped(lid,1,-1712.6,-1709.2,[(sign*x,z) for x,z in rib],GRAY)
        lid.flush_screw((sign*218,-1712.4,137),1,1,4.2)
        centre = (sign*247,-1712.5,58)
        lid.turn(centre,1,[(0,16),(4.5,16),(5.5,14.6),(5.5,10.9),
                 (2.5,10.9)],TRIM,16,SHADOW,caps=(False,True),bands={2:ALLOY,3:SHADOW})
        lid.turn(centre,1,[(2.3,8.4),(7.6,8.4),(8.6,7.4)],STEEL,6,
                 caps=(False,True))
        lid.flush_screw((sign*306,-1716,-56),1,1,4.3)
        # Folded gusset at the base carries the flange out to the rail.
        edge = [(306,-68),(318,-72),(380,-69),(385,-61),(378,-48),
                (356,-43),(346,-32),(335,-24),(321,-23)]
        stamped(lid,1,-1730.8,-1721.2,[(sign*x,z) for x,z in edge],TRIM)
        for x,z in ((347,-52),(372,-61)):
            lid.flush_screw((sign*x,-1721.2,z),1,1,4.1)
        # Keep the transverse upper toe fasteners off the reliefs.
        for x in (169,234,353):
            lid.flush_screw((sign*x,-1720,-83),1,1,3.8)
        stamped(bed,1,-1731.4,-1726.2,[(sign*x,z) for x,z in (
                (193,-110),(363,-110),(379,-114),(381,-146),
                (355,-165),(216,-172),(193,-164))],TRIM)
        for x,z in ((205,-119),(362,-124),(218,-163)):
            bed.flush_screw((sign*x,-1726.2,z),1,1,3.7)
    # An insulated lead follows the left cheek. Both ferrules are pressed
    # into this moving diaphragm. The metal clamp is seated on a standoff.
    for x,z in ((-157,119),(-203,-45)):
        lid.turn((x,-1730.8,z),1,[(0,11),(6,11),(8,8)],TRIM,12,
                 caps=(False,True))
    conduit(lid,[(-157,-1724,119),(-157,-1716,119),(-157,-1710,114),
            (-155,-1708,105),(-155,-1708,77),(-155,-1708,25),
            (-162,-1708,-4),(-179,-1708,-29),(-197,-1710,-43),
            (-203,-1716,-45),(-203,-1725,-45)],4.8,RUBBER)
    lid.plate(2,49,59,[(-160,-1731),(-150,-1731),(-150,-1707),
              (-153,-1702),(-158,-1702),(-161,-1706)],ALLOY)
    # A second service return is clipped to the stationary starboard base.
    for x in (229,344):
        bed.turn((x,-1727,-140),1,[(0,11),(6,11),(7.8,8)],SHADOW,12,
                 caps=(False,True))
    conduit(bed,[(229,-1720,-140),(229,-1714,-140),(235,-1708,-140),
            (244,-1706,-140),(329,-1706,-140),(338,-1708,-140),
            (344,-1714,-140),(344,-1720,-140)],4.5,BLACK)
    bed.plate(0,289,298,[(-1727,-146),(-1706,-146),(-1700,-143),
              (-1700,-138),(-1705,-134),(-1727,-134)],ALLOY)
    lid.group = 'frame'
    bed.group = 'fixed'


def heel_uv(shell,x,top,half,wide,ppm,span):
    """Vary the contact path, leaving the flanges and pressed lip registered.

    Two small UV fans steer the central wear inboard on one pan and
    outboard on the other. The seam shares the same physical vertices,
    and both edge rivet rows keep their original texel pitch.
    """
    split = shell.ring((x+u,508,-849) for u in (-32,32))
    for island,indices in ((0,[*range(half+1,len(top)),0]),(1,range(half+2))):
        direction = 2*island-1
        edge = [top[i] for i in indices]
        a,b = split[::direction]
        c,d = shell.ring((x+u*direction,508+direction*201,-849) for u in (32,-32))
        h, = shell.ring([(x,508+direction*101,-849)])
        def uv(i):
            p = shell.points[i]
            u,v = p.x-x,p.y-508
            if i==h:
                u += -6 if x>0 else 4
                v += 21 if x>0 else -25
            if x>0:
                u = -u
            px = (island+.5)*wide/2+u*ppm
            return ((px-9)/(wide-18),v/span+1-island)
        paths = [[b,edge[0],edge[1],c],[c,*edge[1:-1],d],[d,edge[-2],edge[-1],a]]
        paths.extend(([a,b,h],[b,c,h],[c,d,h],[d,a,h]))
        for face in paths:
            flat(shell,face,'floor',[uv(i) for i in face])
