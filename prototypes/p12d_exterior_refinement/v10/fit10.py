# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""UE-input mesh clearance, using the resting GLB and primary animation in RFU."""
import sys,json,math
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths10 import *
from fit import Assembly,Contacts,BVHTree,Vector,Matrix
from reader import Clip

def region(a,name,fn):
    m=a.world(name,{})
    vs,fs=a.geom[name]
    vs=[m@v for v in vs]
    faces=[f for f in fs if fn([vs[i] for i in f])]
    return BVHTree.FromPolygons(vs,faces,all_triangles=True),vs,faces

def inspect(root):
    a=Assembly(root/NEW[0])
    clip=Clip(root/NEW[1])
    out={}
    for hand in 'LR':
        key='Duct_'+hand
        inner,vs,fs=region(a,key,lambda v:max(7.3405-q.y for q in v)>7.439)
        for n in ['MainWell_'+hand,'BrakeWell_'+hand,'WingBox_'+hand,'Airframe','AuxBearing_'+hand,
                'Fittings','Diverter_'+hand,'Light_Bay_'+hand,'Duct_'+('L' if hand=='R' else 'R')]:
            if n not in a.geom:continue
            hits=inner.overlap(a.tree(n))
            if hits:
                pts=[vs[i] for j,k in hits for i in fs[j]]
                rng=[[round(f(v)*1000,2) for v in zip(*pts)] for f in (min,max)]
                print(key,n,len(hits),rng)
                out[key+' / '+n]=[len(hits),rng]
    print('Contact list',out)
    dump(root/'inner.json',out)

from mathutils import Quaternion
from reader import interpolate
from clearance import intake

def pose(a,clip,t,names):
    p={}
    for n in names:
        m=a.rest[n]
        for field in ['rotation','translation','weights']:
            if (n,field) not in clip.channels:continue
            v=interpolate(*clip.channels[n,field],t,field=='rotation')
            if field=='rotation':
                x,y,z,w=v
                m=Matrix.Translation(m.translation)@Quaternion((w,x,-z,y)).to_matrix().to_4x4()
            if field=='translation':
                x,y,z=v
                m=m.copy()
                m.translation=(x,-z,y)
            if field=='weights':p['Weight_'+n]=v[0]
        p[n]=m
    return p

def checks(root,quick):
    a=Assembly(root/NEW[0])
    c=Clip(root/NEW[1])
    rigid=['StandbyCompass','Fittings','Airframe','Glazing','Glareshield_Front','AftDeck',
           'OpticalSight_CombinerGlass','PressureBay','StationView_E3Casting',
           'StationView_E3Relief','StationView_E3Ink','EjectionSeat_Front']
    mirrors=['Mirror_L','Mirror_R']
    assert all(a.parent[m]=='Canopy' for m in mirrors)
    assert a.parent['StandbyCompass']=='TigerII'
    fixed={n:a.tree(n) for n in rigid}
    g=Contacts(a)
    for k in rigid[2:]:g.pair(rigid[0],k,0,{},fixed)
    g.pair(*mirrors,0,{},dict(fixed))
    for s in mirrors:
        h=a.tree(s).overlap(a.tree('Canopy'))
        mat=a.world(s,{})
        vs,fs=a.geom[s]
        pts=[mat@vs[j] for i,_ in h for j in fs[i]]
        print('Socket contact',s,len(h),[[round(fn(v)*1000,1) for v in zip(*pts)] for fn in (min,max)] if h else None)
        assert h
    print('Fixed bow joint',len(a.tree(rigid[0]).overlap(a.tree('Fittings'))))
    span=30 if quick else 600
    hinge=[]
    for i in range(span+1):
        t=5*i/span
        p=pose(a,c,t,['Canopy'])
        hinge.append(math.degrees(p['Canopy'].to_quaternion().angle))
        trees=dict(fixed)
        for m in mirrors:
            for n in rigid:g.pair(m,n,t,p,trees)
        g.pair('Canopy',rigid[0],t,p,trees)
    print('Hood',g.count,g.hits)
    stem=Vector((-.4992,3.366,1.5397))
    drift=[]
    v=Contacts(a)
    points=a.geom['AoA_Port'][0]
    minimum=1.
    samples=32 if quick else 1092
    angles=[]
    for i in range(samples+1):
        t=21.7+4.55*i/samples
        p=pose(a,c,t,['AoA_Port'])
        m=a.world('AoA_Port',p)
        drift.append((m@stem-stem).length*1000)
        angles.append(math.degrees(m.to_euler().x))
        trees=dict(fixed)
        for n in ('Airframe','Fittings'):v.pair('AoA_Port',n,t,p,trees)
        if i%4==0:
            for q in points[::3]:
                minimum=min(minimum,a.tree('Airframe').find_nearest(m@q)[3])
    print('AoA',v.count,v.hits,max(drift),minimum)
    result={'park_sha':a.sha,'cycle_sha':digest(root/NEW[1]),
        'bow':dict(samples=span+1,pairs=g.count,hits=g.hits,stroke_deg=max(hinge),end_deg=hinge[-1],fixed=rigid),
        'vane':dict(samples=samples+1,pairs=v.count,hits=v.hits,max_axis_error_mm=max(drift),angles=[min(angles),max(angles),angles[-1]],
                   rest_end_error_mm=drift[-1],min_sample_vertex_skin_mm=minimum*1000)}
    dump(root/'fit.json',result)
    w=Contacts(a)
    targets={}
    for tag in 'LR':
        k='Duct_'+tag
        targets[k]=region(a,k,lambda v:max(7.3405-q.y for q in v)>7.439)[0]
    for tag in 'LR':
        k='Duct_'+tag
        for start,end,names in [(4.9,12.95,[f'Aux_{tag}_{j}' for j in range(8)]),
               (29.65,34.45,[x+'_'+tag for x in ('SpeedBrake','BrakeJack','BrakeRod')]),
               *[(l,h,[x+'_'+tag for x in ('LandingGear_Main','Stroke_Main','Wheel_Main','Carcass_Main',
                 'MainDoor_Inboard','MainDoor_Strut','BrakeBridge_Main','ScissorFoot_Main','ScissorTop_Main')])
                  for l,h in [(15.55,20.25),(34.6,39.95),(78.5,83.3),(87.8,99.)]]]:
            nstep=8 if quick else math.ceil((end-start)*30)
            for i in range(nstep+1):
                t=start+(end-start)*i/nstep
                trees=dict(targets)
                p=pose(a,c,t,names)
                for n in names:w.pair(n,k,t,p,trees)
    print('Duct',w.count,w.hits)
    r=intake(a,quick)
    print('Rotor',r.count,r.hits)
    result['trunks']=dict(pairs=w.count,hits=w.hits,rotor_pairs=r.count,rotor_hits=r.hits)
    dump(root/'fit.json',result)

if __name__=='__main__':
    root=work(sys.argv[-1])
    inspect(root)
    checks(root,'--quick' in sys.argv)
