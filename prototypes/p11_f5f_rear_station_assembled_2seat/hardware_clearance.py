"""Part-level contact checks in the original authoring frames.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from pathlib import Path
import sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def inspect_stick(rig):
    """Reuse the original B-8 acceptance exercises at installed resolution.

    The assembled sweep against the surrounding real structure remains in
    clearance.inspect. This extra sweep uses the local boot mounting plane
    to check the wiper and journal pair with both axes displaced.
    """
    path = Path(__file__).resolve().parent.parent/'p10b_f5e_b8_flight_stick_boot'
    sys.path.insert(0,str(path))
    try:
        import generate_f5e_b8_stick as check
    finally:
        sys.path.pop(0)
    check.directions(rig)
    check.internal(rig)
    check.seams(rig)
    bed = [Vector((x,y,-133)) for x,y in ((-150,-150),(150,-150),(150,150),(-150,150))]
    check.sweep(rig,check.tree(bed,[(0,1,2),(0,2,3)]))
    rocker = rig.bodies['radar_search']
    stem = {i for f,row in zip(rocker.faces,rocker.surface) if row[0]=='search stem' for i in f}
    cap = [tri for tri in check.triangles(rocker) if stem.isdisjoint(tri)]
    depths = []
    for i in range(27):
        pose = check.motion(rocker,i/26)
        axis = pose.to_3x3() @ Vector((0,0,1))
        pts = [pose @ p for p in rocker.points]
        shoulder = max((pts[k]-rocker.pivot).dot(axis) for k in stem)
        face = BVHTree.FromPolygons(pts,cap,all_triangles=True)
        depth = face.ray_cast(rocker.pivot,axis)[3]
        assert depth and shoulder-depth>.83, (rig.suffix,i,depth)
        depths.append(shoulder-depth)
    return dict(signs=9,switch_poses=238,pitch_roll=575,hem_samples=256,
                rocker_poses=len(depths),min_rocker_post_mm=round(min(depths),4))


def inspect_drum(root):
    """Both ends must turn down onto the sloping tray of Fig 1-31."""
    from f5e_cockpit.f2_console import tray_height
    def surfaces(obj):
        xform = root.matrix_world.inverted() @ obj.matrix_world
        pts = [(xform@v.co)*1000 for v in obj.data.vertices]
        faces = [tuple(t.vertices) for t in obj.data.loop_triangles]
        return pts,faces,BVHTree.FromPolygons(pts,faces,all_triangles=True)

    case, = (o for o in root.children if o.name.startswith('Rolled quadrant'))
    v,f,tree = surfaces(case)
    for i,j in tree.overlap(tree):
        assert not set(f[i]).isdisjoint(f[j]),(i,j)
    assert all(t.area>1.e-10 and t.normal.dot(sum(
        (case.data.corner_normals[k].vector for k in t.loops),Vector()))>0
        for t in case.data.loop_triangles)
    for side in (-1,1):
        y = max((p.y for p in v),key=lambda u:side*u)
        heights = [p.z-tray_height(p.y) for p in v if abs(p.y-y)<.002]
        assert 84<y*side<97 and abs(min(heights))<.01 and 8<max(heights)<14,heights
    assert min(p.z-tray_height(p.y) for p in v)>-.01
    lands = [o for o in root.children if o.name.startswith('Recessed screw')
             and abs(1000*o.location.x-57)<.01]
    bridges = [o for o in root.children if o.name.startswith('Gate bridge')]
    assert len(lands)==2 and len(bridges)==4
    assert all(tree.overlap(surfaces(o)[2]) for o in lands+bridges)


def inspect_power(g,root):
    """Check each contact on the authored pressure surfaces before batching.

    Mark a bearing by its actual two parts, never by an exclusion of the
    complete grip or tray. The aft handles receive the same stationary
    tray after the second casting has been assembled.
    """
    from math import radians
    from mathutils import Matrix
    import bpy
    from f5e_cockpit.f2_power import TRACK, SLIDE
    bpy.context.view_layer.update()
    inspect_drum(root)

    def parts(obj,all_parts=False):
        vertices,faces,names = [],[],[]
        for o in (obj.children_recursive if all_parts else obj.children):
            if o.type!='MESH':
                continue
            transform = obj.matrix_world.inverted() @ o.matrix_world
            offset = len(vertices)
            vertices.extend((transform @ v.co)*1000 for v in o.data.vertices)
            for tri in o.data.loop_triangles:
                faces.append(tuple(offset+k for k in tri.vertices))
                names.append(o.name.split('.')[0])
        return vertices,faces,names

    def sweep(control,fixed,transforms,bearings,all_parts=False):
        p,tri,part = parts(control,all_parts)
        fixed_pts,tris,land = parts(fixed)
        tree = BVHTree.FromPolygons(fixed_pts,tris,all_triangles=True)
        # All defined seats are now physically bored or slotted. First
        # prove both sides of each pair exist and then reject *every*
        # intersection. The independent exported sweep measures their
        # working radial/axial engagement against the browser matrices.
        for a,b in bearings:
            assert a in part and b in land,(control.name,a,b)
        for i,t in enumerate(transforms):
            pts = [t @ a for a in p]
            moving = BVHTree.FromPolygons(pts,tri,all_triangles=True)
            contacts = {(part[a],land[b]) for a,b in moving.overlap(tree)}
            assert not contacts,(control.name,i,contacts,bearings)
            if control.name.endswith('flap_thumb_switch'):
                # Running clearances at the shoe lips, both end stops and
                # at the sliding bed. Inspect the evaluated vertices.
                shoe = [TRACK.transposed() @ (a-SLIDE) for a in pts]
                neck = [v for v in shoe if 1.8<v.x<2.7]
                foot = [v for v in shoe if v.x<1.8]
                overlap = max(abs(v.z) for v in foot)-2.8
                assert abs(overlap-.58)<.002 and min(v.x for v in foot)>.569
                assert 3.54-max(abs(v.z) for v in foot)>.159
                assert 1.91-max(v.x for v in foot)>.169
                assert max(abs(v.y) for v in shoe)<12.54
                assert all(abs(v.z)<2.62 for v in neck)
        return dict(samples=i+1,intersections=0,bearings=sorted('/'.join(pair) for pair in bearings))

    channels = {}
    for seat in ('','Rear_'):
        for side in ('L','R'):
            arm = bpy.data.objects[seat+'ThrottleLever_'+side]
            base = Matrix.Translation(arm.location*1000)
            cid = arm['ocs_control_id']
            channels[cid] = sweep(arm,root,(base@Matrix.Rotation(radians(t),4,'X')
                for t in range(-29,30)),{('Journal sleeve','Cross shaft')},True)
            for o in arm.children:
                if o.type!='EMPTY':
                    continue
                translation = o.location*1000
                alias = None
                if o.get('ocs_alias_of'):
                    alias,o = o,o.children[0]
                    assert alias['ocs_alias_of']==o['ocs_control_id']
                key = o['ocs_control_id'].removeprefix('rear_')
                origin = Matrix.Translation(translation)@o.matrix_basis.to_3x3().to_4x4()
                if 'lift' in key:
                    assert not seat and alias
                    bearings = {('Journal sleeve','Pivot pin')}
                    def move(t):
                        return Matrix.Rotation(radians(20*t),4,'X')
                elif key=='speed_brake_switch':
                    bearings = {('Concave brake bow','Rocker recess')}
                    def move(t):
                        return Matrix.Rotation(radians(12*(t-.5)),4,'Z')
                elif key=='flap_thumb_switch':
                    bearings = {('Captured slide','Slot bed'),('Captured slide','Rolled guide')}
                    def move(t):
                        return Matrix.Translation(TRACK @ Vector((0,(t-.5)*8.4/TRACK[1][1],0)))
                else:
                    bearings = {dict(missile_uncage_switch=('Uncage cap','Rolled lip'),
                        microphone_button=('Microphone cap','Rolled lip'),
                        chaff_flare_release_button=('Ferrule','Rear barrel'),
                        sight_cage_button=('Cage key','Rocker wing'))[key]}
                    def move(t):
                        axis = o['ocs_axis']
                        return Matrix.Translation(Vector((axis=='x',axis=='y',0))*o['ocs_travel_mm']*t)
                result = sweep(o,arm,(origin@move(t/20) for t in range(21)),bearings)
                if key=='flap_thumb_switch':
                    result.update(lip_overlap_mm=.58,bed_mm=.08,end_gap_mm_min=.275,
                                  side_gap_mm=.16,rail_slope_deg=-16,fore_aft_mm=8.4)
                channels[o['ocs_control_id']] = result
                if alias:
                    channels[alias['ocs_control_id']] = dict(shared_with=o['ocs_control_id'])
    paddle = bpy.data.objects['flap_lever']
    pin = bpy.data.objects['Gate shutter']
    axis = paddle.location*1000
    # The two land centres are in the same fixed frame as the flap lever.
    ends = [o for o in root.children if o.name.startswith('Flap trunnion')]
    assert len(ends)==2 and all((o.location*1000-axis).length<.001 for o in ends)
    for sign in (-1,1):
        high = max(sign*v.co.x for v in pin.data.vertices)*1000
        low = min(sign*v.co.x for o in ends for v in o.data.vertices if v.co.x*sign>0)*1000
        assert high-low>.48
        radial = min(v.co.yz.length for o in ends for v in o.data.vertices)*1000
        assert radial>5.79
    for station in ('','rear_'):
        channels[station+'flap_lever'] = dict(journal_mm=5.5,bore_mm=5.8,overlap_mm=.49)
    return channels
