# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Registered E01–E05 editor angles. Fields are in the right/forward/up frame.
Plan captures run along 3840 px and are turned 90 degrees clockwise on the plates.
"""
from angles10 import point
import math

def select(group,views):
    batch={}
    def shot(name,x,d,z,axis,r,w,lamp=(-480,650,595),t=0.,**kw):
        batch[name]=dict(point((x,7.3405-d,z),axis,r,math.degrees(2*math.atan(.5*w/r)),t,'hangar',1.75,True),
                direction=lamp,apron=True,**kw)
    if group in ('E55trial','E55intake','E55airframe'):
        # Common cameras on all three reduced exports. Do not re-fit the
        # lens or rotate one side independently to hide a shape difference.
        detail=group!='E55airframe'
        trial=group=='E55trial'
        keep=lambda keys,source:batch.update({key:views(source)[key] for key in keys.split()})
        if detail:
            keep('wide_join mouth_L elevation_L underplan front_below_L','Ejoins')
            if not trial:
                keep('junction bank_join city_join blue_join mouth_R elevation_R front_below_R '
                     'low_turn_L low_turn_R high_break_L high_break_R lower_break_L lower_break_R','Ejoins')
                keep('under_slot_L under_slot_R low_profile_L low_profile_R throat_L throat_R','Ereturn')
            for h,s in [('L',-1),('R',1)]:
                def close(name,x,d,z,axis,r,w,direction,light=1.96):
                    shot(name+'_'+h,s*x,d,z,(s*axis[0],*axis[1:]),r,w,(s*direction[0],*direction[1:]),
                         34.05,large=True,luma=.019)
                    batch[name+'_'+h]['light']=light
                close('brow',.714,6.456,1.590,(1.,.14,.069),5.98,1.182,(538,312,790),1.63)
                close('plate',.657,6.217,1.367,(.778,1.,.519),3.63,1.258,(401,798,240),2.09)
                if not trial:
                    close('along',.756,6.478,1.570,(1.,.597,.366),4.85,1.92,(788,-475,365),1.78)
                    close('sill',.675,6.24,1.17,(.811,.473,-.55),2.87,1.054,(506,783,-278),2.08)
                    close('flare',.66,6.229,1.328,(.047,1.,-.075),4.13,1.247,(208,740,-239),2.02)
        if not detail or trial:
            keep('whole photo','Eplan')
            shot('body',0.,8.41,1.51,(-.0000001,0,1),58.,6.02,(-670,214,691),34.05,large=True,luma=.019)
            if not trial:
                keep('entry shoulder_L shoulder_R valley_L valley_R hood_plan reverse_key '
                     'tail_plan rail_plan_L rail_plan_R receiver_L receiver_R rear_three','Eplan')
                shot('body_reverse',0.,8.41,1.51,(-.0000001,0,1),58.,6.02,(670,-214,691),34.05,large=True,luma=.019)
                for h,s in [('L',-1),('R',1)]:
                    shot('wing_skin_'+h,.802*s,9.12,1.47,(s*.897,-.234,.37),6.54,4.654,
                         (s*609,757,244),34.05,large=True,luma=.019)
                    shot('root_'+h,.866*s,9.455,1.398,(s*.144,.831,.465),4.151,2.842,
                         (s*810,-284,497),34.05,large=True,luma=.019)
        return batch
    if group=='Eplan':
        lamp=(-645,207,695)
        # True overhead, then the inferred long-lens camera from registration.py.
        shot('whole',0.,7.455,1.52,(-.0000001,0,1),69.,15.53,lamp,34.05,large=True,cw=True,luma=.019)
        shot('photo',0.,7.455,1.52,(-.03536026,.05518077,.99785006),45.,15.69,(-659,225,664),34.05,
                large=True,cw=True,luma=.019,roll=-58.228994)
        shot('reverse_key',0.,7.455,1.52,(-.0000001,0,1),69.,15.53,(687,-395,362),34.05,large=True,cw=True,luma=.019)
        shot('rear_three',0.,8.55,1.67,(.81,-1.,.77),23.,18.70,(-276,-638,657),34.05,large=True,luma=.019)
        shot('hood_plan',0.,5.77,2.08,(-.0000001,0,1),49.,4.02,lamp,0.,large=True,luma=.019)
        shot('entry',0.,7.114,1.64,(-.0000001,0,1),48.,4.76,(-599,481,536),34.05,large=True,luma=.019)
        shot('tail_plan',0.,13.182,1.55,(0.,-.0000001,1),49.,5.62,lamp,0.,large=True,luma=.019)
        for h,s in [('L',-1),('R',1)]:
            shot('rail_plan_'+h,3.579*s,9.43,1.33,(-.0000001,0,1),25.,3.43,(s*651,499,553),0.,luma=.019)
            shot('receiver_'+h,.519*s,13.937,1.684,(s*.669,-.859,.587),2.03,1.919,(s*569,-601,274))
            shot('shoulder_'+h,.65*s,6.85,1.523,(s*.533,.943,.374),4.55,3.32,(s*617,691,331))
            shot('valley_'+h,.247*s,9.84,2.10,(s*.187,-.817,.507),7.68,4.651,(s*807,225,218))
        return batch
    if group=='Ewindow':
        batch.update(views('hoodD03'))
        for tag in ('hood_plan','photo'):batch[tag]=views('Eplan')[tag]
        for h,s in [('L',-1),('R',1)]:
            shot('ear_'+h,s*.193,6.17,2.357,(s*.677,1.,.63),2.1,.893,(s*309,778,594),0.,large=True)
            shot('heel_'+h,s*.423,6.154,2.168,(s,0.,0.),6.87,.784,(s*605,-702,301),0.,large=True)
            shot('released_'+h,s*.404,6.20,2.164,(s,.03,.02),4.31,.677,(s*530,769,354),.45)
            shot('opened_'+h,s*.251,6.18,2.492,(s*.7,1.,.103),3.6,1.644,(s*510,779,212),2.6,large=True)
            shot('raised_'+h,s*.3,5.83,2.429,(s,.059,.206),7.2,2.725,(s*662,597,384),2.6)
        return batch
    if group=='Eprior':
        def add(cat,names,prefix=''):
            prior=views(cat)
            for key in names.split():batch[prefix+key]=prior[key]
        for cat,names,pre in [
         ('hoodD03','plan profile_L profile_R joint_L joint_R rake_L rake_R open_L open_R lift_L lift_R','d03_'),
         ('profileD01','profile_L profile_R curves_L curves_R reverse_L reverse_R rear_L rear_R',''),
         ('rowD01','rows_L rows_R service_L service_R across_L across_R lamp_L lamp_R',''),
         ('endsD01','underfin_L',''),
         ('supportsD02','front slot_L slot_R low_L low_R quarter_L quarter_R backlit_L backlit_R face_L face_R below',''),
         ('ventralD02','both_lips return_L return_R oblique_L oblique_R low_joint_L low_joint_R',''),
         ('installedD','spine_L spine_R cut_closed_L cut_closed_R cut_part_L cut_part_R cut_raised_L cut_raised_R root_L root_R',''),
         ('skinD01','aft_L aft_R fairing_L fairing_R',''),
         ('r4retain','at_pipes_skin spar_L15_diffuse spar_R15_diffuse top_L top_R','')]:
            add(cat,names,pre)
        return batch
    if group in ('Emacro','Eflight'):
        if group=='Emacro':
            for key,v in views('Ewindow').items():
                if key.split('_')[0] in ['ear','heel','raised','released','opened']:batch[key]=v
            shot('underfin_R',.74,11.477,1.603,(.601,-.808,.115),3.05,2.597,(413,802,350))
        for h,s in [('L',-1),('R',1)]:
            def f(tag,x,d,z,ray,r,w,key,t=0.,**kw):
                shot(tag+'_'+h,x*s,d,z,(s*ray[0],*ray[1:]),r,w,(s*key[0],*key[1:]),t,**kw)
            if group=='Emacro':
                f('cover_square',.710,11.661,1.684,(1.,-.016,.096),5.39,2.899,(351,815,224),21.5)
                f('sill_rake',.439,6.016,1.997,(1.,-.092,.037),3.34,1.305,(308,831,492),large=True)
                f('cap_pair',.091,7.961,2.223,(.263,-.112,1),3.263,1.89,(679,474,349))
                f('lamp_mount',.902,6.89,1.472,(1.,-.19,.242),1.50,.623,(417,-852,273))
                f('low_lex',.975,7.862,1.38,(.436,.651,-.537),5.2,3.156,(273,587,-487),21.5)
                f('cuff_joint',1.308,8.204,1.418,(.355,.727,.76),2.66,1.698,(448,782,274))
                f('cuff_down',1.308,8.204,1.418,(.355,.727,.76),2.66,1.698,(448,782,274),28.85)
                f('tail_join',.79,12.708,1.428,(.584,.679,.54),4.05,2.36,(518,729,411))
                f('bearing',.762,13.018,1.339,(.533,-.318,-.62),3.05,1.994,(383,-751,-503),21.5)
                f('valve',.479,13.971,1.571,(.644,-.892,.197),2.751,2.125,(689,-621,234),7.65)
                f('channel',3.997,9.436,1.329,(1.,.021,.126),5.34,3.248,(466,776,519),21.5,large=True,luma=.025)
                f('rail_nose',4.0,8.642,1.330,(.787,.501,.391),2.53,1.679,(469,728,430),21.5,luma=.025)
                f('rail_seat',3.904,9.94,1.332,(.446,-.116,-.924),2.8,1.34,(533,382,-531),21.5)
            if group=='Eflight':
                for tag,t in [('flat',34.05),('down',22.9),('up',25.1)]:
                    f('pitch_'+tag,.94,12.842,1.48,(.779,.327,.262),4.923,3.352,(382,816,311),t)
                for tag,t in [('flat',34.05),('low',24.4),('high',26.85),('flap',28.85)]:
                    f('bank_'+tag,2.699,9.557,1.308,(.267,-.842,.553),5.266,3.994,(772,-363,324),t)
                for tag,t in [('flat',34.05),('flap',28.85)]:
                    f('hinge_'+tag,2.53,9.077,1.366,(.23,.635,.523),5.3,3.894,(685,396,391),t,large=True)
                    f('flap_tip_'+tag,3.697,9.696,1.346,(.23,.71,.574),2.55,1.714,(569,648,384),t)
                    f('under_'+tag,2.036,9.29,1.208,(.048,-.127,-1.),7.63,5.772,(501,524,-525),t,large=True,luma=.021)
                for tag,t in [('closed',34.05),('aux',7.28)]:
                    f('vents_'+tag,.736,10.281,1.54,(1.,.153,.224),2.61,1.653,(456,-771,342),t)
        if group=='Eflight':
            shot('landing',0.,7.63,1.302,(.655,.811,.227),17.04,13.85,(588,711,365),t=39.9,large=True)
            shot('belly',0.,7.455,1.45,(-.0000001,0.,-1.),56.,15.64,(361,629,-615),t=21.5,large=True,luma=.019)
            shot('banked',0.,8.423,1.787,(.86,-1.,.705),23.1,15.18,(546,-586,542),t=34.05,large=True,luma=.019)
            shot('head_on',0.,6.40,1.653,(0.,1.,.003),30.5,9.705,(-327,874,414),21.5,large=True)
        return batch
    if group=='Einventory':
        chosen=views('r4retain')
        for k in ('ramp_stance at_clean at_gear at_underside forebody glass_plan glass_oblique_L glass_oblique_R '+
                  'well_L_working well_R_working riser_L_down riser_R_down bay_L_up bay_R_up intake_doors_L intake_doors_R').split():
            batch[k]=chosen[k]
        return batch
    if group=='Etone':
        batch.update(views('Eplan'))
        for sub,names in [('Eprior','curves_L curves_R d03_plan spine_L spine_R root_L root_R quarter_L quarter_R'),
                          ('Emacro','low_lex_L low_lex_R cuff_joint_L cuff_joint_R tail_join_L tail_join_R'),
                          ('Eflight','belly banked hinge_flat_L hinge_flat_R')]:
            other=views(sub)
            for tag in names.split():batch[tag]=other[tag]
        return batch
    if group=='Elight':
        for name,v in views('r4light').items():
            if name.startswith(('cell_intake_', 'cap_', 'sidecap_', 'gasket_', 'lightcontext_')):
                batch[name]=v
        for h,s in [('L',-1),('R',1)]:
            for tag,t in [('off',0.),('nav',7.5),('on',8.85)]:
                shot('end_'+tag+'_'+h,s*3.996,10.58,1.344,(s*.645,-.764,.302),2.59,1.405,
                     (s*565,-493,481),t,luma=.025)
        return batch
    if group=='Ejoins':
        # Two level datums, then the recovered attitudes of Max's four
        # oblique references. All comparisons use the retracted gear pose.
        def aim(key,x,d,z,axis,r,w,lamp,roll=0.,large=True):
            shot(key,x,d,z,axis,r,w,lamp,34.05,large=large,luma=.019,roll=roll)
        aim('junction',0.,7.047,1.423,(-.0000001,0.,1.),54.,5.87,(-551,469,651))
        aim('underplan',0.,7.047,1.423,(-.0000001,0.,-1.),54.,5.87,(480,571,-646))
        for key,axis,r,angle,wide,light in [
            ('city',(.13104334,-.23170277,.96391985),70.,132.621886,18.35,(-357,321,880)),
            ('blue',(.06284095,-.44111402,.89524826),45.,93.085323,17.42,(-581,625,521)),
            ('wide',(-.42405070,-.33174107,-.84269144),70.,144.484892,16.49,(524,388,-758)),
            ('bank',(-.16400441,-.50877475,-.8451336),45.,-72.800454,17.33,(-543,442,-681))]:
            aim(key+'_aircraft',0.,7.5,1.5,axis,r,wide,light,angle)
            aim(key+'_join',0.,7.065,1.435,axis,r,6.44,light,angle)
        for h,s in [('L',-1),('R',1)]:
            def cut(tag,x,d,z,axis,r,w,light,large=True):
                a,b,c=axis
                i,j,k=light
                aim(tag+'_'+h,s*x,d,z,(s*a,b,c),r,w,(s*i,j,k),0.,large)
            cut('elevation',.657,6.392,1.395,(1.,0.,0.),16.,1.498,(601,733,294))
            cut('mouth',.650,6.237,1.389,(.493,1.,.045),5.438,1.306,(674,664,318))
            cut('low_turn',.705,6.301,1.356,(1.,.585,-.405),5.98,1.65,(520,529,-514))
            cut('front_below',.621,6.203,1.362,(.292,1.,-.432),3.41,1.49,(313,755,-411))
            cut('slotlight',.538,6.266,1.387,(.054,1.,-.099),2.54,1.184,(175,821,62),False)
            cut('high_break',1.061,7.039,1.435,(.371,.181,1.),15.96,3.314,(633,571,351))
            cut('lower_break',1.028,6.979,1.359,(.344,.184,-1.),15.47,3.511,(395,617,-601))
            cut('seating',1.044,6.767,1.293,(1.,-.516,.516),3.91,1.91,(438,-737,217),False)
        return batch
    if group=='Ereturn':
        # The wing joint and inside lower roll have opposing normals.
        # A second matched light lets the two edge returns be read in shadow.
        src=views('Ejoins')
        for name in ('wide_join','bank_join','underplan','wide_aircraft','bank_aircraft'):
            batch[name+'_fill']=dict(src[name],light=3.46)
        for side,s in [('L',-1),('R',1)]:
            for key in ('front_below','low_turn','lower_break'):
                n=key+'_'+side
                batch[n+'_fill']=dict(src[n],light=3.21)
            for key,x,d,z,axis,r,width,light,intensity in [
                ('throat',.849,6.382,1.259,(-.338,1.,.157),.952,.545,(-253,934,331),2.12),
                ('lower_hem',.901,6.528,1.237,(.618,.36,-.665),1.69,.897,(571,705,161),2.76),
                ('tip_sky',.521,6.113,1.374,(.081,1.,-.19),3.48,1.228,(713,624,316),2.20),
                ('under_slot',.562,6.259,1.264,(.102,.276,-1.),6.2,1.092,(441,667,-593),3.15),
                ('low_profile',.648,6.304,1.362,(1.,.463,-.147),6.3,1.428,(542,830,129),2.17)]:
                a,b,c=axis
                u,v,w=light
                n=key+'_'+side
                shot(n,s*x,d,z,(s*a,b,c),r,width,(s*u,v,w),34.05,large=True,luma=.019)
                batch[n]['light']=intensity
        return batch
    raise KeyError(group)
