"""Sweep the assembled Blender meshes in metres before joining the fixed panels.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
from math import radians
from collections import Counter
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


def rotation(pivot,angle,axis='X'):
    return Matrix.Translation(pivot) @ Matrix.Rotation(radians(angle),4,axis) @ Matrix.Translation(-pivot)


def inspect(out, quick=False):
    bpy.context.view_layer.update()
    parts = {}
    controls = {}
    for obj in bpy.context.scene.objects:
        if 'ocs_control_id' in obj:
            controls[obj['ocs_control_id']] = obj
        if obj.type=='MESH':
            parts[obj] = ([obj.matrix_world @ v.co for v in obj.data.vertices],
                          [tuple(f.vertices) for f in obj.data.loop_triangles])
    # Build once per rigid obstacle, with conservative bounds for broad phase.
    def bounds(points):
        return [(min(axis),max(axis)) for axis in zip(*points)]
    trees = {o:(bounds(pts),BVHTree.FromPolygons(pts,f,all_triangles=True))
             for o,(pts,f) in parts.items()}
    errors = {}
    counts = {}
    def mesh(objects):
        pts,faces,names = [],[],[]
        for o in objects:
            if o not in parts:
                continue
            v,f = parts[o]
            offset = len(pts)
            pts.extend(v)
            faces.extend((a+offset,b+offset,c+offset) for a,b,c in f)
            names.extend([o.name]*len(f))
        return pts,faces,names

    def sweep(root,poses,exclude=()):
        group = [root,*root.children_recursive]
        key = root.get('ocs_control_id',root.name)
        pts,faces,tags = mesh(group)
        obstacles = [(o.name,*trees[o]) for o in parts if o not in group and o.name not in exclude]
        hits = Counter()
        for i,(label,mat) in enumerate(poses):
            xyz = [mat @ p for p in pts]
            tree = BVHTree.FromPolygons(xyz,faces,all_triangles=True)
            extent = bounds(xyz)
            for name,box,fixed in obstacles:
                if any(x[0]>y[1] or x[1]<y[0] for x,y in zip(box,extent)):
                    continue
                # At closure only the coincident sealing surfaces may meet.
                if key=='tandem_canopy' and label==0 and name in ('Weatherstrip','WindscreenBow_Front'):
                    continue
                for a,b in tree.overlap(fixed):
                    k = tags[a]+' / '+name
                    if not hits[k]:
                        point = [round(t*1000,1) for t in xyz[faces[a][0]]]
                        errors[k] = [label,point]
                    hits[k] += 1
        counts[key]=i+1
        print('Sweep',key,i+1,dict(hits),flush=True)

    for s in ('Front','Rear'):
        prefix = s.lower()+'_'
        sweep(bpy.data.objects['EjectionSeat_'+s],[('rest',Matrix.Identity(4))])
        pitch = controls[prefix+'stick_pitch_roll']
        p = pitch.matrix_world.translation
        assert (rotation(p,-11) @ (p+Vector((0,0,.3)))).y>p.y
        sweep(pitch,(((i,j),rotation(p,i)@rotation(p,j,'Y'))
                     for i in range(-11,12,11 if quick else 1)
                     for j in range(-12,13,12 if quick else 1)),['CanvasBoot_'+s])
        for side in 'lr':
            lever = controls[prefix+'throttle_'+side]
            sweep(lever,((a,rotation(lever.matrix_world.translation,a)) for a in range(-29,30,29 if quick else 1)),
                  [lever.parent.name])
        for o in list(controls.values()):
            if o.get('ocs_seat_id')!=int(s=='Rear'):
                continue
            key = o['ocs_control_id']
            if o['ocs_control_kind']=='guard' or key in ('gear_handle','rear_gear_handle','canopy_lever','rear_canopy_lever') or 'rudder_pedal_' in key and key.endswith(('_l','_r')):
                span = int(o['ocs_range_deg'])
                start = -16 if 'rudder' in key else 0
                end = 16 if start else -42 if 'gear_handle' in key else span
                samples = 3 if quick else abs(end-start)
                ignore = [o.parent.name] if o.parent and o.parent.type=='MESH' else []
                if 'canopy_lever' in key or 'rudder' in key:
                    ignore.append('SillFittings_'+s)
                sweep(o,((j,rotation(o.matrix_world.translation,start+(end-start)*j/samples))
                         for j in range(samples+1)),ignore)
        for side in 'lr':
            grip = controls[prefix+'ejection_handgrip_'+side]
            sweep(grip,((a,rotation(grip.matrix_world.translation,a)) for a in range(0,64,7 if quick else 1)),
                  [grip.parent.name])
    canopy = controls['tandem_canopy']
    q = Vector((0,.552,.18))
    assert (rotation(canopy.matrix_world.translation,38) @ q).z>q.z
    sweep(canopy,((a,rotation(canopy.matrix_world.translation,a)) for a in range(0,39,2 if quick else 1)),["HingePins"])
    print('Intersections',errors,flush=True)
    result = dict(method='BVHTree mesh overlap before fixed batching. Rest seats, one-degree sweeps, simultaneous pitch and roll.',
                  exclusions='Mounted bearings, stick boot socket, throttle gates, hinge pins and closed canopy sealing faces.',
                  poses=counts,total=sum(counts.values()),unintended=errors)
    (out/'clearance.json').write_text(json.dumps(result,indent=2))
    return errors
