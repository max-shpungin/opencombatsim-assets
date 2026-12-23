# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pair-wise BVH checks after reimport. Separate simple joints from free sweeps."""
from pathlib import Path
import sys
import json
from itertools import combinations
from mathutils import Vector
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'underside')]
from fit import Assembly,Contacts,OUT
from surfaces import equipment,controls


def access(a,quick):
    c=Contacts(a)
    for mode,start,stop,keys,fixed in [
        ('Ground air',4.65,5.65,['Starter_leaf'],
         ['Airframe','Fittings_StarterDoor','Fittings','Fittings_Hook','Hook_arm','Hook_latch']),
        ('Purge',19.85,20.65,[n for n in a.geom if n.startswith(('Purge_','GunGasDeflector'))],
         ['Airframe','Fittings','NoseWell','NoseBearing','Blade_Aerial','Blade_Aerial_001',
          *[n for n in a.geom if n.startswith(('PurgeBox','StationView','PressureBay'))]])]:
        steps=12 if quick else 200
        from suspension import gear_pose
        from events import gear
        g=gear_pose(a,gear(start),False)
        if mode=='Purge':
            fixed+=['NoseDoor_Aft','NoseDoor_Forward','LandingGear_Nose','Stroke_Nose',
                    'NoseSlider','Wheel_Nose','Carcass_Nose']
        stable={n:a.tree(n,g) for n in fixed}
        for i in range(steps+1):
            t=start+(stop-start)*i/steps
            p=equipment(a,t)
            trees=dict(stable)
            for n in keys:
                for k in fixed:c.pair(n,k,t,p,trees)
            for n,k in combinations(keys,2):c.pair(n,k,t,p,trees)
            if i==steps and mode=='Ground air':
                for k in keys+fixed:c.pair('ServiceGauge_Air',k,t,p,trees)
    return c


def shielding(name):
    """A sealed beam may have an active interior and only a metal rear."""
    import bpy, math
    from mathutils.bvhtree import BVHTree
    mesh=bpy.context.scene.objects[name].data
    vertices=[v.co.copy() for v in mesh.vertices]
    bowl=[]
    centres=[]
    for tri in mesh.loop_triangles:
        slot=mesh.materials[tri.material_index].name
        if slot=='Lens_Beam':
            centres.append(tri.center.copy())
        elif slot!='LampClear':
            bowl.append(tri.vertices[:])
    assert bowl and centres
    shells=BVHTree.FromPolygons(vertices,bowl,all_triangles=True)
    # Local rear is +Z before the common hinge rotation. Walk the visible
    # hemisphere and test the centre of every active triangle. Ignore the
    # clear lens and other lit triangles as potential occluders.
    eyes=[Vector((0,0,1))]
    for deg in (15,30,45,60,75,85,90):
        u=math.sin(math.radians(deg))
        for i in range(16):
            az=i*math.tau/16
            eyes.append(Vector((u*math.cos(az),u*math.sin(az),math.cos(math.radians(deg)))))
    blocked=0
    for eye in eyes:
        for point in centres:
            q,n,idx,d=shells.ray_cast(point+.25*eye,-eye,.249999)
            if idx is not None and n.dot(eye)>0:blocked+=1
    return dict(angles=len(eyes),triangles=len(centres),rays=len(eyes)*len(centres),blocked=blocked)


def lights(a,quick):
    c=Contacts(a)
    c.shields={}
    for s in 'LR':
        fixed=['Light_Bay_'+s,'Light_White_'+s,'Airframe','Duct_'+s,'Diverter_'+s,
               'WingBox_'+s,'Fittings','BrakeWell_'+s,'Station_Inbd_'+s,'Gauge_4']
        solid={n:a.tree(n) for n in fixed}
        n='Light_Landing_'+s
        c.shields[s]=shielding(n)
        steps=12 if quick else 240
        for i in range(steps+1):
            deg=i/steps*85
            p={n:a.rotate(n,deg)}
            trees=dict(solid)
            for k in fixed:c.pair(n,k,deg,p,trees)
        c.pair('Light_Form_'+s,'Canopy',0,{},dict(solid))
        for j in range(1,60):
            p=a.canopy(j/59)[0]
            c.pair('Light_Form_'+s,'Canopy',j,p,{})
    return c


def chute(a,quick):
    from surfaces import rollout
    from events import chute as state
    c=Contacts(a)
    stable={n:a.tree(n) for n in ('Airframe','Fittings','Bearings','VerticalFin',
                       'Rudder','J85_L','J85_R','Chute_Bay')}
    movers=list(rollout(a,0))
    rate=15 if quick else 110
    for i in range(7*rate+1):
        t=46.7+i/rate
        p=rollout(a,t)
        trees=dict(stable)
        for n in movers:
            for k in stable:c.pair(n,k,t,p,trees)
        for n,k in combinations(movers,2):
            if {n,k}!={'Chute_Pilot','Chute_Link'}:c.pair(n,k,t,p,trees)
    for j in range(rate+1):
        p=rollout(a,48.8)
        p['Rudder']=a.rotate('Rudder',-30+60*j/rate)
        trees={}
        for k in movers+['Chute_Bay']:
            c.pair('Rudder',k,j,p,trees)
    return c


def flight(a,quick):
    c=Contacts(a)
    pairs=[('Rudder',['Bearings','VerticalFin','Fittings','Airframe','Chute_Bay','Chute_Lid']),
           ('AoA_Port',['Fittings','Airframe'])]
    for s in 'LR':
        pairs.extend([('Stabilator_'+s,['Airframe','Bearings','Fittings','J85_'+s,'Aux_'+s+'_6']),
          ('LeadingEdgeFlap_'+s,['WingBox_'+s,'WingBearing_'+s,'Fittings','WingTransfers_'+s,'Station_Tip_'+s]),
          ('TrailingEdgeFlap_'+s,['WingBox_'+s,'WingBearing_'+s,'Aileron_'+s,'Airframe','WingTransfers_'+s]),
          ('Aileron_'+s,['WingBox_'+s,'WingBearing_'+s,'WingTransfers_'+s,'Station_Tip_'+s]),
          ('SpeedBrake_'+s,['Airframe','BrakeWell_'+s,'BrakeJack_'+s,'BrakeRod_'+s,'BrakeBearing_'+s,
                               'MainWell_'+s,'Duct_'+s]),
          ('BrakeRod_'+s,['BrakeWell_'+s,'BrakeBearing_'+s,'BrakeJack_'+s,'Airframe','JackBearing_'+s]),
          ('BrakeJack_'+s,['BrakeWell_'+s,'Airframe','JackBearing_'+s])])
    fixed={k for n,keys in pairs for k in keys}-{n for n,keys in pairs}
    stable={n:a.tree(n) for n in fixed}
    rate=6 if quick else 100
    prior={}
    for j in range(13*rate+1):
        t=21.5+j/rate
        p=controls(a,t)
        p.update(equipment(a,t))
        trees=dict(stable)
        for n,keys in pairs:
            sig=tuple(tuple(p[k].to_quaternion())+tuple(p[k].translation) for k in [n]+keys if k in p)
            if sig==prior.get(n):continue
            prior[n]=sig
            for k in keys:c.pair(n,k,t,p,trees)
    return c


def intake(a,quick):
    c=Contacts(a)
    for tag in 'LR':
        n='Compressor_'+tag
        steps=36 if quick else 360
        for sample in range(steps+1):
            t=4.95+(.55 if tag=='R' else 0)+7.4*sample/steps
            p=equipment(a,t)
            trees={}
            for k in ['Fittings','Airframe','Duct_'+tag,'Diverter_'+tag,'WingBox_'+tag,
                      'Light_Bay_'+tag,'Light_Landing_'+tag,'MainWell_'+tag,
                      *(f'Aux_{tag}_{j}' for j in range(8))]:
                if k not in p:trees[k]=a.tree(k)
                c.pair(n,k,t,p,trees)
    return c


def exhaust(a,quick):
    c=Contacts(a)
    stable={k:a.tree(k) for k in ('Airframe','J85_L','J85_R','Fittings','Chute_Bay')}
    def parts(tag,i):
        return ([f'J85_Feather_{tag}_{i:02}']+([] if i%2 else [
                 f'PetalJack_{tag}_{i:02}',f'PetalRod_{tag}_{i:02}']))
    rate=4 if quick else 64
    c.stroke=[1.,0.]
    for frame in range(rate+1):
        trees=dict(stable)
        p={}
        for index,tag in enumerate('LR'):
            t=6+.8*index+1.65*frame/rate
            p.update({k:m for k,m in equipment(a,t).items()
                    if k.startswith(('J85_Feather_'+tag,'PetalJack_'+tag,'PetalRod_'+tag))})
        for tag in 'LR':
            for i in range(32):
                own=parts(tag,i)
                for n,k in combinations(own,2):c.pair(n,k,frame,p,trees)
                if len(own)>1:
                    length=(p[own[1]].translation-p[own[2]].translation).length
                    c.stroke=[min(c.stroke[0],length),max(c.stroke[1],length)]
                for n in own:
                    for k in stable:c.pair(n,k,frame,p,trees)
                    for j in ((i+1)%32,(i+2)%32):
                        for k in parts(tag,j):c.pair(n,k,frame,p,trees)
                    if tag=='L' and i in (30,31,0,1,2):
                        for j in range(14,19):
                            for k in parts('R',j):c.pair(n,k,frame,p,trees)
    return c


def report(a,name,quick):
    c=globals()[name](a,quick)
    result=dict(sha256=a.sha,quick=quick,pairs=c.count,contacts=c.hits)
    print(name,c.count,len(c.hits))
    if hasattr(c,'shields'):
        result['rear_shielding']=c.shields
        print('Rear shielding',c.shields)
    if hasattr(c,'stroke'):
        result['length_m']=c.stroke
        print('length range',c.stroke)
    for n,r in sorted(c.hits.items())[:12]:print(n,r)
    (OUT/(name+'.json')).write_text(json.dumps(result,indent=2))


if __name__=='__main__':
    if '--detail' in sys.argv:OUT=OUT/'ink'
    a=Assembly(OUT/'F5E.glb')
    for arg in sys.argv[sys.argv.index('--')+1:]:
        if not arg.startswith('--'):report(a,arg,'--quick' in sys.argv)
