"""Exercise both handles, hoods and links on the delivered vertices.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from hashlib import sha256
from math import cos, sin, radians
from pathlib import Path
import json
import struct
import sys

import numpy as np
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0,str(HERE))
from verify_eyes import scene


from hood_audit import PIVOTS,CHAINS,PILOT,AFT,LIMIT,partition,rigid,placed,touch_only


def moving_parts(raw,triangles,owners):
    # Retain the original reference pivots as independent checkpoints.
    assert PIVOTS['TandemCanopy_Clamshell']==(0,-1833,-218) and LIMIT==38
    handles = {'canopy_lever':(0,45,(406,433,-444)),
               'rear_canopy_lever':(1,45,(406,-934,-268))}
    end = 20+struct.unpack_from('<I',raw,12)[0]
    nodes = json.loads(raw[20:end])['nodes']
    parents = {child:i for i,n in enumerate(nodes) for child in n.get('children',[])}
    groups = partition(nodes)
    names = np.asarray(owners)
    sections,operators = {},{}
    for i,node in enumerate(nodes):
        name = node['name']
        data = node.get('extras',{})
        key = data.get('ocs_control_id')
        if key in handles:
            seat,degrees,pivot = handles[key]
            assert data['ocs_seat_id']==seat and data['ocs_axis']=='x' and data['ocs_range_deg']==degrees
        elif name in PIVOTS:
            pivot = PIVOTS[name]
        else:
            continue
        origin = np.zeros(3)
        parent = i
        while parent is not None:
            n = nodes[parent]
            assert 'matrix' not in n and np.allclose(n.get('scale',[1]*3),1),name
            assert np.allclose(n.get('rotation',[0,0,0,1]),[0,0,0,1]),name
            origin += n.get('translation',[0]*3)
            parent = parents.get(parent)
        origin = origin[[0,2,1]]*[1000,-1000,1000]
        assert max(abs(origin-pivot))<.001,(name,origin,pivot)
        if key in handles:
            members = [i]
            for j in members:
                children = nodes[j].get('children',())
                assert not any(nodes[k].get('extras',{}).get('ocs_control_id') for k in children)
                members.extend(children)
            mesh = triangles[np.isin(names,[nodes[k]['name'] for k in members])]
            assert len(mesh) and key not in operators
            operators[key] = (mesh,origin,degrees)
        else:
            triangles_at_joint = triangles[np.isin(names,[n for n,k in groups.items() if k==name])]
            assert len(triangles_at_joint) and name not in sections
            sections[name] = triangles_at_joint
    assert sections.keys()==PIVOTS.keys() and handles.keys()==operators.keys()
    return sections,operators


def poses(mesh,origin,degrees):
    """Yield one acceleration structure per one-degree X rotation, endpoints included."""
    indices = np.arange(mesh.size//3).reshape(-1,3).tolist()
    local = mesh.reshape(-1,3)-origin
    for angle in range(degrees+1):
        c,s = cos(radians(angle)),sin(radians(angle))
        points = local @ np.array([[1,0,0],[0,c,s],[0,-s,c]])+origin
        yield angle,BVHTree.FromPolygons(points.tolist(),indices,all_triangles=True)


def packed_closures(raw):
    """Repeat the local seal, ledge and pressure-flange probes in the packed mesh.

    Weatherstrip and the pressure bridges join stationary panel batches.
    Only opaque structural nodes may close a ray. Exclude handles, lamps,
    needles, movable controls, both seats and all glazing.
    """
    from instrument_audit import Export
    from seams import trace_closures, SEAM_PARTS
    model = Export(raw,read_art=False)
    fixed = set(SEAM_PARTS) | {'Pilot_Panels','Pilot_Fittings',
                               'Instructor_Panels','Instructor_Fittings'}
    mask = np.array([p.node in fixed and p.opaque and 'acrylic' not in p.material.lower()
                     for p in model.parts])
    t = model.tri[mask[model.owner]][:,:,[0,2,1]]*[1,-1,1]
    tree = BVHTree.FromPolygons(t.reshape(-1,3).tolist(),
                                np.arange(t.size//3).reshape(-1,3).tolist(),all_triangles=True)
    rays = trace_closures(tree)
    assert rays==json.loads((HERE/'_renders'/'clearance.json').read_bytes())['closure_rays']
    return rays


def verify(raw):
    _,_,_,_,triangles,owners,*_ = scene(raw)
    bodies,operators = moving_parts(raw,triangles,owners)
    handles = {key:list(poses(*part)) for key,part in operators.items()}
    counts = {lid:{k:0 for k in operators} for lid in (PILOT,AFT)}
    internal = 0
    angles = sorted({0.,.02,.1,.5,*range(1,LIMIT+1)})
    indices = {n:np.arange(t.size//3).reshape(-1,3).tolist() for n,t in bodies.items()}
    rest = {}
    def packet(chain):
        nonlocal internal
        result = []
        for a in angles:
            meshes = {}
            for name in chain:
                xyz = placed(rigid(name,a),bodies[name])
                if a==0:
                    rest[name] = xyz
                part = BVHTree.FromPolygons(xyz.reshape(-1,3).tolist(),indices[name],all_triangles=True)
                for other,tree in meshes.items():
                    hits = part.overlap(tree)
                    assert not hits,(a,name,other,hits[:3])
                    internal += 1
                meshes[name] = part
            result.append(meshes)
            for key,samples in handles.items():
                for angle,handle in samples:
                    for name,tree in meshes.items():
                        hits = tree.overlap(handle)
                        assert not hits,(key,a,angle,name,hits[:4])
                    counts[chain[-1]][key] += 1
        return result
    front,back = map(packet,CHAINS)
    opposite = 0
    for a,fore in zip(angles,front):
        for b,aft in zip(angles,back):
            for n,u in fore.items():
                for m,v in aft.items():
                    hits = u.overlap(v)
                    if hits and (a,b,n,m)==(0.,0.,PILOT,AFT):
                        touch_only(rest[n],rest[m],hits)
                    else:
                        assert not hits,(n,a,m,b,hits[:3])
            opposite += 1
    total = sum(sum(k.values()) for k in counts.values())
    assert total==2*len(angles)*46*2 and total>=2*3588
    assert opposite==len(angles)**2
    return dict(sha256=sha256(raw).hexdigest(),step_deg=1,extra_deg=[.02,.1,.5],
                canopy_deg=LIMIT,handle_deg=45,clear_pairs=counts,total=total,
                link_pairs=internal,opposing_hood_positions=opposite,
                packed_closures=packed_closures(raw))


if __name__=='__main__':
    result = verify((HERE/'f5f_2seat.glb').read_bytes())
    out = HERE/'_renders'
    out.mkdir(exist_ok=True)
    (out/'enclosure_motion.json').write_text(json.dumps(result,indent=2))
    print('Combined canopy and handle sweeps',result)
