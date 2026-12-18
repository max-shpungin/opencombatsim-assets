"""Headless build and mechanical checks for the F-5E front enclosure.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
from math import atan, degrees, radians
from pathlib import Path
import struct
import sys
import tomllib

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
SCRATCH = HERE / '_renders'
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1]/'tools/blender'))
from f5e_cockpit.tub_canopy_pedals import (build_tub_canopy_pedals, MM, GRIP, BOW,
                                            RUN, SILL, JOINT, HALF_SPAN, NOSE_RADIUS, PAN_PPM,
                                            COMPASS_LIGHT, PLANE, roof, footprint)
from ocs_mil_std import ASSET_COPYRIGHT


def export(s, manifest):
    path = HERE/manifest['primary_file']
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_yup=True,
                              export_extras=True,export_copyright=ASSET_COPYRIGHT,
                              export_tangents=True)
    data = path.read_bytes()
    doc = json.loads(data[20:20+struct.unpack_from('<I',data,12)[0]])
    print('GLB',len(data),'bytes',[(i['name'],doc['bufferViews'][i['bufferView']]['byteLength']) for i in doc['images']])
    prims = [p for m in doc['meshes'] for p in m['primitives']]
    tris = sum(doc['accessors'][p['indices']]['count']//3 for p in prims)
    print(tris,'triangles',len(prims),'primitives')
    assert doc['asset']['copyright']==ASSET_COPYRIGHT
    assert len(doc['images'])==3
    assert all('TANGENT' in p['attributes'] for p in prims)
    assert tris<=manifest['max_triangles']
    assert len(data)<=min(2_500_000,manifest['max_file_bytes'])
    controls = set()
    for n in doc['nodes']:
        e = n.get('extras',{})
        if 'ocs_control_id' in e:
            assert e['ocs_axis']=='x' and e['ocs_sound_profile'] and 'mesh' in n
            assert e['ocs_control_id'] not in controls
            controls.add(e['ocs_control_id'])
        elif 'mesh' in n:
            assert n['name'] in manifest['required_node_names']
    assert controls==set(manifest['required_control_ids'])


def rotation(p, angle):
    return Matrix.Translation(p) @ Matrix.Rotation(radians(angle),4,'X') @ Matrix.Translation(-p)


def inherited():
    vertices,polygons = [],[]
    for task in ('p08_', 'p09_'):
        asset, = HERE.parent.glob(task+'*/*.glb')
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(asset))
        bpy.context.view_layer.update()
        for obj in set(bpy.data.objects)-before:
            if obj.type=='MESH':
                offset = len(vertices)
                vertices.extend((obj.matrix_world @ v.co)/MM for v in obj.data.vertices)
                polygons.extend(tuple(offset+i for i in f.vertices) for f in obj.data.polygons)
    print('P-08 and P-09 obstacle triangles',len(polygons))
    return BVHTree.FromPolygons(vertices,polygons,all_triangles=True), vertices, polygons


def tree(body, matrix=None, omit=(), opaque=False):
    faces = [f for f,(key,_,group) in zip(body.faces,body.props)
             if group not in omit and (not opaque or key!='glass')]
    if not faces:
        return None
    pts = body.points if matrix is None else [matrix @ v for v in body.points]
    return BVHTree.FromPolygons(pts,faces)


def verify_enclosure(s):
    bodies = {b.name:b for b in s.bodies}
    lid,bow = bodies['Clamshell_Front'],bodies['WindscreenBow_Front']
    hood,tub = bodies['Glareshield_Front'],bodies['CockpitTub_Front']

    def group(body,name):
        return [f for f,(_,_,tag) in zip(body.faces,body.props) if tag==name]

    # Both edges of the moving bow must mate with the gasket across all
    # 41 arch sections. The sill plates can have extra vertices at JOINT.
    def vertices(body,name):
        return {tuple(body.points[i]) for f in group(body,name) for i in f}
    contact = {p for p in vertices(bow,'bow seal') if abs(p[1]-JOINT)<.001}
    assert len(contact)==82 and contact <= vertices(lid,'moving seal')
    # The four machined lands sit on the moving black arch. Check all
    # 20 perimeter points per flange against the actual faceted surface.
    arch = BVHTree.FromPolygons(lid.points,group(lid,'frame'))
    clamps = vertices(lid,'arch clamp')
    for sign in (-1,1):
        for upper in (False,True):
            pad = [p for p in clamps if p[0]*sign>0 and (p[2]>-35)==upper]
            foot = [p for p in pad if arch.find_nearest(Vector(p))[3]<.001]
            assert len(foot)==20 and min(p[1] for p in foot)==536 and max(p[1] for p in foot)==545
    print('Clamp contacts 4 x 20, seated at Y 536..545 mm')
    pane = vertices(bow,'windscreen')
    seal = vertices(bow,'base seal')
    deck = {tuple(p) for p in hood.points}
    for t in s.stations:
        for offset,part in ((0,pane),(-12,deck)):
            x,y = footprint(t,offset)
            for side in (-1,1):
                point = tuple(Vector((side*x,y,SILL)))
                assert point in seal and point in part, point

    # Check the exported tessellation, including the intermediate spans
    # where a ridge could cut a glass triangle despite clear endpoints.
    assert .9992 in s.stations
    for t in s.stations:
        x,y = footprint(t)
        assert abs((x/HALF_SPAN)**2+((y-BOW)/RUN)**2-1)<1e-8
    mesh = bow.obj.data
    mesh.calc_loop_triangles()
    def triangles(indices):
        return [tuple(f.vertices) for f in mesh.loop_triangles
                if all(i in indices for i in f.vertices)]
    pane_tris = triangles({i for f in group(bow,'windscreen') for i in f})
    points = [v.co/MM for v in mesh.vertices]
    inner = {i for row in bow.inner_bead for i in row}
    # Exclude the two end caps at the bow.
    bead_tris = [f for f in triangles(inner) if max(points[i].y for i in f)>BOW+.01]
    assert pane_tris and len(bead_tris)==6*(len(bow.inner_bead)-1), (len(pane_tris),len(bead_tris))
    pane_mesh = BVHTree.FromPolygons(points,pane_tris,all_triangles=True)
    margin = []
    for row in bow.inner_bead:
        for i in row[1:3]:
            p = points[i]
            hit = pane_mesh.ray_cast(Vector((p.x,p.y,300)),Vector((0,0,-1)))[0]
            assert hit is not None and p.z<=SILL+roof(p.y)
            margin.append(hit.z-p.z)
    assert min(margin)>0, min(margin)
    # The zero-offset foot is shared. Lower the test copy by one micron
    # to distinguish this exact contact from a crossing.
    bead_mesh = BVHTree.FromPolygons([v-Vector((0,0,.001)) for v in points],
                                     bead_tris,all_triangles=True)
    crossings = pane_mesh.overlap(bead_mesh)
    assert not crossings, crossings[:5]
    print('Nose radius mm',round(NOSE_RADIUS,2),'inner bead triangles',len(bead_tris),
          'crossings',len(crossings),'minimum ridge clearance mm',round(min(margin),3))

    slope = (roof(BOW-.01)-roof(BOW))/.01
    rake = degrees(atan(slope))
    assert abs(slope-roof(BOW)/RUN)<.001 and 27<=rake<=29
    assert 720<=RUN<=780 and max(p[1] for p in pane)==BOW+RUN
    print('Roof rake degrees',round(rake,2),'run mm',RUN,'bow seal gap mm 0.00')

    # Probe the full deck behind the cassette, up to 1 mm inside the
    # faceted rubber edge. Test the skin against the actual glazed pane.
    coaming = tree(hood)
    glass = BVHTree.FromPolygons(bow.points,group(bow,'windscreen'))
    assert not coaming.overlap(glass)
    checks = 0
    for t,u in zip(s.stations,s.stations[1:]):
        w,y = footprint(t,-12)
        v,z = footprint(u,-12)
        if y<708:
            continue
        for j in range(-20,21):
            p = Vector((((w+v)*.5-1)*j/20,(y+z)*.5,300))
            hit = coaming.ray_cast(p,Vector((0,0,-1)))[0]
            assert hit is not None and hit.z>=SILL-.01, p
            checks += 1
    print('Deck coverage rays',checks)
    # Test the shell itself, excluding the raised heel channels and pedals.
    hull = BVHTree.FromPolygons(tub.points,group(tub,'forward shell'))
    for x in (-266,266):
        for y in range(BOW+1,901):
            assert hull.ray_cast(Vector((x,y,-590)),Vector((0,0,-1)),265)[0] is None


def verify_closeups(s):
    bodies = {b.name:b for b in s.bodies}
    tub = bodies['CockpitTub_Front']
    def faces(body,tag):
        return [f for f,(_,_,group) in zip(body.faces,body.props) if group==tag]
    def points(body,tag):
        return [body.points[i] for f in faces(body,tag) for i in f]

    assert sum(key=='service' for key,_,_ in tub.props)==1
    card = points(tub,'correction card')
    pads = [p for p in points(tub,'sill pad') if p.x<0]
    lo,hi = min(p.y for p in card),max(p.y for p in card)
    gap = min(max(lo-p.y,p.y-hi) for p in pads)
    assert gap>=45 and hi<197, gap
    print('Card count 1, minimum sill pad clearance mm',round(gap,2))

    # The lightplate and its legends must clear the housing in projection
    # as well as in space. Test both eyes and a modest lateral lean.
    bow = bodies['WindscreenBow_Front']
    case = points(bow,'compass housing')
    placard = points(bow,'compass placard')
    gap = min(p.x for p in placard)-max(p.x for p in case)
    assert gap>=8, gap
    u,y,z = COMPASS_LIGHT
    for eye in (-65,0,65):
        silhouette = max(eye+(p.x-eye)*y/p.y for p in case)
        assert u-11-silhouette>=2, silhouette
    assert abs(bodies['CompassLight_Front'].pivot.x-u)<.01
    frame = BVHTree.FromPolygons(bow.points,faces(bow,'fixed'))
    foot = {tuple(p) for p in points(bow,'compass flange') if p.y==580
            and frame.find_nearest(p)[3]<.001}
    assert len(foot)==5, foot
    print('Compass plate clearance mm',round(gap,2),'bracket contacts',len(foot))

    assert abs(max(p.y for p in points(tub,'liner'))-PLANE)<.001
    for tag in ('keeper','sill pad'):
        assert max(p.y for p in points(tub,tag))<BOW
    rail_seat = BVHTree.FromPolygons(tub.points,faces(tub,'rail end'))
    for p in points(bow,'shoe'):
        assert 419<=abs(p.x)<=459 and JOINT<=p.y<=BOW
        if p.z==-224:
            assert rail_seat.find_nearest(p)[3]<.001
    skirt = points(bodies['Glareshield_Front'],'skirt')
    assert max(p.z for p in skirt)==SILL
    land = BVHTree.FromPolygons(tub.points,faces(tub,'forward shell'))
    for p in skirt:
        if p.z==-236 and abs(p.x)>425:
            assert land.find_nearest(p)[3]<.001
    flange = BVHTree.FromPolygons(tub.points,faces(tub,'console flange'))
    tops = {tuple(p) for p in points(tub,'rib') if p.z==-591}
    assert len(tops)==8*8
    up = Vector((0,0,1))
    for p in tops:
        hit = flange.ray_cast(Vector(p)-up,up,2)[0]
        assert hit is not None and abs(hit.z-p[2])<.001, (p,hit)
    lips = points(tub,'pan lip')
    for x in (-261.5,-90.5,90.5,261.5):
        ys = [p.y for p in lips if abs(p.x-x)==2]
        assert (min(ys),max(ys))==(169,847)
    print('Clearances verified for both shoes, skirt, eight ribs and four full pan lips')

    # The forged shoulder shares the hub's cutout loop, with each of
    # its twenty edges belonging to exactly two faces.
    lever = bodies['CanopyHandle_Front']
    def edges(group):
        return {tuple(sorted((f[j-1],v))) for f in faces(lever,group) for j,v in enumerate(f)}
    shoulder = edges('hub') & edges('shoulder')
    assert len(shoulder)==20
    assert all(sum(a in f and b in f for f in lever.faces)==2 for a,b in shoulder)

    # Test split loop normals after the planar faces have been triangulated.
    mesh = tub.obj.data
    covers = {i for f in tub.flat_faces for i in tub.faces[f]}
    pan = {i for f in faces(tub,'heel pan') for i in f if abs(tub.points[i].z+849)<.001}
    normals = mesh.corner_normals
    tex = mesh.uv_layers.active.data
    count = samples = 0
    for tri in mesh.loop_triangles:
        if all(i in covers for i in tri.vertices):
            for l in tri.loops:
                assert abs(normals[l].vector.x)>.99999, normals[l].vector
            count += 1
        if all(i in pan for i in tri.vertices):
            # Equal density on every edge, including the two diagonals
            # across the pan and both sides of its centre UV split.
            for j,k in enumerate(tri.loops):
                prev = tri.loops[j-1]
                a,b = [mesh.vertices[mesh.loops[l].vertex_index].co for l in (k,prev)]
                density = 2048*(tex[k].uv-tex[prev].uv).length/((a-b).length/MM)
                assert abs(density-PAN_PPM)<.001, density
                samples += 1
    assert len(tub.flat_faces)==10
    assert count==sum(len(tub.faces[i])-2 for i in tub.flat_faces) and samples>0
    print('Flat sidewall triangles',count,'heel pan UV edges',samples,'px/mm',round(PAN_PPM,4))

    shell = bodies['SillFittings_Front']
    cheek = BVHTree.FromPolygons(shell.points,faces(shell,'hinge'))
    rail = BVHTree.FromPolygons(tub.points,faces(tub,'rail end'))
    assert not cheek.overlap(rail)
    lid = bodies['Clamshell_Front']
    for a in range(39):
        frame = rotation(lid.pivot,a)
        cap = BVHTree.FromPolygons([frame @ p for p in lid.points],faces(lid,'tube end'))
        assert not cap.overlap(cheek) and not cap.overlap(rail),a
    print('Tube cap clear of hinge and rail at 39 poses')


def verify(s):
    verify_closeups(s)
    verify_enclosure(s)
    controls = {b.obj['ocs_control_id']:b for b in s.bodies if 'ocs_control_id' in b.obj}
    static = [b for b in s.bodies if 'ocs_control_id' not in b.obj]
    # The importer creates a more extensive material-output interface than
    # the single occlusion socket needed by the exporter. Keep them separate.
    bpy.data.node_groups['glTF Material Output'].name = 'P10a export sockets'
    panel,verts,faces = inherited()
    # Sight cone through the center of the P-08 optical glass. Transparent
    # windscreen and combiner are not solid sightline obstacles.
    for b in s.bodies:
        obstacle = tree(b,opaque=True)
        for u in (-60,0,60):
            for h in (-39,0,39):
                assert obstacle.ray_cast(Vector(),Vector((u,660,h)))[0] is None, b.name
    for b in static:
        collisions = tree(b).overlap(panel)
        if collisions:
            print('Static fit',b.name,len(collisions),{(b.props[i][2],round(min(verts[k].z for k in faces[j]),3)) for i,j in collisions})
            assert all(b.props[i][2]=='console seat' and min(verts[k].z for k in faces[j])>=-591.001
                       for i,j in collisions)
    errors = {}
    counts = {}
    def sweep(key, poses, omit, extra=None):
        body = controls[key]
        obstacles = {o.name:tree(o,omit=omit) for o in static}
        obstacles['P-08/P-09'] = panel
        for angle,parent in poses:
            frame = parent @ rotation(body.pivot,angle)
            moving = tree(body,frame)
            if extra:
                obstacles[extra.name] = tree(extra,parent,omit=('toe bearing',))
            for name,ob in obstacles.items():
                if ob is None:
                    continue
                hits = moving.overlap(ob)
                if hits and (key,name) not in errors:
                    errors[key,name] = (angle,tuple(round(v,2) for v in frame @ body.points[body.faces[hits[0][0]][0]]))
            counts[key] = counts.get(key,0)+1
    ident = Matrix.Identity(4)
    sweep('canopy_lever',[(a,ident) for a in range(46)],('lever bearing',))
    sweep('front_canopy_clamshell',[(a,ident) for a in range(39)],('hinge','bow seal','sill seal'))
    sweep('compass_light_sw',[(a,ident) for a in range(-17,18)],('switch bearing',))
    for suffix in ('l','r'):
        rudder = 'front_rudder_pedal_'+suffix
        brake = 'front_toe_brake_'+suffix
        arm = controls[rudder]
        sweep(rudder,[(a,ident) for a in range(-16,17)],('pedal bearing',))
        sweep(brake,[(d,rotation(arm.pivot,a)) for a in range(-16,17) for d in range(-13,1)],(),arm)
    print('BVH poses',counts,sum(counts.values()))
    assert not errors,errors
    # Track the actual grip vertices through the stroke. Both positions
    # must be above the pivot and under the correct half of the legend.
    lever = controls['canopy_lever']
    palm = {i for face,(k,_,_) in zip(lever.faces,lever.props) if k==GRIP for i in face}
    closed = sum((lever.points[i] for i in palm),Vector())/len(palm)
    path = [rotation(lever.pivot,a) @ closed for a in range(46)]
    assert lever.pivot.y==433 and lever.pivot.z < -352
    assert all(p.y>q.y for p,q in zip(path,path[1:]))
    assert 450<closed.y<510 and 355<path[-1].y<416
    assert all(-398<p.z<-352 for p in path)
    print('Lever closed/open YZ mm',[(round(p.y,2),round(p.z,2)) for p in path[::45]])
    # Signs at the actual tip, palm pad, free edge and pedal trunnion.
    for cid,point,axis,sign in [('front_canopy_clamshell',(0,552,180),2,1),
                                ('canopy_lever',closed,1,-1),
                                ('compass_light_sw',(COMPASS_LIGHT[0],540,COMPASS_LIGHT[2]),2,1),
                                ('front_rudder_pedal_l',(-176,840,-741),1,1),
                                ('front_toe_brake_l',(-176,860,-595),1,1)]:
        b = controls[cid]
        a = b.obj['ocs_range_deg']
        v = Vector(point)
        delta = rotation(b.pivot,a) @ v-v
        gltf = Vector((delta.x,delta.z,-delta.y))
        assert sign*delta[axis]>0
        assert sign*(gltf.y if axis==2 else -gltf.z)>0
    rear = build_tub_canopy_pedals(seat_id=1,mats=s.mats)
    def bounds(st):
        ys = [(b.obj.matrix_world @ v.co).y for b in st.bodies for v in b.obj.data.vertices]
        return min(ys),max(ys)
    gap = bounds(s)[0]-bounds(rear)[1]
    assert gap>=.020-1e-6, gap
    print('Tandem clearance mm',round(gap/MM,2))


def main():
    SCRATCH.mkdir(exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    manifest = tomllib.loads((HERE/'asset_manifest.toml').read_text(encoding='utf8'))
    station = build_tub_canopy_pedals(scratch=SCRATCH)
    export(station,manifest)
    verify(station)


if __name__=='__main__':
    main()
