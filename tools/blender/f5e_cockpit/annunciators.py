"""F-2 front panel and instructor repeater. All distances in panel millimetres.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

A control may own a printed or moulded emitting lens. Emission is a separate
state channel even on pushlights. Retain legacy asset material names, including
the indexers, but encode the actual F-2 lens response in linear RGB.
"""
import json
from math import atan2, cos, sin, tau

import numpy as np

from .front_main_panel import BLACK, INK, PALE, GOLD, Tile, enamel, radial, rounded, xyz
from .instrument_art import Scale
from .instruments import counter, flag_sheet, shared, signal, sleeve, glazing
from ocs_loft.subd_cage import loft_station_profiles

EMISSION = dict(red=(1.,.026,.006), amber=(1.,.43,.009), yellow=(1.,.71,.013),
                white=(1.,.97,.84), green=(.033,1.,.19))
DARK = (30,32,34)


def lens(panel, part, color, *, printed=True, material=None):
    """Make the last face or a whole dedicated material the emitting element."""
    binding,travel,old = panel.bindings[part]
    key = binding['control_id']
    # Defer copies of engraved art until the shared atlas itself is bound.
    if printed:
        part.mats[-1] = key
        panel.emitters[key] = (old or part.name+'_Lens',color)
        name = panel.emitters[key][0]
    else:
        mat = panel.m[key] if not material else material
        name = mat.name
        mat['ocs_lens_rgb'] = EMISSION[color]
    part.extras.update(ocs_lens_color=color,ocs_legend_lens=int(printed))
    panel.bindings[part] = (binding,travel,name)


def finish_lenses(panel):
    for key,(name,color) in panel.emitters.items():
        # A temporary enamel created when the legacy ID was allocated can go.
        if key in panel.m and panel.m[key].name == name:
            panel.m[key].name = 'Unused carrier'
        mat = panel.m[key] = panel.m['print'].copy()
        mat.name = name
        mat['ocs_lens_rgb'] = EMISSION[color]
        assert mat.name == name, (key,name,mat.name)


def slot_tile():
    t = Tile(8,8,9,(136,139,143))
    t.metal,t.rough = .7,.37
    t.arc(3.44,stroke=.26)
    t.ink((193,197,201))
    t.line((-3.68,.09),(3.68,.09),1.38)
    t.ink((202,206,210))
    t.line((-3.64,0),(3.64,0),1.13)
    t.ink((22,24,26),.38)
    return t


def indexer(panel,x,z,*,pilot=False):
    """F-2 indexers, Figs 1-13, 1-14 and 1-56. Keep the integration IDs.
    The pilot assembly has a deeper case and a single shared visor.
    """
    p = panel.part('AOA_Indexer',(x,z,0))
    if pilot:
        from .f2_combiner import pilot_box
        pilot_box(p,x,z)
    else:
        p.block(x,z,19.6,66,8,38,'grip',1.55,.53)
    slot = shared(panel.tiles,'indexer slot',slot_tile)
    dx = 43.07 if pilot else 0.
    for side in (-1,1):
        if pilot:
            y = z+side*28.84
            p.wheel(x,y,[(3.14,81.1),(3.11,81.88),(2.72,82.23)],'oxide',12,False)
            p.graphic(slot,x,y,5.44,5.44,82.23,12,-side*60)
        else:
            y = z+side*28.62
            p.wheel(x,y,[(3.66,37.94),(3.62,38.7),(3.13,39.15)],'oxide',12,False)
            p.graphic(slot,x,y,6.26,6.26,39.15,12,-side*60)
    for sense,state,legacy,color,glass in (
            (1,'slow','green','red',(.6,.025,.008)),
            (0,'onspeed','amber','green',(.025,.30,.067)),
            (-1,'fast','red','yellow',(.68,.44,.012))):
        h = z+sense*16.48
        def ring(w,b,r,d):
            row = []
            for i,(sx,sz) in enumerate(((1,-1),(1,1),(-1,1),(-1,-1))):
                for j in range(4):
                    a = (i-1+j/3)*tau/4
                    row.append((x+sx*(w-r)+r*cos(a),h+sz*(b-r)+r*sin(a),d+dx))
            return p.points(row)
        if not pilot:
            # Rolled edge, retaining lip and the inner return to the flat mask.
            last = ring(9.55,7.74,1.96,37.94)
            for profile,finish in (((9.97,8.04,2.3,40.75),'knob'),
                                   ((9.48,7.78,2.14,41.35),'rim'),
                                   ((8.57,7.04,1.94,41.35),'knob'),
                                   ((8.12,6.68,1.81,40.28),'oxide'),
                                   ((7.47,6.16,1.52,39.22),'shadow')):
                edge = ring(*profile)
                p.bridge(last,edge,finish)
                last = edge
            p.face(last,'shadow')
        cid = 'aoa_'+state+'_lamp'
        lamp = panel.lamp(cid,(x,h,39.28+dx),legacy,'AOA_'+state.title())
        lens(panel,lamp,color,printed=False)
        bs = panel.m[cid].node_tree.nodes['Principled BSDF'].inputs
        # The unpowered mask is seen through a smoked filter. A saturated
        # diffuser makes all three cues look active even without current.
        # Keep the original emission address and full powered colour.
        bs['Base Color'].default_value = (*(0.009+.085*c for c in glass),1.)
        bs['Metallic'].default_value = 0.
        bs['Roughness'].default_value = .39
        bs['Emission Color'].default_value = (*glass,1.)
        bs['Emission Strength'].default_value = 0
        # Broken chevrons and interrupted ring. The dark gap is part of
        # each optical mask, including at the on-speed horizontal split.
        for sign in (-1,1):
            if sense:
                a,b = (sign*1.91,-sense*3.47),(sign*5.46,sense*3.62)
                az = atan2(b[1]-a[1],b[0]-a[0])
                cap = []
                for i,(u,v) in enumerate((a,b)):
                    for j in range(5):
                        t = az+(2*i+1+j/2)*tau/4
                        cap.append((x+u+1.01*cos(t),h+v+1.01*sin(t),39.29+dx))
                lamp.face(lamp.points(cap),cid)
            else:
                bands = []
                for r in (5.42,3.42):
                    r0 = (r*r-.47**2)**.5
                    a = atan2(.47,r0)
                    bands.append(lamp.points((x+sign*r*cos(t),h+sign*r*sin(t),39.29+dx)
                                 for t in np.linspace(a,tau/2-a,17)))
                for i in range(16):
                    lamp.face([bands[0][i],bands[0][i+1],bands[1][i+1],bands[1][i]],cid)
        key = 'Filter_'+('amber' if color=='yellow' else color)
        if key not in panel.m:
            tint = tuple(.023+.31*c for c in glass)
            panel.m[key] = enamel('AOA dome '+key[7:],tint,.115,.06,.27)
        band = ring(8.12,6.68,1.81,38.69 if pilot else 40.28)
        rim = ring(8.02,6.59,1.73,41.1)
        cap = ring(6.18,4.83,1.37,41.73)
        p.bridge(band,rim,key,True)
        p.bridge(rim,cap,key,True)
        p.face(cap,key,True)


def fire(panel,x,z,rear):
    left = x<0
    key = ('fire_' if rear else 'fire_warning_') + ('l' if left else 'r') + '_lamp'
    name = ('F2_Fire_'+('l' if left else 'r') if rear else 'FireBar_'+('L' if left else 'R'))
    p = panel.lamp(key,(x,z,0),'red',name)
    w,h = (47,23) if rear else (15,65)
    p.block(x,z,w,h,0,6,'knob',1.7,mounted=True)
    p.block(x,z,w-2.7,h-2.7,5.85,7.3,'grip',1.2,mounted=True)
    panel.label(p,'FIRE' if rear else 'F|I|R|E',x,z,w-4.5,h-4.5,7.37,
                7.8 if rear else 7.1,(86,30,24),(215,152,126))
    lens(panel,p,'red')


def frame(part,x,z,w,h,back,height,wall,corner,finish):
    """Open-ended press seat, with a returned inner wall down to the panel."""
    b = min(.22,wall*.46)
    last = None
    for inset,d in ((0,0),(0,height-b),(b,height),(wall,height),(wall,0)):
        ring = part.points((x+u,z+v,back+d) for u,v in
                           rounded(w-2*inset,h-2*inset,corner-.67*inset))
        if last is not None:
            part.bridge(last,ring,finish)
        last = ring


def master(panel,x,z,rear):
    w,h = (47,23) if rear else (17,61)
    # A moving plunger seats inside a black retainer throughout its full stroke.
    base = panel.fixed
    frame(base,x,z,w,h,0,4.1,1.1,1.9,'knob')
    p = panel.button('master_caution_btn',(x,z,0),2 if rear else 2.2,
                     None if rear else 'MasterCaution')
    p.block(x,z,w-3,h-3,3.35,7,'grip',1.1)
    text = 'MASTER|CAUTION' if rear else 'C|A|U|T|I|O|N'
    panel.label(p,text,x,z,w-4.6,h-4.6,7.07,4.8 if rear else 5.2,(42,36,24),(220,164,47))
    lens(panel,p,'yellow')


def status(panel,key,word,x,z,d,width,height,cap,color='amber'):
    """Independent engraved backlit window in an opaque lightplate."""
    p = panel.lamp(key+'_lamp',(x,z,d),color if color in panel.m else 'amber',key.title())
    panel.label(p,word,x,z,width,height,d,cap,(22,21,19),(189,159,108))
    lens(panel,p,color)


def aux(panel,x,z):
    # Three indications of the auxiliary door drum, per Fig 1-32.
    p = panel.part('Dial_AuxDoors',(x,z,6.95))
    t = shared(panel.tiles,'aux drum',flag_sheet,('CLOSE','#','OPEN'),((BLACK,INK),)*3,14,12)
    sleeve(p,t,x,z,13.8,10.5,6.95,signal('intake_doors',0,2,0),3,
           group='engine',bow=.35)


def tube(panel,name,x,z,radius,d):
    """Etched glass reticle and externally-driven vector phosphor surface.

    Symbols use the local centre of this surface and the same calibrated
    reference radius as its engraved reticle. No extra dynamic display slot.
    """
    apq = name=='APQ159'
    t = shared(panel.tiles,name,graticule,apq)
    p = panel.part('Dial_'+name,(x,z,d))
    p.graphic(t,x,z,2*radius,2*radius,d,48)
    channels = (dict(radar_cursor=(-1,1,0),radar_video=(0,1,0),radar_x=(-1,1,.31),
                     radar_y=(-1,1,.46),radar_pitch=(-1,1,0),radar_tilt=(-90,90,0))
                if apq else dict(rwr_video=(0,1,0),rwr_bearing_deg=(0,360,315),
                                 rwr_radius=(0,1,.72),rwr_symbol=(0,3,1)))
    p.extras['ocs_instrument'] = json.dumps(
        dict(group='scope',tube=name,radius=radius,inputs=channels),separators=(',',':'))


def graticule(apq):
    t = Scale(100,100,3.9,(18,35,33) if apq else (17,53,26))
    t.rough,t.metal = .24,.04
    dist = np.hypot(t.x,t.z)
    t.ao = np.clip(1.04-.39*(dist/50)**7,.55,1)
    if apq:
        # Clipped corners of the B-scope, ticks for elevation and azimuth
        # and the alignment points used to read the cursor.
        edge = rounded(82,82,13)
        for i,point in enumerate(edge):
            t.line(edge[i-1],point,.48)
        for i in range(-12,13):
            a = 2.3*i
            size = 2.5 if i%4==0 else 1.25 if i%2==0 else .62
            t.line((41,a),(41-size,a),.39)
            t.line((a,-41),(a,-41+size),.39)
            if i%4==0:
                value = str(abs(i*5//2))
                t.lettering(value,44.3,a,2.77,.79)
                t.lettering(value,a,-44.3,2.77,.79)
        t.ink((196,196,172),.016)
        for u in (-27.6,-13.8,0,13.8,27.6):
            for v in (-27.6,-13.8,0,13.8,27.6):
                t.line((u-.44,v),(u+.44,v),.51)
                t.line((u,v-.44),(u,v+.44),.51)
        for sign in (-1,1):
            for alt in (-1,1):
                t.line((sign*42.3,alt*2.6),(sign*38.1,0),.52)
        t.ink((107,130,111),.01)
    else:
        t.arc(9,stroke=.43)
        t.arc(26.6,stroke=.41)
        for i in range(24):
            a = i*15
            t.line(radial(a,9 if i%6==0 else (34 if i%3==0 else 43.7)),
                   radial(a,50),.49 if i%3==0 else .44)
        t.line((-.13,0),(.13,0),.84)
        t.ink((212,223,206),.015)
    return t



def rwr(panel,x,z):
    p = panel.part('Gauge_RWR',(x,z,0))
    p.block(x,z,82.5,82.5,0,6.7,'grip',4.4,1,mounted=True)
    p.wheel(x,z,[(36,6.6),(36,11.2),(35.3,11.9),(34.2,11.9),(33.4,7.4)],'knob',32,False)
    tube(panel,'ALR',x,z,33.4,7.4)
    glazing(p,x,z,34.05,11.17,32)
    panel.label(p,'IP-1310/ALR',x,z+38.2,37,5.2,6.78,3.25)
    panel.label(p,'INT',x-35.43,z+19.92,9.3,4.1,6.78,2.78)
    for i in (-1,1):
        for j in (-1,1):
            panel.screw(x+i*37.3,z+j*37.3,6.7,2.35)
        t = shared(panel.tiles,'rwr axis',arrows)
        p.graphic(t,x+i*31,z+i*29.3,8,3.2,6.78,angle=-45)
    panel.knob('rwr_int_knob',x-30,z+31,6.7,5.7,12)


def arrows():
    t = Tile(8,3.2,8,DARK)
    t.line((-3.53,0),(3.53,0),.42)
    for sign in (-1,1):
        for j in (-1,1):
            t.line((sign*3.55,0),(sign*1.6,j*1.1),.46)
    t.ink()
    return t


def radar_layout(side,top,rear):
    """Place the six APQ controls and their legends on the service face."""
    if rear:
        # Figure 1-14. Keep the paired controls apart at the chamfers.
        # Leave room for legends below the wheels when viewed from above.
        dx,dz,u,v = 66.9,66.5,39.,38.7
        places = [('pitch',-dx,v,-dx,18.75),('scale',-u,dz,-42.,47.15),
                  ('cursor',-dx,-v,-49.55,-56.65),('bright',dx,-v,53.0,-53.75),
                  ('video',-u,-dz,-19.25,-70.75),('pers',u,-dz,23.7,-70.75)]
    else:
        dx,dz,u,v = side-14.5,top-12.3,.55*side,.596*top
        places = [('pitch',-dx,v,10.6-side,v-19.65),('scale',-u,dz,-u+18.53,dz+1.36),
                  ('cursor',-dx,-v,10.24-side,-v+12.38),('bright',dx,-v,side-10.24,-v+12.38),
                  ('video',-u,-dz,-u+16.5,-dz-6.32),('pers',u,-dz,u-16.5,-dz-6.32)]
    knob = 8.1 if rear else 7.25
    gap = ((dx-u)**2+(dz-v)**2)**.5-2*knob
    assert gap > (22.60 if rear else 12.17)
    assert dx+knob < side-2.3 and dz+knob < top-2.3
    return dx,dz,u,v,knob,places


def radar(panel,x,z,face,rear=False):
    p = panel.part('RadarScope_APQ159',(x,z,0))
    w,h = (156,154) if rear else (152,150)
    # A square carrier and separate chamfered service face. The flanged rim
    # sits above the face. Only the pilot installation has a deep rubber cup.
    p.block(x,z,w-4,h-4,0,face-9,'flat',7,1.3,mounted=True)
    p.block(x,z,w,h,face-9,face-3,'rim',6,1.3,mounted=True)
    corner = w*(.176 if rear else .21)
    p.block(x,z,w-2,h-2,face-3,face,'grip',corner,1.3,mounted=True)
    r = 51
    tube(panel,'APQ159',x,z,r,face+.17)
    p.wheel(x,z,[(r+4.6,face-.1),(r+4.6,face+3.3),(r+4,face+4.3),
                 (r+1,face+4.3),(r,face+.17)],'oxide',48,False)
    glazing(p,x,z,r+.86,face+3.71,48,.92)
    if not rear:
        rings = []
        # The lip slopes toward the seated eye. Relief at the sides and
        # bottom keeps the range windows and intensity legends in sight.
        for rr,depth,slope in [(54,3,0),(55,6,0),(53,15,5),(53.5,30,12),
                               (54,34,13),(53.1,36,13),(50.9,36,13),(50.1,34,13),
                               (50.3,13,3),(52.3,4,0)]:
            rings.append([xyz(x+rr*cos(a),z+rr*sin(a),face+depth+slope*sin(a))
                          for a in (tau*i/36 for i in range(36))])
        loft_station_profiles('E3_RubberHood',rings,cap_ends=False,subd_levels=0,
                              parent=panel.root,material=panel.m['rubber'])
    top = h/2
    side = w/2
    panel.label(p,'RADAR',x,z+top-7,26,6.4,face+.08,4.1)
    dx,dz,u,v,knob,placements = radar_layout(side,top,rear)
    for key,a,b,tx,tz in placements:
        # Supporting land on the bevelled face at the worst case rotation.
        flat = (w+h)/2-2-corner-1.3*1.4
        assert (flat-abs(a)-abs(b))/2**.5 > .77*knob+.2
        panel.knob('radar_'+key+'_knob',x+a,z+b,face,knob,16,'ivory')
        word = 'PER' if key=='pers' else key.upper()
        cap = 2.68 if len(word)>5 and not rear else 2.86
        width = max(11,len(word)*.967*cap)
        panel.label(p,word,x+tx,z+tz,width,4.83,face+.1,cap)
    for i in (-1,1):
        for j in (-1,1):
            panel.screw(x+i*(side-7),z+j*(top-7),face-3,3.28)
            panel.screw(x+i*(dx-12.6),z+j*v,face,2.45)
    for i,value in enumerate(('40','20','10','5')):
        offset = (1.5-i)*10.29-(4 if rear else 0)
        status(panel,'radar_scale_'+value,value,x-side+7.65,z+offset,
               face+.09,10.4,7,3.87)
    status(panel,'radar_in_range','IN RANGE',x+.55*side,z+dz-7,face+.09,26,6,3)
    for short,word,dz,hh in [('fail','FAIL',20,6),('lock_on','L|K|O|N',0,22),
                             ('ex_g','EX G',-20,6)]:
        status(panel,'radar_'+short,word,x+side-9.38,z+dz,face+.09,13.15,hh,3.04)
    if rear:
        fx,fz,fd = x+side+13,z-21,4.1
        panel.fixed.block(fx,fz+5,19,23,0,4,'flat',1.4,mounted=True)
        panel.label(p,'FCR',fx,fz+11,16,7,fd,4.)
    else:
        # F-2 pilot plate, Fig 1-13 item 24. The plate directly above the
        # radar's right mounting ear is separate from both radar and RWR.
        fx,fz,fd = x+85,z+top+7,4.1
        panel.fixed.block(fx+8,fz,29,11.57,0,4,'flat',1.44,mounted=True)
        panel.label(p,'FCR',fx+13,fz,15,7,fd,4.)
    p.wheel(fx,fz,[(5,fd-.15),(5,fd+1.65),(4.5,fd+2),(3.4,fd+2)],'oxide',16,False)
    lamp = panel.lamp('fcr_lamp',(fx,fz,fd+2),'green','F2_FCR')
    lamp.wheel(fx,fz,[(3.4,fd+1.95),(3.1,fd+2.73),(2.2,fd+3.1)],'fcr_lamp',16,'front')
    lens(panel,lamp,'green',printed=False)
    inputs = panel.m['fcr_lamp'].node_tree.nodes.get('Principled BSDF').inputs
    inputs['Base Color'].default_value = (.008,.096,.035,1)


def ship(panel,cap,x,z,d):
    """Lower centre button on the F-2 control panel in Fig 1-76."""
    t = panel.tiles['Vessel'] = Tile(16,13,6)
    outline = [(-5,.0),(-1.8,.0),(-.89,1.55),(.79,1.55),(2.2,.0),
               (5,0),(3.84,-1.91),(-3.73,-1.91)]
    for i,a in enumerate(outline):
        t.line(a,outline[i-1],.52)
    t.ink()
    cap.graphic(t,x,z,16,13,d)
    cap.extras['ocs_legend'] = 'Vessel'


def video(panel,x,z):
    """Raised housing and removable engraved strip above the repeater."""
    p = panel.part('VideoTrimPlate')
    p.block(x,z,156,58,0,11,'flat',5,1.3,mounted=True)
    p.block(x,z-5,150,41,10.95,14,'rim',3,.72,mounted=True)
    p.block(x,z-5,147,38,13.89,14.8,'knob',2,.34,mounted=True)
    for side in (-1,1):
        panel.screw(x+68*side,z+21,11,3.38)
        panel.screw(x+68*side,z-5,14.8,2.9)
    panel.label(p,'VIDEO TRIM',x-46,z-19.36,34,6,14.9,3.37)
    # The adjuster occupies about 45 percent of the inner strip height.
    panel.knob('video_trim',x-46,z-2,14.8,8.52,12.35,'ivory')
    for i,(word,code) in enumerate((('MSL','fcs'),('DF','camera'),
                                    ('GUNS','mode'),('MAN','manual'))):
        cx = x-20+24*i
        p.block(cx,z-4,22.9,13,14.7,16,'shadow',2,mounted=True)
        key = code+'_lamp'
        light = panel.lamp(key,(cx,z-4,16),'amber','F2_'+code)
        light.extras['ocs_legend'] = word
        panel.label(light,word,cx,z-4,21,10,16.08,4.3,(38,37,35),(185,182,158))
        lens(panel,light,'white')
