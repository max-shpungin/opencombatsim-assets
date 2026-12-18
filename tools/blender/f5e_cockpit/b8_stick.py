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
RECT = {'shell': (0,0,1280,1600), 'duck': (1280,0,576,1600), 'zip': (0,1600,1600,192)}
# sRGB, roughness, metalness. The material of a part is selected by its UV island.
FINISH = {
    'bakelite': ((29,30,33), .52, .02), 'red': ((214,38,26), .32, .02),
    'hard': ((21,22,23), .48, .02), 'seal': ((20,21,22), .78, 0),
    'alloy': ((69,74,78), .44, .63), 'anodized': ((30,32,35), .55, .52),
    'slider': ((88,81,67), .43, .74), 'bore': ((10,10,12), .85, 0),
    'screw': ((101,105,110), .42, .73), 'clamp': ((96,102,107), .4, .76),
    'lever': ((51,55,59), .44, .62), 'grooves': ((210,34,22), .39, .02),
    'welt': ((26,28,32), .85, 0), 'pin': ((56,58,60), .46, .64),
    'ribs': ((24,25,27), .48, .02), 'race': ((22,23,25), .43, .12),
}
for i,key in enumerate(FINISH):
    if i<8:
        RECT[key] = (i*256,1792,256,256)
    elif i<14:
        RECT[key] = (1856,(i-8)*264,192,264)
    else:
        RECT[key] = (1600+(i-14)*224,1600,224,192)
PAD = 24


def texel(tile, u, v):
    x,y,w,h = RECT[tile]
    if tile=='zip':
        u,v = v,1-u
    return ((x+PAD+u*(w-2*PAD))/2048, 1-(y+h-PAD-v*(h-2*PAD))/2048)


def paint(tile, w, h):
    """Continuous moulding unroll, warp/weft, staggered chain and tooth relief."""
    row,col = np.indices((h,w), dtype=np.float32)
    rng = np.random.default_rng(25451)
    # Periodic fine grain with independent roughness, no bright tile perimeter.
    grain = rng.integers(-3,4,size=(4,20))[row.astype(int)%4,col.astype(int)%20]
    if tile in ('shell','bakelite'):
        pattern = rng.integers(-3,4,size=(5,51))
        pattern = np.rint(pattern-pattern.mean(axis=0)).astype(int)
        grain = pattern[row.astype(int)%5,col.astype(int)%51]
    ao = np.ones_like(row)
    if tile == 'shell':
        # Start at the front meridian. Each wrap has a raked top, broad
        # radius corners and a shallow recessed perimeter in the mould.
        arc = (col+.5)/w*128
        z = (1-(row+.5)/h)*160
        s = np.where(arc<64, arc-32, 96-arc)
        dx = abs(s)-(15.6-.025*(z-40))
        dz = np.maximum(42+.045*s-z, z-121-.43*s)
        r = 5.8
        d = np.hypot(np.maximum(0,dx+r),np.maximum(0,dz+r)) + np.minimum(0,np.maximum(dx,dz))-r
        # A straight leading edge behind the search pod. Fade the tooling
        # depth over the outer half millimetre to avoid a reflective outline.
        d = np.where(arc<64,np.maximum(d,-6.5-.088*(z-40)-s),d)
        mask = np.clip(-d*1.6,0,1)
        # Two intersecting dies cut four facets per raised diamond.
        a,b = (col+row)%20, (col-row)%20
        level = np.minimum(np.minimum(a,20-a),np.minimum(b,20-b))/10
        seam = np.exp(-((arc-64)/.15)**2)
        slot = np.clip(6.4-np.minimum(arc,128-arc),0,1)*np.clip(np.minimum(z-94,131-z),0,1)
        wear = np.clip((level-.5)*2,0,1)*mask
        base = np.array([29,30,33])+((10*level-3)*mask+(1-mask)*grain*.44-15*slot+2*seam)[...,None]
        relief = (.245*level-.14)*mask+(1-mask)*grain*.0017+.035*seam
        rough = .52+grain*.005*(1-mask)-.115*wear
        ao -= .35*(1-level)*mask+.45*slot
        metal, density = .02, 9.65
    elif tile == 'duck':
        # Paired twisted thread crossings. Offset the picks on alternate rows.
        warp = np.sin(tau*col/6)
        weft = np.sin(tau*row/4)
        weave = np.rint(3*warp*weft+np.cos(tau*col/3)+np.cos(tau*row/2))
        base = np.array([44,47,52])+(weave*1.4+grain*.45)[...,None]
        relief = weave*.008
        rough,metal,density = .86+weave*.006,0,6
        # Four adjacent quarter panels share the same thread pitch, but
        # each shadow follows its own bias folds and the cuff's overhang.
        v = 4*(1-(row+.5)/h)
        t = v%1
        angle = (np.floor(v)+(col+.5)/w)*pi/2-pi/2
        valley = np.clip(-folds(angle,t)*.38,0,.73)*np.sin(pi*t)
        ao -= np.rint(24*(valley+.43*np.exp(-t*18)+.35*np.exp((t-1)*20)))/24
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
        relief = grain*(.0018 if tile=='bakelite' else .0009)
        rough,density = finish+grain*.004,6
        x,y = ((col+.5)/w-.5)/.45,((row+.5)/h-.5)/.45
        r = np.hypot(x,y)
        if tile in ('screw','pin'):
            if tile=='screw':
                # Phillips drive with tapered flanks and a dished floor.
                u,v = np.maximum(abs(x),abs(y)),np.minimum(abs(x),abs(y))
                cut = np.clip(np.minimum(.76-u,.21-.12*u-v)*13,0,1)
                relief = .20*np.maximum(0,1-r*r)-.38*cut
            else:
                cut = np.exp(-((r-.73)/.085)**2)
                relief = -.14*cut-.09*np.clip((.71-r)*12,0,1)
            ao -= .74*cut
            base *= (1-.68*cut)[...,None]
            density = 26
        elif tile in ('grooves','ribs'):
            count = 20 if tile=='grooves' else 7
            groove = np.clip(1.3-abs((row+.5)/h*count%1-.5)*5,0,1)
            relief = -(.071 if tile=='grooves' else .108)*groove
            density = 5 if tile=='grooves' else 13
            ao -= .33*groove
            base *= (1-.22*groove)[...,None]
        elif tile=='welt':
            stitch = np.exp(-((y+.28)/.1)**2)*np.clip(3-abs(x*12%1-.5)*7,0,1)
            base += (stitch*55)[...,None]
            relief = stitch*.09
    orm = pack_orm_rgb8(ao,rough,ao*0+metal)
    normal = heightfield_to_opengl_normal_rgb8(relief,density)
    if tile == 'shell':
        # Both flanks of a diamond across the right palm insert.
        line = normal[:,3*w//4,1]
        bottom = int(h*(1-52/160))
        assert min(line[bottom-10:bottom+12])<104 and max(line[bottom-10:bottom+12])>151
    return np.clip(base,0,255).astype(np.uint8),orm,normal


def atlas():
    name = 'MS25451 | Phenolic and cotton duck'
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    verify_normal_concavity()
    arrays = [np.zeros((2048,2048,3),np.uint8) for _ in range(3)]
    for tile,(x,y,w,h) in RECT.items():
        if tile=='zip':
            # Place repeating teeth along PNG scanlines. Rotate the tangent
            # vector field with the island, keeping the same physical pitch.
            maps = [np.rot90(m,-1).copy() for m in paint(tile,h-2*PAD,w-2*PAD)]
            normal = maps[2]
            normal[:,:,:2] = np.stack((normal[:,:,1],255-normal[:,:,0]),axis=2)
        else:
            maps = paint(tile,w-2*PAD,h-2*PAD)
        for sheet,src in zip(arrays,maps):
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

    def turn(self, pos, profile, tile, count, axis=Z, caps=False, top=None):
        n = self.rig.res(*count)
        rot = Z.rotation_difference(axis.normalized())
        radial = [rot @ Vector((cos(i*tau/n),sin(i*tau/n),0)) for i in range(n)]
        rows = [[Vector(pos)+r*dirn+z*axis.normalized() for dirn in radial] for r,z in profile]
        rings = self.loft(rows,tile,caps)
        if top:
            self.face(rings[-1],top,smooth=False)
        return rings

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
            for i,(u,v) in zip(points,uv):
                p = self.points[i]
                # Pin evaluated rings, not the control cage. The lip shares
                # the actual corner chords with the cloth at the stitch line.
                course = round(2*v*(len(rows)-1))
                if course<4:
                    z,offset = [(-130.3,3.6),(-126.7,0),(-125.4,.33),(-123.55,-.78)][course]
                    p.xyz = hem(round(u*2*n/repeats),2*n,z,offset)
                    continue
                if p.y<0:
                    t = (p.z+128)/115
                    weight = min(1,max(0,(32-abs(p.x))/18))
                    weight = weight*weight*(3-2*weight)
                    radius = 95-75*t*t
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
            if tile=='duck' and max(uv[i][1] for i in indices)<1.6/(len(rows)-1):
                self.face([points[i] for i in indices],'welt',
                          [(u,uv[i][1]*(len(rows)-1)/1.5) for i,u in zip(indices,us)])
                continue
            if tile=='duck':
                panel = int(sum(uv[i][0] for i in indices)/len(indices))%4
                if max(uv[i][0] for i in indices)-min(uv[i][0] for i in indices)>2:
                    panel = 3 if sum(us)>len(us)*.5 else 0
                coords = [(min(u,1),(panel+(self.points[points[i]].z+131)/118)/4)
                          for i,u in zip(indices,us)]
            else:
                coords = [(min(u,1),uv[i][1]) for i,u in zip(indices,us)]
            self.face([points[i] for i in indices],tile,coords)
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
            # Split the machined shoulders, keeping cylindrical walls smooth.
            bm.normal_update()
            for edge in bm.edges:
                if edge.is_manifold and edge.calc_face_angle()>radians(48):
                    edge.smooth = False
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
# Turned crown in the tilted trim frame. Solve the datum from the highest
# point on the meridian, including the forward rim's contribution to height.
DOME = [(8,-3.8),(11.8,-.75),(11.94,1.65),(12.25,2.15),(12.1,2.78),
        (11.1,3.98),(9.85,5.29),(8.35,6.55),(6.75,7.63),(5.0,8.52),
        (3.1,9.22),(1.6,9.54)]
HUB = BASE+Vector((6,26,SPEC['overall_height_mm']-max(h*TILT.z-r*TILT.y for r,h in DOME)))
BOSS = BASE+Vector((-19.5,29.8,148.5))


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
    mid = ring([BASE+Vector((-7.6,y,z)) for y,z in [(17,146.5),(27,147.7),(37,149.5)]])
    left = last[:n//2+1]+mid
    right = last[n//2:]+last[:1]+mid[::-1]
    for port,loop in ((True,left),(False,right)):
        if port:
            center,axis,start = BOSS,Z,pi/3
            profile = [(10.3,-1.1),(9.2,.03),(7.8,.35)]
        else:
            center,axis,start = HUB,TILT,-2*pi/3
            profile = [(14.3,-9),(14.25,-5.3),(13.25,-3.5)]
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
                (10,18.9,20,19,0,0),(20.5,19,21,20,0,0),(22,19,21,20,0,0),
                (25,19,21,20,0,0),(27.8,19,21,20,0,0),(28.7,19,21,20,0,0),
                (38,a+1.4,b+1,21,0,0),(56,19.6,23,22,0,1),(74,19.4,22,22,0,2),
                (87,19.1,21,21,1,0),(97,19,21,21,12,0),
                (110,19,21,22,15,0),(121,19,21,25,14,3),
                (126,19.5,21,28,8,6),(132,20,21,28,0,8)]
    rows = []
    for j,(z,rx,rear,front,return_mm,wing) in enumerate(stations):
        if not grip.rig.hero and j in (2,5,8,10,13):
            continue
        row = []
        for i in range(n):
            theta = pi/2+i*tau/n
            c,s = cos(theta),sin(theta)
            # Short, almost horizontal palm ledge with a rolled outer edge.
            heel = {20.5: .10,22: .94,25: 1,27.8: .99,28.7: .05}.get(z,0)
            x = c*rx+13.9*heel*max(0,c)**.88
            x -= wing*max(0,-c)**1.55
            y = SLOPE*z+s*(front if s>0 else rear)
            if s>0:
                y -= return_mm*exp(-((rx*c)/11.3)**4)
            y -= (4-6*s)*heel*max(0,c)
            row.append(BASE+Vector((x,y,z)))
        rows.append(row)
    # Bring the rim into the canted turret with a continuous saddle between
    # the two bosses. The higher forward edge keeps the dome facing the pilot.
    for cx,cy,height,rx,ry,rake in [(-4.4,28.1,142.8,25.1,20.4,1.7),
                                    (-5,28.3,146.5,24.7,18,2.1)]:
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
    # Fixed stepped outer rim and inner bearing, independent of the
    # subdivided fillet. The cap climbs 8.24 mm above this rim.
    grip.tag = 'trim race'
    grip.turn(hub,[(13.95,-6.25),(14.4,-5.7),(14.4,-1.1),(14.0,-.65),
                   (13.7,-.65),(13.7,.85),(13.25,1.30),(12.34,1.30),
                   (12.34,.57),(11.72,.36),(12.35,-.15)],'race',(24,16),normal)
    d = rig.res(32,16)
    rings = []
    for r,h in DOME:
        rings.append([hub+h*normal+r*(X*cos(i*tau/d)+normal.cross(X)*sin(i*tau/d))
                      for i in range(d)])
    lower = hat.loft(rings[:5],'hard')
    hat.face(lower[0][::-1],'hard',smooth=False)
    upper = hat.loft(rings[4:],'ribs')
    hat.face(upper[-1],'hard',smooth=False)
    boss = BOSS
    grip.tag = 'release bezel'
    grip.turn(boss,[(8.8,-1),(8.8,.85),(8.45,1.2),(7.65,1.2),(7.65,1.95),
                    (7.35,2.26),(5.55,2.26),(5.55,-.62)],'race',(24,14))
    grip.tag = 'release well'
    grip.turn(boss,[(5.65,-6),(5.65,-.55)],'bore',(16,10),top='bore')
    release = Body(rig,'weapon_release',boss,grip).bind('momentary',sound='pushbutton_momentary',
                                                         travel=-2.6*Z)
    release.turn(boss,[(5.2,-2.4),(5.2,5.8),(4.88,6.31),(4.37,6.48)],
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
    rings = body.loft(sections,tile,True)
    if tile=='red':
        # Unroll only the straight spans on the forward finger contact.
        for j,(a,b) in enumerate(zip(rings,rings[1:])):
            lo,hi = [(row[0]-94.5)/36.5 for row in rows[j:j+2]]
            k = j*len(a)+corners
            body.surface[k] = (body.tag,True,[texel('grooves',u,v)
                                   for u,v in ((0,lo),(1,lo),(1,hi),(0,hi))])


def cheek(grip, side, x, thickness, outline):
    rows = [[BASE+Vector((side*d,y,z)) for y,z in outline] for d in (x,x+thickness)]
    grip.loft(rows[::side],'lever',True)


def levers(rig, grip):
    trigger = Body(rig,'stick_trigger',BASE+Vector((0,48,128)),grip).bind(
        'momentary','x',-8,'pushbutton_momentary','0.0,0.5,1.0')
    blade(trigger,[(94.5,45,4.4,.6),(95,45,5.6,1.65),(96.5,44.5,6.2,2.15),
                   (100,42.9,6.4,2.2),(105,41.7,6.4,2.2),(110,41.4,6.4,2.2),
                   (115,42,6.4,2.3),(120,43.5,6.2,2.45),(125,46,5.8,2.7),
                   (129,48,5.4,2.6),(131,48,4,2)],'red',rig.res(2,1))
    # Moulded knuckles at the mouth of the recess, with a flush cross pin.
    grip.tag = 'throat'
    for side in (-1,1):
        grip.turn(trigger.pivot-Y*1.6,[(4.25,6.4),(4.25,7.65),(3.23,8.75)],
                  'hard',(16,10),side*X,True)
    grip.tag = 'trigger pin'
    grip.turn(trigger.pivot,[(1.48,-8.81),(1.48,8.81)],'race',(12,8),X,True)

    # Folded clevis straps sit either side of an independent flat metal arm.
    pivot = BASE+Vector((0,22.5,-12.5))
    paddle = Body(rig,'pitch_damper_cutoff',pivot,grip).bind(
        'momentary','x',6,'bat_toggle_snap')
    blade(paddle,[(-15.6,22.1,3.7,1.55),(-14.8,22.25,4.3,2),(-9,23.1,4.3,2),
                  (-4,24.1,4.3,1.45),(1,26,5.6,1.4),(15,30.2,5.6,1.4),
                  (16,30.5,4.9,.78)],'lever',1)
    grip.tag = 'clevis'
    for side in (-1,1):
        cheek(grip,side,4.7,3.25,[(10,-18),(23,-18),(26.7,-15),(26.7,-10.5),
                                  (23.5,-7),(18,-5),(10,-5)])
        grip.turn(BASE+Vector((side*7.9,16,-11)),[(2.26,-.3),(2.26,.55),(1.94,.94)],
                  'clamp',(12,8),side*X,top='screw')
    grip.tag = 'cutoff pin'
    grip.turn(pivot,[(1.75,-8.42),(1.75,8.42)],'clamp',(12,8),X,True)
    grip.tag = 'steering seat'
    axis = Vector((.54,.84,-.05)).normalized()
    pos = BASE+Vector((11.2,24.2,35.5))
    grip.turn(pos,[(6.9,-6),(6.9,-.35),(6.44,.26),(6.2,.26),(6.2,.85),(4.77,.85),(4.77,-2)],
              'race',(24,14),axis)
    nws = Body(rig,'nosewheel_steering',pos,grip).bind('momentary',sound='pushbutton_momentary',
                                                        travel=-1.5*axis)
    nws.turn(pos,[(4.4,-1),(4.4,2.2),(4.1,3.15),(3.3,3.6)],
             'hard',(24,12),axis,True)



def search_switch(rig, grip):
    # Sweep the port cheek into a circular pod, then transition to a close
    # rectangular slot. Keep the internal stop below the rocker axle.
    grip.tag = 'thumb shelf'
    hub = BASE+Vector((-24.4,32.8,88))
    n = rig.res(24,12)
    rows = []
    for z,cx,cy,r in [(-30,13,-12,5),(-23,9,-7.5,8.5),(-10,3,-2.5,9.75),
                      (-4,0,0,10.25),(-2.65,0,0,10.25),(-2.65,0,0,9.78),
                      (-1.95,0,0,9.78),(-1.58,0,0,9.45)]:
        rows.append([hub+Vector((cx+r*cos(tau*i/n),cy+r*sin(tau*i/n),z)) for i in range(n)])
    for z in (-1.58,-3):
        slot = []
        for i in range(n):
            # One corner per quadrant, other points are collinear on the flats.
            q,k = divmod(i,n//4)
            f = k/(n//4)
            u,v = (1,min(1,1.5*f)) if f<=.66667 else (3*(1-f),1)
            if q%2:
                u,v = min(1,3*f),min(1,1.5*(1-f))
            slot.append(hub+Vector(((1 if q in (0,3) else -1)*4.96*u,
                                    (1 if q<2 else -1)*7.59*v,z)))
        rows.append(slot)
    socket = grip.loft(rows,'race')
    grip.face(socket[-1],'bore',smooth=False)
    rocker = Body(rig,'radar_search',hub,grip).bind('toggle_3pos','x',26,'bat_toggle_snap','0.0,0.5,1.0')
    # Fine parallel flutes, flat ends and a flush recessed spindle.
    teeth = rig.res(17,13)
    sector = [(-1.55+3.1*i/(teeth*2),7.32 if i%2 else 7.1) for i in range(2*teeth+1)]
    sector.extend((a,7.1) for a in (1.95,2.55,pi,3.73,4.33))
    rings = []
    for x,rim in ((-4.73,.24),(-4.51,0),(4.51,0),(4.73,.24)):
        rings.append([hub+Vector((x,sin(a)*(r-rim),cos(a)*(r-rim))) for a,r in reversed(sector)])
    start = len(rocker.surface)+len(sector)
    rocker.loft(rings,'hard',True)
    # Split the transverse lands at every crest so opposing slopes do
    # not cancel when the viewer averages their shared vertex normals.
    for k in range(start,start+len(sector)):
        tag,_,uv = rocker.surface[k]
        rocker.surface[k] = (tag,False,uv)
    rocker.turn(hub,[(1.38,4.66),(1.38,4.88)],'lever',(14,10),-X,top='pin')


def column(rig, grip):
    # A spherical journal inside a fixed rubber wiper avoids moving the cloth
    # off the floor, even at combined pitch and roll limits.
    grip.tag = 'journal'
    grip.turn(Vector(),[(17.6*cos(a),17.6*sin(a)) for a in (-.86,-.36,.08,.46,.82)],
              'seal',(24,14),caps=True)
    grip.tag = 'tube'
    n = rig.res(20,14)
    def centre(t):
        return Vector((0,BASE.y*(.5-.5*cos(pi*t)),10+86*t))
    rows = []
    for i in range(rig.res(8,6)):
        t = i/(rig.res(8,6)-1)
        axis = (centre(t+.001)-centre(t-.001)).normalized()
        rows.append([centre(t)+12.45*(X*cos(tau*k/n)+axis.cross(X)*sin(tau*k/n)) for k in range(n)])
    grip.loft(rows,'anodized')
    grip.tag = 'adapter'
    r = SPEC['adapter_collar_diameter_mm']/2
    grip.turn(BASE,[(12.3,-19.5),(r,-18.3),(r,-3),(16.2,-2.5),(16.2,-1),
                    (14.7,.25),(12,.25)],'lever',(24,14),caps=True)
    grip.turn(BASE,[(r,-17.5),(16,-16.9),(16,-13.1),(r,-12.6)],'clamp',(24,14))


def hem(index,count,z,offset):
    """From aft centre towards starboard. The four corners share a 15 mm
    radius and use the same chords on the flange and the evaluated skirt."""
    quarter = count//4
    q,k = divmod(index%count,quarter)
    if q%2:
        k = quarter-k
    straight = (quarter+1)//3
    if k<=straight:
        x,y = 52*k/straight,95+offset
    elif k>=quarter-straight:
        x,y = 67+offset,80*(quarter-k)/straight
    else:
        a = pi/2*(k-straight)/(quarter-2*straight)
        x,y = 52+(15+offset)*sin(a),80+(15+offset)*cos(a)
    return (x if q<2 else -x,y if q in (1,2) else -y,z)


def flange(rig, boot):
    boot.tag = 'flange'
    # Omit collinear points on the long straight lands of the metal frame.
    n = rig.res(48,32)
    q = n//4
    s = (q+1)//3
    rows = [[hem(i,n,z,d) for i in range(n) if s<=i%q<=q-s]
            for z,d in [(-133,14),(-128.4,14),(-127,12.6),(-127,1),
                        (-126.7,.7),(-126.7,0),(-130.5,0)]]
    rings = boot.loft(rows,'alloy')
    boot.face(rings[0][::-1],'alloy',smooth=False)
    boot.face(rings[-1],'bore',smooth=False)
    boot.tag = 'pan head'
    for side in (-1,1):
        for x,y in [(side*(71 if abs(j)>80 else 74),j) for j in (-90,-32,32,90)]+[(side*35,j) for j in (-102,102)]:
            pan = [(4.85,-.25),(4.85,.46),(3.63,.46),(3.58,1.44),(3.0,2.04)]
            if rig.hero:
                pan.append((2.46,2.25))
            boot.turn((x,y,-127),pan,'clamp',(16,12),top='screw')
    boot.tag = 'cuff'
    boot.turn(Vector(),[(22.5,-17.4),(24.4,-15),(24.2,-11.5),(21.6,-10),(21,-6),
                        (21,-2),(20.2,2),(19.7,3),(18.8,3.4),
                        (17.2,3.4),(17,2),(17,-3)],'seal',(24,14))
    boot.turn(Vector(),[(20.8,-6.5),(21.95,-6.2),(21.95,-2.6),(20.9,-2.4)],
              'clamp',(24,14))


def folds(a,t):
    phase = 1.25*np.sin(3.8*t+.8)+.9*t
    return (1.12*np.sin(7*a+phase)+.71*np.sin(10*a-4*t)+.63*np.cos(4*a+6*t)
            +.84*np.sin(5*a-9*t+np.sin(a*3)))


def drape(rig, boot):
    """A softly gathered, square-cut duck skirt. Bias folds fan toward the
    corners from the cuff. Reserve the aft meridian for the zipper chain."""
    boot.tag = 'drape'
    n = rig.res(24,16)
    rows = []
    for j,(z,w,d,billow,power) in enumerate([
            (-130,70,98,0,.36),(-125,67,95,0,.36),(-117,67,95,4,.42),
            (-103,68,94,11,.52),(-88,67,88,13,.61),(-72,60,78,12,.68),
            (-57,51,66,11,.76),(-44,43,54,10,.83),(-31,35,39,6,.9),
            (-22,26,28,3,.98),(-17,21,22,.5,1),(-13,20,20,0,1)]):
        if not rig.hero and j in (4,6,8):
            continue
        t = (z+128)/115
        ring = []
        for i in range(n):
            a = i*tau/n-pi/2
            ca,sa = cos(a),sin(a)
            def shape(u):
                return u*max(.00001,abs(u))**(power-1)
            fold = folds(a,t)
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
        for off,relief in ((-9,.96),(-8,1.25),(-2.9,1.34),(-2.3,1.88),(0,2),
                           (2.3,1.88),(2.9,1.34),(8,1.25),(9,.96)):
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
