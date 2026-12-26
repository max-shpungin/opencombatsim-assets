# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Repeatable matched cameras. RFU, m from target, horizontal FOV in degrees."""
from angles10 import point,prior,views as stock,intake
import math
def detail(group):
    a={}
    if group=='orbit':
        return prior('ramp_stance ramp_front ramp_glance ramp_L ramp_R ramp_eye_21_down ramp_eye_90_up ramp_wheel_L ramp_wheel_R at_plan at_open at_aperture at_underside at_clean at_gear at_deflected at_bank at_seal_right at_pipes_skin at_tail at_vanes at_lands at_brakes sky_top_8 sky_tarmac_5 rake_tarmac_5 sky_aft_8 root_plan_L root_plan_R fin_L_noon serial_L serial_R near_open crown_open near_shut e3_open front_pad_L front_pad_R')
    def shot(key,aim,xyz,r,f,t=0,rig='hangar',air=True,direction=None):
        v=point(aim,xyz,r,f,t,rig,1.75,air)
        if direction is not None:v['direction']=direction
        a[key]=v
    for hand,j in [('L',-1),('R',1)]:
        for r,label in ((1.5,'15'),(5,'50')):
            def pair(key,aim,ray,f,g,t=0,rig='hangar',air=True,direction=None):
                x,y,z=aim;i,u,v=ray
                shot(key+'_'+hand+label,(j*x,y,z),(j*i,u,v),r,f if r==1.5 else g,t,rig,air,direction)
            if group=='joints':
                for light in ['sky','rake']:
                    pair('duct_'+light,(.578,.798,1.806),(.35,.86,.61),51,31,0,light)
                    pair('join_'+light,(.693,.25,1.848),(1,-.3,.68),54,30,0,light)
                    pair('step_'+light,(1.182,-1.244,1.393),(.16,-.39,1),59,42,0,light)
                pair('slot',(.484,.443,1.837),(-.05,1,.43),31,21)
                pair('return',(.482,.516,1.101),(.08,.24,-1),52,24)
                pair('under',(.55,.076,1.045),(.38,-.3,-1),55,32)
                pair('lamp',(.555,.10,1.047),(.36,.8,-1),26,18,38.55)
                pair('lens',(.874,.519,1.472),(1,.5,.15),15,15)
                pair('tip_light',(3.775,-2.472,1.35),(.08,.88,.68),31,24)
                pair('bow',(.367,2.214,2.171),(1,.03,.037),33,23)
                pair('heel',(.43,1.306,2.13),(1,.148,.078),28,20)
                pair('plates',(.392,4.593,1.309),(1,.36,-.52),52,33)
                pair('flap', (1.448,-.903,1.352),(.18,.49,.99),39,33)
                pair('rail',(3.884,-2.58,1.354),(.1,.15,1.),48,30)
                pair('aft',(.63,-5.594,1.648),(1,-.33,.14),63,33)
                pair('hot',(.437,-6.412,1.422),(.89,-.46,-1),49,29)
                pair('head',(.02,-5.655,3.394),(1,-.32,.21),54,30)
                pair('finlight',(.019,-5.789,3.085),(1,.32,.31),26,21)
                pair('shoe',(1.898,-2.062,.403),(.75,-1,.09),55,40,0,'sky',False)
                pair('nose',(.42,3.934,1.46),(1,.27,.04),64,40,0,'sky')
                pair('exhaust',(.034,-6.998,1.80),(.18,-1,.34),31,20)
                pair('airbrake',(.464,-1.233,.914),(.46,1,-.7),52,40,31.7)
                pair('gear',(1.46,-1.994,.892),(.6,.64,-1),74,42,0)
                pair('coupling',(-.345,-4.711,1.029),(-.32,-.43,-1),41,26,6.1)
                pair('vanes',(.758,-3.554,1.562),(1,-.38,.08),40,24,8.5)
                pair('aileron',(2.571,-2.865,1.337),(.2,-.92,.9),48,32,29.)
            if group=='travel':
                for k,t in enumerate((0.,.49,1.2,2.6,4.75,5.)):
                    pair('unseat'+str(k),(.416,2.23,2.13),(1,.125,.22),38,29,t,'sky')
                    pair('seat'+str(k),(.414,1.313,2.123),(1,-.25,.111),38,29,t)
                for k,t in enumerate((0,6.,8.5,11.9,14.)):
                    pair('vanes'+str(k),(.736,-3.55,1.556),(1,-.26,.16),39,24,t)
                for k,t in enumerate((0.,29.,26.)):
                    pair('tip'+str(k),(3.873,-2.534,1.353),(.24,.28,1),52,30,t,'sky' if k==1 else 'hangar',k!=1)
                    pair('elevator'+str(k),(.645,-5.682,1.471),(1,.731,.336),46,29,t)
                for k,t in enumerate((0,37.74,39.,41.36,44.)):
                    pair('landing'+str(k),(.551,.126,1.03),(.31,.71,-1),26,21,t)
            if group=='fans':
                for k,t in enumerate((0,6.25,7.55,9.8)):
                    a[f'fan_{hand}{label}_{k}']=intake(hand,r,'hangar',6,t)
        if group=='fans':
            for k,deg in enumerate([0,4,6,8,13,21]):
                a[f'bore_{hand}_{k}']=intake(hand,3,'hangar',deg,8.32)
            a[f'bore_{hand}_rest']=intake(hand,3,'hangar',6,0)
    if group=='fixtures':
        for test,key in enumerate(('clean','loads')):
            for stamp,t in [('parked',0.),('gear',18.),('cruise',29.),('approach',37.),('brake',32.)]:
                if stamp=='parked':
                    shot(key+'_'+stamp,(0.,0.,1.37),(-2.21,1.,.27),18.,51,t,'hangar',False,(-515,415,800))
                else:
                    ray={'gear':(-.45,.487,-.84),'cruise':(.05,.04,-1.),'approach':(.734,.95,-.18),'brake':(.14,-.47,-.93)}[stamp]
                    shot(key+'_'+stamp,(0.,-.42,1.33),ray,19.,51,t,'hangar',True,(490,515,-620))
            for j,h in [(-1,'L'),(1,'R')]:
                shot(key+'_rail_'+h,(j*3.84,-2.426,1.31),(j,.34,-.19),5.,43,28.,'hangar',True,(j*520,320,-470))
            for k in list(a):
                if k.startswith(key+'_'):a[k]['with_fixture']=bool(test)
    if group=='mouth':
        for side,j in [('L',-1),('R',1)]:
            for key,ray,dist,fov in [
              ('lip_side',(1.,0.,0.),11.,8.5),
              ('lip_front',(.031,1.,.012),5.,18.),
              ('lip_near',(.96,.381,.033),1.5,48),
              ('lip_quarter',(.811,1.,-.11),5.,24.),
              ('lip_low',(1.,.532,-.73),5.,33.),
              ('lip_return',(1.,-.18,.229),5.,27.),
              ('lip_high',(1.,.499,.777),1.5,56.),
              ('lip_top',(.001,.00001,1.),5.,28.),
              ('lip_bottom',(.001,.00001,-1.),5.,28.)]:
                x,y,z=ray
                shot(key+'_'+side,(j*.675,.869,1.445),(j*x,y,z),dist,fov,0.,'hangar',True,(j*387,121,453))
            shot('shoulder_'+side,(j*.633,.42,1.46),(j,.47,-.78),6.,46.,23.,'hangar',True)
            shot('compare_'+side,(j*.632,.91,1.38),(j,.09,.028),6.8,27,0.,'sky',True)
        shot('lips',(0.,.98,1.41),(0.,1.,.019),9.,22,0.,'hangar',True)
    if group=='w44':
        for side,j in [('L',-1),('R',1)]:
            shot('root_'+side,(j*1.049,.011,1.37),(0.,.0001,1.),8.,20,0.,'hangar',True)
            for r,label in [(1.5,'15'),(5.,'50')]:
                shot('wedge_'+side+label,(j*1.09,.385,1.37),(j*.57,.94,.43),r,55 if r<2 else 31,0.,'hangar',True,(j*693,521,211))
                shot('ridge_'+side+label,(j*1.08,.36,1.37),(j*.59,-.64,.34),r,55 if r<2 else 28,0.,'sky',True)
                shot('fillet_'+side+label,(j*1.043,.49,1.326),(j*.44,.34,-1),r,52 if r<2 else 28,0.,'hangar',True)
                shot('edge_'+side+label,(j*1.06,.28,1.33),(j*.18,1.,.021),r,43 if r<2 else 22,0.,'hangar',True)
        shot('both',(0.,.036,1.35),(0.,.00001,1.),10.,32.,0.,'sky',True)
        shot('wing_plan',(0.,-.31,1.38),(-.0001,0.,1.),32.,28.0,28.75,'hangar',True)
        shot('ports',(0.,-.063,1.552),(-1.,.003,0.),44.,20.2,29.,'hangar',True)
        shot('stars',(0.,-.063,1.552),(1.,.003,0.),44.,20.2,29.,'hangar',True)
        shot('clean_top',(0.,-.083,1.47),(-.0001,0.,1.),45.,20.0,23.,'hangar',True)
        shot('clean_under',(0.,-.083,1.47),(-.0001,0.,-1.),45.,20.0,23.,'hangar',True)
        shot('from_top',(0.,-.08,1.4),(-.0001,0.,1.),36.,25,0.,'hangar',True)
        shot('plan_photo',(0.,.116,1.476),(-.15,.015,1.),26.,35,23.,'sky',True)
    if group=='photos':
        from pathlib import Path
        import json
        poses=json.loads(Path(__file__).with_name('photo_angles.json').read_bytes())
        for i,c in enumerate(poses,1):
            j=c['hand']
            for mode in ['neutral','ramp']:
                shot('look_'+str(i)+'_'+mode,c['aim'],c['xyz'],c['r'],c['f'],c['t'],
                    'hangar' if mode=='neutral' else 'sky',False,(j*497,221,762))
    if group=='receivers':
        for hand,j in [('L',-1),('R',1)]:
            aim=(j*.348,5.32,1.256)
            for r,f,tag in [(1.5,28,'15'),(3.5,35,'35'),(5,44,'50')]:
                for angle,ray in [('face',(j,.02,.06)),('quarter',(j*.61,1,.18)),('low',(j*.42,1.,-.15))]:
                    shot('cheek_'+angle+'_'+hand+tag,aim,ray,r,f,0.,'sky',False,(j*414,539,378))
                shot('rear_fairing_'+hand+tag,(j*.555,-6.66,1.649),(j,-.63,.17),r,37,0.,'sky',True,(j*620,-370,369))
                shot('upper_slots_'+hand+tag,(j*.029,-5.997,3.575),(j,-.5,.09),r,39,0.,'hangar',True,(j*520,-415,389))
            shot('cheek_wide_'+hand,(j*.2,5.607,1.288),(j*.58,1.,-.19),4.15,39,0.,'hangar',False,(j*481,351,453))
            shot('cheek_plan_'+hand,(j*.285,5.27,1.295),(j*.47,.1,1.),1.5,39,0.,'hangar',True,(j*455,436,375))
            shot('intake_line_'+hand,(j*.63,.384,1.462),(j*.338,1.,-.119),51,2.43,0.,'sky',True,(j*290,312,805))
    if group=='portrait':
        # Unclipped whole-airframe views. RFU m. The focal settings leave
        # room for the pitot, tip rails and the raised canopy.
        with open(__file__.replace('views49.py','portfolio.json'),'r',encoding='utf-8-sig') as stream:
            import json
            return json.load(stream)
    if group=='suncheck':
        for key in ('j3052','j3052_intake','intake_line_R','intake_line_L','lip_front_R','lip_front_L','lip_side_L','lip_side_R'):
            v=next(item[key] for item in (detail(k) for k in ['mouth','outline','receivers']) if key in item)
            for suffix,ray in [('diffuse',(-635,83,684)),('rim',(813,-564,433)),('axial',(115,891,256))]:
                a['day_'+key+'_'+suffix]=dict(v,rig='day',direction=ray,apron=True,ramp_fill=.38)
        for h,j in [('L',-1),('R',1)]:
            for i in range(13):
                ang=-.78+i*.13
                shot('sweep_'+h+'_%02d'%i,(j*.951,.482,1.272),(j*.621,.72,ang),1.5,42,0.,'day',True,(j*659,404,360))
                a['sweep_'+h+'_%02d'%i].update(apron=True,ramp_fill=.29)
    if group=='reversal':
        for i in range(17):
            a0=(i-8)*.091
            shot('arch_walk_%02d'%i,(-.299,2.169,2.225),(-1,math.sin(a0),.107),1.5,35,0.,'sky',False,(-806,314,750))
        # Reverse views for closing the inspection from the other side
        # of each working joint, including both directions of travel.
        for hand,j in [('L',-1),('R',1)]:
            for idx,t in enumerate((0.,24.52,25.38,26.04,29.,31.7)):
                shot('edge_check_'+hand+str(idx),(j*2.49,-2.86,1.328),(j*.218,-1,.317),1.5,55,t,'hangar',True,(j*581,-768,648))
                shot('web_check_'+hand+str(idx),(j*2.46,-2.865,1.331),(j*.57,-.75,-.25),1.5,50,t,'sky',True,(j*598,-390,557))
            for idx,t in enumerate((0.,6.1,40.2,43.,48.)):
                shot('hook_check_'+hand+str(idx),(.09,-4.754,1.024),(j*.55,.32,-1),1.5,28,t,'hangar',True,(j*320,393,-540))
            shot('root_check_'+hand,(j*.957,.471,1.282),(j*.63,.63,-.27),1.5,48,0.,'sky',True,(j*428,367,635))
            shot('relay_'+hand,(j*.327,5.362,1.249),(j,.88,-.07),1.5,29,0.,'sky',True,(j*509,795,441))
            shot('join_check_'+hand,(j*.565,.21,1.074),(j*.17,.13,-1),1.5,44,0.,'hangar',True,(j*601,-305,-305))
            shot('hook_side_'+hand,(0.,-4.061,1.019),(j*.93,-.14,-.56),1.5,46,0.,'hangar',True,(j*565,-314,-514))
            shot('axle_check_'+hand,(j*1.652,-2.025,.291),(j*.95,.31,.06),1.5,38,0.,'hangar',False,(j*460,168,668))
            for idx,t in enumerate((0.,38.8,43.,49.)):
                shot('stem_'+hand+str(idx),(j*.447,-6.996,1.642),(j*.76,-.82,-.075),1.5,37,t,'sky',True,(j*678,-575,391))
    if group=='retest':
        checks={'joints':'aileron_R15 aileron_L15 upper_R15 step_rake_L15 under_L15 slot_L15 bow_L15 heel_R15 nose_R15 nose_L15 finlight_R15 exhaust_L15 coupling_L15 gear_R15 duct_rake_L15 lamp_L15 tail_on tail_above tail_below',
                'orbit':'near_open ramp_wheel_L near_shut at_tail at_clean',
                'fit':'axle_L cabin_R cabin_L',
                'mouth':'lip_near_R lip_quarter_L lip_side_L lip_side_R',
                'outline':'j3052 j3052_intake'}
        for key,names in checks.items():
            for name,v in detail(key).items():
                if name in names.split():a[name]=v
        for hand,j in [('L',-1),('R',1)]:
            for i in range(3):
                shot('bow_check_'+hand+str(i),(j*.302,2.184,2.226),(j,.335*(i-1),.1),1.5,40,0.,'sky',False,(j*806,314,750))
            shot('return_sky_'+hand,(j*.554,.156,1.083),(j*.44,-.29,-1.),1.5,45,0.,'sky',True,(-j*400,-543,351))
            shot('shoulder_sky_'+hand,(j*.498,.488,1.759),(j*-.09,1.,.392),1.5,39,0.,'sky',True,(j*413,279,628))
    if group=='distance':
        # Hold aim point, lens, attitude and illumination fixed for a 2 m dolly.
        # Clip in the local detail shots by design. Keep the pitot on frame.
        choices=[
         ('front',(0.,6.445,1.245),(0.,1.,.044),32.,(-375,545,820)),
         ('high',(0.,6.468,1.224),(0.,1.,.39),44.,(-522,310,850))]
        for side,j in [('port',-1),('starboard',1)]:
            choices+=[
              (side,(0.,6.54,1.23),(j,0.,0.),50.,(j*420,520,852)),
              (side+'_quarter',(0.,6.456,1.258),(j*.81,1.,.20),46.,(j*525,389,764)),
              (side+'_low',(0.,6.552,1.21),(j*.411,1.,-.163),34.,(-j*160,249,834)),
              (side+'_edge',(0.,6.679,1.208),(j,.51,.068),34.,(j*542,385,791))]
        for name,aim,ray,f,light in choices:
            for dist,label in ((1.5,'near'),(3.5,'back')):
                shot(name+'_'+label,aim,ray,dist,f,0.,'hangar',True,light)
    if group=='approach':
        # J-3052 on short final. Align on gun barrels, pitot root and
        # the two underside aerials. Hold the same camera for both lights.
        for yaw,pitch,tag in [(18.41,-8.96,'close'),(18.45,-9.69,'far'),(22.,-10.5,'more'),(15.,-7.4,'less')]:
            y,p=map(math.radians,(yaw,pitch))
            ray=(-math.sin(y)*math.cos(p),math.cos(y)*math.cos(p),math.sin(p))
            right=(-math.cos(y),-math.sin(y),0.)
            up=(math.sin(y)*math.sin(p),-math.cos(y)*math.sin(p),math.cos(p))
            aim=[q+a*(284-102)/438-b*(189-107)/438 for q,a,b in zip((0.,6.7505,1.2),right,up)]
            r=46.
            f=math.degrees(2*math.atan(336/438/r))
            for j,light in enumerate(((179,273,850),(-526,382,520),(-290,-580,350))):
                shot('low_'+tag+str(j),aim,ray,r,f,0.,'sky' if not j else 'hangar',True,light)
                a['low_'+tag+str(j)]['apron']=True
    if group=='outline':
        shot('j3052',(0.,2.42,1.443),(-.557,1.,-.17),48.,9.25,0.,'hangar',True,(-275,608,477))
        shot('j3052_intake',(-.651,.928,1.399),(-.557,1.,-.17),40.,2.67,0.,'hangar',True,(-275,608,477))
        shot('top',(0.,6.247,1.24),(-.00005,0.,1.),11.,10.6,0.,'hangar',True)
        shot('cap',(0.,6.596,1.223),(-.0001,0.,1.),5.,11.4,0.,'hangar',True)
        shot('bank',(0.,5.776,1.34),(-.823,.342,.68),7.,28,0.,'sky',True)
        shot('stack',(0.,5.976,1.50),(-.162,1.,.338),9.5,18,0.,'hangar',True)
        shot('stack_close',(0.,6.176,1.308),(-.142,1.,.435),5.,19,0.,'hangar',True)
        shot('line',(0.,6.322,1.264),(-.02,1.,.058),5.,16,0.,'hangar',True)
        shot('nose_ref',(0.,5.14,1.513),(.36,1.,.155),8.25,23,2.6,'hangar',False)
        shot('swiss',(0.,6.093,1.377),(1.,-.013,.327),8.,18,0.,'hangar',True)
        shot('star_nose',(0.,6.035,1.337),(1.,.028,-.046),5.,29,0.,'hangar',True,(320,145,815))
    if group=='shark':
        for side,j in [('L',-1),('R',1)]:
            light=(j*530,300,746)
            shot('chin_'+side,(0.,6.268,1.24),(j*.88,1.,.055),5.,24,0.,'hangar',False,light)
            shot('chine_'+side,(0.,6.255,1.266),(j*.75,1.,.275),1.5,68,0.,'hangar',True,light)
            shot('light_'+side,(0.,6.246,1.251),(j*.98,.26,.145),1.5,69,0.,'hangar',True,(-j*580,-390,650))
            shot('probe_'+side,(0.,6.93,1.203),(j*.5,1.,.30),1.5,17,0.,'hangar',True,light)
            shot('blade_'+side,(0.,6.25,1.247),(j*.56,1.,-.18),1.5,61,0.,'hangar',True,light)
            shot('apron_'+side,(0.,4.432,1.658),(j*.36,1.,.132),7.,34,2.6,'sky',False,light)
            shot('taxi_'+side,(0.,1.44,1.609),(j*.825,1.,-.038),22.,31.5,0.,'hangar',False,light)
            shot('lex_'+side,(j*1.088,-.27,1.442),(.11*j,.05,1.),5.,42,0.,'hangar',True,light)
        shot('shark_plan',(0.,6.153,1.25),(.003,.021,1.),5.,39,0.,'hangar',True)
        shot('shark_under',(0.,6.153,1.25),(.004,.028,-1.),5.,39,0.,'hangar',True,(-275,175,-886))
        shot('shark_front',(0.,6.27,1.285),(0.,1.,.142),1.5,36,0.,'hangar',True)
        shot('shark_crown',(0.,6.32,1.249),(.15,1.,.85),1.5,53,0.,'sky',True)
    if group=='radome':
        for side,j in [('L',-1),('R',1)]:
            light=(j*610,505,760)
            shot('radome_'+side,(0.,6.132,1.464),(j,0.,0.),5.,30,0.,'hangar',False,light)
            shot('datum_'+side,(0.,4.364,1.561),(j,0.,0.),22.,16.5,0.,'hangar',False,light)
            shot('pitch_'+side,(0.,5.627,1.475),(j,.015,.095),5.,41.5,0.,'hangar',False,light)
            shot('low_'+side,(0.,5.201,1.445),(j,.19,-.124),5.,51,0.,'hangar',False,light)
    if group=='nosecheck':
        shot('front_close',(0.,5.29,1.495),(0.,1.,.014),5.,26,0.,'hangar',False)
        shot('front_high',(0.,4.94,1.483),(0.,1.,.263),5.,29,0.,'hangar',False)
        for side,j in [('L',-1),('R',1)]:
            light=(j*484,374,831)
            shot('quarter_'+side,(0.,4.896,1.525),(j*.781,1.,.276),6.8,45,0.,'hangar',False,light)
            shot('profile_'+side,(0.,4.517,1.578),(j*1.,0.,0.),6.8,49,0.,'hangar',False,light)
            shot('oblique_'+side,(j*.2,5.47,1.468),(j*.643,1.,.185),4.6,36,0.,'hangar',False,light)
            shot('gun_closed_'+side,(j*.255,4.90,1.52),(j*.833,1.,.67),1.5,57,0.,'hangar',True,light)
        shot('plan_nose',(0.,4.517,1.58),(0.,.012,1.),6.8,77,0.,'hangar',False)
    if group=='switch':
        from turn_editor import aim
        for i,(clip,t) in enumerate([(2,0),(0,2.6),(1,6.28),(0,21.50),(2,.50),(1,14.9),(0,31.7),(0,0.),(1,12.),(2,1.),(0,118.)]):
            key=f'switch_{i:02}'
            v=aim('dolly',t) if clip==1 else point((0,.45,1.51),(-11.,12.45,1.91),16.723,52,t,'hangar',1.54,False)
            a[key]=dict(v,clip=clip,apron=True)
    if group=='backdrops':
        for side,j in [('L',-1),('R',1)]:
            for tone,value in [('white',2.05),('black',.002)]:
                for k,at,ray,angle,times in [
                    ('arch',(.0,2.22,2.24),(1,.001,.025),29,[0.,.53,2.6,4.98]),
                    ('top',(.02,2.22,2.273),(.86,.26,.72),39,[0.]),
                    ('pad',(.43,1.317,2.084),(1.,.1,.04),26,[0.,.55,2.6,4.98]),
                    ('elbow',(1.461,-.96,1.36),(.08,.23,1.),29,[0.,29.,26.]),
                    ('wing',(3.89,-2.53,1.375),(.15,.14,1.),38,[0.,29.,26.]),
                    ('end',(3.886,-2.594,1.333),(-.06,-.34,-1.),42,[0.,29.,26.])]:
                    for i,t in enumerate(times):
                        x,y,z=at;u,v,w=ray
                        a[f'bg_{k}_{side}_{tone}{i}']=dict(point((j*x,y,z),(j*u,v,w),1.5,angle,t,'hangar',1.73,True),luma=value)
    if group=='signals':
        for side,j in [('L',-1),('R',1)]:
            for suffix,t in [('off',0.),('nav',7.5),('on',8.5),('low',9.4)]:
                for title,at,ray,f in [('intake',(.879,.52,1.472),(1,.45,.135),21),
                       ('tip',(3.715,-2.348,1.34),(.25,.92,.77),21),
                       ('aft_tip',(3.995,-3.168,1.33),(.43,-1,.27),21),
                       ('spine',(.18,.668,2.434),(1,.42,.66),21),
                       ('low',(.174,.543,1.044),(.38,.25,-1.),23),
                       ('white',(.059,-5.713,3.613),(.54,-1,.24),25)]:
                    x,y,z=at;u,v,w=ray
                    shot(f'cell_{title}_{side}_{suffix}',(j*x,y,z),(j*u,v,w),1.5,f,t)
            for n,t in enumerate([0.,38.85,39.35,40.10,41.50,61.07,62.3]):
                shot(f'landing_state_{side}{n}',(j*.553,.04,1.025),(j*.35,1.,-.57),1.5,27,t)
        for i,t in enumerate((0.,7.52,8.75,9.422)):
            shot(f'cell_beacon_{i}',(0,-5.30,3.426),(-.34,1,.16),1.5,22,t)
        a.update(prior('head_beam head_load head_taxi'))
    if group=='fit':
        a.update(prior('e3_open near_open near_shut crown_open'))
        for key,r in [('L',-1),('R',1)]:
            shot('headbox_'+key,(r*.081,1.51,2.169),(r,.19,.79),1.5,25,2.6,'sky')
            shot('cabin_'+key,(r*.028,1.98,1.793),(r,-.12,1.24),1.5,57,2.6)
            shot('axle_'+key,(r*1.686,-1.991,.35),(-r,.11,.07),1.5,35)
            shot('well_'+key,(r*1.02,-1.942,1.374),(r*.14,.26,-1),1.5,56)
            shot('trunnion_'+key,(r*1.6,-2.17,1.2),(r*.15,-.63,-1),1.5,44)
            shot('toe_'+key,(r*3.886,-2.507,1.342),(r*.11,.08,1),1.5,40)
            shot('toe_under_'+key,(r*3.886,-2.507,1.342),(-r*.15,.04,-1),1.5,40,29)
            shot('heel_close_'+key,(r*.43,1.306,2.13),(r,.148,.078),1.5,23)
            shot('leading_'+key,(r*3.85,-2.22,1.345),(-r*.12,.95,.25),1.5,23,28)
        shot('nose_well',(0.,3.746,1.271),(.16,.4,-1.),1.5,53)
        shot('extended',(0.,-4.04,.73),(.12,.067,-1.),1.5,64,43)
        shot('trap',(0.,-4.45,1.076),(-.1,.13,-1.),1.5,54,0)
        shot('pivot',(0.,-3.338,1.076),(-.53,-.31,-1.),1.5,27,43)
        shot('aft_latch',(0.,-4.758,1.014),(-.58,.36,-.99),1.5,25,6.1)
    if group=='joints':
        shot('undersill',(0,2.620,1.016),(.19,.11,-1),1.5,49)
        shot('tail_above',(0,-6.999,1.869),(.17,-.38,1),1.5,34,49)
        shot('tail_below',(0,-6.99,1.447),(.04,-1,-.45),1.5,38,0)
        shot('tail_on',(0,-6.996,1.70),(0,-1,.04),1.5,45,0)
        shot('pilot',(0,1.688,2.07),(-.62,.48,.78),1.5,42,2.6,'sky')
    if group=='travel':
        for i,t in enumerate((4.55,5.1,6.1,7.21,7.87)):
            shot('starter50_'+str(i),(-.345,-4.711,1.029),(-.32,-.43,-1),5,26,t)
    return a






















