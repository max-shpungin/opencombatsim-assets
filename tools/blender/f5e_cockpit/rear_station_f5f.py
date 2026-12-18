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
    p = front.repeater = main.Panel(root, front.m.copy())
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
    p.fixed.block(0,-99,27,28,-7,31,'rim',3)
    p.indexer(0,-56)
    p.scope(69,-289)
    p.fixed.block(69,-174,150,70,0,15,'rim',6)
    p.label(p.fixed,'VIDEO TRIM     FCS     CAMERA     MODE',69,-168,138,12,15.1,3.5)
    p.knob('video_trim',16,-190,15,8,14,'ivory')
    for x,code in [(49,'fcs'),(85,'camera'),(120,'mode')]:
        lamp = p.lamp(code+'_lamp',(x,-190,15),'amber','F2_'+code)
        lamp.disc(x,-190,5,15,18,code+'_lamp',16)
    for x,side in [(-86,'l'),(194,'r')]:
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
        'Center pedestal','Pedestal frame','Rudder adjustment','AN ARC-164 UHF',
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
    atlas = deck.Atlas(g, 'Instructor')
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
    p.disc(-40,13,16,4,g.VOID,n=24)
    g.collar(p.root,(-40,13,0),17,15,6,g.STEEL)
    for u in range(-12,13,4):
        p.box(-40+u,13,5,1,2*(225-u*u)**.5,1.5,g.GRAPHITE)
    p.finish()
    p = plate('lower','Rear jettison',366,-458,42,84)
    p.label('CANOPY',0,31)
    p.label('JETT',0,23)
    p.button(0,-8,11,g.RED,key='canopy_jettison')
    p.finish()
    p = plate('lower','Rear fuel lamps',248,-489,166,30)
    for i,word in enumerate(('FUEL LOW','BOOST','BALANCE')):
        x = (i-1)*48
        lamp = g.block(p.root,word,(x,0,1),(44,12,2),g.AMBER,.4)
        deck.bind(lamp,'fuel_warning_'+str(i),'indicator_lamp','z',0,'0.0,1.0','silent_lamp')
        p.label(word,x,-9,2.8)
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
    p = plate('left','Manoeuvre',-355,-510.4,145.67,28,261.4125,0)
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
        b.plate(0,sign*76,sign*407,[(679,-400),(681,-396.8),(686,-395.5),
                                    (703,-396.5),(705,-399),(705,-401),(681,-401)],BLACK)
        # Fold the console cheeks into the deck behind the last usable bay.
        b.block((sign*354,602,-613),(142,144,12),TRIM)
        for x in (284,420):
            b.plate(0,sign*x,sign*(x+3),[(532,-594),(532,-614),(672,-614),
                                         (672,-600),(659,-594)],GRAY)
        for v in (553,644):
            b.flush_screw((sign*293,v,-607),2,1,3.6)
    if s.seat:
        b.block((0,773,-100),(245,180,12),BLACK,4)
    b.emit()


def tandem(front):
    """A common aft hinge with a stepped pressure seal and an uninterrupted crown."""
    pivot = (0,-1833,-218)
    lid = Batch(front,'TandemCanopy_Clamshell',pivot)
    bed = Batch(front,'Intercockpit_Bulkhead')
    seal = Batch(front,'Weatherstrip')
    pins = Batch(front,'HingePins')
    # Y, sill, half breadth, crown. Both faces use the windscreen's 40 shared chords.
    ribs = [(-1730,-88,436,304),(-1670,-88,440,315),(-1530,-88,442,332),
            (-1380,-88,442,339),(-1150,-88,442,342),(-910,-88,442,340),
            (-874,-88,442,339),(-830,-88,442,337),(-620,-88,442,328),
            (-390,-88,442,314),(-310,-112,442,307),(-110,-183,442,282),
            (0,-218,442,262),(190,-218,442,242),(350,-218,441,220),
            (461,-218,441,201),(530,-218,441,tub.roof(530)-218)]
    def section(y,h,w,z):
        return [(w*cos(i*pi/40),y,h+(z-h)*sin(i*pi/40)) for i in range(41)]
    # End the glazing on each gasket. No pane continues through the metal.
    ribs[6] = (-875,*ribs[6][1:])
    for start,end,first,last in ((0,6,-1705,-880),(6,16,-850,530)):
        stations = [(first,*ribs[start][1:]),*ribs[start+1:end],(last,*ribs[end][1:])]
        lid.loft([section(*r) for r in stations],'glass',cap=False,closed=False)
    tub.front_arch(lid)
    tub.mirrors(lid,arch_y=530)
    for y,h,w,z in (ribs[0],(-875,*ribs[6][1:])):
        H = z-h
        # One stepped section. Keep the metal land at +6..+18 for the
        # swivel feet. Return each gasket down a different shoulder.
        core = [(y,w-8,H-8),(y+4,w-1,H-1),(y+16,w-1,H-1),(y+20,w-8,H-8),
                (y+20,405,H-36),(y+18,399,H-41),(y+4,399,H-41),(y,405,H-36)]
        tub.arch(lid,core,GRAY,buried=(0,4),sill=h)
        for end,d in ((y,-1),(y+20,1)):
            rubber = [(end,w-8,H-8),(end+2*d,w+2,H+2),(end+5*d,w,H),
                      (end+5*d,409,H-32),(end,405,H-36)]
            tub.arch(lid,rubber,RUBBER,buried=(0,),sill=h)
    tub.mirrors(lid,arch_y=-875,sill=-88,land=(399,386))
    # Inset the tail below the arch return. Keep the hinge clear of the aft seal.
    lid.plate(1,-1734,-1731,[(x,z) for x,y,z in section(-1730,-86,410,278)],GRAY)
    bed.block((0,-1765,-158),(828,66,132),GRAY)
    seal.block((0,-1766,-90.5),(826,68,2.6),RUBBER)
    bed.block((0,-380,-475),(890,21,517),GRAY)
    bed.block((0,-378,-160),(831,20,126),BLACK)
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
            return [[(sign*x,y,h+dz) for x,dz in shape] for y,h,_,_ in data]
        stations = ribs+[(550,-218,441,180)]
        lid.loft(rail(stations,[(413,4),(417,2),(449,2),(451,4),(451,22),
                                (446,29),(419,29),(413,23)]),TRIM)
        # A compression bead touches the rail along one edge. Faces to
        # either side slope away, avoiding any overlapping contact planes.
        seal.loft(rail(ribs+[(548.5,-218,441,180)],[(422,-6),(437,-8),(455,-6),(451,-1),
                                 (440,.1),(436,2),(432,.1),(418,-1)]),RUBBER)
        bed.group = 'longeron'
        bed.loft([[(sign*x,y,z) for x,z in ((421,-236),(457,-236),(457,h-11),
                    (454,h-8),(424,h-8),(421,h-11))] for y,h,_,_ in ribs[9:13]],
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
        build_b8_stick(seat_id=s.seat,detail='assembly')
        build_improved_ejection_seat(seat_id=s.seat,detail='assembly',installed=True)
    tandem(front)
    return front,rear
