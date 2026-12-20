"""USAF F-2 tandem installation. Dimensions in local design-eye mm.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from .f2_canopy import tandem, crown
import bpy
from mathutils import Vector
from . import DESIGN_EYE_REAR_M, MAIN_PANEL_Y_M
from . import front_consoles_pedestal as deck
from . import avionics as f2
from . import front_main_panel as main
from . import tub_canopy_pedals as tub
from .tub_canopy_pedals import Batch, BLACK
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
    # The upper row steps one quarter flange inboard. Keep the space
    # below the clock clear as on both Fig 1-8 and Fig 1-14. Positions
    # are visual fits around standard size instruments, in local mm.
    for kind, x, z, a in [('Airspeed',-158,-197,(9,)), ('Attitude',-71,-197,()),
                          ('Altimeter',-177,-285,(83,)), ('HSI',-90,-285,())]:
        p.gauge(kind,x,z,*a,primary=True)
    for i,(kind,a) in enumerate([('AOA',(127,)),('Standby',()),('VSI',(-87,)),('Accel',(-46,-101))]):
        p.gauge(kind,-192+66*i,-363,*a)
    p.gauge('Clock',7,-204,54,-61)
    p.gauge('Trim',-89,-132,-79,od=37.5)
    from . import annunciators as lamps
    # Seat the 66 mm case directly on the -93 mm land of the raised
    # shoe in enclosure.aft_brow. A taller riser blocks the sightline
    # through the lower opening of the front bow.
    p.indexer(0,-60.)
    p.scope(127,-292,face=19)
    lamps.video(p,127,-184)
    for x in (-143,134):
        lamps.fire(p,x,-134,True)
    lamps.master(p,-36,-134,True)
    for i,side in enumerate(('_L','_R')):
        for j,(kind,a) in enumerate((('RPM',3),('EGT',89),('Nozzle',10))):
            p.gauge(kind,261+66*i,-238-j*63,a+i*2,side=side,od=60.3)
    for x in (228,294,360):
        for z in (-206.5,-269.5,-332.5,-395):
            p.screw(x,z,0,2.65)
    # The five-sided door plate follows the angled shoulder. Preserve
    # space between the indicator, top stud at 228 and upper RPM pair.
    aux = p.part('AuxIntakeDoors')
    aux.solid([(215,-202),(310,-202),(310,-188),(234,-156),
               (219,-151),(215,-154)],0,5.5,'flat')
    aux.disc(244,-184,9,5.37,6.9,'oxide')
    lamps.aux(p,244,-184)
    p.label(aux,'AUX|INTAKE|DOORS',275,-190,36,19,5.6,3.97)
    for x,z in [(224,-164),(301,-194)]:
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
            for key in ('ocs_alias_of','ocs_alias_id','ocs_coaxial','ocs_press_id'):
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
            if src.name=='throttle_quadrant_e3' and child.name.startswith('ThrottleLever_'):
                # The aft handles have plain shanks and spring-centred
                # switches. Give them their own casting and artwork.
                scene.objects['Rear_'+child.name].parent = o
            else:
                duplicate(child,o)
        return o

    shared = (set(deck.ORIGINS)-{'flap_position_window_bezel'}) | {
        'Console_left','Console_right','Forward stowage','Radar console','Blanking plate',
        'Anti G test','Oxygen regulator','Caution lights',
        'Vertical carrier L','Vertical carrier R',
        'Center pedestal','Rudder adjustment','AN ARC-164 UHF',
        'AN ARN-118 TACAN','Navigation mode'}
    for name in sorted(shared):
        if name=='Vertical carrier L':
            # No instructor-side alternate gear pull on the F-2.
            shell=g.pivot('Rear_'+name,None,(scene.objects[name].location+EYE)*1000)
            deck.vertical_stock(g,shell,-1)
            continue
        obj = duplicate(scene.objects[name])
        if name=='landing_gear_subpanel':
            obj.location.x += main.F2_GEAR_INSET*.001
        if name=='Anti G test':
            obj.location.y = EYE.y-.019575
        if name=='Blanking plate':
            obj.location.y = EYE.y+.1185375
    right_blank=duplicate(scene.objects['Blanking plate'])
    from . import f2_console as console
    shift=console.ADDED*console.PITCH
    right_blank.location=EYE+Vector((.355,.1756875+shift*.001,-.5104))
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
        p.cover(x,15.5,key+'_override_guard',key+'_override_sw')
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
    p = deck.Panel(atlas,'lower','Rear engine start',(-349,682,-554),0,
                   size=(139,103),tilt=90)
    f2.shutoff(p,-44,-17,-18,-.53)
    for x,side in ((-44,'l'),(-17,'r')):
        p.button(x+57,21,9,key='engine_start_'+side+'_btn')
        p.label('LEFT' if side=='l' else 'RIGHT',x+57,35.5,2.53)
        p.label('PUSH',x+57,5.7,2.58)
    p.line(-55.5,15.12,-10,15.12)
    p.line(-10,15.12,-4.41,3.5)
    p.line(-4.41,3.5,4.1,3.5)
    p.line(4.1,3.5,5.24,-.84)
    p.line(5.24,-.84,18.18,-.84)
    p.line(30.82,-.84,46.93,-.84)
    p.label('ENGINE START',26,42)
    p.box(30,-20,-2.75,40.6,21.52,5.5,g.GRAPHITE,.42)
    f2.lamp_mask(p,(30,-20),(38.1,19),(38.89,19.82),1,1)
    f2.legend_lens(p,30,-20,38.1,19,'compass_direct_gyro_lamp',
                   'COMPASS|DIRECT|GYRO','yellow',height=3.38)
    p.finish()
    p = plate('lower','Rear oxygen',349,-556,140,99)
    from .f2_air import release, oxygen_base
    oxygen_base(p,True)
    p.gauge(15,-11,28,'LOX')
    release(p,1)
    p.finish()
    p = plate('fuel','Rear fuel lamps',238,-486,134,42)
    for y,n in ((12,3),(0,3),(-12,1)):
        f2.lamp_mask(p,(0,y),(40,10.8),(41,11.5),n,1)
    for i,word in enumerate(('CENTERLINE|ON','PYLONS|ON','SPARE',
                             'LEFT BOOST|OFF','CROSSFEED|ON','RIGHT BOOST|OFF','SPARE')):
        x = (i%3-1)*41 if i<6 else 0
        y = 12-i//3*12
        lens = f2.legend_lens(p,x,y,40,10.8,'fuel_warning_'+str(i),word,
                              'green' if i<3 else 'yellow',height=2.93)
        lens['ocs_lamp_test_only'] = int(word=='SPARE')
    p.finish()
    position=(106,559+deck.F2_RACK_ADVANCE_MM,-523)
    f2.sequence(deck.Panel(atlas,'center','Sequence selector',position,0,
                           size=(61,58),tilt=76,fasteners=[(-24,-22)]))
    deck.Panel(atlas,'short','Rear throttle apron',(-355,261.4125,-510.4),3,light=True).finish()
    f2.maneuver(atlas,True)
    from . import breaker_bank as bank
    deck.Panel(atlas,'left','Service blank',(-355,51.8625,-510.4),9,light=True).finish()
    bank.map_case(deck.Panel(atlas,'left','Rear_Map case',(355,37.575+.5*shift,-510.4),
                             24+console.ADDED,light=True))
    port=bank.console(g,'aft_port',-355,-48.15)
    star=bank.console(g,'aft_star',355,-76.725)
    assert abs(port-star)<.001 and abs(star+343.425)<.001
    bank.shelf_equipment(atlas)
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
    console.instal_starboard(scene,right_blank.name)


def close_panel(s):
    """A formed aft flange behind the bezels. Lower returns stop outside both pedal bays."""
    b = Batch(s,'PressureReturn_'+s.suffix)
    # The casting now supports both plates. Keep the 18 mm carrier step.
    # At the corner its 2.2 mm bevel comes up short of the liner. Carry
    # the flange across the joint and bury the end 0.66 mm in the fixed
    # return. The end cap cannot lie in either casting's 435 mm plane.
    # The aft lip stays at -401. Roll the hidden heel down 1.08 mm
    # so the sheet also laps the lowest point of the corner break.
    for sign in (-1,1):
        b.plate(0,sign*75.6,sign*435.66,[(679,-400),(681,-396.8),(686,-395.5),
                                    (703,-396.5),(705,-399),(705,-402.08),(681,-401)],BLACK)
    from .f2_console import forward_returns
    forward_returns(b)
    from .enclosure import rack_support
    rack_support(b)
    from .f2_air import panel_air
    panel_air(b)
    b.emit()


def airframe(out, stick_check=None, seat_check=None):
    front = tub.build_tub_canopy_pedals(scratch=out,tandem=True)
    rear = tub.build_tub_canopy_pedals(seat_id=1,mats=front.mats,tandem=True)
    for s in (front,rear):
        close_panel(s)
        rig = build_b8_stick(seat_id=s.seat,detail='assembly',installed=True)
        if stick_check:
            stick_check(rig)
        chair = build_improved_ejection_seat(seat_id=s.seat,detail='assembly',installed=True)
        if seat_check:
            seat_check(chair)
    tandem(front,rear)
    return front,rear
