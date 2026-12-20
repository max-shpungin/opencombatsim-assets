"""Assembled and delivered F-2 hatch, link, stop and seal verification.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
from math import radians, degrees, sin, cos
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'/'blender'))
from f5e_cockpit.f2_kinematics import (PIVOTS,CHAINS,LAWS,PARENT,ROCKER,LINK,AFT,DRIVE,PILOT,STRUT,SECOND,
                                       BOTH,FORE,REAR,LIMIT,motion,turn)

MEMBERS = {BOTH:(ROCKER,LINK), REAR:(AFT,), FORE:(STRUT,DRIVE,PILOT)}


def rigid(name,angle,gl=False):
    """World transformation from rest. Coordinates and translation in mm."""
    theta,y,z = motion((angle,angle))[name]
    c,s = cos(theta),sin(theta)
    dy,dz = (z,-y) if gl else (y,z)
    return np.array([[1,0,0,0],[0,c,-s,dy],[0,s,c,dz],[0,0,0,1.]])


def placed(m,t):
    return t @ m[:3,:3].T+m[:3,3]


def touch_only(a,b,hits):
    """At closure require a separating axis through the matching land.

    The seam test separately rejects any positive-area coplanar pairs.
    At these metre-scale offsets allow 0.5 micrometre for float storage.
    """
    if not hits:
        return
    i,j = np.array(hits).T
    x,y = a[i],b[j]
    ex,ey = np.roll(x,-1,axis=1)-x,np.roll(y,-1,axis=1)-y
    nx,ny = np.cross(ex[:,0],ex[:,1]),np.cross(ey[:,0],ey[:,1])
    axes = np.concatenate([nx[:,None],ny[:,None],
          np.cross(ex[:,:,None],ey[:,None]).reshape(-1,9,3),
          np.cross(nx[:,None],ex),np.cross(ny[:,None],ey)],axis=1)
    length = np.linalg.norm(axes,axis=2)
    axes /= np.maximum(length[:,:,None],1.e-18)
    dx = (x-x[:,:1]) @ axes.transpose(0,2,1)
    dy = (y-x[:,:1]) @ axes.transpose(0,2,1)
    gap = np.maximum(dx.min(1)-dy.max(1),dy.min(1)-dx.max(1))
    gap[length<1.e-12] = -np.inf
    low = gap.max(1)
    k = low.argmin()
    assert low[k]>=-.0005,(low[k],x[k],y[k])


def partition(nodes):
    """Bind any rigid descendants to the nearest actual joint."""
    parent = {nodes[c]['name']:n['name'] for n in nodes for c in n.get('children',())}
    index = {n['name']:n for n in nodes}
    result = {}
    for name in index:
        k = name
        while k is not None and k not in PIVOTS:
            k = parent.get(k)
        if k is not None:
            result[name] = k
    for j,chain in enumerate(CHAINS):
        for i,name in enumerate(chain):
            d = index[name]['extras']
            assert tuple(json.loads(d['ocs_canopy_law']))==LAWS[name]
            assert d['ocs_canopy_driver']==(BOTH if j else FORE)
            if name in PARENT:
                assert parent.get(name)==PARENT[name],name
            else:
                assert parent.get(name)=='Shell_Front',name
            binding = {ROCKER:BOTH,AFT:REAR,DRIVE:FORE}.get(name)
            assert d.get('ocs_control_id')==binding
            if binding:
                assert d['ocs_seat_id']==int(name==AFT) and d['ocs_axis']=='x'
                assert d['ocs_rest']==0 and d['ocs_hood_deg']==LIMIT
                assert abs(d['ocs_range_deg']-degrees(turn(name,LIMIT)))<.0001
        retainers = {index[n].get('extras',{}).get('ocs_control_id')
                     for n in result if result[n]==chain[-1] and n!=chain[-1]}
        assert ('rear_' if j else '')+'canopy_breaker_pin' in retainers,retainers
    return result


def measured_poses(model,samples):
    """Build broad-phase and BVH inputs from browser world transforms.

    Each segment follows its own measured transform. A simultaneous
    command for both lids also exercises each dedicated control.
    """
    tags = partition(model.nodes)
    by_name = np.array([v.node for v in model.parts])[model.owner]
    fixed = {k:model.tri[np.isin(by_name,[n for n,v in tags.items() if v==k])]
             for k in PIVOTS}
    assert all(len(v) for v in fixed.values())
    poses = {k:[] for k in MEMBERS}
    count = {k:0 for k in MEMBERS}
    for item in samples:
        key,stroke = item['input'],item['value']
        row = {}
        for i,chain in enumerate(CHAINS):
            angle = LIMIT*stroke if key in (BOTH,(FORE,REAR)[i]) else 0
            for name in chain:
                current = np.asarray(item['matrices'][name]).reshape(4,4).T
                delta = current @ np.linalg.inv(model.transforms[name])
                delta[:3,3] *= 1000
                expected = rigid(name,angle,True)
                assert np.max(abs(delta[:3,:3]-expected[:3,:3]))<2.e-6,(key,stroke,name)
                assert np.max(abs(delta[:3,3]-expected[:3,3]))<.003,(key,stroke,name)
                row[name] = delta
        # Close the second pin to its rotating eye in the actual
        # WebGL transforms. This check uses the imported matrix chain.
        for sign in (-1,1):
            q = np.array([sign*402.1,SECOND[2],-SECOND[1]])
            gap = np.linalg.norm(placed(row[STRUT],q)-placed(row[PILOT],q))
            assert gap<.004,(key,stroke,gap)
        if key==BOTH:
            for driver,group in MEMBERS.items():
                poses[driver].append(np.concatenate([placed(row[n],fixed[n]) for n in group]))
        count[key] += 1
    assert min(count.values())>=39
    for key in MEMBERS:
        values = {round(LIMIT*r['value'],8) for r in samples if r['input']==key}
        assert set(range(LIMIT+1))<=values
    return poses


def crank_projection(model,checked):
    """Prove why the crank clears the fixed macro, using measured transforms.

    The rear pin leaves the 35-degree camera entirely. Check the full
    exported geometry, including glass, with a separating plane for
    every triangle. The fixed 52-degree view must retain the joint.
    """
    from views import VIEWS

    assert model.hash==checked['sha256']
    tags = partition(model.nodes)

    def camera(key):
        def point(x,y,z):
            return np.array([x,z,-y],float)
        _,eye,aim,fov = VIEWS[key]
        origin = point(*eye)
        forward = point(*aim)-origin
        forward /= np.linalg.norm(forward)
        right = np.cross(forward,[0,1,0])
        right /= np.linalg.norm(right)
        axes = np.array([right,np.cross(right,forward),forward]).T
        return origin,axes,np.tan(radians(fov/2))

    def project(frame,p):
        origin,axes,f = frame
        x,y,z = (p-origin) @ axes
        assert z>3
        return [float(600+400*x/(f*z)),float(400-400*y/(f*z))]

    def transform(name,flat):
        current = np.asarray(flat).reshape(4,4).T
        m = current @ np.linalg.inv(model.transforms[name])
        m[:3,3] *= 1000
        return m

    fixed,wide = camera('crank_head'),camera('aft_rocker')
    assert VIEWS['crank_head'][3]==35 and VIEWS['aft_rocker'][3]==52
    probe = np.array([-391.5,PIVOTS[LINK][2],-PIVOTS[LINK][1]])
    path = []
    poses = sorted((v['value'],v['matrices']) for v in checked['hoods'] if v['input']==BOTH)
    for value,frames in poses:
        world = {k:transform(k,v) for k,v in frames.items()}
        pin = placed(world[LINK],probe)
        error = np.linalg.norm(pin-placed(world[ROCKER],probe))
        assert error<.004 and np.linalg.norm(pin-placed(rigid(LINK,LIMIT*value,True),probe))<.004
        xy = project(wide,pin)
        assert 100<xy[0]<1100 and 100<xy[1]<700
        path.append(dict(deg=round(value*LIMIT,5),macro=project(fixed,pin),arm=xy,
                         pin_mm=pin.tolist(),joint_error_mm=float(error)))
    assert len(path)>=39 and {0,19,LIMIT} <= {v['deg'] for v in path}
    assert path[0]['deg']==0 and 500<path[0]['macro'][0]<700
    assert path[-1]['deg']==LIMIT and path[-1]['macro'][0]<-1000

    for driver,name in [('canopy_lever','CanopyHandle_Front'),
                        ('rear_canopy_lever','CanopyHandle_Rear')]:
        row = checked['shafts'][driver]
        world[name] = transform(name,row['frames'][row['values'].index(1)])
        tags[name] = name
    scene = model.tri.copy()
    parts = np.array([tags.get(p.node,'') for p in model.parts])[model.owner]
    for key,m in world.items():
        take = parts==key
        assert take.any(),key
        scene[take] = placed(m,scene[take])
    origin,axes,f = fixed
    # Unit normals, including the near cut. Positive means inside.
    planes = np.array([[0,0,1],[1,0,1.5*f],[-1,0,1.5*f],[0,1,f],[0,-1,f]])
    planes /= np.linalg.norm(planes,axis=1)[:,None]
    distances = (scene-origin) @ (axes @ planes.T)
    distances[:,:,0] -= 3.
    margin = float(-distances.max(axis=1).min(axis=1).max())
    assert margin>30,margin
    return dict(path=path,triangles=len(scene),outside_mm=margin)
