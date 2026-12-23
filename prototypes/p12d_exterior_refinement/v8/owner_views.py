# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Registered UE image records for the owner, separate from independent review."""
import sys
from records import *
from plates import board,compare
from contact import PAIRS

EXTRA=[
 ('08-Profile','Profile registration',[('profile_starboard_open','Raised hood • starboard'),('profile_starboard_closed','Closed hood • starboard'),('profile_port_open','Port side')]),
 ('08-Marking','Aircraft number and static plate',[('numbers_R','Starboard'),('porthole_R','Static fitting'),('numbers_L','Port and vane')]),
 ('11A-Deflectors','Deflectors and openings',[('ear_L_2025','Port travel'),('ear_R_2075','Starboard raised'),('twins_2100','Upper pair')]),
 ('03A-Cycle','Well doors in transit',[('keel_02','Start of retraction'),('keel_03','Wheel passage'),('keel_06','Extension')]),
 ('04-Return','Inboard return and leading radius',[('roll_R_0','Upper return'),('joint_L_1','Port shoulder'),('duct_R_5','Oblique inlet')]),
 ('07A-Hike','Nose stance and wheel support',[('shield_R_normal','Down'),('shield_R_high','Hiked'),('patch_N_hiked','Tyre under load')]),
 ('07B-Pockets','Lamp surround from below and aft',[('shell_R_4_stow','Starboard stowed'),('shell_R_2_rise','Starboard rising'),('shell_L_2_taxi','Port taxi')]),
 ('07B-Lenses','Under-inlet lighting',[('axial_idle','Recess'),('axial_roll','Taxi'),('axial_beam','Landing')]),
 ('08-Travel','Wheel and door passage',[('ns_gap','Clearance'),('ms_cross','Wheel passage'),('ms_lock','Final closure')]),
 ('09-Pitch','Stabilator root and end returns',[('torque_pitch','Pitch'),('torque_down','Pitch reversal'),('torque_reverse','Bank reversal')]),
 ('10-Cases','Exhaust response',[('cans_split','Asymmetric'),('pipe_5m','Low aft'),('pipe_8m','Rear quarter')]),
 ('11-Fitting','Door, hinges and fitting',[('service_start','Initial stroke'),('service_open','Access'),('coupling','Coupling')]),
 ('13-Placards','Nose and inlet details',[('at_vanes','Nose'),('at_liner','Splitter'),('at_glance','Canopy')])]

SERIES=[
 ('Formation','Wing rails and upper fuselage','rail_L_nav rail_R_nav rail_L_bright rail_R_bright rail_L_trough rail_R_trough white_L_bright white_R_bright',2),
 ('Hinge','Starter access from each side',' '.join('air_'+v+'_'+state for state in ('shut','rise','open','relatch','seat') for v in ('flange','swivel')),2),
 ('Bolt','Uplock eye and working bolt','keeper_locked keeper_withdraw keeper_free keeper_return keeper_passing keeper_home',3),
 ('Landing-pocket','Landing lamp and hinge from aft',' '.join(f'shell_{s}_2_{step}' for step in ('stow','rise','taxi','beam') for s in ('L','R')),2),
 ('Finish','Side graphics from both quarters','type_L_1 type_R_1 type_L_2 type_R_2 type_L_3 type_R_3 trunk_L trunk_R',2),
 ('Rear-sweep','Low aft through profile',' '.join(f'{side}_orbit_{j}' for j in range(6) for side in ('port','aft')),2),
 ('Pitch-bank','Upper wings at neutral, bank and lift',' '.join(f'seam_wing_{side}_{j}' for j in range(3) for side in ('L','R')),2),
 ('Deployment','Four lower doors and two upper deflectors',' '.join(f'{part}_{j}' for j in (2025,2075,2100) for part in ('ear_L','ear_R','twins','purge')),2),
 ('Exhaust-light','Neutral and raking light',' '.join(f'{side}_{j}' for j in range(5) for side in ('cool','warm')),2),
 ('Profile-gear','Front and side stance at five metres','low_L_down low_L_up low_R_down low_R_up run_L_down run_L_up run_R_down run_R_up floor_down floor_up',2),
 ('Antenna-path','Ventral pair and nose door sweep','keel_nose_park keel_nose_clear keel_nose_pass keel_nose_fold keel_nose_open keel_nose_seat keel_nose_dehike keel_nose_second keel_nose_drop keel_nose_released',2),
 ('Antenna-fit','Blade profiles and bases','aerial_49 aerial_profile aerial_belly aerial_arch blade_0 blade_4',2),
 ('Normal','Powered cycles','keel_00 keel_02 keel_03 keel_04 keel_05 keel_06 keel_07 keel_08',2),
 ('Modes','Downlock and service states','ns_normal ms_normal ns_service ms_service ns_alternate ms_alternate ns_ground ms_ground',2),
 ('Loading','Tyre contact and rebound','patch_M_airborne patch_N_airborne patch_M_impact patch_N_impact patch_M_rebound patch_N_rebound patch_M_down patch_N_down',2),
 ('Steering','Steering and fork support','steer_L_normal steer_R_normal steer_L_turn steer_R_turn steer_L_yaw steer_R_yaw',2),
 ('Catch','Safety pin, catch and release','pin_face pin_reverse pin_removed lock_command lock_off lock_free lock_swing lock_away crank_swing lock_reset lock_capture lock_held',3),
 ('Contact','Hook shoe at the runway','shoe_contact shoe_toe shoe_run catch_tall shoe_dehike shoe_stop',2),
 ('Drag','Chute compartment','bullet_park bullet_release bullet_part bullet_open bullet_pilot bullet_line exit_open exit_line exit_reseat',3),
 ('Service','Ground air door and fitting','service_shut service_start service_open coupling hose_fit service_closed',2),
 ('Purge','Gun doors and deflectors','ears_low purge_low ears_actuate purge_actuate ears_high purge_high ears_seat purge_seat ears_sealed purge_sealed',2),
 ('Light-cycle','Light position and output','lights_off lights_taxi lights_out lights_stow lights_ext head_half lights_land lights_auto',2),
 ('Light-arrival','Landing light and gear sequence',' '.join(f'{v}_{n}' for n in ('fold','down','half','beam','load','taxi') for v in ('arrival','head')),2),
 ('Signal','Position and fuselage lights',' '.join(f'signal_{k}_{n}' for k in ('nav','tail','tip','pair') for n in ('bright','crest','trough')),3),
 ('Light-fit','Positions and beacon','primary_L_noon primary_R_dusk loader_L_dusk loader_R_dusk fin_R_dusk beacon_0 beacon_3 beacon_5',2),
 ('Auxiliary','Auxiliary inlet sequence',' '.join(f'auxiliary_{i:02}' for i in range(12)),3),
 ('Nozzles','Port and starboard actuator rows',' '.join(f'shaft_{s}_{k}' for k in ('open','split','pinch','offset','rest') for s in ('L','R')),2),
 ('Controls','Pivot and rib returns','torque_neutral torque_pitch torque_bank torque_down torque_reverse torque_both front_rib_lift rear_rib_lift wing_rib_lift',3),
 ('Intake','Inlet axis to oblique',' '.join(f'duct_{s}_{j}' for j in (0,1,3,5) for s in ('L','R')),2),
 ('Root','Inlet and leading edge',' '.join(f'joint_{s}_{j}' for j in range(4) for s in ('L','R')),2),
 ('Glass-sky','Raised and closed against sky',' '.join(f'sky_eye_{j}_{k}' for j in (0,21,47,70,90) for k in ('down','up')),2),
 ('Glass-ramp','Raised and closed on the ramp',' '.join(f'ramp_eye_{j}_{k}' for j in (0,21,47,70,90) for k in ('down','up')),2)
]


def sequence(job,entry):
    name,title,keys,cols=entry
    rows=[(job.png(k),k.replace('_',' '),caption(job.frames[k])) for k in keys.split()]
    board(OWNER/'Sequences'/(name+'.png'),title,'INSPECTION',rows,cols,width=912 if cols==2 else 758)


def comparison(a,b,key,label,tag='V7',other='V8',ratio=None):
    x=a.frames[key]
    y=b.frames[key]
    assert matches(x,y),(key,a.id,b.id)
    return (label,[(a.png(key),tag,time(x['t'])),(b.png(key),other,time(y['t']))],
            f"{y['range_m']:g} m    /    {y['hfov']:g}°    /    {key}",ratio)


def produce(job,old):
    rows,pairs=register(job,old)
    entries=[]
    def show(tag,title,keys,width=968):
        target='Comparisons/'+tag+'.png'
        views=[comparison(old[k],job,k,name,'V7    /    Prior','V8    /    Candidate',crop[0] if crop else None)
               for k,name,*crop in keys]
        compare(OWNER/target,title,views,'V7     /     V8',width=width)
        entries.append(f'- [{title}]({target})')
    for tag,title,keys in PAIRS+EXTRA:show(tag,title,keys)
    show('Owner-01-02','Front and rear seal perspectives',[
        ('detail_01','01   /   Front termination',350/322),
        ('detail_02','02   /   Rear termination',707/403)])
    show('Owner-03-04','Rear deck and instrument panel',[
        ('detail_03','03   /   Pressure wall',1104/733),
        ('panel_bow','04   /   Forward station',546/437)])
    show('Owner-04-Raised','Front station through the hood and raised',[
        ('panel_bow','04   /   Hood closed',546/437),
        ('panel_bow_up','04   /   Hood raised',546/437)],862)
    for side,name in [('L','Port'),('R','Starboard')]:
        show('station-'+side,name+' at five metres',[(f'cockpit_{side}_{j}',label) for j,label in
            enumerate(('Closed','Rising','Raised','Final approach','Reseated'))],840)
        for key,area in [('heel','heel'),('rail','front rail')]:
            show(key+'-'+side,name+' '+area,[(key+'_'+side+'_'+state,description) for state,description in
                 [('shut','Closed'),('rise','Rising'),('open','Raised'),('settle','Final approach'),('reset','Reseated')]],840)
    for item in SERIES:sequence(job,item)
    register_lines=['| Camera | Original v7 state | Prior recapture | Candidate |',
                    '| --- | --- | --- | --- |']
    for row in rows:
        n=row['v8_view']
        register_lines.append(f"| [{row['name']}]({row['v7']}) | {row['state']} | [v7]({pairs[n]['v7']}) | [v8]({row['v8']}) |")
    all_views=['| Frame | Distance | Before | After |','| --- | ---: | ---: | ---: |']
    for k,b in sorted(job.frames.items()):
        if k=='pass_0':continue
        v7=f"[{time(pairs[k]['v7_time_s'])}]({pairs[k]['v7']})" if k in pairs else 'Outside v7 clip'
        all_views.append(f"| {k} | {b['range_m']:g} m | {v7} | [{time(b['t'])}](After/{k}.png) |")
    write(OWNER/'FRAME-INDEX.md','# Frame register\n\nDistances run from camera to target. Times are local to each motion GLB.\n\n'+'\n'.join(all_views))
    write(OWNER/'CAMERAS.md','# Original 41 views\n\nThe first link in each row opens an unchanged v7 capture. The other two open matched recaptures. The original poses are named inspection states. State and diagnostic time are separate.\n\n'+'\n'.join(register_lines))
    parts=['# F-5E 49 · Paired evidence for Max','',
           f'Unreal Engine 5.9 editor. [Original 41 cameras](CAMERAS.md) · [All full-size frames](FRAME-INDEX.md) · [Camera records](Matched-cameras.json).',
           '',f'{len(pairs)} paired 1920 × 1080 images per version. Fixed camera, field of view, lighting rig, light level, receiver position, main shadow range and bias in each pair. The earlier captures use the animation from the frozen v7 GLB. Four gear-up comparisons use 20.50 s on v7 and 21.00 s on v8. All other matching labels use the same time. Mechanisms can occupy different states at that time.',
           '','The cockpit pairs use the supplied image proportions and centre crops of the full render height. The camera solutions are estimates from landmark projection. No study image has been inserted. Two very near views are diagnostics below the usual 1.5 m envelope. The aircraft is empty throughout.','',
           '## Paired prints','',*entries,'','## V8 sequences','']
    parts.extend('- ['+title+'](Sequences/'+name+'.png)' for name,title,_,_ in SERIES)
    write(OWNER/'VIEWS.md','\n'.join(parts))
    print('PAIRED',len(pairs),'FIXED',len(rows),'BOARDS',len(entries),'SEQUENCES',len(SERIES))


if __name__=='__main__':
    audit=load(OUT/'audit.json')
    current=Job(sys.argv[1],'v8',audit)
    produce(current,earlier(sys.argv[2:],audit,current))
