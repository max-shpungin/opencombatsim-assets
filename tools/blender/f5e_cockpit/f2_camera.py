"""F-2 pilot sight camera. The magazine, lens and sight have separate optical paths.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

T.O. 1F-5E-34-1-1 Fig 1-27, F-2 Fig 1-13, 03 and owner 02/03/09/32.
Lengths are visual fits in panel mm. Depth increases toward the pilot.
The little oblique face houses the camera prism.
"""
from math import cos, radians, sin, tau
import numpy as np

from .front_main_panel import Tile, radial, rotate


def housing(panel, x, p, profile):
    """KB-26A magazine and camera body on the display unit.

    The magazine projects aft over the level. Its exposed height is 42 mm.
    The divided front face has two actual cutouts for the catch and counter.
    """
    first=len(panel.parts)
    ring = profile(208,80,6,39,0)
    p.face(ring[::-1],'grip')
    for w,depth,r,d,z,mat in (
            (208,80,6,39,9.6,'flat'),(228,142,10,69,9.6,'flat'),
            (234,146,12,69,12.4,'rim'),(234,146,12,69,48,'grip'),
            (233,145,11.5,69,50.9,'knob'),(230,142,10,69,52,'rim'),
            (131,26,10,110,52,'grip'),(129,24,9,110,50.8,'rim'),
            (129,24,9,110,42,'shadow')):
        nxt=profile(w,depth,r,d,z)
        if z==48:
            for i in range(len(ring)):
                if i!=15:
                    p.face([ring[i-1],ring[i],nxt[i],nxt[i-1]],mat)
            a,b=p.points(((x+32,-92.6,142),(x+32,-57.,142)))
            lock_recess(panel,p,x,[ring[14],a,b,nxt[14]])
            film_window(panel,p,x,[a,ring[15],nxt[15],b])
        else:
            p.bridge(ring,nxt,mat)
        ring=nxt
    p.face(ring,'shadow')
    from .f2_combiner import flush_stud
    for t in (-1,1):
        for d in (11.,131.):
            flush_stud(panel,x+t*100,d,-53.,1.23,3.48)
    lens(panel,x)
    drive(panel,p,x)
    for part in [p,*panel.parts[first:]]:
        part.mats=['passive' if key=='print' else key for key in part.mats]


def film_window(panel,p,x,corners):
    """Visible counter of Fig 1-13 and no-film indication from photo 09.

    Both indications use the same bay. A 2D travelling mask is a visual
    stand-in for the changeover between the magazine and its dust cover.
    No film state or motion is inferred from a press of the test switch.
    """
    from .front_main_panel import BLACK, ORANGE
    from .instruments import counter, flag, signal
    cx,z=x+67.,-85.1
    for half,h,d,finish in ((25.4,5.56,142.,'grip'),(24.85,5.04,141.49,'rim'),
                            (24.85,5.04,141.05,'flat')):
        edge=p.points((cx+u*half,z+v*h,d) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1)))
        p.bridge(corners,edge,finish)
        corners=edge
    bed=p.points((cx+u,z+v,139.75) for u,v in
                 ((-26.5,-6.69),(26.5,-6.69),(26.5,17.49),(-26.5,17.49)))
    # Open track between the indicator and front lip. Leave the mask
    # clear of the neighbouring surfaces even when checked at half stroke.
    outside=p.points((cx+u,z+v,141.05) for u,v in
                     ((-26.5,-6.69),(26.5,-6.69),(26.5,17.49),(-26.5,17.49)))
    p.bridge(corners,outside,'flat')
    p.bridge(outside,bed,'shadow')
    p.face(bed,'shadow')
    panel.label(p,'FILM/FT',cx-8.9,z,26.3,8.45,139.91,3.82,BLACK)
    counter(panel,'Film',signal('camera_film_ft',0,65,0),cx+12.4,z,139.98,
            5.67,7.18,(10,1),group='sight')
    import json
    flag(panel,'Camera',signal('no_film',0,1,1),cx,z,140.67,52.,11.7,
         ('','NO FILM'),((BLACK,ORANGE),)*2,group='sight')
    # Preserve the two original UV states in addition to stowing the
    # plate. Devices which drive UV state still receive a blank cell.
    shade=panel.parts[-1]
    cfg=json.loads(shade.extras['ocs_instrument'])
    shade.extras['ocs_instrument']=json.dumps(
        dict(cfg,slide=['no_film',11.42,90]),separators=(',',':'))


def lock_recess(panel, p, x, corners):
    """Form the magazine front around a recessed, ruled slider well."""
    z = -74.6
    # Cut the well into the actual front wall, with two tapered cheeks.
    outer, inner = [[(sx*w,sz*h) for sx,sz in ((-1,-1),(1,-1),(1,1),(-1,1))]
                    for w,h in ((25,10.6),(23.8,9.6))]
    for shape,d,material in ((outer,142,'grip'),(inner,141.65,'rim')):
        ring = p.points((x+u,z+v,d) for u,v in shape)
        p.bridge(corners,ring,material)
        corners = ring
    # The folded bed dips in the centre. Both etched lines end at the
    # vertical slot. The boss rides in the slot with a shoulder outside.
    tile = panel.tiles['sight camera slide'] = Tile(48,20,4.,(55,57,61))
    for h in (-3.15,3.15):
        tile.line((-24,h),(24,h),.62)
    tile.ink()
    half = 3.48
    for sign in (-1,1):
        side = [(sign*half,-9.6,138.85),(sign*23.8,-9.6,141.65),
                (sign*23.8,9.6,141.65),(sign*half,9.6,138.85)][::sign]
        pts = p.points((x+u,z+v,d) for u,v,d in side)
        p.face(pts,'print',uv=(tile,[(.5+u/48,.5+v/20) for u,v,d in side]))
        for t in (-1,1):
            edge = [(sign*half,t*9.6,138.85),(sign*23.8,t*9.6,141.65),
                    (sign*half,t*9.6,141.65)][::sign*t]
            p.face(p.points((x+u,z+v,d) for u,v,d in edge),'oxide')
    for h in (-9.6,9.6):
        p.face(p.points((x+u,z+h,d) for u,d in ((-half,138.85),(half,138.85),
                                               (half,141.65),(-half,141.65))),'oxide')
    bed = [(x+s*half,z+t*9.6) for s,t in ((-1,-1),(1,-1),(1,1),(-1,1))]
    floor, lip = [p.points((u,v,d) for u,v in bed) for d in (133.5,138.85)]
    p.bridge(lip,floor,'flat')
    p.face(floor,'shadow')
    panel.label(p,'LOAD|LOCK',x-36,z,21.5,16,142.1,6.3/1.45)
    # The hole registers with LOCK under spring tension and LOAD when raised.
    button = panel.control('sight_camera_load_lock',(x,z-3.15,140),'momentary',
                           'pushbutton_momentary',axis='z',travel=6.3)
    button.extras.update(ocs_legend='LOCK,LOAD',ocs_spring_rest=0.)
    tip = button.wheel(x,z-3.15,[(2.8,134.),(2.8,142.18),(4.62,142.53),
                                  (4.62,145.82),(4.05,146.4),(1.24,146.4)],
                       'steel',12,False)
    hole = button.points((x+1.18*cos(a),z-3.15+1.18*sin(a),144.1)
                         for a in (tau*i/12 for i in range(12)))
    button.bridge(tip,hole,'oxide')
    button.face(hole,'shadow')


def lens(panel, x):
    """Fitted barrel and slashed prism end, above the magazine."""
    z = -37.55
    body = panel.part('SightCamera_Casing',(x,z,91.))
    # The short shoe reaches the bottom of the slot. The leading end
    # of the tube is under the combiner, clear of the laminated glass.
    foot = [(x+u,v) for u,v in ((-5.1,-63),(5.1,-63),(5.1,-49),(-5.1,-49))]
    a,b = [body.points((u,v,d) for u,v in foot) for d in (101,118.5)]
    body.face(a[::-1],'oxide')
    body.face(b,'oxide')
    for i in (0,2):
        body.face([a[i-1],a[i],b[i],b[i-1]],'oxide')
    xy = [(cos(tau*i/20),sin(tau*i/20)) for i in range(20)]
    def ring(r, d, slope=0., offset=0.):
        return body.points((x+r*u,z+h,d-slope*h)
                           for u,v in xy for h in [offset+r*v])

    def optic(name,loop,radius,front):
        # A smooth convex field inside a machined cell. Preserve the
        # depth of the glass and both clear stops on the actual bore.
        # Radius and coating colour are visual estimates.
        w=2*radius
        t=panel.tiles[name]=Tile(w,w,10 if radius<5 else 6,(11,19,22))
        q=np.hypot(t.x,t.z)/radius
        t.rgb[q<.57]=(6,8,11)
        t.rgb[q>.83]=(47,48,46)
        t.rgb[q>.87]=(70,72,73)
        t.rgb[q>.91]=(21,22,23)
        t.rough=np.where(q<.83,.104,.365)
        t.metal=np.where(q<.83,0.,.46)
        t.ao[:]=1.-.43*np.clip((q-.77)/.16,0.,1.)
        t.engrave[:]=radius*.175*np.maximum(0.,.83**2-q*q)
        t.engrave+=radius*.022*np.clip(1.-np.abs(q-.878)/.047,0.,1.)
        uv=[(.5+.5*front*u,.5+.5*v) for u,v in xy]
        body.face(loop[::front],'camera_cell',uv=(t,uv[::front]))

    k=1.27
    section = ring(10.83,47.28)
    optic('sight objective',section,10.83,-1)
    for r,d,s,mat,smooth in ((10.83,51.32,0,'oxide',True),
                             (14.38,51.32,0,'knob',False),
                             (14.38,64.18,0,'grip',True),
                             (10.83,64.18,0,'oxide',False),
                             (10.83,68.57,0,'oxide',True),
                             (14.38,68.57,0,'rim',False),
                             (14.38,110.42,k,'grip',True),
                             (13.67,111.5,k,'rim',False)):
        next_ring = ring(r,d,s)
        body.bridge(section,next_ring,mat,smooth)
        section = next_ring

    # Etching follows the sloped plate. The prism opening is instead
    # bored along the camera axis and appears circular looking forward.
    factor = (1 + k*k)**-.5
    tile = panel.tiles['sight camera stops'] = Tile(28.5,46,6.,(22,24,26))
    margin=13.67-np.hypot(tile.x,tile.z*factor)
    tile.rgb[tile.z*factor>.45-.17*abs(tile.x)]=(57,57,55)
    tile.metal=.024
    tile.rough=.69-.24*np.clip((.53-margin)*2,0.,1.)
    for angle,caption in ((-64,'2.8'),(-20,'5.6'),(20,'11'),(64,'22')):
        r,s = radial(angle,12.96)
        if abs(angle)>45:
            u = 8.19 if angle>0 else -8.19
            tile.text(caption,u,4.67,2.74,.90)
            tile.text('D' if angle<0 else 'B',u,.87,2.68)
            t,w=r*.88,s*.92
            tile.line((t,w/factor),(t,w/factor-.87),.59)
        else:
            u,v = radial(angle,9.04)
            tile.text(caption,u*1.38,v/factor,2.87,.90)
            t,w = radial(angle,10.96)
        tile.line((t,w/factor),(r,s/factor),.59)
    assert ((tile.x**2+(factor*tile.z)**2)[tile.mask>0.] < 13.49**2).all()
    tile.ink()
    inner = ring(3.77,111.5,k,-4.35)
    for i in range(len(xy)):
        points = [section[i-1],section[i],inner[i],inner[i-1]]
        uv = [(.5+body.verts[j][0]*1000/28.5,.5+body.verts[j][2]*1000/(46*factor))
              for j in points]
        body.face(points,'print',uv=(tile,uv))
    prism = ring(3.77,106.25,0.,-4.35)
    body.bridge(inner,prism,'shadow',True)
    optic('sight camera prism',prism,3.77,1)

    # A separate circumferential f-stop ring. Narrow ivory sight line
    # on the crest, read against the four stationary etched ticks.
    wheel = panel.control('sight_camera_f_stop',(x,z,66.35),'rotary',
                          'rotary_detent',span=128.,stops='0.0,0.333333,0.666667,1.0')
    wheel.extras.update(ocs_rest=.666667,ocs_pointer_deg=20.,
                        ocs_stops_deg='-64,-20,20,64',ocs_legend='2.8D,5.6,11,22B')
    # The collar remains captive on the objective boss over all four stops.
    wheel.wheel(x,z,[(11.24,64.55),(15.0,64.55),(15.0,68.15),
                     (11.24,68.15),(11.24,64.55)],'oxide',20,False)
    # Low rectangular thumb index with a pair of bevelled corners.
    section = [(-.62,14.66),(.62,14.66),(.62,16.04),(.41,16.28),
               (-.41,16.28),(-.62,16.04)]
    wheel.solid([(x+u,z+v) for i,j in section for u,v in (rotate(i,j,20),)],
                64.92,67.83,'ivory')



def drive(panel,p,x):
    """Items 3, 4, 6 and 7. The drawing resolves their sides and order.
    Individual detent angles, the switch travels and colours are visual fits.
    """
    from .f2_combiner import horizontal, pin
    from .instruments import driven, linear, signal
    import json

    # Right side casting. The push-to-run plunger is guarded by an open
    # annular seat. Its stem stays inside the guide throughout its stroke.
    cx,d=x+128.5,96.
    p.block(cx,-63.51,23.5,21.02,32.,108.,'grip',1.26,.78)
    pin(p,x+140.25,78.,-62.65,1,
        [(0.,4.56),(2.35,4.56),(2.35,3.65),(.05,3.65)],'rim','shadow')
    button=panel.control('sight_camera_test',(x+140.25,-62.65,78.),'momentary',
                         'pushbutton_momentary',axis='x',travel=-1.5)
    button.extras.update(ocs_legend='REST,RUN',ocs_spring_rest=0.)
    pin(button,x+140.25,78.,-62.65,1,[(1.9,3.1),(4.92,3.1),(5.33,2.55)],
        'oxide','steel')
    from .f2_combiner import flush_stud
    for v in (40.,103.):
        flush_stud(panel,x+140.25,v,-68.7,.39,1.74,1)
    # A low drum with numbers on the skirt, visible from the design eye.
    horizontal(p,cx,d,[(-53.,8.55),(-50.84,8.55),(-50.84,5.99),
                       (-52.97,5.99)],'rim',16,'shadow')
    rot=panel.control('sight_camera_overrun',(cx,-53.,d),'rotary',
                      'rotary_detent',axis='z',span=270.,
                      stops='0.0,0.333333,0.666667,1.0')
    rot.extras.update(ocs_rest=0.,ocs_pointer_deg=-180.,
                      ocs_stops_deg='-180,-90,0,90',ocs_legend='0,3,10,20')
    base=horizontal(rot,cx,d,[(-52.76,4.93),(-50.46,4.93),
                    (-50.46,7.98)],'knob',16)
    tile=panel.tiles['sight camera seconds']=Tile(50,6,6.,(46,47,49))
    for i,word in enumerate(('0','3','10','20')):
        tile.text(word,12.5*i-18.75,0,3.47,.95)
    tile.ink()
    # Clockwise drum motion advances the figures along the arc, with
    # the lowest setting centred on the near side at rest.
    top=rot.points((cx+7.98*cos(t),-44.46,d-7.98*sin(t))
                   for t in (tau*i/16 for i in range(16)))
    for i in range(16):
        j=(11+i)%16
        rot.face([base[j-1],base[j],top[j],top[j-1]],'print',True,
                 (tile,[(i/16,0),((i+1)/16,0),((i+1)/16,1),(i/16,1)]))
    cap=rot.points((cx+7.33*cos(t),-43.79,d-7.33*sin(t))
                   for t in (tau*i/16 for i in range(16)))
    rot.bridge(top,cap,'steel')
    rot.face(cap,'oxide')
    rot.face(rot.points((cx+u,-43.73,d+v) for u,v in
                        ((-.64,6.84),(.64,6.84),(.64,2.03),(-.64,2.03))),'ivory')
    p.face(p.points((cx+u,-52.92,d+v) for u,v in
                     ((-1.26,11.01),(1.26,11.01),(0.,8.84))),'ivory')

    # Port drive and adjacent two-position FPS switch. CCW rotation
    # as seen from the left looking along the spindle.
    pin(p,x-117.,74.,-66.,-1,
        [(0.,8.63),(1.28,8.63),(1.28,5.9),(.08,5.9)],'rim','shadow')
    motor=panel.part('Dial_CameraMotor',(x-117.,-66.,74.))
    pin(motor,x-117.,74.,-66.,-1,[(.53,5.04),(6.21,5.04),(6.64,4.57)],
        'knob','oxide',16)
    motor.face(motor.points((x-123.69,-66.+h,74.+v) for h,v in
                            ((1.28,.55),(1.28,-.55),(4.26,-.55),(4.26,.55))),'ivory')
    driven(motor,rotation=[linear(signal('camera_motor_deg',0,360,0))],group='sight')
    cfg=json.loads(motor.extras['ocs_instrument'])
    motor.extras['ocs_instrument']=json.dumps(dict(cfg,axis='x',sign=-1),separators=(',',':'))
    pin(p,x-117.,87.,-66.,-1,[(0.,4.32),(2.92,4.32),(2.92,3.04),(.05,3.04)],
        'oxide','shadow')
    speed=panel.control('sight_camera_fps',(x-118.76,-66.,87.),'toggle_2pos',
                        'bat_toggle_snap',axis='y',span=32.)
    speed.extras.update(ocs_rest=0.,ocs_legend='24,48')
    pin(speed,x-118.76,87.,-66.,-1,[(-.41,1.89),(1.78,1.38),(5.13,1.88),
                                   (5.6,1.38)],'steel','oxide',10)
