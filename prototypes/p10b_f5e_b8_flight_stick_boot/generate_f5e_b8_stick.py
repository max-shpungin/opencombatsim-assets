"""Headless P-10b export, mechanical clearance and tandem reuse checks.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
from math import radians
from pathlib import Path
import struct
import sys
import tomllib
from collections import Counter

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
RENDERS = HERE/'_renders'
sys.dont_write_bytecode = True
sys.path.insert(0,str(HERE.parents[1]/'tools/blender'))
from f5e_cockpit.b8_stick import build_b8_stick, BASE, X, Y, Z, TILT, SPEC
from ocs_mil_std import ASSET_COPYRIGHT

MANIFEST = tomllib.loads((HERE/'asset_manifest.toml').read_text(encoding='utf8'))


def sizes(rig):
    counts = Counter()
    for body in rig.bodies.values():
        for f,(tag,_,_) in zip(body.faces,body.surface):
            counts[tag] += len(f)-2
    print(rig.suffix,sum(counts.values()),counts)
    return sum(counts.values())


def export():
    path = HERE/MANIFEST['primary_file']
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_yup=True,
                              export_extras=True,export_copyright=ASSET_COPYRIGHT,
                              export_tangents=True)
    data = path.read_bytes()
    doc = json.loads(data[20:20+struct.unpack_from('<I',data,12)[0]])
    prims = [p for m in doc['meshes'] for p in m['primitives']]
    tris = sum(doc['accessors'][p['indices']]['count']//3 for p in prims)
    print('GLB',tris,len(prims),'primitives',len(data),'bytes',
          [(i['name'],doc['bufferViews'][i['bufferView']]['byteLength']) for i in doc['images']])
    assert doc['asset']['copyright']==ASSET_COPYRIGHT
    assert len(doc['images'])==3
    assert all('TANGENT' in p['attributes'] for p in prims)
    controls = set()
    for n in doc['nodes']:
        e = n.get('extras',{})
        if 'ocs_control_id' in e:
            assert e['ocs_sound_profile'] and e['ocs_seat_id']==0
            assert e['ocs_control_id'] not in controls
            controls.add(e['ocs_control_id'])
        elif 'mesh' in n:
            assert n['name'] in MANIFEST['required_node_names']
    assert controls==set(MANIFEST['required_control_ids'])
    return tris,len(data)


def triangles(body):
    mesh = body.obj.data
    mesh.calc_loop_triangles()
    return [tuple(t.vertices) for t in mesh.loop_triangles]


def tree(points,faces):
    return BVHTree.FromPolygons(points,faces,all_triangles=True)


def obstacles(rig):
    """Reimport the three receipts with their original transforms, in joint mm."""
    verts,faces = [],[]
    offset = rig.root.location.copy()
    for slug in ('p08_','p09_','p10a_'):
        path, = HERE.parent.glob(slug+'*/*.glb')
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(path))
        bpy.context.view_layer.update()
        for obj in set(bpy.data.objects)-before:
            if obj.type=='MESH':
                first = len(verts)
                verts.extend((obj.matrix_world @ v.co-offset)*1000 for v in obj.data.vertices)
                faces.extend(tuple(first+i for i in tri) for tri in
                             (t.vertices for t in obj.data.loop_triangles))
    print('Merged P-08 / P-09 / P-10a',len(faces),'obstacle triangles')
    assert len(faces)>100_000
    return tree(verts,faces)


def gltf(v):
    return Vector((v.x,v.z,-v.y))


def motion(body, fraction):
    kind,axis,degrees,_,_,travel = body.control
    if travel is not None:
        return Matrix.Translation(travel*fraction)
    angle = radians(degrees*(fraction if kind=='momentary' else fraction-.5))
    pin = body.pivot
    spin = Matrix.Rotation(angle,4,{'x':X,'z':-Y}[axis])
    return Matrix.Translation(pin) @ spin @ Matrix.Translation(-pin)


def directions(rig):
    for key in ('stick_pitch_roll','trim_pitch','radar_search','stick_roll','trim_roll',
                'stick_trigger','pitch_damper_cutoff','weapon_release','nosewheel_steering'):
        b = rig.bodies[key]
        arm = -Z if key=='stick_trigger' else Z
        p = b.pivot+arm*10
        d = motion(b,1) @ p - motion(b,0) @ p
        if key.endswith('roll') and key!='stick_pitch_roll':
            assert d.x>0 and gltf(d).x>0
        elif key=='weapon_release':
            assert d.z<0 and gltf(d).y<0
        else:
            assert d.y<0 and gltf(d).z>0
            if key=='radar_search':
                dm = motion(b,0) @ p-p
                assert dm.y>0 and gltf(dm).z<0 and (motion(b,.5) @ p-p).length<1e-4
    print(rig.suffix,'9 control signs verified in Blender and glTF')


def internal(rig):
    """Intersect moving hardware with its machined lands, then test the
    locations of contacts. A contact outside the bearing is a failure."""
    from mathutils.geometry import intersect_ray_tri
    bodies = rig.bodies
    grip = bodies['stick_roll']
    fixed_faces = triangles(grip)
    fixed = tree(grip.points,fixed_faces)
    groups = {}
    for f,info in zip(grip.faces,grip.surface):
        groups.update({i:info[0] for i in f})
    for name in ('shell','thumb shelf'):
        faces = [f for f in fixed_faces if groups[f[0]]==name]
        surface = tree(grip.points,faces)
        hits = [(a,b) for a,b in surface.overlap(surface)
                if a<b and set(faces[a]).isdisjoint(faces[b])]
        assert not hits,(name,'self crossings',hits[:2])
    for name in ('trim_roll','weapon_release','stick_trigger','radar_search',
                 'nosewheel_steering','pitch_damper_cutoff'):
        b = bodies[name]
        faces = triangles(b)
        contacts = {}
        if name=='radar_search':
            stem = {i for f,info in zip(b.faces,b.surface) if info[0]=='search stem' for i in f}
            cap = set(range(len(b.points)))-stem
            gap = min(b.points[i].z-b.pivot.z for i in cap)-.5
            assert 1<=gap<=2
        # Verify the rig remains seated at every sample and check separation
        # from every other moving control in its neutral position.
        others = [tree(o.points,triangles(o)) for o in bodies.values()
                  if o not in (b,grip) and o.points and o.control]
        for step in range(17):
            move = motion(b,step/16)
            for tilt in (range(9) if name=='trim_roll' else [0]):
                transform = motion(b.parent,tilt/8) @ move if name=='trim_roll' else move
                pts = [transform @ p for p in b.points]
                mobile = tree(pts,faces)
                assert all(not mobile.overlap(o) for o in others)
                pairs = mobile.overlap(fixed)
                assert pairs,(name,step,tilt,'unseated')
                if name=='radar_search':
                    assert all(stem.issuperset(faces[a]) for a,_ in pairs),('cap interference',step)
                    assert min(pts[i].z-b.pivot.z for i in cap)>.5
                for a,c in pairs:
                    tri = [pts[i] for i in faces[a]]
                    other = [grip.points[i] for i in fixed_faces[c]]
                    group = groups[fixed_faces[c][0]]
                    for edges,target in ((tri,other),(other,tri)):
                        for j,start in enumerate(edges):
                            ray = edges[j-1]-start
                            hit = intersect_ray_tri(*target,ray,start)
                            if hit is not None and (hit-start).length<=ray.length+.001:
                                contacts.setdefault(group,[]).append(hit-b.pivot)
        # Limits in mm relative to each local pivot, restricted to its bearing:
        # hat race, plunger well, hinge root, stem seal, NWS stem, paddle pin.
        land,allowed = {
            'trim_roll': ('trim race',lambda v: abs(v.dot(TILT))<1.4 and v.length<12.7),
            'weapon_release': ('release well',lambda v: v.z<0 and v.length<6),
            'stick_trigger': ('shell',lambda v: abs(v.z)<3.5 and v.length<8),
            'radar_search': ('search seal',lambda v: abs(v.z-.5)<.001 and v.xy.length<1.8),
            'nosewheel_steering': ('shell',lambda v: v.length<5.2),
            'pitch_damper_cutoff': ('cutoff pin',lambda v: v.y**2+v.z**2<1.76**2 and abs(v.x)<4.31)
        }[name]
        if name=='stick_trigger':
            pin = contacts.pop('trigger pin')
            assert all(v.y**2+v.z**2<1.66**2 and abs(v.x)<6 for v in pin)
        assert set(contacts)=={land},(name,[(k,vs[:2]) for k,vs in contacts.items()])
        bad = [p for p in contacts[land] if not allowed(p)]
        assert not bad,(name,len(bad),bad[:3])
    print(rig.suffix,'238 local poses seated, no non-bearing intersections')


def seams(rig):
    boot = rig.bodies['CanvasBoot']
    tags = {i:info[0] for f,info in zip(boot.faces,boot.surface) for i in f}
    faces = triangles(boot)
    cloth = [f for f in faces if tags[f[0]]=='drape']
    tape = [f for f in faces if tags[f[0]]=='tape']
    skirt = tree(boot.points,cloth)
    chain = tree(boot.points,tape)
    for tris,bvh in ((cloth,skirt),(tape,chain)):
        hits = [(a,b) for a,b in bvh.overlap(bvh) if a<b and set(tris[a]).isdisjoint(tris[b])]
        assert not hits,(rig.suffix,'fold crossing',hits[:3])
    crossings = skirt.overlap(chain)
    assert not crossings,('cloth through zipper',len(crossings),[boot.points[tape[b][0]] for a,b in crossings[:3]])
    # Sample every edge of the evaluated hem against the actual clamping
    # lands. Include the chords at the four radiused corners in both LODs.
    rim = tree(boot.points,[f for f in faces if tags[f[0]]=='flange'])
    boundary = set()
    for f in cloth:
        for i,j in zip(f,f[1:]+f[:1]):
            if all(abs(boot.points[k].z+126.7)<.001 for k in (i,j)):
                boundary.add(tuple(sorted((i,j))))
    assert len(boundary)==rig.res(48,32)
    for a,b in boundary:
        for step in range(8):
            point = boot.points[a].lerp(boot.points[b],step/8)
            assert rim.find_nearest(point)[3]<.001,(rig.suffix,'unsealed lip',point)
    tuck = [boot.points[i] for i in tags if tags[i]=='drape' and boot.points[i].z < -126.71]
    assert len(tuck)==len(boundary)
    for p in tuck:
        # A vertical ray from the buried edge must hit metal within 4 mm.
        top_lip = rim.ray_cast(p,Z)[0]
        assert top_lip is not None and 3<=top_lip.z-p.z<=4
        assert 3.4<min((p.xy-boot.points[i].xy).length for edge in boundary for i in edge)<3.7
    print(rig.suffix,len(boundary)*8,'lip samples seated, 3.6 mm tuck')

    top = max(v.z for v in rig.bodies['trim_roll'].points)-BASE.z
    print(rig.suffix,'zipper clear, grip height',round(top,2),'mm')
    assert abs(top-SPEC['overall_height_mm'])<.001


def sweep(rig,panels):
    bodies = rig.bodies
    pitch,roll = bodies['stick_pitch_roll'],bodies['stick_roll']
    boot = bodies['CanvasBoot']
    # One micron above nominal distinguishes a seated base from a penetration.
    base = tree([v+Z*.001 for v in boot.points],triangles(boot))
    contact = base.overlap(panels)
    print('Base intersections',len(contact))
    assert not contact
    for x in (-70,70):
        for y in (-90,90):
            assert panels.find_nearest(Vector((x,y,-133)))[3]<.001
    verts,faces = [],[]
    for name,body in bodies.items():
        if body==boot or not body.points:
            continue
        first = len(verts)
        verts.extend(body.points)
        faces.extend(tuple(first+i for i in tri) for tri in triangles(body))
    checks = 0
    for i in range(23):
        for j in range(25):
            transform = motion(pitch,i/22) @ motion(roll,j/24)
            pts = [transform @ p for p in verts]
            swept = tree(pts,faces)
            hits = swept.overlap(panels)
            assert not hits,(i,j,len(hits))
            for a,b in swept.overlap(base):
                assert all(pts[k].length<17.61 for k in faces[a]),(i,j,faces[a])
            checks += 1
    print(rig.suffix,checks,'combined pitch/roll BVH poses, zero non-bearing contacts')


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    RENDERS.mkdir(exist_ok=True)
    rig = build_b8_stick()
    sizes(rig)
    tris,byte_count = export()
    rear = build_b8_stick(seat_id=1,detail='assembly')
    assert rear.material==rig.material
    assert sizes(rear)<=8500
    assert len(bpy.data.images)==3
    for stick in (rig,rear):
        seams(stick)
        directions(stick)
        internal(stick)
    panels = obstacles(rig)
    for stick in (rig,rear):
        sweep(stick,panels)
    assert tris<=MANIFEST['max_triangles']
    assert byte_count<=MANIFEST['max_file_bytes']


if __name__=='__main__':
    main()
