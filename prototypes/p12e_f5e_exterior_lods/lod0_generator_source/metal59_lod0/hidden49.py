# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit49 import *
from seen49 import groups
from collections import Counter
# Nonfunctional backs of ancillary fittings only. No load or attachment
# surface, optical surface, lamp, rotating stage, cutout or sheet is eligible.
eligible=('StationView_','PressureBay','AftDeck','StandbyCompass','Glareshield_Front',
    'EjectionSeat_Front','Canopy','Fittings','VerticalFin','Light_Bay','Light_Landing','MainWell',
    'NoseWell','Chute_Bay','Blade_Aerial','Fittings_StarterDoor','Airframe','J85_L','J85_R','LandingGear_Main','LandingGear_Nose',
    'MainDoor_Inboard','MainDoor_Strut','NoseDoor_Aft','NoseDoor_Forward','Stroke_Nose','Stroke_Main','SpeedBrake',
    'BrakeWell','Station_Inbd','Station_Outbd','Station_Tip','Station_CL','NoseBearing','MainBearing','WingBearing',
    'AuxBearing','JackBearing','BrakeBearing','Bearings','Fittings_Hook','PurgeBox','Mirror','Chute_Lid',
    'Starter_leaf','Hood_Link','Deck_Link','Light_Form','Light_White','Light_Wing','SillSeal','GunGasDeflector','Hook_arm','SideBraceMount','InboardBearing','CuffBearing',
    'ScissorFoot_Main','ScissorKnee_Main','Stay','UpperSideBrace','LowerSideBrace','TrunnionDoor')
def select(n):
    return n in eligible or n.startswith(tuple(k+'_' for k in eligible if k!='Fittings')+('StationView_',))
def frozen(n,m,p):
    if n.startswith('Mirror_') or not select(n):return np.ones(len(p),bool)
    keep=np.isin(m,[9,77,22,78,79,21,20,24,61,62,76,29,30,31,32,33,46,47,51,53,54,55,56,57,58,59,60,80,81])
    if n=='Airframe':keep|=~np.isin(m,[4,6,7,11,15])
    # Never cull a swept-interface lip, hydraulic bearing land or
    # receiver window. Permit the obscured backs of interior structural
    # brackets, seats, sight-control boxes and small well-side fittings.
    if n.startswith(('MainWell','NoseWell','EjectionSeat_','StationView_','Hook_arm','Stroke_')):
        keep=np.isin(m,[20,21,24,46,47,55,61,62,63,76])
    if n=='Fittings':keep|=np.isin(m,[87,88,89,92,93,94,95,96,97])
    if n.startswith(('InboardBearing','CuffBearing','Stay','UpperSideBrace','LowerSideBrace','SideBraceMount','TrunnionDoor')):
        keep|=np.ptp(p,axis=1).max(1)>.075
    if n.startswith('Light_Landing'):keep|=np.isin(m,[45,52,54,55])
    if n.startswith('J85_'):keep|=m!=71
    if n=='Fittings_StarterDoor':keep|=m!=16
    keep|=(np.ptp(p,axis=1).max(1)>.17) | np.isin(m,[43,44,45,52])
    return keep
def halfspace(n=196,shift=0.):
    i=np.arange(n);a=(i+.5)*(2/n)-1;b=np.sqrt(1-a*a)
    ph=i*(math.pi*(3-math.sqrt(5)))+shift
    return np.vstack([np.eye(3),-np.eye(3),np.column_stack([a,b*np.cos(ph),b*np.sin(ph)])])
def hidden(a,names,count=196,steps=4,masked={},only=None):
    # A triangle is ineligible if any point has an unobstructed line
    # toward an observer in its front hemisphere. Include only opaque,
    # front-facing blockers on the same rigid carrier. Exclude glass and
    # decals. Require a second run against the *retained* set.
    faces=[];refs={};base=0;end=0
    for n in names:
        p,d,ix=a.geo[n]
        if d.any():continue
        tri=apply(p,a.rest[n])[np.array(ix)]
        keep=~np.isin(a.mat[n],[21,20,24,46,47,55,61,62,63,76])
        if n in masked:keep[masked[n]]=False
        faces.append(tri[keep])
        if select(n):
            pick=np.zeros(len(tri),bool)
            if only is None:pick=~frozen(n,a.mat[n],tri)
            elif n in only:pick[only[n]]=True
            refs[n]=(np.flatnonzero(pick),tri[pick])
        end+=len(tri)
    p=np.vstack(faces);f=np.arange(p.size//3).reshape(-1,3)
    bvh=tree(p.reshape(-1,3),f.tolist())
    result={}
    test=halfspace(count,1.22 if masked else .021)
    for n,(ix,pt) in refs.items():
        if not len(pt):continue
        live=np.zeros(len(pt),bool)
        center=pt.mean(1);norm=normalize(np.cross(pt[:,1]-pt[:,0],pt[:,2]-pt[:,0]))
        for j in range(steps):
            start=np.flatnonzero(~live)
            if not len(start):break
            near=pt[start];avg=center[start]
            if j==0:orig=avg
            elif j<4:orig=.989*near[:,j-1]+.011*avg
            else:orig=near[:,j-4]*.012+.494*(near[:,j-6]+near[:,j-5])
            normal=norm[start]
            for d in test:
                current=np.flatnonzero((normal@d>.001)&~live[start])
                if not len(current):continue
                pts=orig[current]+d*.000006
                aim=Vector(d)
                def clear(pt):
                    hit=bvh.ray_cast(pt,aim,.72)
                    for _ in range(4):
                        if hit[0] is None:return True
                        if hit[1].dot(aim)>.0001:return False
                        hit=bvh.ray_cast(hit[0]+aim*.000008,aim,.72)
                    return True
                free=np.array([clear(v) for v in pts.tolist()])
                live[start[current[free]]]=True
        result[n]=ix[~live].tolist()
    return result
def run(a):
    output={}
    allowed=load(control/'results/blind.json')['faces']
    # Also protect every original visible triangle of the last inlet
    # revision. This can only retain additional faces after both ray tests.
    last=work/'review-1290573b91b3-6f10dd649c/results/blind.json'
    assert digest(last)=='1ef37938f1c1c0d0a9959898db2befec07696682a8f995dd1176630ffe0f3765'
    previous=load(last)['faces']
    current=task/'_renders/l0r6c/review-0666caf60838-5c961d136c/results/blind.json'
    assert digest(current)=='404d1bf2d1d12691d0def43c952869d0c7641c04f1ec235c9e31667fb19e77f5'
    locked=load(current)['faces']
    for k,names in groups(a).items():
        if not any(map(select,names)):continue
        first=hidden(a,names,78,4)
        second=hidden(a,names,328,7,first,first)
        for n,ix in second.items():
            # D01-D04. The revised backing can also hide a back triangle
            # on the protected seat and console. Retain those original
            # triangles even if both visibility passes would remove them.
            keep={'EjectionSeat_Front':(2632,34),'StationView_ConsolesRelief':(134,0)}
            if n in keep:
                face,material=keep[n]
                assert a.mat[n][face]==material
                ix=[f for f in ix if f!=face]
            # A relocated bow or wider duct can change ray visibility.
            # Keep every face retained in ed0a8a648e65 as well as any
            # newly visible backs. Only the hood itself is re-indexed.
            if n!='Canopy':
                original=set(allowed.get(n,[])) & set(previous.get(n,[]))
                original.intersection_update(locked.get(n,()))
                if n=='Fittings':
                    # Address the earlier shape by source triangle id,
                    # accounting for the simplified rubber backing.
                    with np.load(scratch/'stamp57.npz')as pad:ids=pad['source']
                    assert len(ids)==len(a.rows[n])
                    ix=[j for j in ix if ids[j] in original]
                else:ix=[j for j in ix if j in original]
            if ix:
                assert len(ix)<len(a.rows[n])
                output[n]=ix
    hashes={n:digest(scratch/'formed'/(n+'.npz')) for n in output}
    print('blocked backs',sum(map(len,output.values())),{n:len(i) for n,i in output.items()},flush=True)
    dump(scratch/'blind.json',dict(inputs=hashes,faces=output))
if __name__=='__main__':
    airframe=Ship('local')
    # Visibility has to use the same 16 rest pivots as the final export.
    for hand,sign in [('L',-1),('R',1)]:
        for i in range(8):airframe.rest[f'Aux_{hand}_{i}'][0,3]+=sign*25./512.
    run(airframe)
