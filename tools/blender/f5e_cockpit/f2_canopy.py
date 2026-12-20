"""F-2 tandem hatch geometry. Millimetres in the pilot authoring frame.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

References are the two F-5F side views, NASA CR-158936 Fig 2, the raised
F-5F profiles, flight manual Figs 1-68 and 3-11, and the visible E linkage
in 11 and owner_33. The F-2 station span and bearing layout are fitted.
"""
import json
from math import pi, cos, sin, hypot, degrees
from ocs_mil_std.controls import stamp_ocs_control_extras
from . import tub_canopy_pedals as tub
from .tub_canopy_pedals import Batch, GRAY, STEEL, TRIM, BLACK, RUBBER, SHADOW, ALLOY
from .enclosure import windblast, tail_frame, catch_tongue, rail_clamps, hinge_casting
from .f2_air import canopy_air, attach_air
from .f2_mirrors import mirrors, handhold
from .f2_trim import breaker, release_pin, vacant_mount
from .f2_kinematics import (ROCKER,LINK,AFT,DRIVE,PILOT,STRUT,PIVOTS,SECOND,LAWS,
                            FORE,REAR,BOTH,LIMIT,turn)


EXTEND = 440
LAND = 18


def rake(z):
    # Trailing edge of the lifting diaphragm, above its pressure toe.
    return .28*(z+91.7)


def split(z):
    # Match the release path of the aft shoe. Continue up the cheek
    # to where the crown returns to a transverse plane.
    a = z+59
    return max(-850.,-815-a*(.177+.00034*max(a,0)))


def joint_span(z):
    # Front shoe has a steeper release slope than the aft shoe.
    return LAND+0.068*max(0,105-z)


def crown(y):
    """C2 at the apex, negative curvature throughout. Dimensions in mm."""
    q = (y+1150)/1680
    drop = 342-(tub.roof(530)-218)
    b = (.306*1680-2*drop)/4
    a = drop-b
    aft = (580+EXTEND+rake(304))/1680
    c = (38-a*aft**2)/aft**3
    return 342-a*q*q-(b*q**6 if q>=0 else c*(-q)**3)


def joint(body,control,driver,seat):
    obj = body.emit()
    if control:
        stamp_ocs_control_extras(obj,control,'axis_lever',seat,'x',
            degrees(turn(body.name,LIMIT)),'0.0,1.0','canopy_latch_heavy')
        obj['ocs_rest'] = 0.
        obj['ocs_hood_deg'] = float(LIMIT)
    obj['ocs_canopy_driver'] = driver
    obj['ocs_canopy_law'] = json.dumps(LAWS[body.name],separators=(',',':'))
    return obj


def balance(arm, base, toe, sign, start, end, x):
    """Cranked strap. The two end eyes are pierced through both cheeks.

    The pins project through the strap from opposite faces. In particular,
    the moving long link does not touch the head or the mounting shoulder.
    """
    arm.group = 'balance'
    for j,(source,other) in enumerate(((start,end),(end,start))):
        _,y,z = PIVOTS[source] if source else SECOND
        _,a,b = PIVOTS[other] if other else SECOND
        length = hypot(a-y,b-z)
        along,up = (a-y)/length,(b-z)/length
        reach = length/2
        def at(r,t,u):
            return sign*(x+u), y+along*r-up*t, z+up*r+along*t
        eye = [(5.45*cos(i*pi/6),5.45*sin(i*pi/6)) for i in range(12)]
        span,neck_h,h = {DRIVE:(19,15,13.4), STRUT:(8.5,9.5,11.5)}.get(start,(12,11,12.5))
        neck = [(reach,0),(reach,span),(19,neck_h)]
        arc = [(h*cos(i*pi/6),h*sin(i*pi/6)) for i in range(3,10)]
        outside = neck+arc+[(19,-neck_h),(reach,-span)]
        rings = [arm.ring(at(r,t,u) for r,t in outline)
                 for u,outline in ((0,outside),(7,outside),(7,eye),(0,eye))]
        for k,ink in enumerate((GRAY,TRIM,GRAY,SHADOW)):
            if k==1:
                # No end cap where the semicircular halves meet.
                for i in range(2,12):
                    arm.face([rings[0][i-1],rings[0][i],rings[1][i],rings[1][i-1]],ink)
            else:
                arm.bridge(rings[k-1],rings[k],ink)
        driver = toe if j else base
        # Bearing gap .6 along X. Apothem at the bore exceeds radius by
        # .51 even at the worst relative angle of the ten-sided shaft.
        direction = sign*(-1 if j else 1)
        origin = (sign*(x+7.6 if j else x-.6),y,z)
        driver.turn(origin,0,[(-1*direction,4.75),(8.2*direction,4.75)],STEEL,
                    10,caps=(False,False))
        driver.turn(origin,0,[(8.1*direction,7),(10.4*direction,7)],ALLOY,6,STEEL,
                    caps=(True,True))


def front_fit(bed,lid,sign):
    """An inboard lift arm and outboard stay on a fixed pressed saddle."""
    bed.group = 'balance foot'
    # The flanged web sits across the transverse pressure ledge. The
    # short leg carries the inboard bearing above the side of the cowl.
    bed.plate(0,sign*367,sign*387.4,[
          (-512,29),(-508,41),(-503,46),(-493,47),(-486,41),
          (-476,14),(-453,-15),(-417,-52),(-392,-58),(-376,-77),
          (-376,-100),(-405,-93),(-445,-65),(-483,-29),(-501,-6)],GRAY)
    bed.plate(0,sign*362,sign*377,[
          (-512,29),(-503,43),(-493,45),(-480,20),
          (-475,-20),(-464,-56),(-488,-55),(-500,-9)],TRIM)
    bed.flush_screw((sign*362,-497,33),0,-sign,6.5)
    # Outer leg on a broad base near the outboard shelf fasteners.
    bed.loft([[(sign*x,y,z) for x,y in (
        (a,b+5),(a+5,b),(e-4,b),(e,b+4),(e,c-4),(e-4,c),
        (a+5,c),(a,c-4))] for z,a,e,b,c in (
            (-102.9,335,381,-377,-355),(-81,336,387,-378,-354),
            (-32,347,391,-394,-363),(4,354,397,-405,-373),
            (50,360,398,-413,-383),(65,365,398,-410,-387),
            (72,369,393,-406,-391))],TRIM)
    for x,z,h,k,y0,y1 in ((375,29,4,50,-373,-383),
                          (366,-14,-32,4,-363,-373),
                          (355,-73,-81,-32,-354,-363)):
        first = len(bed.points)
        bed.flush_screw((sign*x,0,z),1,1,3.9)
        for point in bed.points[first:]:
            point.y += y0+(y1-y0)*(point.z-h)/(k-h)
    # Forged cleats pick up the two travelling pins on different lands.
    lid.group = 'balance foot'
    start = len(lid.points)
    lid.plate(1,-785,-765,[(sign*x,z) for x,z in (
        (395.6,-41),(395.6,-31),(399,-25),(407,-25),(413,-31),
        (416,-59),(422,-63),(421,-76),(414,-76),(409,-53))],TRIM)
    for p in lid.points[start:]:
        if p.z<-58 and p.y<-780:
            p.y = -779.6
    lid.flush_screw((sign*403,-775,-25),2,1,3.35)
    lid.plate(0,sign*406.2,sign*415,[
            (-731,-69),(-728,-41),(-724,-20),(-718,-9),
            (-707,-7),(-702,-12),(-701,-31),(-695,-52),
            (-681,-62),(-678,-72),(-704,-75)],GRAY)
    lid.flush_screw((sign*406.2,-709,-55),0,-sign,3.4)
    lid.group = bed.group = 'frame'


def aft_fit(lid,sign):
    """Seat the moving link against the rear frame, clear of its seal."""
    lid.plate(2,-84.8,-65.3,[(sign*x,y) for x,y in
                   ((395.6,-2122),(398,-2126),(407,-2126),(414,-2144),
                    (423,-2140),(422,-2092),(410,-2092),(405,-2102),
                    (395.6,-2106))],GRAY)
    lid.flush_screw((sign*404,-2114,-65.3),2,1,3.6)


def seal_height(z):
    # Intersect the inclined pane with the two ruled spans just ahead
    # of the brow edge. Cross the original seam cover on both sides.
    h = -176+(z+84)*.39
    a,b = z-1.8+130,.76*z+.24*h+130
    m = (b-a)/99
    return (a+m*34)/(1+.47*m)


def septum(seal,screen,bed,section,glass):
    # The fixed bead sits between the two glazings. The rolled inner edge
    # carries the pane and a recessed retaining strip along the aft face.
    start = len(seal.props)
    ribs = seal.loft(section,BLACK,cap=False)
    for j in range(40):
        for k,key in ((1,RUBBER),(2,'windblast'),(3,RUBBER),(4,TRIM),(6,TRIM),
                      (8,RUBBER),(9,RUBBER),(10,'tack'),(11,BLACK),(13,TRIM)):
            i = start+j*14+k
            coords = seal.props[i][1]
            if k==2:
                a = (j%4)/4
                coords = [(a,0),(a,1),(a+.25,1),(a+.25,0)]
            if k==10:
                a = (j%20)/20
                coords = [(0,a),(1,a),(1,a+.05),(0,a+.05)]
            seal.props[i] = (key,coords,seal.group)
    # Close the outboard webs separately from the land on the rail.
    # One non-planar end fan would cut through the lifting shoe.
    for r in (ribs[0],ribs[-1]):
        for band in ((5,6,11,12),(6,7,10,11),(7,8,9,10)):
            seal.face([r[k] for k in band],BLACK)
    samples = tub.panel_arch()[:22]
    def rim(x):
        ax = abs(x)
        j = next(j for j,p in enumerate(samples) if p[0]+1.e-6>=ax)
        if not j:
            return seal_height(-84)
        a,b = samples[j-1],samples[j]
        return seal_height(a[1]+(b[1]-a[1])*(ax-a[0])/(b[0]-a[0]))
    lower = []
    sill = []
    for x,y,z in glass:
        f = rim(x)
        y0 = -670-.47*f
        lower.append((x,y0-.47*3.9,f+3.9))
        sill.append([(x,y0+q,f+h) for q,h in (
             (-7,-3.5),(-8,3),(-6,6),(2,6),(5,5),(8,2),(8,-3.5))])
    # Use explicit end triangles. Both edges of the ruled, planar screen
    # meet at the heel. Chords are shared with the folded seal below.
    edges = screen.ring(glass)
    base = [edges[0],*screen.ring(lower[1:-1]),edges[-1]]
    screen.bridge(base[1:-1],edges[1:-1],'glass',closed=False)
    screen.face([edges[0],base[1],edges[1]],'glass')
    screen.face([base[-2],edges[-1],edges[-2]],'glass')
    bed.loft(sill,BLACK)


def breadth(y):
    t = min(1,(y+1730+EXTEND)/(200+EXTEND))
    return 436+6*t*(2-t)-max(0,y/530)**2


RIBS = [(-1735-EXTEND,-88),(-390,-88),(-310,-112),(-110,-183),(0,-218),(530,-218)]


def pane(y):
    h = next(h+(y-a)*(k-h)/(b-a) for (a,h),(b,k) in zip(RIBS,RIBS[1:]) if a<=y<=b)
    # The first ring shares a raked land with the aft closure. Ease
    # the raked sections out well before reaching either mirror.
    t = min(1,max(0,(-y-1180)/(525+EXTEND)))
    t *= t*(3-2*t)
    z = crown(y-rake(304)*t)
    return [(x,y-t*rake(h+dz),h+dz) for i in range(41)
            for x,dz in [tub.landing(breadth(y),z-h,i,40,29)]]


def abutment(aft,pilot,seal,screen,bed):
    """The reclining inner screen stays up with either hood raised."""
    aft.group = pilot.group = 'hood joint'
    base = crown(-865)+88
    nose = []
    rim,lip,foot = [],[],[]
    panes = []
    sill = tub.panel_arch()[21]
    heel = seal_height(sill[1])+3.9
    for i,(x,y,z) in enumerate(pane(-850)):
        u = split(z)
        def face(w,h,v):
            X,Z = tub.landing(w,h,i,40,29)
            return X,v,Z-88
        rim.append([face(434,base-8,-855),face(444,base+2,u-3),(x,u,z),
                    face(409,base-32,u-2.5),face(405,base-36,-855)])
        c,s = cos(i*pi/40),sin(i*pi/40)
        def arc(w,h,d):
            # A flat, inclined transparent insert clears the indexer,
            # and terminates in the curved cap on the actual coaming.
            Z = heel+(h-heel)*s
            return w*c,-670-.47*Z+d,Z
        pane_edge = arc(sill[0],287,0)
        panes.append(pane_edge)
        def shoulder(a,b,h):
            return (a[0]*.58+b[0]*.42,u+h,a[2]*.58+b[2]*.42)
        lead = (383*c,u+14,heel-5+(309-heel)*s)
        trail = (378*c,u+5,heel-6+(298-heel)*s)
        outside = face(428,base-14,u+14)
        inside = face(427,base-15,u+4)
        foot.append([(x,u,z),face(443,base+1,u+3),face(443,base+1,u+joint_span(z)-3),
                     (x,u+joint_span(z),z),outside,shoulder(outside,lead,13),
                     lead,arc(sill[0]+12,302,6),
                     arc(sill[0],287,4),arc(sill[0],287,-4),arc(sill[0]+9,296,-7),
                     trail,shoulder(inside,trail,5.5),inside])
        u += joint_span(z)
        top = face(442,crown(u+22)+88,u+22)
        lip.append([(x,u,z),face(442,base+1,u+4),face(441,base,u+17),
                    top,face(420,base-26,u+32),face(416,base-30,u+29),
                    face(416,base-30,u+24)])
        nose.append(top)
    septum(seal,screen,bed,foot,panes)
    aft.loft(rim,RUBBER,cap=False,buried=(0,))
    pilot.loft(lip,BLACK,cap=False)
    for j in range(len(pilot.props)-40*7,len(pilot.props),7):
        for k in (0,1,4):
            key,uv,tag = pilot.props[j+k]
            pilot.props[j+k] = (RUBBER,uv,tag)
    aft.group = pilot.group = 'frame'
    return nose


def greenhouse(aft,pilot,bed,seal,screen):
    tail = -1730-EXTEND
    aft_span = [tail+25,-2050,-1930,-1810,-1690,-1570,-1450,-1340,-1240,-1150,-1010,-880]
    fore_span = [-740,-620,-505,-390,-310,-210,-110,0,110,205,290,364,427,482,530]
    aft_side = [pane(y) for y in aft_span]
    front_side = [abutment(aft,pilot,seal,screen,bed)]+[pane(y) for y in fore_span]
    crest = [row[20][1:] for row in aft_side+front_side]
    tangents = [(v-u)/(b-a) for (a,u),(b,v) in zip(crest,crest[1:])]
    assert all(a>b for a,b in zip(tangents,tangents[1:]))
    assert abs(crown(530)-(tub.roof(530)-218))<1e-8
    assert abs((crown(530.01)-crown(529.99))/.02+.306)<1e-7
    for lid,skin in ((aft,aft_side),(pilot,front_side)):
        lid.loft(skin,'glass',cap=False,closed=False)
    tub.front_arch(pilot)
    mirrors(pilot,arch_y=530)
    for y in (tail,-875):
        sweep = rake(304) if y==tail else 0
        start = len(aft.points)
        w = breadth(y+10)
        H = crown(y+10-sweep)+88
        # Keep the metal land at +6..+18 for the mirror swivels.
        core = [(y,w-8,H-8),(y+4,w-1,H-1),(y+16,w-1,H-1),(y+20,w-8,H-8),
                (y+20,405,H-36),(y+18,399,H-41),(y+4,399,H-41),(y,405,H-36)]
        tub.arch(aft,core,GRAY,buried=(0,4),sill=-88,clamp=(6,'land'))
        for end,d in ((y,-1),(y+20,1)):
            if y==-875 and d>0:
                continue
            edge = end+5*d
            rubber = [(end,w-8,H-8),(end+2*d,w+2,crown(end+2*d-sweep)+90),
                      (edge,breadth(edge),crown(edge-sweep)+88),
                      (edge,409,H-32),(end,405,H-36)]
            tub.arch(aft,rubber,RUBBER,buried=(0,),sill=-88)
        if sweep:
            for point in aft.points[start:]:
                point.y -= rake(point.z)
    handhold(aft,crown(-865))
    mirrors(aft,arch_y=-875,sill=-88,land=(399,crown(-865)+88-41))


def longeron(aft,pilot,bed,seal,sign):
    def rail(data,shape):
        return [[(sign*x,y,h+dz) for x,dz in shape] for y,h in data]
    stations = [*RIBS,(tub.JOINT,-218)]
    # Drain outboard at 1:100. Bear on the bead crown at x=437,
    # with a positive return either side of the line contact.
    sill = rail(stations,[(413,4),(417,2.2),(449,1.88),(451,4),(451,22),
                          (446,29),(419,29),(413,23)])
    # Touch only along one edge. Relieve by 0.19 mm across the width.
    sill[-1] = [(x,y-.005*(abs(x)-413),z) for x,y,z in sill[-1]]
    toe = [(x,y-rake(z),z) for x,y,z in sill[0]]
    heel = [(x,split(z),z) for x,y,z in sill[0]]
    # A slight scarf on the leading edge of the rubber gives the lip
    # transverse overlap. Keep the lifting aft edge aligned to the hoop.
    scarf = [(x,y+joint_span(z)+.009*(abs(x)-423),z) for x,y,z in heel]
    fore = [(x,y+(.005*(abs(x)-413) if 2<=i<=5 else 0),z)
            for i,(x,y,z) in enumerate(scarf)]
    aft.loft([toe,heel],TRIM)
    relief = [(x,y+(.005*(abs(x)-413) if 2<=i<=5 else 0),z)
              for i,(x,y,z) in enumerate(heel)]
    back = seal.loft([relief,scarf],BLACK)[0]
    seal.faces.pop(-2)
    seal.props.pop(-2)
    for band in ((0,1,2,3),(0,3,4,7),(7,4,5,6)):
        seal.face([back[k] for k in reversed(band)],BLACK)
    fore_cap = pilot.loft([fore,*sill[1:]],TRIM)[0]
    # Control the triangulation of the nonplanar bevel. Each band
    # connects the bearing edge directly to its relieved edge.
    pilot.faces.pop(-2)
    pilot.props.pop(-2)
    for band in ((0,1,2,3),(0,3,4,7),(7,4,5,6)):
        pilot.face([fore_cap[k] for k in reversed(band)],TRIM)
    rail_clamps(aft,pilot,sign,stations,split,EXTEND,rake,joint_span)
    catch_tongue(pilot,sign,248,-218)
    catch_tongue(aft,sign,-1182,-88)
    # Crown the compressible face of the bead. The sloping shoulders
    # retain their height throughout the changes in sill angle.
    seal.loft(rail([(-1730.5-EXTEND,-88),*RIBS[1:],(552.1,-218)],
                   [(420,-6.9),(423,-8.08),(438,-8.37),(453,-8.1),
                    (454,-6.8),(454,.15),(451,1.77),(437,2),
                    (421,1.8),(420,1.15)]),RUBBER)
    # Radiused windblast-frame foot, fading into the sloping cap.
    bed.loft([[(sign*x,y,z) for x,z in (
        (382,-104),(382,-72),(388,-72),(389.7,-78),(392,h+9.5),
        (395,h+6.5),(400,h+3.6),(406,h+2),(413,h+1),(422,h+.4),(425,-104))]
        for y,h in ((-390.4,-88),(-365.2,-95.44))],BLACK)
    bed.group = 'longeron'
    bed.loft([[(sign*x,y,z) for x,z in ((421,-236),(457,-236),(457,h-11),
                (454,h-8),(424,h-8),(421,h-11))] for y,h in RIBS[1:5]],
             GRAY,cap=False,buried=(1,))
    bed.block((sign*436,-380,-165),(34,18,119),GRAY)
    for y in range(-2007,519,129):
        h = next(a[1]+(b[1]-a[1])*(y-a[0])/(b[0]-a[0])
                 for a,b in zip(stations,stations[1:]) if a[0]<=y<=b[0])
        lid = aft if y<-815 else pilot
        lid.flush_screw((sign*413,y,h+13),0,-sign,3.6)


def return_deck(aft,bed,seal):
    # The moving pressure face, toe, inspection cheeks and service lead
    # share one fitted rake. Retain the bolted stationary base and its
    # flexible line in the original position behind the seat guide.
    start = len(aft.points)
    aft.plate(1,-1734.8,-1730.7,[(426*cos(i*pi/40),-91.7+369.7*sin(i*pi/40))
                                 for i in range(41)],GRAY)
    tail_frame(aft,bed)
    for point in aft.points[start:]:
        point.y -= EXTEND+rake(point.z)
    bed.plate(0,-417,417,[(-1797,-94),(-1742,-94),(-1735,-92.2),(-1732,-91.95),
                          (-1730.7,-91.85),(-1730.7,-171),(-1732,-188),(-1738,-202),
                          (-1753,-218),(-1770,-227),(-1785,-232),(-1797,-232)],GRAY)
    seal.plate(0,-425.7,425.7,[(-1797.8,-94.3),(-1797.8,-92.9),(-1741,-92.9),
                            (-1735,-91.5),(-1732,-91.3),(-1730.82,-91.48),(-1730.82,-94.3)],RUBBER)
    # A closed, shallow pan with two separate returns. The raised edge
    # picks up the forward saddle, the rubber heel follows the lifted face.
    bed.plate(0,-362,362,[(-2181,-230),(-2181,-96),(-2175,-93.8),
              (-2118,-93.8),(-2104,-97),(-1831,-97),(-1810,-95.5),
              (-1796.8,-95.5),(-1796.8,-204),(-2088,-204),(-2113,-230)],GRAY)
    seal.plate(0,-416,416,[(-1736.9,-93),(-1736.9,-89.2),(-1735.5,-87.8),
               (-1732.2,-87.7),(-1731.7,-88.1),(-1731.7,-93)],SHADOW)
    seal.plate(0,-425.6,425.6,[(-2181,-94.7),(-2181,-93.1),(-2175,-91.85),
               (-2171.4,-91.7),(-2170.75,-91.78),(-2166,-92.95),(-2166,-94.7)],RUBBER)
    for sign in (-1,1):
        # Close the inboard corner of the rail at both transverse returns.
        for y in (-1734,-2167.8):
            seal.loft([[(sign*x,y+dy,z-f) for x,z in (
                      (413.1,-94.55),(413.1,-85.45),(417,-85.84),(425.55,-85.93),
                      (427,-89.1),(427,-94.55))]
                      for dy,f in ((-2.1,.35),(0,0),(2.1,.34))],RUBBER)
        seal.plate(1,-2175.4,-2168.2,[(sign*x,z) for x,z in (
                    (426.1,-95.5),(426.1,-86.9),(441,-86.12),
                    (452,-87.1),(453.7,-90.1),(453.7,-95.5))],RUBBER)
        # The outboard wall turns down into the balance well. Close
        # its lower end below the swept link and return behind the shaft.
        bed.plate(0,sign*401,sign*455,[(-2180,-120),(-2180,-95.1),
                  (-2164,-94.55),(-1796.9,-94.55),(-1729.8,-96.5),(-1729.8,-112),(-1796.9,-119)],GRAY)
        bed.plate(0,sign*355,sign*406,[(-2180.3,-205),(-2180.3,-96.35),
                  (-1933,-96.35),(-1926,-106),(-1926,-224),(-2116,-224)],TRIM)
        # Fold an outboard rain shield around the retaining head.
        # Two deep end plates close the sight line under the side cap.
        well = [(359,-208),(362,-208),(366,-238),(412,-245),
                (452,-245),(458.7,-237),(458.7,-195),(448,-172),
                (448,-116.3),(454.1,-116.3),(456,-172),(462.5,-195),
                (462.5,-239),(453,-249),(411,-249),(361,-241)]
        bed.plate(1,-1935,-1793.6,[(sign*x,z) for x,z in well],SHADOW)
        for y in (-1932,-1796):
            bed.plate(1,y-1.7,y+1.7,[(sign*x,z) for x,z in (
                      (357,-245),(455,-246),(460,-232),(460,-193),
                      (452,-159),(452,-111),(357,-104))],TRIM)
        bed.plate(0,sign*356,sign*365,[(-1936,-221),(-1936,-104),
                  (-1922,-94),(-1805,-94),(-1793,-97),(-1793,-216)],TRIM)
        # Break the span with two stiffening channels and the cover of
        # the outboard inspection bay. Keep all fasteners on the deck.
        for x in (162,337):
            bed.plate(1,-2123,-1790,[(sign*(x+dx),z) for dx,z in
                      ((-13,-97.6),(-14,-93.5),(-8,-93.5),(-4,-83.8),
                       (4,-83.8),(8,-93.5),(14,-93.5),(13,-97.6))],TRIM)
        bed.block((sign*250,-1959,-96.6),(138,256,4.4),GRAY,15,axis=2,corner_segs=3)
        for x in (191,309):
            for y in (-2075,-1843):
                bed.flush_screw((sign*x,y,-94.4),2,1,4.7)


def tandem(front,rear):
    """Two opening hoods and a stationary inter-cockpit windblast screen."""
    crank = Batch(front,ROCKER,PIVOTS[ROCKER])
    back = Batch(front,LINK,PIVOTS[LINK],crank)
    aft = Batch(front,AFT,PIVOTS[AFT],back)
    stay = Batch(front,STRUT,PIVOTS[STRUT])
    guide = Batch(front,DRIVE,PIVOTS[DRIVE])
    pilot = Batch(front,PILOT,PIVOTS[PILOT],guide)
    bed = Batch(front,'Intercockpit_Bulkhead')
    seal = Batch(front,'Weatherstrip')
    pins = Batch(front,'HingePins')
    screen = Batch(front,'Intercockpit_Windblast_Screen')
    greenhouse(aft,pilot,bed,seal,screen)
    return_deck(aft,bed,seal)
    bed.block((0,-380,-475),(890,21,517),GRAY)
    # The top return follows the inclined sill out to its inboard web.
    bed.loft([[(x,y,z) for x,z in ((-426,-223),(426,-223),(426,top-2),
              (423,top),(400,top), (390,-96.6),(-390,-96.6),(-400,top),
              (-423,top),(-426,top-2))]
              for y,top in ((-388,-96.6),(-368,-102.6))],BLACK)
    windblast(bed)
    screen.emit()
    for sign in (-1,1):
        longeron(aft,pilot,bed,seal,sign)
        hinge_casting(crank,bed,pins,sign)
        front_fit(bed,pilot,sign)
        aft_fit(aft,sign)
        balance(stay,bed,pilot,sign,STRUT,None,398.6)
        balance(guide,bed,pilot,sign,DRIVE,PILOT,388)
        balance(back,crank,aft,sign,LINK,AFT,388)
    vacant_mount(aft,-864,-88,399,crown(-865)+88-41)
    retainers = [breaker(pilot,front,0,-218),breaker(aft,rear,-1430,-88)]
    outlets = [canopy_air(pilot,front,0,-218),canopy_air(aft,rear,-1430,-88)]
    bed.emit()
    pins.emit()
    seal.emit()
    joint(crank,BOTH,BOTH,0)
    joint(back,None,BOTH,1)
    joint(aft,REAR,BOTH,1)
    joint(stay,None,FORE,0)
    joint(guide,FORE,FORE,0)
    joint(pilot,None,FORE,0)
    for pin in retainers:
        release_pin(pin)
    for item in outlets:
        attach_air(*item)
