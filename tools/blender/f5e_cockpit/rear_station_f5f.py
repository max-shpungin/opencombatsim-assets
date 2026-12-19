"""USAF F-2 tandem installation. Dimensions in local design-eye mm.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from math import cos, sin, pi
import bpy
from mathutils import Vector
from . import DESIGN_EYE_REAR_M, MAIN_PANEL_Y_M
from . import front_consoles_pedestal as deck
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
    p.fixed.block(0,-82,30,5,5,40,'rim',2)
    p.indexer(0,-47)
    p.scope(69,-289,face=19)
    # One engraved face, with a turned reflector and a domed filter per mode.
    modes = ((49,'MSL','fcs'),(73,'DF','camera'),(97,'GUNS','mode'),(121,'MAN',None))
    plate = p.part('VideoTrimPlate')
    plate.block(69,-180,150,61,0,5.5,'rim',3,.7,mounted=True)
    t = p.tiles['VideoTrim'] = main.Tile(147,58,3.4,(33,35,38))
    t.text('VIDEO',-51,16,4)
    t.text('TRIM',-51,10,4)
    t.line((-31,-23),(-31,23),.55)
    for x,word,_ in modes:
        t.text(word,x-69,10,3.8)
    t.ink()
    plate.graphic(t,69,-180,147,58,5.56)
    for x in (0,138):
        for z in (-155,-205):
            p.screw(x,z,5.5,2.8)
    p.knob('video_trim',18,-188,5.5,10,16,'ivory')
    for x,word,code in modes:
        z = -189
        plate.wheel(x,z,[(8.6,5.45),(8.6,9),(7.9,9.8),(6.5,9.8),
                         (6,9.15),(6,7.7)],'oxide',20,False)
        key = code+'_lamp' if code else 'ManualFilter'
        if code:
            lamp = p.lamp(key,(x,z,7.7),'amber','F2_'+code)
        else:
            # Fig 1-14 has four windows. Only three have simulator bindings.
            lamp = plate
            p.m[key] = p.m['amber'].copy()
        bs = p.m[key].node_tree.nodes['Principled BSDF'].inputs
        bs['Roughness'].default_value = .14
        bs['Base Color'].default_value = (.36,.108,.009,1)
        lamp.wheel(x,z,[(6.05,7.65),(5.96,9),(4.6,9.8),(2.5,10.3)],key,20,caps='front')
    for x,side in [(-86,'l'),(114,'r')]:
        key = 'fire_'+side+'_lamp'
        lamp = p.lamp(key,(x,-134,0),'red','F2_Fire_'+side)
        lamp.block(x,-134,49,21,0,5,key)
        p.label(lamp,'FIRE',x,-134,44,17,5.1,6,(122,35,25))
    caution = p.button('master_caution_btn',(-32,-134,0),2)
    caution.block(-32,-134,49,22,0,6,'knob')
    p.label(caution,'MASTER|CAUTION',-32,-134,45,19,6.1,4,main.BLACK,main.GOLD)
    for i,side in enumerate(('_L','_R')):
        for j,(kind,a) in enumerate((('RPM',3),('EGT',89),('Nozzle',10))):
            p.gauge(kind,276+66*i,-222-j*67,a+i*2,side=side)
    for x in (243,309,375):
        for z in (-188,-255.5,-322.5,-389):
            p.screw(x,z,0,2.65)
    # Fig 1-14 locates the auxiliary doors indicator above the engine pair.
    aux = p.part('AuxIntakeDoors')
    aux.block(292,-170,96,25,0,5.5,'flat',4)
    aux.disc(258,-170,9,5.4,6.9,'oxide')
    aux.graphic(p.tiles['drum'],258,-170,15,15,6.95,24)
    p.label(aux,'AUX INTAKE DOORS',303,-170,63,12,5.6,3.8)
    # Fig 1-20. Lower vertical carrier starts 18 mm aft of the upper face.
    start = len(p.parts)
    for i,(kind,a) in enumerate((('FuelFlow',(33,60)),('FuelQty',(72,58)),('Oil',(169,191)))):
        p.gauge(kind,186+65*i,-439,*a,od=57.53)
    for sign in (-1,1):
        p.gauge('Hydraulic',126+sign*21,-468,117,side=str(sign),od=37.5)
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
                           center=[850,1080,2320,1820,7.1],
                           short=[850,1820,2320,2048,5.75],
                           right=[2320,1,2780,2048,7.1],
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
            if o['ocs_control_kind'] == 'indicator_lamp':
                o.data = src.data.copy()
                for slot in o.material_slots:
                    if slot.material and ('Lens' in slot.name or 'lamp' in slot.name.lower()):
                        slot.material = slot.material.copy()
        for child in src.children:
            duplicate(child,o)
        return o

    shared = set(deck.ORIGINS) | {
        'Console_left','Console_right','Forward stowage','Radar console','Blanking plate',
        'Anti G test','Left breakers','Oxygen regulator','Caution lights','Lighting','Map case',
        'Service cover','Right breakers','Vertical carrier L','Vertical carrier R',
        'Center pedestal','Rudder adjustment','AN ARC-164 UHF',
        'AN ARN-118 TACAN','Pedestal breakers'}
    for name in sorted(shared):
        obj = duplicate(scene.objects[name])
        if name in ('Lighting','Map case'):
            obj.location.y += .180975
    for side in 'lr':
        for seat,other in (('front','rear'),('rear','front')):
            lever = next(o for o in scene.objects if o.get('ocs_control_id') == seat+'_throttle_'+side)
            lever['ocs_linked_control'] = other+'_throttle_'+side

    before = {o.name for o in scene.objects}
    deck.pedestal_frame(g,rear=True)
    atlas = InstructorAtlas(g)
    def plate(strip, name, x, z, w, h, y=682, tilt=90):
        return deck.Panel(atlas,strip,name,(x,y,z),0,size=(w,h),tilt=tilt)

    p = plate('upper','Override',-190,-454,224,104)
    for x,key,word in ((-53,'radar_recon','RADAR/RECON'),(-4,'comm_nav','COMM/NAV')):
        p.cover(x,0,key+'_override_guard',key+'_override_sw',arrow=True)
        p.label('ON',x,31)
        p.label(word,x,-33,3.4)
        p.label('OVERRIDE',x,-40,3.1)
    p.line(-28,-45,-28,43)
    p.line(20,-45,20,43)
    p.t.stripe(63,6,48,46,11,g.YELLOW)
    p.button(63,6,16,g.GOLD,key='emer_all_jett_btn')
    p.label('EMERGENCY',63,-27)
    p.label('ALL JETTISON',63,-35)
    p.finish()
    p = plate('lower','Rear engine start',-349,-554,139,103)
    for x,side in ((-44,'l'),(-17,'r')):
        p.cover(x,-18,'fuel_shutoff_'+side+'_guard','fuel_shutoff_'+side+'_sw')
        p.button(x+57,21,9,key='engine_start_'+side+'_btn')
        p.label(side.upper(),x+57,34)
    p.label('FUEL SHUTOFF',-31,12,3)
    p.label('ENGINE START',26,42)
    p.label('COMPASS',30,-14)
    p.label('DIRECT GYRO',30,-22)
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
    p = plate('fuel','Rear fuel lamps',248,-489,166,30)
    for i,word in enumerate(('FUEL LOW','BOOST','BALANCE')):
        x = (i-1)*48
        tile = atlas.tile('upper',44,13,(74,44,18),.31)
        tile.legend(word,0,0,3.85)
        tile.bake(ink=(255,195,97),grain=0)
        p.box(x,0,1.6,46.5,16,3.2,g.DARK,.8)
        lamp = g.plate(p.root,word,(x,0,2.05),g.rect(43,12.5),3.5,
                       g.CAP,.55,tile=tile)
        deck.bind(lamp,'fuel_warning_'+str(i),'indicator_lamp','z',0,'0.0,1.0','silent_lamp')
        atlas.lenses.append(lamp)
    p.finish()
    p = plate('center','Rear intercom',0,-588,145,28,537,76)
    p.toggle(-47,0,key='intercom_sw')
    p.label('INTERCOM',-15,0)
    p.finish()
    p = plate('center','Sequence selector',106,-523,61,58,559,76)
    p.knob(0,-4,0,10,g.BONE,key='ejection_sequence',span=80,stops='0.0,0.5,1.0')
    p.label('EJECT SEQ',0,19,3.2)
    p.label('BOTH',-17,-18,2.6)
    p.label('SOLO',17,-18,2.6)
    p.box(0,0,-22,61,58,30,g.TUB,2)
    p.finish()
    p = plate('short','Manoeuvre',-355,-510.4,145.67,28,261.4125,0)
    p.toggle(-40,0,key='aoa_manuv_sw')
    p.label('AOA MANUV',0,0)
    p.finish()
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
        if 'ocs_control_id' in o:
            key = 'rear_'+o['ocs_control_id']
            o['ocs_control_id'] = key
            o['ocs_seat_id'] = 1
            if key in deck.SPEC:
                o['ocs_sound_profile'] = deck.SPEC[key]['ocs_sound_profile']


def close_panel(s):
    """A formed aft flange behind the bezels. Lower returns stop outside both pedal bays."""
    b = Batch(s,'PressureReturn_'+s.suffix)
    # The casting now supports both plates. Keep the 18 mm carrier step.
    for sign in (-1,1):
        b.plate(0,sign*76,sign*435,[(679,-400),(681,-396.8),(686,-395.5),
                                    (703,-396.5),(705,-399),(705,-401),(681,-401)],BLACK)
        # Return the console apron into an enclosed well below the guard arc.
        b.plate(0,sign*282,sign*435,[(531,-650),(531,-520),(535,-520),
                (539,-525),(546,-594),(550,-603),(555,-606),(683,-606),
                (684,-646),(680,-650)],GRAY)
        b.plate(0,sign*434,sign*441,[(531,-645),(531,-507),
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
        tub.arch(lid,core,GRAY,buried=(0,4),sill=h)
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
    bed.loft([[(w*cos(i*pi/28),y,-101+height*sin(i*pi/28)) for w,height,y in
              ((377,285,-378),(388,297,-378),(390,299,-375),(390,299,-367),
               (387,296,-365),(377,285,-365))] for i in range(29)],BLACK)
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
        lid.plate(0,sign*427,sign*441,[(-1845,-218),(-1821,-218),(-1816,-83),
                                           (-1716,-79),(-1716,-64),(-1845,-82)],GRAY)
        bed.plate(0,sign*409,sign*425,[(-1850,-232),(-1780,-256),(-1780,-184),
                                          (-1826,-201),(-1850,-208)],GRAY)
        lid.turn((sign*435,-1833,-218),0,[(-9,14),(9,14)],TRIM,20)
        bed.group = 'hinge'
        pins.turn((sign*435,-1833,-218),0,[(-25,7),(25,7)],STEEL,16)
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
