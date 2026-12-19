"""USAF F-2 tandem installation. Dimensions in local design-eye mm.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from math import cos, sin, pi
import bpy
from mathutils import Vector
from . import DESIGN_EYE_REAR_M, MAIN_PANEL_Y_M
from . import front_consoles_pedestal as deck
from . import avionics as f2
from . import front_main_panel as main
from . import tub_canopy_pedals as tub
from .tub_canopy_pedals import Batch, GRAY, STEEL, TRIM, BLACK, RUBBER, SHADOW
from .b8_stick import build_b8_stick
from .ejection_seat import build_improved_ejection_seat
from ocs_mil_std.controls import stamp_ocs_control_extras

EYE = Vector(DESIGN_EYE_REAR_M)


def rear_panel(front, emit=False):
    """Share one printed sheet. Pack only after laying out both sets of labels."""
    if emit:
        panel = front.repeater
        for part in panel.parts:
            if not part.faces:
                continue
            part.name = 'Rear_' + part.name
            obj = part.emit(panel.root, panel.m)
            if part in panel.bindings:
                props, travel, lens = panel.bindings[part]
                props['control_id'] = 'rear_' + props['control_id']
                stamp_ocs_control_extras(obj, seat_id=1, **props)
                if props['control_id']=='rear_stby_adi_cage_knob':
                    from .instrument_mounts import cage
                    cage(obj)
                if travel is not None:
                    obj['ocs_travel_mm'] = travel
                if lens:
                    obj['ocs_lens_material'] = lens
        return
    root = bpy.data.objects.new('F2_RearMainPanel', None)
    bpy.context.collection.objects.link(root)
    root.location = EYE + Vector((0, MAIN_PANEL_Y_M, 0))
    p = front.repeater = main.Panel(root, front.m.copy(), installed=True)
    p.tiles = front.tiles
    # Fig 1-14. Two primary rows, four lower instruments and a six-dial J85 stack.
    main.backplate(root,p.m,rear=True)
    p.left_hardware(rear=True)
    for kind, x, z, a in [('Airspeed',-221,-197,(9,)), ('Attitude',-134,-197,()),
                          ('Altimeter',-228,-285,(83,)), ('HSI',-141,-285,())]:
        p.gauge(kind,x,z,*a,primary=True)
    for i,(kind,a) in enumerate([('AOA',(127,)),('Standby',()),('VSI',(-87,)),('Accel',(-46,-101))]):
        p.gauge(kind,-240+64*i,-363,*a)
    p.gauge('Clock',-54,-202,54,-61)
    p.gauge('Trim',-155,-131,-79,od=37.5)
    from . import annunciators as lamps
    # Seat the 66 mm case directly on the -80.5 mm land of the raised
    # shoe in enclosure.aft_brow. A taller riser blocks the sightline
    # through the lower opening of the front bow.
    p.indexer(0,-47.5)
    p.scope(104,-296,face=19)
    lamps.video(p,104,-178)
    for x in (-221,159):
        lamps.fire(p,x,-134,True)
    lamps.master(p,-89,-134,True)
    for i,side in enumerate(('_L','_R')):
        for j,(kind,a) in enumerate((('RPM',3),('EGT',89),('Nozzle',10))):
            p.gauge(kind,270+66*i,-222-j*67,a+i*2,side=side,od=60.3)
    for x in (237,303,369):
        for z in (-188,-255.5,-322.5,-389):
            p.screw(x,z,0,2.65)
    # A cut-away auxiliary door indicator follows the sloping top of the
    # panel. The FCR telltale is separate, between the tube and engine pair.
    aux = p.part('AuxIntakeDoors')
    aux.solid([(211,-186),(330,-186),(330,-169),(244,-141),
               (216,-132),(211,-136)],0,5.5,'flat')
    aux.disc(247,-168,9,5.37,6.9,'oxide')
    lamps.aux(p,247,-168)
    p.label(aux,'AUX|INTAKE|DOORS',281,-171,38,22,5.6,3.97)
    for x,z in [(220,-147),(320,-177)]:
        p.screw(x,z,5.5,2.45)
    # Fig 1-20. Lower vertical carrier starts 18 mm aft of the upper face.
    start = len(p.parts)
    for i,(kind,a) in enumerate((('FuelFlow',(33,60)),('FuelQty',(72,58)),('Oil',(169,191)))):
        p.gauge(kind,191+62*i,-434,*a,od=57.53)
    for sign in (-1,1):
        p.gauge('Hydraulic',130+sign*20,-468,117,side=str(sign),od=37.5)
    for part in p.parts[start:]:
        x,z,d = part.pivot
        part.pivot = (x,z,d+13)


class InstructorAtlas(deck.Atlas):
    """Pack the separate rear inserts at their full native texel pitch.

    Keep the old 4096-wide supersample grid and its even/odd filter phase,
    but use only 2048 rows. Each strip owns the full tile gutters.
    """
    def __init__(self,g):
        super().__init__(g, 'Instructor')
        self.g.ATLAS = self.g.ATLAS[:,:2048]
        # The existing fastener tile at (2780,0) occupies the first 98
        # rows of the lower strip. Adjacent columns do not cross its edge.
        self.strips = dict(left=[0,1,850,2048,5.75],
                           upper=[850,0,2320,1080,6.5],
                           center=[850,1080,1310,1820,7.1],
                           port=[1310,1080,1770,1504,7.1],
                           stbd=[1770,1080,2230,1504,7.1],
                           cheek=[2310,1142,2510,1820,7.1],
                           short=[850,1820,1720,2048,5.75],
                           pressure=[1720,1504,2310,2048,15.8],
                           right=[2320,1,2780,802,7.1],
                           button=[2320,802,2780,1142,9.0],
                           wheels=[2510,1142,2780,2048,8.0],
                           lower=[2780,self.strips['lower'][1],4096,1557,7.1],
                           fuel=[2780,1557,4096,2048,7.1])

    def tile(self,*args,**kw):
        if not hasattr(self,'slot'):
            self.strips['lower'][1] = 0
        tile = super().tile(*args,**kw)
        original = tile.uv
        def rectangular(x,y):
            u,v = original(x,y)
            return u,2*v-1
        tile.uv = rectangular
        return tile


def instructor_decks(g, scene):
    """Share the F-2 dual hardware and keep different equipment on the two carriers."""
    def duplicate(src, parent=None):
        o = src.copy()
        o.name = 'Rear_'+src.name
        scene.collection.objects.link(o)
        o.parent = parent
        if parent is None:
            o.location += EYE
        if 'ocs_control_id' in o:
            o['ocs_control_id'] = 'rear_'+o['ocs_control_id'].removeprefix('front_')
            o['ocs_seat_id'] = 1
            for key in ('ocs_alias_of','ocs_alias_id','ocs_coaxial'):
                if key in o:
                    o[key] = 'rear_'+o[key]
            if o['ocs_control_kind'] == 'indicator_lamp':
                o.data = src.data.copy()
                for slot in o.material_slots:
                    if slot.material and ('Lens' in slot.name or 'lamp' in slot.name.lower()):
                        lens = slot.name==o.get('ocs_lens_material')
                        slot.material = slot.material.copy()
                        if lens:
                            slot.material.name = o['ocs_control_id']+'_LensMat'
                            o['ocs_lens_material'] = slot.material.name
        for child in src.children:
            duplicate(child,o)
        return o

    shared = (set(deck.ORIGINS)-{'flap_position_window_bezel'}) | {
        'Console_left','Console_right','Forward stowage','Radar console','Blanking plate',
        'Anti G test','Left breakers','Oxygen regulator','Caution lights','Map case',
        'Right breakers','Vertical carrier L','Vertical carrier R',
        'Center pedestal','Rudder adjustment','AN ARC-164 UHF',
        'AN ARN-118 TACAN','Navigation mode'}
    for name in sorted(shared):
        obj = duplicate(scene.objects[name])
        if name=='Map case':
            obj.location.y += .20955
    for side in 'lr':
        for seat,other in (('front','rear'),('rear','front')):
            lever = next(o for o in scene.objects if o.get('ocs_control_id') == seat+'_throttle_'+side)
            lever['ocs_linked_control'] = other+'_throttle_'+side

    atlas = InstructorAtlas(g)
    f2.regulator_charts(atlas,scene)
    # The three clipped pedestal cheeks share a sheet. Intercom goes on
    # both port wings, COMM ANT and ejection sequence on alternate right wings.
    f2.radio_wings(atlas)
    g.consolidate()
    duplicate(scene.objects['Intercom'])
    before = {o.name for o in scene.objects}
    deck.pedestal_frame(g,rear=True)
    def plate(strip, name, x, z, w, h, y=682, tilt=90):
        return deck.Panel(atlas,strip,name,(x,y,z),0,size=(w,h),tilt=tilt)

    p = plate('upper','Override',-190,-454,224,104)
    for x,key,word in ((-58,'radar_recon','RADAR'),(-4,'comm_nav','COMM/NAV')):
        p.cover(x,15.5,key+'_override_guard',key+'_override_sw',arrow=True)
        p.label('ON',x,42.4,3.08)
        p.label(word,x,-33.88 if x<-30 else -36.3,3.16)
        if x<-30:
            p.label('RECON',x,-39,3.16)
        p.label('OVERRIDE',x,-44.2 if x<-30 else -42.2,3.14)
    p.line(-28,-45,-28,43)
    p.line(20,-45,20,43)
    p.t.stripe(63,6,48,46,11,g.YELLOW)
    f2.emergency(p,63,6,16)
    p.label('PUSH',63,35,3.02)
    p.label('EMERGENCY',63,-27)
    p.label('ALL JETTISON',63,-35)
    p.finish()
    p = plate('lower','Rear engine start',-349,-554,139,103)
    for x,side in ((-44,'l'),(-17,'r')):
        p.cover(x,-18,'fuel_shutoff_'+side+'_guard','fuel_shutoff_'+side+'_sw')
        p.button(x+57,21,9,key='engine_start_'+side+'_btn')
        p.label('LEFT' if side=='l' else 'RIGHT',x+57,34,2.53)
        p.label('PUSH',x+58.2,1.7,2.58)
        p.label('LEFT' if side=='l' else 'RIGHT',x,10,2.53)
    p.label('FUEL SHUTOFF',-31,17,3)
    p.label('ENGINE START',26,42)
    f2.legend_lens(p,30,-20,38.1,19,'compass_direct_gyro_lamp',
                   'COMPASS|DIRECT|GYRO','yellow',height=3.38)
    p.finish()
    p = plate('lower','Rear oxygen',349,-556,140,99)
    p.gauge(15,-11,28,'LOX')
    deck.inlet(p,-40,13)
    p.finish()
    p = plate('right','Rear jettison',366,-458,42,84)
    p.label('CANOPY',0,31)
    p.label('JETTISON',0,23,2.9)
    deck.canopy_pull(p,atlas,0,-5,'canopy_jettison',.78)
    p.finish()
    p = plate('fuel','Rear fuel lamps',252,-486,162,42)
    for i,word in enumerate(('CENTERLINE|ON','PYLONS|ON','SPARE',
                             'LEFT BOOST|OFF','CROSSFEED|ON','RIGHT BOOST|OFF','SPARE')):
        x = (i%3-1)*41 if i<6 else 0
        y = 12-i//3*12
        lens = f2.legend_lens(p,x,y,40,10.8,'fuel_warning_'+str(i),word,
                              'green' if i<3 else 'yellow',height=2.93)
        lens['ocs_lamp_test_only'] = int(word=='SPARE')
    p.finish()
    f2.sequence(deck.Panel(atlas,'center','Sequence selector',(106,559,-523),0,
                           size=(61,58),tilt=76,fasteners=[(-24,-22)]))
    deck.Panel(atlas,'short','Rear throttle apron',(-355,261.4125,-510.4),3,light=True).finish()
    f2.maneuver(atlas,True)
    deck.Panel(atlas,'upper','Aft service cover',(355,-119.5875,-510.4),3,light=True).finish()
    for x,y,h in ((-355,66.15,152.4),(355,-14.8125,180.975)):
        p = deck.Panel(atlas,'left','Service blank',(x,y,-510.4),round(h/9.525),light=True)
        if x>0:
            for u in (-51,51):
                p.box(u,0,2,5,h-12,5,g.TUB,1)
            p.box(0,0,1,85,h-22,2,g.DARK,.95)
            p.box(0,0,2,81,h-26,2,g.TUB,.93)
        else:
            p.line(-56,0,56,0)
        p.finish()
    atlas.finish()
    g.consolidate()
    for o in scene.objects:
        if o.name in before:
            continue
        if not o.parent:
            o.location += EYE
        if 'ocs_instrument' in o:
            o.name = 'Rear_'+o.name.split('.')[0]
        if 'ocs_control_id' in o:
            key = 'rear_'+o['ocs_control_id']
            o['ocs_control_id'] = key
            o['ocs_seat_id'] = 1
            if 'ocs_coaxial' in o:
                o['ocs_coaxial'] = 'rear_'+o['ocs_coaxial']
            if key in deck.SPEC:
                o['ocs_sound_profile'] = deck.SPEC[key]['ocs_sound_profile']


def close_panel(s):
    """A formed aft flange behind the bezels. Lower returns stop outside both pedal bays."""
    b = Batch(s,'PressureReturn_'+s.suffix)
    # The casting now supports both plates. Keep the 18 mm carrier step.
    for sign in (-1,1):
        b.plate(0,sign*75.6,sign*434.4,[(679,-400),(681,-396.8),(686,-395.5),
                                    (703,-396.5),(705,-399),(705,-401),(681,-401)],BLACK)
        # Return the console apron into an enclosed well below the guard arc.
        b.plate(0,sign*282,sign*435,[(531,-650),(531,-520),(535,-520),
                (539,-525),(546,-594),(550,-603),(555,-606),(683,-606),
                (684,-646),(680,-650)],GRAY)
        b.plate(0,sign*434,sign*441,[(531.4,-645),(531.4,-507),
                (689,-507),(689,-645)],GRAY)
        # Recessed inspection lid. The raised rim surrounds a dark reveal.
        def rim(w,h,z):
            return [(sign*(358+x),608+y,z) for x,y in tub.rounded_outline(w,h,6,2)]
        b.loft([rim(66,49,-606.1),rim(64,47,-603.2),rim(61,44,-603.2),
                rim(60,43,-605.7)],GRAY,cap=False)
        b.block((sign*358,608,-605.6),(121,87,1),SHADOW,5,2,corner_segs=2)
        b.block((sign*358,608,-604.8),(116,82,1.5),GRAY,5,2,corner_segs=2)
        for x in (308,408):
            for v in (575,641):
                b.flush_screw((sign*x,v,-604.05),2,1,3.6)
    from .enclosure import rack_support
    rack_support(b)
    b.emit()


def crown(y):
    """C2 at the apex, negative curvature throughout. Dimensions in mm."""
    q = (y+1150)/1680
    drop = 342-(tub.roof(530)-218)
    b = (.306*1680-2*drop)/4
    a = drop-b
    aft = 580/1680
    c = (38-a*aft**2)/aft**3
    return 342-a*q*q-(b*q**6 if q>=0 else c*(-q)**3)


def tandem(front):
    """A common aft hinge with a stepped pressure seal and an uninterrupted crown."""
    pivot = (0,-1833,-218)
    lid = Batch(front,'TandemCanopy_Clamshell',pivot)
    bed = Batch(front,'Intercockpit_Bulkhead')
    seal = Batch(front,'Weatherstrip')
    pins = Batch(front,'HingePins')
    # The sill break follows the stepped longeron, independently of the spine.
    ribs = [(-1730,-88),(-390,-88),(-310,-112),(-110,-183),(0,-218),(530,-218)]
    def section(y,h,w,z):
        return [(w*cos(i*pi/40),y,h+(z-h)*sin(i*pi/40)) for i in range(41)]
    def breadth(y):
        t = min(1,(y+1730)/200)
        return 436+6*t*(2-t)-max(0,y/530)**2
    def pane(y):
        h = next(h+(y-a)*(k-h)/(b-a) for (a,h),(b,k) in zip(ribs,ribs[1:]) if a<=y<=b)
        return [(x,y,h+dz) for i in range(41)
                for x,dz in [tub.landing(breadth(y),crown(y)-h,i,40,29)]]
    aft = [-1705,-1650,-1580,-1500,-1400,-1280,-1150,-1010,-880]
    front_pane = [-850,-740,-620,-505,-390,-310,-210,-110,0,110,205,290,364,427,482,530]
    ys = aft+front_pane
    tangents = [(crown(b)-crown(a))/(b-a) for a,b in zip(ys,ys[1:])]
    assert all(a>b for a,b in zip(tangents,tangents[1:]))
    assert abs(crown(530)-(tub.roof(530)-218))<1e-8
    assert abs((crown(530.01)-crown(529.99))/.02+.306)<1e-7
    for span in (aft,front_pane):
        lid.loft([pane(y) for y in span],'glass',cap=False,closed=False)
    tub.front_arch(lid)
    tub.mirrors(lid,arch_y=530)
    for y in (-1730,-875):
        h,w = -88,breadth(y+10)
        H = crown(y+10)-h
        # One stepped section. Keep the metal land at +6..+18 for the
        # swivel feet. Return each gasket down a different shoulder.
        core = [(y,w-8,H-8),(y+4,w-1,H-1),(y+16,w-1,H-1),(y+20,w-8,H-8),
                (y+20,405,H-36),(y+18,399,H-41),(y+4,399,H-41),(y,405,H-36)]
        tub.arch(lid,core,GRAY,buried=(0,4),sill=h,clamp=(6,'land'))
        for end,d in ((y,-1),(y+20,1)):
            edge = end+5*d
            rubber = [(end,w-8,H-8),(end+2*d,w+2,crown(end+2*d)-h+2),
                      (edge,breadth(edge),crown(edge)-h),
                      (end+5*d,409,H-32),(end,405,H-36)]
            tub.arch(lid,rubber,RUBBER,buried=(0,),sill=h)
    tub.mirrors(lid,arch_y=-875,sill=-88,land=(399,crown(-865)+88-41))
    # Inset the tail below the arch return. Keep the hinge clear of the aft seal.
    # Turn the lower edge of the travelling diaphragm into the raised
    # deck nose. Only the compressed rubber core crosses the split line.
    lid.plate(1,-1734.8,-1730.7,[(x,z) for x,y,z in section(-1730,-91.7,426,278)],GRAY)
    bed.plate(0,-417,417,[(-1797,-94),(-1742,-94),(-1735,-92.2),(-1732,-91.95),
                          (-1730.7,-91.85),(-1730.7,-171),(-1732,-188),(-1738,-202),
                          (-1753,-218),(-1770,-227),(-1785,-232),(-1797,-232)],GRAY)
    seal.plate(0,-425.7,425.7,[(-1797.8,-94.3),(-1797.8,-92.9),(-1741,-92.9),
                            (-1735,-91.5),(-1732,-91.3),(-1730.82,-91.48),(-1730.82,-94.3)],RUBBER)
    bed.block((0,-380,-475),(890,21,517),GRAY)
    # The top return follows the inclined sill out to its inboard web.
    bed.loft([[(x,y,z) for x,z in ((-426,-223),(426,-223),(426,top-2),
              (423,top),(400,top), (390,-96.6),(-390,-96.6),(-400,top),
              (-423,top),(-426,top-2))]
              for y,top in ((-388,-96.6),(-368,-102.6))],BLACK)
    # Fixed windblast screen. The clear pane shares the frame's inner
    # arc and terminates in its sill channel behind the front headrest.
    screen = Batch(front,'Intercockpit_Windblast_Screen')
    def hoop(w,height,y):
        return [(w*cos(i*pi/28),y,-101+height*sin(i*pi/28)) for i in range(29)]
    from .enclosure import (windblast, tail_frame, catch_tongue,
                            rail_clamps, hinge_casting)
    windblast(bed)
    tail_frame(lid,bed)
    screen.face(screen.ring(hoop(377,285,-371)),'glass')
    screen.emit()
    for sign in (-1,1):
        def rail(data,shape):
            return [[(sign*x,y,h+dz) for x,dz in shape] for y,h in data]
        stations = [(-1735,-88),*ribs[1:],(tub.JOINT,-218)]
        sill = rail(stations,[(413,4),(417,2),(449,2),(451,4),(451,22),
                              (446,29),(419,29),(413,23)])
        # Touch the fixed shoe only along the inboard edge. Relieve the
        # end face by 0.19 mm across the width, clear of the fixed bow.
        sill[-1] = [(x,y-.005*(abs(x)-413),z) for x,y,z in sill[-1]]
        lid.loft(sill,TRIM)
        rail_clamps(lid,sign,stations)
        for y,h in ((248,-218),(-1182,-88)):
            catch_tongue(lid,sign,y,h)
        # Slightly crowned faces compress into both lands. The broad
        # shoulders stay full-height throughout the changes in sill slope.
        seal.loft(rail([(-1730.72,-88),*ribs[1:],(552.1,-218)],
                       [(420,-6.9),(423,-8.08),(438,-8.37),(453,-8.1),
                        (454,-6.8),(454,.15),(451,2.05),(437,2.3),
                        (421,2.08),(420,1.15)]),RUBBER)
        # Radiused windblast-frame foot, fading into the sloping cap.
        bed.loft([[(sign*x,y,z) for x,z in (
            (382,-104),(382,-72),(388,-72),(389.7,-78),(392,h+9.5),
            (395,h+6.5),(400,h+3.6),(406,h+2),(413,h+1),(422,h+.4),(425,-104))]
            for y,h in ((-390.4,-88),(-365.2,-95.44))],BLACK)
        bed.group = 'longeron'
        bed.loft([[(sign*x,y,z) for x,z in ((421,-236),(457,-236),(457,h-11),
                    (454,h-8),(424,h-8),(421,h-11))] for y,h in ribs[1:5]],
                 GRAY,cap=False,buried=(1,))
        bed.block((sign*436,-380,-165),(34,18,119),GRAY)
        hinge_casting(lid,bed,pins,sign)
        bed.group = 'longeron'
        for y in range(-1620,519,129):
            h = next(a[1]+(b[1]-a[1])*(y-a[0])/(b[0]-a[0])
                     for a,b in zip(stations,stations[1:]) if a[0]<=y<=b[0])
            lid.flush_screw((sign*413,y,h+13),0,-sign,3.6)
    bed.emit()
    pins.emit()
    seal.emit()
    lid.emit(('tandem_canopy','axis_lever',38.,'canopy_latch_heavy','0.0,1.0'))


def airframe(out):
    front = tub.build_tub_canopy_pedals(scratch=out,tandem=True)
    rear = tub.build_tub_canopy_pedals(seat_id=1,mats=front.mats,tandem=True)
    for s in (front,rear):
        close_panel(s)
        build_b8_stick(seat_id=s.seat,detail='assembly',installed=True)
        build_improved_ejection_seat(seat_id=s.seat,detail='assembly',installed=True)
    tandem(front)
    return front,rear
