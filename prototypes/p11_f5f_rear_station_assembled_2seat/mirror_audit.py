"""Measure the optical geometry of the four F-2 mirrors in the exported asset.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

All distances here are glTF world mm. The targets are design surfaces,
not a lens prescription. Reflection stops at the nearest opaque surface.
"""
from collections import Counter
import json
from math import radians, sin, cos
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0,str(HERE))
from instrument_audit import EYES, OFFSETS, Export


def unit(v):
    return v/np.linalg.norm(v,axis=-1,keepdims=True)


def reflect(r,n):
    return r-2*n*np.sum(r*n,axis=-1,keepdims=True)


def normal(point,center,axis):
    d = point-center
    return unit(axis+(d-np.outer(d@axis,axis))/720)


def design(seat,side):
    c = np.array([side*351*cos(radians(40.5)),142.373437 if seat else -6.279936,
                  905 if seat else -500])
    a = np.array([-side*sin(radians(10 if seat else 8)),0,cos(radians(10 if seat else 8))])
    return c,a


def measure(t,n,seat,side):
    center,axis = design(seat,side)
    # Coordinates in the aperture plane. Bound area, every vertex and
    # the maximum chordal deviation over each full triangle.
    vertical = np.array([0,1,0])
    xy = (t-center) @ np.array([np.cross(vertical,axis),vertical]).T
    depth = (center-t)@axis
    residual = np.abs(np.sum(xy**2,axis=-1)/1440-depth)
    assert residual.max()<.001, residual.max()
    edge = np.roll(xy,-1,axis=1)-xy
    d2 = np.sum(edge*edge,axis=2)
    area = np.linalg.det((xy-xy[:,:1])[:,1:])*.5
    assert np.min(area)>.01 and abs(area.sum()-6983.1505)<.15, (area.min(),area.sum())
    # The quadratic interpolation error reaches its maximum at the
    # circumcentre for acute triangles, on the longest edge otherwise.
    h2 = d2.max(1)*.25
    acute = d2.max(1)*2<d2.sum(1)
    h2[acute] = d2[acute].prod(1)/(16*area[acute]**2)
    worst = h2.max()/1440+residual.max()
    assert worst<.051, worst
    bary = np.array([[1.,0,0],[0,1.,0],[0,0,1.],[1/3]*3,[.4,.4,.2],[.2,.4,.4]])
    points = (bary@t).reshape(-1,3)
    actual = unit((bary@n).reshape(-1,3))
    ideal = normal(points,center,axis)
    assert (actual@axis).min()>.99
    errors = []
    for offset in ((0,0,0),(120,31,-70),(-120,-40,-42),(0,95,39)):
        for x in OFFSETS:
            incident = unit(points-EYES[seat]-offset-[x,0,0])
            outgoing = reflect(incident,actual)
            goal = reflect(incident,ideal)
            dot = np.sum(outgoing*goal,axis=-1)
            errors.append(np.degrees(np.arccos(np.clip(dot,-1,1))))
    peak = np.max(errors)
    assert peak<.05, peak
    return dict(triangles=len(t), area_mm2=round(float(area.sum()),3),
                max_sag_bound_mm=round(float(worst),6), ray_tests=int(np.size(errors)),
                mean_error_deg=round(float(np.mean(errors)),6), max_error_deg=round(float(peak),6))


def eye_returns(model):
    """First opaque surface in a reflected ray. A missing return means
    an outside sightline in the isolated cockpit, regardless of glass tint.
    """
    from mathutils.bvhtree import BVHTree
    mask = np.array([p.opaque for p in model.parts])[model.owner]
    t = model.tri[mask]
    owner = model.owner[mask]
    tree = BVHTree.FromPolygons(t.reshape(-1,3).tolist(),
                                np.arange(len(t)*3).reshape(-1,3).tolist(),all_triangles=True)
    names = [p.node for p in model.parts]

    def check(part,eye,center,axis,side=96):
        # At the centre ray these span 167 mm in the aperture plane.
        right = unit(np.cross(center-eye,[0,1,0]))
        up = unit(np.cross(right,center-eye))
        grid = (np.arange(side)+.5-side*.5)*167/side
        d = unit((center-eye)+grid[:,None]*right+grid[:,None,None]*up)
        selected = []
        rays = []
        for ray in d.reshape(-1,3):
            pos,_,index,_ = tree.ray_cast(eye,ray)
            if index is not None and owner[index]==part:
                selected.append(tuple(pos))
                rays.append(ray)
        assert len(rays)>500,(len(rays),eye,center)
        n = normal(np.asarray(selected),center,axis)
        out = reflect(np.asarray(rays),n)
        surfaces = Counter()
        for point,dr in zip(selected,out):
            _,_,hit,_ = tree.ray_cast(point+.01*dr,dr)
            surfaces[names[owner[hit]] if hit is not None else 'outside']+=1
        return dict(samples=len(rays), outside_pct=round(100*surfaces['outside']/len(rays),3),
                    hits=dict(surfaces.most_common()))

    return check


def projected_mirrors(model):
    """Map the delivered silver, after occlusion, to the unchanged camera pixels.

    The two fixed edge boxes used for single-seat fittings now look at
    bare sky. Use all pixels whose two-pixel neighbourhood hits the same
    specular surface, with a minimum of 32 x 60 actual samples per side.
    """
    from mathutils.bvhtree import BVHTree
    from views import VIEWS
    mask = np.array([p.opaque for p in model.parts])[model.owner]
    t,owner = model.tri[mask],model.owner[mask]
    tree = BVHTree.FromPolygons(t.reshape(-1,3).tolist(),
                                np.arange(len(t)*3).reshape(-1,3).tolist(),all_triangles=True)
    regions = {}
    for seat,key in enumerate(('pilot','wso')):
        _,eye,target,fov = VIEWS[key]
        forward = unit((np.array(target)-eye)[[0,2,1]]*[1,1,-1])
        right = unit(np.cross(forward,[0,1,0]))
        up = np.cross(right,forward)
        focus = 400/np.tan(radians(fov/2))
        eye = np.asarray(eye)[[0,2,1]]*[1,1,-1]
        assert np.allclose(eye,EYES[seat])
        regions[key] = []
        label = ('Pilot','Instructor')[seat]+'Canopy_Frame'
        index, = [i for i,p in enumerate(model.parts) if p.node==label and p.material=='Silvered mirror']
        for side in (-1,1):
            points = model.parts[index].xyz
            q = points[points[:,0]*side>0]-eye
            px = [600,400]+focus*(q@np.array([right,-up]).T)/(q@forward)[:,None]
            lo = np.maximum(np.floor(px.min(0)).astype(int),0)
            hi = np.minimum(np.ceil(px.max(0)).astype(int),[1200,800])
            silver = np.zeros((800,1200),bool)
            for y in range(lo[1],hi[1]):
                base = focus*forward+(399.5-y)*up
                rays = base+np.arange(lo[0]-599.5,hi[0]-599.5)[:,None]*right
                for x,d in enumerate(rays,lo[0]):
                    _,_,j,_ = tree.ray_cast(eye,d)
                    if j is not None and owner[j]==index:
                        silver[y,x] = True
            inside = silver.copy()
            for dy in (-2,-1,0,1,2):
                for dx in (-2,-1,0,1,2):
                    inside &= np.roll(silver,(dy,dx),axis=(0,1))
            inside[:2] = inside[-2:] = False
            inside[:,:2] = inside[:,-2:] = False
            runs = []
            for y in np.flatnonzero(inside.any(1)):
                edges = np.flatnonzero(np.diff(np.r_[False,inside[y],False]))
                for x0,x1 in edges.reshape(-1,2):
                    runs.append([int(y),int(x0),int(x1)])
            assert inside.sum()>=32*60,(key,side,inside.sum())
            print(key,side,'projected',int(silver.sum()),'silver pixels, interior',int(inside.sum()))
            regions[key].append(dict(visible=int(silver.sum()),samples=int(inside.sum()),runs=runs))
    return regions


def audit(model):
    report = dict(sha256=model.hash,offsets_mm=list(OFFSETS),mirrors={})
    cast = eye_returns(model)
    for i,p in enumerate(model.parts):
        if p.material!='Silvered mirror':
            continue
        names = ['PilotCanopy_Frame','InstructorCanopy_Frame']
        seat = names.index(p.node)
        vertices = p.xyz[p.faces]
        for side in (-1,1):
            indices = (vertices[:,:,0]*side>0).all(axis=1)
            assert indices.sum()*2==len(vertices)
            n = p.normals[p.faces[indices]]
            key = ('pilot','instructor')[seat]+('_L' if side<0 else '_R')
            assert key not in report['mirrors']
            m = measure(vertices[indices],n,seat,side)
            c,a = design(seat,side)
            m['center_mm'] = c.tolist()
            m['axis'] = a.tolist()
            m['at_rest'] = [cast(i,EYES[seat]+[x,0,0],c,a) for x in OFFSETS]
            world = [v['outside_pct'] for v in m['at_rest']]
            assert max(world)-min(world)>5 and 0<world[3]<100,(key,world)
            print(key,m['triangles'],'triangles, peak reflected ray error in degrees',
                  m['max_error_deg'],'outside percent by station eye X',world)
            report['mirrors'][key] = m
    assert len(report['mirrors'])==4
    report['projected'] = projected_mirrors(model)
    return report


if __name__=='__main__':
    result = audit(Export((HERE/'f5f_2seat.glb').read_bytes(),False))
    out = HERE/'_renders'
    out.mkdir(exist_ok=True)
    (out/'mirror_geometry.json').write_text(json.dumps(result,indent=2)+'\n')
