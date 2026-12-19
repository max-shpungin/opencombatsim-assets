"""Exercise the two handles independently while the delivered canopy moves.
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


def moving_parts(raw,triangles,owners):
    """Resolve the three glTF pivots in the same frame as the exported triangles."""
    expected = {'tandem_canopy':(0,38,(0,-1833,-218)),
                'canopy_lever':(0,45,(406,433,-444)),
                'rear_canopy_lever':(1,45,(406,-934,-268))}
    end = 20+struct.unpack_from('<I',raw,12)[0]
    doc = json.loads(raw[20:end])
    nodes = doc['nodes']
    parents = {child:i for i,n in enumerate(nodes) for child in n.get('children',[])}
    selected = {}
    names = np.asarray(owners)
    for i,node in enumerate(nodes):
        data = node.get('extras',{})
        key = data.get('ocs_control_id')
        if key not in expected:
            continue
        seat,degrees,pivot = expected[key]
        assert data['ocs_seat_id']==seat and data['ocs_axis']=='x' and data['ocs_range_deg']==degrees
        # The P-11 shell ancestors are translations. Fail explicitly if a
        # later rig changes the pivot basis or adds a separate moving child.
        origin = np.zeros(3)
        parent = i
        while parent is not None:
            n = nodes[parent]
            assert 'matrix' not in n and np.allclose(n.get('scale',[1]*3),1),key
            assert np.allclose(n.get('rotation',[0,0,0,1]),[0,0,0,1]),key
            origin += n.get('translation',[0]*3)
            parent = parents.get(parent)
        origin = origin[[0,2,1]]*[1000,-1000,1000]
        assert max(abs(origin-pivot))<.001,(key,origin,pivot)
        rigid = [i]
        for j in rigid:
            for child in nodes[j].get('children',[]):
                assert 'ocs_control_id' not in nodes[child].get('extras',{}),key
                rigid.append(child)
        mesh = triangles[np.isin(names,[nodes[j]['name'] for j in rigid])]
        assert len(mesh)>0 and key not in selected,key
        selected[key] = (mesh,origin,degrees)
    assert selected.keys()==expected.keys()
    return selected


def poses(mesh,origin,degrees):
    """Yield one acceleration structure per one-degree X rotation, endpoints included."""
    indices = np.arange(mesh.size//3).reshape(-1,3).tolist()
    local = mesh.reshape(-1,3)-origin
    for angle in range(degrees+1):
        c,s = cos(radians(angle)),sin(radians(angle))
        points = local @ np.array([[1,0,0],[0,c,s],[0,-s,c]])+origin
        yield angle,BVHTree.FromPolygons(points.tolist(),indices,all_triangles=True)


def verify(raw):
    _,_,_,_,triangles,owners,*_ = scene(raw)
    parts = moving_parts(raw,triangles,owners)
    lid = parts.pop('tandem_canopy')
    handles = {key:list(poses(*part)) for key,part in parts.items()}
    counts = dict.fromkeys(handles,0)
    for opening,canopy in poses(*lid):
        for key,samples in handles.items():
            for angle,handle in samples:
                hits = canopy.overlap(handle)
                assert not hits,(key,opening,angle,hits[:5])
                counts[key] += 1
    assert sum(counts.values())==3588
    return dict(sha256=sha256(raw).hexdigest(),step_deg=1,canopy_deg=lid[2],
                handle_deg=45,clear_pairs=counts,total=sum(counts.values()))


if __name__=='__main__':
    result = verify((HERE/'f5f_2seat.glb').read_bytes())
    out = HERE/'_renders'
    out.mkdir(exist_ok=True)
    (out/'enclosure_motion.json').write_text(json.dumps(result,indent=2))
    print('Combined canopy and handle sweeps',result)
