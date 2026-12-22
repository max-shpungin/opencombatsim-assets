# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""UE 5.9 Interchange, P-UE1 capture rig. Never save imported packages."""
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import uuid

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
OUT = HERE/'_renders'
HARNESS = HERE.parent/'ue5_harness'
sys.path[:0] = [str(HARNESS),str(HERE.parents[1]/'tools/proto')]
MODEL = OUT/'F5E.glb'
RAW = MODEL.read_bytes()
SHA = hashlib.sha256(RAW).hexdigest()
DOC = json.loads(RAW[20:20+struct.unpack_from('<I',RAW,12)[0]])


def launch():
    from ue5_env import resolve_ue5_root
    dest = OUT/('ue'+uuid.uuid4().hex[:9])/'detail'
    dest.mkdir(parents=True)
    print(dest,flush=True)
    command = [resolve_ue5_root()['editor_cmd'],str(HARNESS/'OCSParity.uproject'),
               '-ExecutePythonScript='+str(Path(__file__).resolve()),'-RenderOffscreen',
               '-unattended','-nop4','-nosplash','-nosound','-NoLiveCoding','-NoCrashDialog',
               '-stdout','-FullStdOutLogOutput','-NoTextureStreaming','-NoAnalytics']
    with (dest/'editor.log').open('wb') as log:
        subprocess.run(command,env=dict(os.environ,OCS_INSPECT=str(dest)),stdout=log,
                       stderr=subprocess.STDOUT,timeout=900,check=True)
    data = json.loads((dest/'run.json').read_bytes())
    assert data['sha256']==SHA==hashlib.sha256(MODEL.read_bytes()).hexdigest()
    assert b'Failed to compile Material' not in (dest/'editor.log').read_bytes()
    print(data['checks'],list(data['frames']))


def inspect(rig):
    ue = rig.ue
    rig.initialize(MODEL)
    parts = {a.get_actor_label():a.get_component_by_class(ue.SceneComponent)
             for a in rig.actors.get_all_level_actors()}
    nodes = {n['name']:n for n in DOC['nodes']}
    parents = {DOC['nodes'][i]['name']:n['name'] for n in nodes.values() for i in n.get('children',[])}
    checks = dict(nodes=len(nodes),missing=[],differences=[],motion=0,keys=0,max_error_cm=0.,landmarks={})
    rig.data.update(sha256=SHA,checks=checks)
    for name,n in nodes.items():
        c = parts.get(name)
        if not c:
            checks['missing'].append(name)
            continue
        if name in parents and c.get_attach_parent()!=parts.get(parents[name]):
            checks['differences'].append([name,'parent'])
        x,y,z = n.get('translation',[0,0,0])
        err = math.dist(rig.scene.position(c.relative_location),[100*x,100*z,100*y])
        checks['max_error_cm'] = max(err,checks['max_error_cm'])
        if err>.001 or rig.scene.position(c.relative_scale3d)!=[1,1,1]:
            checks['differences'].append([name,'scale or translation'])
        if name.startswith(('Station_', 'PilotSocket','DesignEye','EjectionSeat','Canopy','Stabilator','OpticalSight')):
            checks['landmarks'][name] = rig.scene.position(c.get_world_location())
        user = c.get_asset_user_data_of_class(ue.InterchangeUserData)
        tags = {str(k):str(v) for k,v in user.get_editor_property('metadata').items()} if user else {}
        for field,k in [('ocs_motion','motion'),('ocs_part','keys')]:
            value = n.get('extras',{}).get(field)
            if value:
                if tags.get(field)==value:
                    checks[k]+=1
                else:
                    checks['differences'].append([name,field])
    (rig.out/'check.json').write_text(json.dumps(checks,indent=2))
    assert not checks['missing'] and not checks['differences'], checks
    program = json.loads((OUT/'poses.json').read_bytes())
    assert program['sha256']==SHA
    rig.data['poses'] = {}
    rig.light(1.)
    state = None

    def set_pose(key):
        nonlocal state
        state = key
        case = program['samples'][key]
        for name,values in case['local'].items():
            c = parts[name]
            c.set_relative_location(ue.Vector(*values[:3]),False,True)
            c.set_relative_rotation(ue.Quat(*values[3:]).rotator(),False,True)
        for i in range(1,8):
            parts['Gauge_'+str(i)].set_visibility(key=='loaded')
        errors = {}
        for name,expected in case['world'].items():
            matrix = parts[name].get_world_transform()
            points = [rig.scene.position(ue.MathLibrary.transform_location(matrix,ue.Vector(*v)))
                      for v in ((0,0,0),(100,0,0),(0,-100,0))]
            errors[name] = max(math.dist(a,b) for a,b in zip(points,expected))
        rig.data['poses'][key] = dict(checked=len(errors),max_cm=max(errors.values()),
                         worst=max(errors,key=errors.get),gauges=key=='loaded')
        assert max(errors.values())<.002,(key,sorted(errors.items(),key=lambda kv:-kv[1])[:4])

    set_pose('parked')

    def shot(name,aim,direction,fov,distance=5.):
        eye = [p+distance*v/math.hypot(*direction) for p,v in zip(aim,direction)]
        x,y,z = direction
        pitch = math.degrees(math.atan2(-z,math.hypot(x,y)))
        yaw = math.degrees(math.atan2(-x,-y)) if x or y else 90.
        rig.view(name,None,[v*1000 for v in eye],pitch,fov,yaw=yaw)
        rig.data['frames'][name].update(aim_rfu_m=aim,range_m=distance,state=state)
        yield from rig.snap(name)

    yield from shot('ue5',(0,.85,1.55),(-1,1.28,.48),60.,14.)
    yield from shot('bay',(-.48,1.7,1.67),(-1,.68,.29),60.)
    yield from shot('collar',(0,1.93,2.09),(-1,.47,.58),30.)
    yield from shot('nosegear',(0,3.52,.76),(1,.4,-.11),36.)
    yield from shot('inlet',(-.67,1.11,1.49),(-.08,1,.035),14.)
    yield from shot('lip',(-.62,1.07,1.51),(-.68,1,.18),21.)
    yield from shot('exhaust',(0,-7.22,1.66),(.075,-1,.02),18.)
    yield from shot('tail',(0,-5.65,2.4),(-1,-.43,.4),73.)
    yield from shot('side',(0,0,1.96),(-1,0,0),24.,37.)
    yield from shot('front',(0,0,1.85),(0,1,0),10.,52.)
    set_pose('open')
    yield from shot('open',(0,1.8,2.31),(-1,.29,.43),39.)
    yield from shot('return_open',(0,1.45,2.27),(1,.34,.04),32.)
    yield from shot('aux',(-.7,-3.45,1.69),(-1,.27,.15),21.)
    set_pose('hiked')
    stance = program['ground']['1']
    root = parts['F5E_1986']
    root.set_world_rotation(ue.Rotator(roll=stance['pitch'],yaw=90.),False,True)
    root.set_world_location(ue.Vector(0,0,100*stance['rise_m']),False,True)
    rig.data['poses']['hiked']['stance'] = stance
    forward = ue.MathLibrary.transform_location(root.get_world_transform(),ue.Vector(0,-100,0))
    assert abs(forward.z-100*(stance['rise_m']+math.sin(math.radians(stance['pitch']))))<.001
    yield from shot('hiked',(0,3.52,.85),(1,.4,-.11),40.)
    root.set_world_rotation(ue.Rotator(yaw=90.),False,True)
    root.set_world_location(ue.Vector(),False,True)
    set_pose('parked')
    yield from shot('return_closed',(0,1.45,2.27),(1,.34,.04),32.)
    yield from shot('splitter',(-.53,1.12,1.37),(-.24,1,-.135),20.)
    rig.plane.set_actor_location(ue.Vector(0,0,-6000),False,True)
    rig.light(1.65)
    yield from shot('main',(-1.33,-1.94,.86),(-.25,.52,-.75),38.)
    yield from shot('wells',(0,-1.62,.98),(-.29,.52,-1),51.)
    set_pose('deploy')
    yield from shot('brakes',(0,-1.42,.9),(.11,.73,-1),29.)
    rig.light(1.)
    yield from shot('deflected',(2.25,-2.12,1.33),(.48,-.87,.65),52.)
    yield from shot('pitch',(0,-5.65,2.4),(-1,-.43,.4),73.)
    yield from shot('aperture',(0,-7.22,1.66),(.075,-1,.02),18.)
    rig.light(1.65)
    set_pose('mid')
    yield from shot('transit',(0,-1.62,.98),(-.29,.52,-1),60.)
    set_pose('doors')
    yield from shot('doors',(0,-1.62,.98),(-.29,.52,-1),60.)
    set_pose('stowed')
    yield from shot('racks',(0,-1.72,1),(0,.54,-1),87.)
    yield from shot('flush',(0,.23,1.06),(-.24,.13,-1),58.,11.)
    set_pose('loaded')
    yield from shot('loaded',(0,-1.42,1),(0,.34,-1),72.,7.2)
    set_pose('unloaded')
    yield from shot('unloaded',(0,-1.42,1),(0,.34,-1),72.,7.2)
    set_pose('reset')
    rig.light(1.)
    yield from shot('plan',(0,0,1.5),(0,0,1),12.,76.)
    yield from shot('keel',(0,-4.94,1.41),(.3,-.4,-1),60.)
    (rig.out/'run.json').write_text(json.dumps(rig.data,indent=2))


if __name__=='__main__':
    if 'OCS_INSPECT' in os.environ:
        import inspection_editor as rig
        rig.iterator = inspect(rig)
    else:
        launch()
