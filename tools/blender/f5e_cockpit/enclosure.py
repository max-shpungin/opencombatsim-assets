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


def conduit(body, path, radius, key, count=8):
    """Clamped leads with tangent-matched bends and square end cuts."""
    pts = [Vector(v) for v in path]
    rows = []
    for i,p in enumerate(pts):
        d = (pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
        u = d.orthogonal().normalized() if not i else (u-d*u.dot(d)).normalized()
        v = d.cross(u)
        rows.append([p+radius*(u*cos(j*tau/count)+v*sin(j*tau/count)) for j in range(count)])
    body.loft(rows,key,cap=False)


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
    coords = ((122,-79,0,608),(120,-81,0,610),(118.4,-85,0,614),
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


def aft_brow(s):
    body = Batch(s,'Glareshield_'+s.suffix)
    half = panel_arch()[:-2]+[(421,-220)]
    path = [(-x,z) for x,z in reversed(half)]
    path += [(x,-84) for x in (-76,-62,-56,-31,-18,0,18,31,56,62,76)]
    path += half
    rows = []
    for x,z in path:
        # Radius the far edge into the windblast deck. A slight lateral
        # crown drains the tray either side of the centered indexer shoe.
        h = -176+(z+84)*.39
        rows.append([(x,y,t) for y,t in ((704,z-1),(726,z-1.8),
            (825,.76*z+.24*h),(999,h+4),(1031,h),(1038,h-3),
            (1044,h-10),(1044,-267),(718,-268),(718,z-10))])
    deck = body.loft(rows,BLACK,closed=False,cap=True)
    brow_edge(body,path,[r[0] for r in deck],front=False)
    # One inset channel for the centrally mounted angle-of-attack indexer.
    body.plate(1,659,694.4,[(-21,-84.5),(-19,-81),(-15,-80.5),
        (15,-80.5),(19,-81),(21,-84.5),(21,-87),(-21,-87)],SHADOW)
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
            return [(sign*u,y,h) for u,h in (
                (x,-224),(x+1,-220.5),(min(x+3,426.5),-218.5),(427,-218.5),
                (432,-220),(435,-224),(435,-235.8),(425,-236),
                (x+5,-233.8),(x+1,-229))]
        body.loft([shoe(y,x) for y,x in ((601,424),(614,421),(630,414),
                   (646,407),(671,404),(690,405),(703,410),(733,416),
                   (966,420),(1039,422))],BLACK)
        body.plate(0,sign*420,sign*436,[(701,-235),(717,-270),
                   (1037,-270),(1037,-229),(733,-229)],BLACK)
        brow_shoe(body,sign)
    return body.emit()


def formed_liner(shell,sign,stop):
    """Two real open-bottom recesses and the folded console reveal.

    The outer tub remains uninterrupted. Return the rim of each opening
    to a recessed, shadowed back, separate from the exposed console rail.
    """
    s = shell.s
    shell.group = 'liner'
    start = s.aft+12
    # Curved inner edge, top first. The port rebate clears the quadrant
    # and its guide. The starboard pressing clears the regulator knobs.
    windows = [(80 if sign>0 else 105,254 if sign<0 else 233,
                -376 if sign<0 else -359), (529,668,-312 if sign<0 else -317)]
    outline = [(start,-234),(stop,-234),(stop,-505),(stop-6,-511)]
    for a,b,h in windows[::-1]:
        corners = [(b,-511),(b-2,-476),(b-6,h-48),(b-9,h-31),
                   (b-15,h-17),(b-24,h-7),(b-37,h-1),
                   (a+40,h),(a+24,h-4),(a+13,h-13),
                   (a+6,h-28),(a+2,h-55),(a,-511)]
        outline += corners
        # The service pocket goes behind the liner. A shaped return
        # follows the scallop and runs back into a solid lower shelf.
        stamped(shell,0,sign*449.1,sign*448.5,
                [(a-2,-513),(b+2,-513),(b+2,h+3),(a-2,h+3)],SHADOW)
        edge = []
        for y,z in corners:
            side = -1 if y>(a+b)/2 else 1
            rise = min(1,max(0,(z-h+48)/42))
            edge.append([(sign*x,y+side*d*(1-rise),z-d*rise) for x,d in
                         ((435.1,-2.2),(429.5,-1.3),(428.2,.3),
                          (429.5,2),(448.6,3.1))])
        shell.loft(edge,GRAY,cap=False,closed=False)
        # Folded rear flange and an exposed, fastened stiffener inside.
        # Anchor the closing shelf to the outer wall, behind the deck.
        shell.block((sign*439,(a+b)/2,-510.9),(20,b-a,3.8),TRIM)
        ridge = [(b-29,-509.5),(b-33,h-33),(b-41,h-2)]
        shell.loft([[(sign*x,y+d,z) for x,d in
                     ((448.7,-12),(437,-9),(437,9),(448.7,12))]
                    for y,z in ridge],TRIM,closed=False,buried=(1,))
        strip(shell,[[(sign*437,y+d,z) for d in (-9,9)] for y,z in ridge],'land')
        # A joggled diagonal tie ends under the channel. The two visible
        # rivets seat on the flared lower and upper pads.
        stamped(shell,0,sign*448.7,sign*442.3,
                [(a+17,-509.7),(a+18,-487),(b-55,h-55),(b-47,h-38),
                 (b-37,h-38),(b-37,h-66),(a+36,-493),(a+36,-509.7)],TRIM)
        for y,z in ((a+27,-498),(b-46,h-55)):
            shell.flush_screw((sign*442.3,y,z),0,-sign,3.6)
    outline.append((start,-511))
    stamped(shell,0,sign*439,sign*435,outline,GRAY)
    # The pad around the bearing runs into the overlapping sill cover.
    # Different extents keep the two operating arms and placards clear.
    if sign>0:
        y,z = (496,-398) if s.seat else (433,-444)
        stamped(shell,0,435,433.1,[(y+d,z+h) for d,h in
                ((-28,-30),(22,-30),(28,-23),(28,19),(20,28),
                 (-18,28),(-29,13))],TRIM)
        for d,h in ((-23,-22),(19,-22),(18,19)):
            shell.flush_screw((433.1,y+d,z+h),0,-1,3.2)
    else:
        # Raised sheet behind the alternate release area, clear of
        # the outboard end of the throttle housing.
        stamped(shell,0,-435,-431.3,[(302,-283),(506,-281),(514,-295),
                (503,-336),(486,-346),(402,-343),(388,-348),
                (374,-372),(348,-384),(312,-384),(301,-378)],GRAY)
        for y,z in ((315,-296),(491,-297),(318,-367)):
            shell.flush_screw((-431.3,y,z),0,1,3.9)
    # Fold in the console joint, and leave visible ends under each arch.
    for y0,y1 in ((-214,windows[0][0]-2),(windows[0][1]+2,527)):
        shell.plate(1,y0,y1,[(sign*x,z) for x,z in
             ((435.6,-515.5),(430,-515.5),(430,-509),
              (431,-506),(433,-504),(435.6,-499))],TRIM)
    for y in (-203,windows[0][0]-24,windows[0][1]+29,507,681):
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
    # Service socket and lead on the inboard face beside the map case.
    # Both boots enter the same fixed bracket. The in-flight accessory
    # itself is outside this shell and is deliberately absent.
    if sign>0:
        y = -109
        pad = [(y+d,z) for d,z in ((-40,-320),(-40,-382),(-33,-391),
                 (34,-391),(39,-385),(39,-321))]
        stamped(shell,0,435,430,pad,TRIM)
        for d,z in ((-32,-330),(31,-331),(-32,-382),(31,-382)):
            shell.flush_screw((430,y+d,z),0,-1,3)
        socket(shell,(430,y,-347),0,-1,18,10,24,SHADOW,16)
        shell.turn((430,y,-347),0,[(-17,18.3),(-22,18.3)],STEEL,16,
                   caps=(False,False))
        shell.turn((430,y,-373),0,[(0,8),(-10,8),(-12,6)],RUBBER,10,caps=(False,True))
        conduit(shell,[(419,y,-373),(412,y,-373),(404,y,-374),(398,y,-381),
               (395,y,-391),(395,y,-407),(396,y,-416),(403,y,-422),
               (413,y,-423),(423,y,-423),(431,y,-423)],4.3,RUBBER)
        shell.turn((435,y,-423),0,[(0,10),(-7,9)],SHADOW,12,caps=(False,True))
        shell.turn((420,y,-423),0,[(-1,5.7),(6,5.7)],TRIM,10,caps=(False,False))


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
    for y,x,h in ((603,416,-218),(622,408,-215),(637,403,-207),
                  (650,398,-196),(662,397,-191),(694,398,-192),
                  (701,400,-196)):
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
                   (-sign*5,radius-.9)],TRIM,14,'screw',caps=(False,True))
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
    # Pressure skirt seats on the boot face at Y 505.5. Its recessed
    # centre is removable without releasing the folded floor angles.
    outline = [(u,-799+v) for u,v in rounded_outline(58,41,8,2)]
    stamped(body,1,505.8,504.6,outline,SHADOW)
    plate = [(u,-799+v) for u,v in rounded_outline(55.5,38.5,6.5,2)]
    stamped(body,1,504.65,503.1,plate,GRAY,'sheet')
    for sign in (-1,1):
        for z in (-827,-771):
            body.flush_screw((sign*46,503.1,z),1,-1,3.25)
        body.plate(0,sign*62.5,sign*71.5,
                [(508,-752),(535,-752),(537,-850),(496,-850),
                 (496,-840),(501,-833),(501,-767)],TRIM)
        # Returned rail cheeks and a continuous lap joint on the skirt.
        stamped(body,0,sign*71,sign*74,[(525,-827),(538,-674),
                (551,-661),(679,-661),(690,-671),(690,-828),
                (681,-837),(537,-837)],TRIM,'sheet')
        for y,z in ((542,-821),(556,-677),(674,-821),(674,-677)):
            body.flush_screw((sign*74,y,z),0,-sign,3.6)
        body.group = 'well'
        # Rolled flange under the carrier with an arc instead of a
        # rectangular corner. It joins the rack and sidewall at both ends.
        shape = [(75,-511.8),(237,-511.8),(254,-514),(266,-521),(273,-533),
                 (276,-544),(276,-602),(283,-604),(286,-595),(286,-511),
                 (252,-504),(75,-504)]
        body.plate(1,684,702,[(sign*x,z) for x,z in shape],GRAY)
        for x,z in ((88,-508),(246,-508),(280,-566)):
            body.flush_screw((sign*x,684,z),1,-1,2.7)
        # Carry the console step into a recessed wall-mounted end cleat.
        body.plate(1,552,683,[(sign*x,z) for x,z in
            ((424,-606),(424,-596),(428,-588),(431,-569),
             (434,-550),(437,-550),(437,-610),(425,-610))],TRIM)
        body.group = 'rack foot'
    body.group = 'fixed'


def rail_clamps(lid,sign,stations):
    """Seal retainer, inner rubber lips and the six flared bow shoes.

    The bead follows each change of sill rake, just inboard of the main
    pressurisation seal. It lifts with the canopy as one continuous part.
    """
    lid.group = 'seal retainer'
    data = [(-1734.6,-88),*stations[1:-1],(551.5,-218)]
    for key,profile in (
            (RUBBER,((413.6,4.1),(411.7,4.3),(410.8,5.5),
                     (411,7.3),(412,8.4),(413.6,8.4))),
            (BLACK,((413.5,18.2),(410.4,18.5),(409.7,19.5),
                    (409.7,21.3),(411.2,23.1),(414,24.8),(417,26.7)))):
        lid.loft([[(sign*x,y,h+z) for x,z in profile] for y,h in data],
                 key,closed=False)
    # The inboard angle irons sit across the inner lip. A thickened
    # haunch takes the force from the angled hoop to each rail, with one
    # through bolt at the bend and two screws in the horizontal leg.
    lid.group = 'bow shoe'
    for y,h,direction in ((-1720,-88,1),(-865,-88,-1),(540,-218,-1)):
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
    lid.group = 'frame'


def hinge_casting(lid,bed,pins,sign):
    """Pierced moving arm, bolted return and fixed aft journal.

    The arm turns with the canopy. Its heel is inboard of the stationary
    pin head, with the small thrust clearance taken by a collar on
    the same shaft. Leave a real through slot in the web.
    """
    lid.group = bed.group = 'hinge'
    pivot = (sign*435,-1833,-218)
    outside = ((-1844,-218),(-1822,-218),(-1815,-183),(-1803,-141),
               (-1800.5,-109),(-1803,-85),(-1813,-68),(-1830,-69),
               (-1845,-81),(-1848,-135))
    inside = ((-1834,-182),(-1829,-180),(-1824,-162),(-1814,-128),
              (-1813,-109),(-1816,-100),(-1822,-96),(-1830,-98),
              (-1836,-105),(-1837,-149))
    rims = []
    for x,shape in ((427,outside),(442,outside),(442,inside),(427,inside)):
        rims.append(lid.ring((sign*x,y,z) for y,z in shape))
    for i,key in enumerate((GRAY,GRAY,TRIM,SHADOW)):
        lid.bridge(rims[i-1],rims[i],key)
    lid.plate(0,sign*428,sign*443.5,
              [(-1837,-79),(-1834,-91),(-1776,-87),(-1735,-84),
               (-1716,-79),(-1716,-65),(-1757,-61),(-1811,-59),(-1827,-64)],GRAY)
    lid.turn(pivot,0,[(-9,14),(9,14)],TRIM,20)
    for y,z in ((-1822,-78),(-1785,-74),(-1745,-74)):
        lid.flush_screw((sign*443.5,y,z),0,sign,4.5)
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
        profiles.append([(x+u,PEDAL+dy+d,-741+h) for u,d in section])
    first = len(toe.faces)
    toe.loft(profiles,TRIM)
    for i,((h0,_,_),(h1,_,_)) in enumerate(zip(rows,rows[1:])):
        toe.props[first+10*i+1] = ('fin',[(0,h0/148),(1,h0/148),
                                          (1,h1/148),(0,h1/148)],'fixed')
    for section,width,key in (
            (((17,145),(14,146),(14,148),(17,150),(23,150),(23,146)),60.5,TRIM),
            (((-11,4),(-15,6),(-16,9),(-15,12),(-11,14),(-9,8)),67.9,ALLOY)):
        toe.plate(0,x-width,x+width,[(PEDAL+d,-741+h) for d,h in section],key)


def windblast(bed):
    """Fixed windblast pane channel and the webs either side of the headbox."""
    bed.group = 'divider'
    # Match all 29 original glazing stations and the inside of the hoop.
    # The front land rolls into a narrower glass gasket. Carry the recessed
    # flush fasteners over the crown and down both sides of the frame.
    section = ((377,285,-378),(388,297,-378),(390,299,-375),(390,299,-367),
               (387,296,-365),(380.3,288.2,-365),(379.1,287,-364.5),
               (377,285,-364.6))
    first = len(bed.props)
    bed.loft([[(w*cos(i*pi/28),y,-101+height*sin(i*pi/28))
              for w,height,y in section] for i in range(29)],BLACK)
    for i in range(28):
        base = first+i*len(section)
        lo,hi = (i%14)/14,(i%14+1)/14
        bed.props[base+5] = ('tack',[(0,lo),(1,lo),(1,hi),(0,hi)],bed.group)
        for j in (0,6,7):
            bed.props[base+j] = (RUBBER,bed.props[base+j][1],bed.group)
    # Clamp both lower glass corners into a folded transverse sill.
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
