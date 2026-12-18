"""P-10c. Export and verify the two station presets with headless Blender.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import Counter
import json
from math import radians
from pathlib import Path
import struct
import sys
import tomllib

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0,str(HERE.parents[1]/'tools/blender'))
from f5e_cockpit.ejection_seat import build_improved_ejection_seat, X, Y, Z
from f5e_cockpit import DESIGN_EYE_REAR_M, FRONT_STICK_PIVOT_M
from ocs_mil_std import ASSET_COPYRIGHT

SPEC = tomllib.loads((HERE/'asset_manifest.toml').read_text(encoding='utf8'))


def sizes(seat):
    counts = Counter()
    for b in seat.bodies.values():
        mesh = b.obj.data
        attr = mesh.attributes['seat_part'].data
        for tri in mesh.loop_triangles:
            counts[b.parts[attr[tri.polygon_index].value]] += 1
    print(seat.suffix,counts.total(),"triangles",flush=True)
    return counts.total()


def export():
    path = HERE/SPEC['primary_file']
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_yup=True,
                              export_extras=True,export_tangents=True,export_copyright=ASSET_COPYRIGHT)
    data = path.read_bytes()
    doc = json.loads(data[20:20+struct.unpack_from('<I',data,12)[0]])
    prims = [p for mesh in doc['meshes'] for p in mesh['primitives']]
    sizes = [doc['bufferViews'][i['bufferView']]['byteLength'] for i in doc['images']]
    count = sum(doc['accessors'][p['indices']]['count']//3 for p in prims)
    print('GLB',count,'tris',len(prims),'draws',len(data),'bytes, textures',sizes,flush=True)
    assert len(prims)==7 and all('TANGENT' in p['attributes'] for p in prims)
    assert doc['asset']['copyright']==ASSET_COPYRIGHT and len(sizes)==3
    controls = []
    for node in doc['nodes']:
        e = node.get('extras',{})
        if 'ocs_control_id' in e:
            assert e['ocs_sound_profile'] and e['ocs_seat_id']==0 and e['ocs_axis']=='x'
            controls.append(e['ocs_control_id'])
        elif 'mesh' in node:
            assert node['name']=='EjectionSeat_Front'
    assert sorted(controls)==sorted(SPEC['required_control_ids'])
    return count,len(data)


def geometry(b):
    mesh = b.obj.data
    pts = [v.co*1000+b.pivot for v in mesh.vertices]
    faces = [tuple(t.vertices) for t in mesh.loop_triangles]
    label = mesh.attributes['seat_part'].data
    tags = [b.parts[label[t.polygon_index].value] for t in mesh.loop_triangles]
    return pts,faces,tags


def tree(points,faces):
    return BVHTree.FromPolygons(points,faces,all_triangles=True)


def joints(body):
    pts,faces,tags = geometry(body)
    # Group by connected shell first, then join surfaces at physical contacts.
    roots = list(range(len(pts)))
    def root(i):
        while roots[i]!=i:
            roots[i] = roots[roots[i]]
            i = roots[i]
        return i
    for i,j,k in faces:
        roots[root(i)] = roots[root(j)]
        roots[root(j)] = root(k)
    islands = [root(f[0]) for f in faces]
    surface = tree(pts,faces)
    hits = Counter()
    pairs = set()
    wrapped = set()
    for a,b in surface.overlap(surface):
        if b<=a or not set(faces[a]).isdisjoint(faces[b]):
            continue
        if tags[a]!=tags[b]:
            pair = tuple(sorted((tags[a],tags[b])))
            pairs.add(pair)
            if pair[0].endswith(' roller') and pair[1].endswith(' webbing'):
                wrapped.add((pair[0],islands[a] if tags[a]==pair[0] else islands[b]))
        if islands[a]==islands[b]:
            hits[tags[a]] += 1
        roots[root(islands[a])] = root(islands[b])
    groups = {}
    for t,island in zip(tags,islands):
        groups.setdefault(root(island),{}).setdefault(island,t)
    assert len(groups)==1,(body.name,'unattached hardware',groups)
    assert not hits,(body.name,'self-crossing shell',hits)
    if not body.control:
        separated = [('breaker blades','breaker screws'),('breaker blades','canister'),
                     ('arm upholstery','oxygen'),('arm upholstery','grip cradle'),
                     ('arm upholstery','elbow shield'),('Nomex cushion','oxygen'),
                     ('Nomex cushion','shoulder webbing'),('elbow shield','lap webbing'),
                     ('Nomex cushion','lap catch'),('Nomex cushion','shoulder tangs'),
                     ('anti G','catapult channels'),('Nomex cushion','lap webbing'),
                     ('Nomex cushion','elbow shield'),('lumbar','shoulder webbing'),
                     ('Koch releases','shoulder webbing'),('shoulder tangs','shoulder webbing'),
                     ('lap catch','lap webbing'),('hip','lap webbing')]
        assert not pairs.intersection(separated),pairs.intersection(separated)
        engaged = {('breaker blades','breaker feet'),('breaker feet','breaker screws'),
                   ('breaker feet','canister'),('Adel clamp','back ribs'),('Adel clamp','oxygen'),
                   ('arm gasket','arm upholstery'),('arm gasket','elbow shield'),
                   ('lap catch','shoulder tangs'),('elbow shield','hip')}
        assert engaged<=pairs,('missing seat fitting contact',engaged-pairs)
        # Check each of the ten rollers separately so contact on one side
        # cannot mask a floating loop on the opposite side.
        bearings = Counter(tag for tag,_ in wrapped)
        assert bearings=={'Koch releases roller':4,'shoulder tangs roller':2,
                          'lap catch roller':2,'hip roller':2},bearings
        assert body.sewn_returns==bearings.total()
        print('10 stitched returns, seated on rollers and clear of slot walls',flush=True)


def pose(b,f):
    axis = b.pivot
    kind,degrees,_,_ = b.control
    angle = radians((f-.5 if kind.startswith('toggle') else f)*degrees)
    return Matrix.Translation(axis)@Matrix.Rotation(angle,4,'X')@Matrix.Translation(-axis)


def directions(b):
    axis = Z if b.name in ('seat_adjust','shoulder_harness_lock') else Y
    p = b.pivot+30*axis
    delta = pose(b,1)@p-pose(b,0)@p
    gltf = Vector((delta.x,delta.z,-delta.y))
    if axis==Z:
        # Lock / Up is forward, Auto / Down is aft.
        assert delta.y<0 and gltf.z>0
    else:
        # Both handles lift and both triggers squeeze up toward the handle.
        assert delta.z>0 and gltf.y>0


def envelope(pts):
    return [(min(a),max(a)) for a in zip(*pts)]


def separate(a,b):
    return any(hi<lo2 or hi2<lo for (lo,hi),(lo2,hi2) in zip(a,b))


def internal(rig,fixed):
    """Check the bearing at every step. Include independent trigger motion
    throughout both handle strokes and evaluate all other moving pairs."""
    travel = {}
    count = 0
    base = rig.bodies['EjectionSeat']
    points,faces,tags = geometry(base)
    surface = tree(points,faces)
    for name,b in rig.bodies.items():
        if b==base:
            continue
        directions(b)
        rest,tris,labels = geometry(b)
        bounds = []
        def check(pts):
            nonlocal count
            bounds.append(envelope(pts))
            result = tree(pts,tris)
            assert not result.overlap(fixed),(name,'cockpit interference')
            count += 1
            return result
        contacts = set()
        missed = []
        if b.parent!=base:
            p,fs,labels2 = geometry(b.parent)
            parent = tree(p,fs)
        for k in range(21):
            move = pose(b,k/20)
            local = [move@p for p in rest]
            mobile = tree(local,tris) if b.parent!=base else check(local)
            if b.parent!=base:
                hit = mobile.overlap(parent)
                contacts.update((labels[i],labels2[j]) for i,j in hit)
                if not hit:
                    missed.append(k)
                for t in range(21):
                    raise_arm = pose(b.parent,t/20)
                    rotated = check([raise_arm@p for p in local])
                    contacts.update((labels[i],tags[j]) for i,j in rotated.overlap(surface))
            else:
                hit = mobile.overlap(surface)
                contacts.update((labels[i],tags[j]) for i,j in hit)
                if not hit:
                    missed.append(k)
        bearing = {'seat_adjust':'toggle bearing','shoulder_harness_lock':'lever bearing',
                   'ejection_handgrip_l':'grip spindle l','ejection_handgrip_r':'grip spindle r',
                   'firing_trigger_l':'trigger pin','firing_trigger_r':'trigger pin'}[name]
        assert contacts=={(name,bearing)} and not missed,(name,contacts,missed)
        travel[name] = [(min(p[0] for p in limits),max(p[1] for p in limits))
                        for limits in zip(*bounds)]
    for key,box in travel.items():
        for other,neighbor in travel.items():
            if key>=other or rig.bodies[other].parent==rig.bodies[key] or rig.bodies[key].parent==rig.bodies[other]:
                continue
            assert separate(box,neighbor),(key,other)
    print(rig.suffix,count,'control poses seated, 6 direction checks, no non-bearing contacts',flush=True)
    return travel


def obstacles():
    points,faces,labels = [],[],[]
    moving = {'front_stick_pitch_roll':([],[]),'front_canopy_clamshell':([],[])}
    for slug in ('p08_','p09_','p10a_','p10b_'):
        path, = HERE.parent.glob(slug+'*/*.glb')
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(path))
        bpy.context.view_layer.update()
        for obj in set(bpy.data.objects)-before:
            if obj.type!='MESH':
                continue
            node = obj
            while node and node.get('ocs_control_id') not in moving:
                node = node.parent
            pts,tris = moving[node['ocs_control_id']] if node else (points,faces)
            first = len(pts)
            pts.extend((obj.matrix_world@v.co)*1000 for v in obj.data.vertices)
            tris.extend(tuple(i+first for i in f.vertices) for f in obj.data.loop_triangles)
            if not node:
                labels.extend([obj.name]*len(obj.data.loop_triangles))
    print('fixed',len(faces),'moving',[len(f) for p,f in moving.values()],flush=True)
    assert len(faces)>100000 and all(len(f)>5000 for p,f in moving.values())
    return tree(points,faces),labels,moving


def clearance(rig,neighbors):
    fixed,labels,moving = neighbors
    travel = internal(rig,fixed)
    points,faces,tags = [],[],[]
    for name,b in rig.bodies.items():
        pts,tris,groups = geometry(b)
        first = len(points)
        points.extend(pts)
        faces.extend(tuple(i+first for i in f) for f in tris)
        tags.extend(groups)
    seat = tree(points,faces)
    hits = seat.overlap(fixed)
    assert not hits,Counter((tags[a],labels[b]) for a,b in hits)
    for key,(pts,tris) in moving.items():
        stick = key=='front_stick_pitch_roll'
        pivot = Vector(FRONT_STICK_PIVOT_M)*1000 if stick else Vector((0,-300,-218))
        def samples():
            if stick:
                for pitch in range(-11,12):
                    for roll in range(-12,13):
                        yield Matrix.Rotation(radians(pitch),3,'X')@Matrix.Rotation(radians(roll),3,'Y')
            else:
                for pitch in range(39):
                    yield Matrix.Rotation(radians(pitch),3,'X')
        rel = [p-pivot for p in pts]
        contacts = Counter()
        for j,rot in enumerate(samples(),1):
            transformed = [pivot+rot@p for p in rel]
            # Prove disjointness from the complete motion envelope of
            # each of the six seat controls at this gimbal / canopy pose.
            extents = envelope(transformed)
            assert all(separate(extents,box) for box in travel.values()),(key,j)
            mobile = tree(transformed,tris)
            contacts.update(tags[a] for a,b in seat.overlap(mobile))
        assert not contacts,(key,contacts)
        print(rig.suffix,key,j,'poses, no contacts',flush=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    hero = build_improved_ejection_seat()
    high = sizes(hero)
    tris,size = export()
    rear = build_improved_ejection_seat(seat_id=1,detail='assembly')
    low = sizes(rear)
    assert rear.material==hero.material and len(bpy.data.images)==3
    assert all(tuple(image.size)==(2048,2048) for image in bpy.data.images)
    assert (rear.root.location-hero.root.location-Vector(DESIGN_EYE_REAR_M)).length<1e-6
    neighbors = obstacles()
    for rig in (hero,rear):
        for part in rig.bodies.values():
            joints(part)
        print(rig.suffix,'7 connected rigid parts, no self-crossing shells')
        # Exercise both detail levels in the installed front-station envelope.
        clearance(rig,neighbors)
    assert high==tris and tris<=SPEC['max_triangles'] and size<=SPEC['max_file_bytes']
    assert size<=2_200_000 and 18000<=low<=20000


if __name__=='__main__':
    main()
