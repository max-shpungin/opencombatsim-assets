"""F-5E front shell and running gear. All shop dimensions below are mm at the local eye.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Use build_tub_canopy_pedals(parent, seat_id=0). For tandem layouts build a second
station with seat_id=1 and reuse the first station's materials. The two bulkhead
limits are local Y in metres. The rear station omits the single-seat windscreen
and canopy by default so the tandem installation can supply its own glazing.
"""
from math import cos, sin, pi, radians, tau, sqrt, tan
from pathlib import Path
import struct
import zlib
from tempfile import TemporaryDirectory

import bmesh
import bpy
import numpy as np
from mathutils import Vector

from . import (DESIGN_EYE_FRONT_M, DESIGN_EYE_REAR_M, GLARESHIELD_LIP_Z_M,
               MAIN_PANEL_Y_M, CONSOLE_LEFT_X_M, CONSOLE_RIGHT_X_M, CONSOLE_TOP_Z_M,
               RUDDER_PEDAL_PLANE_Y_M)
from ocs_loft.subd_cage import loft_station_profiles
from ocs_mil_std import load_mil_std_specs
from ocs_mil_std.controls import build_ms24523_toggle, stamp_ocs_control_extras
from ocs_mil_std.panels import ms25212_panel_dimensions_mm
from ocs_mil_std.pbr_bake import (heightfield_to_opengl_normal_rgb8, pack_orm_rgb8,
                                  verify_normal_concavity)
from ocs_mil_std.typography import draw_ms33558_text

MM = .001
SILL = -218
HINGE = -300
JOINT = MAIN_PANEL_Y_M / MM - 148
PEDAL = RUDDER_PEDAL_PLANE_Y_M / MM
PLANE = MAIN_PANEL_Y_M / MM
LIP = GLARESHIELD_LIP_Z_M / MM
GRAY, BLACK, RUBBER, STEEL, ALLOY, GRIP, SHADOW, TRIM = range(8)
# Each tile rectangle is inset by a further eight texels for its gutter.
RECT = {i: (256*i, 0, 256, 256) for i in range(8)}
RECT.update(fin=(0,256,752,816), placard=(752,256,768,368),
            card=(1520,256,528,320), light=(1520,576,288,496),
            screw=(1808,576,240,240), latch=(1808,816,240,256),
            service=(752,624,768,448), floor=(0,1072,1088,976),
            sheet=(1088,1072,960,976))
# The heel islands leave unreferenced strips between and outside their
# rounded margins. Retain the same texel pitch, UVs and overlap at Y 508.
TRIM_TILES = dict(hem=(0,1072,28,976), land=(515,1072,58,976),
                  tack=(1060,1072,28,976))
RECT.update(TRIM_TILES)


def tile_uv(key, u, v):
    x, y, w, h = RECT[key]
    return ((x+9+(w-18)*u)/2048, 1-(y+h-9-(h-18)*v)/2048)


# The heel pan is unfolded in two 339 mm runs. The 18 texels shared by
# both copies of the middle join keep bilinear and mip sampling continuous.
PAN_WIDTH, PAN_LENGTH = 166, 678
HALF_PAN = PAN_LENGTH/2
PAN_PPM = (RECT['floor'][3]-18)/HALF_PAN


def heel_finish(gull, tandem=False):
    """Paint one uninterrupted sheet in physical millimetres, then pack it."""
    _,_,wide,high = RECT['floor']
    row,col = np.mgrid[:2*high-18,:wide//2].astype('f')
    x = (col+.5-wide/4)/PAN_PPM
    y = (high-9-row-.5)/PAN_PPM
    colour = np.full((*x.shape,3),gull,'f')
    ao,rough,metal,depth = [np.full_like(x,v) for v in (1,.62,.08,0)]

    def finish(weight,tint,gloss,bare,relief):
        colour[:] += (np.array(tint,'f')-colour)*weight[:,:,None]
        rough[:] += (gloss-rough)*weight
        metal[:] += (bare-metal)*weight
        depth[:] += relief*weight

    # A recessed pressing, with a burnished reveal inside the fasteners.
    edge = np.minimum(PAN_WIDTH/2-abs(x),HALF_PAN-abs(y))
    groove = np.clip(1-abs(edge-17)/1.05,0,1)
    ao -= .19*groove+.13*np.clip(1-edge/5,0,1)
    depth -= .32*groove

    # Burnishing changes gloss first. Two soft paths follow heel travel
    # and merge gradually into the painted FS 36231 margins. Broad bands
    # of satin alloy show through the thinnest paint under grazing light.
    u = x + 3*np.sin(y/87)
    polish = .73*np.exp(-((u-17)/21)**2-((y-90)/162)**2)
    polish += .65*np.exp(-((u+15)/23)**2-((y-55)/191)**2)
    brush = .06*np.sin(.46*u+y*.008)+.09*np.cos(.13*u-y*.016)
    polish *= np.clip((63-abs(x))/24,0,1)*np.clip((310-abs(y))/38,0,1)
    polish = np.clip(polish*(1+brush),0,1)
    finish(polish,(120,125,128),.42,.24,0)
    assert rough.min()>=.42-1e-6 and metal.max()<=.24+1e-6

    # Low-profile grit tracks, relieved ends and exposed alloy speckle.
    for offset in (-57,-38,38,57):
        dist = np.hypot(x-offset, np.maximum(abs(y-197)-128,0))
        grit = np.random.default_rng(311+offset).uniform(0,1,x.shape).astype('f')
        weight = np.clip((2.1-dist)*PAN_PPM,0,1)
        finish(weight,(91,95,99),.54,.51,.16)
        finish(weight*grit,(162,165,161),.34,.76,.08)

    # A common distance metric for the shank, annular recess and head.
    along = y-50*np.clip(np.rint(y/50),-6,6)
    sides = np.hypot(abs(x)-72,along)
    ends = np.hypot(x-30*np.clip(np.rint(x/30),-2,2),abs(y)-329)
    distance = np.minimum(sides,ends)
    def disc(radius):
        return np.clip(.5+(radius-distance)*PAN_PPM,0,1)
    finish(disc(3.55),(51,56,60),.58,.06,-.21)
    finish(disc(2.82),(133,138,141),.42,.54,.33)
    depth += .14*np.clip(1-(distance/2.82)**2,0,1)
    if tandem:
        from .enclosure import heel_contact
        heel_contact(x,y,finish,ao,depth)
    maps = (np.rint(colour).astype('B'),pack_orm_rgb8(ao,rough,metal),
            heightfield_to_opengl_normal_rgb8(depth,PAN_PPM))
    return [np.concatenate((a[-high:],a[:high]),axis=1) for a in maps]


def toe_relief(x,z,base,rough,metal,ao,depth):
    """F-2 aluminium casting, seen at the installed rake in 04 and 27.

    Dimensions and wear are fitted estimates. The sharp-edged dark
    stencil on the earlier mesh read as printing. Form the actual draft
    of the raised strokes in the height field at ~5.4 px/mm instead.
    """
    def fillet(mask,radius):
        # Compact, separable taper in chart pixels.
        a=mask.astype('f')
        for axis in (0,1):
            a=sum((radius+1-abs(i))*np.roll(a,i,axis)
                  for i in range(-radius,radius+1))/(radius+1)**2
        return a
    t=np.clip((z+161)/431,0.,1.)
    rear=63-232*t+68*np.sin(t*pi)
    fin=(z>-161)&(z<270)&(x>rear)&(x<rear+112*(1-t)**.81)
    plinth=(abs(x)<248)&(z>-192)&(z<-155-25*(x/248)**4)
    cast=fillet(fin|plinth,5)
    mark=np.zeros_like(x)
    h,w=x.shape
    draw_ms33558_text(mark,x,z,'NORTHROP',0,-242,52,1,w,h,1.19)
    name=fillet(mark,2)
    crest=cast+name
    border=np.clip((abs(x)-316)/54,0,1)+np.clip((z-304)/91,0,1)
    polish=np.clip(1-((x-8-.16*z)/202)**2-((z-75)/345)**2,0,1)
    lip=np.clip(1-((x+15)/309)**2-((z+358)*.035)**2,0,1)
    # Burnishing affects gloss first. Preserve the paint in the recessed
    # areas and at the junctions of the cheek and web.
    polished=np.round(12*polish+14*lip)/14
    field=base-15.-np.rint(27*border)[...,None]
    field+=np.rint(9*polished+33*lip)[...,None]
    field+=(np.rint(-19*cast-47*name+11*polished*crest))[...,None]
    base[:]=field
    metal[:]=.58+.19*polished-.17*name
    rough[:]=.52-.145*polished-.044*cast+.048*name
    ao[:]=1.-.14*np.round(border*8)/8-.115*np.maximum(0,1-abs(crest-.26)*4)
    depth[:]=.48*cast+.32*name-.31*border+.17*lip


def drive_relief(x,z,base,rough,metal,ao,depth):
    """Dark plated cross drive in the shallow crown. 222 px / 7 mm."""
    r=np.hypot(x,z)
    u=np.maximum(abs(x),abs(z))
    v=np.minimum(abs(x),abs(z))
    signed=np.maximum(v-(13.8-.074*u),u-65.)
    slot=np.clip((3.-signed)/8,0,1)
    groove=np.clip((4.6-abs(r-94))*.27,0,1)
    lip=np.clip(1.-abs(signed-4.5)*.35,0,1)
    body=1.-np.clip((r-82.)/29,0.,1.)
    base[:]=np.array((91,95,98))+np.rint(9*body-38*slot-32*groove+13*lip)[...,None]
    ao[:]=1.-.45*slot-.23*groove
    metal[:]=.71-.24*slot-.31*groove
    rough[:]=.395+.11*slot+.13*groove-.045*lip
    depth[:]=.014*lip-.092*groove-slot*(.217-.0013*u)


def paint_atlas(tandem=False):
    """Independent, edge-padded top-down tiles. Relief is signed millimetres."""
    verify_normal_concavity()
    rgb, orm, normal = [np.empty((2048, 2048, 3), 'B') for _ in range(3)]
    finishes = load_mil_std_specs()['finishes_ams_std_595']['finishes']
    def color(name):
        return tuple(bytes.fromhex(finishes[name]['srgb_hex'][1:]))
    gull, flat = color('FS_36231_DARK_GULL_GRAY'), color('FS_37038_INSIGNIA_FLAT_BLACK')
    paint = [(gull,.62,.08), (flat,.68,.02), ((16,19,22),.83,.0), ((165,169,170),.33,.87),
             ((150,154,155),.46,.54), ((30,27,28),.32,.04), ((40,45,49),.56,.26),
             ((111,119,125),.52,.2)]
    rng = np.random.default_rng(510)
    fleck = rng.integers(-2,3,(8,8))
    for key, (left, top, w, h) in RECT.items():
        if key=='floor':
            for dest,src in zip((rgb,orm,normal),heel_finish(gull,tandem)):
                dest[top:top+h,left:left+w] = src
            continue
        if key in TRIM_TILES:
            if tandem:
                from .enclosure import trim_tile
                for dest,src in zip((rgb,orm,normal),trim_tile(key,w-16,h-16)):
                    dest[top:top+h,left:left+w] = np.pad(src,((8,8),(8,8),(0,0)),mode='edge')
            continue
        w, h = w-16, h-16
        y,x = np.mgrid[:h,:w].astype('f')
        x, z = x+.5-w/2, h/2-.5-y
        c,r,m = paint[key] if isinstance(key, int) else paint[dict(
            fin=ALLOY, card=BLACK, light=GRAY, screw=STEEL, latch=BLACK,
            service=GRAY, sheet=GRAY, placard=TRIM)[key]]
        base = np.full((h,w,3), c, 'f')
        rough, metal, ao, depth = [np.full_like(x,val) for val in (r,m,1.,0.)]
        # Tileable stipple keeps large stretches of enamel compressible.
        grain = np.tile(fleck,(h//8+1,w//8+1))[:h,:w]
        base += grain[:,:,None]
        rough += grain*.009
        if isinstance(key,int) or key=='fin':
            depth += grain*.004
        def ink(mask, tint=(225,224,209), lift=-.035, gloss=.57, bare=.04):
            base[mask] = tint
            depth[mask] += lift
            rough[mask], metal[mask] = gloss, bare

        def label(word, cx, cz, size, *style):
            coverage = np.zeros_like(x)
            draw_ms33558_text(coverage, x,z,word,cx,cz,size,1,w,h)
            ink(coverage>.42, *style)

        if tandem and key=='fin':
            toe_relief(x,z,base,rough,metal,ao,depth)
        elif key == 'fin':
            # Swept cast emblem and raised foundry mark on the toe web.
            t = np.clip((z+174)/442,0,1)
            l = 45-216*t+65*np.sin(t*pi)
            edge = 166-337*t+51*np.sin(t*pi)
            motif = (z>-174)&(z<268)&(x>l)&(x<edge)
            plinth = (abs(x)<258)&(z>-207)&(z<-174-15*(x/258)**4)
            ink(motif|plinth,(53,59,64),.42,.42,.29)
            ink(z>291,(44,48,51),.1,.76)
            ink((z>298)&((x.astype(int)+720)%15<5),(65,67,68),.25)
            label('NORTHROP',0,-273,63,(38,43,47),.38,.4,.3)
            # Sparse, feathered abrasion. Preserve the contrast of the cast
            # fin and the lettering even on the high points of the web.
            for i in range(52):
                a,b = rng.uniform(-335,335),rng.uniform(-202,279)
                u = x-a
                v = z-b+rng.uniform(-.65,.7)*u
                falloff = (u/rng.uniform(3,13))**2+(v/rng.uniform(.6,1.6))**2
                fade = np.clip(1-falloff,0,1)*np.where(motif|plinth,.16,.43)
                base += (174-base)*fade[:,:,None]
                rough -= .09*fade
                depth -= .025*fade
        elif tandem and key in ('placard','latch','service'):
            from .f2_trim import print_trim
            print_trim(key,x,z,ink,label)
        elif key == 'placard':
            ink(z<-18,(23,27,30))
            ink((abs(x)<4)&(z<-18),(193,193,179))
            for u,word in [(-187,'CLOSED'),(187,'OPEN')]:
                for j,s in enumerate(('CANOPY',word,'AND LOCKED')):
                    label(s,u,-48-j*47,33)
            for j,s in enumerate(('CAUTION','MOVE CANOPY HANDLE','TO LOCKED POSITION','BEFORE FLIGHT')):
                label(s,0,147-43*j,32,(97,43,33))
        elif key == 'card' and tandem:
            # Twelve separately padded sectors around the compass float. The
            # visible area keeps about ten pixels per mm. North is at the top
            # left of this private atlas region. The card reads right to left.
            ink(x==x, (12,16,18))
            for i,text in enumerate(('N','3','6','E','12','15','S','21','24','W','30','33')):
                cx,cz = (i%4-1.5)*w/4,(1-i//4)*h/3
                label(text,cx,12+cz,50)
                for mark in range(-2,3):
                    hgt = 22 if mark%2==0 else 13
                    ink((abs(x-(cx+mark*20))<2.7)&(z>cz-43)&(z<cz-43+hgt))
                # Half a tick at each sector boundary.
                ink((np.abs(np.abs(x-cx)-59)<2)&(z>cz-43)&(z<cz-30))
        elif key == 'card':
            ink(x==x,(10,15,18))
            for i in range(-12,13):
                a = i*20
                ink((abs(x-a)<(3 if i%3==0 else 2))&(z>-68)&(z<(-20 if i%3==0 else -40)))
            for i,s in enumerate(('21','S','15')):
                label(s,(i-1)*180,41,71)
            ink((abs(x-25)<3)&(abs(z)<131),(244,192,101),.1)
        elif key == 'light':
            label('LIGHT',0,178,43)
            label('OFF',0,-172,44)
        elif tandem and key=='screw':
            drive_relief(x,z,base,rough,metal,ao,depth)
        elif key == 'screw':
            radius = np.hypot(x,z)
            depth += np.round(np.maximum(0,1-(radius/109)**2)*16)*.045
            ink((radius>89)&(radius<99),(48,51,57),-.58)
            ink((abs(x)<75)&(abs(z)<14),(57,61,63),-.42)
            ink((abs(x)<14)&(abs(z)<75)&(abs(z)>=14),(57,61,63),-.42)
        elif key == 'latch':
            for i,s in enumerate(('CANOPY','LOCK','CHECK')):
                label(s,0,66-i*65,33)
        elif key == 'service':
            for j,s in enumerate(('COMPASS CORRECTION','FOR MAGNETIC HEADING')):
                label(s,0,158-45*j,30)
            ink((abs(x)<327)&(abs(z+47)<127),(207,207,193))
            ink((abs(x)<327)&(abs(z+47)<127)&(((x+327)%109<3)|((z+173)%63<3)),(52,64,70))
            for i in range(6):
                for j in range(4):
                    label(str((i+6*(j//2))*30+(j%2)*((i%3)-1)), -272+i*109,49-63*j,26,(34,40,44))
        elif key=='sheet':
            # Stamped returns, countersunk fasteners and uneven rubbed-through edges.
            border = np.minimum(w/2-abs(x),h/2-abs(z))
            ao -= np.maximum(0,22-border)*.011
            seam = np.minimum(abs(abs(x)-(w/2-50)),abs(abs(z)-(h/2-50)))
            inside = border>=46
            groove = np.maximum(0,4-seam)*inside
            depth -= groove*.175
            ao -= groove*.09
            # Blend coverage into the colour, finish and height fields
            # before computing normals, including the countersink ring.
            def blend(alpha,tint,lift,gloss,bare):
                base[:] += (np.array(tint,'f')-base)*alpha[:,:,None]
                depth[:] += lift*alpha
                rough[:] += (gloss-rough)*alpha
                metal[:] += (bare-metal)*alpha

            # Long irregular strokes run along the edge of the press.
            # The enamel stipple does not determine where wear occurs.
            rub = .45+.24*np.sin(.018*x+.032*z)+.17*np.sin(.043*x-.015*z)
            rub += .11*np.cos(.092*x+.069*z)
            wear = np.clip((8*rub-border)*.5,0,1)*np.clip(rub,0,1)
            blend(wear,(142,146,147),-.045,.37,.62)
            for a,b,extent in ((x,z,w/2),(z,x,h/2)):
                along = b-80*np.clip(np.rint(b/80),-5,5)
                distance = np.hypot(abs(a)-extent+27,along)
                blend(np.clip((9.3-distance)/1.6,0,1),(51,56,61),-.21,.57,.04)
                blend(np.clip((6.6-distance)/1.6,0,1),(126,132,135),.46,.44,.44)
        packed = pack_orm_rgb8(ao,rough,metal)
        density={'fin':798/148,'screw':222/7}.get(key,2.) if tandem else 2.
        relief = heightfield_to_opengl_normal_rgb8(depth,density)
        if key=='sheet':
            assert relief[47,w//2,1]<126 and relief[52,w//2,1]>130
        for dest,src in ((rgb,base),(orm,packed),(normal,relief)):
            dest[top:top+h+16,left:left+w+16] = np.pad(src,((8,8),(8,8),(0,0)),mode='edge')
    return rgb,orm,normal


def write_atlas_png(path, pixels):
    """Lossless RGB8 PNG. The Up filter compresses long vertical rivet rows."""
    def chunk(name, payload):
        return (struct.pack('>I',len(payload))+name+payload+
                struct.pack('>I',zlib.crc32(name+payload)))
    h,w,_ = pixels.shape
    rows = np.empty((h,w*3+1),dtype=np.uint8)
    rows[:,0] = 2
    rows[0,1:] = pixels[0].ravel()
    rows[1:,1:] = (pixels[1:]-pixels[:-1]).reshape(h-1,w*3)
    header = struct.pack('>IIBBBBB',w,h,8,2,0,0,0)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+
                     chunk(b'IDAT',zlib.compress(rows.tobytes(),9))+chunk(b'IEND',b''))
    return path


def finish(name, rgba, rough, metal):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF'].inputs
    p['Base Color'].default_value = rgba
    p['Alpha'].default_value = rgba[-1]
    p['Metallic'].default_value, p['Roughness'].default_value = metal,rough
    if rgba[-1]<1:
        m.surface_render_method = 'BLENDED'
    return m


def map_triplet(label,scratch,stem,layers):
    atlas = finish(label,(1,1,1,1),1,1)
    tree = atlas.node_tree
    p, connect = tree.nodes['Principled BSDF'].inputs, tree.links.new
    with TemporaryDirectory(dir=scratch) as tmp:
        maps = []
        for name,data in zip(('Paint','ORM','Normal'),layers):
            file = write_atlas_png(Path(tmp)/(stem+name+'.png'), data)
            node = tree.nodes.new('ShaderNodeTexImage')
            node.image = bpy.data.images.load(str(file))
            node.image.colorspace_settings.name = 'sRGB' if name=='Paint' else 'Non-Color'
            node.image.pack()
            maps.append(node.outputs[0])
    connect(maps[0],p['Base Color'])
    channels = tree.nodes.new('ShaderNodeSeparateColor')
    connect(maps[1],channels.inputs[0])
    connect(channels.outputs[1],p['Roughness'])
    connect(channels.outputs[2],p['Metallic'])
    output = tree.nodes.new('ShaderNodeGroup')
    group = bpy.data.node_groups.get('glTF Material Output')
    if group is None:
        group = bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree')
        group.interface.new_socket(name='Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
    output.node_tree = group
    connect(channels.outputs[0],output.inputs['Occlusion'])
    nm = tree.nodes.new('ShaderNodeNormalMap')
    connect(maps[2],nm.inputs['Color'])
    connect(nm.outputs[0],p['Normal'])
    return atlas


def materials(scratch, tandem=False):
    atlas=map_triplet('F5E | Gull gray - castings and trim',scratch,'E3_shell_',paint_atlas(tandem))
    result=[atlas,finish('Blown acrylic',(.24,.45,.54,.135),.1,.04),
            finish('Silvered mirror',(.75,.85,.91,1),.085,.96)]
    if tandem:
        from .hardware_finish import get
        hardware=get(scratch)
        result.append(hardware)
        for name in ('Utility reflector','Utility diffuser'):
            optic=hardware.copy()
            optic.name=name
            result.append(optic)
    return result


def rounded_outline(a,b,r,segments):
    """Quarter arcs with shared end points for capsule-shaped blanks."""
    r = min(a,b,r)
    for i,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        if r<=0:
            yield sx*a,sy*b
            continue
        count = segments if (a,b)[i%2]==r else segments+1
        for j in range(count):
            theta = (i+j/segments)*pi/2
            yield sx*(a-r)+r*cos(theta),sy*(b-r)+r*sin(theta)


class Batch:
    """One rigid body. Group faces by function for the motion tests, not by draw call."""
    def __init__(self, station, name, pivot=(0,0,0), parent=None):
        self.flat_faces = set()
        self.vertex_normals={}
        self.s = station
        self.name = name
        self.pivot = Vector(pivot)
        self.parent = parent
        self.points, self.faces, self.props = [], [], []
        self.group = 'fixed'
        station.bodies.append(self)

    def ring(self, pts):
        start = len(self.points)
        self.points.extend(Vector(p) for p in pts)
        return list(range(start,len(self.points)))

    def face(self, ids, key, uv=None):
        self.faces.append(ids)
        self.props.append((key,uv,self.group))

    def bridge(self, a,b,key,closed=True):
        for i in range(0 if closed else 1,len(a)):
            self.face([a[i-1],a[i],b[i],b[i-1]],key)

    def loft(self, profiles, key, cap=True, closed=True, *, buried=()):
        rings = [self.ring(r) for r in profiles]
        # One continuous UV strip per loft, including the seam duplicate
        # on closed profiles. Keep the two end maps independent.
        n = len(rings[0]) if closed else len(rings[0])-1
        for j,(a,b) in enumerate(zip(rings,rings[1:])):
            for i in range(n):
                if i in buried:
                    continue
                k = i if closed else i+1
                u,v = i/n,j/(len(rings)-1)
                p,q = (i+1)/n,(j+1)/(len(rings)-1)
                self.face([a[k-1],a[k],b[k],b[k-1]],key,[(u,v),(p,v),(p,q),(u,q)])
        if cap:
            self.face(rings[0][::-1], key)
            self.face(rings[-1], key)
        return rings

    def block(self, center, size, key, radius=0, axis=1, front=None, *, corner_segs=5):
        """Extruded blank. Use a plain outline for concealed structure."""
        if self.s.tandem and self.name.startswith(("CockpitTub","Glareshield")):
            corner_segs = min(corner_segs,2)
        u,v = ((1,2),(0,2),(0,1))[axis]
        outline = rounded_outline(size[u]/2,size[v]/2,radius,corner_segs)
        self.plate(axis, center[axis]-size[axis]/2, center[axis]+size[axis]/2,
                   [(x+center[u],y+center[v]) for x,y in outline],key,front)

    def plate(self, axis, lo, hi, outline, key, front=None):
        def row(t):
            for a,b in outline:
                p = [a,b]
                p.insert(axis,t)
                yield p
        self.loft([row(lo),row(hi)],key)
        if front:
            self.props[-2] = (front,None,self.group)

    def turn(self, center, axis, profile, key, n=12, head=None, *, caps=(True,True),
             bands=None):
        def section(t,r):
            for i in range(n):
                p = [r*cos(tau*i/n),r*sin(tau*i/n)]
                p.insert(axis,t)
                yield Vector(center)+Vector(p)
        start = len(self.faces)
        rings = self.loft([section(t,r) for t,r in profile],key,cap=False)
        for step,material in (bands or {}).items():
            for i in range(start+step*n,start+(step+1)*n):
                self.props[i] = (material,self.props[i][1],self.group)
        if caps[0]:
            self.face(rings[0][::-1],key)
        if caps[1]:
            self.face(rings[-1],head if head is not None else key)
        return rings

    def screw(self, center, axis=1, sign=-1, r=4):
        n = (12 if r<6 else 16) if self.s.tandem and r>=5 else (20 if r>=5 else 10)
        self.turn(center,axis,[(0,r),(sign*r*.23,r*.86)],STEEL,n,
                  'screw',caps=(False,True))

    def flush_screw(self, center, axis, sign, r):
        # Keep the countersunk sheet-metal land and bake the inner groove
        # into the shared head tile. Preserve full-size hero fasteners.
        if self.s.tandem:
            if r<=4.5:
                # A countersunk head seats in the sheet. Its shallow crown
                # tapers right to the mounting circle. The cross and turned
                # groove retain their original +Y normal and ORM maps.
                def point(dx,dy,depth):
                    xyz = [dx,dy]
                    xyz.insert(axis,sign*depth)
                    return Vector(center)+Vector(xyz)
                steps = 8 if r<=3.8 else 10
                rim = [(cos(tau*i/steps),sin(tau*i/steps)) for i in range(steps)]
                ring = self.ring(point(r*u,r*v,0) for u,v in rim)
                top, = self.ring([point(0,0,.22)])
                uv = [(.5+.5*u,.5+.5*v) for u,v in rim]
                for i in range(steps):
                    self.face([ring[i-1],ring[i],top],'screw',[uv[i-1],uv[i],(.5,.5)])
                return
            self.turn(center,axis,[(0,r),(.38*sign,r*.9)],STEEL,10 if r<=4 else 12 if r<6 else 16,
                      'screw',caps=(False,True))
            return
        # Rolled flange, dished steel head and relief-mapped slot.
        self.turn(center,axis,[(0,r),(.42*sign,r*.94),(.29*sign,r*.77)],
                  STEEL,16,'screw',caps=(False,True),bands={1:SHADOW})

    def cross_drive(self,face,uv):
        """Turn only the threaded cross head, never its mounting circle.

        A fanned cap shares one pole. Whole cap polygons receive circular
        coordinates, independent of the extents of an odd angular sample.
        """
        pts=[self.points[i] for i in face.vertices]
        chart=list(uv)
        if (.5,.5) in chart:
            centre=pts[chart.index((.5,.5))]
            offsets=[(u-.5,v-.5) for u,v in chart]
        else:
            assert len(pts)>=8
            centre=sum(pts,Vector((0.,0.,0.)))/len(pts)
            axis=max(range(3),key=lambda k:abs(face.normal[k]))
            x,y=((1,2),(0,2),(0,1))[axis]
            radius=max((p-centre).length for p in pts)
            offsets=[(p[x]/(2*radius),p[y]/(2*radius)) for p in (v-centre for v in pts)]
        # Stable even when Blender changes the face order at triangulation.
        seed=41+self.s.seat
        for value in centre:
            seed=(seed*167+round(value*100))%65521
        angle=(.5*pi)*((seed*seed+3869*seed)%65521+.5)/65521
        c,s=cos(angle),sin(angle)
        return [(.5+c*u-s*v,.5+s*u+c*v) for u,v in offsets]

    def emit(self, binding=None):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([(v-self.pivot)*MM for v in self.points],[],self.faces)
        materials={'glass':1,'mirror':2,'reflector':4,'diffuser':5}
        if self.s.tandem:
            from . import hardware_finish
            materials.update(dict.fromkeys(hardware_finish.TILES,3))
        used = sorted({materials.get(k,0) for k,_,_ in self.props})
        for i in used:
            mesh.materials.append(self.s.mats[i])
        layer = mesh.uv_layers.new()
        for face,(key,uv,_) in zip(mesh.polygons,self.props):
            idx = materials.get(key,0)
            face.material_index = used.index(idx)
            if uv is None:
                # Project along the dominant normal. Large dedicated panels use
                # the entire tile, plain paint maintains scale across each blank.
                axis = max(range(3),key=lambda i:abs(face.normal[i]))
                x,y = ((1,2),(0,2),(0,1))[axis]
                points = [self.points[i] for i in face.vertices]
                def coords(a):
                    vals = [p[a] for p in points]
                    lo,hi = min(vals),max(vals)
                    d = max(hi-lo,96 if isinstance(key,int) else .001)
                    return [.5+(f-(hi+lo)*.5)/d for f in vals]
                uv = zip(coords(x),coords(y))
                if key in ('placard','latch'):
                    uv = [(1-u,v) for u,v in uv]
            if self.s.tandem and key=='screw':
                uv=self.cross_drive(face,uv)
            for i,(u,v) in zip(face.loop_indices,uv):
                layer.data[i].uv = (hardware_finish.uv('optic',u,v) if idx in (4,5) else
                                    hardware_finish.uv(key,u,v) if idx==3 else
                                    tile_uv(0 if idx else key,u,v))
        chosen={i:mesh.polygons[i].normal.copy() for i in getattr(self,'oriented',())}
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        for f in bm.faces:
            if f.index in chosen and f.normal.dot(chosen[f.index])<0:
                f.normal_flip()
        # Open decals have no volume from which to infer a winding.
        # Both right trim inserts face inboard, even when detached from
        # the side rails in topology. Keep the exposed sides of the
        # formed wire in accord with its radial corner normals as well.
        if self.s.tandem:
            for f in bm.faces:
                if self.props[f.index][0]=='service' and f.normal.x>0:
                    f.normal_flip()
                elif self.vertex_normals and f.verts[0].index in self.vertex_normals:
                    if f.normal.dot(self.vertex_normals[f.verts[0].index])<0:
                        f.normal_flip()
        # Split the planar access-cover skins from their rolled perimeters
        # before triangulation, independent of the bevel angle at a fillet.
        for face in bm.faces:
            face.smooth = face.index not in self.flat_faces
        for edge in bm.edges:
            edge.smooth = (edge.calc_face_angle(pi)<radians(52) and
                           all(f.smooth for f in edge.link_faces))
        bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4])
        bm.to_mesh(mesh)
        bm.free()
        if self.vertex_normals:
            mesh.normals_split_custom_set([
                self.vertex_normals.get(loop.vertex_index,(0,0,0)) for loop in mesh.loops])
        obj = bpy.data.objects.new(self.name,mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = self.parent.obj if self.parent else self.s.root
        obj.location = (self.pivot-(self.parent.pivot if self.parent else Vector()))*MM
        if binding:
            control,kind,angle,profile,detents = binding
            stamp_ocs_control_extras(obj,self.s.id(control),kind,self.s.seat,'x',angle,detents,profile)
        self.obj = obj
        return obj


class Station:
    def __init__(self, parent, seat_id, aft_m, forward_m, mats):
        self.seat, self.mats = seat_id, mats
        self.aft, self.forward = aft_m/MM,forward_m/MM
        if seat_id not in (0,1) or self.aft>-330 or self.forward<1020:
            raise ValueError('Insufficient hinge or pedal sweep room')
        self.suffix = ('Front','Rear')[seat_id]
        self.root = bpy.data.objects.new('Shell_'+self.suffix,None)
        bpy.context.collection.objects.link(self.root)
        self.root.parent = parent
        self.root.location = (DESIGN_EYE_FRONT_M,DESIGN_EYE_REAR_M)[seat_id]
        self.bodies = []

    def id(self,key):
        return key if not self.seat else 'rear_'+key.removeprefix('front_')


# Stations of the glazing footprint. The nested curves share the same
# parameter, so the foot rail, seal and deck also share actual mesh edges.
BOW, RUN, HALF_SPAN, RISE = 590, 750, 441, 397
OGIVE = 0.0
NOSE_RADIUS = HALF_SPAN**2/RUN
CROWN = 15
# Match the value and first derivative of the sloping pane at the bow.
EXPONENT = (BOW-CROWN)*RISE/((448-RISE)*RUN)


def roof(y):
    if y >= BOW:
        return RISE*(1-(y-BOW)/RUN)
    return 448-(448-RISE)*((y-CROWN)/(BOW-CROWN))**EXPONENT


def footprint(t, offset=0):
    scale = (1-t*t)**.5
    if OGIVE:
        scale *= 1-OGIVE*t**4
    return (HALF_SPAN+offset)*scale, BOW+(RUN+offset)*t


DECK_RUN = RUN-12
SIGHT_BACK = (708-BOW)/DECK_RUN


def screen_stations(fore):
    # Put samples exactly at the rolled coaming lip, panel back, sight bay
    # and pedal bulkhead. Reduce the spacing as we turn around the nose.
    bulkhead = (fore-BOW)/(RUN+18)
    lip = [d/DECK_RUN for d in (0,34,68,80,94)]
    nose = [.30,.36,.42,.48,.54,.60,.71,.77,.83,.88,.92,.95,.973,.988,.997,.9992]
    return lip+[SIGHT_BACK,132/DECK_RUN,180/DECK_RUN]+sorted({*nose,bulkhead,1})


def forebody(shell, s):
    # The bottom of the overhang rises away from the pressure bulkhead.
    # Match the outside of the tub and the machined land under the rail.
    rows = []
    for t in s.stations[:-1]:
        x,y = footprint(t,18)
        if y < s.forward-.001:
            continue
        depth = 12+141*((BOW+RUN+18-y)/(BOW+RUN+18-s.forward))**.85
        rows.append([(-x,y,-224), (x,y,-224), (x,y,-224-.38*depth),
                     (.83*x,y,-224-.84*depth), (.49*x,y,-224-depth),
                     (-.49*x,y,-224-depth), (-.83*x,y,-224-.84*depth),
                     (-x,y,-224-.38*depth)])
    rings = shell.loft(rows,GRAY,cap=False)
    shell.face(rings[0][::-1],GRAY)
    tip, = shell.ring([(0,BOW+RUN+18,-224)])
    for i,v in enumerate(rings[-1]):
        shell.face([rings[-1][i-1],v,tip],GRAY)


def cover(shell, sign, seat, y, z, width, height, radius):
    """All inspection plates have flat skins and a separate rolled edge."""
    # The low inspection covers sit behind the bucket cheeks. Keep their
    # straight spans, both rolled returns and all four screw lands.
    arcs = (2 if z<-600 else 3) if shell.s.tandem else 6
    def outline(inset):
        for u,v in rounded_outline(width/2-inset,height/2-inset,radius-inset,arcs):
            yield sign*(seat-inset),y+u,z+v
    # Returned rim surrounding the recessed skin, with a dark witness groove.
    def step(inset, depth):
        return [(sign*(seat-depth),v,w) for _,v,w in outline(inset)]
    profile = [step(0,0),step(2.2,1.9)] if shell.s.tandem else [step(0,0),step(.8,1.9),step(2.2,1.9)]
    shell.loft(profile,GRAY,cap=False)
    _,face = shell.loft([step(2.2,1.9),step(3,1.6)],SHADOW,cap=False)
    shell.flat_faces.add(len(shell.faces))
    shell.face(face,'sheet')


def flush_head(shell, sign, x, y, z, radius):
    shell.flush_screw((sign*x,y,z),0,-sign,radius)


def heel_pan(shell,x):
    # Split the two UV islands along one shared edge at Y 508. The rim
    # stays continuous and both halves have the same texel density.
    corners = list(rounded_outline(PAN_WIDTH/2,HALF_PAN,19,5))
    half = len(corners)//2
    outline = [(PAN_WIDTH/2,0),*corners[:half],(-PAN_WIDTH/2,0),*corners[half:]]
    shell.group = 'heel pan'
    _,top = shell.loft([[(x+u,508+v,z) for u,v in outline] for z in (-851,-849)],
                       TRIM,cap=False)
    wide = RECT['floor'][2]
    if shell.s.tandem:
        from .enclosure import heel_uv
        heel_uv(shell,x,top,half,wide,PAN_PPM,HALF_PAN)
        shell.group = 'fixed'
        return
    for island,indices in ((0,[*range(half+1,len(top)),0]),(1,range(half+2))):
        uv = []
        for i in indices:
            u,v = outline[i]
            px = (island+.5)*wide/2+u*PAN_PPM
            uv.append(((px-9)/(wide-18),v/HALF_PAN+1-island))
        shell.face([top[i] for i in indices],'floor',uv)
    shell.group = 'fixed'


def rail_land(y, width):
    # Vertical from the sill to the panel, faired into the taper beyond it.
    return min(435, width-18)


def build_tub(s):
    shell = Batch(s,'CockpitTub_'+s.suffix)
    aft,fore = s.aft,s.forward
    end = BOW if s.stations else fore
    liner_end = PLANE if s.stations else min(fore-15,PLANE)
    scale = 1
    if s.stations:
        wall = [footprint(t,18) for t in s.stations if footprint(t,18)[1]<=fore+.001]
        scale = wall[-1][0]/459
        forebody(shell,s)
    # Pressed U-section, chamfered lower longerons and recessed transverse ribs.
    shape = [(0,-857),(316,-857),(380,-824),(440,-695),(440,-236),
             (459,-236),(459,-700),(393,-838),(321,-876),(0,-876)]
    def rolled_return(profile):
        """Relieve the inner face locally, keeping an unbroken pressure wall."""
        x = profile[3][0]
        width = max(u for u,z in profile)
        back = min(449,width-7)
        assert x<=back<=width-7
        return profile[:4]+[(x,-530),(back,-515),(back,-303),(x,-287)]+profile[4:]
    for sign,x in ((-1,CONSOLE_LEFT_X_M/MM),(1,CONSOLE_RIGHT_X_M/MM)):
        if s.tandem:
            # The two halves meet at X=0. Omit only the two opposing
            # vertical walls buried between the deck and its lower skin.
            base,joint = shell.loft([[(sign*u,y,z) for u,z in rolled_return(shape)]
                                 for y in (aft,end)],GRAY,cap=not s.stations,buried=(0,))
            if s.stations:
                # The nose continues through the taper. Close only the aft end.
                shell.face(base[::-1],GRAY)
        else:
            shell.plate(1,aft,end,[(sign*u,z) for u,z in shape],GRAY)
        if s.stations:
            shell.group = 'forward shell'
            # Carry the full lower U-section through the heel pans. Leave
            # the liner at full width beside the P-09 console rear corners.
            def section(w,y):
                edge = rail_land(y,w) - (2 if s.tandem else 0)
                inner = max(edge+1,min(440,w-14))
                profile = [(u*w/459,z) for u,z in shape[:3]]
                land = -238 if s.tandem else -236
                profile += [(inner,-695),(inner,land),(edge,land),(edge,-224),(w,-224)]
                profile += [(u*w/459,z) for u,z in shape[6:]]
                if s.tandem:
                    profile = rolled_return(profile)
                return [(sign*u,y,z) for u,z in profile]
            stations = [section(w,y) for w,y in wall]
            if s.tandem:
                # The straight and tapering troughs meet at BOW. An end
                # cap here used to run down inside the wall behind the
                # gear pull and show through as a broken line at grazing
                # depth slopes. Close only the actual step at the sill.
                rings = shell.loft(stations,GRAY,cap=False,buried=(0,))
                first = rings[0]
                assert all((shell.points[a]-shell.points[b]).length<.001
                           for a,b in zip(joint[:8]+joint[10:],first[:8]+first[12:],strict=True))
                shell.face([joint[9],*first[11:7:-1],joint[8]],GRAY)
                shell.face(rings[-1],GRAY)
            else:
                shell.loft(stations,GRAY)
            shell.group = 'fixed'
        # The pressed shell itself is the fuselage-side skin. No second
        # set of access doors or stiffeners is visible behind it.
        # FS 36231 continuous liner. Keep the service cards, latch and
        # lever bearing clear of the two flush, riveted access covers.
        shell.group = 'liner'
        # The pressed liner turns into the shell beyond the trim flange.
        top = -234 if s.tandem else -236
        # Carry the liner behind the trim end and the casting face.
        stop = liner_end+1 if s.tandem else liner_end
        if s.tandem:
            from .enclosure import formed_liner,catch_base
            formed_liner(shell,sign,stop)
        else:
            shell.plate(0,sign*435,sign*(442 if s.tandem else 440),
                        [(aft+12,top),(stop,top),(stop,-505),(stop-6,-511),(aft+12,-511)],GRAY)
            for y in (201,603):
                cover(shell,sign,435,y,-433,152,126,15)
                for dy in (-62,62):
                    for dz in (-49,49):
                        flush_head(shell,sign,433.4,y+dy,-433+dz,3.1)
        shell.group = 'sill trim'
        if s.stations:
            # Terminate both liner lands on the casting, square at the joint.
            def trim_section(x,drop):
                return [(sign*x,y,z) for y,z in (
                    (aft+5,-236),(liner_end,-236),(liner_end,-270),
                    (BOW+10,-270+drop),
                    (BOW,-270),(aft+9,-270),(aft+5,-266))]
            shell.loft([trim_section(x,d) for x,d in
                        ((425,1.25),(426.5,.32),(428,0),(437 if s.tandem else 435,0))],TRIM)
            for y in range(BOW,round(liner_end)-12,77):
                flush_head(shell,sign,425,y,-249,3.35)
        else:
            stop = liner_end if s.tandem else end
            shell.plate(0,sign*425,sign*(437 if s.tandem else 435),[(aft+5,-236),(stop,-236),
                        (stop,-270),(aft+9,-270),(aft+5,-266)],TRIM)
        shell.block((sign*434,(aft+17+liner_end)/2,-271.5),(2,liner_end-aft-17,3),SHADOW)
        # Shallow keeper inserts. Flush dark seats, no hidden back boxes.
        shell.group = 'keeper'
        if s.tandem:
            catch_base(shell,sign)
        else:
            for y in (-191,49,290):
                for seat,w,h,r,key in ((424.9,51,17,4,SHADOW),(424.6,40,12,3,GRAY)):
                    shell.face(shell.ring([(sign*seat,y+u,-251+v)
                               for u,v in rounded_outline(w/2,h/2,r,5)]),key)
                flush_head(shell,sign,424.6,y,-251,3)
        # Cope both rail ends around the outer hinge cheek. The inboard
        # corner is mitered clear of the rotating 26 mm knuckle.
        shell.group = 'rail end'
        if s.tandem:
            # One sill per station. The sloped bridge owns Y -390..0.
            y0 = aft if s.seat else 0
            shell.loft([[(sign*x,y,z) for x,z in ((421,-236),(457,-236),
                        (457,-229),(454,-226),(424,-226),(421,-229))]
                        for y in (y0,end)],TRIM,cap=False,buried=(1,))
        for direction,stop in (() if s.tandem else ((-1,aft),(1,end))):
            plan = [(419,stop),(459,stop),(459,HINGE+direction*30),
                    (449,HINGE+direction*20),(449,HINGE+direction*16),
                    (425,HINGE+direction*16),(419,HINGE+direction*22)]
            shell.plate(2,-236,-224,[(sign*u,y) for u,y in plan],TRIM)
        shell.group = 'fixed'
        for y in range(round(aft)+28,round(min(end,liner_end))-12,77):
            # Leave the tangent of the rear corner unobstructed.
            if s.tandem and s.seat and y==round(aft)+105:
                y += 16
            flush_head(shell,sign,425,y,-249,3.35)
        for y in (aft+64,-145,61,288,514):
            flush_head(shell,sign,435,y,-285,4)
        shell.group = 'striker'
        if not s.tandem:
            for y in (-65,248):
                shell.plate(0,sign*432,sign*435,[(y+d,h) for d,h in
                    ((-45,-273),(-43,-270),(43,-270),(45,-273),(42,-289),(39,-292),
                     (20,-302),(16,-303),(-16,-303),(-20,-302),(-39,-292),(-42,-289))],ALLOY)
                shell.loft([[(sign*(426+u),y+v,h) for u,v in rounded_outline(w,d,2,2)]
                            for h,w,d in ((-270,6,23.5),(-270.8,7,24.5),
                                          (-275,7,24.5),(-276,6,23.5))],STEEL)
                for side in (-1,1):
                    shell.loft([[(sign*u,y+side*t,v) for u,v in
                                 ((420+inset,-275.8),(432.2,-275.8),(432.2,-298+inset),
                                  (430+inset,-296+inset),(420+inset,-279))]
                                for t,inset in ((18,1),(18.7,0),(20.3,0),(21,1))],TRIM)
                    flush_head(shell,sign,432,y+side*33,-283,4)
        shell.group = 'fixed'
        if s.tandem:
            from .f2_console import frames
            frames(shell,sign)
        else:
            # Under-console stiffeners support the nominal 146.05 mm rail bays.
            rail,_,_ = ms25212_panel_dimensions_mm(12)
            top = CONSOLE_TOP_Z_M/MM - 76
            # The lower pads bear against P-09 at its -591 mm seating plane.
            shell.group = 'console seat'
            # Concealed console core, a vertical return and its lower flange.
            shell.block((x,162,top-73),(rail-28,741,146),GRAY)
            shell.group = 'fixed'
            inner = abs(x)-rail/2
            web = inner+5.5
            shell.plate(1,-211.5,532,[(sign*(inner+dx),z) for dx,z in
                        ((5.5,-839),(5.5,top),(9,top),(14,top-5),(14,-839))],GRAY)
            # The top return covers the rib ends and stays inside the sloping
            # console well. Its underside is exactly the Z -591 bearing plane.
            shell.group = 'console flange'
            shell.plate(1,-211.5,532,[(sign*(inner+dx),top+dz) for dx,dz in
                        ((0,0),(9,0),(6,4.5),(1,4.5),(0,3.5))],TRIM)
            shell.group = 'fixed'
            shell.block((x-sign*69,162,-848),(22,747,18),GRAY,3,2)
            bays = (-78,155,392)
            for y in bays:
                cover(shell,sign,web,y,-714,175,170,17)
                for dy in (-73,73):
                    for dz in (-70,70):
                        flush_head(shell,sign,web-1.6,y+dy,-714+dz,3.6)
            # Rib centrelines bisect the gaps, with one end post at each end.
            # Turn the leading corners in just behind the inner rail edge.
            posts = [-187]+[(a+b)/2 for a,b in zip(bays,bays[1:])]+[506]
            for y in posts:
                assert min(abs(y-c) for c in bays)>175/2+9
                # The exposed edges turn into the web. Run the chamfer
                # into each seat, with no hidden end caps or outboard back.
                profile = [(5.5,-9),(2.5,-9),(1.2,-8.4),(.6,-7),
                           (.6,7),(1.2,8.4),(2.5,9),(5.5,9)]
                shell.group = 'rib'
                shell.loft([[(sign*(inner+dx+bevel*(5.5-dx)/4.9),y+dy,z)
                             for dx,dy in profile]
                            for z,bevel in (((-839,0),(top,0)) if s.tandem else ((-839,1.5),(-837,0),(top-2,0),(top,1.5)))],
                           GRAY,cap=False,closed=False)
                shell.group = 'fixed'
        # Heel pans have raised side lips and longitudinal wear channels.
        x = sign*176
        shell.block((x,508,-854),(177,698,6),GRAY,10,2)
        heel_pan(shell,x)
        if s.tandem:
            from .enclosure import pedal_bay
            pedal_bay(shell,sign)
        shell.group = 'pan lip'
        for dx in (-85.5,85.5):
            # Sit on the top of the pan flange. Both return ramps are
            # tangent to the full-height run and end at the pan stations.
            shell.plate(0,x+dx-2,x+dx+2,[(169,-851),(169,-848),(170,-845),
                         (174,-841),(178,-839.5),(838,-839.5),(842,-841),
                         (846,-845),(847,-848),(847,-851)],ALLOY)
        shell.group = 'fixed'
        # The aft post terminates below the cross rail and steps around
        # the longitudinal sill trim, outside the hinge pedestal.
        # Radius the post into the liner and follow the lower chine.
        corners = ((aft,1,((15,0),(54,0),(69,1),(76,4),(80,9),(82,15))),
                   (fore,scale,((-46.5,6),(-43.5,1),(-39.5,0),(-18.5,0),(-14.5,1),(-11.5,6))))
        if s.seat and s.tandem:
            # Start at the deck nose and widen the radius down the rolled
            # return. The ends of each arc meet the diaphragm and liner.
            rows = []
            for z,y,inner,r in ((-221.94,-300.7,421,15),(-236.2,-300.7,421,22),
                                (-244,-300.7,424.8,26),(-270,-300.7,424.8,30),
                                (-280,-300.7,431,31),(-290,-300.7,435,32),
                                (-301,-300.7,435,34),(-318,-302,435,34),
                                (-332,-308,435,34),(-348,-323,435,34),
                                (-357,-340,435,34),(-362,-355,435,34),
                                (-423,-354,435,34),(-475,-353,435,6),
                                (-490,-352,435,3),(-625,-352,435,3),
                                (-695,-352,435,34),(-769,-352,397,34)):
                start = inner-r
                arc = [(start+r*sin(i*pi/12),y+r*(1-cos(i*pi/12))) for i in range(7)]
                # Roll the foot back against the liner beside the extended
                # three-phase board, preserving the original top radii.
                lip=min(6,r*.28)
                contour = [(start-lip,y-.45),*arc,(inner+2,y+r+2),
                           (inner+4,y-3),(start-lip,y-3)]
                rows.append([(sign*x,v,z) for x,v in contour])
            shell.loft(rows,GRAY)
            corners = corners[1:]
        for centre,k,stations in corners:
            if s.tandem and centre==aft:
                # Relief for the outer rail and breaker wing, not a
                # shorter console or an intrusion through PHASE C.
                shell.loft([[(sign*u,y,z) for u,z in (
                    (391+d,-767),(431+d*.14,-653),(432+d*.14,-488),
                    (430+d*.2,-466),(409+d*.39,-435),(391+d,-408),
                    (391+d,-251),(393+d,-244),(400+d,-239),
                    (420,-239),(423,-242),(423,-267),(427,-275),(436,-281),
                    (438,-695),(396,-806),(376+d,-806))]
                    for dy,d in stations for y in (centre+dy,)],TRIM)
                continue
            shell.loft([[(sign*u*k,centre+dy,z) for u,z in (
                (391+d,-767),(391+d,-251),(393+d,-244),(400+d,-239),
                (420,-239),(423,-242),(423,-267),(427,-275),(436,-281),
                (436,-695),(396,-806),(376+d,-806))]
                for dy,d in stations],TRIM)
    if not s.tandem:
        shell.plate(2,-238,-224,[(-395,aft+14),(395,aft+14),(395,HINGE-13),
                             (389,HINGE-7),(389,HINGE+15),(382,HINGE+22),
                             (-382,HINGE+22),(-389,HINGE+15),(-389,HINGE-7),
                             (-395,HINGE-13)],GRAY)
    # Bulkheads finish inside their assigned station envelope.
    section = [(-440,-225),(-440,-695),(-380,-824),(-316,-857),(316,-857),
               (380,-824),(440,-695),(440,-225)]
    for y,direction in ((aft,1),(fore,-1)):
        k = scale if direction<0 else 1
        if s.tandem:
            k *= 444/440
            y += 4*direction
            section[0],section[-1] = (-440,-227),(440,-227)
        shell.plate(1,y,y+direction*14,[(x*k,z) for x,z in section],GRAY)
        # Behind the seat the pressure diaphragm is flat. Only the
        # forward footwell exposes the pressed returns and access skins.
        if direction<0:
            for x in (-276,-82,82,276):
                shell.block((x*k,y-18,-540),(21,8,615),TRIM)
            for z in (-263,-518,-806):
                shell.block((0,y-25,z),(750*k,6,21),SHADOW)
            for x in (-174,174):
                shell.face(shell.ring([(x*k+u,y-14.1,-391+v)
                           for u,v in rounded_outline(71*k,88,18,5)]),'sheet')
    bed = .2 if s.tandem else 0
    shell.block((0,(aft+fore)/2,-855-bed),(166,fore-aft-35,4+2*bed),GRAY)
    if s.tandem:
        from .f2_trim import holders
        holders(shell)
        return shell.emit()
    shell.block((434.8,433,-313),(.4,161,78),GRAY,2,0,'placard')
    shell.block((434.8,354,-445),(.4,52,51),SHADOW,2,0,'latch')
    # Centre the single correction card in the clear span of the port pads.
    shell.group = 'correction card'
    shell.block((-434.7,91.5,-325),(.6,121,68),TRIM,3,0)
    shell.props[-1] = ('service',None,shell.group)
    for dz in (-33,33):
        shell.block((-434.1,91.5,-325+dz),(.6,120,2),STEEL)
    for dy in (-59,59):
        shell.block((-434.1,91.5+dy,-325),(.6,2,64),STEEL)
    return shell.emit()


def panel_arch(*,tandem=False,rear=False):
    """Roll off the top of the casting at the sill without losing a support.

    Sample by arc length. Put the last two spans on the roll from the
    windscreen sill to the vertical liner. All dimensions are eye-relative mm.
    """
    crown,foot = LIP+21,-237
    sill_t = ((crown-SILL)/(crown-foot))**(1/3)
    t = np.linspace(0,1,513)
    length = np.r_[0.,np.cumsum(np.hypot(np.diff(304*t),np.diff((crown-foot)*t**3)))]
    stop = np.interp(sill_t,t,length)
    spans = np.r_[np.linspace(0,stop,27),np.linspace(stop,length[-1],3)[1:]]
    path = [(121+304*u,crown+(foot-crown)*u**3) for u in np.interp(spans,length,t)]
    if not tandem:
        return path
    # Fig 1-13 and owner photos 01/02 give a very shallow arc from the
    # sight to the hydraulic pair. The rear board has a straight crown
    # (Figs 1-8 and 1-14), then rolls into its longer sloping shoulder.
    # Carry each contour through the deck, pad and machined panel rim.
    end = path[-3][0]-141
    curve = (-96.5-SILL-.34*end)/(end*end)
    def rise(x,z):
        delta = x-121
        if rear:
            s = min(delta,40.)
            q = s*s/80.+max(0.,delta-40.)
            return -96.5-.34*q-curve*q*q
        low = -89.5-.10*delta-.00022*delta**2
        t = min(1,max(0,(x-282)/59))
        return low+(z-low)*t*t*(3-2*t)
    return [(x,rise(x,z)) for x,z in path[:-3]]+path[-3:]


def build_glareshield(s):
    if not s.stations:
        return rear_glareshield(s)
    cowl = Batch(s,'Glareshield_'+s.suffix)
    # One welded skin. Fit the cutout around the 234 mm ASG-31 cassette
    # and ease the centre down under the forward edge of the housing.
    start = s.stations.index(SIGHT_BACK)
    span,_ = footprint(s.stations[start],-12)
    # The flat rail flange takes over where the common arch crosses the sill.
    shoulder = panel_arch(tandem=s.tandem)
    half = shoulder[:-2]+[(span,SILL)]
    meridian = [(0,-100),(25,-99),(47,-95)]
    meridian += ([(75,-91),(97,-90)] if s.tandem else [(75,-89),(97,-85)])+half
    profile = [(-x,z) for x,z in meridian[:0:-1]]+meridian
    rows = []
    for t in s.stations[start:-1]:
        w,y = footprint(t,-12)
        u = (t-SIGHT_BACK)/(1-SIGHT_BACK)
        lift = (1-u)*(1+.89*u)
        # Fade the shoulder into a round section near the nose. Its height
        # remains below the windscreen all the way to the rubber channel.
        rows.append([(x*w/span,y,SILL+lift*((z-SILL)*(1-u*u)+
                     u*u*118*(1-(x/span)**2))) for x,z in profile])
    # Keep all 65 transverse samples at the lip and through the panel.
    # The buried foredeck tapers to a point. Pair its spans progressively
    # past the avionics bay with shared indices on every transition.
    deck = []
    for row,station in zip(rows,s.stations[start:-1],strict=True):
        step = 1 if station<.35 else 2 if station<.75 else 4
        ring = cowl.ring(row[::step])
        if deck:
            prev = deck[-1]
            if len(prev)==len(ring):
                cowl.bridge(prev,ring,BLACK,False)
            else:
                assert len(prev)==2*len(ring)-1
                for i,(a,b) in enumerate(zip(ring,ring[1:])):
                    l,m,r = prev[2*i:2*i+3]
                    cowl.face([l,m,a],BLACK)
                    cowl.face([m,b,a],BLACK)
                    cowl.face([m,r,b],BLACK)
        deck.append(ring)
    tip, = cowl.ring([(0,BOW+RUN-12,SILL)])
    for a,b in zip(deck[-1],deck[-1][1:]):
        cowl.face([a,b,tip],BLACK)

    # Run the two halves of the rolled lip directly into that first row.
    # The end of each transverse row lands on a matching rubber profile.
    n = len(half)
    cutout = deck[0][n-1:1-n]
    for side in (-1,1):
        if s.tandem:
            from .enclosure import front_brow
            edge = deck[0][:n][::-1] if side<0 else deck[0][-n:]
            front_brow(cowl,side,half,edge)
        else:
            def lip_y(x):
                return PLANE-86+44*(x/span)**2
            sections = []
            roll = [(0,-10),(0,-6),(2,-2),(6,0),(12,1)]
            for t,(dy,dz) in zip(s.stations[:start],roll,strict=True):
                # End each roll inside the bullnose at its own longitudinal
                # station. Pulling the first corner back to BOW makes a thin fin.
                row = [(side*x,lip_y(x)+dy,z+dz) for x,z in half[:-2]]
                x,z = half[-2]
                row.extend(((side*x,lip_y(x)+dy,SILL+dz*.53),
                            (side*419,lip_y(419)+dy,SILL-2.3+dz*.24)))
                sections.append(row)
            lip = cowl.loft(sections,BLACK,cap=False,closed=False)
            edge = deck[0][:n][::-1] if side<0 else deck[0][-n:]
            cowl.bridge(lip[-1],edge,BLACK,False)
            sidewall = [row[0] for row in lip]
            cutout = sidewall+cutout if side<0 else cutout+sidewall[::-1]
            # Return the lower skin to the grey casting. End the last chord
            # within the rolled shoe instead of leaving a visible sheet edge.
            lower = lip[0][-10:]
            lining = cowl.ring([(cowl.points[i].x,PLANE+1,cowl.points[i].z-1.2)
                                for i in lower])
            cowl.bridge(lower,lining,BLACK,False)
            # Rolled piping follows the curve of the aft edge.
            cowl.loft([[(side*x,lip_y(x)+4+1.5*cos(a*pi/3),z-1.4+1.6*sin(a*pi/3))
                        for a in range(5)] for x,z in half[:-1]],GRIP,cap=False,closed=False)
        # The skirt borrows the actual inner deck and outer tub station
        # edges. Merge the two Y grids to avoid wedges between their chords.
        inside = [footprint(t,-12) for t in s.stations]
        outside = [footprint(t,18) for t in s.stations]
        def at(rows,y):
            for (x0,y0),(x1,y1) in zip(rows,rows[1:]):
                if y0<=y<=y1:
                    return x0+(x1-x0)*(y-y0)/(y1-y0)
            raise ValueError(y)
        lands = [(rail_land(y,w),y) for w,y in outside]
        # Roll down from the wing into the 425 mm trim edge. Use the
        # wing's last lip point as a station so the flat top supports it.
        wing_y = 607+44*(half[-2][0]/421)**2 if s.tandem else sections[0][-2][1]
        liner_end = PLANE
        stations = {y for _,y in inside+outside if y<liner_end}
        stations.update((BOW+12,BOW+50,wing_y,liner_end-8,liner_end-3,liner_end))
        skirt = []
        for y in sorted(stations):
            w,x = at(inside,y),at(lands,y)
            if y<=wing_y:
                t = (y-BOW)/(wing_y-BOW)
                a = 419-18*t*t*(3-2*t)
            else:
                t = (y-wing_y)/(liner_end-wing_y)
                a = 401+5*t*t*(3-2*t)
            # Fade the bullnose into the deck at the panel. The larger
            # elliptical underside is tangent to the trim's top surface.
            r = min(4,.8*(w-a))
            profile = [(w,SILL-.15)]
            for j in range(5):
                theta = j*pi/8
                profile.append((a+r*(1-sin(theta)),SILL-r*(1-cos(theta))))
            for j in range(7):
                theta = j*pi/12
                profile.append((a+(425-a)*(1-cos(theta)),-224-12*sin(theta)))
            profile.extend(((x,-236),(x,-224),(w,-224)))
            skirt.append([(side*u,y,h) for u,h in profile])
        cowl.group = 'skirt'
        if s.tandem:
            # Tuck the flange into the stationary scarf past the joint
            # plane, clear of the coincident forward shell end cap.
            skirt[0] = [(x,y-.13,z) for x,y,z in skirt[0]]
        cowl.loft(skirt,BLACK,buried=(0,14,15))
        cowl.group = 'fixed'
    # Fold down the sight recess without bridging over the optical bay.
    inner = cowl.ring([(cowl.points[i].x,cowl.points[i].y,-102) for i in cutout])
    for i in range(1,len(cutout)):
        # A vertical segment already lies on the return. Its projected
        # strip has zero width and needs no triangles.
        if (cowl.points[inner[i]]-cowl.points[inner[i-1]]).length>.0001:
            cowl.face([cutout[i-1],cutout[i],inner[i],inner[i-1]],BLACK)
    return cowl.emit()


def rear_glareshield(s):
    """One rolled brow and the closed deck against the windblast bulkhead."""
    if s.tandem:
        from .enclosure import aft_brow
        return aft_brow(s)
    cowl = Batch(s,'Glareshield_'+s.suffix)
    half = panel_arch()[:-2]+[(421,-220)]
    path = [(-x,z) for x,z in reversed(half)]+[(0,half[0][1])]+half
    skin,welt = [],[]
    for x,z in path:
        y = PLANE-86+44*(x/425)**2
        # The shallow ramp ends under the windblast frame. Turn the skin
        # down past the bulkhead's top and carry the cheeks into the sill.
        h = -176+(z-half[0][1])*.39
        skin.append([(x,v,t) for v,t in (
            (y,z-6),(y+2,z-2),(y+6,z),(y+16,z+1),(PLANE+22,z-1),
            (825,.76*z+.24*h),(999,h+4),(1031,h),(1038,h-3),
            (1044,h-10),(1044,-267),(PLANE+18,-268),(PLANE+18,z-10),
            (y+12,z-11),(y+5,z-11),(y+1,z-9))])
        welt.append([(x,y+4+1.4*cos(i*pi/4),z-1.2+1.6*sin(i*pi/4)) for i in range(6)])
    cowl.loft(skin,BLACK)
    cowl.loft(welt,GRIP,cap=False,closed=False)
    for side in (-1,1):
        # One rounded rubber return under the last two brow chords.
        # The full toe rests at -236, clear of the trim hardware below it.
        def shoe(y,x):
            return [(side*u,y,h) for u,h in (
                (x,-224),(x+1,-220.5),(min(x+3,426.5),-218.5),(427,-218.5),
                (432,-220),(435,-224),(435,-235.8),(425,-236),
                (x+5,-233.8),(x+1,-229))]
        cowl.loft([shoe(y,x) for y,x in ((622,424),(632,421),(642,414),
                   (653,407),(671,404),(690,405),(703,410),(733,416),
                   (966,420),(1039,422))],BLACK)
        # The forward skirt is behind the panel plane and inside the tub.
        cowl.plate(0,side*420,side*436,[(701,-235),(717,-270),
                   (1037,-270),(1037,-229),(733,-229)],BLACK)
    return cowl.emit()


def bow_foot(y):
    """Top of the fixed scarf from the split line to the screen gasket."""
    return 29*(BOW-y)/(BOW-JOINT)


def landing(width,height,i,steps,foot):
    # Re-space the first two chords above the land. Keep the elliptical
    # crown and all the mirror swivel seats at their original stations.
    j = min(i,steps-i)
    weight = max(0,1-j/2)**2
    dz = height*sin(pi*i/steps)+weight*foot
    x = width*(max(0.,1-(dz/height)**2))**.5
    if j<4:
        # The inside cheek rolls out to the flat between the two rail radii.
        toe = max(x,419.4+.15*(width-392))
        x += (toe-x)*(1-j/4)**2
    return (x if i<=steps//2 else -x),dz


def arch(body, profiles, key, steps=40, *, buried=(), sill=SILL, caps=True, clamp=None):
    """A common half ellipse for all meeting bows, gaskets and glazing stations."""
    sections = []
    for i in range(steps+1):
        row = []
        for y,w,h in profiles:
            if body.s.tandem:
                foot = bow_foot(y) if body.name.startswith('WindscreenBow') else 29
                x,z = landing(w,h,i,steps,foot)
            else:
                a = pi*i/steps
                weight = max(0,1-min(i,steps-i)/2)**2 if y>=530 and w<=415 else 0
                x,z = (w+(421+.30*(w-392)-w)*weight)*cos(a),h*sin(a)
            row.append((x,y,sill+z))
        sections.append(row)
    first = len(body.props)
    body.loft(sections,key,cap=caps and not body.s.tandem,buried=buried)
    if body.s.tandem and clamp:
        # The retaining strip shares the actual fitted face. Leave the
        # mirror lands in the same plane and carry the strip over the crown.
        band,tile = clamp
        visible = [i for i in range(len(profiles)) if i not in buried]
        for step in range(steps):
            index = first+step*len(visible)+visible.index(band)
            lo = 2*(step%(steps//2))/steps
            hi = lo+2/steps
            body.props[index] = (tile,[(0,lo),(1,lo),(1,hi),(0,hi)],body.group)


def glazing(body, stations):
    body.loft([[(width*cos(i*pi/40),y,SILL+h*sin(i*pi/40)) for i in range(41)]
               for y,width,h in stations], 'glass', cap=False,closed=False)


def windscreen_skin(bow, stations):
    # At the bow the pane is elliptical. Ease towards a shallower optical
    # centre without a crease, keeping the crown on the same straight rake.
    rows = []
    for t in stations[:-1]:
        w,y = footprint(t)
        flat = .35*t*t*(3-2*t)
        row = []
        for i in range(41):
            a = pi*i/40
            row.append((w*cos(a),y,SILL+roof(y)*sin(a)*(1+flat*cos(a)**2)))
        rows.append(row)
    mesh = bow.loft(rows,'glass',cap=False,closed=False)
    tip, = bow.ring([(0,BOW+RUN,SILL)])
    for a,b in zip(mesh[-1],mesh[-1][1:]):
        bow.face([a,b,tip],'glass')


def build_windscreen(s):
    bow = Batch(s,'WindscreenBow_'+s.suffix)
    bow.group = 'bow seal'
    arch(bow,[(JOINT,401,360),(JOINT,441,roof(JOINT)),(559,441,roof(559)),
              (559,401,360)],RUBBER,caps=not s.tandem)
    bow.group = 'fixed'
    # Edge k joins section points k-1 and k. Omit the mating strips
    # between the metal crown, black facing and rubber. Coincident
    # grey/black triangles otherwise alternate at grazing angles.
    arch(bow,[(559,401,360),(559,441,roof(559)),(572,441,roof(572)),
              (585,441,roof(585)),(585,398,354),(568,398,354)],GRAY,buried=(0,1,4,5),caps=not s.tandem)
    arch(bow,[(559,401,360),(568,398,354),(585,398,354),(582,392,349),
              (566,392,349)],BLACK,buried=(1,2),caps=not s.tandem)
    arch(bow,[(585,398,354),(585,441,roof(585)),(BOW,441,RISE),
              (BOW,415,371)],RUBBER,buried=(1,),caps=not s.tandem)
    bow.group = 'windscreen'
    windscreen_skin(bow,s.stations)
    bow.group = 'base seal'
    # Sweep once from port to starboard, with one shared apex section.
    # The inner rubber lip lands on the coaming at -12. The glass seats
    # at offset zero and the outer flange meets the shell at +18.
    path = [(-1,t) for t in s.stations]+[(1,t) for t in s.stations[-2::-1]]
    for key,section in (
        (RUBBER,[(-12,0),(-9,5),(-3,6),(0,0),(5,6),(7,5),(7,-6),(-12,-6)]),
        (GRAY,[(7,-6),(7,5),(12,6),(17,3),(18,-6)])):
        runs = []
        for side,t in path:
            row = []
            for offset,z in section:
                x,y = footprint(t,offset)
                if offset in (-9,-3):
                    # Feather the two inside ridges into the shallow pane.
                    # Leave the exterior retaining lip at its full height.
                    u = min(1,(1-t)/.16)
                    tip = .37*roof(BOW+RUN+offset)
                    z = tip+(z-tip)*u*u*(3-2*u)
                row.append((side*x,y,SILL+z))
            runs.append(row)
        # The tub closes the underside and the bow closes both returns.
        buried = (6,7) if key==RUBBER else (0,1)
        rings = bow.loft(runs,key,cap=not s.tandem,
                         buried=buried if s.tandem else (6,) if key==RUBBER else (1,))
        if key==RUBBER:
            bow.inner_bead = [row[:4] for row in rings]
    bow.group = 'shoe'
    for sign in (-1,1):
        outline = [(sign*u,z) for u,z in
                   ((419,-224),(459,-224),(459,-220),(457,-218),(421,-218),(419,-220))]
        if s.tandem:
            # Match the rail end at the split, then lower the seat to the
            # windscreen. The full-width web closes the sill underneath.
            def scarf(y,t):
                top = SILL+bow_foot(y)
                inside = 413+6*t
                outer = 451.1+7.9*t
                return [(sign*x,y,z) for x,z in (
                    (inside,-220-3*t),(421,-226.2),(454,-226.2),
                    (outer,-222),(outer,top-3),(outer-3,top),
                    (419.15,top),(inside,top-3.5+1.5*t))]
            bow.loft([scarf(y,t) for y,t in ((JOINT,0),(559,.12),
                      (572,.5),(585,.94),(590.25,1))],BLACK)
        else:
            bow.plate(1,JOINT,BOW,outline,BLACK)
    return bow


def mirrors(canopy, arch_y=530, sill=SILL, land=(399,358)):
    # The long axis follows the cheek. Yaw around vertical first so the
    # inward cant is independent of the tilt of each teardrop in elevation.
    start = len(canopy.points)
    cant, tilt = radians(16.5), radians(33.5)
    for sign in (-1,1):
        centre = Vector((sign*(land[0]+9)*cos(radians(31.5)),486,sill+(land[1]+7)*sin(radians(31.5))))
        lateral = Vector((sign*cos(cant),-sin(cant),0))
        back = Vector((sign*sin(cant),cos(cant),0))
        across = lateral*cos(tilt)+Vector((0,0,sin(tilt)))
        along = -lateral*sin(tilt)+Vector((0,0,cos(tilt)))

        def contour(w,h,depth):
            # Curve the spine with the bow, keep the lower end full and
            # roll off the upper end. The silver and lip share a 720 mm
            # radius of curvature, with a narrow return around the glass.
            for i in range(36):
                t = tau*i/36
                v = sin(t)
                u = w*cos(t)*(1+.45*v*v)*(1-.12*v)-7.5*(h*v/77)**2
                z = h*v
                sag = (u*u+z*z)/1440
                yield centre+across*u+along*z+back*(depth+sag)

        lens = canopy.loft([contour(26.8*k,74.3*k,0) for k in (.25,.5,.75,1)],
                           'mirror',cap=False)
        hub, = canopy.ring([centre])
        for i,p in enumerate(lens[0]):
            canopy.face([hub,lens[0][i-1],p],'mirror')
        shell = canopy.loft([contour(w,h,d) for w,h,d in (
            (26.8,74.3,-1),(28.3,76,-1),(29,77,.5),(29,77,5),
            (27.5,75,9),(24,69,12.5),(18,56,15.5),(10,32,18))],
            BLACK,cap=False)
        canopy.bridge(lens[-1],shell[0],BLACK)
        crown, = canopy.ring([centre+back*19])
        for i,p in enumerate(shell[-1]):
            canopy.face([shell[-1][i-1],p,crown],BLACK)

        # Each shoe lies on a single facet of the moving inner arch
        # (399 x 358 at Y 536..548), not on the ideal ellipse between
        # its vertices. Both flat lands run from 536 to 545 mm.
        for j in (5,8):
            a,b = [Vector((sign*land[0]*cos(i*pi/40),0,sill+land[1]*sin(i*pi/40)))
                   for i in (j,j+1)]
            mid = (a+b)*.5
            tangent = (b-a).normalized()
            inward = Vector((-sign*tangent.z,0,sign*tangent.x))
            # A racetrack flange with a flat land on the arch.
            # The screw head is recessed into the machined top face.
            rim = 12 if canopy.s.tandem else 20
            swivel = 16 if canopy.s.tandem else 20
            shaft = 12 if canopy.s.tandem else 16
            def flange(d,r):
                for k in (0,1):
                    for q in range(rim//2):
                        a = (k-.5+q/(rim//2-1))*pi
                        yield (mid+inward*d+tangent*((1-2*k)*7+r*cos(a))+
                               Vector((0,540.5+r*sin(a),0)))

            def recess(d,r):
                for i in range(rim):
                    a = tau*(i-(rim-2)/4)/rim
                    yield mid+inward*d+tangent*(r*cos(a))+Vector((0,540.7+r*sin(a),0))

            canopy.group = 'arch clamp'
            plate = canopy.loft([flange(0,4.5),flange(3.2,4.5),flange(4,3.7),
                                 recess(4,3.1),recess(3.55,2.65)],ALLOY,cap=False)
            canopy.face(plate[-1],'screw',[(.5+.49*cos(tau*i/rim),.5+.49*sin(tau*i/rim))
                                           for i in range(rim)])

            # Mill a flat along the foot of the socket where it bears on
            # the flange. Round the lip around the exposed half of the ball.
            pin = mid+inward*8.5
            def socket(y,r):
                for i in range(swivel):
                    a = tau*i/swivel
                    yield (pin+Vector((0,y,0))+tangent*(r*sin(a))+
                           inward*max(-4.85 if y>=535 else -8,r*cos(a)))
            canopy.group = 'swivel'
            shoulder = [(525.5,5.9),(525.5,6.9),(526.4,7.7),(535,7.5),(537.4,6.6)]
            if not canopy.s.tandem:
                shoulder.insert(3,(529,7.7))
            cup = canopy.loft([socket(y,r) for y,r in shoulder],ALLOY,cap=False)
            canopy.face(cup[-1],ALLOY)
            canopy.turn(pin,1,[(518.4,2.2),(519.5,4.1),(521,5.35),(523,6.05),
                               (524.5,6.2),(526,6)],STEEL,shaft,
                               caps=(True,not canopy.s.tandem))

            # Root the boss on the back, well inside the curved bezel.
            # Aim each stalk at its own ball to accommodate the pod yaw.
            base = centre-across*12+along*(-39 if j==5 else 39)
            def boss(d,r):
                for i in range(shaft):
                    a = tau*i/shaft
                    yield base+back*d+(across*cos(a)+along*sin(a))*r
            socket_base = canopy.loft([boss(d,r) for d,r in (
                (10,8.5),(17,8.5),(19,7.6),(20,6.3))],BLACK,cap=False)
            canopy.face(socket_base[-1],BLACK)
            # Bury the entire oblique root inside the boss, including the
            # high side of the upper stalk where the yaw is most apparent.
            anchor = base+back*14
            assert (anchor-centre).dot(back)-5.2>6, "Stalk inside silvering"
            ball = pin+Vector((0,524.5,0))
            axis = (ball-anchor).normalized()
            u = axis.cross(along).normalized()
            v = axis.cross(u)
            def stem(p,r):
                count = 8 if canopy.s.tandem else shaft
                for i in range(count):
                    a = tau*i/count
                    yield p+(u*cos(a)+v*sin(a))*r
            stalk = [stem(anchor,5.2),stem(ball-axis*3,4.1)]
            if not canopy.s.tandem:
                stalk.insert(1,stem(ball-axis*7,4.1))
            canopy.loft(stalk,SHADOW,cap=False)
            canopy.group = 'frame'
    for point in canopy.points[start:]:
        point.y += arch_y-530


def front_arch(lid):
    lid.group = 'moving seal'
    # A sloped return makes line contact at the crown of the fixed seal.
    stop = JOINT-2 if lid.s.tandem else JOINT
    arch(lid,[(535,407,366),(535,441,roof(535)),(JOINT,441,roof(JOINT)),
              (stop,401,360),(540,401,360)],RUBBER,buried=(0,1))
    lid.group = 'frame'
    arch(lid,[(530,415,375),(530,441,roof(530)),(535,441,roof(535)),
              (535,407,366)],RUBBER,buried=(0,3))
    arch(lid,[(530,415,375),(531,403,361),(536,399,358),(548,399,358),
              (548,401,360),(540,401,360),(535,407,366)],BLACK,buried=(0,5,6),
              clamp=(3,'tack'))


def build_canopy(s, shell):
    pivot = (0,HINGE,SILL)
    lid = Batch(s,'Clamshell_'+s.suffix,pivot)
    front_arch(lid)
    arch(lid,[(HINGE,425,393),(HINGE,448,422),(-294,451,427),(-256,452,433),
              (-249,448,429),(-249,416,399),(-256,414,395)],GRAY)
    arch(lid,[(-250,418,400),(-250,449,430),(-244,447,428),(-244,420,403)],RUBBER)
    glazing(lid,[(-249,441,420),(-198,442,431),(-118,442,442),(-32,442,448)]+
            [(y,441,roof(y)) for y in (CROWN,112,207,290,355,405,445,477,502,519,530)])
    mirrors(lid)
    # Rear diaphragm travels with the arch, flush to the hinge line.
    diaphragm = [(431*cos(i*pi/40),SILL+399*sin(i*pi/40)) for i in range(1,40)]
    diaphragm.extend([(-393,SILL+24),(-393,SILL),(393,SILL),(393,SILL+24)])
    lid.plate(1,HINGE+1,HINGE+9,diaphragm,GRAY)
    lid.block((0,HINGE+11,-202),(787,14,32),TRIM,6)
    shell.group = 'sill seal'
    shell.block((0,HINGE+11,-221),(764,17,6),RUBBER)
    for sign in (-1,1):
        lid.block((sign*193,HINGE+13,-64),(23,9,296),TRIM)
        lid.face(lid.ring([(sign*283+u,HINGE+9.1,-94+v)
                           for u,v in rounded_outline(49.5,65.5,10,5)]),'sheet')
        for h in (-173,-91,53):
            lid.flush_screw((sign*193,HINGE+17.5,h),1,1,4)
        for i in range(10):
            a = radians(7+i*8.4)
            lid.flush_screw((sign*407*cos(a),HINGE+9,SILL+380*sin(a)),1,1,3.5)
    for sign in (-1,1):
        # The fixed hinge bosses straddle each eye. The pin runs through the
        # centre of the rotating knuckle, above a relieved end of the sill.
        shell.group = 'hinge'
        for x in (402,455):
            shell.plate(0,sign*x-4,sign*x+4,[(HINGE+dy,z) for dy,z in
                        ((-21,-222),(-17,-218.5),(17,-218.5),(21,-222),
                         (21,-246),(17,-249.5),(-17,-249.5),(-21,-246))],GRAY)
            shell.turn((sign*x,HINGE,SILL),0,[(-4,14),(4,14)],GRAY,20)
        shell.turn((sign*430,HINGE,SILL),0,[(-35,6),(32,6)],STEEL,16)
        shell.screw((sign*395,HINGE,SILL),0,-sign,7)
        shell.group = 'sill seal'
        shell.plate(2,-224,-218,[(sign*u,y) for u,y in (
            (419,HINGE+22),(425,HINGE+16),(449,HINGE+16),
            (449,HINGE+22),(454.5,HINGE+28),(454.5,552),(419,552))],RUBBER)
        lid.group = 'knuckle'
        lid.turn((sign*429,HINGE,SILL),0,[(-22,13),(21,13)],SHADOW,20)
        lid.group = 'moving seal'
        # Leave the forward end open and carry its loop into the cheek.
        # The outboard shoulder meets the first chord of the glazing at
        # Y 530. The inboard miter clears the flared arch foot (X 423.1).
        inner,outer = lid.loft([[(sign*x,y,z) for y,z in (
            (-291,SILL),(518,SILL),(518,-191),(-263,-191),(-291,-198))]
            for x in (412,449)],GRAY,cap=False,buried=(2,))
        # Keep the original -291..530 mm side projection across the
        # shoulder cut, including the 96 mm minimum paint tile height.
        for ids in (inner[::-1],outer):
            lid.face(ids,GRAY,[((lid.points[i].y+291)/821,
                                .5+(lid.points[i].z+204.5)/96) for i in ids])
        rail = [inner[1],outer[1],outer[2],inner[2]]
        glass_top = 441*(1-27*sin(pi/80)/(cos(pi/80)*roof(530)))
        # Recess the tongue above the black underside to avoid a
        # coplanar patch when the canopy is viewed from below.
        for y,lo,base,top,z0 in ((530,412,441,glass_top,SILL),
                                 (531,425,439,439,SILL+.75),
                                 (538,425,439,439,SILL+.75)):
            section = lid.ring([(sign*x,y,z) for x,z in
                                ((lo,z0),(base,z0),(top,-191),(lo,-191))])
            lid.bridge(rail,section,GRAY)
            rail = section
        lid.face(rail,GRAY)
        lid.group = 'frame'
        # End the tube just forward of the aft arch's rubber return.
        # A single turned profile keeps the cap and collar concentric.
        lid.group = 'tube end'
        tube = lid.turn((sign*416,0,-194),1,[(-243,5.5),(-242,8),(-240,9.5),
                                           (-233,9.5),(-232,8),(525,8)],TRIM,16,
                        caps=(True,False))
        lid.props[-1] = (STEEL,None,lid.group)
        # Swage the last 6 mm before the socket, offsetting the neck
        # outboard to clear the sloping inner face from Y 531 onward.
        tip = tube[-1]
        for y in (531,538):
            ring = lid.ring([(sign*417.5+6.3*cos(i*pi/8),y,-194+6.3*sin(i*pi/8))
                             for i in range(16)])
            lid.bridge(tip,ring,TRIM)
            tip = ring
        lid.face(tip,TRIM)
        lid.group = 'frame'
        for y in (-197,362,402):
            lid.turn((sign*416,y,-194),1,[(-7,9.2),(7,9.2)],SHADOW)
            lid.screw((sign*407,y,-194),0,-sign,3)
        for y in range(-220,515,83):
            lid.flush_screw((sign*412,y,-208),0,-sign,3)
    return lid.emit(('front_canopy_clamshell','axis_lever',38.,'canopy_latch_heavy','0.0,1.0'))


COMPASS_LIGHT = (312,568,-53)


def wet_card(s,bow,x,z):
    """An open-front compass bowl and a rigid magnetic card. TO fig 1-58."""
    import json
    from .instruments import signal
    # Hollow mounting flange and rolled front bezel, open to the float.
    def aperture(y,w,h):
        def edge(v):
            return (1 if v>=0 else -1)*sqrt(abs(v))
        return [(x+w*edge(cos(i*tau/48)),y,z+h*edge(sin(i*tau/48))) for i in range(48)]
    # The flange has 7 mm quarter rounds and four straight edges. It
    # does not need the 48 stations used on the 60 mm optical bezel.
    # Hold profile error below 0.087 mm and keep the full card bore.
    corner = 5 if s.tandem else 11
    assert 7*(1-cos(pi/(4*corner)))<.087
    def flange(y):
        return [(x+u,y,z+v) for u,v in rounded_outline(32.,33.15,7,corner)]
    # Concentric fastener land. The float just clears the corners of this
    # bore throughout a complete turn, including the rear return.
    def bore(y):
        return [(x+u,y,z+v) for u,v in rounded_outline(26.6,11,3,corner)]
    # The liquid bowl itself seats on the y=570.2 land.
    bow.loft([bore(559),flange(559),flange(570.2),bore(570.2),bore(559)],BLACK,cap=False)
    bezel = bow.turn((x,0,z),1,[(559,30.1),(553,30.1),(551.75,29.76),
                    (550.84,28.85),(550.5,27.6)],GRIP,48,caps=(False,False))
    opening = bow.ring(aperture(550.5,25,15.7))
    bow.bridge(bezel[-1],opening,GRIP)
    bow.loft([aperture(559,25,11),aperture(550.5,25,15.7),aperture(547.5,25,15.7),
              aperture(547.5,22.5,13.4),aperture(550,22.5,13.4)],BLACK,cap=False)
    # Seat the glass in the rolled rebate. Bond the lubber to its far
    # side and leave its back open to the glass at the contact line.
    bow.face(bow.ring(aperture(547.83,22.5,13.4)),'glass')
    edges = bow.loft([[(x+u,t,z+v) for u,v in ((-.35,-13.3),(.35,-13.3),
                                               (.35,13.3),(-.35,13.3))]
                      for t in (547.83,547.94)],ALLOY,cap=False)
    bow.face(edges[1],ALLOY)
    # The card rotates about the vertical bearing. VIEWED against the fixed
    # lubber, a clockwise heading change moves the numbers to the right.
    y = 575.5
    rotor = Batch(s,'Dial_MagneticCompass',(x,y,z))
    rotor.group = 'compass float'
    measurement = signal('magnetic_deg',0,360,244)
    edges = [[], []]
    # Heading sectors descend as the physical circumference advances. Keep
    # both end profiles in geometric winding order across the eleven joins.
    for i in reversed(range(12)):
        rows = []
        for j in range(5):
            a = radians(measurement[1][2]-30*i+7.5*j-15)
            rows.append(rotor.ring((x+24.35*sin(a),y-24.35*cos(a),z+v) for v in (-5.05,5.05)))
            if j<4:
                for edge,index in zip(edges,rows[-1]):
                    edge.append(index)
        for j,(a,b) in enumerate(zip(rows,rows[1:])):
            u = i%4*128+4+j*30
            v = 304-i//4*(304/3)-4
            uv = [((s0-1)/510,(t-1)/302) for s0,t in
                  ((u,v-93),(u+30,v-93),(u+30,v),(u,v))]
            rotor.face([a[0],b[0],b[1],a[1]],'card',uv)
    # A dark float top, underside and axle remain behind the window.
    rotor.face(edges[0][::-1],SHADOW)
    rotor.face(edges[1],SHADOW)
    # Saddle the dark journal on both bottom facets of the inner
    # sleeve. A reflective axle reads as a second lubber line.
    def foot(i):
        u,v = cos(tau*i/12),sin(tau*i/12)
        return x+u,y+v,z-liner_radius(y+v)+abs(u)*tan(3*pi/16)
    bow.loft([[foot(i) for i in range(12)],
              [(x+cos(tau*i/12),y+sin(tau*i/12),z-4.8) for i in range(12)]],
             SHADOW,cap=False)
    made = rotor.emit()
    key,limits = measurement
    made['ocs_instrument'] = json.dumps(dict(group='compass',axis='y',
        inputs={key:limits},angle=[[key,[[0,0],[360,360]]]]),separators=(',',':'))


# T.O. 1F-5E-1, Figs 1-7 and 1-58. The F has the little LIGHT
# tab high on the outer shoulder. Bracket dimensions are estimates.
F2_CARD = (124.,65.)
F2_CARD_LIGHT = (168.35,552.8,74.2)


def liner_radius(station):
    # Far shoulder ends on a vertex of each corresponding taper facet.
    rear=28.5-(28.5-26)*2/8
    return 28.34+(rear-28.34)*(station-570.2)/(632.-570.2)


def bowl_lining(bow,x,z):
    # The front edge lands against the real mounting flange at 570.2.
    # Concentrate planes at the shoulders of its 53.2 x 22 rounded bore.
    # At the rear seat on eight of the 32 exterior vertices. For either
    # facet, the distance to its plane exceeds the bore support at the
    # front. The full swept card rectangle stays inside *both* ends.
    for a,b in ((0,pi/8),(pi/8,pi/2)):
        c,s=cos(.5*(a+b)),sin(.5*(a+b))
        edge=cos(.5*(b-a))
        assert liner_radius(570.2)*edge>23.6*c+8*s+3+.07
        assert liner_radius(632.)*edge>24.35*c+5.05*s+1.
    def ring(station):
        r=liner_radius(station)
        return [(x+r*cos(i*pi/8),station,z+r*sin(i*pi/8)) for i in (0,1,4,7,8,9,12,15)]
    bow.loft([ring(570.2),ring(632.)],SHADOW,cap=False)


def compass_hanger(bow):
    """Form a single inverted U from the two upper instrument fixings
    to the actual chords on the underside of the windshield extrusion.
    Keep the two corners of the crescent clear of the rolled bezel.
    """
    x,z = F2_CARD
    def pin(i):
        a = pi*i/40
        return 392*cos(a),SILL+349*sin(a)
    def chord(u):
        for j in range(13,18):
            l,v = pin(j+1)
            r,w = pin(j)
            if l<=u<=r:
                return v+(w-v)*(u-l)/(r-l)
        raise ValueError(u)
    cuts = {x+sign*k for k in (0,8,15,21,25.7,28.1,31.6,33.2) for sign in (-1,1)}
    cuts.update(pin(i)[0] for i in (15,16,17))
    profiles = []
    for u in sorted(cuts):
        height = chord(u)
        foot = z+max(12.8,sqrt(max(0,31.05**2-(u-x)**2)))
        if abs(u-x)>32:
            foot += 1.63
        profiles.append([(u,y,h) for y,h in (
            (555.67,foot),(555,foot+.67),(555,height-5.2),
            (559.65,height-.55),(566.1,height),(580.3,height),
            (580.3,height-2.12),(566.1,height-2.12),(560.7,height-2.67),
            (558,height-5.4),(558,foot+.6),(557.4,foot))])
    bow.loft(profiles,GRAY,buried=(5,))
    for u in (x-25.2,x+25.2):
        # The small isolating washers stand the plate off the face.
        bow.turn((u,0,z+26),1,[(558,4.42),(559,4.42)],SHADOW,10,caps=(False,False))
        bow.flush_screw((u,555,z+26),1,-1,3.74)
    # A short folded tab behind the independently operated light switch.
    # The lightplate closes the pilot-facing side.
    groups = bow.loft([[(u,y,h) for y,h in ((555,lo),(555,hi),(558,hi),(558,lo))]
              for u,lo,hi in ((157.2,79.8,91.25),(159.3,58.95,91.25),
                              (173.9,58.95,91.25),(176.75,61.8,88.4))],
             GRAY,cap=False,buried=(1,))
    bow.face(groups[-1],GRAY)


def build_compass(s, bow):
    bow.group = 'compass flange'
    if s.tandem:
        x,z = F2_CARD
        compass_light = F2_CARD_LIGHT
        compass_hanger(bow)
    else:
        compass_light = COMPASS_LIGHT
        x,z = 253,-42
        flange = []
        for i,h in zip(range(9,4,-1),(-3,-16,-36,-58,-83)):
            a = pi*i/40
            u,v = 392*cos(a),SILL+349*sin(a)
            flange.append([(p,y,q) for p,y,q in (
                (x+32.5,571,h),(x+33.5,570,h),(u-1,570,v),(u,571,v),
                (u,580,v),(u-3,580,v),(u-3,575,v),(u-4,574,v),
                (x+33.5,574,h),(x+32.5,573,h))])
        bow.loft(flange,GRAY,buried=(4,))
        for u,h in ((302,-12),(338,-76)):
            bow.screw((u,570,h),r=3.6)
    bow.group = 'compass placard'
    u,y,h = compass_light
    if s.tandem:
        front = bow.loft([[(u+dx,t,h+dh) for dx,dh in rounded_outline(11.1,17.3,1.8,3)]
                          for t in (y,y+2.2)],GRAY,cap=False)
        bow.face(front[0][::-1],'light')
        bow.face(front[1],GRAY)
    else:
        bow.block((u,y+1.1,h),(27,2.2,52),GRAY,1.8,1,'light')

    bow.group = 'compass housing'
    if s.tandem:
        bow.turn((x,0,z),1,[(570.2,28.5),(584,28.5),(610,28.5),
                            (630,28.5),(638,26),(642,21)],
                 SHADOW,32,caps=(False,True),bands={1:ALLOY})
        bowl_lining(bow,x,z)
        wet_card(s,bow,x,z)
        for u in (-25.2,25.2):
            bow.flush_screw((x+u,559,z-26),1,-1,3.74)
    else:
        bow.turn((x,0,z),1,[(570,32),(584,32),(610,32),(630,32),(638,29),(642,24)],
                 SHADOW,32,caps=(False,True),bands={1:ALLOY})
        bow.block((x,564.6,z),(71,11.2,75),BLACK,8,corner_segs=7)
        for du in (-28,28):
            for dh in (-30,30):
                bow.turn((x+du,559,z+dh),1,[(0,4.2),(-2,4.2)],SHADOW,caps=(False,True))
                bow.screw((x+du,557,z+dh),r=3)
    if not s.tandem:
        bow.turn((x,0,z),1,[(559,34),(553,34),(551.75,33.66),(550.84,32.75),
                            (550.5,31.5)],GRIP,48,caps=(False,True))
        bow.block((x,549.15,z),(53,3.3,36),BLACK,6,1,'card')
        bow.face(bow.ring([(x+u,547.35,z+v) for u,v in rounded_outline(26,17,5.5,5)]),'glass')
    for sign in (-1,1):
        if s.tandem:
            lip = z+sign*19.8
            edges = bow.loft([[(x+du,t,lip+dh) for du,dh in
                                rounded_outline(17.4,2.4,2,4)]
                              for t in (542.5,550.5)],BLACK,cap=False)
            bow.face(edges[0][::-1],BLACK)
            for dx in (-14.9,14.9):
                bow.flush_screw((x+dx,542.5,lip),1,-1,2.2)
        else:
            bow.block((x,546.65,z+sign*21),(48,8.3,5),BLACK,2)
            for dx in (-19,19):
                bow.screw((x+dx,542.5,z+sign*21),r=2.2)
    # Reuse the exact MS24523 assembly. Bake its face-down orientation into
    # each rigid body so +X remains the local glTF hinge after batching.
    base,bat = build_ms24523_toggle('CompassLight',s.id('compass_light_sw'),
                                    seat_id=s.seat,location_m=tuple(v*MM for v in compass_light),
                                    rot_deg=(90,0,0))
    bpy.context.view_layer.update()
    moving = Batch(s,'CompassLight_'+s.suffix,bat.matrix_world.translation/MM)
    for src,dest in ((base,bow),(bat,moving)):
        rows = dest.ring(src.matrix_world @ v.co / MM for v in src.data.vertices)
        dest.group = 'switch bearing'
        for f in src.data.polygons:
            dest.face([rows[i] for i in f.vertices],STEEL)
    span = bat['ocs_range_deg']
    for src in (bat,base):
        bpy.data.objects.remove(src,do_unlink=True)
    bow.group = 'fixed'
    return moving.emit(('compass_light_sw','toggle_2pos',-span,'bat_toggle_snap','0.0,1.0'))


def build_canopy_lever(s, mount):
    if s.tandem:
        from .f2_trim import lever
        return lever(s,mount)
    y,z = (496,-398) if s.seat else (433,-444)
    mount.group = 'lever bearing'
    # One stepped pedestal, with a bright journal terminating at the hub.
    if s.tandem:
        mount.turn((0,y,z),0,[(435,20),(427,20),(423,15),(418,14),(418,10),(414,10)],
                   SHADOW,24,caps=(False,False),bands={4:STEEL})
    else:
        mount.turn((0,y,z),0,[(435,20),(428,20),(426.6,19.5),(425.5,18.2),
                          (424,15.6),(423,15),(419,15),(418,14),(418,10),
                          (414,10)],SHADOW,32,caps=(False,False),bands={8:STEEL})
    mount.group = 'fixed'
    handle = Batch(s,'CanopyHandle_'+s.suffix,(406,y,z))
    if s.seat:
        gy,gz = 359,-308
        ny,nz = .55,.835
        blade = [(-22,17,6,10),(-82,61,5,9),(-117,82,5,8),
                 (-132,88,6,9),(-141,92,6,9)]
    else:
        # The closed and open directions straddle the vertical by 22.5 deg.
        ny,nz = cos(radians(22.5)),-sin(radians(22.5))
        gy,gz = y-80*nz,z+80*ny
        blade = [(-l*nz,l*ny,w,h) for l,w,h in
                 ((24,6,9),(62,5,8),(76,6,9),(81,6,9))]

    # Machine a quadrant out of the centre band. Its 45 degree shoulders
    # coincide with the first stalk ring, with the hub still concentric.
    facets = 24 if s.tandem else 32
    q = facets//8
    def journal(u,r):
        for i in range(facets):
            along,across = r*cos(tau*i/facets),r*sin(tau*i/facets)
            yield (u,y-nz*along+ny*across,z+ny*along+nz*across)
    handle.group = 'hub'
    a = handle.loft([journal(u,r) for u,r in
                    ((398,12),(398.3,13),(399,13.75),(400,14))],ALLOY,cap=False)
    handle.face(a[0],ALLOY)
    left = a[-1]
    mid,right = [handle.ring(journal(u,14)) for u in (406,412)]
    for lo,hi in ((left,mid),(mid,right)):
        handle.bridge(lo[q:facets-q+1],hi[q:facets-q+1],ALLOY,False)
    old = right
    for u,r in ((413,13.75),(413.7,13),(414,12)):
        new = handle.ring(journal(u,r))
        handle.bridge(old,new,ALLOY)
        old = new
    handle.face(old,ALLOY)
    handle.turn((0,y,z),0,[(398,7),(396,7),(395,6)],SHADOW,
                16 if s.tandem else 28,caps=(False,True))
    handle.screw((395,y,z),0,-1,5)
    handle.group = 'shoulder'
    root = right[:q+1]+[mid[q]]+[left[i] for i in range(q,-q-1,-1)]+[mid[-q]]+right[-q:]
    steps = len(root)
    def shoulder(t,w,h):
        return (-nz*t,ny*t,w,h)
    for dy,dz,w,h in [shoulder(15.5,6.3,10.5),shoulder(18,6.1,10),
                      shoulder(19,6,9.3),*blade]:
        row = handle.ring([(406+w*cos(tau*i/steps),y+dy+h*ny*sin(tau*i/steps),
                            z+dz+h*nz*sin(tau*i/steps)) for i in range(steps)])
        handle.bridge(root,row,ALLOY)
        root = row
    handle.group = 'fixed'
    # The inner flange traps the blade end under the grip. No shaft exits
    # the opposite side of the cap.
    handle.turn((0,gy,gz),0,[(402,11),(397,12),(394,12)],SHADOW,16)
    rings = []
    for x,dy,dz,a,b in [(400,0,0,9,9),(397,0,0,16,14),(385,-1,1,18,16),
                         (362,1,1,17,15),(342,6,0,16,14),(332,11,-2,17,15),
                         (326,13,-4,13,11),(324,13,-4,6,5)]:
        if not s.seat:
            dy *= .32
        rings.append([Vector((x,gy+dy+a*cos(i*tau/10),gz+dz+b*sin(i*tau/10)))*MM
                      for i in range(10)])
    obj = loft_station_profiles('PalmBlank',rings,subd_levels=0 if s.tandem else 1)
    ids = handle.ring(v.co/MM for v in obj.data.vertices)
    for f in obj.data.polygons:
        handle.face([ids[i] for i in f.vertices],GRIP)
    bpy.data.objects.remove(obj,do_unlink=True)
    return handle.emit(('canopy_lever','toggle_2pos',45.,'canopy_latch_heavy','0.0,1.0'))


def pedal_keeper(body,center,sign,seat=None):
    """Domed spindle retainer flush at its full 12 mm seat. Keep the
    raised centre and press the actual head artwork into the cap. Each
    sector spans the entire height of the dish instead of stacking a
    separate fastener on a duplicate flat closing disk.
    """
    center=Vector(center)
    if seat is None:
        first=body.ring(center+Vector((0.,6*cos(tau*i/16),6*sin(tau*i/16))) for i in range(16))
    else:
        first=body.ring(body.points[i] for i in seat)
    top,=body.ring([center+Vector((sign*1.38,0,0))])
    uv=[]
    for i in first:
        d=body.points[i]-center
        assert abs(d.x)<.001 and abs(d.length-6.)<.001
        uv.append((.5+d.y/12.,.5+d.z/12.))
        body.vertex_normals[i]=Vector((sign,d.y*.083,d.z*.083)).normalized()
    body.vertex_normals[top]=Vector((sign,0.,0.))
    for i in range(len(first)):
        body.face([first[i-1],first[i],top],'screw',[uv[i-1],uv[i],(.5,.5)])


def bored_shoe(mount,u,sign,lug):
    """Two full-length female journals on the floor.

    Use a common perimeter for the casting, outside washer and the
    running surface. The bore reaches the underside of the visible
    bolt. The inner land opens to the lower trunnion on the pedal.
    """
    n=16
    def ring(t,r,bore=False):
        def angle(i):
            # Keep the step between the 210-degree cast crown and its
            # washer convex at both roots. The pin itself runs in an
            # evenly divided inner bearing.
            if bore:return tau*(i-2)/n
            return radians(-30+20*i if i<=12 else 210+30*(i-12))
        return [(u+sign*t,PEDAL+r*cos(angle(i)),-819+r*sin(angle(i))) for i in range(n)]
    # The lower opening is backed by the six-millimetre mounting foot.
    inner,_,outer=mount.loft([lug(-5,15.5),lug(3.5,15.5),lug(5,14)],
                             TRIM,cap=False,buried=(14,15))
    first,last=mount.loft([ring(-5,8.46,True),ring(5,8.46,True)],STEEL,cap=False)
    mount.flat_faces.update(range(len(mount.faces),len(mount.faces)+n))
    mount.bridge(inner,first,TRIM)
    mount.face(last,STEEL)
    mount.flat_faces.add(len(mount.faces)-1)
    # At the far end the bright rolled ring and the axle retainer
    # share a single shoulder. This leaves no double skin at the cap.
    for t,r,key in ((5,12,TRIM),(7.5,11,ALLOY),(7.5,6,STEEL)):
        circle=mount.ring(ring(t,r))
        if key!=ALLOY:
            mount.flat_faces.update(range(len(mount.faces),len(mount.faces)+n))
        mount.bridge(outer,circle,key)
        outer=circle
    pedal_keeper(mount,(u+sign*7.5,PEDAL,-819),sign,outer)


def pedal_yoke(crank,u,sign,arc):
    """Single cast web from the lower journal to the toe clevis.

    Spreading each cheek out by 1 mm at the top gives the full original
    bearing width. The rounded end is continuous with the web. There is
    no cylindrical plug passing through a separate rectangular upright.
    """
    bottom=[(-10.52,-767),(-12.,-805.)]+[(x-PEDAL,y) for x,y in arc]
    bottom.extend(((12.,-805.),(10.52,-767.)))
    top=[(10.39,-755.),(10.64,-748.)]
    top.extend((12*cos(tau*i/16),-741+12*sin(tau*i/16)) for i in range(-1,10))
    top.extend(((-10.64,-748.),(-10.39,-755.)))
    def slab(width,profile):
        return [crank.ring((u+x,PEDAL+y,z) for y,z in profile) for x in (-width,width)]
    foot=slab(6.,bottom)
    cap=slab(7.,top)
    for a,b in zip(foot,cap,strict=True):
        for poly in (a,[a[-1],b[0],b[-1],a[0]],b):
            crank.flat_faces.add(len(crank.faces))
            crank.face(poly,TRIM)
    crank.bridge(foot[0]+cap[0],foot[1]+cap[1],TRIM)
    x=u+sign*7
    pedal_keeper(crank,(x,PEDAL,-741),sign)


def pedal_roller(toe,hinge,axial):
    """Join each end annulus directly to the bore and rolled face.

    The pin fixed to the crank runs through the entire roller. Preserve
    the exposed diameter and axial end play of the earlier installation.
    """
    ends=toe.turn(hinge,0,[(-axial,11),(axial,11)],ALLOY,20,caps=(False,False))
    bore=toe.turn(hinge,0,[(-axial,7.49),(axial,7.49)],STEEL,20,caps=(False,False))
    for end,wall in zip(ends,bore):
        toe.flat_faces.update(range(len(toe.faces),len(toe.faces)+20))
        toe.bridge(end,wall,ALLOY)


def build_rudder_pedals(s, mount):
    for side,suffix in ((-1,'l'),(1,'r')):
        x = side*176
        foot = (x,PEDAL,-819)
        hinge = (x,PEDAL,-741)
        mount.group = 'pedal bearing'
        if not s.tandem:
            mount.turn(foot,0,[(-93,8),(93,8)],STEEL,24,caps=(False,False))
        for sign in (-1,1):
            # Concentric bearing cheeks with a 210 degree tangent crown.
            # The 16 mm foot bolts down on the floor outside the pan lips.
            u = x+sign*98
            bottom = -857.28 if s.tandem else -857
            mount.plate(0,u-8,u+8,[(PEDAL+v,z) for v,z in (
                (-32,bottom),(32,bottom),(32,-854),(29,-851),(-29,-851),(-32,-854))],TRIM)
            # The smaller fitted bearing has 13 crown points, three at
            # the flat foot and a matching 16-sided washer. Keep the
            # journal axis and all three steps in the machined section.
            n,steps = (16,10) if s.tandem else (20,12)
            def lug(t,r):
                pts = [(r*cos(pi*i/steps),r*sin(pi*i/steps)) for i in range(-1,steps+2)]
                base = (r+32*sin(pi/steps))/cos(pi/steps)
                feet = [-base,0,base] if s.tandem else [-base,-12,0,12,base]
                pts.extend((p,-32) for p in feet)
                return [(u+sign*t,PEDAL+v,-819+h) for v,h in pts]
            if s.tandem:
                bored_shoe(mount,u,sign,lug)
                continue
            inner,_,_,outer = mount.loft([lug(-5,14),lug(-3.5,15.5),lug(3.5,15.5),
                                          lug(5,14)],TRIM,cap=False,buried=range(steps+4,n))
            mount.face(inner,TRIM)
            mount.flat_faces.add(len(mount.faces)-1)
            # Turn the outer face down to its washer. Match its complete
            # perimeter to the boss, keeping the annular seat flat.
            for t,r,key in ((5,12,TRIM),(6.5,12,ALLOY),(7.5,11,ALLOY)):
                circle = mount.ring([(u+sign*t,PEDAL+r*cos(tau*(i-2)/n),
                                      -819+r*sin(tau*(i-2)/n)) for i in range(n)])
                if t==5:
                    mount.flat_faces.update(range(len(mount.faces),len(mount.faces)+n))
                mount.bridge(outer,circle,key)
                outer = circle
            mount.face(outer,STEEL)
            mount.flat_faces.add(len(mount.faces)-1)
            mount.screw((u+sign*7.5,PEDAL,-819),0,sign,6)
        mount.group = 'fixed'
        crank = Batch(s,'Rudder_'+s.suffix+'_'+suffix,foot)
        crank.group = 'crank'
        # The tube ends in two stepped shoulders. The last ring and lug
        # have the same radius and angular stations at the joint.
        def journal(t,r):
            return [(x+t,PEDAL+r*cos(i*pi/10),-819+r*sin(i*pi/10)) for i in range(20)]
        crank.loft([journal(-72,14),journal(72,14)],SHADOW,cap=False)
        for sign in (-1,1):
            u = x+sign*82
            crank.loft([journal(sign*t,r) for t,r in ((72,14),(74,16),(76,16))],
                       ALLOY,cap=False)
            # Carry the upright around the pivot as a single casting.
            # The lower arc spans 144 to 396 degrees, with no square cut.
            arc = [(PEDAL+16*cos(i*pi/10),-819+16*sin(i*pi/10)) for i in range(8,23)]
            if s.tandem:
                pedal_yoke(crank,u,sign,arc)
                crank.turn(foot,0,[(sign*87.15,8),(sign*102.7,8)],
                           STEEL,16,caps=(False,True))
            else:
                crank.plate(0,u-6,u+6,[(PEDAL-10,-741),(PEDAL-12,-805)]+arc+
                            [(PEDAL+12,-805),(PEDAL+10,-741)],TRIM)
                crank.turn((u,PEDAL,-741),0,[(-7,12),(7,12)],TRIM,n)
                crank.screw((u+sign*7,PEDAL,-741),0,sign,6)
        crank.group = 'toe bearing'
        if s.tandem:
            from .enclosure import crank_arm
            crank_arm(crank,side)
        crank.turn(hinge,0,[(-84,7),(84,7)],STEEL,16)
        crank.emit(('front_rudder_pedal_'+suffix,'axis_lever',-32.,'axis_mechanical','0.0,0.5,1.0'))
        toe = Batch(s,'Brake_'+s.suffix+'_'+suffix,hinge,crank)
        # The roller projects slightly through both cheeks, short of the
        # inner crank bearings. No coincident end faces at the rolled lip.
        axial = 74.45 if s.tandem else 74
        if s.tandem:
            pedal_roller(toe,hinge,axial)
        else:
            toe.turn(hinge,0,[(-axial,11),(axial,11)],ALLOY,20)
        # Curved web, radiused toe lip, splayed cheeks. Continuous UVs
        # carry the casting across the changing rake without face seams.
        rows = [(0,-9,70),(8,-13,70),(17,-10,69),(35,0,68),(64,12,67),
                (98,19,65),(125,20,63),(143,17,62),(148,20,62)]
        if s.tandem:
            from .enclosure import toe_casting
            toe_casting(toe,x,rows)
        else:
            web = []
            for h,dy,w in rows:
                web.append([(x+u,PEDAL+dy+d,-741+h) for u,d in ((-w,0),(w,0),(w,6),(-w,6))])
            toe.loft(web,ALLOY)
            for i,((h0,_,_),(h1,_,_)) in enumerate(zip(rows,rows[1:])):
                toe.props[-2-4*(len(rows)-1-i)+1] = ('fin',[(0,h0/148),(1,h0/148),
                                                             (1,h1/148),(0,h1/148)],'fixed')
            for sign in (-1,1):
                sections = []
                for h,dy,w in rows:
                    rim = min(25,9+sin(pi*h/148)*16)
                    sections.append([(x+sign*(w+u),PEDAL+dy+d,-741+h)
                                     for u,d in ((-1,6),(-1,-rim+2),(1,-rim),(4,-rim+3),(4,6))])
                toe.loft(sections,TRIM)
        toe.emit(('front_toe_brake_'+suffix,'axis_lever',-13.,'axis_mechanical','0.0,1.0'))


def build_tub_canopy_pedals(parent=None, *, seat_id=0, aft_m=-.37, forward_m=None,
                            mats=None, scratch=None, enclosure=None, tandem=False):
    if forward_m is None:
        forward_m = 1.09 if seat_id==0 else 1.04
    if enclosure is None:
        enclosure = seat_id==0
    if enclosure and not 1.07<=forward_m<(BOW+RUN+18)*MM:
        raise ValueError('Pedal bulkhead must clear 1.07 m and lie aft of the fairing tip')
    s = Station(parent,seat_id,aft_m,forward_m,mats or materials(scratch,tandem))
    s.tandem = tandem
    s.stations = screen_stations(s.forward) if enclosure else []
    if tandem:
        # Straight deck bays use their shared boundary chords. Preserve
        # all coaming and peripheral contact stations at the pressure bow.
        s.stations = [t for t in s.stations if t not in (.30,.42,.54,.71,.83,.92,.973,.997)]
    build_tub(s)
    build_glareshield(s)
    support = Batch(s,'SillFittings_'+s.suffix)
    build_canopy_lever(s,support)
    build_rudder_pedals(s,support)
    if enclosure:
        bow = build_windscreen(s)
        build_compass(s,bow)
        if tandem:
            from .f2_trim import vacant_mount
            vacant_mount(bow,574,SILL,392,349)
        bow.emit()
        if not tandem:
            build_canopy(s,support)
    support.emit()
    bpy.context.view_layer.update()
    return s

