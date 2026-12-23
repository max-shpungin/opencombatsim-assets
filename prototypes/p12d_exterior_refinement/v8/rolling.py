# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Gear under load and in flight. Tests use the reimported aircraft."""
import json
import math
from pathlib import Path
import sys
import bpy
from mathutils import Vector,Matrix
from itertools import combinations
import numpy as np

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'underside')]
from reader import OUT
from events import DOORS,gear
from fit import Assembly,Contacts
from suspension import gear_pose,TAGS,CRUSH,DROOP,scissors,local


def mesh_ids(a,tag):
    leg='LandingGear_'+tag
    return [n for n in a.geom if n==leg or a.parent[n]==leg or
            a.parent[n]=='Stroke_'+tag or (tag=='Nose' and a.parent[n]=='NoseSlider')]


def cleared(a,quick=False,exported=False,turn=False):
    c=Contacts(a)
    fixed_keys=('WingBox','Duct_','NoseWell','Fittings','MainWell','FixedCuff','TrunnionCuff',
                'Airframe','Blade_Aerial','PressureBay','SideBraceMount','Gauge_','WingBearing',
                'Rail_','Pylon','Mount','Well','Purge','Socket','Light_','Lip_','Spar',
                'MainBearing','NoseBearing','InboardBearing','CuffBearing','GearRamp','SealStrip','SpeedBrake','BrakeWell','BrakeRod_',
                'BrakeBearing','BrakeJack','Station_','Diverter','Hook_','GunGas','JackBearing')
    stable={n:a.tree(n) for n in a.geom if n.startswith(fixed_keys)}
    adjacent={}
    pairs=set()
    moving=set()
    for tag in TAGS:
        suffix=tag[-1]
        if tag=='Nose':
            leaves=['NoseDoor_Forward','NoseDoor_Aft']
            arm=[]
        else:
            leaves=['MainDoor_Inboard_'+suffix,'MainDoor_Strut_'+suffix,'TrunnionDoor_'+suffix]
            arm=['UpperSideBrace_'+suffix,'LowerSideBrace_'+suffix]
        leg=mesh_ids(a,tag)
        actual=leg+arm+leaves
        moving.update(actual)
        for n in actual:
            adjacent[n]=set(stable)
        for u,v in combinations(leaves+arm,2):
            pairs.add((u,v))
        for n in leg:
            for k in leaves+arm: pairs.add((n,k))
            # Clearance where the fork passes the crown/shoulders. The
            # internal brake discs and stationary spindle are concentric.
            if not n.startswith(('Wheel_','Carcass_')):
                pairs.add((n,'Carcass_'+tag))
        pairs.add(('ScissorTop_'+tag,'ScissorFoot_'+tag))
        if tag=='Nose':
            for n in leg:
                for k in ('LandingGear_Nose','NoseSlider'):
                    if n.startswith(('Flex_','Scissor','Wheel_','Stroke_')):
                        pairs.add((n,k))
        for n in leg:
            if n.startswith('Flex_'):
                for k in leg:
                    if k.startswith('Flex_') and abs(int(n[-2:])-int(k[-2:]))>1 and n<k:
                        pairs.add((n,k))
                    if k.startswith(('Scissor','Stroke_','LandingGear_')):
                        pairs.add((n,k))
        pairs.add(('ScissorTop_'+tag,'Stroke_'+tag))
        pairs.add(('ScissorFoot_'+tag,'Stroke_'+tag))
        for k in ['ScissorTop_'+tag,'ScissorFoot_'+tag,'Stroke_'+tag]:
            for part in (['NoseRam','NoseStage'] if tag=='Nose' else ['LandingGear_'+tag]):
                pairs.add((k,part))
    dynamic={n for n in stable if n.startswith(('SpeedBrake','BrakeRod_','BrakeJack','Light_Landing',
             'Purge_','Hook_','GunGas'))}
    from replay import Replay
    repeat=Replay(a,moving|dynamic) if exported else None
    frames=[0.,11.5,12.5,14.9,15.,15.38,15.67,16.06,16.48,16.88,17.,17.5,18.,18.5,18.6,18.75,18.8,18.85,19.01,
            18.97,19.34,19.8,20.17,20.59,21.,40.3,40.59,40.84,41.69,57.67,59.4,71.7,73.56,64.]
    if not quick:
        frames=sorted(set(frames+[i/20 for start,stop in [(10.5,21),(34,43.5),(56.5,60.6),
               (61,67.5),(68,84),(85,110.5)] for i in range(int(start*20),int(stop*20)+1)]))
        # 5 ms through the fastest shoulder and axle-pin approach, with a
        # separate slow sweep over the same poses on the alternate branch.
        frames=sorted(set(frames+[i/200 for start,stop in [(18.5,19.2),(35.8,36.5),
             (81.5,82.2),(90.85,92.24)] for i in range(int(start*200),int(stop*200)+1)]))
    if exported and not quick:
        frames=sorted(set(frames+[i/60 for i in range(118*60+1)]))
    if turn:
        from taxi import TURN,DURATION
        # Eliminate the rigid ground path. Steering, wheels, actuated
        # lamps and loaded tyre shapes retain their true relative motion.
        assert not quick and not exported
        repeat=Replay(a,moving|dynamic,OUT/TURN)
        frames=[i/120 for i in range(120*DURATION+1)]
    print('FRAMES',len(frames),len(pairs),len(stable),len(adjacent))
    # Prune only separated bounding boxes. Cache identical poses, preserving
    # a record of which samples were actually used.
    obstacles={}
    def bounds(n,p):
        lo,hi=boxes[n]
        m=a.world(n,p)
        length=(hi-lo)*.5
        center=m@((lo+hi)*.5)
        radius=Vector(sum(abs(m[i][j])*length[j] for j in range(3)) for i in range(3))
        return center-radius,center+radius
    boxes={}
    for n in {*stable,*adjacent}:
        vs=a.geom[n][0]
        if n in a.morph: vs=vs+a.morph[n]
        boxes[n]=[Vector(fn(row) for row in zip(*vs)) for fn in (min,max)]
    obstacles={k:bounds(k,{}) for k in stable}
    sequence=sorted(obstacles)
    mask=[i for i,k in enumerate(sequence) if k in dynamic]
    low,high=(np.asarray([obstacles[k][j] for k in sequence]) for j in (0,1))
    def separate(a,b):
        l,h=a
        x,y=b
        return any(h[i]+.000001<x[i] or y[i]+.000001<l[i] for i in range(3))
    tight={k:9. for k in ('Blade_Aerial','Blade_Aerial_001')}
    unique={}; grip={}; bearings={}
    for frame in frames:
        if repeat:
            p=repeat.sample(frame)
            mark=tuple(tuple(tuple(row) for row in v) if isinstance(v,Matrix) else v for v in p.values())
        else:
            g=gear(frame)
            p=gear_pose(a,g,world=False)
            for tag in TAGS: p['Weight_Carcass_'+tag]=g.unloaded[tag]
            mark=tuple(round(z,6) for values in (g.doors,g.folds,g.unloaded,g.compression)
                       for z in values.values())+(round(g.hike,7),round(g.yaw,7))
        if mark in unique: continue
        unique[mark]=frame
        current={k:bounds(k,p) for k in adjacent}
        trees=dict(stable)
        if repeat:
            for i in mask:
                k=sequence[i]
                del trees[k]
                low[i],high[i]=bounds(k,p)
        for n,(l,h) in current.items():
            for i in np.where(((low<=np.array(h)+1e-6)&(high>=np.array(l)-1e-6)).all(1))[0]:
                c.pair(n,sequence[i],frame,p,trees)
        for n,k in sorted(pairs):
            if not separate(current[n],current[k]):
                c.pair(n,k,frame,p,trees)
        for key in tight:
            # Bound the rotated aft leaf separately at every frame. The
            # forward hinge is longitudinal. Include both mounting plates.
            for n in ('NoseDoor_Aft','NoseDoor_Forward'):
                gap=obstacles[key][0].y-current[n][1].y
                tight[key]=min(gap,tight[key])
    print('CHECKED',len(unique),c.count,'AERIAL',tight)
    for k,v in sorted(c.hits.items()): print(k,v)
    result=dict(sha256=a.sha,pairs=c.count,frames=frames,unique=list(unique.values()),contacts=c.hits,
                antenna_separation_m=tight)
    if repeat:result.update(animated=repeat.hash,dynamic=sorted(dynamic))
    (OUT/('turn_clearance.json' if turn else 'rolling.json' if repeat else 'running.json')).write_text(json.dumps(result,indent=2))
    return result


if __name__=='__main__':
    cleared(Assembly(),'--quick' in sys.argv,'--exported' in sys.argv,'--turn' in sys.argv)
