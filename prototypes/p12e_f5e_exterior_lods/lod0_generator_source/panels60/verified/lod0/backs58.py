# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Retest the previously buried cabin faces on the actual retained opaque shell."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from hidden49 import Ship,groups,hidden,apply,normalize,halfspace,tree
from fit49 import extract,to_world
from data49 import *
from mathutils import Vector
before=task/'_renders/l0r6d/review-72fbe1625439-d02b0e50db'
blocked=load(before/'results/blind.json')['faces']
seats=['EjectionSeat_Front','StationView_ConsolesRelief']
def snapshot():
    raw=load(scratch/'body-visibility.json')['faces']
    related={seats[0]:[9,10,11,43,75],seats[1]:[165]}
    return {n:sorted((set(blocked[n])-set(raw.get(n,[])))|set(related[n])) for n in seats}
def samples(ship,check):
    out=[]
    for n,ids in check.items():
        v,dp,tri=ship.geo[n]
        for i in ids:
            verts=apply(v[np.asarray(tri[i])],ship.rest[n])
            a,b,c=verts
            normal=normalize(np.cross(b-a,c-a))
            centre=verts.mean(0)
            for pt in (centre,*list(.989*verts+.011*centre),
                         *list(.012*verts+.494*(np.roll(verts,1,axis=0)+np.roll(verts,-1,axis=0)))):
                out.append((n,i,pt,normal))
    return out
def inspect(path,points,src):
    reader=Read(path)
    geo,materials,owner=extract(reader)
    rest=to_world(reader)
    tags=groups(src)
    static=[v for _,v in tags.items() if seats[0] in v][0]
    assert seats[1] in static
    faces=[]
    who=[]
    for n in sorted(static):
        if n not in geo:continue
        allfaces=geo[n]
        if np.any(allfaces[:,:,3:6]):continue
        sel=~np.isin(materials[n],[21,20,24,46,47,55,61,62,63,76])
        at=allfaces[sel,:,:3]
        p=apply(at,rest[owner[n]])
        assert np.isfinite(p).all()
        faces.extend(p)
        who.extend([n]*len(p))
    p=np.asarray(faces)
    bvh=tree(p.reshape(-1,3),np.arange(p.size//3).reshape(-1,3).tolist())
    directions=np.vstack([halfspace(78,.021),halfspace(328,1.22),halfspace(1470,.69)])
    exposed=[];total=0;depth=0.;longest=0.;miss=[];hist={}
    for n,i,o,norm in points:
        for d in directions[directions@norm>.001]:
            total+=1
            aim=Vector(d);start=Vector(o+d*.000006);ray=start
            for cut in range(40):
                hit=bvh.ray_cast(ray,aim,16.)
                if hit[0] is None:
                    exposed.append([n,i,list(o),list(d)]);break
                if hit[1].dot(aim)>.0001:
                    span=(start-hit[0]).length
                    depth=max(depth,span)
                    hist[who[hit[2]]]=hist.get(who[hit[2]],0)+1
                    if span>.720:miss.append([n,i,who[hit[2]],span])
                    break
                ray=hit[0]+aim*.000008
            else:raise RuntimeError('ray depth')
            longest=max(longest,cut)
    result=dict(sha256=digest(path),rays=total,visible=len(exposed),max_hit_distance_m=depth,
            depth=longest,over720mm=len(miss),long_samples=miss[:3],escapes=exposed,blockers=hist)
    print(str(result)[:480])
    return result
if __name__=='__main__':
    ship=Ship('local')
    diff=snapshot()
    points=samples(ship,diff)
    print('Previously hidden indices',diff)
    if points:
        results={name:inspect(loc/'runtime/f5e_exterior_lod0.glb',points,ship) for name,loc in [('control',before),('candidate',scratch)]}
        added=[r for r in results['candidate']['escapes'] if r not in results['control']['escapes']]
        print('Additional escapes',len(added))
        dump(scratch/'seat-rays.json',dict(ids=diff,added=added,**results))
        assert not added
