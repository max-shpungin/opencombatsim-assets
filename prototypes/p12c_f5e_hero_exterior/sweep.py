# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check triangles from the local GLB and build reproducible UE pose samples."""
import hashlib
import json
import math
import sys
from itertools import combinations
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
OUT = HERE/'_renders'
PATH = OUT/'F5E.glb'
sys.dont_write_bytecode = True
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(PATH),merge_vertices=False)
objs = bpy.context.scene.objects
rest = {o.name:o.matrix_local.copy() for o in objs}
laws = {o.name:json.loads(o['ocs_motion']) for o in objs if 'ocs_motion' in o}
geom = {o.name:([v.co.copy() for v in o.data.vertices],[t.vertices[:] for t in o.data.loop_triangles])
        for o in objs if o.type=='MESH'}
fail = {}
tests = {}
report = dict(sha256=hashlib.sha256(PATH.read_bytes()).hexdigest(),tests=tests,contacts=fail)
def group(key):
    return sorted(n for n,k in laws.items() if k['group']==key)


def world(n,pose):
    par = objs[n].parent
    m = pose.get(n,rest[n])
    return world(par.name,pose)@m if par else m


def tree(name,pose):
    points,faces = geom[name]
    m = world(name,pose)
    return BVHTree.FromPolygons([m@p for p in points],faces,all_triangles=True)


base = {n:tree(n,{}) for n in geom}
def pair(k,a,b,frame,phase):
    tests[phase] = tests.get(phase,0)+1
    hits = a.overlap(b)
    if hits:
        row = fail.setdefault(k,dict(first=frame,count=0,peak=0))
        row['count']+=1
        if len(hits)>row['peak']:
            row.update(peak=len(hits),at=frame)


def xyz(v):
    return Vector((v[0],-v[2],v[1]))


def rotate(n,deg):
    return rest[n]@Matrix.Rotation(math.radians(deg),4,xyz(laws[n]['axis']))


def gear(t):
    p = {}
    for k,u in [('Gear',(t-.15)/.7),('NoseDoors',(t-.85)/.15)]:
        for n in group(k):
            p[n] = rotate(n,laws[n]['travel'][1]*min(max(u,0.),1.))
    return p


def brakes(deg):
    p = {}
    assert 0<=deg<=45
    for s in 'LR':
        plate,body,rod = [k+'_'+s for k in ('SpeedBrake','BrakeJack','BrakeRod')]
        p[plate] = rotate(plate,deg)
        anchor = rest[body].translation
        target = p[plate]@xyz(laws[body]['jack']['pin'])
        delta = target-anchor
        orientation = Matrix.Rotation(math.atan2(-delta.z,-delta.y),4,'X')
        p[body] = Matrix.Translation(anchor)@orientation
        end = min(v.y for v in geom[rod][0])
        p[rod] = Matrix.Translation(target-orientation@Vector((0,end,0)))@orientation
        error = (p[rod]@Vector((0,end,0))-target).length
        report['pin_error_m'] = max(report.get('pin_error_m',0),error)
        bury = .205-(delta.length+end+min(-v.y for v in geom[rod][0]))
        report['min_engagement_m'] = min(report.get('min_engagement_m',1),bury)
    return p


def canopy(t):
    law = laws['Canopy']
    pivot = xyz(law['virtual_center'])
    d = Vector((0,0,law['lift_m']*min(1,t*10)))
    mat = Matrix.Translation(pivot+d)@Matrix.Rotation(math.radians(38*t),4,'X')
    delta = mat@Matrix.Translation(-pivot)
    p = {'Canopy':delta@rest['Canopy']}
    for s in 'LR':
        body,rod = 'Stay_'+s,'Piston_'+s
        a,b = rest[body].translation,delta@rest[rod].translation
        rot = (b-a).to_track_quat('Z','Y').to_matrix().to_4x4()
        p[body],p[rod] = Matrix.Translation(a)@rot,Matrix.Translation(b)@rot
        report['stay_engagement_m'] = min(report.get('stay_engagement_m',1),.536+.537-(b-a).length)
    return p


def aux(t):
    return {n:rotate(n,t*law['travel'][1]) for n,law in laws.items() if n.startswith('Aux_')}


def nozzles(l,r):
    return {n:rotate(n,law['travel'][1]*(1-(l if '_L_' in n else r))) for n,law in laws.items()
            if n.startswith('J85_Feather')}


def surfaces(pitch,yaw,le,te,left,right):
    p = {'Rudder':rotate('Rudder',yaw)}
    for side,roll in [('L',left),('R',right)]:
        for k,v in [('Stabilator',pitch),('Aileron',roll),('LeadingEdgeFlap',-le),('TrailingEdgeFlap',te)]:
            n = k+'_'+side
            p[n] = rotate(n,v)
    return p


def compare(p,obstacles,t,label,inter=True):
    moving = {n:tree(n,p) for n in p if n in geom}
    for n,a in moving.items():
        for k in obstacles:
            pair(n+' / '+k,a,base[k],t,label)
    if inter:
        for n,k in combinations(moving,2):
            pair(n+' / '+k,moving[n],moving[k],t,label)


gauges = sorted(n for n in geom if n.startswith('Gauge_'))
sliders = sorted(n for n in geom if 'hike_fraction' in objs[n])
mounts = group('Stations')


def hike(t):
    return {n:Matrix.Translation((0,0,-.3302*t*objs[n]['hike_fraction'])) for n in sliders}


def fit():
    pair('cockpit / nose well',base['PressureBay'],base['NoseWell'],0,'fixed')
    report['junctions'] = {}
    for s in 'LR':
        for a,b in [('Airframe','Diverter_'+s),('Diverter_'+s,'Duct_'+s),
                    ('Airframe','WingBox_'+s),('Duct_'+s,'WingBox_'+s)]:
            count = len(base[a].overlap(base[b]))
            assert count,(a,b)
            report['junctions'][a+' / '+b] = count
        # Trace the stand-off channel where the swept splitter crosses the
        # barrel. Three directions and a 100 x 20 grid per side as in P-12a.
        sign = -1 if s=='L' else 1
        for i in range(100):
            for j in range(20):
                at = Vector((sign*(.421+.0047*j),7.3405-6.21-.0097*i,1.51))
                for direction in ((0,0,-1),(sign*.15,.54,-1),(-sign*.25,-.31,1)):
                    assert base['Diverter_'+s].ray_cast(at-Vector(direction),direction)[0] is not None
    tests['diverter_rays'] = 12000
    fixed = ['Airframe','Fittings','PressureBay','Glazing','Glareshield_Front',
             'OpticalSight_CombinerGlass','EjectionSeat_Front']
    report['sill_contact_deg'] = {'L':[], 'R':[]}
    for degree in [0,.05,.1,.15,.2,.25,.5,.75]+[i/2 for i in range(2,77)]:
        p = canopy(degree/38)
        for n in p:
            a = tree(n,p)
            if n=='Canopy':
                for side in 'LR':
                    if a.overlap(base['SillSeal_'+side]):
                        report['sill_contact_deg'][side].append(degree)
            for k in fixed:
                pair(n+' / '+k,a,base[k],degree,'canopy')
            if n.startswith('Stay_'):
                pair(n+' / lid',a,tree('Canopy',p),degree,'canopy')
    for contact in report['sill_contact_deg'].values():
        assert contact and contact[0]==0 and max(contact)<=.15,contact
    for i in range(21):
        compare(aux(i/20),['Airframe','Markings','Fittings'],i,'auxiliary')
    for n in ['PressureBay','Canopy','Glazing','Glareshield_Front','Airframe']:
        pair('Seat / '+n,base['EjectionSeat_Front'],base[n],0,'seat')
    for i in range(91):
        compare(brakes(i/2),['Airframe','BrakeWell_L','BrakeWell_R','Station_CL']+
                (gauges if i<=60 else []),i/2,'brakes',False)


def chassis():
    assert len(group('NoseDoors'))==6 and len(sliders)==3 and len(gauges)==len(mounts)==7
    report['nose_bearing_min_contacts'] = {}
    for key in ('NoseDoor_Aft','NoseDoor_Forward'):
        count = min(len(tree(key,gear(i/100)).overlap(base['NoseBearing'])) for i in range(85,101))
        assert count
        report['nose_bearing_min_contacts'][key] = count
    fixed = [n for n in base if n.startswith(('WingBox','Duct_','NoseWell','Fittings','MainWell',
                         'FixedCuff','TrunnionCuff','Airframe','Blade_Aerial','PressureBay'))]+mounts+gauges
    for i in range(21):
        compare(hike(i/20),fixed+['NoseDoor_Forward','NoseDoor_Aft'],i,'hike',False)
    # Slider components form one locked leg in flight. Test its composite
    # against all other leaves, retaining the individual linkage transforms.
    for sign in (1,-1):
        for i in range(101):
            u = i/100 if sign>0 else (100-i)/100
            p = gear(u)
            moving = {n:tree(n,p) for n in list(p)+sliders}
            label = 'retract' if sign>0 else 'extend'
            for n,a in moving.items():
                for k in fixed:
                    pair(n+' / '+k,a,base[k],i,label)
            for n,k in combinations(moving,2):
                if {n,k}<=set(sliders+['LandingGear_Nose']):
                    continue
                pair(n+' / '+k,moving[n],moving[k],i,label)
    for steps in (range(740,801),range(800,739,-1)):
        for step in steps:
            p = gear(step/1000)
            for side in 'LR':
                leg,door = 'LandingGear_Main_'+side,'MainDoor_Inboard_'+side
                pair(leg+' / '+door,tree(leg,p),tree(door,p),step,'hinge_detail')
    # Also traverse the historical eased strut law within the same phase.
    for i in range(101):
        f = i/100
        u = f*f*(3-2*f)
        p = gear(.15+.7*u)
        for s in 'LR':
            leg,door = 'LandingGear_Main_'+s,'MainDoor_Inboard_'+s
            pair(leg+' / '+door,tree(leg,p),tree(door,p),i,'eased_hinges')
    for n in gauges:
        for k in fixed+['WingTransfers_L','WingTransfers_R']:
            if k!=n:
                pair(n+' / '+k,base[n],base[k],0,'loaded')
    report['station_frames'] = {}
    for i in range(1,8):
        k = 'Station_'+str(i)
        n = 'Gauge_'+str(i)
        assert objs[n].parent.name==k and objs[k].parent.name in mounts
        m = world(k,{})
        report['station_frames'][k] = dict(rack=objs[k].parent.name,offset=list(rest[k].translation),
                    centre=list(m.translation),ground_m=min((m@v).z for v in geom[n][0]))
        assert report['station_frames'][k]['ground_m']>0


def control_surfaces():
    fixed = [n for n in base if n.startswith(('Airframe','Fittings','WingBox','Duct_','VerticalFin',
                        'Markings','WingTransfers','MainWell','FixedCuff','TrunnionCuff','J85_'))]+mounts+gauges
    report['stabilator_deg'] = {}
    for deg in [0,-8.5,-17,2.5,5,0]:
        p = surfaces(deg,0,0,0,0,0)
        for side in 'LR':
            n = 'Stabilator_'+side
            m = world(n,p)
            assert 'TailplanePivot' not in laws and 'TailplanePivot' not in p
            delta = m.to_3x3()@Vector((0,-.45,0))
            value = math.degrees(math.atan2(-delta.z,-delta.y))
            assert abs(value-deg)<.0001
            report['stabilator_deg'].setdefault(side,[]).append(round(value,4))
    for i in range(61):
        f = i/60
        p = surfaces(-17+22*f,-30+60*f,24*f,20*f,-35+60*f,25-60*f)
        compare(p,fixed,i,'surfaces')
    for s in 'LR':
        a,b = 'TrailingEdgeFlap_'+s,'Aileron_'+s
        for i in range(17):
            f = tree(a,{a:rotate(a,20*i/16)})
            for angle in (-35,-25,-18.5,-9,0,7,14,18,25):
                pair(a+' / '+b,f,tree(b,{b:rotate(b,angle)}),[i,angle],'split')


def engines():
    # One aperture command and one indexed surface per engine. Retain rigid
    # petal pivots in the editor GLB as a direct comparison for this grouping.
    report['aperture_radius_m'] = {}
    envelope = {}
    for side,sign in [('L',-1),('R',1)]:
        names = group('Nozzle_'+side)
        assert len(names)==32
        core = base['J85_'+side]
        faces,offset = [],0
        for n in names:
            points,tris = geom[n]
            faces.extend(tuple(i+offset for i in t) for t in tris)
            offset+=len(points)
        radii = []
        edge = []
        for i in range(101):
            u = i/100
            pose = nozzles(u,1-u)
            leaves = {n:tree(n,pose) for n in names}
            for k,n in combinations(names,2):
                pair(k+' / '+n,leaves[k],leaves[n],i,'petals')
            vertices = [pose[n]@v for n in names for v in geom[n][0]]
            edge.append(min(v.x*sign for v in vertices))
            bank = BVHTree.FromPolygons(vertices,faces,all_triangles=True)
            pair('nozzle '+side+' / shroud',bank,base['Airframe'],i,'shrouds')
            for d in (.106,.111,.119,.135,.23,.35,.361):
                start = (sign*.222,7.3405-14.30-d,1.66)
                for j in range(256):
                    a = math.tau*j/256
                    ray = (math.cos(a),0,math.sin(a))
                    hit = bank.ray_cast(start,ray,.221)[3]
                    if hit is None:
                        assert core.ray_cast(start,ray,.221)[0] is not None,(side,i,j,d)
                    if d==.35 and j==0:
                        radii.append(hit)
        assert len(radii)==101 and all((b-a)*sign<0 for a,b in zip(radii,radii[1:]))
        report['aperture_radius_m'][side] = radii[::50]
        envelope[side] = min(edge)
    assert min(envelope.values())>0
    report['opposing_nozzle_gap_lower_bound_m'] = sum(envelope.values())
    tests['nozzle_rays'] = 2*101*7*256


def save_poses():
    # Store relative RFU transforms. UE independently reads its applied world
    # axes and origins after every state, including reset from a displaced pose.
    states = {
        'parked':{},
        'open':canopy(1)|aux(1),
        'hiked':hike(1),
        'deploy':surfaces(-17,-30,24,20,25,-35)|brakes(45)|aux(1)|nozzles(0,1),
        'mid':gear(.5)|surfaces(-8.5,0,12,10,-18.5,14)|brakes(30)|nozzles(.5,.5),
        'doors':gear(.925),
        'stowed':gear(1)|surfaces(5,30,0,0,14,-18.5)|nozzles(1,0),
        'loaded':gear(0)|surfaces(2.5,0,0,0,-35,25)|brakes(30),
        'unloaded':gear(0)|surfaces(2.5,0,0,0,-35,25)|brakes(30),
        'reset':{},
    }
    tracked = sorted(set().union(*states.values()))
    def encode(m):
        x,y,z = m.translation
        w,a,b,c = m.to_quaternion()
        assert all(abs(d-1)<1e-5 for d in m.to_scale())
        return [100*x,-100*y,100*z,-a,b,-c,w]
    def as_world(m):
        # Global Blender RFU to Unreal FRU. Two unit axes determine orientation.
        return [[100*y,100*x,100*z] for x,y,z in
                (m@Vector(v) for v in ((0,0,0),(1,0,0),(0,1,0)))]
    fixtures = [*mounts,*['Station_'+str(i) for i in range(1,8)],'PilotSocket_0','TailplanePivot']
    samples = {key:dict(local={n:encode(state.get(n,rest[n])) for n in tracked},
                         world={n:as_world(world(n,state)) for n in tracked+fixtures}) for key,state in states.items()}
    # Solve the pitched ground stance using the actual tessellated tyres.
    support = {}
    for t in (0,.5,1):
        p = hike(t)
        tyres = {n:[(world(n,p)@v)[1:] for v in geom[n][0]]
                 for n in ('LandingGear_Main_L','LandingGear_Main_R','NoseSlider')}
        def bottom(n,angle):
            s,c = math.sin(angle),math.cos(angle)
            return min(y*s+z*c for y,z in tyres[n])
        lo,hi = 0.,(.10 if t else 0.)
        for _ in range(32):
            angle = (lo+hi)/2
            z = bottom('LandingGear_Main_L',angle)
            if bottom('NoseSlider',angle)>z:
                hi = angle
            else:
                lo = angle
        gap = max(abs(bottom(n,angle)-z) for n in ['LandingGear_Main_R','NoseSlider'])
        assert gap<1e-6
        support[str(t)] = dict(stroke_m=t*.3302,pitch=math.degrees(angle),rise_m=-z,gap_m=gap)
    report['ground'] = support
    (OUT/'poses.json').write_text(json.dumps(dict(sha256=report['sha256'],samples=samples,ground=support)))


def measure():
    fit()
    chassis()
    control_surfaces()
    engines()
    assert report['stay_engagement_m']>.01 and report['min_engagement_m']>.01 and report['pin_error_m']<1e-6
    print('Sweeps',tests,'contacts',fail)
    assert not fail,fail
    save_poses()
    (OUT/'motion.json').write_text(json.dumps(report,indent=2))


measure()
