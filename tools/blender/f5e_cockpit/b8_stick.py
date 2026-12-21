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


def paint(tile, w, h, installed=False):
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
        if installed:
            # The F-2 tool has a real stepped seat around each checkered
            # patch. Reserve an unbroken strip of diamonds up to the
            # rebate and a wider area for the polished back of the grip.
            mask = (arc<40).astype(float)
            seam = np.exp(-((arc-112)/.15)**2)
            slot = np.clip(6.4-abs(arc-48),0,1)*np.clip(np.minimum(z-94,131-z),0,1)
            crest = np.maximum(0, level-.58)
            body = .53*grain+3*seam-12*slot
            base = np.array([29,29,31])+np.where(mask,10+9*level+21*crest,body)[...,None]
            relief = np.where(mask,.29*level,grain*.0016+.038*seam)
            rough = np.where(mask,.42-.12*level,.335+.006*grain+.09*slot)
            ao = np.where(mask,.46+.53*level,1-.42*slot)
            # Wear stays on the high facets. Leave the short exposed
            # runs above and below the palm and the moulded grooves dull.
            hand=np.clip(1.-((z-79.)/42.)**2,0.,1.)
            rough+=np.where(mask,.056-.024*np.round(crest*6*hand),
                             .077-.023*np.round(hand*4))
    elif tile == 'duck':
        # Paired twisted thread crossings. Offset the picks on alternate rows.
        warp = np.sin(tau*col/6)
        weft = np.sin(tau*row/4)
        weave = np.rint(3*warp*weft+np.cos(tau*col/3)+np.cos(tau*row/2))
        base = np.array([44,47,52])+(weave*1.4+grain*.45)[...,None]
        relief = weave*.008
        rough,metal,density = .86+weave*.006,0,6
        if installed:
            base -= np.array([8,9,10])
            rough -= .14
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
        if installed and tile in ('hard','race','bakelite','red','lever','ribs'):
            rough -= .185 if tile=='bakelite' else .11
            if tile=='bakelite':
                base=np.array([29,29,31])+(grain*.53)[...,None]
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
        elif installed and tile=='slider':
            # Pressed slider, bridge and pull. Retain the owner's dark
            # brass tone, with clean exposed edges and rubbed shoulders.
            rim=np.clip(1-abs(r-.86)*13,0.,1.)
            edge=np.clip(1-abs(abs(y)-.54)*6,0.,1.)
            burnish=np.maximum(.83*edge,rim)
            relief+=.029*rim+.009*edge
            rough+=.039-.142*burnish
            base+=(np.rint(22*burnish)-4)[...,None]
            ao-=.19*np.clip((r-.93)*4,0,1)
        elif installed and tile=='lever':
            # Turned shank between the gaiter and the semicircular
            # rocker. v=1/3 is the fillet under the wider shoulder.
            shoulder=np.clip(1-abs(y-.37)*7,0,1)
            contact=np.clip((abs(y)-.84)*4,0,1)
            grain=np.rint(1.21*np.sin(tau*row/7.2))
            rough+=.043+.014*grain-.109*shoulder
            ao-=.37*contact+.15*np.clip(1-abs(y-.74)*6,0.,1.)
            base+=np.rint(5+grain+18*shoulder)[...,None]
            relief+=.018*shoulder+.003*grain
        elif tile in ('grooves','ribs'):
            count = 20 if tile=='grooves' else 9 if installed else 7
            groove = np.clip(1.3-abs((row+.5)/h*count%1-.5)*5,0,1)
            relief = -(.071 if tile=='grooves' else .142 if installed else .108)*groove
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
        line = normal[:,round(w*20/128) if installed else 3*w//4,1]
        bottom = int(h*(1-52/160))
        assert min(line[bottom-10:bottom+12])<104 and max(line[bottom-10:bottom+12])>151
    return np.clip(base,0,255).astype(np.uint8),orm,normal


def atlas(installed=False, *, panel_charts=None):
    name = 'MS25451 | Phenolic and cotton duck'
    if name in bpy.data.materials:
        assert panel_charts is None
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
            maps = paint(tile,w-2*PAD,h-2*PAD,installed)
        for sheet,src in zip(arrays,maps):
            sheet[y:y+h,x:x+w] = np.pad(src,((PAD,PAD),(PAD,PAD),(0,0)),mode='edge')
    if panel_charts is not None:
        # The installed grip's checkering uses only part of the original
        # unroll. Verify chart separation on the exported index buffers.
        assert installed
        panel_charts(arrays)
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
        if tile=='shell' and self.rig.installed and not self.rig.hero:
            from .f2_grip import checkering
            checkering(self,mesh,mapping,uv,points,2*n,2*(len(rows)-1))
            bpy.data.objects.remove(cage,do_unlink=True)
            bpy.data.meshes.remove(mesh)
            return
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
            installed_boot=self.name=='CanvasBoot' and rig.installed
            if installed_boot:
                from . import hardware_finish
                mesh.materials.append(hardware_finish.get())
            for f,(tag,smooth,coords) in zip(mesh.polygons,self.surface):
                f.use_smooth = smooth
                if installed_boot and tag=='pan head':
                    f.material_index=1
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
            if self.name=='stick_roll':
                blend_search_fillet(self,mesh)
            if hasattr(self,'rib_normals'):
                normals = []
                for f in mesh.polygons:
                    for i in f.loop_indices:
                        v = mesh.loops[i].vertex_index
                        if f.use_smooth and v in self.rib_normals:
                            assert (mesh.vertices[v].co*1000-(self.points[v]-self.pivot)).length<.0001
                            normals.append(self.rib_normals[v])
                        else:
                            normals.append((0,0,0))
                mesh.normals_split_custom_set(normals)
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
                if rig.installed:
                    for axis,value in zip('xyz',obj['ocs_travel_m']):
                        obj['ocs_press_'+axis+'_m'] = value
            if self.name=='radar_search':
                obj['ocs_positions'] = 'DM,Resume Search,DG'
            if rig.installed and self.name in ('trim_pitch','trim_roll'):
                obj['ocs_spring_rest'] = .5
            if rig.installed and self.name=='stick_trigger':
                obj['ocs_stops'] = stops
                obj['ocs_legend'] = 'Released,Stage 1,Stage 2'
            if self.name=='stick_trigger' and rig.seat==1:
                obj['ocs_inoperative'] = True  # F-5F rear trigger, Fig 1-54 text.
                if rig.installed:
                    obj['ocs_trigger_status'] = 'INOPERATIVE'


class Stick:
    def __init__(self, parent, seat_id, detail, installed=False):
        if seat_id not in (0,1) or detail not in ('hero','assembly'):
            raise ValueError('Expected seat 0 or 1 and hero or assembly detail')
        self.hero = detail=='hero'
        self.seat = seat_id
        self.suffix = ('Front','Rear')[seat_id]
        self.bodies = {}
        self.installed = installed
        self.material = atlas(installed)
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
            if grip.rig.installed:
                # The two shoulders under the top lobe have a pronounced
                # return toward the hand (07 and owner 28). Preserve the
                # central throat and hinge under the red blade.
                if z>=97:
                    x += {97:1.5,121:4.65,126:3.6}.get(z,0.)*max(0,-c)**1.45
                    y += {97:1.7,121:1.45,126:.33}.get(z,0.)*max(0,-s)
                # Right handed die, thenar relief and a short palm rest.
                back = max(0,-s)
                u = exp(-((z-65)/30)**2)
                x += u*(1.38+.83*c)*back-.82*max(0,-c)*u
                y += (2.6*exp(-((z-102)/18)**2)-2.1*u)*back**1.3
                y -= (1.8+3.3*back)*heel*max(c,0)
                x += .9*heel*max(0,c)
                if z in (56,87):
                    # Flare out behind the thumb pod. Its footing grows
                    # out of the palm instead of meeting it at a point.
                    x -= 1.95*max(0,-c)**2.1*max(0,.89+s)
                # The right palm flange is a thin turned-down shelf, and the
                # opposite finger fits the concavity below the release.
                if z in (22,27.8,28.7):
                    y-=1.2*max(c,0.)
                if z in (121,126,132):
                    x-=max(0,c)**1.5*{121:2.1,126:1.55,132:.42}[z]
                    y+={121:2.9,126:2.7,132:1.0}[z]*max(0,-s)**1.5
                if z in (56,87,97):
                    y-=max(0,-s)**1.4*{56:1.3,87:-.75,97:-1.2}[z]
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
            # F-2 Fig 1-28. A broad level shelf, with a tighter rolled
            # lip under the left shoulder. Both sockets keep their axes.
            u,v,h=cx+rx*c,cy+ry*s,height+rake*s*(1+c)+3*max(0,c)
            if grip.rig.installed:
                shoulder=max(0,min(1,(-c+.37)/.94))
                h+=shoulder*((145.55 if height<145 else 147.43)-h)
                u-=max(-c,0)*(2.15 if height<145 else 1.23)
                v+=shoulder*(1.35*s+.68)
            row.append(BASE+Vector((u,v,h)))
        rows.append(row)
    grip.subdivide(rows,'shell')
    if grip.rig.installed:
        # Two shallow skin fasteners in the backstrap follow the actual
        # canted wall. Seat each by casting against the finished shell.
        shell = BVHTree.FromPolygons(grip.points,grip.faces)
        grip.tag = 'backstrap heads'
        for x,z,r in ((2.4,118,2.24),(1.1,132,2.05)):
            p,normal,_,_ = shell.ray_cast(BASE+Vector((x,-36,z)),Y)
            normal = normal if normal.y<0 else -normal
            grip.turn(p,[(r,-.69),(r*.92,.17)],'race',(12,8),normal,top='pin')


def ribbed_cap(hat,profile,hub,axis,shoulder):
    """Turn the ribbed dome down to its 1.9 mm pip.

    Keep every meridian station, the 28-point bearing rim and the
    original rib spacing. Bound the chord error even at the tip.
    """
    from .switch_hardware import turned
    # The edge of each circular groove follows the local chords.
    # Keep 28 sides for the three outside courses and reduce in
    # stages toward the pip to limit faceting when seen head-on.
    count = [28,28,28,24,24,20,20,16,12]
    sections = [(n,r,z) for n,(r,z) in zip(count,profile,strict=True)]
    assert max(r*(1-cos(pi/n)) for n,r,z in sections)<.077
    points,faces,_ = turned(sections)
    other = axis.cross(X)
    # Duplicate the hard/ribbed shoulder exactly at the mapping seam.
    assert len(shoulder)==count[0]
    ids = hat.ring(hat.points[i] for i in shoulder)
    ids += hat.ring(hub+x*X+y*other+z*axis for x,y,z in points[count[0]:])
    # Interpolating unequal chords biases the reflected highlight to one
    # side at each change in count. Use the same lathe normal all round.
    slopes = [Vector((z1-z0,r0-r1)).normalized()
              for (r0,z0),(r1,z1) in zip(profile,profile[1:])]
    hat.rib_normals = {}
    chart = []
    for j,n in enumerate(count):
        radial,axial = (slopes[max(0,j-1)]+slopes[min(j,len(slopes)-1)]).normalized()
        for i in range(n):
            a = tau*i/n
            q = radial*(X*cos(a)+other*sin(a))+axis*axial
            hat.rib_normals[ids[len(chart)]] = q.normalized()
            chart.append((i/n,j/(len(count)-1)))
    for f in faces:
        uv = [chart[i] for i in f]
        if max(u for u,v in uv)-min(u for u,v in uv)>.5:
            uv = [(u or 1.,v) for u,v in uv]
        hat.face([ids[i] for i in f],'ribs',uv)
    return ids[-count[-1]:]


def head(rig, grip):
    normal,hub = TILT,HUB
    # Spherical lower race stays seated as both gimbals tilt.
    pitch = Body(rig,'trim_pitch',hub,grip).bind('axis_lever','x',14)
    hat = Body(rig,'trim_roll',hub,pitch).bind('axis_lever','z',-14)
    # Fixed stepped outer rim and inner bearing, independent of the
    # subdivided fillet. The cap climbs 8.24 mm above this rim.
    grip.tag = 'trim race'
    race = [(13.95,-6.25),(14.4,-5.7),(14.4,-1.1),(14.0,-.65),
            (13.7,-.65),(13.7,.85),(13.25,1.30),(12.34,1.30),
            (12.34,.57),(11.72,.36),(12.35,-.15)]
    if rig.installed:
        race = [(14.37,-6.1),race[2],*race[4:]]
    grip.turn(hub,race,'race',(24,28 if rig.installed else 16),normal)
    d = rig.res(32,28 if rig.installed else 16)
    rings = []
    dome = DOME
    if rig.installed:
        # Small raised central pip. Preserve the envelope and bearing of
        # the existing tilted crown at the highest point on its meridian.
        dome = [*DOME[:5],(11.05,3.55),(9.75,4.91),(8.12,6.19),
                (6.75,7.63),(5,8.52),(3.1,9.18),(1.65,9.89),(.95,10.25)]
    tapered = rig.installed and not rig.hero
    for r,h in (dome[:5] if tapered else dome):
        rings.append([hub+h*normal+r*(X*cos(i*tau/d)+normal.cross(X)*sin(i*tau/d))
                      for i in range(d)])
    lower = hat.loft(rings[:5],'hard')
    hat.face(lower[0][::-1],'hard',smooth=False)
    cap = ribbed_cap(hat,dome[4:],hub,normal,lower[-1]) if tapered else hat.loft(rings[4:],'ribs')[-1]
    hat.face(cap,'hard',smooth=False)
    boss = BOSS
    grip.tag = 'release bezel'
    grip.turn(boss,[(8.8,-1),(8.8,.85),(8.45,1.2),(7.65,1.2),(7.65,1.95),
                    (7.35,2.26),(5.55,2.26),(5.55,-.62)],'slider' if rig.installed else 'race',
              (24,20 if rig.installed else 14))
    grip.tag = 'release well'
    grip.turn(boss,[(5.65,-6),(5.65,-.55)],'bore',(16,10),top='bore')
    release = Body(rig,'weapon_release',boss,grip).bind('momentary',sound='pushbutton_momentary',
                                                         travel=-2.6*Z)
    raised = .84 if rig.installed else 0
    release.turn(boss,[(5.2,-2.4),(5.2,5.8+raised),(4.88,6.31+raised),(4.37,6.48+raised)],
                 'red',(20,20 if rig.installed else 14),caps=True)


def blade(body, rows, tile, corners):
    """Cross sections of a blade, with rounded short ends and rolled edges."""
    sections = []
    for z,y,width,depth in rows:
        r = min(depth*.87,width*.8)
        if tile=='red' and body.rig.installed and z<125:
            r=min(r,1.16+1.14*max(0.,(z-113.)/12.))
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


def cutoff_housing(grip, pivot):
    # The enclosed switch case spans the saddle behind the blade. Its
    # clipped corners fit inside the adapter at the back and between the ears.
    grip.tag = 'switch case'
    section = [(-6.9,-6.2),(6.9,-6.2),(8.1,-5),(8.1,5.6),
               (6.9,6.8),(-6.9,6.8),(-8.1,5.6),(-8.1,-5)]
    grip.loft([[pivot+Vector((x,y,z)) for x,z in section]
               for y in (-3,-11.5)],'anodized',True)
    grip.tag = 'clevis'
    n = grip.rig.res(8,6)
    for side in (-1,1):
        rows = []
        for x,r in ((4.65,4.49),(7.88,4.49),(8.28,4.09)):
            outline = [(-7,-r)]
            outline.extend((r*sin(pi*i/n),-r*cos(pi*i/n)) for i in range(n+1))
            outline.append((-7,r))
            rows.append([pivot+Vector((side*x,y,z)) for y,z in outline])
        grip.loft(rows[::side],'lever',True)
        grip.turn(pivot-4.88*Y,[(1.94,8.11),(1.94,8.33)],
                  'clamp',(12,8),side*X,top='screw')
    grip.tag = 'cutoff pin'
    grip.turn(pivot,[(1.75,-8.32),(1.75,8.32)],'clamp',(12,8),X,True)


def lower_ear(grip,pos,axis):
    """Lower port half-round, Dash-34 Fig 1-28 and owner 24 and 26.

    The barrel turns into the heel below the rocker. The outer land seats
    the plunger on its existing angled axis. The final short lip belongs
    to the shell and makes contact through the whole 1.5 mm press.
    """
    grip.tag='steering cheek'
    u=Vector((axis.y,-axis.x,0)).normalized()
    v=axis.cross(u)
    rows=[]
    for x,y,z,r,k in [(-18.28,-15.63,31.7,2.3,0.),(-18.78,-14.52,31.7,5.74,.015),
                      (-19.28,-12.05,31.83,8.08,.02),(-19.47,-8.05,31.99,9.25,.055),
                      (-20.1,3.4,32.33,9.42,.18),(-20.7,12.35,32.86,8.57,.65)]:
        center=BASE+Vector((x,y,z))
        side=X.lerp(u,k).normalized()
        up=(-Z).lerp(v,k).normalized()
        rows.append([center+r*(side*cos(tau*i/14)+up*sin(tau*i/14)) for i in range(14)])
    for t,r in ((-1.55,7.82),(-.76,7.38),(-.76,6.52)):
        rows.append([pos+t*axis+r*(u*cos(tau*i/14)+v*sin(tau*i/14)) for i in range(14)])
    rings=grip.loft(rows,'bakelite')
    grip.face(rings[0][::-1],'bakelite',smooth=False)
    # A countersunk keeper sits in the inboard shoulder of the switch.
    # Ray-seat the head on the rounded cheek before closing the well.
    land=BVHTree.FromPolygons(grip.points,[f for f,row in zip(grip.faces,grip.surface)
                                         if row[0]=='steering cheek'])
    point,n,_,_=land.ray_cast(pos+6.22*u-5.62*v+9*axis,-axis)
    assert point is not None
    grip.tag='steering keeper'
    grip.turn(point,[(1.63,-1.55),(1.58,.32)],'pin',(12,10),n if n.dot(axis)>0 else -n,top='screw')
    grip.tag='shell'
    # The fixed rubber lip spans the clearance around the moving stem.
    grip.turn(pos,[(5.4,-.36),(4.16,-.26)],'seal',(20,16),axis)


def trigger_guides(grip):
    """Close both cheeks alongside the blade, leaving the pivot exposed.

    The blade is recessed for most of its depth. The hard stop sits
    below its heel. Heights and returns are fitted to the B-8 profile
    and the front-quarter macro supplied for the two-seat build.
    """
    grip.tag='trigger cheeks'
    for s in (-1,1):
        rows=[]
        for h,rear,front,inside,width in (
                (91.,27.3,30.15,7.98,9.69),(93.7,27.72,35.3,8.09,10.26),
                (97.,27.16,36.86,8.07,10.86),(104.,27.56,37.62,7.96,11.17),
                (112.,29.1,39.82,7.69,11.93),(120.,33.8,43.51,7.19,13.),
                (125.,37.7,47.36,6.91,13.57),(130.,39.7,48.84,6.68,12.52),
                (136.,40.2,46.14,6.62,10.75)):
            rows.append([BASE+Vector((s*x,y,h)) for x,y in (
                (inside,rear),(inside,front-.69),(inside+.62,front),
                (inside+.99,front-.16),(width,front-.67*(front-rear)),
                (width+.11,rear))])
        if s>0:
            rows=[row[::-1] for row in rows]
        grip.loft(rows,'bakelite',closed=False)
    # Lower crosspiece is flush with the shell at the rear of the slot.
    rows=[]
    for u in (-8.5,8.5):
        rows.append([BASE+Vector((u,y,z)) for y,z in ((28.4,89.7),
               (34.54,90.65),(36.72,91.72),(37.03,93.08),
               (36.6,93.94),(28.4,93.94))])
    grip.loft(rows,'race',caps=True)


def levers(rig, grip):
    trigger = Body(rig,'stick_trigger',BASE+Vector((0,48,128)),grip).bind(
        'momentary','x',-8,'pushbutton_momentary','0.0,0.5,1.0')
    if rig.installed:
        # The lip projects furthest at the bottom. Resolve the entire
        # return behind it, including the narrow throat at full squeeze.
        blade(trigger,[(94.5,45.9,5.69,.63),(94.97,42.3,7.1,5.49),
                       (96.48,42.47,7.48,6.18),(100,40.89,7.53,4.93),
                       (105,40.03,7.31,4.14),(110,40.36,7.19,3.27),
                       (115,41.69,6.84,2.77),(120,43.56,6.41,2.5),
                       (125,46,5.8,2.7),(129,48,5.4,2.6),(131,48,4,2)],'red',rig.res(2,1))
        trigger_guides(grip)
    else:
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

    pivot = BASE+Vector((0,22.5,-12.5))
    paddle = Body(rig,'pitch_damper_cutoff',pivot,grip).bind(
        'momentary','x',6,'bat_toggle_snap')
    blade(paddle,[(-15.6,22.1,3.7,1.55),(-14.8,22.25,4.3,2),(-9,23.1,4.3,2),
                  (-4,24.1,4.3,1.45),(1,26,5.6,1.4),(15,30.2,5.6,1.4),
                  (16,30.5,4.9,.78)],'lever',1)
    cutoff_housing(grip,pivot)
    grip.tag = 'steering seat'
    axis = Vector((.54,.84,-.05)).normalized()
    if rig.installed:
        pos=BASE+Vector((-20.55,25.25,33.12))
        lower_ear(grip,pos,axis)
        grip.tag='steering seat'
        profile=[(6.9,-1.04),(6.9,-.35),(6.44,.26),(6.2,.26),
                 (6.2,.85),(4.77,.85),(4.77,-.52)]
    else:
        pos = BASE+Vector((11.2,24.2,35.5))
        profile=[(6.9,-6),(6.9,-.35),(6.44,.26),(6.2,.26),(6.2,.85),(4.77,.85),(4.77,-2)]
    grip.turn(pos,profile,'slider' if rig.installed else 'race',(24,20 if rig.installed else 14),axis)
    nws = Body(rig,'nosewheel_steering',pos,grip).bind('momentary',sound='pushbutton_momentary',
                                                        travel=-1.5*axis)
    rim = .82 if rig.installed else 0
    nws.turn(pos,[(4.4,-1),(4.4,2.2+rim),(4.1,3.15+rim),(3.3,3.6+rim)],
             'red' if rig.installed else 'hard',(24,20 if rig.installed else 12),axis,True)



def blend_search_fillet(grip, mesh):
    """Match the fairing's shading to the moulding at the feathered edge."""
    from mathutils.geometry import barycentric_transform
    tags = {i:info[0] for f,info in zip(grip.faces,grip.surface) for i in f}
    mesh.calc_loop_triangles()
    shell = [tuple(t.vertices) for t in mesh.loop_triangles if tags[t.vertices[0]]=='shell']
    tree = BVHTree.FromPolygons(grip.points,shell,all_triangles=True)
    incident = {}
    if grip.rig.installed:
        for tri in mesh.loop_triangles:
            for i in tri.vertices:
                if tags[i]=='thumb shelf':
                    incident.setdefault(i,[]).append(tri.normal.copy())
    # A zero entry keeps Blender's original split normal everywhere else.
    normals = [(0,0,0)]*len(mesh.loops)
    for loop in mesh.loops:
        i = loop.vertex_index
        p = grip.points[i]
        if tags[i]!='thumb shelf' or p.z>BASE.z+79:
            continue
        q,normal,face,_ = tree.find_nearest(p)
        distance = (p-q).dot(normal)
        t = min(1,max(0,(distance-.24)/4.6))
        if t<1:
            tri = shell[face]
            smooth = barycentric_transform(q,*(grip.points[k] for k in tri),
                                           *(mesh.vertices[k].normal for k in tri))
            if not grip.rig.installed:
                normals[loop.index] = smooth.lerp(mesh.vertices[i].normal,t*t*(3-2*t)).normalized()
                continue
            # A near point may lie on the inner return of the shelf.
            # Borrow the shell normal only across the tangential seam.
            # All faces meeting the vertex must agree on the facing side.
            smooth.normalize()
            facing = min(n.dot(smooth) for n in incident[i])
            if facing>.18:
                k = min((facing-.18)/.58,1)
                w = (1-t*t*(3-2*t))*k*k*(3-2*k)
                corner = mesh.corner_normals[loop.index].vector
                normals[loop.index] = corner.lerp(smooth,w).normalized()
    mesh.normals_split_custom_set(normals)


def search_switch(rig, grip):
    # The port fairing starts inside the moulding, nearly tangent to the
    # barrel. Progressively accelerate the sweep towards the circular land.
    grip.tag = 'thumb shelf'
    hub_shift=(1.04,-2.46) if rig.installed else (0.,0.)
    hub = BASE+Vector((-24.4+hub_shift[0],32.8+hub_shift[1],86.75))
    n = rig.res(20,12)
    rows = []
    barrel = BVHTree.FromPolygons(grip.points,[f for f,info in zip(grip.faces,grip.surface)
                                              if info[0]=='shell'])
    for x,y,z,r in [(-8,15,50,5.9),(-9.1,18.6,55,6.9),(-10.6,20.8,61,7.72),
                    (-13.6,23.1,66,8.4),(-19.3,27.6,73,9.43),(-23,30.7,79,10),
                    (-24.4,32.8,83.4,10.25),(-24.4,32.8,84.5,10.25),
                    (-24.4,32.8,84.5,9.68),(-24.4,32.8,85.22,9.68),
                    (-24.4,32.8,85.5,9.34)]:
        weight=max(0.,min(1.,(z-50)/26.))
        if rig.installed:
            x+=weight*hub_shift[0]
            y+=weight*hub_shift[1]
            if 61<=z<=79:
                # Taper from a wide base to the switch race.
                r+=1.25*max(0,1.-abs(z-68.)/13.)
        row = []
        for i in range(n):
            p = BASE+Vector((x+r*cos(tau*i/n),y+r*sin(tau*i/n),z))
            if z<=79 or (rig.installed and z==83.4):
                # Ease the lower land tangentially into the evaluated cheek.
                # Roll the last fraction of a millimetre under the skin.
                center = BASE+Vector((0,SLOPE*z,z))
                ray = (p-center).normalized()
                skin = barrel.ray_cast(center,ray)[0]
                d = (p-skin).dot(ray)
                if d<6:
                    offset = max(d+6,0)**2/24-.42+min(0,d+6)
                    p = skin+ray*offset
                if rig.installed:
                    # The inboard wall flows into the palm below the
                    # raised race. Build a continuous web under the
                    # inside corner instead of a narrow, bright slit.
                    cosine = -ray.dot(Vector((cos(tau*i/n),sin(tau*i/n),0)))
                    facing = max(0,min(1,(cosine-.28)/.57))
                    margin = 1-max(0,min(1,(d-2)/4))
                    land = -.72 if z<=79 else -.36
                    gap = max(0,(p-skin).dot(ray)-land)
                    p -= ray*(facing*facing*(3-2*facing)*margin*gap)
            row.append(p)
        if rig.installed:
            # The thumb face rises toward the palm. The switch still
            # rocks around the transverse spindle on its flat centre seal.
            depth=max(0.,min(1.,(z-62.)/17.))
            for p in row:
                p.z+=depth*(.32*(p.x-hub.x)-.81)
        rows.append(row)
    grip.loft(rows[:8],'bakelite')
    deck = grip.loft(rows[7:],'race')
    grip.face(deck[-1],'race',smooth=False)

    # The central rubber gland closes around the moving stem. Its crown is
    # the only bearing surface, half a millimetre above the toggle pivot.
    grip.tag = 'search seal'
    grip.turn(hub,[(4.2,-3.68 if rig.installed else -1.36),(4.2,-.68),(3.16,.31),(2.53,.5)],
              'seal',(16,10),top='seal')
    rocker = Body(rig,'radar_search',hub,grip).bind('toggle_3pos','x',26,'bat_toggle_snap','0.0,0.5,1.0')
    rocker.tag = 'search stem'
    stem = [(1.6,-.72),(1.6,2.36)]
    if rig.installed:
        # A positive shoulder continues into the half-round rocker.
        # The two pieces are rigid right through the detent stroke.
        stem = [(1.6,-.72),(1.6,1.63),(2.21,2.21),(2.21,4.73)]
    rocker.turn(hub,stem,'lever',(12,8))
    rocker.tag = 'search cap'
    # Only the upper semicircle is fluted. The closing chord forms the
    # entire flat underside, 1.72 mm above the gland in neutral.
    foot = hub+(3.89 if rig.installed else 2.22)*Z
    teeth = rig.res(13,10)
    flute = ((.17,6.98),(.83,6.98),(1,6.8)) if rig.hero else ((.5,6.98),(1,6.8))
    if rig.installed:
        teeth = 8
        flute = ((.19,7.18),(.81,7.18),(1,6.78))
    sector = [(-pi/2,6.8)]
    for i in range(teeth):
        sector.extend((-pi/2+pi*(i+t)/teeth,r) for t,r in flute)
    rings = []
    for x,rim in ((-5.2,.2),(-5,0),(5,0),(5.2,.2)):
        rings.append([foot+Vector((x,sin(a)*(r-rim),cos(a)*(r-rim)+(.32*x if rig.installed else 0))) for a,r in reversed(sector)])
    start = len(rocker.surface)+len(sector)
    rocker.loft(rings,'hard',True)
    for k in range(start,start+len(sector)):
        tag,_,uv = rocker.surface[k]
        rocker.surface[k] = (tag,False,uv)
    rocker.turn(foot+(1.18 if rig.installed else 2.8)*Z,[(.98,5.12),(.98,5.22)],'hard',(12,8),-X,top='pin')


def band(body, origin, radius, height):
    """Rolled stainless edges and a tangential screw housing on the right."""
    body.tag = 'clamp band'
    body.turn(origin,[(radius-1.15,-height),(radius,-height+.39),
                      (radius,height-.39),(radius-1.15,height)],'clamp',(36,36))
    body.tag = 'clamp drive'
    base = origin+radius*X
    h = height-.2
    section = [(-.96,-h),(-.96,h),(1.76,h),(2.85,h-.86),
               (2.85,.86-h),(1.76,-h)]
    body.loft([[base+Vector((x,y,z)) for x,z in section]
               for y in (-3.8,3.8)],'clamp',True)
    body.turn(base+1.05*X,[(1.55,3.67),(1.55,4.8)],'lever',(8,6),-Y,top='screw')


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
    section = [(12.3,-19.5),(r,-18.3),(r,-3),(16.2,-2.5),(16.2,-1),
               (14.7,.25),(12,.25)]
    if rig.installed:
        section[2:2] = [(r,-8.65),(r-.45,-8.45),(r-.45,-7.55),(r,-7.3)]
    grip.turn(BASE,section,'lever',(24,14),caps=True)
    band(grip,BASE-15.05*Z,16,2.45)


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


def installed_pan(boot,x,y):
    """Press a 9.7 mm screw into the dished washer on the fixed B-8 flange."""
    from random import Random
    from . import hardware_finish
    # Keep the plated lip inboard of every chord. At the diameter
    # break the height differs from the turned profile by 0.006 mm.
    assert abs(2.04*(1.-3.65/4.85)-.51)<.006 and 4.85*cos(pi/12)>4.62
    phase=Random(f'B-8 mount/{boot.rig.seat}/{x}/{y}').random()*pi/2
    c,s=cos(phase),sin(phase)
    def xyz(u,v):
        return x+c*u-s*v,y+s*u+c*v,-127
    def chart(u,v,drop=0.):
        # Rotate the geometry, leaving four mirrored quarters in the
        # screw frame. Extend only the dark outer edge down the return.
        scale=(32./184.)*(1+drop/9.7)
        return hardware_finish.uv('boot_drive',.07+scale*abs(u),.07+scale*abs(v))
    rim=[(4.85*cos(tau*i/12),4.85*sin(tau*i/12)) for i in range(12)]
    drop=[0.]*12
    if abs(y)==90 and not boot.rig.hero:
        # At each corner the flange has two chords per quarter turn.
        # Its outer bevel goes from (79.6,80,-127) to (81,80,-128.4)
        # at the tangent. Intersect each crossing edge with the flat
        # before turning down the overhanging arc onto that exact plane.
        base=rim
        world=[xyz(*uv) for uv in base]
        delta=[abs(a)-79.6+(abs(b)-80)*tan(pi/8) for a,b,_ in world]
        assert min(map(abs,delta))>.15
        rim,drop=[],[]
        for i,uv in enumerate(base):
            if delta[i-1]*delta[i]<0:
                t=delta[i-1]/(delta[i-1]-delta[i])
                rim.append(tuple(a+t*(b-a) for a,b in zip(base[i-1],uv)))
                drop.append(0.)
            rim.append(uv)
            drop.append(max(0.,delta[i]))
        assert len(rim)==14 and max(drop)<.8
    seat=boot.ring(xyz(*uv) for uv in rim)
    peak,=boot.ring([(x,y,-124.96)])
    top=[chart(*uv) for uv in rim]
    center=chart(0.,0.)
    low={i:boot.ring([boot.points[seat[i]]-d*Z])[0] for i,d in enumerate(drop) if d}
    for j in range(len(rim)):
        i=(j-1)%len(rim)
        boot.faces.append((seat[i],seat[j],peak))
        boot.surface.append((boot.tag,True,[top[i],top[j],center]))
        edge=[k for k in (i,j) if k in low]
        if edge:
            boot.faces.append((seat[j],seat[i],*(low[k] for k in edge)))
            boot.surface.append((boot.tag,False,[top[j],top[i]]+[chart(*rim[k],drop[k]) for k in edge]))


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
            if rig.installed:
                installed_pan(boot,x,y)
                continue
            pan = [(4.85,-.25),(4.85,.46),(3.63,.46),(3.58,1.44),(3.0,2.04)]
            if rig.hero:
                pan.append((2.46,2.25))
            boot.turn((x,y,-127),pan,'clamp',(16,8 if rig.installed else 12),top='screw')
    boot.tag = 'cuff'
    boot.turn(Vector(),[(22.5,-17.4),(24.4,-15),(24.2,-11.5),(21.6,-10),(21,-6),
                        (21,-2),(20.2,2),(19.7,3),(18.8,3.4),
                        (17.2,3.4),(17,2),(17,-3)],'seal',(24,14))
    band(boot,-4.45*Z,21.95,2.05)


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
            if rig.installed:
                # Concentrate bias wrinkles on one side of the drawcord
                # and pull the heavy cloth inward immediately above the hem.
                crease = .61*amplitude*cos(4*a+3*t+.2)*sin(9*t)
                dx += crease*ca
                dy += crease*sa
                drop += .26*amplitude*cos(6*a+t)
            ring.append((w*shape(ca)+dx,d*shape(sa)+dy,z+drop))
        rows.append(ring)
    boot.subdivide(rows,'duck',4)
    if rig.installed:
        # Tight drawcord at the top. Push the crease roots inward only
        # where cloth leaves the band. Keep the hem and taped land fixed.
        for i in {i for f,s in zip(boot.faces,boot.surface) if s[0]=='drape' for i in f}:
            p = boot.points[i]
            if p.z<=-115 or p.z>=-20:
                continue
            a = atan2(p.y,p.x)
            weight = min(1,max(0,(abs(p.x)-16)/12)) if p.y<0 else 1
            t = (p.z+115)/95
            fold = max(0,cos(6*a+1.55*sin(3*t)-.8*t))**4
            shift = weight*sin(pi*t)**1.1*(2-11*fold)
            p += Vector((cos(a),sin(a),-.25))*shift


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
        x = (5.1*sin(5*t)-2.3 if rig.installed else 3.4*sin(5*t))*sin(pi*t)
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


def build_b8_stick(parent=None, *, seat_id=0, detail='hero', installed=False):
    """Build at canonical eye-relative datums. Both seats share one atlas.
    The returned Stick exposes .root, .bodies and .material for P-11."""
    rig = Stick(parent,seat_id,detail,installed)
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
