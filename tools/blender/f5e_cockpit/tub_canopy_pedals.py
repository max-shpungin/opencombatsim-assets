"""F-5E front shell and running gear. All shop dimensions below are mm at the local eye.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Use build_tub_canopy_pedals(parent, seat_id=0). For tandem layouts build a second
station with seat_id=1 and reuse the first station's materials. The two bulkhead
limits are local Y in metres. The rear station omits the single-seat windscreen
and canopy by default so the tandem installation can supply its own glazing.
"""
from math import cos, sin, pi, radians, tau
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


def tile_uv(key, u, v):
    x, y, w, h = RECT[key]
    return ((x+9+(w-18)*u)/2048, 1-(y+h-9-(h-18)*v)/2048)


# The heel pan is unfolded in two 339 mm runs. The 18 texels shared by
# both copies of the middle join keep bilinear and mip sampling continuous.
PAN_WIDTH, PAN_LENGTH = 166, 678
HALF_PAN = PAN_LENGTH/2
PAN_PPM = (RECT['floor'][3]-18)/HALF_PAN


def heel_finish(gull):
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

    # Tapered heel drags expose small islands of primer. Keep the outer
    # flanges clean and bias the long scuffs along the pedal travel.
    rng = np.random.default_rng(819)
    lane = np.clip((59-abs(x))/16,0,1)*np.clip((311-abs(y))/28,0,1)
    polish = lane*np.exp(-((x/42)**2+((y-89)/194)**2))
    finish(polish*.55,(114,117,117),.39,.23,-.024)
    for i in range(55):
        a,b = rng.uniform(-50,50),rng.uniform(-279,282)
        u = x-a+rng.uniform(-.12,.12)*(y-b)
        width,length = rng.uniform(.45,2.4),rng.uniform(5,42)
        d = (u/width)**2+((y-b)/length)**2
        mask = lane*np.clip(1-d,0,1)
        finish(mask*.63,(67,70,72) if i%3 else (148,146,134),.5,.23,-.055)
    for i in range(16):
        a,b = rng.uniform(-41,41),rng.uniform(-246,248)
        d = ((x-a)/rng.uniform(1.3,4.8))**2+((y-b)/rng.uniform(3,9))**2
        chipped = d+.16*np.sin(x*3+y)+.15*np.sin(y*2-x)
        finish(lane*np.clip((1-chipped)*3,0,1),(83,81,72),.57,.08,-.10)
        finish(lane*np.clip((.48-chipped)*4,0,1),(137,133,111),.47,.33,-.04)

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
    maps = (np.rint(colour).astype('B'),pack_orm_rgb8(ao,rough,metal),
            heightfield_to_opengl_normal_rgb8(depth,PAN_PPM))
    return [np.concatenate((a[-high:],a[:high]),axis=1) for a in maps]


def paint_atlas():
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
            for dest,src in zip((rgb,orm,normal),heel_finish(gull)):
                dest[top:top+h,left:left+w] = src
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

        if key == 'fin':
            # Swept cast emblem and raised foundry mark on the toe web.
            t = np.clip((z+174)/442,0,1)
            l = 45-216*t+65*np.sin(t*pi)
            edge = 166-337*t+51*np.sin(t*pi)
            motif = (z>-174)&(z<268)&(x>l)&(x<edge)
            plinth = (abs(x)<258)&(z>-207)&(z<-174-15*(x/258)**4)
            ink(motif|plinth,(53,59,64),.42,.42,.29)
            label('NORTHROP',0,-273,63,(38,43,47),.38,.4,.3)
            ink(z>291,(44,48,51),.1,.76)
            ink((z>298)&((x.astype(int)+720)%15<5),(65,67,68),.25)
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
        elif key == 'placard':
            ink(z<-18,(23,27,30))
            ink((abs(x)<4)&(z<-18),(193,193,179))
            for u,word in [(-187,'CLOSED'),(187,'OPEN')]:
                for j,s in enumerate(('CANOPY',word,'AND LOCKED')):
                    label(s,u,-48-j*47,33)
            for j,s in enumerate(('CAUTION','MOVE CANOPY HANDLE','TO LOCKED POSITION','BEFORE FLIGHT')):
                label(s,0,147-43*j,32,(97,43,33))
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
        elif key == 'screw':
            radius = np.hypot(x,z)
            depth += np.round(np.maximum(0,1-(radius/109)**2)*16)*.045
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
        relief = heightfield_to_opengl_normal_rgb8(depth, 2.0)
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


def materials(scratch):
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

    atlas = finish('F5E | Gull gray - castings and trim', (1,1,1,1),1,1)
    tree = atlas.node_tree
    p, connect = tree.nodes['Principled BSDF'].inputs, tree.links.new
    with TemporaryDirectory(dir=scratch) as tmp:
        maps = []
        for name,data in zip(('Paint','ORM','Normal'),paint_atlas()):
            file = write_atlas_png(Path(tmp)/('E3_shell_'+name+'.png'), data)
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
    return [atlas, finish('Blown acrylic',(.24,.45,.54,.135),.1,.04),
            finish('Silvered mirror',(.75,.85,.91,1),.085,.96)]


class Batch:
    """One rigid body. Group faces by function for the motion tests, not by draw call."""
    def __init__(self, station, name, pivot=(0,0,0), parent=None):
        self.flat_faces = set()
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

    def loft(self, profiles, key, cap=True, closed=True):
        rings = [self.ring(r) for r in profiles]
        # One continuous UV strip per loft, including the seam duplicate
        # on closed profiles. Keep the two end maps independent.
        n = len(rings[0]) if closed else len(rings[0])-1
        for j,(a,b) in enumerate(zip(rings,rings[1:])):
            self.bridge(a,b,key,closed)
            for i in range(n):
                u,v = i/n,j/(len(rings)-1)
                p,q = (i+1)/n,(j+1)/(len(rings)-1)
                self.props[i-n] = (key,[(u,v),(p,v),(p,q),(u,q)],self.group)
        if cap:
            self.face(rings[0][::-1], key)
            self.face(rings[-1], key)
        return rings

    def block(self, center, size, key, radius=0, axis=1, front=None):
        """Extruded rounded blank. Front maps the low end of the extrusion."""
        u,v = ((1,2),(0,2),(0,1))[axis]
        a,b = size[u]/2,size[v]/2
        r = min(radius,a,b)
        corners = [(1,1),(-1,1),(-1,-1),(1,-1)]
        outline = [(sx*(a-r)+r*cos(i*pi/2+j*pi/4),sy*(b-r)+r*sin(i*pi/2+j*pi/4))
                   for i,(sx,sy) in enumerate(corners) for j in range(3 if r else 1)]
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

    def turn(self, center, axis, profile, key, n=12, head=None):
        def section(t,r):
            for i in range(n):
                p = [r*cos(tau*i/n),r*sin(tau*i/n)]
                p.insert(axis,t)
                yield Vector(center)+Vector(p)
        self.loft([section(t,r) for t,r in profile],key)
        if head:
            self.props[-1] = (head,None,self.group)

    def screw(self, center, axis=1, sign=-1, r=4):
        self.turn(center,axis,[(0,r),(sign*r*.23,r*.86)], STEEL,10,'screw')

    def emit(self, binding=None):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([(v-self.pivot)*MM for v in self.points],[],self.faces)
        used = sorted({{'glass':1,'mirror':2}.get(k,0) for k,_,_ in self.props})
        for i in used:
            mesh.materials.append(self.s.mats[i])
        layer = mesh.uv_layers.new()
        for face,(key,uv,_) in zip(mesh.polygons,self.props):
            idx = {'glass':1,'mirror':2}.get(key,0)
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
            for i,(u,v) in zip(face.loop_indices,uv):
                layer.data[i].uv = tile_uv(0 if idx else key,u,v)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        # Split the planar access-cover skins from their rolled perimeters
        # before triangulation, independent of the bevel angle at a fillet.
        for face in bm.faces:
            face.smooth = face.index not in self.flat_faces
        for edge in bm.edges:
            edge.smooth = (edge.calc_face_angle(pi)<radians(42) and
                           all(f.smooth for f in edge.link_faces))
        bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4])
        bm.to_mesh(mesh)
        bm.free()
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


def cover(shell, sign, seat, y, z, width, height, radius, *, sidewall=False):
    """Form a radiused sheet with a shallow bevel seated against the liner."""
    steps = 6 if sidewall else 4
    def outline(inset):
        for i,(sy,sz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            for j in range(steps+1):
                a = i*pi/2+j*pi/(2*steps)
                yield (sign*(seat-inset),y+sy*(width/2-radius)+(radius-inset)*cos(a),
                       z+sz*(height/2-radius)+(radius-inset)*sin(a))
    _,face = shell.loft([outline(0),outline(1.6)],GRAY,cap=False)
    if sidewall:
        shell.flat_faces.add(len(shell.faces))
    shell.face(face,'sheet')


def flush_head(shell, sign, x, y, z, radius):
    # The atlas supplies the recessed cross and crown. An almost coplanar
    # disc avoids hidden stems and back caps against the continuous liner.
    shell.face(shell.ring([(sign*(x-.08),y+radius*cos(i*pi/5),z+radius*sin(i*pi/5))
                           for i in range(10)]),'screw')


def heel_pan(shell,x):
    # Split the two UV islands along one shared edge at Y 508. The rim
    # stays continuous and both halves have the same texel density.
    outline = []
    for i,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        if i%2==0:
            outline.append((sx*PAN_WIDTH/2,0))
        for j in range(3):
            a = i*pi/2+j*pi/4
            outline.append((sx*(PAN_WIDTH/2-19)+19*cos(a),
                            sy*(HALF_PAN-19)+19*sin(a)))
    shell.group = 'heel pan'
    _,top = shell.loft([[(x+u,508+v,z) for u,v in outline] for z in (-851,-849)],
                       TRIM,cap=False)
    wide,high = RECT['floor'][2:]
    for island,indices in ((0,[*range(7,14),0]),(1,range(8))):
        uv = []
        for i in indices:
            u,v = outline[i]
            px = (island+.5)*wide/2+u*PAN_PPM
            uv.append(((px-9)/(wide-18),v/HALF_PAN+1-island))
        shell.face([top[i] for i in indices],'floor',uv)
    shell.group = 'fixed'


def build_tub(s):
    shell = Batch(s,'CockpitTub_'+s.suffix)
    aft,fore = s.aft,s.forward
    end = BOW if s.stations else fore
    mid = (aft+end)/2
    scale = 1
    if s.stations:
        wall = [footprint(t,18) for t in s.stations if footprint(t,18)[1]<=fore+.001]
        scale = wall[-1][0]/459
        forebody(shell,s)
    # Pressed U-section, chamfered lower longerons and recessed transverse ribs.
    shape = [(0,-857),(316,-857),(380,-824),(440,-695),(440,-236),
             (459,-236),(459,-700),(393,-838),(321,-876),(0,-876)]
    for sign,x in ((-1,CONSOLE_LEFT_X_M/MM),(1,CONSOLE_RIGHT_X_M/MM)):
        shell.plate(1,aft,end,[(sign*u,z) for u,z in shape],GRAY)
        if s.stations:
            shell.group = 'forward shell'
            # Carry the full lower U-section through the heel pans. Leave
            # the liner at full width beside the P-09 console rear corners.
            profile = shape[:4]+[(440,-236),(419,-236),(419,-224),(459,-224)]+shape[6:]
            shell.loft([[(sign*(min(440,w-14) if u==440 else u*w/459),y,z)
                         for u,z in profile] for w,y in wall],GRAY)
            shell.group = 'fixed'
        # Outer inspection skins with a rolled edge and flush fastener rows.
        for lo,hi in ((aft+12,338),(345,end-11)):
            shell.block((sign*460,(lo+hi)/2,-461),(2,hi-lo,439),GRAY,16,0)
            shell.props[-1 if sign==1 else -2] = ('sheet',None,'fixed')
        shell.block((sign*453,mid,-711),(5,end-aft-31,24),TRIM,4,0)
        # FS 36231 continuous liner. Keep the service cards, latch and
        # lever bearing clear of the two flush, riveted access covers.
        shell.plate(0,sign*435,sign*440,[(aft+12,-236),(721,-236),
                                        (721,-511),(aft+12,-511)],GRAY)
        for y in (201,603):
            cover(shell,sign,435,y,-433,152,126,15,sidewall=True)
            for dy in (-62,62):
                for dz in (-49,49):
                    flush_head(shell,sign,433.4,y+dy,-433+dz,3.1)
        shell.block((sign*434,(aft+727)/2,-272),(2,694-aft,3),SHADOW)
        for y in (-191,49,290,674):
            shell.block((sign*429,y,-251),(9,51,17),SHADOW,4,0)
            shell.block((sign*428,y,-251),(9,40,12),GRAY,3,0)
            flush_head(shell,sign,423.5,y,-251,3)
        shell.block((sign*430,mid,-253),(10,end-aft-5,34),TRIM,5,0)
        # Cope both rail ends around the outer hinge cheek. The inboard
        # corner is mitered clear of the rotating 26 mm knuckle.
        shell.group = 'rail end'
        for direction,stop in ((-1,aft),(1,end)):
            plan = [(419,stop),(459,stop),(459,HINGE+direction*30),
                    (449,HINGE+direction*20),(449,HINGE+direction*16),
                    (425,HINGE+direction*16),(419,HINGE+direction*22)]
            shell.plate(2,-236,-224,[(sign*u,y) for u,y in plan],TRIM)
        shell.group = 'fixed'
        for y in range(round(aft)+28,round(end)-12,77):
            flush_head(shell,sign,425,y,-249,3.35)
        for y in (aft+64,-145,61,288,514,691):
            flush_head(shell,sign,435,y,-285,4)
        shell.group = 'sill pad'
        for y in (-65,248,626):
            shell.block((sign*431,y,-282),(8,102,28),GRAY,9,0)
        shell.group = 'fixed'
        # Under-console stiffeners support the nominal 146.05 mm rail bays.
        rail,_,_ = ms25212_panel_dimensions_mm(12)
        top = CONSOLE_TOP_Z_M/MM - 76
        # The lower pads bear against P-09 at its -591 mm seating plane.
        shell.group = 'console seat'
        shell.block((x,193,top-73),(rail-28,806,146),GRAY,9,1)
        shell.group = 'fixed'
        inner = abs(x)-rail/2
        web = inner+5.5
        shell.block((sign*(web+4.25),193,-727),(8.5,809,260),SHADOW,14,0)
        shell.block((x-sign*69,193,-848),(22,817,18),GRAY,3,2)
        bays = (-78,181,436)
        for y in bays:
            cover(shell,sign,web,y,-714,175,170,17)
        # Rib centrelines bisect the gaps, with one end post at each end.
        # Turn the leading corners in just behind the inner rail edge.
        posts = [-187]+[(a+b)/2 for a,b in zip(bays,bays[1:])]+[560]
        for y in posts:
            assert min(abs(y-c) for c in bays)>175/2+9
            profile = [(5.5,-9),(2.5,-9),(1.2,-8.4),(.6,-7),
                       (.6,7),(1.2,8.4),(2.5,9),(5.5,9)]
            shell.loft([[(sign*(inner+dx),y+dy,z) for dx,dy in profile]
                        for z in (-839,-597)],GRAY)
        # Heel pans have raised side lips and longitudinal wear channels.
        x = sign*176
        shell.block((x,508,-854),(177,698,6),GRAY,23,2)
        heel_pan(shell,x)
        for dx in (-87,87):
            shell.block((x+dx,618,-848),(4,481,17),ALLOY,2,0)
        for dx in (-57,-38,38,57):
            # The strip bottoms are seated on the pan. Only the rounded
            # top and its short side wall face the footwell.
            path = [(x+dx+2.5*cos(i*pi/4),705+end+2.5*sin(i*pi/4))
                    for end,first in ((135,0),(-135,4)) for i in range(first,first+5)]
            _,strip = shell.loft([[(u,v,z) for u,v in path] for z in (-849,-847)],
                                 SHADOW,cap=False)
            shell.face(strip,SHADOW)
        # The aft post terminates below the cross rail and steps around
        # the longitudinal sill trim, outside the hinge pedestal.
        shell.plate(1,aft+14,aft+46,[(sign*u,z) for u,z in (
            (390,-733),(390,-245),(397,-238),(417,-238),
            (424,-245),(424,-271),(434,-281),(434,-733))],TRIM)
        shell.block((sign*415*scale,fore-29,-479),(50*scale,35,508),TRIM,9,1)
    shell.plate(2,-238,-224,[(-395,aft+14),(395,aft+14),(395,HINGE-13),
                             (389,HINGE-7),(389,HINGE+15),(382,HINGE+22),
                             (-382,HINGE+22),(-389,HINGE+15),(-389,HINGE-7),
                             (-395,HINGE-13)],GRAY)
    # Bulkheads finish inside their assigned station envelope.
    section = [(-440,-225),(-440,-695),(-380,-824),(-316,-857),(316,-857),
               (380,-824),(440,-695),(440,-225)]
    for y,direction in ((aft,1),(fore,-1)):
        k = scale if direction<0 else 1
        shell.plate(1,y,y+direction*14,[(x*k,z) for x,z in section],GRAY)
        for x in (-276,-82,82,276):
            shell.block((x*k,y+direction*18,-540),(21,9,615),TRIM,6)
        for z in (-263,-518,-806):
            shell.block((0,y+direction*24,z),(750*k,12,21),SHADOW,6)
        for x in (-174,174):
            shell.block((x*k,y+direction*16,-391),(142*k,4,176),SHADOW,18,1,
                        'sheet' if direction<0 else None)
    shell.block((0,(aft+fore)/2,-855),(166,fore-aft-35,4),GRAY)
    shell.block((432,433,-313),(6,161,78),GRAY,3,0,'placard')
    shell.block((432,354,-445),(6,52,51),SHADOW,3,0,'latch')
    # Centre the single correction card in the clear span of the port pads.
    shell.group = 'correction card'
    shell.block((-433,91.5,-325),(4,121,68),TRIM,4,0)
    shell.props[-1] = ('service',None,shell.group)
    return shell.emit()


def build_glareshield(s):
    if not s.stations:
        return rear_glareshield(s)
    cowl = Batch(s,'Glareshield_'+s.suffix)
    # One welded skin. Fit the cutout around the 234 mm ASG-31 cassette
    # and ease the centre down under its projecting 32 mm camera barrel.
    half = [(121,LIP+21),(128,-83),(140,-82),(167,-85),(211,-90),(252,-96),
            (280,-101),(300,-106),(318,-110),(336,-115),(352,-131),
            (369,-151),(386,-171),(398,-191),(406,-209)]
    start = s.stations.index(SIGHT_BACK)
    span,_ = footprint(s.stations[start],-12)
    half.append((span,SILL))
    meridian = [(0,-100),(25,-99),(47,-95),(75,-89),(97,-85)]+half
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
    deck = cowl.loft(rows,BLACK,cap=False,closed=False)
    tip, = cowl.ring([(0,BOW+RUN-12,SILL)])
    for a,b in zip(deck[-1],deck[-1][1:]):
        cowl.face([a,b,tip],BLACK)

    # Run the two halves of the rolled lip directly into that first row.
    # The end of each transverse row lands on a matching rubber profile.
    n = len(half)
    cutout = deck[0][n-1:1-n]
    for side in (-1,1):
        def lip_y(x):
            return PLANE-86+44*(x/span)**2
        sections = []
        roll = [(0,-10),(0,-6),(2,-2),(6,0),(12,1)]
        for t,(dy,dz) in zip(s.stations[:start],roll,strict=True):
            w,y = footprint(t,-12)
            sections.append([(side*x,lip_y(x)+dy,z+dz) for x,z in half[:-1]]+
                            [(side*w,y,SILL)])
        lip = cowl.loft(sections,BLACK,cap=False,closed=False)
        edge = deck[0][:n][::-1] if side<0 else deck[0][-n:]
        cowl.bridge(lip[-1],edge,BLACK,False)
        sidewall = [row[0] for row in lip]
        cutout = sidewall+cutout if side<0 else cutout+sidewall[::-1]
        # Rolled piping follows the curve of the aft edge.
        cowl.loft([[(side*x,lip_y(x)+4+1.5*cos(a*pi/3),z-1.4+1.6*sin(a*pi/3))
                    for a in range(6)] for x,z in half[:-1]],GRIP)
        cowl.block((side*414,675,-230),(24,170,16),BLACK,4,0)
    # Fold down the sight recess without bridging over the optical bay.
    inner = cowl.ring([(cowl.points[i].x,cowl.points[i].y,-102) for i in cutout])
    cowl.bridge(cutout,inner,BLACK,False)
    return cowl.emit()


def rear_glareshield(s):
    """Rolled lip, both returns and the continuous skin behind the ASG-31 cassette."""
    cowl = Batch(s,'Glareshield_'+s.suffix)
    # Stations measured laterally from the optical centreline, shy of the
    # asymmetric gear and chute bays on the left.
    for side in (-1,1):
        path = [(121,LIP+14),(126,-82),(140,-81),(167,-85),(211,-90),(252,-96),
                (280,-101),(300,-106),(318,-110),(336,-115),(352,-131),
                (369,-151),(386,-171),(398,-191),(406,-209),(412,-234)]
        # Arc rolls into the square sight cutout. The skirt flares toward the sill.
        def station(x,z):
            y = PLANE-86+44*(x/412)**2
            end = 950-165*(x/412)**3
            return [(side*x,v,h) for v,h in (
                (y,z-6),(y+2,z-2),(y+6,z),(y+16,z+1),(PLANE+22,z-1),
                (end,min(-132,z-5)),(end,min(-132,z-5)-9),(PLANE+22,z-10),
                (y+12,z-11),(y+5,z-11),(y+1,z-9))]
        cowl.loft([station(x,z) for x,z in path],BLACK)
        for row in (4,10):
            sections = []
            for x,z in path:
                y = PLANE-86+44*(x/412)**2
                sections.append([(side*x,y+row+1.4*cos(i*pi/4),z-1.2+1.6*sin(i*pi/4)) for i in range(8)])
            cowl.loft(sections,GRIP)
        # Riveted longitudinal foot under the lip.
        cowl.block((side*417,718,-230),(28,187,19),BLACK,5,0)
        for y in range(652,797,27):
            cowl.screw((side*417,y,-220.5),2,1,3)
    cowl.loft([[(x,y,z) for x,z in ((-121,h),(121,h),(121,h-10),(-121,h-10))]
               for y,h in ((PLANE+69,-104),(817,-113),(950,-132))],BLACK)
    # Close the forward avionics bay down to the pressure bulkhead.
    cowl.plate(1,921,930,[(-401,-227),(-320,-172),(-216,-144),(-112,-135),
                           (112,-135),(216,-144),(320,-172),(401,-227)],SHADOW)
    cowl.block((0,968,-229),(867,140,10),BLACK,8,2)
    # Hat-section stays behind the panel clear the camera and combiner.
    for side in (-1,1):
        cowl.plate(0,side*403,side*418,[(746,-228),(769,-268),(920,-268),
                                        (927,-234),(918,-224)],SHADOW)
        cowl.block((side*425,857,-234),(32,173,18),BLACK,5,0)
        for y in (797,884):
            cowl.screw((side*403,y,-250),0,-side)
    cowl.block((0,917,-248),(825,15,30),SHADOW,5)
    cowl.block((0,924,-292),(824,13,74),BLACK,6)
    cowl.block((0,919,-331),(831,27,9),SHADOW,3)
    return cowl.emit()


def arch(body, profiles, key, steps=40):
    """A common half ellipse for all meeting bows, gaskets and glazing stations."""
    sections = []
    for i in range(steps+1):
        a = pi*i/steps
        sections.append([(w*cos(a), y, SILL+h*sin(a)) for y,w,h in profiles])
    body.loft(sections,key)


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
              (559,401,360)],RUBBER)
    bow.group = 'fixed'
    arch(bow,[(559,401,360),(559,441,roof(559)),(572,441,roof(572)),
              (585,441,roof(585)),(585,398,354),(568,398,354)],GRAY)
    arch(bow,[(559,401,360),(568,398,354),(585,398,354),(582,392,349),
              (566,392,349)],BLACK)
    arch(bow,[(585,398,354),(585,441,roof(585)),(BOW,441,RISE),
              (BOW,415,371)],RUBBER)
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
        rings = bow.loft(runs,key)
        if key==RUBBER:
            bow.inner_bead = [row[:4] for row in rings]
    bow.group = 'fixed'
    for sign in (-1,1):
        bow.block((sign*428,(BOW+JOINT)/2,-221),(62,BOW-JOINT,6),BLACK)
    return bow


def mirrors(canopy):
    # The long axis follows the cheek. Yaw around vertical first so the
    # inward cant is independent of the tilt of each teardrop in elevation.
    cant, tilt = radians(16.5), radians(33.5)
    for sign in (-1,1):
        centre = Vector((sign*408*cos(radians(31.5)),486,SILL+365*sin(radians(31.5))))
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
            a,b = [Vector((sign*399*cos(i*pi/40),0,SILL+358*sin(i*pi/40)))
                   for i in (j,j+1)]
            mid = (a+b)*.5
            tangent = (b-a).normalized()
            inward = Vector((-sign*tangent.z,0,sign*tangent.x))
            # A 20-point racetrack flange with a flat land on the arch.
            # The screw head is recessed into the machined top face.
            def flange(d,r):
                for k in (0,1):
                    for q in range(10):
                        a = (k-.5+q/9)*pi
                        yield (mid+inward*d+tangent*((1-2*k)*7+r*cos(a))+
                               Vector((0,540.5+r*sin(a),0)))

            def recess(d,r):
                for i in range(20):
                    a = tau*(i-4.5)/20
                    yield mid+inward*d+tangent*(r*cos(a))+Vector((0,540.7+r*sin(a),0))

            canopy.group = 'arch clamp'
            plate = canopy.loft([flange(0,4.5),flange(3.2,4.5),flange(4,3.7),
                                 recess(4,3.1),recess(3.55,2.65)],ALLOY,cap=False)
            canopy.face(plate[-1],'screw',[(.5+.49*cos(tau*i/20),.5+.49*sin(tau*i/20))
                                           for i in range(20)])

            # Mill a flat along the foot of the socket where it bears on
            # the flange. Round the lip around the exposed half of the ball.
            pin = mid+inward*8.5
            def socket(y,r):
                for i in range(20):
                    a = tau*i/20
                    yield (pin+Vector((0,y,0))+tangent*(r*sin(a))+
                           inward*max(-4.5 if y>=535 else -8,r*cos(a)))
            canopy.group = 'swivel'
            cup = canopy.loft([socket(y,r) for y,r in (
                (525.5,5.9),(525.5,6.9),(526.4,7.7),(529,7.7),(535,7.5),(537.4,6.6))],
                ALLOY,cap=False)
            canopy.face(cup[-1],ALLOY)
            canopy.turn(pin,1,[(518.4,2.2),(519.5,4.1),(521,5.35),(523,6.05),
                               (524.5,6.2),(526,6)],STEEL,16)

            # Root the boss on the back, well inside the curved bezel.
            # Aim each stalk at its own ball to accommodate the pod yaw.
            base = centre-across*12+along*(-39 if j==5 else 39)
            def boss(d,r):
                for i in range(16):
                    a = tau*i/16
                    yield base+back*d+(across*cos(a)+along*sin(a))*r
            socket_base = canopy.loft([boss(d,r) for d,r in (
                (10,8.5),(17,8.5),(19,7.6),(20,6.3))],BLACK,cap=False)
            canopy.face(socket_base[-1],BLACK)
            # Bury the entire oblique root inside the boss, including the
            # high side of the upper stalk where the yaw is most apparent.
            anchor = base+back*14
            ball = pin+Vector((0,524.5,0))
            axis = (ball-anchor).normalized()
            u = axis.cross(along).normalized()
            v = axis.cross(u)
            def stem(p,r):
                for i in range(16):
                    a = tau*i/16
                    yield p+(u*cos(a)+v*sin(a))*r
            canopy.loft([stem(anchor,5.2),stem(ball-axis*7,4.1),stem(ball-axis*3,4.1)],
                         SHADOW,cap=False)
            canopy.group = 'frame'


def build_canopy(s, shell):
    pivot = (0,HINGE,SILL)
    lid = Batch(s,'Clamshell_'+s.suffix,pivot)
    lid.group = 'moving seal'
    arch(lid,[(535,407,366),(535,441,roof(535)),(JOINT,441,roof(JOINT)),
              (JOINT,401,360),(540,401,360)],TRIM)
    lid.group = 'frame'
    arch(lid,[(530,415,375),(530,441,roof(530)),(535,441,roof(535)),
              (535,407,366)],RUBBER)
    arch(lid,[(531,415,375),(531,403,361),(536,399,358),(548,399,358),
              (548,401,360),(540,401,360),(535,407,366)],BLACK)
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
        lid.block((sign*193,HINGE+13,-64),(23,9,296),TRIM,7)
        lid.block((sign*283,HINGE+12,-94),(99,6,131),GRAY,10)
        lid.props[-1] = ('sheet',None,'frame')
        for h in (-173,-91,53):
            lid.screw((sign*193,HINGE+17.5,h),1,1)
        for i in range(10):
            a = radians(7+i*8.4)
            lid.screw((sign*407*cos(a),HINGE+9,SILL+380*sin(a)),1,1,3.5)
    for sign in (-1,1):
        # The fixed hinge bosses straddle each eye. The pin runs through the
        # centre of the rotating knuckle, above a relieved end of the sill.
        shell.group = 'hinge'
        for x in (402,455):
            shell.block((sign*x,HINGE,-234),(8,42,31),GRAY,4,0)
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
        lid.plate(0,sign*412,sign*449,[(-291,-218),(552,-218),(552,-182),
                                     (529,-191),(-263,-191),(-291,-198)],GRAY)
        lid.group = 'frame'
        # End the tube just forward of the aft arch's rubber return.
        # A single turned profile keeps the cap and collar concentric.
        lid.group = 'tube end'
        lid.turn((sign*416,0,-194),1,[(-243,5.5),(-242,8),(-240,9.5),
                                      (-233,9.5),(-232,8),(525,8)],TRIM,16)
        lid.props[-2] = (STEEL,None,lid.group)
        lid.group = 'frame'
        for y in (-197,362,402):
            lid.turn((sign*416,y,-194),1,[(-7,9.2),(7,9.2)],SHADOW)
            lid.screw((sign*407,y,-194),0,-sign,3)
        for y in range(-220,515,83):
            lid.screw((sign*412,y,-208),0,-sign,3)
    return lid.emit(('front_canopy_clamshell','axis_lever',38.,'canopy_latch_heavy','0.0,1.0'))


def build_compass(s, bow):
    # The sloping return seats on the curved inside of the starboard frame.
    x,z = 267,-42
    bow.plate(1,564,570,[(282,-5),(305,8),(321,-6),(337,-31),(352,-62),
                         (361,-86),(329,-91),(282,-74)],GRAY)
    bow.plate(1,570,588,[(302,7),(311,10),(332,-18),(350,-52),
                         (362,-84),(354,-87),(342,-56),(324,-23)],SHADOW)
    bow.block((317,563,-52),(29,2,53),GRAY,1,1,'light')
    for u,h in ((308,-9),(337,-80)):
        bow.screw((u,564,h),r=3.6)
    bow.turn((x,0,z),1,[(574,31),(579,32),(630,32),(638,29),(642,24)],SHADOW,32)
    bow.turn((x,0,z),1,[(584,32.3),(610,32.3)],ALLOY,32)
    bow.block((x,569,z),(71,11,75),BLACK,7)
    for u in (-28,28):
        for h in (-30,30):
            bow.turn((x+u,564,z+h),1,[(0,4.2),(-2,4.2)],SHADOW)
            bow.screw((x+u,562,z+h),r=3)
    bow.turn((x,0,z),1,[(564,34),(558,34),(556,32)],GRIP,36)
    bow.block((x,555,z),(53,3,36),BLACK,6,1,'card')
    bow.face(bow.ring([(x+u,553.3,z+v) for u,v in ((-23,-17),(23,-17),(26,-13),(26,13),
                  (23,17),(-23,17),(-26,13),(-26,-13))]),'glass')
    for sign in (-1,1):
        bow.block((x,552,z+sign*21),(48,10,5),BLACK,2)
        for dx in (-19,19):
            bow.screw((x+dx,547,z+sign*21),r=2.2)
    # Reuse the exact MS24523 assembly. Bake its face-down orientation into
    # each rigid body so +X remains the local glTF hinge after batching.
    base,bat = build_ms24523_toggle('CompassLight',s.id('compass_light_sw'),
                                    seat_id=s.seat,location_m=(.317,.562,-.052),rot_deg=(90,0,0))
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
    y,z = (496,-398) if s.seat else (433,-444)
    mount.group = 'lever bearing'
    mount.turn((0,y,z),0,[(435,20),(426,20),(424,15),(418,15)],SHADOW,20)
    mount.turn((0,y,z),0,[(418,10),(414,10)],STEEL,16)
    mount.group = 'fixed'
    handle = Batch(s,'CanopyHandle_'+s.suffix,(406,y,z))
    handle.turn((0,y,z),0,[(414,13),(400,13),(398,11)],ALLOY,20)
    handle.turn((0,y,z),0,[(398,7),(395,7)],SHADOW)
    handle.screw((395,y,z),0,-1,5)
    # Constant shoulder at the pin, eased S-bend to the transverse palm grip.
    sections = []
    if s.seat:
        gy,gz = 359,-308
        blade = [(-6,5,6,10),(-22,17,6,10),(-82,61,5,9),
                 (-117,82,5,8),(-132,88,6,9),(-141,92,6,9)]
        ny,nz = .55,.835
    else:
        # Bisect the 45 degree throw below the placard. Positive X takes
        # the palm aft, across the top of the quadrant, to the open legend.
        ny,nz = cos(radians(22.5)),-sin(radians(22.5))
        gy,gz = y-80*nz,z+80*ny
        blade = [(-l*nz, l*ny, w,h) for l,w,h in
                 ((6,6,10),(18,6,9),(62,5,8),(76,6,9),(81,6,9))]
    for dy,dz,w,h in blade:
        sections.append([(406+w*cos(tau*i/12),y+dy+h*ny*sin(tau*i/12),
                          z+dz+h*nz*sin(tau*i/12)) for i in range(12)])
    handle.loft(sections,ALLOY)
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
    obj = loft_station_profiles('PalmBlank',rings,subd_levels=1)
    ids = handle.ring(v.co/MM for v in obj.data.vertices)
    for f in obj.data.polygons:
        handle.face([ids[i] for i in f.vertices],GRIP)
    bpy.data.objects.remove(obj,do_unlink=True)
    return handle.emit(('canopy_lever','toggle_2pos',45.,'canopy_latch_heavy','0.0,1.0'))


def build_rudder_pedals(s, mount):
    for side,suffix in ((-1,'l'),(1,'r')):
        x = side*176
        foot = (x,PEDAL,-819)
        hinge = (x,PEDAL,-741)
        mount.group = 'pedal bearing'
        mount.turn(foot,0,[(-104,8),(104,8)],STEEL,16)
        for sign in (-1,1):
            u = x+sign*98
            mount.plate(0,u-5,u+5,[(PEDAL-29,-857),(PEDAL-12,-813),(PEDAL,-805),
                                    (PEDAL+14,-814),(PEDAL+30,-857)],TRIM)
            mount.screw((u+sign*6,PEDAL,-819),0,sign,6)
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
            crank.plate(0,u-6,u+6,[(PEDAL-10,-741),(PEDAL-12,-805)]+arc+
                        [(PEDAL+12,-805),(PEDAL+10,-741)],TRIM)
            crank.turn((u,PEDAL,-741),0,[(-7,12),(7,12)],TRIM,20)
            crank.screw((u+sign*7,PEDAL,-741),0,sign,6)
        crank.group = 'toe bearing'
        crank.turn(hinge,0,[(-84,7),(84,7)],STEEL,16)
        crank.emit(('front_rudder_pedal_'+suffix,'axis_lever',-32.,'axis_mechanical','0.0,0.5,1.0'))
        toe = Batch(s,'Brake_'+s.suffix+'_'+suffix,hinge,crank)
        toe.turn(hinge,0,[(-74,11),(74,11)],ALLOY,20)
        # Curved web, radiused toe lip, splayed cheeks. Continuous UVs
        # carry the casting across the changing rake without face seams.
        rows = [(0,-9,70),(8,-13,70),(17,-10,69),(35,0,68),(64,12,67),
                (98,19,65),(125,20,63),(143,17,62),(148,20,62)]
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
                            mats=None, scratch=None, enclosure=None):
    if forward_m is None:
        forward_m = 1.09 if seat_id==0 else 1.04
    if enclosure is None:
        enclosure = seat_id==0
    if enclosure and not 1.07<=forward_m<(BOW+RUN+18)*MM:
        raise ValueError('Pedal bulkhead must clear 1.07 m and lie aft of the fairing tip')
    s = Station(parent,seat_id,aft_m,forward_m,mats or materials(scratch))
    s.stations = screen_stations(s.forward) if enclosure else []
    build_tub(s)
    build_glareshield(s)
    support = Batch(s,'SillFittings_'+s.suffix)
    build_canopy_lever(s,support)
    build_rudder_pedals(s,support)
    if enclosure:
        bow = build_windscreen(s)
        build_compass(s,bow)
        bow.emit()
        build_canopy(s,support)
    support.emit()
    bpy.context.view_layer.update()
    return s

