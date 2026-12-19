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

    # Measure the installed black parts in world space after rigid batching.
    # Their backs are open against the casting, leaving only perimeter vertices.
    flap_fit,gear_fit,panel_fit = {},{},{}
    for s in ('Front','Rear'):
        stem = 'Rear_' if s=='Rear' else ''
        casting = bpy.data.objects[stem+'E3_MainPanelCasting']
        mount = bpy.data.objects[stem+'flap_position_window_bezel']
        rotor = bpy.data.objects[stem+'flap_position_indicator']
        centre = rotor.matrix_world.translation.copy()
        centre.y = casting.matrix_world.translation.y
        def radial(v):
            return 1000*((v.x-centre.x)**2+(v.z-centre.z)**2)**.5
        def gap_mm(verts):
            gap = 1000*(centre.y-max(v.y for v in verts))
            assert abs(gap)<.001,(s,gap)
            return round(gap,3)
        def depth_mm(obj,x,z):
            start = centre+Vector((x,-40,z))*.001
            hit = trees[obj][1].ray_cast(start,(0,1,0),.042)[0]
            assert hit is not None,(s,obj.name,x,z)
            return 1000*(centre.y-hit.y)
        face = depth_mm(mount,0,17)
        assert abs(face-5.5)<.001,(s,face)
        legend_gap = gap_mm([v for v in parts[mount][0] if radial(v)>14])
        bezel_gap = gap_mm([v for v in parts[mount][0] if abs(radial(v)-13)<.001])
        proud = 1000*(centre.y-min(v.y for v in parts[mount][0]))
        assert 7<=proud<=8,(s,proud)
        radii = []
        for angle in range(360):
            ray = Vector((cos(radians(angle)),0,sin(radians(angle))))
            x,_,z = ray*12.75
            assert abs(depth_mm(casting,x,z))<.001 and depth_mm(mount,x,z)>0,(s,angle)
            radius = trees[casting][1].ray_cast(centre+Vector((0,.008,0)),ray)[3]
            assert radius and .0124<radius<.01251,(s,angle,radius)
            radii.append(1000*radius)
        # Bound the full rotating envelope, including the corners between detents.
        pivot = rotor.matrix_world.translation
        radius = 1000*max((v-pivot).length for v in parts[rotor][0])
        assert radius<min(radii) and centre.y<pivot.y<centre.y+.016,(s,radius)
        flap_fit[s] = dict(mount_gap_mm=legend_gap,bezel_gap_mm=bezel_gap,
                           legend_depth_mm=round(face,3),projection_mm=round(proud,3),
                           drum_envelope_mm=round(radius,3),land_samples=len(radii),
                           radius_mm=[round(min(radii),3),round(max(radii),3)])
        gear = bpy.data.objects[stem+'landing_gear_subpanel']
        # Witness points on each acrylic wing, clear of lamps, studs and gate.
        offset = (gear.matrix_world.translation-centre)*1000
        for dx in (-34,34):
            assert abs(depth_mm(casting,offset.x+dx,offset.z))<.001
            acrylic = depth_mm(gear,offset.x+dx,offset.z)
            assert abs(acrylic-5.5)<.001,(s,acrylic)
        gear_fit[s] = dict(mount_gap_mm=gap_mm(parts[gear][0]),depth_mm=round(acrylic,3))
        print('Plate fit',s,flap_fit[s],gear_fit[s],flush=True)
        # Test installed dial envelopes as well as both hoods. Keep the
        # fasteners on the main casting clear of the engine instruments.
        hood = bpy.data.objects['Glareshield_'+s]
        aux = bpy.data.objects[stem+'AuxIntakeDoors']
        fixed = bpy.data.objects[stem+'E3_Fasteners']
        studs = [v for v in parts[fixed][0] if v.y>centre.y-.0012]
        names = [kind+side for kind in ('RPM','EGT','Nozzle') for side in ('_L','_R')]
        if not stem:
            names += ['Oil','Cabin','FuelQty','FuelFlow','Hydraulic_L','Hydraulic_R']
        dials = [bpy.data.objects[stem+'Gauge_'+name] for name in names]
        for i,dial in enumerate(dials):
            for other in dials[:i]+[aux]:
                assert not trees[dial][1].overlap(trees[other][1]),(dial.name,other.name)
            box = trees[dial][0]
            if not stem:
                radius = (box[0][1]-box[0][0])/2
                assert abs(radius*2000-(37.5 if 'Hydraulic' in dial.name else 57))<.001
            for point in studs:
                x,_,z = point-dial.matrix_world.translation
                if stem:
                    assert abs(x)>.030165 or abs(z)>.030165,dial.name
                else:
                    assert x*x+z*z>radius*radius,dial.name
        for item in [mount,gear,aux,*dials]:
            assert not trees[hood][1].overlap(trees[item][1]),(hood.name,item.name)
        panel_fit[s] = dict(dials=len(dials),hood_checks=len(dials)+3,
                            outboard_mm=round(max(trees[o][0][0][1] for o in dials)*1000,3))
        print('Main panel',s,panel_fit[s],flush=True)
        prefix = s.lower()+'_'
        sweep(bpy.data.objects['EjectionSeat_'+s],[('rest',Matrix.Identity(4))])
        pitch = controls[prefix+'stick_pitch_roll']
        p = pitch.matrix_world.translation
        # A world-Y separating plane between the complete stick and the
        # fixed rack gives a conservative distance bound at every roll.
        rack = [bpy.data.objects[stem+key] for key in
                ('Pedestal frame','Center pedestal','Card_sleeves' if stem else 'Pedestal breakers',
                 'Rudder adjustment','AN ARC-164 UHF','AN ARN-118 TACAN','Intercom','Navigation mode')]
        rack.append(bpy.data.objects['Sequence selector' if stem else 'Communication antenna'])
        for name in ('pitch','scale','cursor','bright','video','pers'):
            knob = controls[stem.lower()+'radar_'+name+'_knob']
            assert not trees[rack[0]][1].overlap(trees[knob][1]),knob.name
        panel_fit[s]['radar_knob_clearances_checked'] = 6
        if stem:
            case = bpy.data.objects['Rear_RadarScope_APQ159']
            assert not trees[rack[0]][1].overlap(trees[case][1])
            panel_fit[s]['repeater_to_rack_gap_mm'] = round(
                1000*(trees[case][0][2][0]-trees[rack[0]][0][2][1]),3)
            assert panel_fit[s]['repeater_to_rack_gap_mm']>0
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
                if key.endswith('uhf_preset_chart_guard'):
                    # The covered SET switch, tray, rolled lip, bearing and
                    # pin have finite clearances even at the pivot itself.
                    ignore = []
                if 'canopy_lever' in key or 'rudder' in key:
                    ignore.append('SillFittings_'+s)
                sweep(o,((j,rotation(o.matrix_world.translation,start+(end-start)*j/samples))
                         for j in range(samples+1)),ignore)
        for side in 'lr':
            grip = controls[prefix+'ejection_handgrip_'+side]
            sweep(grip,((a,rotation(grip.matrix_world.translation,a)) for a in range(0,64,7 if quick else 1)),
                  [grip.parent.name])
            # The ordinary rudder sweep above keeps the brake neutral.
            # Check its nested stroke against all other parts, including
            # the sill fittings, at every integer rudder angle as well.
            pedal = controls[prefix+'rudder_pedal_'+side]
            brake = controls[prefix+'toe_brake_'+side]
            assert brake.parent==pedal and brake['ocs_axis']==pedal['ocs_axis']=='x'
            assert pedal['ocs_range_deg']==-32 and brake['ocs_range_deg']==-13
            foot = pedal.matrix_world.translation
            axle = brake.matrix_world.translation
            assert abs((axle-foot).length-.078)<1e-6
            tip = axle+Vector((0,.02,.148))
            assert (rotation(foot,-16)@axle).y>axle.y+.020
            assert (rotation(axle,-13)@tip).y>tip.y+.030
            rudders = range(-16,17,16 if quick else 1)
            brakes = (0,-6,-13) if quick else range(0,-14,-1)
            sweep(brake,(((rudder,toe),rotation(foot,rudder)@rotation(axle,toe))
                         for rudder in rudders for toe in brakes),[pedal.name])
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
                  flap_fit=flap_fit,gear_fit=gear_fit,panel_fit=panel_fit,
                  enclosure_contacts=enclosure_contacts(parts,trees,controls),
                  closed_canopy=contact,full_forward_pedestal_gap_min_mm=forward_gaps,
                  poses=counts,total=sum(counts.values()),unintended=errors)
    (out/'clearance.json').write_text(json.dumps(result,indent=2))
    return errors


def enclosure_contacts(parts,trees,controls):
    """Test the clearances inside the normally excluded mounted pairs.

    All witness points use Blender coordinates in mm. Both toe and crank
    rotate together about X, so their axial gap holds throughout rudder travel.
    The heel-to-toe offset is tested separately over the brake stroke.
    """
    result = {}
    def hit(name,origin,direction):
        body = bpy.data.objects[name]
        point = trees[body][1].ray_cast(Vector(origin)*.001,Vector(direction),.1)[0]
        assert point is not None,(name,origin,direction)
        return point*1000
    lid = controls['tandem_canopy'].name
    for sign,side in ((-1,'l'),(1,'r')):
        axis = Vector((sign*435,-1833,-218))
        r = axis.z-hit('HingePins',axis-Vector((0,0,24)),(0,0,1)).z
        assert abs(r-7)<.01,(sign,r)
        radii = []
        for angle in range(39):
            v = Matrix.Rotation(radians(-angle),3,'X')@Vector((0,0,-1))
            radii.append((hit(lid,axis+24*v,-v)-axis).length)
        assert 13.8<min(radii)<=max(radii)<14.01,(sign,radii)
        result['hinge_'+side] = dict(pin_radius_mm=round(r,3),poses=len(radii),
              min_journal_radius_mm=round(min(radii),3))
        for seat,label in enumerate(('Front','Rear')):
            tub = 'CockpitTub_'+label
            dy,dz = -1430*seat,130*seat
            # At the centre of the saddle, and on each side of the tongue.
            pin = Vector((407*sign,248+dy,-247+dz))
            p = pin+Vector((0,0,6.5))
            gap = hit(lid,p,(0,0,1)).z-hit(tub,p,(0,0,-1)).z
            assert .95<gap<1.3,(tub,side,gap)
            sides = []
            for d in (-1,1):
                p = pin+Vector((0,d*13,11))
                sides.append(d*(hit(tub,p,(0,d,0)).y-hit(lid,p,(0,-d,0)).y))
            assert all(abs(x-5)<.01 for x in sides),(tub,side,sides)
            # Across the dark back and the riveted flange of each open
            # pressing. These samples must land short of the pressure skin.
            windows = ((105,254,-376),(529,668,-312)) if sign<0 else (
                      (80,233,-359),(529,668,-317))
            depths = []
            for a,b,h in windows:
                def x(y,z):
                    return sign*hit(tub,(sign*410,y+dy,z+dz),(sign,0,0)).x
                wall,back,rib = x(a-3,h-57),x(a+20,h-57),x(b-36,h-35)
                assert abs(wall-435)<.01 and abs(back-448.5)<.01 and abs(rib-437)<.01,(
                       tub,side,a,wall,back,rib)
                depths.append(round(back-wall,3))
            pedal = controls[label.lower()+'_rudder_pedal_'+side]
            brake = controls[label.lower()+'_toe_brake_'+side]
            foot,axle = pedal.matrix_world.translation,brake.matrix_world.translation
            land = min(abs(v.x-axle.x) for v in parts[pedal][0] if v.z>foot.z+.045)
            end = max(abs(v.x-axle.x) for v in parts[brake][0])
            gap_x = (land-end)*1000
            assert .5<gap_x<.61,(tub,side,gap_x)
            clearances = []
            for toe in range(0,-14,-1):
                turn = rotation(axle,toe)
                clearances.append(1000*(min((turn@v).z for v in parts[brake][0])-foot.z)-16)
            assert min(clearances)>40,(tub,side,clearances)
            result[label+'_'+side] = dict(saddle_gap_mm=round(gap,3),
                  tongue_gap_mm=[round(x,3) for x in sides],liner_depth_mm=depths,
                  toe_axial_clearance_mm=round(gap_x,3),
                  toe_to_heel_min_mm=round(min(clearances),3))
    print('Enclosure',result,flush=True)
    return result
