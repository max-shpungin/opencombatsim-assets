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


def audit(model, data):
    guards = guarded(data)
    steps = {id:106 for id in guards}
    steps.update({v:n for v,n in guards.values()})
    drivers = {}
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
        drivers[id] = family, np.array([v.min((0,1)) for v in poses]), np.array(
            [v.max((0,1)) for v in poses]), poses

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
        for j,k in np.argwhere(candid):
            checks['bvh'] += 1
            if tree(a,j).overlap(tree(b,k)):
                errors.append((a,b,int(j),int(k)))
    assert len(guards) >= 11 and set(guarded_tests) == set(guards)
    return dict(sha256=model.hash, drivers=len(drivers), guards=guarded_tests,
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
                s = np.array([0.,0.,-1.] if name=='oxygen_psi' else [0.,1.,0.])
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


def main():
    model = Export((HERE / 'f5f_2seat.glb').read_bytes(), read_art=False)
    out = HERE / '_renders'
    states = json.loads((out / 'instruments.json').read_text(encoding='utf8'))
    assert states['sha256'] == model.hash
    result = audit(model, states['shafts'])
    result['stems'] = captive(model, states['shafts'])
    result['selectors'] = calibrated(model, states['shafts'])
    result['angular_paths'] = scales(model, states['scales'])
    print(len(result['angular_paths']), 'rotation inputs,',
          sum(v['poses'] for v in result['angular_paths'].values()),'positions, worst error',
          max(v['worst_deg'] for v in result['angular_paths'].values()),'degrees')
    (out / 'motion_audit.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf8')
    print({k:v for k,v in result.items() if k not in ('hits','selectors','angular_paths')})
    print('Selectors',len(result['selectors']),sum(len(v['legends']) for v in result['selectors'].values()),
          'actual positions, worst error',max(v['worst_deg'] for v in result['selectors'].values()),'degrees')
    for key, p in result['stems'].items():
        assert p['min_extension_mm'] > 0
        assert p['min_engagement_mm'] >= (.15 if 'canopy' in key else 1.45), (key,p)
    assert not result['hits'], (len(result['hits']),result['hits'][:10])


if __name__ == '__main__':
    main()
