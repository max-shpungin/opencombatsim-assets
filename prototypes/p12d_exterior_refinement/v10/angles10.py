# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Inspection angles in right, forward, up. Distances are metres."""
import math
from paths10 import *
from cameras import shots
from cinema import camera_path,SURFACE

def point(aim,direction,r,lens,time=0.,rig='day',light=1.72,air=False):
    x,y,z=direction
    return dict(eye_rfu_mm=[1000*(p+r*v/math.hypot(x,y,z)) for p,v in zip(aim,direction)],
        aim_rfu_m=aim,range_m=r,hfov=lens,t=time,rig=rig,light=light,air=air,
        pitch=math.degrees(math.atan2(-z,math.hypot(x,y))),yaw=math.degrees(math.atan2(-x,-y)))

def intake(label,dist,rig,degrees,t):
    side=-1 if label=='L' else 1
    u=math.radians(degrees)
    return point((side*.65,1.04,1.494),(side*math.sin(u),math.cos(u),-.018),dist,
          {1.5:44,3:26,5:18}[dist],t,rig,1.72,True)

def views(group):
    out={}
    if group in ('one','ducts'):
        for hand in ('L' if group=='one' else 'LR'):
            for dist in (1.5,3,5):
                for light in ('hangar','sky'):
                    for i,a in enumerate([0,2,4,6,8,11,14,21,29]):
                        key=f'inlet_{hand}_{dist}_{light}_{i}'
                        out[key]=intake(hand,dist,light,a,7.8+.125*i)
            out['study13_'+hand]=point(((-1 if hand=='L' else 1)*.672,1.08,1.51),
                 ((-1 if hand=='L' else 1)*.8,1.,.105),5,32,7.6,'sky',1.72)
        out.update(shots('shade'))
    return out

def prior(names):
    base=load(HISTORY/'All-views.json')
    return {k:{n:v for n,v in base[k].items() if n in ('eye_rfu_mm','aim_rfu_m','pitch','yaw','hfov',
        't','range_m','apron','light','rig','air','ramp_fill')} for k in names.split()}

ducts=views
def views(group):
    if group in ('ducts','one'):
        out=ducts(group)
        for deg in (40,48,56,64):
            u=math.radians(deg)
            out['port_photo_'+str(deg)]=point((-.662,1.089,1.495),(-math.sin(u),math.cos(u),.085),
                                   8,24,0,'hangar',1.75)
        return out
    out={}
    if group in ('root9','skin9'):
        out=prior('sky_tarmac_5 rake_tarmac_5 sky_top_8 root_plan_L root_plan_R wing_0 wing_2 wing_4 flaps_2')
        if group=='skin9':
            out.update(prior('shine_2 shine_5 shine_7 serial_L serial_R fin_L_noon sky_aft_8 auxiliary_00 auxiliary_08'))
            for shot in ['wing','flaps','empennage','trunk','floor','port']:
                for i in range(7):
                    out[shot+'_step_'+str(i)]=camera_path(shot,i/6)
        for i in range(7):
            theta=math.radians(26+19*i)
            v=out['rake_tarmac_5']
            out[f'glint_{i}']=dict(v,direction=[830*math.cos(theta),610,830*math.sin(theta)])
            out[f'cover_{i}']=point((-1.345,-1.273,1.398),(-.28,-.59,.89),5,39,0,'rake',1.74)
            out[f'cover_{i}']['direction']=[850*math.cos(theta),570,850*math.sin(theta)]
    if group=='arch9':
        out=prior('e3_open near_open crown_open coaming_R_open e3_shut near_shut sky_eye_0_up ramp_eye_47_up aft_R_open shelf_L_open shelf_R_open front_pad_L front_pad_R')
        for s,hand in ((-1,'L'),(1,'R')):
            for phase,t in enumerate((0,1.2,2.6,4.92,5.)):
                out[f'inside_{hand}_{phase}']=point((s*.19,2.31,2.238),(-s*.23,-1,-.308),.626,59,t,'hangar',1.79)
                out[f'upper_{hand}_{phase}']=point((s*.213,2.31,2.225),(-s*.55,-1,.416),1.5,31,t,'sky',1.8)
    return out

TIMES=(40.35,40.45,40.487,40.49,40.52,40.565,40.61,40.67,40.74,40.82,40.9,41.,41.08,41.15,41.25)
def beam(camera,t,project=True):
    v=prior('taxi_beam')['taxi_beam']
    if camera=='R':
        v['eye_rfu_mm'][0]*=-1
        v['yaw']*=-1
    if camera=='floor':v=point((0,4.18,.12),(-1.24,.55,1.),10.5,68,t,'sky',.177)
    return dict(v,t=t,project=project)

def vane(t):
    return point((-.4992,3.328,1.54),(-1,.047,.054),1.5,14,t,'sky',1.74)

original=views
def views(group):
    if group in ('lamp9','reference9'):
        out=prior('signal_nav_bright signal_nav_crest signal_nav_trough primary_L_noon primary_R_noon primary_R_dusk primary_L_dusk dusk_000 dusk_047 dusk_105 dusk_142 head_beam head_load head_taxi')
        for k in ['L','R','floor']:
            for j,t in enumerate(TIMES):
                for mode in ['on','off'] if group=='lamp9' else ['on']:
                    out[f'beam_{k}_{j:02}_{mode}']=beam(k,t,mode=='on')
        for i,t in enumerate((21.7,22,22.5,23.2,24.2,24.6,25.1,25.5,26,26.25)):
            out[f'probe_{i}']=vane(t)
        return out
    if group=='regression':
        return prior('ramp_stance ramp_side ramp_front ramp_glance ramp_L ramp_R ramp_flightline ramp_eye_0_down ramp_eye_21_down ramp_eye_70_up ramp_eye_90_up ramp_wheel_L ramp_wheel_R at_clean at_open at_gear at_aperture at_deflected at_bank at_transit at_brakes at_underside at_rear at_seal_right at_plan at_hiked at_pipes_skin at_ue5 at_tail at_cap at_vanes at_lands')
    return original(group)

def highlight(n,u):
    # Same key positions as the indexed 5 m register.
    v=dict(skin_key[n])
    theta=math.radians(26+114*u)
    v['direction']=[830*math.cos(theta),610,830*math.sin(theta)]
    return v

skin_key=prior('rake_tarmac_5')
def installation(hand,t):
    s=1 if hand=='R' else -1
    return point((.255*s,2.048,2.552),(-1.5*s,-1,-.18),1.5,68,t,'hangar',1.72)

more=views
def views(group):
    if group=='bow9':
        out={}
        for h,s in (('L',-1),('R',1)):
            for i,t in enumerate((0,1.2,2.6,4.05,5.)):
                out['lift_'+h+str(i)]=installation(h,t)
            out['mount_'+h]=point((s*.337,1.805,2.97),(-s*.57,.98,-.49),1.5,24,2.6,'hangar',1.74)
            out['mirror_'+h]=point((s*.337,1.805,2.97),(-s*.71,-1,-.85),1.5,25,2.6,'sky',1.78)
            out['quarter_'+h]=point((s*.152,2.264,2.166),(-s*.98,-.55,.35),1.5,36,2.6,'hangar',1.75)
            out['joint_'+h]=dict(prior('front_pad_'+h)['front_pad_'+h],rig='hangar')
            out['shell_'+h]=dict(prior('shelf_'+h+'_open')['shelf_'+h+'_open'],rig='hangar')
        out['bow_close']=point((0,2.31,2.21),(0,-1,-.145),.628,89,0,'hangar',1.74)
        return out
    return more(group)

register=views
def views(group):
    if group=='apron9':
        out={}
        for h in 'LR':
            for r in (1.5,3,5):
                for i,ang in enumerate((0,2,4,6,8,11,14,21,29)):
                    out[f'apron_{h}_{r}_{i}']=dict(intake(h,r,'sky',ang,7.8+.125*i),ramp_fill=.148)
        for i,t in enumerate((0.,1.2,2.6,4.05,5.)):
            out['frame_'+str(i)]=point((.14,1.98,2.504),(-1,-.49,.051),2.45,57,t,'hangar',1.72)
        return out
    return register(group)

locked=views
def views(group):
    if group=='photos9':
        out={}
        for deg in [50,57,64,71]:
            u=math.radians(deg)
            for key,rig in [('A','sky'),('H','hangar')]:
                out[f'photo13_{key}{deg}']=point((-.375,2.815,1.636),
                    (-math.sin(u),math.cos(u),-.109),18,19.6,0,rig,1.72)
        for hand,n in [('L',-1),('R',1)]:
            for t in [0,29,31]:
                out[f'side_{hand}_{t}']=point((.762*n,-.872,1.565),(n,.06,.054),5.,49,t,'hangar',1.72,t!=0)
            out['cap_'+hand]=point((.067*n,-5.49,2.841),(n,-.27,.16),2.5,27,0,'rake',1.72)
            out['shallow_'+hand]=point((.25*n,2.245,2.15),(-n,-.96,.178),1.5,23,2.6,'hangar',1.72)
        return out
    if group=='taxi9':
        from turn_editor import aim
        return {f'turn_{j}':aim('dolly',t) for j,t in enumerate((0.,3.,5.,7.,9.,11.,13.,15.,16.))}
    return locked(group)


previous=views
def views(group):
    if group=='pilot':
        z=prior('profile_starboard_open ramp_side ramp_front')
        z.update({k:v for k,v in previous('photos9').items() if k.startswith('photo13_A')})
        z['profile_port']=point((0,-.616,2.02),(-1,0,.001),75,12.36715,2.6,'sky')
        for h,s in [('L',-1),('R',1)]:
            z['study13_'+h]=previous('ducts')['study13_'+h]
            for a in (0,6,11,21,42):
                z[f'entry_{h}_{a}']=intake(h,3,'hangar',a,7.9)
        return z
    return previous(group)

lead=views
def views(group):
    if group=='build':
        z=prior('at_brakes at_underside at_cap at_tail at_vanes auxiliary_00 auxiliary_08')
        for i,t in enumerate([29.5,30.3,31.7,33.4,34.6]):
            for h,j in [('L',-1),('R',1)]:
                z['leaf_'+h+str(i)]=point((j*.452,-1.24,.90),(j*.51,.98,-1),1.5,59,t,'hangar',1.75,True)
                z['back_'+h+str(i)]=point((j*.452,-1.26,.962),(j*.58,-1,-.32),1.5,59,t,'hangar',1.75,True)
        for i,t in enumerate([47.,47.78,49.,52.5,53.2]):
            z['case_'+str(i)]=point((0,-6.68,2.079),(.83,-1,.295),1.5,59,t,'hangar',1.72)
        for h,j in [('L',-1),('R',1)]:
            for i,t in enumerate([4.9,6.,8.5,11.9]):
                z['aux_'+h+str(i)]=point((j*.76,-3.55,1.58),(j,-.24,.245),1.5,49,t,'hangar',1.76)
            z['lens_'+h]=point((j*.88,.753,1.433),(j,.52,.17),1.5,18,9.,'hangar',1.62)
        return z
    return lead(group)

version=views
def views(group):
    if group=='details':
        out={}
        def put(key,a,b,d,f,t=0.,rig='hangar'):
            out[key]=point(a,b,d,f,t,rig,1.75,True)
        for h,j in [('L',-1),('R',1)]:
            put('bottom_'+h,(1.25*j,-.81,1.33),(.16*j,.31,-1),3,43)
            put('top_'+h,(1.25*j,-.81,1.33),(.16*j,.31,1),3,43)
            put('stations_'+h,(2.88*j,-2.117,1.402),(.35*j,-.24,-1),5,47,29)
            put('rail_'+h,(3.882*j,-2.128,1.395),(.71*j,.75,.483),3,44)
            put('hot_'+h,(.54*j,-5.58,1.296),(j,.27,-.72),3,48)
            put('sidewall_'+h,(.381*j,1.976,1.84),(-j,-.42,.66),.83,50,2.6)
            put('dorsal_'+h,(.12*j,-.86,2.057),(.51*j,-.16,1),3.,56,0.,'rake')
            put('aft_'+h,(.64*j,-4.258,1.593),(j,-.23,.108),3,59)
            put('gun_'+h,(.29*j,4.739,1.55),(j,.73,.42),1.5,56,21.6)
            put('ven_'+h,(.4*j,-5.424,1.062),(j,.031,-.893),1.5,52)
            put('blade_'+h,(.86*j,1.046,1.355),(j,.29,.15),1.5,49,0,'rake')
        for i,t in enumerate((4.55,5.1,6.1,7.21,7.87)):
            put(f'starter_{i}',(-.345,-4.711,1.029),(-.32,-.43,-1),1.5,41,t)
        put('keel',(0,-3.956,1),(.054,-.18,-1),5,55,21.5)
        put('tailhead',(0,-6.56,1.955),(.05,-1,.17),3,46)
        put('sidecase',(0,-6.408,2.138),(1,-.075,.062),3,32)
        put('mainrun',(0,-1.795,.865),(-.31,.51,-1),5,62,17.41)
        put('nosegear',(0,2.987,.797),(.719,.85,-1),3,55,17.41)
        put('hooktravel',(0,-4.59,.82),(-.95,-.04,-.55),5,42,42.97)
        put('rearcontrols',(0,-5.225,1.988),(.35,-1,.53),8,52,25.8)
        put('padtop',(0,1.406,2.22),(.65,1,.426),1.5,34,2.6)
        put('knees',(0,-1.5,1.44),(-.05,.63,1),8,68,28.62,'day')
        put('gearclose',(.526,-1.982,1.038),(.11,.27,-1),1.5,63,21.5)
        return out
    return version(group)

final=views
def views(group):
    if group=='optics':
        out={}
        for h in 'LR':
            v=final('build')['lens_'+h]
            out['lamp_live_'+h]=v
            out['lamp_dark_'+h]=dict(v,t=0.)
            out['lens_off_'+h]=dict(v)
        return out
    return final(group)

detailset=views
def views(group):
    if group!='close':return detailset(group)
    out={}
    for hand,j in [('L',-1),('R',1)]:
        v=point((j*.87,.511,1.472),(j,.52,.17),1.5,19,9.,'hangar',1.62)
        out['lens_neutral_'+hand]=v
        out['lit_'+hand]=dict(v)
        out['tip_rest_'+hand]=dict(detailset('details')['rail_'+hand],t=0.)
        out['tip_work_'+hand]=dict(detailset('details')['rail_'+hand],t=28.95)
        out['rotor_'+hand]=dict(intake(hand,3,'hangar',6.,7.74),hfov=16.)
    return out
