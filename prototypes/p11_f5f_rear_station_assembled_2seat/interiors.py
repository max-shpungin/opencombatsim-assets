"""Cull only concealed surfaces inside the same rigid assembly.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import defaultdict
from math import cos, sin, pi, tan, radians
from mathutils import Vector
import bpy
import bmesh
from mathutils.bvhtree import BVHTree


def body(obj):
    while obj:
        if (('ocs_control_id' in obj and obj.get('ocs_control_kind')!='indicator_lamp')
                or 'ocs_canopy_law' in obj or 'ocs_instrument' in obj or 'ocs_slide_driver' in obj
                or 'ocs_grip_driver' in obj or 'Needle_' in obj.name):
            return obj
        obj = obj.parent


def protected(obj):
    # Keep the entire upholstery and frame, narrow panel recesses and
    # inspection wells. Sight lines into these can be nearly tangential.
    return obj.name.removeprefix('Rear_').startswith((
        'EjectionSeat_', 'SuitLead_', 'Console_', 'PressureReturn_', 'landing_gear_subpanel',
        'flap_thumb_switch', 'flap_position_window_bezel', 'Generators and oxygen', 'oxygen'))


def flap_bearing(a,b,c):
    """Preserve both ends of both shutter journals inside the fixed casting.

    The bore is a working face, even behind the lever and its black seals.
    These triangles have already joined the local stationary batch.
    """
    if abs(a.x+404.5)>4.03:
        return False
    for y,z in ((322.,-469.),(-1108.,-339.)):
        if (abs(a.y-y)<6.90 and abs(a.z-z)<6.90 and
            all(2.80<abs(p.x+404.5)<4.03 and
                5.79**2<(p.y-y)**2+(p.z-z)**2<6.90**2 for p in (a,b,c))):
            return True
    return False


def elevation_shaft(a,b,c):
    """Keep the whole fixed pin inside the radar hand controller."""
    if abs(a.x+395.)>5.23:
        return False
    for y,z in ((219.7595,-473.878),(-1210.2405,-343.878)):
        if all(abs(p.x+395.)<5.23 and 1.90**2<
               (p.y-y)**2+(p.z-z)**2<1.92**2 for p in (a,b,c)):
            return True
    return False


def switch_ridge(a,b,c):
    """Keep the two long bevels that touch the left switch-pocket liner.

    The metal shoes have a narrow crown. The shell can hide both facets
    from all normal head positions, leaving only a point at one end.
    """
    if not -448.51<=a.x<=-448.25:
        return False
    pts=(a,b,c)
    if not all(-448.51<=p.x<=-448.25 for p in pts):
        return False
    for y,z in ((356.,-461.08),(477.,-461.08),(-1004.,-331.08)):
        if all(abs(p.y-y)<42.5 and abs(p.z-z)<4.1 for p in pts):
            return True
    return False


def buried(group):
    xyz, faces, source = [], [], []
    for obj in group:
        opaque = [not any(w in slot.name.lower() for w in
                  ('glass','clear','lens','crystal','amber','screen','acrylic','ocs_hud','aoa dome'))
                  for slot in obj.material_slots]
        offset = len(xyz)
        xyz.extend((obj.matrix_world @ v.co)*1000 for v in obj.data.vertices)
        for t in obj.data.loop_triangles:
            if opaque[t.material_index]:
                faces.append(tuple(offset+i for i in t.vertices))
                source.append((obj,t.polygon_index))
    if not faces:
        return set()
    tree = BVHTree.FromPolygons(xyz,faces,all_triangles=True)
    hidden, keep = set(), set()
    samples = [(cos(i*2*pi/n),sin(i*2*pi/n),z) for n,z in ((16,.012),(12,.16),(12,.49),(10,1),(8,2.4)) for i in range(n)]
    intact = {obj for obj in group if protected(obj)}
    for i,(a,b,c) in enumerate(faces):
        key = source[i]
        if key[0] in intact or key in keep:
            continue
        p,q,r = xyz[a],xyz[b],xyz[c]
        if flap_bearing(p,q,r) or elevation_shaft(p,q,r) or switch_ridge(p,q,r):
            keep.add(key)
            continue
        n = (q-p).cross(r-p).normalized()
        center = (p+q+r)/3
        shift = n*.003
        # A mounting face seated directly against an opposing plane has
        # no air-side hemisphere. Keep the test local to the same parent.
        def backed(point):
            return any(normal.dot(n)<-.99999 for _,normal,_,_ in tree.find_nearest_range(point,.00045))
        if backed(center) and all(backed(s) for s in (p,q,r,(p+q)/2,(q+r)/2,(r+p)/2)):
            hidden.add(key)
            continue
        if tree.ray_cast(center+shift,n,245)[0] is None:
            keep.add(key)
            continue
        u = n.orthogonal().normalized()
        v = n.cross(u)
        rays = [n]+[(u*x+v*y+n*z).normalized() for x,y,z in samples]
        points = [center]+[s.lerp(center,.0002) for s in (p,q,r,(p+q)/2,(q+r)/2,(r+p)/2)]
        # The GLB uses double-sided materials. Check both hemispheres
        # independently at the centre, inset corners and edge midpoints.
        if all(tree.ray_cast(start,d,245)[0] is not None
               for dirs,delta in ((rays,shift),([-d for d in rays],-shift))
               for s in points for start in (s+delta,) for d in dirs):
            hidden.add(key)
        else:
            keep.add(key)
    return hidden - keep


def preserve_sightlines(edits):
    """Veto any candidate reached by a direct view through a narrow gap."""
    from views import VIEWS
    points, triangles, source = [], [], []
    for obj in bpy.context.scene.objects:
        if obj.type!='MESH':
            continue
        offset = len(points)
        points.extend((obj.matrix_world @ v.co)*1000 for v in obj.data.vertices)
        opaque = [not any(k in slot.name.lower() for k in
                  ('glass','amber','acrylic','crystal','ocs_hud','aoa dome'))
                  for slot in obj.material_slots]
        for t in obj.data.loop_triangles:
            if opaque[t.material_index]:
                triangles.append(tuple(offset+i for i in t.vertices))
                source.append((obj,t.polygon_index))
    scene = BVHTree.FromPolygons(points,triangles,all_triangles=True)
    probes = []
    for ids,(obj,poly) in zip(triangles,source):
        if obj in edits and poly in edits[obj]:
            p,q,r = (points[i] for i in ids)
            center = (p+q+r)/3
            probes.append((obj,poly,center,[s.lerp(center,.02) for s in
                          (p,q,r,(p+q)/2,(q+r)/2,(r+p)/2,center)]))
    # The grazing view past the port headbox sees a sliver of the rear
    # tub that the interior review camera cannot see through the seat.
    grazing = ('Port sill',(-358,166,75),(-50,-168,-40),51)
    for _,eye,aim,fov in (*VIEWS.values(),grazing):
        start = Vector(eye)
        look = (Vector(aim)-start).normalized()
        right = look.cross(Vector((0,0,1))).normalized()
        up = right.cross(look)
        # Dense regular grid plus subpixel probes at candidate corners,
        # edge midpoints and centres. Only the nearest opaque surface counts.
        pitch = tan(radians(fov/2))/108
        rows = [up*((j+.5)*pitch) for j in range(-108,108)]
        for i in range(-162,162):
            x = look+right*((i+.5)*pitch)
            for y in rows:
                index = scene.ray_cast(start,x+y)[2]
                if index is not None:
                    obj,poly = source[index]
                    if obj in edits:
                        edits[obj].discard(poly)
        for obj,poly,center,samples in probes:
            if poly not in edits[obj] or (center-start).normalized().dot(look)<.65:
                continue
            for s in samples:
                index = scene.ray_cast(start,s-start)[2]
                if index is not None and source[index]==(obj,poly):
                    edits[obj].discard(poly)
                    break


def trim():
    groups = defaultdict(list)
    for obj in bpy.context.scene.objects:
        if obj.type=='MESH' and len(obj.data.polygons):
            groups[body(obj)].append(obj)
    edits = defaultdict(set)
    for group in groups.values():
        for obj,i in buried(group):
            edits[obj].add(i)
    preserve_sightlines(edits)
    counts = {}
    for obj,ids in edits.items():
        if not ids or len(ids)==len(obj.data.polygons):
            continue
        if obj.data.users>1:
            obj.data = obj.data.copy()
        mesh = obj.data
        normals = [tuple(mesh.corner_normals[i].vector) for f in mesh.polygons
                   if f.index not in ids for i in f.loop_indices]
        counts[obj.name] = sum(len(mesh.polygons[i].vertices)-2 for i in ids)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm,geom=[bm.faces[i] for i in ids],context='FACES')
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        mesh.normals_split_custom_set(normals)
    print('Concealed triangles',sum(counts.values()),flush=True)
    return sum(counts.values())

