"""Check actuator pairs using the matrices measured in the offline review packet.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import Counter
from functools import lru_cache
from itertools import combinations
import json
from pathlib import Path
import sys

from mathutils import Matrix
from mathutils.bvhtree import BVHTree
import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
from instrument_audit import Export


def frame(seq):
    a = np.asarray(seq, dtype=np.float64).reshape((4, 4)).T
    assert np.allclose(a[3], [0, 0, 0, 1])
    assert np.allclose(a[:3,:3].T @ a[:3,:3], np.eye(3), atol=1e-6)
    assert np.linalg.det(a[:3,:3]) > .99999
    return a


def dense(samples, count):
    """Include all measured states and intermediate rigid poses on the shortest arc."""
    values = np.array(samples['values'])
    frames = list(map(frame, samples['frames']))
    assert len(values) == len(frames) and np.all(np.diff(values) > 0)
    if count <= len(values):
        return frames
    arc = [Matrix(f[:3,:3]).to_quaternion() for f in frames]
    out = []
    for v in np.union1d(values, np.linspace(0,1,count)):
        j = min(np.searchsorted(values, v, side='right')-1, len(values)-2)
        s = (v-values[j])/(values[j+1]-values[j])
        if s <= 1.e-7 or s >= 1-1.e-7:
            out.append(frames[j+round(s)])
            continue
        p = (1-s)*frames[j]+s*frames[j+1]
        p[:3,:3] = np.array(arc[j].slerp(arc[j+1], float(s)).to_matrix())
        out.append(p)
    return out


def placed(f, p):
    return f @ p[:3,:3].T + 1000*p[:3,3]


def bodies(model, data):
    """Attach each triangle to its nearest real control, keeping rigid descendants."""
    parent = {model.nodes[i]['name']:n['name'] for n in model.nodes for i in n.get('children', [])}
    extras = {n['name']: n.get('extras', {}) for n in model.nodes}
    labels = {k:v['ocs_control_id'] for k,v in extras.items()
              if 'ocs_control_id' in v and 'ocs_alias_of' not in v}
    assert set(labels.values()) == set(data)
    def chain(name):
        while name:
            if name in labels:
                yield labels[name]
            name = parent.get(name)
    rest = {id: frame(data[id]['zero']) @ np.linalg.inv(model.transforms[name])
            for name,id in labels.items()}
    geometry = {id: [] for id in data}
    for p in model.parts:
        ids = list(chain(p.node))
        if not ids:
            continue
        # A descendant can itself start at a non-zero rest angle. Restore
        # that physical pose before applying the ancestor's measured delta.
        q = ids[0]
        f = placed(p.xyz[p.faces], rest[q])
        for id in ids:
            # The independent trigger readout starts on the raised,
            # locked grip. Its parent sweep starts stowed and carries
            # that trigger through the whole ascent before it can move.
            if '_firing_trigger_' in q and '_ejection_handgrip_' in id:
                geometry[id].append(placed(p.xyz[p.faces],rest[id]))
            else:
                geometry[id].append(f)
    for name,id in labels.items():
        if extras[name]['ocs_control_kind'] == 'indicator_lamp':
            continue
        assert geometry[id], id
        relatives = set(chain(name))
        yield id, extras[name], relatives, np.concatenate(geometry[id])


def guarded(ids):
    """Map every cover to its enclosed operator and the sampling resolution."""
    result = {}
    for key in ids:
        if not key.endswith('_guard'):
            continue
        stem = key.removesuffix('_guard')
        if stem.endswith('uhf_preset_chart'):
            control, count = stem.removesuffix('chart')+'set_btn', 19
        else:
            control, count = ('cabin_press_ram_dump_sw' if stem=='cabin_press' else stem+'_sw'), 35
        assert control in ids, key
        result[key] = control, count
    return result


def chutes(model,report):
    """Use each rigid tube's measured matrix, including the two nested
    actuators and the labels carried by the terminal grip. Retain all
    three sets of positions for the control-pair collision pass.
    """
    paths,proof = {},{}
    for pre in ('','rear_'):
        handle,cam,grip = [pre+'drag_chute_'+key for key in ('handle','twist','release')]
        trace = report[handle]
        pieces = trace['parts']
        assert len(pieces)==7 and set(trace['states'])=={handle,cam,grip}
        local,metal = [],[]
        for j,name in enumerate(pieces):
            inv = np.linalg.inv(model.transforms[name])
            parts = [p for p in model.parts if p.node in (name,name+'_Insert')]
            local.append(placed(np.concatenate([p.xyz[p.faces] for p in parts]),inv))
            metal.append(placed(np.concatenate([p.xyz for p in parts
                         if p.material.startswith(('CADMIUM_CHRO','Parkerized'))]),inv))
        pivot = 1000*model.transforms[pieces[0]][:3,3]
        # The ferrule surrounds a stationary centre pin. Include the
        # blind socket in the last rod even during a partial first pull.
        fixture=('Instructor' if pre else 'Pilot')+'_Fittings'
        centre=np.concatenate([p.xyz-pivot for p in model.parts if p.node==fixture])
        pin=centre[(np.linalg.norm(centre[:,:2],axis=1)<1.52)&(abs(centre[:,2])<15.01)]
        pin_r=np.linalg.norm(pin[:,:2],axis=1)
        assert np.all(abs(pin_r-1.51)<.002)
        assert len(np.unique(pin[:,:2].round(3),axis=0))==10
        assert abs(pin[:,2].min()+15.)<.002 and abs(pin[:,2].max()+.17)<.002
        for name,series in trace['states'].items():
            gap,lap = [],[]
            axial,radial = [],[]
            poses = paths[name] = []
            assert len(series)>=(91 if name==cam else 84), name
            for row in series:
                transforms = [frame(raw) for raw in row['transforms']]
                assert len(transforms)==7
                motion = [placed(f,m) for f,m in zip(local,transforms,strict=True)]
                poses.append(np.concatenate(motion))
                u = row['u']
                first = u if name==handle else 1.
                second = u if name==grip else 0.
                turn = u if name==cam else float(name==grip)
                grip_mm = 3.25*25.4*(first+second)
                pts = []
                for j,(geometry,m) in enumerate(zip(metal,transforms,strict=True)):
                    shift = 1000*m[:3,3]-pivot
                    assert np.linalg.norm(shift[:2])<.002, (name,j,u,shift)
                    assert np.linalg.norm(m[:3,2]-[0,0,1])<.00001
                    angle = np.degrees(np.arctan2(-m[1,0],m[0,0]))
                    assert abs(angle-(90*turn if j>=3 else 0))<.001, (name,j,u,angle)
                    pts.append(placed(geometry,m)-pivot)
                assert abs(shift[2]-grip_mm)<.002,(name,u,shift,grip_mm)
                # At any in-plane rotation the inscribed circle of the
                # outer bore must contain the complete inner section.
                for a,b in zip(pts,pts[1:]):
                    r = np.linalg.norm(a[:,:2],axis=1)
                    inner = np.unique(a[np.isclose(r,r.min(),atol=.002),:2].round(3),axis=0)
                    assert len(inner)==16, (name,len(inner))
                    gap.append(r.min()*np.cos(np.pi/16)-np.linalg.norm(b[:,:2],axis=1).max())
                    lap.append(min(a[:,2].max(),b[:,2].max())-max(a[:,2].min(),b[:,2].min()))
                rod=pts[-1]
                cavity=rod[np.linalg.norm(rod[:,:2],axis=1)<1.91]
                assert len(np.unique(cavity[:,:2].round(3),axis=0))==16
                assert abs(cavity[:,2].min()-rod[:,2].min())<.002
                radial.append(np.linalg.norm(cavity[:,:2],axis=1).min()*np.cos(np.pi/16)-pin_r.max())
                axial.append(cavity[:,2].max()-pin[:,2].max())
                if name!=handle:
                    assert cavity[:,2].min()-pin[:,2].max()>68.
            assert min(gap)>.05 and min(lap)>3.5,(name,min(gap),min(lap))
            assert min(radial)>.33 and min(axial)>.97,(name,min(radial),min(axial))
            proof[name] = dict(frames=len(poses),min_radial_gap_mm=float(min(gap)),
                               min_overlap_mm=float(min(lap)),active_guides=7,
                               center_gap_mm=float(min(radial)),blind_end_mm=float(min(axial)),
                               clockwise_deg=90 if name==cam else 0,
                               grip_stroke_mm=0 if name==cam else 3.25*25.4)
    return paths,proof


def audit(model, data, articulated=None, hatches=None):
    from hood_audit import FORE,REAR,MEMBERS,touch_only
    assert hatches and set(hatches)==set(MEMBERS)
    guards = guarded(data)
    steps = {id:106 for id in guards}
    steps.update({v:n for v,n in guards.values()})
    drivers = {}
    table = {}
    for id, e, family, body in bodies(model, data):
        assert (id in guards) == (e['ocs_control_kind']=='guard'), id
        f = placed(body, np.linalg.inv(frame(data[id]['zero'])))
        frames = dense(data[id], steps.get(id, 11))
        if id in steps:
            assert len(frames) == steps[id], (id, len(frames))
            if id in guards:
                angle = np.radians(-np.arange(106))
                # All eleven pins are parallel to cabin X. The leading
                # edge turns out from the plate, then up past horizontal.
                local = [p[:3,:3] @ frames[0][:3,:3].T for p in frames]
                assert np.allclose(np.array(local)[:,:,1], np.column_stack((
                    np.zeros_like(angle), np.cos(angle), np.sin(angle))), atol=1.e-6), id
        poses = [placed(f, m) for m in frames]
        if id in MEMBERS:
            # A single rotation would rigidly weld several real joints.
            # Use every sampled browser position including all integer degrees.
            poses = hatches[id]
        if articulated and id in articulated:
            # Include the plain single-axis sweep above as well as the
            # real, synchronised world transforms of each moving guide.
            poses.extend(articulated[id])
        drivers[id] = family, np.array([v.min((0,1)) for v in poses]), np.array(
            [v.max((0,1)) for v in poses]), poses
        table[id]=dict(seat=e['ocs_seat_id'],kind=e['ocs_control_kind'],
                       measured=len(data[id]['frames']),poses=len(poses),pairs=0,
                       combinations=0,bvh=0,hits=0)

    @lru_cache(64)
    def tree(id, j):
        f = drivers[id][3][j]
        return BVHTree.FromPolygons(f.reshape(-1,3).tolist(),
            np.arange(f.size//3).reshape(-1,3).tolist(), all_triangles=True)

    errors, guarded_tests = [], {}
    checks = Counter()
    for a,b in combinations(drivers,2):
        family, lo, hi, f = drivers[a]
        other, low, high, g = drivers[b]
        if b in family or a in other:
            continue
        checks['pairs'] += 1
        checks['combinations'] += len(f)*len(g)
        candid = ((lo[:,None] <= high[None]) & (hi[:,None] >= low[None])).all(2)
        if guards.get(a,('',''))[0] == b or guards.get(b,('',''))[0] == a:
            # Include all positions of every blade and its own operator.
            candid[:] = True
            guarded_tests[a if a in guards else b] = int(candid.size)
        count=int(candid.sum())
        for name in (a,b):
            table[name]['pairs']+=1
            table[name]['combinations']+=len(f)*len(g)
            table[name]['bvh']+=count
        for j,k in np.argwhere(candid):
            checks['bvh'] += 1
            contacts = tree(a,j).overlap(tree(b,k))
            if contacts and {a,b}=={FORE,REAR} and j==k==0:
                touch_only(f[j],g[k],contacts)
            elif contacts:
                errors.append((a,b,int(j),int(k)))
                table[a]['hits']+=1
                table[b]['hits']+=1
    assert len(guards) >= 11 and set(guarded_tests) == set(guards)
    for field in ('pairs','combinations','bvh'):
        assert sum(r[field] for r in table.values())==2*checks[field]
    return dict(sha256=model.hash, drivers=len(drivers), guards=guarded_tests,per_control=table,
                actual=sum(len(data[x]['frames']) for x in drivers),
                samples=sum(len(d[3]) for d in drivers.values()), **checks, hits=errors)


def captive(model, data):
    """Confirm the full pull leaves shaft material under each fixed mounting face."""
    ids = {n['name']:n['extras']['ocs_control_id'] for n in model.nodes
           if 'ocs_control_id' in n.get('extras',{})}
    parent = {model.nodes[i]['name']:n['name'] for n in model.nodes for i in n.get('children', [])}
    def owner(k):
        while k and k not in ids:
            k = parent.get(k)
        return ids.get(k)
    fixed = np.array([not owner(p.node) and p.opaque for p in model.parts])[model.owner]
    xyz = model.tri[fixed]
    static = BVHTree.FromPolygons(xyz.reshape(-1,3).tolist(),
        np.arange(xyz.size//3).reshape(-1,3).tolist(), all_triangles=True)
    faces = model.owner[fixed]
    result = {}
    expected = {'drag_chute_handle':12, 'rear_drag_chute_handle':12, 'alternate_gear_handle':10,
                'canopy_jettison_handle':9, 'rear_canopy_jettison':9, 'rudder_pedal_adjust':10,
                'rear_rudder_pedal_adjust':10}
    for key,length in expected.items():
        name = next(k for k,v in ids.items() if v==key)
        shaft = np.concatenate([p.xyz for p in model.parts if owner(p.node)==key and
                               p.material.startswith('CADMIUM_CHRO')])
        a,b = [frame(data[key]['frames'][j]) for j in (0,-1)]
        direction = 1000*(b[:3,3]-a[:3,3])
        stroke = np.linalg.norm(direction)
        assert abs(stroke-length) < .002 and direction[2] > .95*stroke, key
        direction /= stroke
        pt = 1000*a[:3,3]
        entry, normal, face, distance = static.ray_cast(pt+50*direction,-direction,90)
        assert face is not None, key
        depth = 50-distance
        sleeve = model.parts[faces[face]]
        local = placed(shaft, np.linalg.inv(model.transforms[name]))
        a_frame = placed(local,a)
        lateral = a_frame-pt
        radial = np.linalg.norm(lateral-(lateral@direction)[:,None]*direction, axis=1)
        values = []
        for m in dense(data[key], 11):
            v = placed(local,m)
            # All points must translate together along the bearing centreline.
            offset = (v-a_frame) @ direction
            assert np.max(np.linalg.norm(v-a_frame-offset[:,None]*direction,axis=1)) < .002
            assert np.ptp(offset)<.002 and -.002<=offset.min()<=stroke+.002
            low, high = np.min((v-pt)@direction), np.max((v-pt)@direction)
            values.append((float(depth-low),float(high-depth)))
        inside, outside = np.min(values, axis=0)
        result[key] = dict(stroke_mm=float(stroke), socket=sleeve.node, finish=sleeve.material,
                           min_engagement_mm=float(inside), min_extension_mm=float(outside),
                           max_radius_mm=float(radial.max()))
    return result


def close_bearings(model,data):
    """Radial probes into the actual fixed sockets and moving outer walls.
    Every sample starts on the journal centreline, in installed millimetres.
    The rear actuator matrices include the translated instructor's frame.
    """
    controls={n['extras']['ocs_control_id']:n['name'] for n in model.nodes
              if 'ocs_control_id' in n.get('extras',{})}
    fixed=np.concatenate([p.xyz[p.faces] for p in model.parts if p.node in {
        'Pilot_Panels','Pilot_Fittings','Instructor_Panels','Instructor_Fittings'}])
    lo,hi=fixed.min(1),fixed.max(1)
    # A single-precision ray can miss a vertex shared by two facets.
    # Intersect the real 3D triangles with each depth plane in double
    # precision, then intersect the segments with 72 radial lines.
    angle=np.linspace(0,2*np.pi,72,endpoint=False)
    rays=np.column_stack((np.cos(angle),np.sin(angle)))[:,None,:]
    def cross(a,b):
        return a[...,0]*b[...,1]-a[...,1]*b[...,0]
    def radii(tri,z,start=0.):
        t=tri[(tri[:,:,2].min(1)<=z)&(tri[:,:,2].max(1)>z)]
        nxt=np.roll(t,1,axis=1)
        mask=(t[:,:,2]>z)!=(nxt[:,:,2]>z)
        a,b=t[mask],nxt[mask]
        q=a[:,:2]+(b[:,:2]-a[:,:2])*((z-a[:,2])/(b[:,2]-a[:,2]))[:,None]
        a,b=q[::2],q[1::2]
        denominator=cross(rays,b-a)
        denominator[abs(denominator)<1e-12]=np.nan
        u=cross(a,rays)/denominator
        d=cross(a,b)/denominator
        return np.where((d>start)&(u>=-1e-9)&(u<=1+1e-9),d,np.inf).min(1)
    result={}
    def check(id,owner,z,stroke,radius,min_gap,max_gap,*,guided=None,tilted=False):
        key=controls[owner]
        raw=np.concatenate([p.xyz[p.faces] for p in model.parts if p.node==key])
        raw=placed(raw,np.linalg.inv(model.transforms[key]))
        frames=dense(data[id],23)
        start=1000*frames[0][:3,3]
        # Pedal adjusters follow the 76 degree radio rack. Operate on
        # the actual shaft triad and check its inclination independently.
        basis=np.eye(3)
        if tilted:
            t=np.radians(76)
            basis=frames[0][:3,[0,2,1]]
            assert np.linalg.norm(basis[:,2]-[0,np.cos(t),np.sin(t)])<1e-6
        delta=(1000*frames[-1][:3,3]-start)@basis
        assert np.linalg.norm(delta-[0,0,stroke])<.002,(id,delta)
        sleeve=(fixed[((lo<=start+20)&(hi>=start-20)).all(1)]-start)@basis
        canopy=id.startswith(('canopy_jettison','rear_canopy_jettison'))
        threshold=radius-.45 if guided else 4.75 if 'drag_chute' in id else 0.
        depths=np.linspace(*z,5)
        if canopy:
            depths=np.union1d(depths,np.linspace(.05,3.77,5))
        samples=[(d,radii(sleeve,d,threshold)) for d in depths]
        gaps=[]
        journal=[]
        for q in frames:
            part=(placed(raw,q)-start)@basis
            if guided:
                cut,shaft,wall=guided
                for d in np.linspace(*cut,5):
                    bore=radii(part,d)
                    pin=radii(sleeve,d)
                    assert np.all((shaft[0]<pin)&(pin<shaft[1])),(id,d,pin)
                    assert np.all((wall[0]<bore)&(bore<wall[1])),(id,d,bore)
                    journal.extend((bore-pin).tolist())
            for d,depth in samples:
                contact=radii(part,d,threshold)
                assert np.all((radius-.22<contact)&(contact<radius+.002)),(id,d,contact)
                gaps.extend((depth-contact).tolist())
        assert min(gaps)>min_gap and max(gaps)<max_gap,(id,min(gaps),max(gaps))
        result[id]=dict(samples=len(gaps),poses=len(frames),stroke_mm=float(delta[2]),
                        bearing_min_span_mm=float(z[1]-z[0]),
                        min_gap_mm=float(min(gaps)),max_gap_mm=float(max(gaps)))
        if guided:
            assert min(journal)>.38 and max(journal)<.45,(id,min(journal),max(journal))
            result[id].update(guide_samples=len(journal),guide_min_span_mm=cut[1]-cut[0],
                guide_gap_mm=[float(min(journal)),float(max(journal))])
    pull='alternate_gear_handle'
    check(pull,pull,(-3.53,-.025),10,3.6,.36,.39,
          guided=((-3.53,-.025),(1.493,1.622),(1.881,2.042)))
    for pre in ('','rear_'):
        draw=pre+'drag_chute_handle'
        check(draw,draw,(-2.41,-.26),12,5.,.297,.347)
        for k in 'nlr':
            check(pre+'gear_down_test_'+k,pre+'gear_down_lamp_'+k,(2.8,5.54),-2.2,8.2,.19,.48)
        hook=pre+'arresting_hook_btn'
        check(hook,hook,(.29,1.09),-4,7.45,.36,.6)
        canopy=pre+'canopy_jettison'+('' if pre else '_handle')
        check(canopy,canopy,(-1.86,3.77),9,5.35,.23,.45,
              guided=((-1.86,1.95),(1.837,1.942),(2.237,2.362)))
        pedal=pre+'rudder_pedal_adjust'
        check(pedal,pedal,(1.018,2.478),10,4.6,.40,.43,
              guided=((1.018,2.478),(1.742,1.892),(2.149,2.332)),tilted=True)
    return result


def camera_motion(model,shafts):
    """Sweep all five camera controls against the installed casting and sight.

    Use world matrices from the actual review page including intermediate
    latch positions. Subdivide the aperture throw at least once per degree.
    """
    def tree(faces):
        return BVHTree.FromPolygons(faces.reshape(-1,3).tolist(),
            np.arange(faces.size//3).reshape(-1,3).tolist(), all_triangles=True)

    result = {}
    by_name = {n['name']:n for n in model.nodes}
    for key,count in (('sight_camera_load_lock',65),('sight_camera_f_stop',129),
                      ('sight_camera_test',31),('sight_camera_overrun',271),
                      ('sight_camera_fps',33)):
        moving = {key}
        for j in by_name[key].get('children',[]):
            piece = model.nodes[j]
            assert piece['name']==key+'_Insert' and not piece.get('children'),piece
            moving.add(piece['name'])
        parts = [p for p in model.parts if p.node in moving]
        if key=='sight_camera_overrun':
            assert any(p.node==key+'_Insert' for p in parts)
        inverse = np.linalg.inv(model.transforms[key])
        local = placed(np.concatenate([p.xyz[p.faces] for p in parts]),inverse)
        poses = dense(shafts[key],count)
        sweeps = np.array([placed(local,m) for m in poses])
        lo = sweeps.min(axis=(0,1,2))-.01
        hi = sweeps.max(axis=(0,1,2))+.01
        # Check the overlapping bounds of fixed parts, including the window,
        # recess and the adjacent control in its neutral state.
        fixed=[]
        owners=[]
        for p in model.parts:
            if p.node in moving or (p.xyz.max(0)<lo).any() or (p.xyz.min(0)>hi).any():
                continue
            f = p.xyz[p.faces]
            f = f[((f.max(1)>=lo)&(f.min(1)<=hi)).all(1)]
            fixed.extend(f)
            owners.extend([(p.node,p.material)]*len(f))
        assert len(fixed)>0 and len(poses)>=count,(key,len(fixed),len(poses))
        obstacle = tree(np.array(fixed))
        for step,mesh in enumerate(sweeps):
            hits = tree(mesh).overlap(obstacle)
            assert not hits,(key,step,[owners[i] for _,i in hits[:8]])
        row = dict(poses=len(poses),faces=len(local),adjacent_faces=len(fixed))
        if key=='sight_camera_load_lock':
            bore, = [p.xyz for p in parts if p.material=='Instrument well']
            middle = placed(bore,inverse).mean(axis=0)
            z = [float(placed(middle,m)[1]) for m in poses]
            assert np.min(np.diff(z))>0 and np.max(np.diff(z))<.1
            assert abs(z[0]+77.75)<.001 and abs(z[-1]+71.45)<.001
            row.update(lock_mm=z[0],load_mm=z[-1])
        result[key]=row
    return result


def calibrated(model, data):
    """Measure the actual contrasting insert against the clock angle printed on the plate."""
    result = {}
    for node in model.nodes:
        e = node.get('extras', {})
        if not e.get('ocs_stops_deg') or e.get('ocs_control_kind') != 'rotary':
            continue
        key, name = e['ocs_control_id'], node['name']
        marker = 'FS_37038_INSIGNIA_FLAT_BLACK' if key == 'rear_ejection_sequence' else 'MOLDED_PHENOLIC_IVORY'
        mark = [p.xyz for p in model.parts if p.node==name and p.material==marker]
        assert len(mark)==1, (key,len(mark))
        mount = model.transforms[name]
        shaft = mount[:3, 'xzy'.index(e['ocs_axis'])]
        # Use the cabin right axis, independent of any bias in the pointer or local basis.
        up = np.cross(shaft, [1,0,0])
        up /= np.linalg.norm(up)
        right = np.cross(up,shaft)
        insert = placed(mark[0],np.linalg.inv(mount)).mean(0)
        angles = np.fromstring(e['ocs_stops_deg'], sep=',')
        stops = np.fromstring(e.get('ocs_stops') or e['ocs_detents'], sep=',')
        names = e['ocs_legend'].split(',')
        samples = data[key]
        assert np.allclose(samples['values'],stops) and len(angles)==len(names)==len(stops), key
        measured = []
        for p in map(frame, samples['frames']):
            q = p[:3,:3] @ insert
            assert np.linalg.norm([q@right,q@up])>2., key
            measured.append(float(np.degrees(np.arctan2(q@right,q@up))))
        errors = (np.array(measured)-angles+180)%360-180
        result[key] = dict(legends=names, engraved_deg=angles.tolist(), measured_deg=measured,
                           worst_deg=float(np.abs(errors).max()))
        assert result[key]['worst_deg'] < .01, (key,measured,angles)
    assert len(result) >= 20
    return result


def scales(model, data):
    """Read the angle of every rotor from its measured world matrices."""
    assert data.keys() == model.pivots.keys()
    result = {}
    for key, record in data.items():
        origin, mounting, cfg = model.pivots[key]
        datum = frame(record['pose'])
        axis = 'xyz'.index(cfg.get('axis','z'))
        normal = datum[:3,axis]
        i = (axis+1)%3
        ref = datum[:3,i]
        sense = cfg.get('sign',1 if axis==1 else -1)
        assert np.allclose(mounting,datum[:3,:3],atol=1.e-6),key
        paths = dict(cfg['angle'])
        assert set(paths)==set(record['readings'])
        for name, frames in record['readings'].items():
            x,a = np.asarray(paths[name]).T
            lo, hi, base = cfg['inputs'][name]
            assert (np.diff(x)>0).all() and x[0]<=lo<hi<=x[-1],(key,name,x,lo,hi)
            base_angle = np.interp(base,x,a)
            tests = np.array([f[0] for f in frames])
            gaps = []
            assert all(any(abs(t-v)<1.e-8 for t in tests) for v in x if lo<=v<=hi)
            oxygen = name in ('oxygen_liters','oxygen_psi')
            if oxygen:
                ticks = list(range(0,101,20))+list(range(200,501,100)) if name=='oxygen_psi' else np.arange(26)/5
                assert all(np.min(abs(tests-v))<1.e-6 for v in ticks),key
            needle = 'Needle_' in key
            if needle:
                # A registered hand has a unique physical tip or a pair of
                # symmetric corners. Read its spoke in the local pivot frame.
                assert len(paths) == 1
                tip = np.concatenate([p.xyz for p in model.parts if p.node==key])-origin
                if name=='oxygen_psi':
                    from deck_checks import rake
                    s = -rake(8.5)[:,2]
                else:
                    s = np.array([0.,1.,0.])
                radius = np.hypot(tip[:,0],tip@s)
                tip = tip[abs(radius-radius.max())<.001].mean(0) @ mounting
                assert radius.max() > (9 if oxygen else 4)
            for value, raw in frames:
                pose = frame(raw)
                assert np.allclose(pose[:3,axis],normal,atol=1.e-6),key
                spoke = pose[:3,i]
                actual = np.degrees(np.arctan2(np.cross(ref,spoke) @ normal,ref@spoke))
                angle = np.interp(value,x,a)
                errors = [actual-sense*(angle-base_angle)]
                if needle:
                    # Also check the physical tip relative to the fixed
                    # upright tick axis in the actual dial's mounting plane.
                    point = pose[:3,:3] @ tip
                    errors.append(np.degrees(np.arctan2(point[0],point@s))-angle)
                gaps.extend([float(abs((e+180)%360-180)) for e in errors])
            result[key+'/'+name] = dict(poses=len(tests),worst_deg=max(gaps),
                                        tip_angle_checked=needle)
            assert max(gaps)<.01,(key,name,max(gaps))
    assert sum(row["tip_angle_checked"] for row in result.values()) >= 59
    return result


def fitted_hoods(model, out):
    """Associate each control with the installed pieces and matching sweeps."""
    from hood_audit import MEMBERS, CHAINS, LIMIT, BOTH, FORE, REAR, partition
    partition(model.nodes)
    data = json.loads((out/'enclosure_motion.json').read_bytes())
    assert data['sha256']==model.hash and data['canopy_deg']==LIMIT==38
    assert data['step_deg']==1 and data['extra_deg']==[.02,.1,.5]
    n = 1+LIMIT+len(data['extra_deg'])
    assert data['opposing_hood_positions']==n*n
    assert data['link_pairs']==sum(len(c)*(len(c)-1)//2 for c in CHAINS)*n
    assert data['handle_deg']==45 and data['total']==4*n*46
    result = {}
    for key,group in MEMBERS.items():
        rows = {}
        for driver,chain in zip((FORE,REAR),CHAINS):
            if key not in (driver,BOTH):
                continue
            lid = chain[-1]
            pairs = data['clear_pairs'][lid]
            assert pairs=={'canopy_lever':n*46,'rear_canopy_lever':n*46}
            rows[lid] = pairs
        result[key]=dict(joints=group, installed=rows, stops=n)
    return result


def cross_index(model,states,panel,result):
    """Give each shaft a named path to its installed and moving checks.

    Keys resolve to records, not counts copied from a different sweep.
    Coaxial operators, branching gates and nested control surfaces keep
    distinct IDs even when their support evidence belongs to a parent.
    """
    assert panel['sha256']==model.hash==result['sha256']==states['sha256']
    assert not panel['errors']
    table=result['per_control']
    meta={e['ocs_control_id']:e for n in model.nodes if 'ocs_control_id' in (e:=n.get('extras',{}))}
    aliases={k:e['ocs_alias_of'] for k,e in meta.items() if 'ocs_alias_of' in e}
    passive={k for k,e in meta.items() if e['ocs_control_kind']=='indicator_lamp'}
    assert passive.isdisjoint(aliases) and set(table)==meta.keys()-passive-aliases.keys()
    assert set(states['aliases'])==set(aliases)
    for k,target in aliases.items():
        assert target in table and states['aliases'][k]['target']==target,k
    result['aliases']=aliases
    result['indicators']=sorted(passive)
    owners={child:root for root,child in panel['linked'].items()}
    for root,row in panel['staged'].items():
        assert sum(row.values())==panel['poses'][root]
        owners.update({child:root for child in row})
    for control,row in table.items():
        owner=owners.get(control,control)
        static=[]
        packet=[]
        if control in result['hood_fit']:
            fit=result['hood_fit'][control]
            assert result['hood_poses'][control]==row['poses']>=fit['stops']
            static.append('hood_fit/'+control)
            packet.append('hood_poses/'+control)
        if owner in panel['poses']:
            static.append('poses/'+owner)
        for group in ('hotas','seats','trim','switches','rotaries','air'):
            assert panel[group].keys()==result[group].keys(),group
            if control in result[group]:
                static.append(group+'/'+control)
                packet.append(group+'/'+control)
        for group in ('chute_guides','guards','close_bearings','stems','selectors'):
            if control in result[group]:
                packet.append(group+'/'+control)
        if control in result['deck']['service']:
            static.append('deck/service/'+control)
            packet.append('deck/service/'+control)
        assert static,(control,'missing installed fit')
        assert row['measured']>=2 and row['poses']>=row['measured'] and row['pairs']>0,control
        row.update(installed=static,mechanism=packet)
    assert sum(row['measured'] for row in table.values())==result['actual']
    assert sum(row['poses'] for row in table.values())==result['samples']
    assert len(table)+len(passive)+len(aliases)==states['controls']


def main():
    model = Export((HERE / 'f5f_2seat.glb').read_bytes(), read_art=False)
    out = HERE / '_renders'
    states = json.loads((out / 'instruments.json').read_text(encoding='utf8'))
    assert states['sha256'] == model.hash
    guides,keeper = chutes(model,states['chutes'])
    from hood_audit import measured_poses
    hatches = measured_poses(model,states['hoods'])
    result = audit(model, states['shafts'],guides,hatches)
    result['hood_poses'] = {k:len(v) for k,v in hatches.items()}
    result['hood_fit'] = fitted_hoods(model,out)
    from trim_checks import verify_trim
    result['trim']=verify_trim(model,states['shafts'])
    from deck_checks import installed
    result['deck']=installed(model,states['shafts'])
    from switch_checks import verify_switches
    result['switches']=verify_switches(model,states['shafts'])
    from rotary_checks import verify_rotary
    result['rotaries']=verify_rotary(model,states['shafts'])
    from seat_checks import verify_seats
    result['seats']=verify_seats(model,states)
    from hotas_checks import verify_hotas
    result['hotas']=verify_hotas(model,states['shafts'])
    import air_audit as aa
    result['air']=aa.verify_air(model,states['shafts'])
    result['chute_guides'] = keeper
    result['close_bearings'] = close_bearings(model,states['shafts'])
    result['stems'] = captive(model, states['shafts'])
    result['selectors'] = calibrated(model, states['shafts'])
    result['camera_motion'] = camera_motion(model,states['shafts'])
    result['angular_paths'] = scales(model, states['scales'])
    panel=json.loads((out/'instrument_clearance.json').read_bytes())
    cross_index(model,states,panel,result)
    print(len(result['angular_paths']), 'rotation inputs,',
          sum(v['poses'] for v in result['angular_paths'].values()),'positions, worst error',
          max(v['worst_deg'] for v in result['angular_paths'].values()),'degrees')
    print({k:len(v) if isinstance(v,(dict,list)) else v for k,v in result.items()})
    print('Selectors',len(result['selectors']),sum(len(v['legends']) for v in result['selectors'].values()),
          'actual positions, worst error',max(v['worst_deg'] for v in result['selectors'].values()),'degrees')
    for key, p in result['stems'].items():
        assert p['min_extension_mm'] > 0
        assert p['min_engagement_mm'] >= (.15 if 'canopy' in key else 1.45), (key,p)
        if 'canopy' in key or 'alternate_gear' in key:
            assert p['min_engagement_mm']>=3.5,(key,p)
        if 'drag_chute' in key:
            assert p['min_engagement_mm']>=2.25,(key,p)
    assert not result['hits'], (len(result['hits']),result['hits'][:10])
    (out / 'motion_audit.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf8')


if __name__ == '__main__':
    main()
