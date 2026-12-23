# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Measure after importing the animated derivative independently in Blender."""
import sys
import json
import math
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector, Matrix, Quaternion
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'underside')]
from reader import OUT,MOVE,PARK,digest,Clip,unpack
from events import FPS,DURATION,gear,power,DOORS,TAGS,ROLL
from suspension import scissors,local as stroke_frame,N,flexline


def rfu(t):
    x,z,y=t
    return Vector((x,-y,z))


def axis_degrees(matrix,axis):
    q=matrix.to_quaternion()
    if q.w<0:q.negate()
    return math.degrees(2*math.atan2(axis.dot(Vector((q.x,q.y,q.z))),q.w))


def audit():
    assem,raw=unpack(OUT/MOVE)
    park,original=unpack(OUT/PARK)
    for key in ('nodes','meshes','images','materials','scenes','asset'):
        assert assem[key]==park[key]
    assert raw[:len(original)]==original
    clip=Clip(OUT/MOVE)
    assert clip.end==DURATION
    assert len(clip.channels)==len(assem['animations'][0]['channels'])
    targets={n for n,k in clip.channels}
    for (n,field),(clock,values) in clip.channels.items():
        assert clock[0]==0 and clock[-1]==DURATION and np.isfinite(values).all()
        a=np.array(values)
        if field=='rotation':
            assert abs(np.linalg.norm(a,axis=1)-1).max()<2e-6,n
            assert np.min((a[:-1]*a[1:]).sum(axis=1))>.985,n
        elif field=='weights':
            assert n.startswith('Carcass_') and a.min()==0 and a.max()==1
        elif field=='scale':
            assert n=='Chute_Link' and a.min()>.9999
        else:assert field=='translation'
    return assem,clip,targets


def run(quick=False):
    doc,clip,targets=audit()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.fps=FPS
    bpy.ops.import_scene.gltf(filepath=str(OUT/MOVE),merge_vertices=False)
    objs=scene.objects
    assert len(objs)==len(doc['nodes'])
    assert all('Station_'+str(i) in objs for i in range(1,8)) and 'PilotSocket_0' in objs
    assert not any(o.name.startswith(('Gauge_','GroundSafety_','ServiceGauge_')) for o in objs)
    packed=len([i for i in bpy.data.images if i.packed_file])
    laws={o.name:json.loads(o['ocs_motion']) for o in objs if 'ocs_motion' in o}
    driven={n for n,v in laws.items() if v['group']!='Stations'}
    assert driven<=targets
    keys={name:objs[name] for name in targets}
    scene.frame_set(0)
    initial={n:o.matrix_local.copy() for n,o in keys.items()}
    angles={n:[0.,0.] for n in driven if 'travel' in laws[n] and 'jack' not in laws[n]}
    axes={n:rfu(laws[n]['axis']).normalized() for n in angles}
    road={n:0. for n in TAGS}
    end_road={}
    wheel_last={n:initial['Wheel_'+n] for n in TAGS}
    maximum={}; when={}
    peaks={n:0. for n in targets}
    def high(name,dist):
        if abs(dist)>maximum.get(name,-1.):
            maximum[name]=abs(dist)
            when[name]=t
    def span(n,q):
        a,b=angles[n]
        angles[n]=[min(a,q),max(b,q)]
    rods={}
    for s in 'LR':
        rod='BrakeRod_'+s
        spec=laws[rod]['jack']
        rods[rod]=Vector((0,-(Vector(spec['pin'])+Vector(spec['origin'])).length,0))
    rests={tag:scissors(tag) for tag in TAGS}
    runs={tag:flexline(tag) for tag in TAGS}
    toes={}
    for tag in TAGS:
        o=keys['Carcass_'+tag]
        toes[tag]=[np.unique(np.array([tuple(v.co) for v in row.data]),axis=0).T
                    for row in o.data.shape_keys.key_blocks]
    shoe=np.unique(np.array([tuple(v.co) for v in objs['Hook_arm'].data.vertices if v.co.y < -1.45]),axis=0).T
    zmin,zmax={},{}
    def support(n,h):
        zmin[n]=min(h,zmin.get(n,h))
        zmax[n]=max(h,zmax.get(n,h))
    times=list(range(FPS*DURATION+1))
    if quick:times=times[::10]
    touchdown={}
    for i in times:
        scene.frame_set(i)
        t=i/FPS
        g=gear(t)
        m={n:o.matrix_local.copy() for n,o in keys.items()}
        for n,k in m.items():
            if peaks[n]>.0001:continue
            peaks[n]=max(peaks[n],max(abs(c) for row in (k-initial[n]) for c in row))
        for n in angles:
            q=axis_degrees(m[n] if n in DOORS else initial[n].inverted()@m[n],axes[n])
            span(n,q)
            if n in DOORS:high('door_schedule_deg',q-g.doors[n]*DOORS[n][0])
            if n.startswith('Light_Landing'):high('lamp_schedule_deg',q-power(t)['angle_deg'])
        for s in 'LR':
            upper,lower,leg=[k+'_'+s for k in ('UpperSideBrace','LowerSideBrace','LandingGear_Main')]
            a,b,k=(rfu(laws[upper][n]) for n in ('upper','lower','knee'))
            high('main_knee_m',(m[upper]@(k-a)-m[lower]@(k-b)).length)
            high('main_lower_pin_m',(m[leg]@initial[leg].inverted()@b-m[lower].translation).length)
            rod,plate='BrakeRod_'+s,'SpeedBrake_'+s
            pin=m[plate]@rfu(laws[rod]['jack']['pin'])
            high('brake_pin_m',(m[rod]@rods[rod]-pin).length)
            stay=m['Stay_'+s]
            delta=m['Piston_'+s].translation-stay.translation
            high('hood_stay_m',(stay.to_3x3()@Vector((0,0,delta.length))-delta).length)
            if 5.9<=t<11.4 or t==0:
                for j in range(0,32,2):
                    petal=f'J85_Feather_{s}_{j:02}'
                    push=f'PetalRod_{s}_{j:02}'
                    high('j85_pin_m',(m[petal]@initial[petal].inverted()@initial[push].translation-
                                          m[push].translation).length)
        for n in TAGS:
            wheel=m['Wheel_'+n]
            road[n]-=math.radians(axis_degrees(wheel_last[n].inverted()@wheel,Vector((1,0,0))))*(.205 if n=='Nose' else .29)
            wheel_last[n]=wheel
            high('rolling_distance_m',road[n]-g.distance)
            if t==48:end_road[n]=road[n]
            a,b,k,l=rests[n]
            distance=m['Stroke_'+n].translation
            u,v=m['ScissorTop_'+n],m['ScissorFoot_'+n]
            high('oleo_knee_m',(u@Vector((0,0,l))-v@Vector((0,0,l))).length)
            high('oleo_lower_pin_m',(v.translation-b-distance).length)
            path=runs[n]
            for j in range(N):
                seg=m[f'Flex_{n}_{j:02}']
                end=m[f'Flex_{n}_{j+1:02}'].translation if j<N-1 else path[-1]+distance
                high('flex_line_m',(seg@Vector((0,0,(path[1]-path[0]).length))-end).length)
            k='Carcass_'+n
            f=keys[k].data.shape_keys.key_blocks[1].value
            high('tyre_command',g.unloaded[n]-f)
            if f>.5:peaks[k]=1.
            if not any(g.folds.values()) and (i%6==0 or 38.84<=t<=43.5 or 99.03<=t<=101):
                x,y,z,h=keys[k].matrix_world[2]
                v,w=toes[n]
                if f and f!=1:
                    # Align each morph vertex before reduction.
                    keys2=keys[k].data.shape_keys.key_blocks
                    cloud=np.array([tuple(l.co.lerp(r.co,f)) for l,r in zip(keys2[0].data,keys2[1].data)]).T
                else:cloud=w if f else v
                z0=float(np.min(np.array([x,y,z])@cloud)+h)
                high('support_m',z0-g.approach[n])
                if not f:support(n,z0)
                if 39.65<=t<=41.55 and z0<=.000002:touchdown.setdefault(n,t)
        x,y,z,h=keys['Hook_arm'].matrix_world[2]
        shoe_z=float(min(np.array([x,y,z])@shoe)+h)
        if 40.60<=t<=44.20 or 109.5<=t<=113.85:support('hook_contact',shoe_z)
        support('hook_all',shoe_z)
        if i%600==0:print('SAMPLE',i,flush=True)

    reset=max(abs(c) for n,k in m.items() for row in (k-initial[n]) for c in row)
    missed={n:[lo,hi,laws[n]['travel']] for n,(lo,hi) in angles.items()
            if n!='Hook_arm' and max(abs(v-w) for v,w in zip((lo,hi),sorted(laws[n]['travel'])))>.03}
    still=[k for k,v in peaks.items() if v<.0001]
    report=dict(sha256=digest(OUT/MOVE),source=digest(OUT/'F5E.glb'),parked=digest(OUT/PARK),
                quick=quick,frames=len(times),fps=FPS,animated=len(keys),nodes=len(objs),
                channels=len(clip.channels),motion_laws=len(driven),blender=bpy.app.version_string,
                maximum_time_s=when,packets=packed,angles_deg=angles,unreached=missed,static=still,max_delta=maximum,
                touchdown_s=touchdown,min_z_m=zmin,max_z_m=zmax,distance_m=end_road,reset=reset)
    path=OUT/('quick-motion.json' if quick else 'reimport.json')
    path.write_text(json.dumps(report,indent=2))
    print('PEAKS',maximum,reset,still[:5],missed)
    print('SUPPORT',zmin,zmax,end_road)
    if not quick:
        assert reset<1.e-5 and not missed and not still
        assert max(v for k,v in maximum.items() if k.endswith('_m'))<.0001
        assert maximum['tyre_command']<.0001
        assert maximum['door_schedule_deg']<.005 and maximum['lamp_schedule_deg']<.005
        assert zmin['hook_all']>=0. and zmax['hook_contact']<.00025
        assert all(abs(zmin[n])<.00002 and abs(zmax[n])<.00002 for n in TAGS)


if __name__=='__main__':
    run('--quick' in sys.argv)
