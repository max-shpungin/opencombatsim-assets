"""Check exported panel hardware against its actual surroundings, in mm.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import defaultdict
from hashlib import sha256
import json
from math import ceil, radians
from pathlib import Path
import struct
import sys

from mathutils import Matrix, Vector, Quaternion
from mathutils.bvhtree import BVHTree
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
sys.dont_write_bytecode = True
from verify_eyes import scene

# These controls are on other assemblies. The main assembly sweep, including
# both covered positions on every canopy linkage, remains a separate audit.
OTHER = ('front_', 'tandem_', 'canopy_lever','gear_handle','flap_lever',
         'microphone_button','chaff_flare_release_button','sight_cage_button',
         'missile_uncage_switch','flap_thumb_switch','speed_brake_switch',
         'radar_tdc','radar_elev_wheel','radar_acq_btn','throttle_','finger_lift_',
         'firing_trigger_','ejection_handgrip_', 'toe_brake_', 'rudder_pedal_l',
         'rudder_pedal_r','stick_', 'weapon_release','trim_pitch','trim_roll',
         'pitch_damper_cutoff','seat_adjust','nosewheel_steering','radar_search',
         'shoulder_harness_lock','hbu_release','hbu_squeeze','anti_g_dust_cap',
         'canopy_breaker_pin','utility_light_', 'cabin_air_', 'canopy_air_vane',
         'canopy_clamshell')


def numbers(node,key):
    return list(map(float,node[key].split(',')))


def frames(raw):
    """World GLB poses in the original cabin frame. The column bases match
    ocs_axis, including a forward (+Y) rather than rearward hinge axis."""
    size = struct.unpack_from('<I',raw,12)[0]
    doc = json.loads(raw[20:20+size])
    origin = Matrix(((1,0,0,0),(0,0,-1,0),(0,1,0,0),(0,0,0,1)))
    nodes = doc['nodes']
    named = {}
    transforms = {}
    ownership = {}
    nearest = {}
    def visit(i,world,owner,leaf):
        node = nodes[i]
        x,y,z,w = node.get('rotation',[0,0,0,1])
        shift = Vector(node.get('translation',[0]*3))*1000
        world = world @ Matrix.Translation(shift) @ Quaternion((w,x,y,z)).to_matrix().to_4x4()
        props = node.get('extras',{})
        if 'ocs_control_id' in props and not props.get('ocs_alias_of'):
            key = props['ocs_control_id']
            named[key] = props
            transforms[key] = world @ origin.transposed()
            if props.get('ocs_press_id'):
                assert props['ocs_press_id']==leaf
            else:
                leaf = key
            if not owner:
                owner = key
        ownership[node['name']] = owner or node['name']
        nearest[node['name']] = leaf
        for child in node.get('children',[]):
            visit(child,world,owner,leaf)
    for i in doc['scenes'][doc['scene']]['nodes']:
        visit(i,origin,None,None)
    return named,transforms,ownership,nearest


def motor(key,props):
    frame = props[key]
    axis = frame['ocs_axis'].upper()
    if 'ocs_travel_mm' in frame or 'ocs_pull_mm' in frame:
        delta = frame.get('ocs_travel_mm',frame.get('ocs_pull_mm'))
        if 'ocs_pull_mm' in frame:
            axis = 'Z'
        direction = Vector(tuple(float(a==axis) for a in 'XYZ'))
        for d in np.linspace(0,delta,1+ceil(abs(delta)*10)):
            yield round(float(d),3), Matrix.Translation(direction*d)
        return
    if 'ocs_stops_deg' in frame:
        sign = 1 if axis=='Y' else -1
        angles = [sign*(v-frame['ocs_pointer_deg']) for v in numbers(frame,'ocs_stops_deg')]
    elif 'ocs_gate_deg' in frame:
        side = props[frame['ocs_branch_id']]
        lateral = [(v-.5)*side['ocs_range_deg'] for v in numbers(frame,'ocs_branch_stops')]
        for a,b in zip(numbers(frame,'ocs_gate_deg'),lateral):
            for frac in np.linspace(0,1,1+max(1,ceil(max(abs(a),abs(b))))):
                q = Matrix.Rotation(radians(a*frac),4,'X') @ Matrix.Rotation(radians(b*frac),4,'Y')
                yield [round(float(a*frac),3),round(float(b*frac),3)],q
        return
    else:
        rest = frame.get('ocs_shape_rest',0. if frame['ocs_control_kind']=='guard' else .5)
        sign = frame.get('ocs_direction',-1 if frame['ocs_control_kind']=='toggle_2pos' and axis=='X' else 1)
        angles = [sign*frame['ocs_range_deg']*(k-rest) for k in
                  (numbers(frame,'ocs_stops') if 'ocs_stops' in frame else (0.,1.))]
    for a,b in zip(angles,angles[1:]):
        for d in np.linspace(a,b,1+ceil(abs(b-a))):
            yield round(float(d),4), Matrix.Rotation(radians(d),4,axis)


def path(key,props,transforms):
    # Turning and pulling are distinct stages. Only descendants of the
    # second stage rotate. In particular the pull-lock stem stays coaxial.
    strokes = list(motor(key,props))
    node = props[key]
    if 'ocs_coaxial' not in node:
        for a,q in strokes:
            yield a,q,None
        return
    other = node['ocs_coaxial']
    for alias,details in props.items():
        if details.get('ocs_alias_id')==other:
            other = alias
            break
    assert 'ocs_pull_mm' in node or 'ocs_travel_mm' in node
    assert np.allclose(transforms[key],transforms[other],atol=1e-5), (key,other)
    turns = list(motor(other,props))
    # For each travel limit and halfway, sweep the entire secondary shaft
    # in <=1 degree increments. Then test every 0.1 mm stroke at its rest
    # angle, both angular limits, the midpoint, and every calibrated stop.
    indexed = {0,len(turns)//2,len(turns)-1}
    child = props[other]
    if 'ocs_stops_deg' in child:
        angles = numbers(child,'ocs_stops_deg')
        for a in angles:
            indexed.add(min(range(len(turns)),key=lambda i:abs(turns[i][0]+a-child['ocs_pointer_deg'])))
    for i,(length,t) in enumerate(strokes):
        yield [length,0],t,None
        for j,(angle,r) in enumerate(turns):
            if angle!=0 and (i in (0,len(strokes)//2,len(strokes)-1) or j in indexed):
                yield [length,angle],t,t @ r


def seat_section(triangles,lo,hi):
    """Tighten the footprint of a conical seat at the flat mating land.

    An AABB of a tapered triangle spans the *outer* handwheel diameter
    even at the spindle end. Intersect the triangle edges with each side
    of a 2 µm slab, and include all vertices in the slab. Their convex
    hull still covers the full contact patch. Reject anything off-plane.
    """
    half = .001
    local = (lo[:,1]>=-half)&(hi[:,1]<=half)
    if not local.any():
        return
    a = triangles[local]
    b = np.roll(a,1,axis=1)
    candidates = [np.where((np.abs(a[:,:,1])<=half)[:,:,None],a,np.nan)]
    for depth in (-half,half):
        delta = b[:,:,1]-a[:,:,1]
        t = np.divide(depth-a[:,:,1],delta,out=np.full_like(delta,np.nan),where=delta!=0)
        p = a+(b-a)*t[:,:,None]
        candidates.append(np.where(((t>=0)&(t<=1))[:,:,None],p,np.nan))
    edges = np.concatenate(candidates,axis=1)
    assert np.isfinite(edges).any((1,2)).all()
    lo[local] = np.maximum(lo[local],np.nanmin(edges,axis=1))
    hi[local] = np.minimum(hi[local],np.nanmax(edges,axis=1))


def bearing(key,fixed,prop,lo,hi):
    """Allow only actual pivot lands and journal envelopes in local mm.

    lo and hi bound the intersection of a pair of per-triangle boxes, so
    accepting a contact requires that this *entire* extent lie in a bearing.
    The micron allowance absorbs GLB float and frame roundoff.
    """
    base = key.removeprefix('rear_')
    prefix = 'Instructor' if key.startswith('rear_') else 'Pilot'
    tol = .001
    def inside(lower,upper):
        return np.all(lo>=np.array(lower)-tol,axis=1) & np.all(hi<=np.array(upper)+tol,axis=1)
    def deck(r,z=0,end=0):
        return inside((-r,-r,z),(r,r,end))
    def front(r,y=0,end=0):
        return inside((-r,y,-r),(r,end,r))
    if fixed==prefix+'_Panels':
        if base.startswith('iff_digit_wheel_'):
            return inside((-2.38,-1.03,-1.03),(2.38,1.03,1.03))
        if base in ('intercom_sw','iff_code_pull_btn','iff_master_pull_btn','ejection_sequence_pull_btn'):
            travel = prop.get('ocs_travel_mm',prop.get('ocs_pull_mm'))
            size = 8.15 if base=='intercom_sw' else 12.17 if 'sequence' in base else 9.38
            return deck(size)|deck(2.64,0,travel+.98)
        if base in ('fuel_auto_balance_pull_btn','select_jett_pull_btn'):
            return deck(1.11,-2.2,-2.2)
        if base=='tacan_band_sw':
            return deck(2.64,.26,3.76)
        if base in ('tacan_channel_tens','uhf_channel_knob') or base.startswith('uhf_tuning_'):
            return deck(2.14,.26,.26)
        if base in ('gear_downlock_override','gear_flap_warning_silence'):
            return front(6)
        if prop['ocs_control_kind']=='rotary' and prop['ocs_axis']=='z':
            return deck(12.25)
    if fixed==prefix+'_Fittings':
        if base.startswith(('rwr_','sight_','video_trim')) and prop['ocs_control_kind']=='rotary':
            return front(8.81)
    if fixed==('Rear_' if key.startswith('rear_') else '')+'RadarScope_APQ159':
        if base.startswith('radar_') and prop['ocs_control_kind']=='rotary':
            return front(6.5)
    if fixed=='WindscreenBow_Front' and base=='compass_light_sw':
        return inside((-2.07,0,-3.28),(2.07,0,3.28))
    return np.zeros(len(lo),dtype=bool)


def mesh(tri):
    return BVHTree.FromPolygons(tri.reshape(-1,3).tolist(),
        np.arange(tri.size//3).reshape(-1,3).tolist(),all_triangles=True)


def hinge_test(controls,transforms,bodies):
    """Every ARC-164 door angle paired with every SET stroke sample."""
    totals = {}
    for prefix in ('','rear_'):
        lid = prefix+'uhf_preset_chart_guard'
        button = prefix+'uhf_preset_set_btn'
        def move(key):
            frame = transforms[key]
            center = np.array(frame.translation)
            base = np.array(frame.to_3x3())
            local = (bodies[key][0]-center) @ base
            for value,m in motor(key,controls):
                v = local @ np.array(m.to_3x3()).T+np.array(m.translation)
                yield value,mesh(v @ base.T+center)
        strokes = list(move(button))
        count = 0
        for a,door in move(lid):
            for s,cap in strokes:
                assert not door.overlap(cap), (lid,a,button,s)
                count += 1
        assert count>=106*19
        totals[lid] = count
    return totals


def standby_test(raw,bodies):
    """With the pitch knob in, the two miniature aircraft ride short rails.

    Check their exported slide maps against all neighboring geometry at
    0.05 mm intervals. Verify engagement by firing a ray from each end of
    the miniature through the back toward the moving face of the bearing.
    """
    size = struct.unpack_from('<I',raw,12)[0]
    nodes = {n['name']:n for n in json.loads(raw[20:20+size])['nodes']}
    totals = {}
    for prefix in ('','Rear_'):
        key = prefix+'Dial_Standby_Aircraft'
        aircraft,lo,hi = bodies[key]
        mapping = json.loads(nodes[key]['extras']['ocs_instrument'])
        source,rate,angle = mapping['slide']
        assert source=='standby_aircraft_mm' and [rate,angle]==[1,-90]
        a,b,rest = mapping['inputs'][source]
        assert a<rest<b and b-a>=3.8
        low = lo + np.array([0,0,a-rest])-.1
        high = hi + np.array([0,0,b-rest])+.1
        fixed = []
        for name,(tri,location,end) in bodies.items():
            if name==key or (location>high).any() or (end<low).any():
                continue
            mask = (tri.min(1)<=high).all(1)&(tri.max(1)>=low).all(1)
            if mask.any():
                fixed.append(tri[mask])
        tree = mesh(np.concatenate(fixed))
        radii = []
        points = aircraft.reshape(-1,3)
        for limit,s in ((lo[0],-1),(hi[0],1)):
            tips = points[np.abs(points[:,0]-limit)<.001]
            x,_,z = tips.mean(axis=0)
            radii.append(Vector((x-s*.455,hi[1],z)))
        gaps = []
        poses = np.linspace(a,b,1+ceil((b-a)*20))
        for value in poses:
            shift = Vector((0,0,value-rest))
            assert not mesh(aircraft+np.array(shift)).overlap(tree), (key,value)
            for origin in radii:
                _,_,_,d = tree.ray_cast(origin+shift,Vector((0,1,0)),.05)
                assert d is not None and .039<=d<=.041, (key,value,d)
                gaps.append(d)
        totals[key] = dict(poses=len(poses),gap_mm=[min(gaps),max(gaps)])
    return totals


def range_test(raw,bodies):
    """Every position of the planar warning strip fills a single rectangle.

    Expand that rectangle by 0.15 mm in XYZ and reject even partial crossings
    of any triangle. Axis-aligned clipping also catches a fully internal face.
    """
    size = struct.unpack_from('<I',raw,12)[0]
    nodes = {n['name']:n for n in json.loads(raw[20:20+size])['nodes']}
    result = {}
    for prefix in ('','Rear_'):
        key = prefix+'Dial_HSI_range_flag'
        mapping = json.loads(nodes[key]['extras']['ocs_instrument'])
        assert mapping['inputs']['hsi_range_flag']==[0,1,0]
        assert mapping['slide']==['hsi_range_flag',5.48,90]
        strip,lo,hi = bodies[key]
        assert np.allclose(hi-lo,[15.58,0,1.55],atol=.0001)
        low = lo - np.array([.15,.15,5.63])
        high = hi+.15
        tested = 0
        for name,(tri,location,end) in bodies.items():
            if name==key or (location>high).any() or (end<low).any():
                continue
            mask = (tri.min(1)<=high).all(1)&(tri.max(1)>=low).all(1)
            for face in tri[mask]:
                tested += 1
                polygon = list(face)
                for axis in range(3):
                    for sign,plane in ((1,low[axis]),(-1,high[axis])):
                        trimmed = []
                        for i,a in enumerate(polygon):
                            b = polygon[i-1]
                            u,v = sign*(a[axis]-plane),sign*(b[axis]-plane)
                            if (u>=0)!=(v>=0):
                                trimmed.append(a+u/(u-v)*(b-a))
                            if u>=0:
                                trimmed.append(a)
                        polygon = trimmed
                assert not polygon,(name,polygon)
        result[key] = dict(near_faces=tested,lower=low.tolist(),upper=high.tolist(),margin_mm=.15)
    return result


def sightlines(tree,opaque,xyz,owners):
    """Actual GLB silhouettes at both design eyes. Ignore the transparent
    lens and the moving needle over its own chart. Every other solid between
    an origin and the corresponding emitting mask or tick counts as cover.
    """
    result = {}
    weights = np.array([(a+.5,b+.5,8.5-a-b) for a in range(9)
                        for b in range(9-a)])/9.5
    for seat,(prefix,dy,dz) in enumerate((('',0,0),('Rear_',-1430,130))):
        eyes = [Vector((x,dy,dz)) for x in (-36,-32,-29,0,29,32,36)]

        def measure(name,points,origins,needle=None):
            hidden = defaultdict(int)
            targets = list(map(Vector,points))
            for eye in origins:
                for target in targets:
                    line = target-eye
                    _,_,i,_ = tree.ray_cast(eye,line,line.length-.035)
                    if i is not None and opaque[i]!=needle:
                        hidden[opaque[i]] += 1
            result[name] = dict(targets=len(targets),origins=len(origins),
                                rays=len(targets)*len(origins),hidden=dict(hidden))

        leans = [Vector((x,dy+y,dz+z)) for x,y,z in
                 ((110,0,0),(-110,0,0),(0,0,-145),(0,0,115),(0,180,0))]
        for lamp in ('Slow','Onspeed','Fast'):
            name = prefix+'AOA_'+lamp
            mask = np.array([n==name for n in owners])
            assert mask.any(),name
            # 45 interior samples in each exported LED triangle.
            points = (weights @ xyz[mask]).reshape(-1,3)
            measure(name,points,eyes+leans)
        # In addition to the individual light checks cover the complete
        # outer edge of the oxygen markings, including the lower LOX ring.
        for gauge in ('liters','psi'):
            name = prefix+'Needle_oxygen_'+gauge
            if gauge=='liters':
                x,y,z = (364,-748,-437) if seat else (368,682,-575.5)
                r = (28 if seat else 28.765)-5.9+.34
                angles = np.radians(np.arange(0,360,.25))
                points = np.array([x+r*np.sin(angles),np.full_like(angles,y),
                                   z+r*np.cos(angles)]).T
            else:
                angles = np.radians(np.arange(-90,90.25,.25))
                r = 18-3.2+.265
                # The separate scale seats 0.26 mm above the console face.
                a = np.radians(8.5)
                # Independently reconstruct the scale in the installed
                # rail frame, including the 16 additional pitches.
                along = 490.0125+16*9.525+18.65+r*np.cos(angles)
                out = 4.6+.26
                points = np.array([384.25+r*np.sin(angles),
                                   dy+along*np.cos(a)+out*np.sin(a),
                                   dz-515-along*np.sin(a)+out*np.cos(a)]).T
            measure(name,points,eyes,name)
    return result


def chute_sequence(name,controls,transforms,names):
    """Every tenth of a millimetre on each draw, each degree on the cam.

    Reconstruct the travel from the manual's distances, independently of
    the viewer. Keep every original 0.1 mm ferrule sample as well. Only
    the cam and downstream pieces turn at the first stop.
    """
    pre = 'Rear_' if name.startswith('rear_') else ''
    turn = name.replace('handle','twist')
    final = name.replace('handle','release')
    assert [controls[k]['ocs_chute_stage'] for k in (name,turn,final)]==[1,2,3]
    assert all(np.allclose(transforms[name],transforms[k],atol=1e-5) for k in (turn,final))
    table = ['DragChute_T_Handle','Chute_Guide_1_1','Chute_Guide_1_2',
             'DragChute_Cam','Chute_Guide_2_1','Chute_Guide_2_2','DragChute_Release']
    indices = np.array([table.index(k.removeprefix(pre).removesuffix('_Insert')) for k in names])
    assert set(indices)==set(range(7))
    groups = [np.flatnonzero(indices==i) for i in range(7)]
    stroke = 3.25*25.4
    stops = np.linspace(0,1,1+ceil(10*stroke))
    requests = ((name,np.union1d(stops,np.linspace(0,1,121))),
                (turn,np.linspace(0,1,91)),(final,stops))
    def poses():
        for action,steps in requests:
            for value in steps:
                first = value if action==name else 1.
                second = value if action==final else 0.
                angle = 90*(value if action==turn else float(action==final))
                travel = [first*(12+i*(stroke-12)/3) for i in range(4)]
                travel += [first*stroke+second*i*stroke/3 for i in range(1,4)]
                matrices = []
                for i,depth in enumerate(travel):
                    q = Matrix.Translation((0,-depth,0))
                    if i>=3:
                        q @= Matrix.Rotation(radians(angle),4,'Y')
                    matrices.append(q)
                yield [action,round(float(value),6)],matrices[0],matrices
    return groups,list(poses()),{k:len(steps) for k,steps in requests}


def verify():
    import sys
    complete='--solid-pointers' in sys.argv
    raw = (HERE/'_renders'/'before_needles.glb' if complete else HERE/'f5f_2seat.glb').read_bytes()
    _,solid,opaque,_,xyz,owners,_ = scene(raw)
    visibility = sightlines(solid,opaque,xyz,owners)
    controls,transforms,all_owners,nearest = frames(raw)
    groups = defaultdict(list)
    for i,name in enumerate(owners):
        groups[all_owners[name]].append(i)
    bodies = {}
    for name,ix in groups.items():
        tri = xyz[ix]
        bodies[name] = tri,tri.min((0,1)),tri.max((0,1))
    checks = {}
    contacts = {}
    errors = {}
    linked = {}
    independent = set()
    staged = {}
    for name,prop in sorted(controls.items()):
        base = name.removeprefix('rear_')
        if prop['ocs_control_kind']=='indicator_lamp' or base.startswith(OTHER):
            continue
        if name not in bodies:
            independent.add(name)
            continue
        world = transforms[name]
        center = np.array(world.translation)
        part = bodies[name][0]
        local = (part-center) @ np.array(world.to_3x3())
        chute = prop.get('ocs_chute_stage')==1
        if chute:
            regions,poses,counts = chute_sequence(name,controls,transforms,
                [owners[i] for i in groups[name]])
            staged[name] = counts
            last = max(row[-1].translation.length for _,_,row in poses)
        else:
            poses = list(path(name,controls,transforms))
            last = max(q.translation.length for _,q,_ in poses)
        radius = np.linalg.norm(local,axis=2).max()+last+.005
        leaf = {nearest[owners[i]] for i in groups[name]}-{name}
        child = np.array([nearest[owners[i]]!=name for i in groups[name]])
        if chute:
            assert leaf==set(counts)-{name}, (name,leaf)
        elif leaf:
            assert len(leaf)==1 and ('ocs_coaxial' in prop or 'ocs_gate_deg' in prop), (name,leaf)
            linked[name] = leaf.pop()
        if 'ocs_coaxial' in prop or 'ocs_gate_deg' in prop:
            assert name in linked
        nearby = []
        for key,(tri,lower,upper) in bodies.items():
            if key==name or np.any(lower>center+radius) or np.any(upper<center-radius):
                continue
            if len(tri)>500:
                mask = (tri.min(1)<center+radius).all(1)&(tri.max(1)>center-radius).all(1)
                tri = tri[mask]
                if not len(tri):
                    continue
            fixed = (tri-center) @ np.array(world.to_3x3())
            nearby.append((key,fixed.min((0,1)),fixed.max((0,1)),fixed.min(1),fixed.max(1),mesh(fixed)))
        hits = {}
        for label,pose,turn in poses:
            moved = local @ np.array(pose.to_3x3()).T+np.array(pose.translation)
            if chute:
                for j in range(1,7):
                    M = turn[j]
                    size = regions[j]
                    moved[size] = local[size] @ np.array(M.to_3x3()).T+np.array(M.translation)
            elif turn is not None:
                moved[child] = local[child] @ np.array(turn.to_3x3()).T+np.array(turn.translation)
            box_min,box_max = moved.min((0,1)),moved.max((0,1))
            tree = mesh(moved)
            for key,low,high,fl,fh,other in nearby:
                if np.any(high<box_min) or np.any(low>box_max):
                    continue
                pairs = tree.overlap(other)
                if pairs:
                    m,h = np.array(pairs).T
                    lo = np.maximum(moved[m].min(1),fl[h])
                    hi = np.minimum(moved[m].max(1),fh[h])
                    if prop['ocs_axis']=='y' and prop['ocs_control_kind']=='rotary':
                        seat_section(moved[m],lo,hi)
                    bad = ~bearing(name,key,prop,lo,hi)
                    if bad.any():
                        issue = dict(pose=label,lo=lo[bad].min(0).round(5).tolist(),
                                     hi=hi[bad].max(0).round(5).tolist())
                        errors.setdefault(name+' / '+key,issue)
                    mn,mx = lo.min(0),hi.max(0)
                    record = hits.setdefault(key,dict(poses=0,start=label,samples=0,lo=mn,hi=mx))
                    record['lo'] = np.minimum(record['lo'],mn)
                    record['hi'] = np.maximum(record['hi'],mx)
                    record['poses'] += 1
                    record['end'] = label
                    record['samples'] += len(pairs)
        checks[name] = len(poses)
        if hits:
            for hit in hits.values():
                for k in ('lo','hi'):
                    hit[k] = hit[k].round(4).tolist()
            contacts[name] = hits
    extra = {k for owner,row in staged.items() for k in row if k!=owner}
    assert independent==set(linked.values())|extra, (independent,linked,staged)
    pairs = hinge_test(controls,transforms,bodies)
    standby = standby_test(raw,bodies)
    warnings = range_test(raw,bodies)
    from trim_checks import verify_trim
    from instrument_audit import Export
    from deck_checks import installed
    model=Export(raw,read_art=False)
    trim=verify_trim(model)
    deck=installed(model)
    from switch_checks import verify_switches
    switches=verify_switches(model)
    from rotary_checks import verify_rotary
    rotaries=verify_rotary(model)
    from seat_checks import verify_seats
    seats=verify_seats(model)
    from hotas_checks import verify_hotas
    hotas=verify_hotas(model)
    import air_audit as aa
    air=aa.verify_air(model)
    result = dict(sha256=sha256(raw).hexdigest(),poses=checks,raw_contacts=contacts,
                  standby=standby,range_flags=warnings,sightlines=visibility,
                  linked=linked,door_press=pairs,staged=staged,total=sum(checks.values()),errors=errors,
                  trim=trim,deck=deck,switches=switches,rotaries=rotaries,seats=seats,hotas=hotas,air=air)
    report='instrument_solid.json' if complete else 'instrument_clearance.json'
    (HERE/'_renders'/report).write_text(json.dumps(result,indent=2)+'\n','utf8')
    print('Panel hardware',len(checks),len(linked),'nested axes',result['total'],'poses',
          len(contacts),'contact groups',sum(pairs.values()),'door/set pairs',
          sum(v['poses'] for v in standby.values()),'standby trim offsets',flush=True)
    print('AoA and oxygen',sum(r['rays'] for r in visibility.values()),'rays',flush=True)
    print('Flight controls',len(hotas),sum(r['positions'] for r in hotas.values()),'axis samples',flush=True)
    assert not any(r['hidden'] for r in visibility.values()),visibility
    assert len(checks)>=221 and len(linked)>=13
    assert not errors, errors


if __name__=='__main__':
    verify()
