# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""RFU metre inspection cameras, independent of solver and material version."""
import math
import json
from reader import V7


def shots(group,old=False):
    views={}
    def add(key,aim,direction,fov=52,r=5,t=0,light=1.55,sky=False,rig='day'):
        x,y,z=direction
        eye=[1000*(p+r*v/math.hypot(x,y,z)) for p,v in zip(aim,direction)]
        views[key]=dict(eye_rfu_mm=eye,aim_rfu_m=aim,range_m=r,hfov=fov,
                        pitch=math.degrees(math.atan2(-z,math.hypot(x,y))),
                        yaw=math.degrees(math.atan2(-x,-y)) if x or y else 90.,
                        light=light,t=t,air=sky,rig=rig)
    if group in ('glass','probe'):
        for a in (12,36,60,84,108):
            if group=='probe' and a in (36,84):
                continue
            for t in (0,2.6):
                angle=math.radians(a)
                add(f'bow{a:03d}_{"up" if t else "down"}',(0,1.97,2.19),
                    (-math.sin(angle),math.cos(angle),-.065),51,5,t)
        add('panel',(-.018,2.33,2.01),(-.57,-.70,.62),42,1.5,0,1.85)
        add('panel_up',(-.018,2.33,2.01),(-.57,-.70,.62),42,1.5,2.6,1.85)
        if group=='glass':
            for a in (25,61,88):
                for t in (0,2.6):
                    angle=math.radians(a)
                    add(f'sun{a:03d}_{"up" if t else "down"}',(0,1.94,2.22),
                        (-math.sin(angle),math.cos(angle),.14),54,5,t,1.8,False,'rake')
    if group=='station':
        for s,l in ((-1,'L'),(1,'R')):
            for k,t in (('shut',0),('rise',1.2),('open',2.6),('settle',4.92),('reset',5)):
                add(f'heel_{l}_{k}',(.43*s,1.362,2.072),(s,.4,.09),14,1.5,t,2,False,'rake')
                add(f'rail_{l}_{k}',(.43*s,2.17,2.037),(s,-.52,.19),16,1.5,t,1.8)
                add(f'shelf_{l}_{k}',(.09*s,1.25,2.205),(.57*s,.84,.31),29,1.5,t,1.95)
                if k in ('open','shut'):
                    add(f'coaming_{l}_{k}',(0,2.368,2.04),(.74*s,-.56,.28),35,1.5,t,2.0)
                    add(f'canopy_{l}_{k}',(0,1.94,2.14),(.69*s,-.52,.7),51,5,t,1.8)
        add('overhead',(0,2.106,1.98),(-.038,-.42,1),48,1.5,2.6,2.05)
    if group=='study':
        for s,l in ((-1,'L'),(1,'R')):
            for k,t in (('shut',0),('rise',1.2),('open',2.6),('settle',4.92)):
                add(f'aft_{l}_{k}',(.129*s,1.23,2.203),(.56*s,1,.37),30,1.5,t,1.9,False,'sky')
                add(f'cap_{l}_{k}',(0,1.157,2.22),(.7*s,1,.64),42,1.5,t,1.87,False,'sky')
        add('glass_rim',(.08,2.347,2.17),(.3,-.6,.32),20,1.5,2.6,1.94,False,'sky')
    if group=='aerial':
        add('aerial_49',(0,4.23,1.083),(1,.025,.021),33,8,0,1.62,False,'sky')
        add('aerial_belly',(0,4.824,1.003),(.124,.009,-1),55,1.5,0,1.82,True,'sky')
        add('aerial_profile',(0,4.74,.982),(1,.025,-.202),49,1.5,0,1.85,False,'sky')
        add('aerial_base',(0,4.84,.965),(-.48,.86,-.34),31,1.5,0,1.93,True,'sky')
        add('aerial_arch',(0,4.452,1.01),(-.78,-.54,-.31),45,1.5,0,1.85,True,'sky')
    if group in ('legs','taxi','trucks'):
        for s,l in ((-1,'L'),(1,'R')):
            if group!='taxi':
                add(f'nose_{l}',(0,3.11,.578),(s,.47,-.07),50,1.5,0,1.73,False,'sky')
                add(f'main_{l}',(1.804*s,-2.08,.66),(-.83*s,.65,-.07),55,1.5,0,1.75,False,'sky')
                add(f'strut_{l}',(1.81*s,-2.09,.67),(.92*s,-.54,.046),47,1.5,0,1.85,False,'sky')
                add(f'sole_{l}',(1.91*s,-2.015,.27),(-.62*s,-.89,-.18),30,1.5,0,1.93,False,'sky')
                add(f'profile_{l}',(.942*s,.495,.81),(s,.021,.018),72,5,0,1.5,False,'sky')
            if group=='taxi' or group=='trucks':
                for name,t in (('normal',0),('high',12.5),('turn',57.69),('yaw',71.72),
                               ('hit',41.68),('hang',40.02)):
                    add(f'steer_{l}_{name}',(0,3.094,.62),(.76*s,-.63,-.163),53,
                        1.5,t,1.89,False,'sky')
        if group in ('legs','trucks'):
            add('under_main',(0,-2.05,.92),(.05,.024,-1),62,5,0,1.85,True,'sky')
            add('axle',(0,3.09,.32),(-1,.012,-.11),30,1.5,0,1.7,False,'sky')
            add('fork',(0,3.092,.299),(.171,.993,-.043),35,1.5,0,1.89,False,'sky')
    if group=='swing':
        for key,t in [('normal',0),('hike',12.51),('unlock',15.6),('gap',16.19),
                      ('lift',17.43),('cross',18.72),('last',19.27),('lock',20.36),
                      ('clean',21),('service',64),('alternate',99.1),('ground',102.5)]:
            add(f'ns_{key}',(0,3.68,1.01),(-.25,-.15,-1),66,1.5,t,1.75,True,'sky')
            add(f'ms_{key}',(1.06,-2.05,1.01),(-.23,-.23,-1),63,2.1,t,1.75,True,'sky')
            add(f'sys_{key}',(0,.5,1.02),(-1,.11,-.42),56,8,t,1.65,True,'sky')
        add('legs_flying',(1.88,-2.04,.5),(-.9,-.43,-.16),47,1.5,40,1.8,True,'sky')
        add('legs_loaded',(1.88,-2.04,.5),(-.9,-.43,-.16),47,1.5,0,1.8,False,'sky')
    if group=='rubber':
        for leg,n,x,y,r in [('Nose','N',0,3.095,.205),('Main_L','M',-1.91,-2.061,.29)]:
            for name,t in [('down',0),('taxi',57.72),('hiked',12.5),('impact',41.69 if n=='N' else 40.59),
                           ('airborne',40.1),('rebound',42.45 if n=='N' else 41.35)]:
                add(f'patch_{n}_{name}',(x,y,r*.84),(-1,-.19,-.051) if n=='N' else (1,.17,-.083),
                   45 if n=='M' else 39,1.5,t,1.72,name=='airborne','sky')
        for s,l in ((-1,'L'),(1,'R')):
            for lab,t in [('normal',0),('high',12.5),('alternate',100)]:
                add(f'shield_{l}_{lab}',(0,3.073,.768),(.89*s,.34,-.21),52,1.5,t,1.89,False,'sky')
                add(f'ankle_{l}_{lab}',(s*1.79,-2.054,.813),(-.75*s,-1,-.318),49,1.5,t,1.88,False,'sky')
    if group=='wells':
        for label,t in [('down',0),('shut',21),('inboard',64),('pass',19.04)]:
            add(f'seam_{label}',(.67,-2.07,1.06),(.3,-.12,-1),46,1.5,t,1.9,True,'sky')
            add(f'backlit_{label}',(1.14,-2.08,1.074),(-.26,.92,-.24),54,1.62,t,1.84,True,'sky')
            add(f'cut_{label}',(-1.23,-2.116,1.138),(-.4,-.8,-.52),54,1.52,t,1.85,True,'sky')
            add(f'cuff_{label}',(1.68,-2.06,1.199),(-.6,-.54,-.44),37,1.5,t,1.96,True,'sky')
    if group=='arrest':
        for name,t in [('safe',0),('command',39.45),('off',39.59),('free',39.76),('swing',39.89),
                      ('away',40.1),('reset',46.33),('capture',46.64),('held',46.97)]:
            add(f'lock_{name}',(0,-4.742,1.028),(-.45,-.83,-.51),18,1.5,t,1.91,False,'sky')
            if name in ('command','free','swing','away','held'):
                add(f'crank_{name}',(0,-3.32,1.047),(.93,-.52,-.44),20,1.5,t,1.96,False,'sky')
        add('pin_inhibit',(.08,-4.742,.912),(.57,.7,-.42),26,1.5,0,1.85,False,'sky')
        add('pin_removed',(.08,-4.742,.912),(.57,.7,-.42),26,1.5,39.8,1.85,False,'sky')
        for name,t in [('park',0),('clear',39.83),('fall',40.04),('contact',40.59),
                       ('toe',41.69),('run',42),('lift',45.21),('tall',108.15),
                       ('dehike',109.43),('stop',111.6)]:
            add(f'catch_{name}',(0,-4.46,.67),(-1,.225,-.069),43,5,t,1.82,False,'sky')
            if name in ('contact','toe','run','dehike','stop'):
                add(f'shoe_{name}',(0,-4.74,.077),(.83,-.64,-.024),20,1.5,t,1.89,False,'sky')
    if group=='return_test':
        for key,t in [('high',108.15),('drop',109.12),('ground',110.70)]:
            add('hook_side_'+key,(0,-.804,1.115),(-1,.04,-.035),63.,8,t,1.83,False,'sky')
        for key,t in [('locked',39.4),('withdraw',39.635),('free',39.8),
                      ('return',46.47),('passing',46.77),('home',46.98)]:
            add('keeper_'+key,(.012,-4.742,.994),(-1,-.166,-.164),12.6,1.5,t,1.87,False,'hangar')
        # Along the recess. A transverse view from starboard hides the
        # hinge behind the hook. Check both tangents and the leading lip.
        for tag,t in [('shut',4.6),('rise',5.155),('open',6.),('relatch',7.32),('seat',7.78)]:
            for label,centre,view,fov in (
              ('journal',(-.345,-4.7,.975),(.132,-1,-.345),32),
              ('flange',(-.399,-4.73,1.025),(-.61,.87,-.32),27),
              ('edge',(-.322,-4.72,.994),(.145,1.,-.49),32),
              ('swivel',(-.292,-4.7,.995),(.38,-.92,-.42),34)):
                add('air_'+label+'_'+tag,centre,view,fov,1.5,t,1.99,True,'hangar')
        for n,t in [('off',4.88),('nav',7.95),('bright',8.5),('crest',9.),('trough',9.45)]:
            for s,key in ((1,'R'),(-1,'L')):
                add('rail_'+key+'_'+n,(s*3.915,-2.97,1.33),(s*.42,-1,.35),32,1.5,t,.175)
                add('white_'+key+'_'+n,(s*.177,.669,2.437),(s*.93,-.591,.45),32,1.5,t,.175)
    if group=='ports':
        for tag,t in [('shut',4.6),('start',5.02),('open',6),('relock',7.3),('closed',7.75)]:
            add(f'service_{tag}',(-.302,-4.697,1.053),(.46,.61,-1),34,1.5,t,1.97,True,'sky')
            add(f'jamb_{tag}',(-.317,-4.715,1.066),(.91,-.47,-.13),30,1.5,t,1.92,True,'sky')
        add('hose_fit',(-.293,-4.693,.994),(.87,.88,-.7),30,1.5,6,1.98,True,'sky')
        add('adaptor',(-.303,-4.701,1.096),(.02,.055,-1),21,1.5,6,1.91,True,'sky')
        add('inset',(-.303,-4.701,1.096),(-.13,.225,-1),23,1.5,4.5,1.91,True,'sky')
        for tag,t in [('low',19.82),('actuate',20.25),('high',21),('seat',22.18),('sealed',22.54)]:
            add(f'purge_{tag}',(0,3.64,1.033),(-.13,.42,-1),43,1.5,t,1.85,True,'sky')
            add(f'mouth_{tag}',(.292,3.622,1.055),(.7,.91,-.41),26,1.5,t,1.83,True,'sky')
            add(f'twins_{tag}',(0,4.865,1.518),(-.125,-.58,1),43,1.5,t,1.74)
            add(f'ears_{tag}',(.255,4.994,1.536),(-.47,.79,.44),19,1.5,t,1.82,False,'sky')
    if group=='lamp_detail':
        for n,t in [('fold',38.38),('down',38.85),('half',39.37),
                    ('beam',39.9),('load',40.65),('taxi',41.2)]:
            add('head_'+n,(.553,-.130,1.078),(.33,.78,-.62),32,1.5,t,1.89,True,'hangar')
        for side,tag in ((1,'R'),(-1,'L')):
            add('rear_idle_'+tag,(.553*side,-.131,.998),(.36*side,-.89,-.49),
                21,1.5,15.,1.78,True,'hangar')
    if group=='lamp_sequence':
        for n,t in [('fold',38.38),('down',38.85),('half',39.37),
                    ('beam',39.9),('load',40.65),('taxi',41.2)]:
            add('sequence_'+n,(.546,-.155,1.005),(.37,.88,-.58),23,1.5,t,1.99,True,'sky')
            add('arrival_'+n,(0,-.58,.96),(-.73,1,-.41),52,5,t,.43,True,'sky')
        for n,t in [('off',4.88),('bright',8.5),('crest',9.0),('trough',9.45)]:
            for key,focus,direction,field in [
              ('nav',(-.83,.796,1.5),(-1,.78,-.17),25),
              ('tip',(-3.734,-2.528,1.32),(-.43,-1,.37),51),
              ('tail',(-.05,-5.44,3.55),(-1,-.33,.03),38),
              ('pair',(0,.544,1.),(.27,.55,-1),45)]:
                add('signal_'+key+'_'+n,focus,direction,field,1.5,t,.175,key=='pair')
    if group=='lamps':
        for name,t in [('off',4.88),('taxi',9.5),('out',15.44),('stow',22),
                       ('ext',38.72),('land',40.1),('auto',41.24)]:
            add('bucket_'+name,(.546,-.155,1.005),(.37,.88,-.58),23,1.5,t,1.99,True,'sky')
            add('lights_'+name,(0,.003,1.014),(-.305,1,-.17),48,5,t,.146,True,'sky')
            if name in ('taxi','land','off'):
                add('taxiway_'+name,(0,1.66,.71),(.785,.99,.13),49,8,t,.14)
        for i in range(7):
            add(f'beacon_{i}',(0,-5.55,3.215),(1,-.45,.068),40,5,10+.15*i,.17)
        for s,label in ((1,'R'),(-1,'L')):
            for day,level in [('noon',1.74),('dusk',.175)]:
                add(f'primary_{label}_{day}',(.83*s,.796,1.5),(s,.78,-.17),25,1.5,9,level)
                add(f'fin_{label}_{day}',(.05*s,-5.44,3.55),(s,-.33,.03),38,1.5,9,level)
                add(f'loader_{label}_{day}',(s*3.734,-2.528,1.32),(.43*s,-1,.37),51,1.5,9,level)
                add(f'both_{label}_{day}',(0,-.525,1.86),(s,-.925,.38),53,16,9,level)
    if group=='chute':
        for n,t in [('park',0),('locked',47.06),('release',47.36),
                 ('part',47.68),('open',48.15),('pilot',48.49),('line',49.5),
                 ('reset',52.44),('reseat',53.5)]:
            add('bullet_'+n,(0,-6.62,1.988),(-.89,-.43,.09),26,1.5,t,1.72,False,'sky')
            add('exit_'+n,(0,-6.75,2.071),(.34,-.97,.24),31,1.5,t,1.81,False,'sky')
            if n in ('park','part','open','line'):
                add('spine_'+n,(0,-6.65,1.978),(.84,-.51,-.046),24,1.5,t,1.65,False,'rake')
                add('hot_'+n,(0,-6.965,1.88),(-.57,-1,.25),42,5,t,1.72)
        add('lead',(0,-7.007,2.04),(-.81,-.45,.27),55,1.58,49.,1.8,False,'sky')
        add('mouth_end',(0,-6.65,2.004),(-.16,-1,-.04),18,1.5,48.14,1.9,False,'sky')
    if group=='ends':
        for n,t in [('park',0),('rise',22.9),('bank',24.4),('press',25.6),('roll',26.9),('lift',29)]:
            add('pilotage_'+n,(0,-5.8,1.84),(-.63,-1,-.18),57,5,t,1.65,True,'sky')
            add('rolloff_'+n,(.658,-5.655,1.509),(.075,-1,.54),33,1.5,t,1.85,True,'sky')
            add('arm_'+n,(0,-5.91,2.467),(-.87 if n in ('rise','bank') else .87,-.8,-.12),45,1.5,t,1.92,True,'sky')
            add('rib_'+n,(-2.55,-2.888,1.387),(.50 if n=='bank' else -.53,-1,.22),28,1.5,t,1.86,True,'sky')
            add('pack_'+n,(2.39,-2.52,1.27),(.29,-1,.16),48,5,t,1.83,True,'sky')
            if n in ('park','lift'):
                add('front_rib_'+n,(1.446,-1.,1.397),(-.24,.85,.32),23,1.5,t,1.74,True,'sky')
                add('rear_rib_'+n,(-.905,-2.83,1.335),(.38,-1,.115),32,1.5,t,1.8,True,'sky')
                add('wing_rib_'+n,(-3.83,-2.19,1.398),(.41,.82,-.43),39,1.5,t,1.72,True,'sky')
        add('brake_eye',(.45,-1.23,1.),(1,-.43,-.19),33,1.5,31.8,1.97,True,'sky')
        add('brake_end',(-.45,-1.32,.99),(-.42,-.94,-.18),37,1.5,31.8,1.8,True,'sky')
    if group=='mouth':
        for angle in (0,6,13,26,45,78):
            a=math.radians(angle)
            for s,label in ((-1,'L'),(1,'R')):
                add(f'brow_{label}_{angle:02}',(.672*s,1.13,1.51),(s*math.sin(a),math.cos(a),-.021),38,3,7.3,1.82,True,'sky')
                if label=='L' or angle==0:
                    add(f'root_{label}_{angle:02}',(.71*s,1.,1.72),(s*math.sin(a),math.cos(a),.24),35,1.5,9.3,1.54,False,'day')
        for i,angle in enumerate((-5,-3,0,5,12)):
            a=math.radians(angle)
            add('pass_'+str(i),(.65,1.04,1.494),(math.sin(a),math.cos(a),-.006),21,3,7.8+i*.125,1.72,True,'sky')
        add('head_on',(0,1.2,1.53),(0,1,.008),50,8,0,1.56)
        add('ramp',(0,1.2,1.56),(-.27,1,.12),52,5,0,1.56)
        add('bites',(.704,.994,1.89),(.83,.34,.34),32,1.5,0,1.58,False,'rake')
    if group=='jet':
        for n,t in [('open',6),('split',6.85),('pinch',8.5),('offset',9.8),('rest',11.2)]:
            add('outlet_'+n,(0,-7.13,1.66),(-.05,-1,-.04),32,3,t,1.65,True,'sky')
            add('cans_'+n,(0,-7.07,1.528),(.42,-1,.23),44,5,t,1.63,True,'day')
            for side,label in [(-1,'L'),(1,'R')]:
                add(f'strake_{label}_{n}',(.38*side,-7.14,1.672),(side,-.48,.29),27,1.5,t,1.84,True,'sky')
                add(f'shaft_{label}_{n}',(.222*side,-7.15,1.66),(.075*side,-1,.06),26,1.5,t,1.68,True,'day')
                add(f'fork_{label}_{n}',(.424*side,-7.118,1.66),(side,.14,.77),15,1.5,t,1.78,True,'sky')
        add('collars',(0,-6.75,1.728),(-.53,-1,.63),41,3,7.2,1.7,True,'rake')
    if group=='sectors':
        for tag,t in [('neutral',0),('bank',24.4),('pitch',22.9),('down',25.6),('reverse',26.9),('both',29)]:
            add('torque_'+tag,(.68,-5.67,1.524),(.064,-.69,1.),17,1.5,t,1.78,True,'sky')
            add('stalk_'+tag,(-.68,-5.67,1.53),(-.057,.66,-1.),17,1.5,t,1.8,True,'sky')
            add('split_'+tag,(-2.55,-2.97,1.421),(-.57,-1,.48),29,1.5,t,1.88,True,'sky')
            add('shank_'+tag,(.97,-3.06,1.38),(-.07,-1,.42),32,1.5,t,1.8,True,'sky')
        add('scoop',(.893,.438,1.344),(1,1,-.12),27,1.5,9,1.68,False,'sky')
        add('eighth',(0,0,1.545),(0,1,0),31,16,7.75,1.83,True,'sky')
    if group=='paint':
        for s,label in [(-1,'L'),(1,'R')]:
            add('hangar_'+label,(0,0,1.81),(s,.004,.005),21,42,2.6,1.62)
            add('numbers_'+label,(0,2.87,1.635),(s,.14,.046),40,5,0,1.73)
            add('trunk_'+label,(0,-2.22,1.63),(s,-.18,.174),49,5,0,1.72)
            add('lozenge_'+label,(0,-5.18,2.967),(s,-.053,.08),44,5,0,1.62)
            add('text_'+label,(.449*s,2.29,1.674),(s,-.095,.13),42,1.5,0,1.72)
            add('seats_'+label,(0,1.66,2.004),(s,.45,.16),46,5,0,1.75)
            add('wedge_'+label,(.926*s,.938,1.389),(s,.96,-.07),31,1.5,0,1.68)
        for lighting in ('sky','rake'):
            for aim,label,u in [((0,-2.1,1.74),'tarmac',(-.75,-1,.55)),((0,-.91,1.92),'top',(0,0,1)),
                  ((.46,-.19,1.51),'spat',(1,.2,.28)),((0,-6.16,1.81),'aft',(.31,-1,.28)),
                  ((0,2.181,1.72),'face',(-.56,1,.08))]:
                for distance in (5,8):
                    add(f'{lighting}_{label}_{distance}',aim,u,54,distance,0,1.65,False,lighting)
        for n,t in [('roll',24.4),('flap',29)]:
            add('banking_'+n,(-2.227,-2.474,1.442),(-.07,-.135,.86),54,5,t,1.65,True,'sky')
            add('oblique_'+n,(2.441,-2.629,1.41),(.55,-.83,.42),51,5,t,1.67,True,'rake')
    if group=='compare':
        for t,tag in [(0,'shut'),(2.6,'open')]:
            add('e3_'+tag,(-.018,2.33,2.01),(-.57,-.70,.62),42,1.5,t,1.85)
            add('f2_'+tag,(0,2.13,2.05),(-.69,-.52,.55),51,5,t,1.8)
            add('crown_'+tag,(0,2.17,1.958),(.027,-.54,.75),43,1.5,t,1.97)
            add('near_'+tag,(0,2.36,1.981),(-.71,-.59,.28),35,1.5,t,1.88)
            add('desk_'+tag,(0,2.39,1.96),(-.375,-.85,.518),39,1.5,t,1.95,False,'sky')
    if group=='register':
        # Reuse only camera geometry and lighting. The diagnostic clock and
        # the specimen states are independent of the old multi-pose rig.
        source=json.loads((V7/'manifest.json').read_bytes())['cameras']
        for name,v in source.items():
            t={'deck_raised':21,'open':2.6,'hiked':12.5,'brakes':31.7,'pitch':22.95,
               'deflected':29.1,'aperture':8.5,'transit':18.0,'bank':24.4,'rear':21.5,
               'clean':21.5,'wing_join':21.5,'underside':21.5,'inlets':8.3,'lands':21.5}.get(name,0)
            air=v['eye_rfu_mm'][2]<0 or name in ('bank','clean','rear','wing_join','transit','brakes','pitch','deflected')
            views['at_'+name]=dict({k:v[k] for k in ('eye_rfu_mm','aim_rfu_m','range_m',
              'hfov','pitch','yaw','light')},air=air,t=t,rig='day')
    if group=='dolly':
        for background,d in [('ramp',0),('sky',1)]:
            for a in (0,21,47,70,90):
                theta=math.radians(a)
                for t,tag in [(0,'down'),(2.6,'up')]:
                    add(f'{background}_eye_{a}_{tag}',(0,1.948,2.16),(-math.sin(theta),math.cos(theta),-.038),
                        48,5,t,1.72,bool(d),'sky' if d else 'day')
    if group=='stance':
        for label,t in [('down',0),('up',12.5),('return',42.91),('service',64),('release',99.2)]:
            for s,sign in [('L',-1),('R',1)]:
                add(f'run_{s}_{label}',(.21*sign,.66,.915),(sign,.031,.01),75,5,t,1.72,False,'sky')
                add(f'low_{s}_{label}',(.23*sign,.64,.861),(sign,.82,-.12),68,5,t,1.82,False,'sky')
            add(f'floor_{label}',(0,.72,1.01),(-.031,.074,-1),76,5,t,1.72,True,'sky')
    if group=='travel':
        for i,t in enumerate((4.95,5.22,5.8,6.35,6.89,8.2,9.9,10.2,10.63,11.14,11.51,11.9)):
            add(f'auxiliary_{i:02}',(.748,-3.55,1.54),(.76,.37,.04),47,1.5,t,1.83,False,'sky')
        for i,t in enumerate((19.85,20.29,21,21.79,22.4)):
            add(f'cheek_{i}',(-.235,4.957,1.536),(-.59,.7,.41),27,1.5,t,1.78,True,'sky')
            add(f'indicate_{i}',(-.485,3.381,1.537),(-1,-.056,.19),14,1.5,21.7+i*.95,1.78,True,'sky')
    if group=='route':
        # Dolly tests always use normal FOV. Two wide gear footprints are
        # matched to the same aim for both runway and suspended states.
        for s,u in (('L',-1),('R',1)):
            add('swivel_'+s,(0,3.094,.549 if u>0 else .582),(.76*u,-.63,-.094),57,2.11,
                57.69 if u>0 else 71.72,1.89,False,'sky')
            add('profile5_'+s,(.5*u,.08,.971),(u,.008,-.026),79.5,5,0,1.83,False,'sky')
            add('beam5_'+s,(.5*u,.136,.95),(u,.008,-.22),80.5,5,17.93,1.82,True,'sky')
            add('all_'+s,(0,0,1.5),(u,.01,-.027),55,16,18,1.82,True,'sky')
            add('mains_'+s,(1.28*u,-2.056,.887),(-.32*u,-.55,-1),62,2.65,18.7,1.88,True,'sky')
            add('runway_'+s,(1.825*u,-2.048,.636),(-.82*u,-.64,-.125),56,2.69,40.59,1.76,False,'sky')
        add('keel5',(0,.46,1.017),(.001,0,-1),89.5,5,17.87,1.85,True,'sky')
        add('keel_all',(0,.0,1.447),(.001,0,-1),57,15.7,17.87,1.83,True,'sky')
        add('keel_wide',(0,.464,.966),(.313,.138,-1),71,7.67,37.25,1.85,True,'sky')
        add('stern_form',(0,-2.2,1.013),(-.076,-1,-.215),56,8.32,37.1,1.86,True,'sky')
        add('stern_flight',(0,-3.32,1.72),(-.344,-1,.283),54,10.48,24,1.88,True,'sky')
        add('stern_ground',(0,-3.055,1.016),(-.46,-1,-.078),47,8.475,41.48,1.77,False,'sky')
        add('forward_run',(0,2.44,.893),(-.237,1,-.148),56,5,40.06,1.79,False,'sky')
        add('under_fork',(0,3.603,1.025),(-.365,-.056,-1),57,2.31,18.67,1.91,True,'sky')
        add('under_guns',(0,4.094,1.036),(-.244,.021,-1),50,2.648,21,1.93,True,'sky')
        add('nose_deck',(0,4.92,1.55),(.072,.63,1),44,1.66,21,1.71,True,'sky')
        add('downwind',(.27,-2.80,1.42),(.358,-1,.31),59,10.3,28.87,1.75,True,'sky')
        add('braking',(0,-1.338,1.04),(.54,-.48,-1),45,3.45,31.66,1.89,True,'sky')
        add('drums',(0,-6.871,1.72),(-.398,-1,.202),46,2.62,8.24,1.89,True,'sky')
        add('canopy_sweep',(0,1.842,2.341),(-1,-.627,.44),47,4.33,2.6,1.92,False,'sky')
        add('canopy_return',(0,1.842,2.341),(.72,.23,.45),46,4.91,3.96,1.87,False,'sky')
        add('hook_chase',(0,-4.156,.69),(1,-.33,-.12),53,3.55,42.13,1.88,False,'sky')
        add('crop_chute',(0,-7.023,2.028),(-1,-.68,.14),43,2.13,48.81,1.88,False,'sky')
        add('sundown',(0,.913,1.444),(-.43,1,-.137),57,8.24,7.63,.215,False,'sky')
        add('taxi_beam',(0,-.208,1.122),(-.41,1,-.172),54,4.78,8,.177,False,'sky')
        add('dorsal',(0,1.831,2.21),(-.616,-.76,.488),46,2.76,2.6,1.92,False,'sky')
        add('bore',(.691,1.11,1.496),(.057,1,-.017),18,2.84,7.2,1.75,True,'sky')
        add('aerial_run',(0,4.142,.867),(-.85,.26,-.353),56,3.44,15.89,1.76,True,'sky')
        add('service_ground',(0,-2.051,1.015),(-.17,.911,-.131),57,4.95,64.,1.86,False,'sky')
    if group=='checks':
        for name,t in (('cold',4.8),('low',9.3),('high',40.1),('load',41.38),('up',21)):
            add('cast_'+name,(0,6.85,.16),(-.493,-.83,.48),66,14.7,t,.189,False,'sky')
            add('passing_'+name,(0,.18,1.06),(.167,1,-.039),48,5,t,.17,True,'sky')
        for side,s in ((-1,'L'),(1,'R')):
            add('serial_'+s,(0,-5.15,2.618),(side,-.07,.12),56,5,0,1.75,False,'sky')
            add('light_panel_'+s,(side*.86,.6,1.415),(side,.45,.06),34,1.5,0,1.78,False,'sky')
            add('close_panel_'+s,(side*.751,-3.588,1.533),(side,.53,.09),49,1.5,0,1.8,False,'rake')
            add('front_pad_'+s,(.435*side,2.237,2.033),(side,.53,.24),17,1.5,0,1.62,False,'rake')
            add('rear_pad_'+s,(.439*side,1.33,2.052),(side,-.66,.41),19,1.5,0,1.88,False,'sky')
            add('seal_cut_'+s,(.427*side,1.336,2.08),(side,.24,.44),21,1.5,2.6,1.82,False,'sky')
        for i,t in enumerate((0,12.5,15.98,18.25,21.,34.75,37.35,39.8,42,64,81.5,87.7,100.4)):
            add(f'keel_{i:02}',(0,.403,1.02),(.001,0,-1),89.5,5,t,1.85,True,'sky')
            add(f'fan_{i:02}',(0,4.124,1.017),(-.754,.143,-.581),49,3.26,t,1.81,True,'sky')
            add(f'whole_{i:02}',(0,0,1.48),(.05,.001,-1),57,15.7,t,1.81,True,'sky')
        for a in (0,22,47,78,105,142,172):
            ang=math.radians(a)
            add(f'dusk_{a:03}',(0,0,1.454),(math.sin(ang),math.cos(ang),.161),53,17.22,8.52+a*.012,.205,False,'sky')
    if group=='roots':
        for side,label in ((-1,'L'),(1,'R')):
            for k,elev in enumerate((-.12,-.04,0.,.04,.16)):
                add(f'root_{label}_{k}',(side*.88,.39,1.415),(side,.26,elev),36,2.75,0,1.73,
                    False,'rake' if k%2 else 'sky')
            add('root_plan_'+label,(side*1.16,-1.31,1.41),(side*.16,-.41,1.),44,3.85,0,1.72,False,'sky')
            add('footing_'+label,(side*1.88,-2.05,.11),(side,-.27,.064),35,5,0,1.65,False,'sky')
    if group=='apron':
        for n in ('front','flightline','stance','side','glance'):
            v=shots('register',old)['at_'+n]
            views['ramp_'+n]=dict(v,apron=True)
        for side,label in ((-1,'L'),(1,'R')):
            add('ramp_'+label,(0,-.56,1.43),(side,-1,.129),42,20,0,1.84,False,'day')
            views['ramp_'+label]['apron']=True
            add('ramp_wheel_'+label,(side*1.88,-2.05,.11),(side,-.27,.064),35,5,0,1.65,False,'sky')
            views['ramp_wheel_'+label]['apron']=True
    if group=='reflection':
        for j in range(9):
            u=(j-4)/4.
            add(f'field_{j}',(.0,1.989,1.88),(-.67,.27+u*.65,.067+.231*u),30,5,0,1.72,False,'day')
            add(f'shine_{j}',(.0,-1.899,1.88),(-.71+.54*u,-.53,.48+.23*u),47,5,0,1.66,False,'rake')
        for side,label in ((-1,'L'),(1,'R')):
            add('return_'+label,(.347*side,1.269,2.329),(side,-.13,.27),24,1.5,0,1.64,False,'sky')
            add('return_lift_'+label,(.35*side,.994,2.576),(side,-.47,.31),24,1.5,2.6,1.8,False,'day')
            add('reverse_'+label,(.100*side,3.714,.884),(-side,.185,-.24),36,1.5,16.1,1.9,True,'sky')
            add('casting_'+label,(side*1.785,-2.06,.39),(side,.57,-.11),31,1.5,40,1.72,True,'rake')
            add('detail_'+label,(side*1.774,-2.06,.38),(-side,.38,-.116),25,1.5,40,1.8,True,'rake')
    if group=='revisit':
        # Match the four cropped perspectives using landmarks in the
        # unmodified assembly. Retain full 16:9 frames as well as crops.
        add('detail_01',(-.4417,2.1795,2.0347),(-.76616,.59004,.25468),10.7472,1.513,0,1.68,False,'sky')
        add('detail_02',(-.4257,1.401,2.09725),(-.87384,.42367,.23855),77.59,.212,0,1.68,False,'sky')
        add('detail_03',(.1211,1.3721,2.2633),(.29023,.94811,.12981),71.15,.514,2.6,1.86,False,'sky')
        add('detail_04',(-.2074,2.357,1.9944),(-.51134,-.62803,.5866),33.008,2.934,0,1.79,False,'sky')
        add('panel_slope',(-.218,2.269,2.049),(-.617,-.573,.542),48.7,1.978,0,1.83,False,'sky')
        add('rail_rear',(-.4257,1.3969,2.0976),(-.85038,.49296,.18396),57.178,.2954,0,1.68,False,'sky')
        add('panel_bow',(-.232,2.283,2.03),(-.604,-.576,.55),21.12,4.799,0,1.79,False,'sky')
    if group=='proof':
        # Shot setup checks for the motion reel, including all cut boundaries.
        from cinema import camera_path,frames,sequence
        bank=frames()
        for a,b,c,l,r in sequence('walk'):
            for step in range(5):
                views[f'framing_{c}_{step}']=camera_path(c,step/4)
        for group_id in ('film','details'):
            for j,(a,b,c,l,r) in enumerate(sequence(group_id)):
                for tag,t in [('in',a),('out',b-.005)]:
                    views[f'check_{group_id}_{j:02}_{tag}']=dict(bank[c],t=t)
    if group=='fittings':
        # Track housing pose including roll and oleo extension.
        for name,aim,axis,t in [
                ('beam',(.5467938,-.0872811,1.0974851),(.0003856,.9981791,-.0603182),39.9),
                ('roll',(.553,-.0787376,.973837),(0,.9563049,-.2923713),9.5),
                ('idle',(.553,-.0798272,1.0082832),(0,.9566315,-.2913011),15.)]:
            add('axial_'+name,aim,axis,16,1.5,t,1.73,True,'sky')
        add('coupling',(-.303,-4.701,1.096),(-.225,.286,-1),17,1.5,6,1.95,True,'sky')
        add('pin_reverse',(.118,-4.707,.909),(.35,-1,-.545),25,1.5,0,1.92,False,'sky')
        add('pin_face',(.122,-4.693,.916),(.05,1,-.27),24,1.5,0,2.06,False,'sky')
        add('pipe_5m',(0,-7.155,1.32),(0,-1,.009),27,5,0,1.92,False,'sky')
        add('pipe_8m',(0,-7.155,1.32),(.17,-1,-.098),34,8,0,1.81,False,'day')
    if group=='aft_light':
        for j in range(9):
            a=math.radians((j-4)*9)
            add(f'collars_{j}',(0,-6.97,1.616),(math.sin(a),-math.cos(a),-.14+.045*j),
                25,5,6.+j*.5,1.76,True,'rake')
            add(f'shadow_{j}',(0,-6.86,1.554),(-math.sin(a),-math.cos(a),-.111),
                49,1.75,6.+j*.5,1.88,True,'sky')
    if group=='supplement':
        bank=shots('revisit',old)
        views['panel_bow_up']=dict(bank['panel_bow'],t=2.6)
        views['panel_raised']=dict(bank['detail_04'],t=2.6)
        views['shelf_shut']=dict(bank['detail_03'],t=0)
        for tag,t in [('park',0),('clear',16.14),('pass',18.16),('fold',20.35),
                      ('open',35.55),('seat',39.49),('dehike',77.72),
                      ('second',80.13),('drop',92.14),('released',101.16)]:
            add('keel_nose_'+tag,(0,4.765,.895),(.855,.185,-.546),47,1.62,t,1.87,True,'hangar')
        for s,l in ((-1,'L'),(1,'R')):
            for j,angle in enumerate((9,42,71,104)):
                theta=math.radians(angle)
                add(f'joint_{l}_{j}',(.528*s,.165,1.91),(s*math.sin(theta),math.cos(theta),.46),
                    24,1.5,0,1.79,False,'rake')
    if group=='lamp_shell':
        # Across the lip and directly up into both light pockets.
        for side,tag in ((1,'R'),(-1,'L')):
            for i,direction in enumerate(((.35*side,.85,-.5),(side,-.36,-.20),
                                         (.36*side,-.89,-.49),(-.65*side,.56,-.53),(.05,0,-1))):
                for k,t in (('stow',0),('rise',5.92),('taxi',7.),('beam',40.1)):
                    add(f'shell_{tag}_{i}_{k}',(.553*side,-.131,.998),direction,
                        21,1.5,t,1.78,True,'hangar')
    if group=='identity':
        for s,side in [(-1,'L'),(1,'R')]:
            for j,k in enumerate((-75,-45,0,45,75)):
                a=math.radians(k)
                add(f'type_{side}_{j}',(.433*s,3.692,1.447),(s*math.cos(a),math.sin(a),.081),
                    49,1.5,0,1.84,False,'sky')
            add('porthole_'+side,(.454*s,3.412,1.31),(s,.045,-.026),13,1.5,0,1.87,False,'sky')
        for k in ('profile_port_open','profile_starboard_open','profile_starboard_closed'):
            views[k]=shots('additional',old)[k]
        for k in ('numbers_L','numbers_R'):
            views[k]=shots('paint',old)[k]
    if group=='additional':
        import additional
        additional.cameras(add,views,old)
    if group=='charts':
        for source,keys in [
                ('compare','e3_open crown_open near_open'),
                ('study','aft_L_open aft_R_open'),
                ('surface_test','port_0 port_2 port_4 empennage_2'),
                ('shade','duct_L_0 duct_R_1'),
                ('lip','roll_L_2 roll_R_2'),
                ('paint','seats_L seats_R banking_roll oblique_flap sky_top_5 sky_aft_5 sky_face_5'),
                ('aerial','aerial_49'),
                ('register','at_aperture at_pipes_skin at_cases at_tail at_main at_gear at_glance at_bay_aft at_intake_axis at_liner'),
                ('roots','root_plan_L root_plan_R'),
                ('jet','outlet_split cans_split strake_R_open'),
                ('trucks','nose_R main_R'),
                ('mouth','brow_L_06 brow_R_45'),
                ('ends','arm_rise rolloff_press front_rib_lift'),
                ('wells','seam_shut cut_shut')]:
            bank=shots(source,old)
            for key in keys.split():
                views[key]=bank[key]
    if group=='shade':
        for side,label in ((-1,'L'),(1,'R')):
            for j,k in enumerate((0,4,8,14,21,29)):
                u=math.radians(k)
                add(f'duct_{label}_{j}',(side*.65,1.04,1.494),(side*math.sin(u),math.cos(u),-.018),
                    26,3.,7.8+j*.125,1.72,True,'hangar')
        views['bore_fill']=dict(shots('route')['bore'],rig='hangar')
    if group=='surface_test':
        from cinema import camera_path,SURFACE
        for key in SURFACE:
            for j in range(5):views[f'{key}_{j}']=camera_path(key,j/4.)
    if group=='lip':
        for side,label in ((-1,'L'),(1,'R')):
            for j,k in enumerate((-1.,1.,4.,8.,18.)):
                u=math.radians(k)
                add(f'roll_{label}_{j}',(.526*side,1.176,1.843),(side*math.sin(u),math.cos(u),.212),
                    18,1.5,0,1.72,False,'hangar')
    return views
