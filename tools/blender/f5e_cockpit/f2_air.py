"""F-2 cockpit inlets. T.O. 1F-5E-1 §I Air distribution (F), figs 1-19, 1-20.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Station geometry uses millimetres and the exposed plate face at Y=682.
The manual identifies the adjustments and the unregulated floor outlets.
The right grille in owner 01, 02 and 18, and rotating canopy vane in 04
inform the sections. Angles, shutter form and unexposed ducts are inferred.
"""
from math import cos, sin, radians, tau, pi, sqrt, hypot, ceil, floor
from types import SimpleNamespace

import numpy as np

from ocs_mil_std.controls import stamp_ocs_control_extras
from .tub_canopy_pedals import Batch, GRAY, TRIM, SHADOW, ALLOY, STEEL, BLACK


FACE = 680.0
OUTLET_X = 384.6
OUTLET_Z = -492.5, -487.0
PULL = (319.,-504.), (321.,-482.5)
BALL = 21.5
LIP_R = 21.72
N = 24


def release(panel, rear):
    """Reuse the complete T-release, including its live collet and bowed spring."""
    from .f2_emergency import canopy
    x,z = PULL[rear]
    g = panel.g
    # The release and air socket share the formed apron. Its contact
    # shading is local to the apron, independent of the plate behind it.
    mount = g.pivot('Apron release', None, (x,FACE,z))
    mount.rotation_euler.x = pi/2
    host = SimpleNamespace(g=g,root=mount,seat=lambda *args:None)
    canopy(host,panel.atlas,0,0,'canopy_jettison' if rear else 'canopy_jettison_handle')


def oxygen_base(p, rear):
    """Gray instrument section of the casting beside the generator sheet."""
    t=p.t
    exposed=np.ones_like(t.x,dtype=bool) if rear else t.x>-11.6
    t.color[exposed]=(106,115,122)
    # Keep the stamped grommet annuli on top of the new paint.
    from .f2_vertical import STUDS
    for u,v in STUDS[p.section_name]:
        d=np.hypot(t.x-u,t.z-v)
        t.color[exposed & (d>4.36) & (d<5.6)]=(86,91,96)


def control(part, key, seat, axis, angle, rest, *, rotary=False):
    obj=part.emit()
    stamp_ocs_control_extras(obj,('rear_' if seat else '')+key,
        'rotary' if rotary else 'axis_lever',seat,axis,angle,None,
        'rotary_smooth' if rotary else 'axis_mechanical')
    obj['ocs_shape_rest']=obj['ocs_rest']=float(rest)
    return obj


def skin(b, ids, finish, uv):
    # Preserve the inside-facing winding of the open flow passages even
    # where a free edge would let bmesh choose the opposite orientation.
    if not hasattr(b,'oriented'):
        b.oriented=set()
    b.oriented.add(len(b.faces))
    b.face(ids,finish,uv)


def lathe(b, center, rows, n=32, axis=1):
    x,y,z=center
    base=None
    for depth,r,*coat in rows:
        ring=[]
        for j in range(n):
            u,v=r*cos(j*tau/n),r*sin(j*tau/n)
            ring.append((x+u,y-depth,z+v) if axis==1 else (x+depth,y+u,z+v))
        end=b.ring(ring)
        if base is not None:
            tile,v0,v1=coat
            count=n//4
            for j in range(n):
                k=(j+1)%n
                u=(j%count)/count
                skin(b,[base[j],base[k],end[k],end[j]],tile,
                     [(u,v0),(u+1/count,v0),(u+1/count,v1),(u,v1)])
        base=end
    return end


def rim(a):
    return (cos(a),sin(a))


def cells(radius=LIP_R,pitch=8.02):
    """Clip the last row to the actual 24-sided throat, including half cells."""
    h=pi/N
    apothem=radius*cos(h)
    limit=ceil((radius+pitch)*2/pitch)
    a=pitch/sqrt(3)
    for i in range(-limit,limit+1):
        for j in range(-limit,limit+1):
            u=i*1.5*a
            v=(j+.5*(i%2))*pitch
            if hypot(u,v)>radius+a:
                continue
            polygon=[(u+a*cos(k*tau/6),v+a*sin(k*tau/6)) for k in range(6)]
            for k in range(N):
                s,t=rim((k+.5)*tau/N)
                prev=polygon
                polygon=[]
                for m,q in enumerate(prev):
                    p=prev[m-1]
                    p0=p[0]*s+p[1]*t-apothem
                    p1=q[0]*s+q[1]*t-apothem
                    if (p0>0)!=(p1>0):
                        f=p0/(p0-p1)
                        polygon.append((p[0]+f*(q[0]-p[0]),p[1]+f*(q[1]-p[1])))
                    if p1<=0:
                        polygon.append(q)
                if not polygon:
                    break
            if polygon:
                yield [p for i,p in enumerate(polygon) if hypot(p[0]-polygon[i-1][0],p[1]-polygon[i-1][1])>1.e-6]


def honeycomb(b,center):
    """Drawn hexagonal passages with a rolled edge and a dark outer return."""
    x,y,z=center
    top=23.07
    for cell in cells():
        cx=sum(q[0] for q in cell)/len(cell)
        cz=sum(q[1] for q in cell)/len(cell)
        front=b.ring((x+u,y-top,z+v) for u,v in cell)
        back=b.ring((x+u+.110*(cx-u),y-top+6.6,z+v+.110*(cz-v)) for u,v in cell)
        for j in range(len(front)):
            skin(b,[front[j-1],front[j],back[j],back[j-1]],'honeycomb',
                 [(0,1),(1,1),(1,0),(0,0)])


def shutter(b,center,loop,depth):
    """Two opposed quarter sectors. Each screen belongs to its own sleeve."""
    x,y,z=center
    c,=b.ring([(x,y-depth,z)])
    for m in (0,N//2):
        for j in range(m,m+N//4):
            uv=[(.5,.5)]+[(.5+.5*cos(k*tau/N),.5+.5*sin(k*tau/N)) for k in (j,j+1)]
            skin(b,[c,loop[j],loop[j+1]],'shutter',uv)


def apron(b):
    # T.O. figs 1-19 and 20. The upper edge clears the right boost switch
    # and each of the aft fuel lamps. The clearance below the inlet leaves
    # the entire quantity scale, including both ends, above its lower lip.
    rear=b.s.seat
    shell=([(306,-508),(306,-476),(310,-465),(339,-465),
            (348,-449),(366,-444),(410,-438),(419,-443)] if rear else
           [(303,-507),(303,-493.5),(329,-486.5),(342,-478),
            (356,-460),(375,-452),(401,-451.75),(418,-454)])
    dz=6 if rear else 0
    shell.extend([(425,-496+dz),(423,-533+dz),(418,-538+dz),(399,-542.6+dz),
                  (364,-542.6+dz),(350,-539+dz),(335,-522+dz),(330,-518+dz),
                  (320,-518+dz),(307,-513.25+dz)])
    start=b.loft([[(u,y,v) for u,v in shell] for y in (687.1,FACE)],GRAY,cap=False)
    # A 12-sided relieved through-bore behind the Ø11.34 mm collet.
    # Both open arcs meet on the same vertices at twelve and six.
    x,z=PULL[rear]
    rim,neck=b.loft([[(x+6.05*cos(i*tau/12),d,z+6.05*sin(i*tau/12))
                      for i in range(12)] for d in (687.12,FACE)],SHADOW,cap=False)
    outline=start[-1]
    b.face([*outline[2:16],*neck[9:],*neck[:4]],GRAY)
    b.face([*outline[15:],*outline[:3],*neck[3:10]],GRAY)
    b.flat_faces.update((len(b.faces)-2,len(b.faces)-1))
    # Recessed mount bolts, external to the full swivel circle.
    for x,z in ((418,-531+dz),(412.82,-460.2+dz),(341,-488+dz)):
        b.flush_screw((x,FACE,z),1,-1,3.65)


def panel_air(b):
    """Rotating socket, tilting ball and independently turned shutoff grille."""
    station=b.s
    apron(b)
    pivot=(OUTLET_X,FACE-BALL,OUTLET_Z[station.seat])
    suffix='_'+station.suffix
    az=Batch(station,'CabinAirAzimuth'+suffix,pivot)
    tilt=Batch(station,'CabinAirTilt'+suffix,pivot,az)
    nozzle=Batch(station,'CabinAirShutter'+suffix,pivot,tilt)
    b.group='air seat'
    # Fixed annular keeper over the ±180 degree rotating sleeve. The very
    # back of the fitting sits in shadow beyond the two rotary sectors.
    lathe(b,pivot,[(-BALL,38.26),(-16.23,37.91,'socket',0,.37),
           (-14.35,36.93,'socket',.37,.53),(-18.71,36.93,'socket',.82,1)])
    b.oriented.add(len(b.faces))
    b.turn(pivot,1,[(BALL-.19,37.)],SHADOW,32,caps=(False,True))
    # The rolled lower edge catches behind the fixed lip even at
    # the flats. The rear throat follows the tilted ball clear of
    # its equator, capturing it between two smaller apertures.
    lathe(az,pivot,[(-20.07,37.38),(-18.98,36.38,'socket',0,.12),
           (7.2,35.94,'socket',.12,.65),
           (11.6,34.45,'socket',.65,.78),(11.6,32.78,'socket',.78,.84),
           (3.2,34.44,'socket',.84,.93),(-13.6,32.91,'socket',.93,1)])
    # This shoulder is retained on both sides by the round socket. Its
    # smaller lower aperture forms the seat for a turning air valve.
    lathe(tilt,pivot,[(-8.3,32.45),(0,33.5,'ball',0,.23),
           (9.5,32.12,'ball',.23,.48),(16.78,28.91,'ball',.48,.7),
           (20.98,26.06,'ball',.7,.91),(21.02,25.06,'ball',.91,1),
           (2.72,25.06,'socket',.89,.96)],32)
    # A separate, externally concentric 24-sided return meets the
    # sectors. Its outer margin is trapped inside the ball wall.
    seat=lathe(tilt,pivot,[(2.71,25.13),(2.71,21.42,'socket',.92,1)],N)
    shutter(tilt,pivot,seat,2.71)
    inlet=lathe(nozzle,pivot,[(3.28,24.36),(21.53,24.36,'mouth',0,.33),
           (21.96,24.81,'mouth',.33,.40),(24.14,24.81,'mouth',.4,.63),
           (24.53,24.06,'mouth',.63,.71),(24.33,LIP_R,'mouth',.71,.83),
           (3.28,LIP_R,'mouth',.83,1)],N)
    shutter(nozzle,pivot,inlet,3.28)
    honeycomb(nozzle,pivot)
    control(az,'cabin_air_azimuth',station.seat,'y',360,.5,rotary=True).rotation_euler.y=radians(-36)
    control(tilt,'cabin_air_tilt',station.seat,'x',-20,.6).rotation_euler.x=radians(-12)
    control(nozzle,'cabin_air_flow',station.seat,'y',-90,1.,rotary=True)
    b.group='fixed'


def canopy_air(lid,station,offset,sill):
    """One aim-only outlet on the port rail, fixed open. Mount on the
    flat between the two retainer mouldings. Follow the opening hood.
    """
    y,z=offset+390,sill+13
    lid.group='port air'
    # Base and riser bear on the inner flat. Leave both beads visible.
    # A folded stand-off touches the intact inner rail and the riser's
    # back plate. End caps here would duplicate both contact surfaces.
    lid.loft([[(x,y+u,z+w) for u,w in ((-21,-4.3),(21,-4.3),
                                          (21,4.3),(-21,4.3))]
              for x in (-413,-408.2)],TRIM,cap=False)
    lid.plate(0,-408.2,-405.7,[(y+u,z+v)for u,v in (
        (-25,-18),(-21,-22),(20,-22),(25,-18),(25,18),(21,22),(-21,22),(-25,18))],GRAY)
    for u in (-20,20):
        for v in (-16.9,16.9):
            lid.flush_screw((-405.7,y+u,z+v),0,1,2.52)
    pivot=(-405.7,y,z)
    lathe(lid,pivot,[(0,20.64),(4.08,19.37,'brushed',0,.39),
          (4.23,18.2,'brushed',.39,.56),(1.26,18.2,'brushed',.85,1),
          (1.26,19.78,'brushed',.97,.92),(.12,19.78,'brushed',.98,1)],16,0)
    lid.oriented.add(len(lid.faces))
    lid.turn(pivot,0,[(.12,19.78)],SHADOW,16,caps=(False,True))
    # Leave 0.52 mm of running clearance inside the actual polygonal
    # throat. The exit ring inclines aft. Rotation changes both the
    # visible angle of the guide vane and the direction of the jet.
    jet=Batch(lid.s,'CanopyAir_'+station.suffix,pivot,lid)
    n=16
    # The bell is captive behind the fixed shoulder. Even a flat on
    # the cuff overlaps the throat when the two rings line up point to flat.
    rim=lathe(jet,pivot,[(.49,18.91),(1.24,17.32,'brushed',.91,.99),
                         (5.23,17.32,'brushed',.04,.23)],n,0)
    a=radians(24)
    def bevel(h,u,v):
        return pivot[0]+h*cos(a)+u*sin(a),y-h*sin(a)+u*cos(a),z+v
    def band(p,q,lo,hi):
        for i in range(n):
            j=(i+1)%n
            x=i%4/4
            skin(jet,[p[i],p[j],q[j],q[i]],'brushed',[(x,lo),(x+.25,lo),(x+.25,hi),(x,hi)])
    for h,r,v0,v1 in ((13.9,14.3,.23,.43),(14.9,13.43,.43,.56),
                      (14.91,11.3,.56,.65),(7.2,11.3,.65,.97)):
        q=jet.ring(bevel(h,r*cos(tau*i/n),r*sin(tau*i/n)) for i in range(n))
        band(rim,q,v0,v1)
        rim=q
    # Form the vane to the four edges of its bore. No blade tip
    # protrudes through the socket, and neither end floats.
    skin(jet,rim,'shutter',[(.5+.5*cos(i*tau/n),.5+.5*sin(i*tau/n)) for i in range(n)])
    vane=[]
    for h,u in ((7.21,-.75),(13.9,-.64),(14.3,-.4),(14.3,.4),(13.9,.64),(7.21,.75)):
        v=11.3-abs(u)*.198912367
        vane.append([bevel(h,u,w) for w in (-v,v)])
    jet.loft(vane,ALLOY,cap=False,closed=False)
    lid.group='fixed'
    return jet,station.seat


def attach_air(jet,seat):
    obj=control(jet,'canopy_air_vane',seat,'x',360,.5,rotary=True)
    obj.rotation_euler.x=radians(-24)


def floor_air(b,sign,web,y,z):
    """Permanent footwell supply just below each forward console lip.

    The T.O. fixes count, general location and function. The exact pressing
    is not legible. Use an unmarked folded outlet with a downturned edge.
    """
    b.group='floor diffuser'
    face=web-1.6
    def point(width,depth,h):
        return (sign*(face-depth),y+42+width,z-38+h)
    # The flanges land on the inspection skin, the lower return points
    # into the footwell, and both end cheeks close against the sheet.
    edge=[(0,15),(4,14.7),(9,9),(11.5,1),(11.5,-5),
          (10.2,-5.7),(8.3,1),(6.3,7),(.38,11.5),(.38,-11.5),(0,-11.85)]
    p=b.loft([[point(t,d,h) for d,h in edge] for t in (-23,23)],GRAY,
             closed=False,cap=False)
    for rib in p:
        b.face([*rib[:6],*rib[9:]],GRAY)
    # The inside edge is in shadow all the way up into the return.
    for i in range(5,10):
        b.props[len(b.props)-12+i]=(SHADOW,None,b.group)
    b.loft([[point(t,d,h) for d,h in ((.38,2.1),(6.06,-5.7),
            (6.03,-7.7),(.38,-.28))] for t in (-23,23)],TRIM,cap=False)
    b.group='fixed'


def finish_air(p,key):
    """Quadrant wraps on the existing 2k treatment. No repeated badges."""
    u,v=p.u,p.v
    wave=np.cos(tau*(5*u+.85*v))
    def land(center,width):
        return np.clip(1-abs(v-center)/width,0,1)
    def ring(a,b):
        return np.clip((v-a)*190,0,1)*np.clip((b-v)*190,0,1)
    if key=='honeycomb':
        # Black oxide inside, polished along the leading edge of each fin.
        p.coat((24,25,27),.48,.26)
        p.mix((v-.55)*2.12,(75,74,68),.39,.43)
        p.mix((v-.712)*3.92,(178,169,151),.37,.65,.049)
        p.ao-=.73*(1-v)**.74
    elif key=='brushed':
        p.coat((176,166,155),.49,.29)
        p.mix(land(.21,.065),(150,148,143),.46,.33,-.078)
        p.mix(land(.546,.069),(196,191,176),.36,.55,.046)
        p.mix(ring(.583,1.05),(79,81,78),.53,.38)
        p.mix(land(.603,.012),(62,65,68),.51,.18,-.106)
        p.ao-=.72*np.clip((v-.63)*3.,0,1)
    elif key=='shutter':
        p.coat((47,46,43),.49,.21)
        r=np.hypot(u-.5,v-.5)
        p.ao-=.25+.29*np.clip((r-.35)*7,0,1)
    elif key=='ball':
        p.coat((32,33,37),.39,.17)
        p.mix((v-.54)*1.6,(43,43,47),.33,.21)
        p.mix(land(.922,.04),(68,64,62),.35,.43,.062)
        p.ao-=.64*np.clip((.64-v)*3,0,1)
    elif key=='mouth':
        p.coat((30,32,33),.34,.21)
        p.mix(land(.342,.022),(14,16,17),.48,.22,-.116)
        p.mix(ring(.405,.644), (42,43,48),.4,.26)
        p.mix(land(.444,.021),(20,21,24),.37,.18,-.056)
        p.mix(ring(.672,.796), (61,58,53),.34,.44)
        p.mix(land(.765,.042)*(.8+.2*wave),(130,125,117),.3,.64,.049)
        p.mix(land(.818,.021),(20,22,25),.48,.09,-.067)
        p.ao-=.70*np.clip((v-.834)*8,0,1)
    else:
        assert key=='socket'
        p.coat((29,29,31),.43,.15)
        p.mix(land(.182,.036),(22,23,24),.51,.076,-.075)
        p.mix(land(.403,.011),(44,42,40),.4,.28,.024)
        p.mix(land(.731,.098),(51,48,48),.39,.31)
        p.mix(land(.758,.019),(76,74,68),.32,.41,.075)
        p.mix(land(.83,.021),(21,21,22),.54,.15,-.15)
        p.ao-=.68*np.clip((v-.81)*7,0,1)
    # Low amplitude periodic finish without a discontinuity in slope.
    p.rough += .009*wave+.006*np.cos(tau*(4*u-7*v))
    p.relief += .0035*np.cos(tau*(7*u+4*v))
