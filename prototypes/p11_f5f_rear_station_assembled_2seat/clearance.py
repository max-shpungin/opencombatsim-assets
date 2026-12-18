"""Sweep the assembled Blender meshes in metres before joining the fixed panels.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
from math import radians, cos, sin
from collections import Counter
import bpy
import numpy as np
from seams import check_seams, SEAM_PARTS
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
    forward_gaps = {}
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

    # Check the actual mounting land at one-degree intervals on both castings.
    # Cast along Y through the flange and radially out from the drum at mid-depth.
    flap_fit = {}
    for s in ('Front','Rear'):
        stem = 'Rear_' if s=='Rear' else ''
        casting = bpy.data.objects[stem+'E3_MainPanelCasting']
        mount = bpy.data.objects[stem+'flap_position_window_bezel']
        centre = bpy.data.objects[stem+'flap_position_indicator'].matrix_world.translation.copy()
        centre.y = casting.matrix_world.translation.y
        gap = centre.y-max(v.y for v in parts[mount][0])
        assert abs(gap)<1e-6,(s,gap)
        radii = []
        for angle in range(360):
            ray = Vector((cos(radians(angle)),0,sin(radians(angle))))
            start = centre + ray*.0138 - Vector((0,.040,0))
            for part in (mount,casting):
                hit = trees[part][1].ray_cast(start,(0,1,0),.041)[0]
                assert hit is not None,(s,part.name,angle)
            radius = trees[casting][1].ray_cast(centre+Vector((0,.008,0)),ray)[3]
            assert radius and .0124<radius<.01251,(s,angle,radius)
            radii.append(1000*radius)
        flap_fit[s] = dict(mount_gap_mm=round(1000*gap,4),land_samples=len(radii),
                           radius_mm=[round(min(radii),3),round(max(radii),3)])
        print('Flap flange',s,flap_fit[s],flush=True)
        prefix = s.lower()+'_'
        sweep(bpy.data.objects['EjectionSeat_'+s],[('rest',Matrix.Identity(4))])
        pitch = controls[prefix+'stick_pitch_roll']
        p = pitch.matrix_world.translation
        # A world-Y separating plane between the complete stick and the
        # fixed rack gives a conservative distance bound at every roll.
        rack = [bpy.data.objects[('Rear_' if s=='Rear' else '')+key] for key in
                ('Pedestal frame','Center pedestal','Pedestal breakers','Rudder adjustment',
                 'AN ARC-164 UHF','AN ARN-118 TACAN')]
        tips = mesh([pitch,*pitch.children_recursive])[0]
        aft_face = min(v.y for v in mesh(rack)[0])
        poses = [rotation(p,-11)@rotation(p,roll,'Y') for roll in range(-12,13)]
        full = max((pose@v).y for pose in poses for v in tips)
        forward_gaps[s] = round((aft_face-full)*1000,3)
        assert forward_gaps[s]>0,forward_gaps
        print('Full-forward rack clearance, mm',s,forward_gaps[s],flush=True)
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
    closed = {}
    for name in SEAM_PARTS:
        vertices, faces = parts[bpy.data.objects[name]]
        closed[name] = np.array(vertices,dtype=float)[np.array(faces)]
    contact = check_seams(closed)
    if contact['overlaps']:
        errors['closed_canopy_coplanar'] = contact['overlaps']
    print('Intersections',errors,flush=True)
    result = dict(method='BVHTree mesh overlap before fixed batching. Rest seats, one-degree sweeps, simultaneous pitch and roll.',
                  exclusions='Mounted bearings, stick boot socket, throttle gates, hinge pins and closed canopy sealing faces.',
                  flap_fit=flap_fit,closed_canopy=contact,full_forward_pedestal_gap_min_mm=forward_gaps,
                  poses=counts,total=sum(counts.values()),unintended=errors)
    (out/'clearance.json').write_text(json.dumps(result,indent=2))
    return errors
