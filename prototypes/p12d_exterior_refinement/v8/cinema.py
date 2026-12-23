# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""UE 5.9 engine runs, clock-driven and frame-locked. All footage is in engine."""
from cameras import shots
import math
from time import perf_counter
import json

RATE=30
SIZE=(1920,1080)
# Target, start/end azimuth and elevation, radius, field of view, pose,
# lighting rig and editorial duration. Angles measured from the nose.
SURFACE={
 'title': ((0.,3.214,1.49),53,116,10,5,5.,52.,0.,'day',5.,'Identification'),
 'port': ((-.09,1.69,2.08),-48,-107,12,32,1.75,51.,2.6,'rake',4.,'Seat and coaming'),
 'blade': ((0.,4.818,.98),119,62,-9,-23,1.67,53.,0.,'hangar',3.5,'Ventral aerials'),
 'floor': ((.649,1.05,1.49),.2,25,-1,1.5,3.,27.,7.6,'hangar',3.,'Inlet return'),
 'wing': ((-1.83,-1.71,1.44),-153,-85,31,66,5.,53.,0.,'rake',5.,'Upper wing'),
 'flaps': ((1.91,-2.25,1.398),47,138,55,15,5.,46.,29.,'day',5.,'Flaps and paint'),
 'trunk': ((-.49,-3.40,1.61),-59,-110,15,32,3.,44.,9.,'day',3.,'Auxiliary inlet'),
 'empennage': ((0.,-5.76,2.53),-118,-54,14,4,5.,47.,0.,'rake',4.,'Fin and rudder'),
 'bells': ((0.,-6.981,1.59),-222,-138,-9,13,3.15,39.,8.5,'rake',5.,'J85 and aft skin')}
MASTER=[
  (0,'canopy_sweep','Canopy'),
  (2.7,'dorsal','Front compartment'),
  (4.6,'service_open','Ground air'),
  (7.8,'drums','J85 exhaust'),
  (10.4,'profile5_R','Hike'),
  (14.8,'keel5','Normal retraction'),
  (20.3,'nose_deck','Deflectors'),
  (22.2,'stern_flight','Stabilators and rudder'),
  (25.5,'downwind','Roll and flaps'),
  (29.7,'braking','Speed brakes'),
  (34,'beam5_L','Normal extension'),
  (39.4,'hook_chase','Hook release'),
  (41.4,'runway_R','Touchdown and roll'),
  (44.2,'catch_lift','Inspection reset'),
  (47.1,'crop_chute','Chute release'),
  (50.3,'exit_open','Inspection reset'),
  (53.8,'patch_M_rebound','Return to origin'),
  (56.5,'swivel_R','Steering'),
  (60.6,'service_ground','Main door service'),
  (67.7,'forward_run','Hike'),
  (70.5,'swivel_L','Steering with hike'),
  (74.8,'profile5_R','Dehike and retract'),
  (78.0,'keel_wide','Hiked start'),
  (84.7,'stern_form','Alternate release'),
  (88.1,'mains_L','Port main'),
  (91.4,'under_fork','Nose gear'),
  (94.5,'beam5_R','Alternate extension'),
  (99.2,'keel5','Released doors'),
  (102.7,'service_ground','Powered reset'),
  (105.3,'profile5_L','Hike'),
  (108.1,'catch_dehike','Hook command'),
  (111.5,'shoe_stop','Runway contact'),
  (113.6,'hook_chase','Inspection reset'),
  (116.6,'keeper_home','Uplock')]
CLOSE=[
  (0,'heel_R_open','Heel and sill'),(1.8,'crown_open','Front panel'),
  (3.1,'canopy_return','Hood return'),(4.6,'air_flange_open','Starter hinge'),
  (6.1,'bore','Compressor'),(8.6,'auxiliary_05','Intake leaves'),
  (11.6,'shield_L_high','Nose strut'),(15,'aerial_run','Forward door'),
  (16.5,'mains_R','Starboard main'),(19.6,'under_guns','Purge'),
  (22.4,'arm_rise','Fin'),(24.1,'torque_bank','Stabilator bearing'),
  (26.1,'split_reverse','Roll'),(28.2,'front_rib_lift','Leading flap'),
  (30.1,'brake_eye','Brake jack'),(34.1,'keel5','Door release'),
  (35.2,'under_fork','Nose well'),(37.4,'mains_L','Port lock'),
  (39.2,'lock_free','Hook release'),(40.4,'runway_L','Port oleo'),
  (41.4,'patch_N_impact','Nose oleo'),(43.3,'hook_chase','Shoe return'),
  (46.1,'keeper_home','Inspection reset'),(47.05,'bullet_part','Chute lid'),
  (48.1,'exit_line','Pilot release'),(50.9,'crop_chute','Inspection reset'),
  (53.7,'patch_N_down','Hub rotation'),(56.5,'steer_L_turn','Steering'),
  (60.5,'ms_service','Service'),(64.8,'cut_inboard','Main door seat'),
  (67.8,'steer_R_high','Hike'),(70.5,'shield_R_high','Steering'),
  (74.7,'beam5_L','Hiked retraction'),(79.5,'under_fork','Nose wheel passage'),
  (81.1,'ms_cross','Main clearance'),(84.7,'keel5','Alternate release'),
  (88.1,'stern_form','Unsupported descent'),(92.4,'under_fork','Nose doors'),
  (95.2,'mains_R','Main strut'),(98.6,'service_ground','Downlock'),
  (102.8,'keel5','Powered reset'),(105.4,'forward_run','Hike'),
  (108.1,'lock_command','Catch withdrawal'),(109.1,'hook_chase','Dehike'),
  (111.5,'shoe_stop','Shoe contact'),(113.6,'crank_swing','Pivot'),
  (115.9,'lock_held','Uplock')]


def sequence(group):
    if group.startswith('turn'):
        from turn_editor import cases
        return cases(group)
    # start, end, camera, slate, rate
    slow=group.startswith('slow')
    rate=.25 if slow else 1.
    source=CLOSE if slow else MASTER
    if group in ('timing','timing_detail'):
        spans=[(14.,14.8,'profile5_R','After hike'),(76.,76.4,'beam5_L','Lowering'),
               (83.,84.3,'keel5','Hiked retraction'),(108.1,109.,'keel_all','Hook and dehike')]
        return [(*row,s) for s in ((.25,) if group=='timing_detail' else (1.,.25)) for row in spans]
    if group=='surface':
        return [(row[7],row[7]+row[-2],key,row[-1],1.) for key,row in SURFACE.items()]
    if group=='walk':
        return [(0.,4.,'establish','527th TFTAS   /   1986',1.),
           (0.,6.,'arc_closed','Ramp  /  5 m',1.),
           (0.,5.,'arc_open','Canopy raised  /  5 m',1.),
           (6.45,10.45,'arc_dusk','Dusk  /  taxi',1.)]
    if group=='preview':
        return [(15,16.26,'keel5','Clock test',1.),(39.45,40.26,'lock_free','Clock test',.25)]
    if group=='trial':
        return [(17.7,18.7,'keel5','Normal retraction',1.),(40.25,40.55,'runway_L','Main contact',.25),
                (41.05,42.24,'patch_N_impact','Nose strut',.25)]
    # Four complete passes. Switch the framing at test boundaries. For
    # each passage, all perspectives see exactly the same time interval.
    if group.startswith('quad') or group in ('run_angles','slow_angles'):
        wide=('all_L','all_R','keel_all','stern_flight')
        gear=('beam5_L','beam5_R','keel5','stern_form')
        hooks=('all_L','all_R','keel_all','stern_ground')
        table=[(0,4.7,'Canopy',('canopy_L_open','canopy_R_open','keel_all','dorsal')),
            (4.7,10.4,'Ground air and engines',('all_L','all_R','keel_all','drums')),
            (10.4,14.8,'Hike',gear),(14.8,21.2,'Normal retraction',gear),
            (21.2,24.,'Deflectors and pitch',wide),(24.,29.7,'Roll and flaps',wide),
            (29.7,33.8,'Speed brakes',wide),(33.8,40.1,'Normal extension',gear),
            (40.1,43.4,'Contact and roll',hooks),(43.4,46.8,'Hook reset',hooks),
            (46.8,53.8,'Chute and reset',('all_L','all_R','keel_all','crop_chute')),
            (53.8,56.6,'Return to origin',hooks),(56.6,60.8,'Steering',gear),
            (60.8,67.7,'Main service',gear),(67.7,74.8,'Hike and steer',gear),
            (74.8,84.5,'Hiked retraction',gear),(84.5,103.,'Alternate extension',gear),
            (103.,105.3,'Inspection reset',gear),(105.3,108.1,'Hike',gear),
            (108.1,113.6,'Hook and dehike',hooks),(113.6,118.,'Hook reset',hooks)]
        select=range(4) if not group.startswith('quad') else [int(group[-1])]
        return [(a,b,ports[j],label,rate) for j in select for a,b,label,ports in table]
    if group=='details':
        return [
          (0,2.75,'dorsal','Front compartment',1.),(3.08,5.05,'heel_R_open','Heel and seal',.5),
          (4.68,7.78,'air_swivel_open','Starter hinge',1.),
          (4.74,8.8,'taxi_beam','Taxi selection',1.),
          (7.15,9.65,'rail_L_bright','Formation L',1.),
          (7.15,9.65,'rail_R_bright','Formation R',1.),
          (8.55,11.55,'signal_nav_crest','Position light',1.),
          (7.18,10.58,'bore','First stage',1.),(8.87,11.77,'auxiliary_05','Auxiliary intake',1.),
          (19.64,22.62,'under_guns','Purge doors',1.),
          (34,40.01,'keel5','Extension',1.),
          (38.26,41.56,'head_beam','Lamp drive',1.),
          (37.72,41.68,'taxi_beam','Landing to taxi',1.),
          (39.32,40.54,'lock_free','Uplock release',.25),
          (40.16,41.2,'runway_L','Main strut',.25),
          (41.05,42.24,'patch_N_impact','Nose strut',.25),
          (45.9,47.07,'keeper_home','Inspection reset',.25),
          (46.94,49.12,'exit_line','Chute bay',.5),
          (74.89,84.16,'beam5_R','Hiked retraction',1.),
          (85,102.83,'keel5','Alternate extension',1.),
          (107.95,111.2,'hook_side_ground','Hook and dehike',1.)]
    return [(row[0],source[i+1][0] if i+1<len(source) else 118.,*row[1:],rate)
            for i,row in enumerate(source)]


def frames():
    items={}
    for k in ('route','ports','chute','jet','rubber','taxi','arrest','swing','station','compare',
              'ends','travel','wells','sectors','lamps','return_test','lamp_detail','lamp_sequence'):
        items.update(shots(k))
    items['bore']=dict(items['bore'],rig='hangar')
    return items


def camera_path(camera,u):
    z=math.cos(math.pi*u)
    speed=.8*u+.1*(1.-z)
    if camera in SURFACE:
        centre,a,b,top,bottom,r,lens,t,rig,length,title=SURFACE[camera]
        az,el=map(math.radians,(a+(b-a)*speed,top+(bottom-top)*speed))
        unit=(math.sin(az)*math.cos(el),math.cos(az)*math.cos(el),math.sin(el))
        eye=[1000*(p+r*d) for p,d in zip(centre,unit)]
        return dict(eye_rfu_mm=eye,aim_rfu_m=centre,range_m=r,hfov=lens,
                    pitch=-math.degrees(el),yaw=math.degrees(math.atan2(-unit[0],-unit[1])),
                    light=1.72,t=t,air=False,rig=rig,apron=True)
    if camera=='arc_dusk':
        a=math.radians(20+127*speed)
        centre,distance,horizon,tilt=(0.,-.15,1.52),17.5,53.,.088+.15*speed
    elif camera=='establish':
        a=math.radians(48.+19.*speed)
        centre,distance,horizon,tilt=(0.,.0,1.43),17.1,52.,.206
    else:
        a=math.radians(-2.+99.*speed)
        centre,distance,horizon,tilt=(0.,1.966,2.266),5.,49.,(-.045+.099*speed)
    dx,dy=-math.sin(a),math.cos(a)
    eye=[1000*(p+distance*d/math.hypot(1.,tilt)) for d,p in zip((dx,dy,tilt),centre)]
    return dict(eye_rfu_mm=eye,aim_rfu_m=centre,range_m=distance,hfov=horizon,
              pitch=-math.degrees(math.atan(tilt)),yaw=math.degrees(math.atan2(-dx,-dy)),
              light=.192 if camera=='arc_dusk' else 1.83,
              t=6.45+4.*u if camera=='arc_dusk' else 2.6 if camera=='arc_open' else 0.,air=False,rig='sky')

def play(rig,group,parts,clip,set_camera,apply,illumination):
    ue=rig.ue
    directory=rig.out/group
    directory.mkdir(exist_ok=True)
    turn=group.startswith('turn')
    if turn:from turn_editor import aim
    fixed=group in ('film','details','trial','walk','turn','surface','timing_detail') or group.startswith('quad')
    size=(960,540) if group.startswith('quad') else SIZE if fixed else (1280,720)
    shots_by_name=frames()
    route=sequence(group)
    history=dict(mode='fixed' if fixed else 'elapsed',source=rig.data['sha256'],
          motion=rig.data['motion'],size=size,rate=RATE if fixed else None,cuts=[])
    for name in ('GroundSafety_Hook','ServiceGauge_Air'):
        if name in parts:parts[name].set_visibility(False)
    previous={}
    def pose(t):
        now=clip.pose(t)
        apply(ue,parts,{k:v for k,v in now.items() if v!=previous.get(k)})
        previous.update(now)
        illumination(t)
    def render():
        rig.lens.capture_scene()
        ue.RenderingLibrary.read_render_target_pixel(rig.world,rig.target,0,0)
    def export(i):
        rig.scene.export_png(rig.world,rig.target,directory/(f'f{i:05d}.png'))
    total=0
    begin=perf_counter()
    for shot,(a,b,camera,title,speed) in enumerate(route):
        key=f'{group}_{shot:02d}'
        arc=group in ('walk','surface')
        view=aim(camera,a) if turn else camera_path(camera,0.) if arc else dict(shots_by_name[camera],t=a)
        if camera in ('arc_open','arc_closed','canopy_sweep','canopy_return','dorsal'):
            assert view['rig']=='sky'
            view['ramp_fill']=.148
        pose(view['t'])
        set_camera(key,view,size)
        item=dict(start=a,end=b,speed=speed,view=camera,label=title,key=key,offset=total)
        history['cuts'].append(item)
        ue.log(f'V8 motion {group} {camera} {a} to {b} at {speed}')
        # Warm the new angle before opening the shutter. Clocked shots use
        # continuous elapsed time between in and out points of each cut.
        for _ in range(4 if fixed or not shot else 1):
            render()
            yield
        t0=perf_counter()
        if fixed:
            length=round((b-a)*RATE/speed)
            for i in range(length):
                t=a+i*speed/RATE
                if arc or turn:
                    v=aim(camera,t) if turn else camera_path(camera,i/(length-1))
                    pose(v['t'])
                    rig.camera.set_actor_location_and_rotation(rig.scene.cm(v['eye_rfu_mm']),
                          ue.Rotator(pitch=v['pitch'],yaw=v['yaw']),False,True)
                    item.setdefault('path',[]).append([v['eye_rfu_mm'],v['pitch'],v['yaw']])
                else:pose(t)
                yield
                render()
                export(total)
                total+=1
                if total%150==0:ue.log(f'V8 frame {group} {total}')
            item.update(count=length)
        else:
            log=[]
            samples=[]
            next_at=a
            while True:
                elapsed=perf_counter()-t0
                t=min(b,a+elapsed*speed)
                pose(t)
                if turn:
                    v=aim(camera,t)
                    rig.camera.set_actor_location_and_rotation(rig.scene.cm(v['eye_rfu_mm']),
                          ue.Rotator(pitch=v['pitch'],yaw=v['yaw']),False,True)
                render()
                log.append(round(t,7))
                if (group=='preview' and t>=next_at) or t==b:
                    if t==b:reached=elapsed
                    samples.append([total,round(t,7)])
                    export(total)
                    total+=1
                    next_at=t+(.42 if speed==1 else .19)
                yield
                if t>=b:break
            item.update(clock=log,witness=samples,until_out_s=reached)
        item['elapsed_s']=perf_counter()-t0
        (directory/'index.json').write_text(json.dumps(history,indent=2))
    if fixed:
        assert len(list(directory.glob('f*.png')))==total
    history.update(elapsed_s=perf_counter()-begin,saved=total)
    (directory/'index.json').write_text(json.dumps(history,indent=2))
    rig.data.setdefault('movies',{})[group]=dict(cuts=len(route),saved=total,elapsed=history['elapsed_s'])
