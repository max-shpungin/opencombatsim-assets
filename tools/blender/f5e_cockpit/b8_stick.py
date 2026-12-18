"""MS25451 right-hand B-8, F-5E pilot and F-5F tandem installation.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Coordinates inside a Body are millimetres about the stick joint. Grip stations
are measured up from the adapter. Only the final mesh and node pivots use metres.
"""
from math import atan2, cos, sin, tan, exp, pi, tau, radians, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from . import DESIGN_EYE_FRONT_M, DESIGN_EYE_REAR_M, FRONT_STICK_PIVOT_M
from ocs_loft import build_subd_control_cage, loft_station_profiles
from ocs_mil_std import load_mil_std_specs
from ocs_mil_std.controls import stamp_ocs_control_extras
from ocs_mil_std.pbr_bake import (heightfield_to_opengl_normal_rgb8, pack_orm_rgb8,
                                  verify_normal_concavity, write_rgb8_png)

SPEC = load_mil_std_specs()['lamps_knobs_grips']['ms25451_b8_stick_grip_envelope']
SLOPE = tan(radians(SPEC['forward_cant_deg']))
BASE = Vector((0, -30, 113))
X, Y, Z = (Vector(v) for v in ((1,0,0),(0,1,0),(0,0,1)))
RECT = {'shell': (0,0,1280,1600), 'duck': (1280,0,576,1600), 'zip': (1856,0,192,1600)}
# sRGB, roughness, metalness. The material of a part is selected by its UV island.
FINISH = {
    'bakelite': ((29,30,33), .34, .02), 'red': ((214,38,26), .32, .02),
    'hard': ((21,22,23), .48, .02), 'seal': ((20,21,22), .68, 0),
    'alloy': ((69,74,78), .44, .63), 'anodized': ((30,32,35), .37, .58),
    'slider': ((88,81,67), .43, .74), 'bore': ((10,10,12), .85, 0),
}
RECT.update({k: (i*256,1600,256,448) for i,k in enumerate(FINISH)})
PAD = 24


def texel(tile, u, v):
    x,y,w,h = RECT[tile]
    return ((x+PAD+u*(w-2*PAD))/2048, 1-(y+h-PAD-v*(h-2*PAD))/2048)


def paint(tile, w, h):
    """Continuous moulding unroll, warp/weft, staggered chain and tooth relief."""
    row,col = np.indices((h,w), dtype=np.float32)
    rng = np.random.default_rng(25451)
    # Periodic fine grain with independent roughness, no bright tile perimeter.
    grain = rng.integers(-3,4,size=(4,20))[row.astype(int)%4,col.astype(int)%20]
    ao = np.ones_like(row)
    if tile == 'shell':
        # Start at the front meridian. Each wrap has a raked top, broad
        # radius corners and a shallow recessed perimeter in the mould.
        arc = (col+.5)/w*128
        z = (1-(row+.5)/h)*160
        s = np.where(arc<64, arc-32, 96-arc)
        dx = abs(s)-(15.6-.025*(z-40))
        dz = np.maximum(39+.045*s-z, z-121-.43*s)
        r = 5.8
        d = np.hypot(np.maximum(0,dx+r),np.maximum(0,dz+r)) + np.minimum(0,np.maximum(dx,dz))-r
        thumb = np.hypot((s+5)*.9,(z-77)*.72)
        d = np.where(arc<64, np.maximum(d,16-thumb), d)
        mask = np.clip(.5-d*4,0,1)
        # Two intersecting dies cut four facets per raised diamond.
        a,b = (col+row)%20, (col-row)%20
        level = np.minimum(np.minimum(a,20-a),np.minimum(b,20-b))/10
        band = np.rint(24*np.exp(-((d-.33)/.32)**2))/24
        base = np.array([29,30,33])+((11*level-1)*mask-8*band+grain*.42*(1-mask))[...,None]
        relief = (.245*level-.24)*mask-.125*band
        rough = .315+grain*.006*(1-mask)+mask*(.19-.08*level)
        ao -= (.3*(1-level)*mask+.35*band)
        metal, density = .02, 9.65
    elif tile == 'duck':
        # Paired twisted thread crossings. Offset the picks on alternate rows.
        warp = np.sin(tau*col/6)
        weft = np.sin(tau*row/4)
        weave = np.rint(3*warp*weft+np.cos(tau*col/3)+np.cos(tau*row/2))
        base = np.array([46,48,40])+(weave+grain*.48)[...,None]
        relief = weave*.004
        rough,metal,density = .88+weave*.006,0,8
    elif tile == 'zip':
        x = (col+.5-w/2)/8
        y = (row+.5)/8
        cloth = np.rint(1.7*np.cos(tau*col/4)*np.cos(tau*row/4))
        seam = np.exp(-((abs(x)-7.4)/.42)**2)
        thread = np.exp(-((abs(x)-6.1)/.19)**2)*np.clip(3-abs(y%3-1.5)*2.7,0,1)
        teeth = 0
        for side in (-1,1):
            t = abs((y+.5*side)%2-1)
            # Rounded broad crimp and narrow offset coupling head.
            root = np.hypot(np.maximum(abs(x*side-1.51)-.67,0),t*.78)-.55
            head = np.hypot(np.maximum(abs(x*side-.24)-.42,0),t)-.43
            teeth = np.maximum(teeth,np.clip(-np.minimum(root,head)*5+.25,0,1))
        cord = np.exp(-((abs(x)-2.78)/.35)**2)
        base = np.array([33,34,30])+(cloth+thread*48+seam*8+cord*6)[...,None]
        base += teeth[...,None]*[53,42,29]
        relief = cloth*.003+thread*.12+seam*.23+teeth*.26+cord*.18
        ao -= (1-teeth)*np.clip(3-abs(x),0,.38)
        rough,metal,density = .83-.43*teeth,.72*teeth,8
    else:
        color,finish,metal = FINISH[tile]
        base = np.array(color)+(grain*.45)[...,None]
        relief = grain*(.00032 if tile=='bakelite' else .0009)
        rough,density = finish+grain*(.002 if tile=='bakelite' else .005),6
    orm = pack_orm_rgb8(ao,rough,ao*0+metal)
    normal = heightfield_to_opengl_normal_rgb8(relief,density)
    if tile == 'shell':
        # Bottom shoulder of the recessed right palm outline faces upward.
        line = normal[:,3*w//4,1]
        bottom = int(h*(1-39/160))
        assert min(line[bottom-10:bottom+12])<100 and max(line[bottom-10:bottom+12])>155
    return np.clip(base,0,255).astype(np.uint8),orm,normal


def atlas():
    name = 'MS25451 | Phenolic and cotton duck'
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    verify_normal_concavity()
    arrays = [np.empty((2048,2048,3),np.uint8) for _ in range(3)]
    for tile,(x,y,w,h) in RECT.items():
        for sheet,src in zip(arrays,paint(tile,w-2*PAD,h-2*PAD)):
            sheet[y:y+h,x:x+w] = np.pad(src,((PAD,PAD),(PAD,PAD),(0,0)),mode='edge')
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    add,link = tree.nodes.new,tree.links.new
    bsdf = tree.nodes['Principled BSDF'].inputs
    textures = []
    with TemporaryDirectory() as tmp:
        for label,data in zip(('Albedo','ORM','Normal'),arrays):
            path = write_rgb8_png(Path(tmp)/('B8_'+label+'.png'),data)
            tex = add('ShaderNodeTexImage')
            tex.image = bpy.data.images.load(str(path))
            tex.image.colorspace_settings.name = 'sRGB' if label=='Albedo' else 'Non-Color'
            tex.image.pack()
            textures.append(tex.outputs[0])
    link(textures[0],bsdf['Base Color'])
    rgb = add('ShaderNodeSeparateColor')
    link(textures[1],rgb.inputs[0])
    link(rgb.outputs[1],bsdf['Roughness'])
    link(rgb.outputs[2],bsdf['Metallic'])
    group = bpy.data.node_groups.get('glTF Material Output')
    if group is None:
        from io_scene_gltf2.blender.com.material_helpers import create_settings_group
        group = create_settings_group('glTF Material Output')
    out = add('ShaderNodeGroup')
    out.node_tree = group
    link(rgb.outputs[0],out.inputs['Occlusion'])
    bump = add('ShaderNodeNormalMap')
    link(textures[2],bump.inputs['Color'])
    link(bump.outputs[0],bsdf['Normal'])
    return mat


class Body:
    """One rigid batch, one material. Keep face provenance for clearance tests."""
    def __init__(self, rig, name, pivot=(0,0,0), parent=None):
        self.rig, self.name, self.parent = rig,name,parent
        self.pivot = Vector(pivot)
        self.points, self.faces, self.surface = [],[],[]
        self.tag = name
        self.control = None
        rig.bodies[name] = self

    def bind(self, kind, axis=None, angle=None, sound='axis_mechanical', stops=None, travel=None):
        self.control = (kind,axis,angle,sound,stops,travel)
        return self

    def ring(self, points):
        first = len(self.points)
        self.points.extend(Vector(p) for p in points)
        return list(range(first,len(self.points)))

    def face(self, indices, tile, uv=None, smooth=True):
        if uv is None:
            uv = [(.5+.45*cos(tau*i/len(indices)),.5+.45*sin(tau*i/len(indices)))
                  for i in range(len(indices))]
        self.faces.append(tuple(indices))
        self.surface.append((self.tag,smooth,[texel(tile,*v) for v in uv]))

    def loft(self, rows, tile, caps=False, closed=True, v=None):
        rings = [self.ring(row) for row in rows]
        n = len(rings[0])
        if v is None:
            v = [i/(len(rows)-1) for i in range(len(rows))]
        count = n if closed else n-1
        for j,(a,b) in enumerate(zip(rings,rings[1:])):
            for i in range(count):
                u0,u1 = i/count,(i+1)/count
                k = (i+1)%n
                self.face([a[i],a[k],b[k],b[i]],tile,
                          [(u0,v[j]),(u1,v[j]),(u1,v[j+1]),(u0,v[j+1])])
        if caps:
            self.face(rings[0][::-1],tile,smooth=False)
            self.face(rings[-1],tile,smooth=False)
        return rings

    def turn(self, pos, profile, tile, count, axis=Z, caps=False):
        n = self.rig.res(*count)
        rot = Z.rotation_difference(axis.normalized())
        radial = [rot @ Vector((cos(i*tau/n),sin(i*tau/n),0)) for i in range(n)]
        rows = [[Vector(pos)+r*dirn+z*axis.normalized() for dirn in radial] for r,z in profile]
        return self.loft(rows,tile,caps)

    def subdivide(self, rows, tile, repeats=1):
        """Carry periodic coordinates through the same subdivision as the cage."""
        n = len(rows[0])
        if tile=='shell':
            cage = two_lobe_cage(rows)
        else:
            cage = loft_station_profiles('B8_form',[[Vector(v)*.001 for v in row] for row in rows],
                                         cap_ends=False,subd_levels=0)
        cage.modifiers.new("OCS_CatmullClark","SUBSURF").levels = 1
        mesh = cage.data
        param = mesh.attributes.new('station','FLOAT_VECTOR','POINT')
        for i,a in enumerate(param.data):
            ang = tau*(i%n)/n
            a.vector = (cos(ang),sin(ang),(i//n)/(len(rows)-1))
        bpy.context.view_layer.objects.active = cage
        bpy.ops.object.modifier_apply(modifier=cage.modifiers[0].name)
        mesh = cage.data
        mapping = mesh.attributes['station'].data
        points = self.ring([v.co*1000 for v in mesh.vertices])
        uv = []
        for p,a in zip(points,mapping):
            x,y,v = a.vector
            u = (atan2(y,x)/tau)%1
            if tile=='shell':
                v = (self.points[p].z-BASE.z)/160
            uv.append((u*repeats,v))
        if tile=='duck':
            # The two panels are sewn to a stiffer tape along a quadratic
            # meridian. Ease each bias fold into this land over 18 mm.
            for i in points:
                p = self.points[i]
                if p.y<0:
                    t = (p.z+128)/115
                    weight = min(1,max(0,(32-abs(p.x))/18))
                    weight = weight*weight*(3-2*weight)
                    radius = 98-78*t*t
                    # Curl the land back to a round cross-section as the
                    # cloth turns under the lip of the wiper.
                    curl = max(0,min(1,(p.z+41)/28))
                    if curl and abs(p.x)<radius:
                        target = -sqrt(radius**2-p.x**2)
                        p.y += weight*((target+radius)*curl*curl-radius-p.y)
                    elif not curl:
                        p.y += weight*(-radius-p.y)
        for f in mesh.polygons:
            indices = list(f.vertices)
            if tile=='shell' and min(uv[i][1] for i in indices)>.831:
                # Planar crown island above the upper edge of both inserts.
                coords = [(self.points[points[i]]-BASE) for i in indices]
                self.face([points[i] for i in indices],'bakelite',
                          [((p.x+39)/68,(p.y+6)/67) for p in coords])
                continue
            # Split only at meridians, duplicating the boundary UV per island.
            us = [uv[i][0]%1 for i in indices]
            if max(us)-min(us)>.5:
                us = [u+1 if u<.5 else u for u in us]
            self.face([points[i] for i in indices],tile,
                      [(min(u,1),uv[i][1]) for i,u in zip(indices,us)])
        bpy.data.objects.remove(cage,do_unlink=True)
        bpy.data.meshes.remove(mesh)

    def finish(self):
        rig = self.rig
        label = self.name+'_'+rig.suffix
        mesh = None
        if self.points:
            mesh = bpy.data.meshes.new(label)
            mesh.from_pydata([(p-self.pivot)*.001 for p in self.points],[],self.faces)
            mesh.materials.append(rig.material)
            uv = mesh.uv_layers.new(name='MS25451')
            for f,(_,smooth,coords) in zip(mesh.polygons,self.surface):
                f.use_smooth = smooth
                for k,val in zip(f.loop_indices,coords):
                    uv.data[k].uv = val
            bm = bmesh.new()
            bm.from_mesh(mesh)
            bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4])
            bm.to_mesh(mesh)
            bm.free()
            mesh.update()
        self.obj = obj = bpy.data.objects.new(label,mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = self.parent.obj if self.parent else rig.root
        obj.location = (self.pivot-(self.parent.pivot if self.parent else Vector()))*.001
        if self.control:
            kind,axis,angle,sound,stops,travel = self.control
            stamp_ocs_control_extras(obj,rig.suffix.lower()+'_'+self.name,kind,rig.seat,
                                     axis,angle,stops,sound)
            if travel is not None:
                obj['ocs_travel_m'] = [travel.x*.001,travel.z*.001,-travel.y*.001]
            if self.name=='radar_search':
                obj['ocs_positions'] = 'DM,Resume Search,DG'
            if self.name=='stick_trigger' and rig.seat==1:
                obj['ocs_inoperative'] = True  # F-5F rear trigger, Fig 1-54 text.


class Stick:
    def __init__(self, parent, seat_id, detail):
        if seat_id not in (0,1) or detail not in ('hero','assembly'):
            raise ValueError('Expected seat 0 or 1 and hero or assembly detail')
        self.hero = detail=='hero'
        self.seat = seat_id
        self.suffix = ('Front','Rear')[seat_id]
        self.bodies = {}
        self.material = atlas()
        self.root = bpy.data.objects.new('MS25451_'+self.suffix,None)
        bpy.context.collection.objects.link(self.root)
        self.root.parent = parent
        eye = (DESIGN_EYE_FRONT_M,DESIGN_EYE_REAR_M)[seat_id]
        self.root.location = Vector(FRONT_STICK_PIVOT_M)+Vector(eye)-Vector(DESIGN_EYE_FRONT_M)

    def res(self,hero,assembly):
        return hero if self.hero else assembly


TILT = Vector((0,-.468,.88372)).normalized()
HUB = BASE+Vector((6,26,157.85))
BOSS = BASE+Vector((-21,27,147))


def two_lobe_cage(rows):
    """Divide the top course along a common saddle. Both annular seats
    share vertices with the outer shell, including the fillet under each lip."""
    n = len(rows[0])
    verts,faces = [],[]
    def ring(points):
        start = len(verts)
        verts.extend(v*.001 for v in points)
        return list(range(start,len(verts)))
    def join(a,b):
        for i in range(len(a)):
            faces.append((a[i-1],a[i],b[i],b[i-1]))
    last = ring(rows[0])
    for row in rows[1:]:
        new = ring(row)
        join(last,new)
        last = new
    mid = ring([BASE+Vector((-8,y,z)) for y,z in [(17,146.5),(27,147.7),(37,149.5)]])
    left = last[:n//2+1]+mid
    right = last[n//2:]+last[:1]+mid[::-1]
    for port,loop in ((True,left),(False,right)):
        if port:
            center,axis,start = BOSS,Z,pi/3
            profile = [(11.7,-.9),(9.5,.05),(7.6,.33),(6.85,.78),(6.75,1.44),
                       (5.48,1.44),(5.42,-.7)]
        else:
            center,axis,start = HUB,TILT,-2*pi/3
            profile = [(16.4,-5.4),(15.45,-2.55),(14.35,-.35),(13.65,.75),
                       (12.85,1.15),(11.8,1.08),(11.5,-.65)]
        scale = 1/(.6666667+cos(tau/len(loop))/3)
        for r,h in profile:
            row = []
            for i in range(len(loop)):
                a = start+i*tau/len(loop)
                row.append(center+axis*h+r*scale*(X*cos(a)+axis.cross(X)*sin(a)))
            new = ring(row)
            join(loop,new)
            loop = new
    return build_subd_control_cage('B8_form',verts,faces,subd_levels=0)


def moulding(grip):
    """Asymmetric handed loft. Each station measures the rear and forward lands
    independently. The forward central control points return into the throat."""
    grip.tag = 'shell'
    n = grip.rig.res(16,12)
    a = SPEC['palm_barrel_minor_mm']/2
    b = SPEC['palm_barrel_major_mm']/2
    # Height, half width, depth behind/ahead of centre, chin return, left swell.
    stations = [(0,14.8,14.8,14.8,0,0),(.9,16,16,16,0,0),
                (4,18,18,18,0,0),(8,19,20,19,0,0),(12,19,21,20,0,0),
                (16,19,21,20,0,0),(20,19,21,20,0,0),(24,18,21,20,0,0),
                (29,18,21,20,0,0),(36,a,b,21,0,0),(48,a,b,20,0,0),
                (60,18.3,22.4,22,0,1),(69,18,22,20,0,3),
                (79,17.7,21,22,0,4),(86,17.3,20,21,0,1),
                (92,17,20,20,7,0),(97,17,20,21,12,0),
                (108,17.4,20,22,15,0),(117,18,20,23,14,2),
                (123,19,20,26,12,6),(128,20,20,28,3,10),
                (134,20.5,21,28,0,13)]
    rows = []
    for j,(z,rx,rear,front,return_mm,wing) in enumerate(stations):
        if not grip.rig.hero and j in (3,5,7,10,12,20):
            continue
        row = []
        for i in range(n):
            theta = pi/2+i*tau/n
            c,s = cos(theta),sin(theta)
            # Bell-shaped heel has zero slope at both ends of its run.
            heel = .5-.5*cos(tau*z/46) if z<=46 else 0
            x = c*rx+13.9*heel*max(0,c)**1.2
            x -= wing*max(0,-c)**1.55
            y = SLOPE*z+s*(front if s>0 else rear)
            if s>0:
                y -= return_mm*exp(-((rx*c)/11.3)**4)
            y -= 2.5*heel*max(0,c)
            row.append(BASE+Vector((x,y,z)))
        rows.append(row)
    # Bring the rim into the canted turret with a continuous saddle between
    # the two bosses. The higher forward edge keeps the cone facing the pilot.
    for cx,cy,height,rx,ry,rake in [(-6,27.5,140,28.7,23,1.2),
                                    (-6.8,27.5,144.6,28.6,21.5,2.2),
                                    (-7,27,146.3,27,19.4,2.65)]:
        row = []
        for i in range(n):
            theta = pi/2+i*tau/n
            c,s = cos(theta),sin(theta)
            # Keep the release landing level while lifting the outboard shoulder.
            row.append(BASE+Vector((cx+rx*c,cy+ry*s,height+rake*s*(1+c)+3*max(0,c))))
        rows.append(row)
    grip.subdivide(rows,'shell')


def head(rig, grip):
    normal,hub = TILT,HUB
    # Spherical lower race stays seated as both gimbals tilt.
    pitch = Body(rig,'trim_pitch',hub,grip).bind('axis_lever','x',14)
    hat = Body(rig,'trim_roll',hub,pitch).bind('axis_lever','z',-14)
    profile = [(7,-4),(10,-2.9),(11.85,-.4),(11.94,.9),(12.2,1.65),(12.3,2.35),(12,2.95)]
    # Smooth modulated cone with rolled lips, separate from the race below.
    count = rig.res(28,20)
    for j in range(1,count+1):
        t = j/count
        r = 12-9.65*t
        z = 2.95+11.05*t+.15*sin(tau*t*7)
        profile.append((r,z))
    profile.extend([(1.8,14.50),(1.2,14.84),(.5,15.08)])
    hat.turn(hub,profile,'hard',(24,14),normal,True)
    boss = BOSS
    grip.tag = "release well"
    grip.turn(boss,[(5.65,-6),(5.65,-1.0),(5.85,-.55)],"bore",(16,10),caps=True)
    release = Body(rig,'weapon_release',boss,grip).bind('momentary',sound='pushbutton_momentary',
                                                         travel=-2.6*Z)
    release.turn(boss,[(5.1,-2.4),(5.1,7.7),(4.9,8.45),(4.4,8.85),(3.5,9.05)],
                 'red',(20,14),caps=True)


def blade(body, rows, tile, corners):
    """Cross sections of a blade, with rounded short ends and rolled edges."""
    sections = []
    for z,y,width,depth in rows:
        r = min(depth*.87,width*.8)
        ring = []
        for i,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            for j in range(corners+1):
                a = pi/2*(i+j/corners)
                ring.append(BASE+Vector((sx*(width-r)+r*cos(a),y+sy*(depth-r)+r*sin(a),z)))
        sections.append(ring)
    body.loft(sections,tile,True)


def levers(rig, grip):
    trigger = Body(rig,'stick_trigger',BASE+Vector((0,48,128)),grip).bind(
        'momentary','x',-8,'pushbutton_momentary','0.0,0.5,1.0')
    blade(trigger,[(94.5,45,4.4,.6),(95,45,5.6,1.65),(96.5,44.5,6.2,2.15),
                   (100,42.9,6.4,2.2),(105,41.7,6.4,2.2),(110,41.4,6.4,2.2),
                   (115,42,6.4,2.3),(120,43.5,6.2,2.45),(125,46,5.8,2.7),
                   (129,48,5.4,2.6),(131,48,4,2)],'red',rig.res(3,2))
    # A buried heel pivot carries the slim paddle upward around the adapter.
    paddle = Body(rig,'pitch_damper_cutoff',BASE+Vector((0,14,-15)),grip).bind(
        'momentary','x',6,'bat_toggle_snap')
    blade(paddle,[(-17.2,15.4,4,1.6),(-15,16.4,5,2.2),(-11,19,5,2.3),
                  (-5,21.8,5.5,2.05),(1,23.9,6.6,2),(6,26,8,2),
                  (11,28.3,8.6,1.9),(15,29.6,8,1.6),(16.2,30,7,1.1),
                  (16.7,30,5,.5)],'hard',rig.res(2,1))
    grip.tag = 'steering seat'
    axis = Vector((.54,.84,-.05)).normalized()
    pos = BASE+Vector((11.2,23.4,31))
    grip.turn(pos,[(7,-5),(6.9,-.6),(6,.45),(5,.65),(4.7,.3),(4.6,-2)],
              'bakelite',(16,10),axis)
    nws = Body(rig,'nosewheel_steering',pos,grip).bind('momentary',sound='pushbutton_momentary',
                                                        travel=-1.5*axis)
    nws.turn(pos,[(4.4,-1),(4.4,2.2),(4.1,3.15),(3.3,3.6)],
             'hard',(16,10),axis,True)



def search_switch(rig, grip):
    # The thumb shelf grows out of the cheek. The last four stations return
    # inside the socket, keeping the skin of the grip clear of its aperture.
    grip.tag = 'thumb shelf'
    hub = BASE+Vector((-26,21,86))
    n = rig.res(20,12)
    rows = []
    for z,cx,rx,ry in [(-34,12,5,8),(-29,9,8,10),(-20,6,9,11),(-10,3,10,12),
                       (-4,1,10.4,12.5),(-1,0,10.1,12.6),(.5,0,9.7,12.2),
                       (1.1,0,9,11.7),(1.25,0,7.9,11),(1,0,6.7,10.35),
                       (.4,0,6.5,10.1),(-3,0,6.5,10.1)]:
        power = 1 if z<0 and rx>7 else (.88 if rx>7 else .50)
        def edge(q):
            return q*max(abs(q),1e-6)**(power-1)
        rows.append([hub+Vector((cx+rx*edge(cos(tau*i/n)),ry*edge(sin(tau*i/n)),z)) for i in range(n)])
    socket = grip.loft(rows,'bakelite')
    grip.face(socket[-1],'bore',smooth=False)
    rocker = Body(rig,'radar_search',hub,grip).bind('toggle_3pos','x',26,'bat_toggle_snap','0.0,0.5,1.0')
    # Radial corrugations across X. A complete rotor turns inside the moulding.
    points = []
    for j in range(11):
        for t,d in ((0,.53),(.26,0),(.74,0)):
            a = -1.40+(j+t)*2.8/11
            points.append((sin(a),cos(a),d))
    for a in (1.40,1.8,2.35,pi,3.93,4.48):
        points.append((sin(a),cos(a),.38))
    rings = []
    for x,r in ((-4.95,7.95),(-4.65,8.45),(4.65,8.45),(4.95,7.95)):
        rings.append([hub+Vector((x,s*(r-d),c*(r-d))) for s,c,d in reversed(points)])
    rocker.loft(rings,'hard',True)


def column(rig, grip):
    # A spherical journal inside a fixed rubber wiper avoids moving the cloth
    # off the floor, even at combined pitch and roll limits.
    grip.tag = 'journal'
    grip.turn(Vector(),[(17.6*cos(a),17.6*sin(a)) for a in (-.86,-.47,-.18,.1,.36,.61,.82)],
              'seal',(24,14),caps=True)
    grip.tag = 'tube'
    n = rig.res(24,14)
    def centre(t):
        return Vector((0,BASE.y*(.5-.5*cos(pi*t)),10+86*t))
    rows = []
    for i in range(rig.res(11,7)):
        t = i/(rig.res(11,7)-1)
        axis = (centre(t+.001)-centre(t-.001)).normalized()
        rows.append([centre(t)+12.45*(X*cos(tau*k/n)+axis.cross(X)*sin(tau*k/n)) for k in range(n)])
    grip.loft(rows,'anodized')
    grip.tag = 'adapter'
    r = SPEC['adapter_collar_diameter_mm']/2
    grip.turn(BASE,[(12.3,-19),(14,-18.6),(r,-17),(r,-14.5),(14.65,-14.2),
                    (14.65,-13.6),(r,-13.3),(r,-4),(15.95,-3.2),(16.2,-2.6),
                    (16.2,-1.5),(15.8,-.5),(14.7,.25),(12,.25)],'anodized',(24,14),caps=True)


def flange(rig, boot):
    boot.tag = 'flange'
    # Seated on the centre strip between the raised heel pans of P-10a.
    rows = []
    for z,w,h in [(-133,81,109),(-128.7,81,109),(-127,79.3,107.3),
                  (-127,67,95),(-129,65,93)]:
        ring = []
        for i,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            for j in range(5):
                t = pi/2*(i+j/4)
                ring.append((sx*(w-15)+15*cos(t),sy*(h-15)+15*sin(t),z))
        rows.append(ring)
    rings = boot.loft(rows,'alloy')
    boot.face(rings[0][::-1],'alloy',smooth=False)
    boot.face(rings[-1],'bore',smooth=False)
    for side in (-1,1):
        for x,y in [(74*side,j) for j in (-95,-32,32,95)]+[(side*35,j) for j in (-102,102)]:
            boot.turn((x,y,-127),[(3.7,-.12),(3.7,.5),(2.6,1.35)],'slider', (8,6),
                      caps=True)
    boot.tag = 'cuff'
    boot.turn(Vector(),[(22.5,-17.4),(24.4,-15),(24.2,-11.5),(21.6,-10),(21,-6),(21.7,-5),
                        (21.7,-2.6),(21,-2),(20.2,2),(19.7,3),(18.8,3.4),
                        (17.2,3.4),(17,2),(17,-3)],'seal',(24,14))


def drape(rig, boot):
    """A softly gathered, square-cut duck skirt. Bias folds fan toward the
    corners from the cuff. Reserve the aft meridian for the zipper chain."""
    boot.tag = 'drape'
    n = rig.res(24,16)
    rows = []
    for j,(z,w,d,billow,power) in enumerate([
            (-128,70,98,0,.36),(-124,70,98,0,.36),(-117,71,98,4,.42),
            (-103,68,94,11,.52),(-88,67,88,13,.61),(-72,60,78,12,.68),
            (-57,51,66,11,.76),(-44,43,54,10,.83),(-31,35,39,6,.9),
            (-22,26,28,3,.98),(-17,21,22,.5,1),(-13,20,20,0,1)]):
        if not rig.hero and j in (2,5,8):
            continue
        t = (z+128)/115
        ring = []
        for i in range(n):
            a = i*tau/n-pi/2
            ca,sa = cos(a),sin(a)
            def shape(u):
                return u*max(.00001,abs(u))**(power-1)
            phase = 1.25*sin(3.8*t+.8)+.9*t
            fold = 1.12*sin(7*a+phase)+.71*sin(10*a-4*t)+.63*cos(4*a+6*t)
            fold += .84*sin(5*a-9*t+sin(a*3))
            amplitude = billow*min(1,abs(ca)*2.6+max(0,sa))
            dx = amplitude*fold*ca+billow*.34*sin(5*t)
            dy = amplitude*fold*sa+billow*.33*cos(4*t)
            drop = amplitude*.66*sin(a*3+6*t)
            ring.append((w*shape(ca)+dx,d*shape(sa)+dy,z+drop))
        rows.append(ring)
    boot.subdivide(rows,'duck',4)


def zipper(rig, boot):
    """Sample the evaluated cloth along the bias. Distance along the centre
    line, not station index, determines tooth spacing and slider inclination."""
    tree = BVHTree.FromPolygons(boot.points,[f for f,info in zip(boot.faces,boot.surface)
                                             if info[0]=='drape'])
    def pick(x,z):
        pt,_,_,_ = tree.ray_cast(Vector((x,-160,z)),Y)
        assert pt is not None,(x,z)
        return pt
    boot.tag = 'tape'
    rows,dist = [],[0]
    n = rig.res(35,26)
    for i in range(n+1):
        t = i/n
        z = -126+112.94*t
        x = 3.4*sin(5*t)*sin(pi*t)
        row = []
        for off,relief in ((-9,.70),(-8,1.25),(-2.9,1.34),(-2.3,1.88),(0,2),
                           (2.3,1.88),(2.9,1.34),(8,1.25),(9,.70)):
            row.append(pick(x+off,z)-Y*relief)
        if rows:
            dist.append(dist[-1]+(row[4]-rows[-1][4]).length)
        rows.append(row)
    boot.loft(rows,'zip',closed=False,v=[d/dist[-1] for d in dist])
    boot.tag = 'slider'
    k = n-round(n*.105)
    origin = rows[k][4]
    along = (rows[k+2][4]-rows[k-3][4]).normalized()
    out = X.cross(along).normalized()
    across = along.cross(out)
    def frame(x,y,z):
        return origin+x*across+y*along+z*out
    def shell(profile):
        rings = []
        for z,w,f,b in profile:
            outline = [(-.85*w,-b),(.85*w,-b),(w,-b+.8),(w,f-.9),(.78*w,f),
                       (-.78*w,f),(-w,f-.9),(-w,-b+.8)]
            rings.append([frame(x*(.83+.17*y/f),y,z+.09*y) for x,y in outline])
        boot.loft(rings,'slider',True)
    shell([(-1.65,5,6,6),(1.4,5.3,6.6,6.4),(2.1,4.9,6,6)])
    shell([(1.9,1.7,3,4),(3.9,1.6,3,4),(4.4,1.2,2.5,3.5)])
    # Stamp the angled pull as an open loop with a real through slot.
    outline = [(-2,0),(2,0),(2.6,1),(3.3,15),(2.7,17),(-2.7,17),(-3.3,15),(-2.6,1)]
    rings = []
    for inside,z in [(False,0),(False,.95),(True,.95),(True,0),(False,0)]:
        ring = []
        for x,y in outline:
            if inside:
                x,y = x*.51,2+y*.7
            ring.append(frame(x-.23*y,-2.4-y,3.1-.125*y+z))
        rings.append(ring)
    boot.loft(rings,'slider')


def build_b8_stick(parent=None, *, seat_id=0, detail='hero'):
    """Build at canonical eye-relative datums. Both seats share one atlas.
    The returned Stick exposes .root, .bodies and .material for P-11."""
    rig = Stick(parent,seat_id,detail)
    pitch = Body(rig,'stick_pitch_roll').bind('axis_lever','x',22)
    grip = Body(rig,'stick_roll',parent=pitch).bind('axis_lever','z',-24)
    moulding(grip)
    head(rig,grip)
    levers(rig,grip)
    search_switch(rig,grip)
    column(rig,grip)
    boot = Body(rig,'CanvasBoot')
    flange(rig,boot)
    drape(rig,boot)
    zipper(rig,boot)
    for body in rig.bodies.values():
        body.finish()
    bpy.context.view_layer.update()
    return rig

