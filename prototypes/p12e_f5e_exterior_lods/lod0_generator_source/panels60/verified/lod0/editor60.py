# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Import an exact aircraft with the production inspection rig."""
import os,sys,json
from pathlib import Path
sys.dont_write_bytecode=True
home=Path(__file__).resolve().parent
root=Path(os.environ['F49_ROOT'])
src=root/'prototypes/p12d_exterior_refinement/v10'
task=root/'prototypes/p12e_f5e_exterior_lods'
work=task/'_renders/l0r7'
sys.path[:0]=[str(home),str(src)]
case=os.environ['F49_TAG']
master=src/'_renders/review-00cfd15685/F5E-Director-v10'
import inspect10 as kit
from angles10 import point,prior,views as stock,intake
import sweep49
sweep49.install(kit.rig)
def views(group):
    if group.startswith('E60'):
        from views60 import select
        return select(group,views)
    if group.startswith('E59'):
        from views59 import select
        return select(group,views)
    if group.startswith('E58'):
        from views58 import select
        return select(group,views)
    if group.startswith('E57'):
        from views57 import select
        return select(group,views)
    if group.startswith('E'):
        from views52 import select
        return select(group,views)
    if 'D0' in group or group.endswith('D'):
        from views51 import select
        return select(group)
    if group.startswith('r4'):
        import views50
        return views50.group(group,views,point)
    if group in sweep49.movies:return sweep49.film(group)
    a={}
    if group=='preview':
        from views49 import detail
        return {k:v for cat in ['joints','orbit'] for k,v in detail(cat).items()
                if k.startswith(('bow_', 'heel_', 'near_', 'at_seal_', 'at_open','front_pad_','crown_open'))}
    if group=='hoodcycle':
        for hand,j in [('L',-1),('R',1)]:
            for i,(t,y,z) in enumerate([(0,1.78,2.2),(1.2,1.61,2.411),(2.6,1.42,2.516)]):
                for r,f,mark in [(1.5,66,'15'),(5.,29,'50')]:
                    for tone,lum in [('white',2.5),('black',.004)]:
                        a[f'hood_{hand}{mark}_{tone}_{i}']=dict(point((j*.382,y,z),(j,-.095,.018),r,f,t,'hangar',1.75,True),luma=lum,direction=(j*490,686,558))
                a[f'hood_high_{hand}_{i}']=dict(point((j*.21,y,z),(j*.74,-.82,.53),1.87,56,t,'sky',1.75,True),direction=(j*450,-563,594))
        return a
    if group=='rootstrip':
        for hand,j in [('L',-1),('R',1)]:
            for key,x,d,z,dx,dy,dz,r,f,t in (
                ('wingband',.79,9.57,1.643,1,.04,.013,5,40,0),
                ('lowrow',.79,9.798,1.609,1,-.047,.075,1.5,57,0),
                ('sparrow',.808,8.473,1.587,1,.071,.124,1.5,54,0),
                ('lightseat',.554,7.478,1.061,-.208,-.008,-1,1.5,23,0),
                ('lightlip',.576,7.486,1.063,.51,.68,-.56,1.5,28,0),
                ('belowroot',.876,7.427,1.264,.036,-.028,-1,1.5,26,0),
                ('baygrazing',.974,8.893,1.152,.335,-.81,-.62,1.5,57,23),
                ('longcap',.233,2.27,1.499,1,.041,.072,5,16,0),
                ('longtail',.577,13.849,1.601,1,-.019,.031,5,19,0),
                ('lidbase',.096,14.21,2.037,.546,-1,.074,1.5,34,0),
                ('hingeedge',.211,2.596,1.637,1,-.436,.322,1.5,39,0)):
                for tag,lamp in [('key',1),('back',-1)]:
                    if tag=='back' and key not in ('wingband','lowrow','lightseat','baygrazing','hingeedge'):continue
                    a[f'{key}_{hand}_{tag}']=dict(point((j*x,7.3405-d,z),(j*dx,dy,dz),r,f,t,'hangar',1.75,True),
                           direction=(j*301,lamp*875,383 if dz>-.4 else -492))
        return a
    if group=='landmarks':
        for hand,j in [('L',-1),('R',1)]:
            for key,x,d,z,dx,dy,dz,f in (
                ('silldoor',.471,5.952 if j<0 else 5.443,1.755 if j<0 else 1.673,1.,.18,.195,18),
                ('shoulder',.743,8.854,1.748,1.,.021,.315,46),
                ('gunpress',.279,2.649,1.562,1.,.31,.787,29),
                ('meet',.421,2.963,1.424,1.,.041,.164,24),
                ('platesquare',.457,3.946,1.464,1.,.012,.015,29)):
                for tag,lamp in [('key',1),('back',-1)]:
                    a[f'{key}_{hand}_{tag}']=dict(point((j*x,7.3405-d,z),(j*dx,dy,dz),1.5,f,0,'hangar',1.75,True),
                           direction=(j*299,824*lamp,407))
        return a
    if group=='closeout':
        for hand,j in [('L',-1),('R',1)]:
            for key,x,d,z,dx,dy,dz,r,f,t in (
                ('broadside',.384,5.668,2.218,1,0,0,8,12.5,0),
                ('skirt',.15,5.991,2.342,.74,-.94,.28,2.63,48,2.6),
                ('skirtmid',.15,5.965,2.31,.71,-.94,.21,2.63,48,1.2),
                ('lockline',.37,3.591,1.517,1,0,.016,5,25,0),
                ('doorfeet',.41,3.567,1.512,1,.112,.24,1.5,57,0),
                ('rescueall',.43,4.864,1.67,1,-.09,.048,1.5,40,0),
                ('guncourse',.32,3.084,1.47,1,.21,.375,5,40,0),
                ('transition',.44,6.53,1.142,.24,-.47,-1,1.5,40,0),
                ('underramp',.833,8.915,1.158,.11,-.83,-.64,1.5,39,0),
                ('fairing',.782,8.929,1.136,.12,.34,-1,1.5,37,0),
                ('rivetmeet',2.063,9.786,1.312,.041,.0001,-1,1.5,26,0),
                ('tipmount',3.666,9.784,1.32,.112,-.023,-1,1.5,32,0),
                ('pressure',.743,10.312,1.61,1,-.499,.277,1.87,67,0),
                ('courses',.763,10.65,1.578,1,.125,.251,5,44,0),
                ('jacket',.538,13.985,1.545,1,-.753,.06,1.5,37,0),
                ('trailpod',.085,13.796,2.061,.856,-1,.214,1.5,33,0)):
                for tag,lamp in [('key',1),('back',-1)]:
                    if tag=='back' and key in ('guncourse','broadside','skirtmid','courses','tipmount'):continue
                    a[f'{key}_{hand}_{tag}']=dict(point((j*x,7.3405-d,z),(j*dx,dy,dz),r,f,t,'hangar',1.75,True),
                            direction=(j*(402 if dz>-.4 else -636*lamp),lamp*779,374 if dz>-.4 else -514))
        return a
    if group=='recheck':
        a.update(views('closeout'))
        for cat in ('mouth','hoodcycle','litchecks','detailproof','finishproof','preview','orbit'):
            a.update({k:v for k,v in views(cat).items() if k.startswith(('lowerlip_','lip_bottom_', 'lip_side_', 'lip_low_', 'lip_front_',
                'seal_', 'hood_L15_white', 'hood_R15_black', 'hood_high_', 'at_seal_right', 'at_open', 'front_pad_', 'bay_',
                'at_underside', 'floor','hot_', 'body_', 'tailface_', 'trail_L_2_', 'hinges_R_1_', 'catch_', 'apron_','at_pipes_skin'))})
        return a
    if group=='detailproof':
        for hand,j in [('L',-1),('R',1)]:
            for name,x,d,z,ray,f in [
                 ('plateau',.461,3.951,1.428,(1.,.14,.18),26),
                 ('static',.467,3.929,1.319,(.62,.83,.23),14),
                 ('fastline',.376,2.399,1.376,(1.,.13,.28),46),
                 ('forwardlap',.412,3.426,1.417,(1.,.033,.24),47),
                 ('underlap',.36,2.952,1.212,(1.,-.16,-.44),69),
                 ('paint',.462,4.836,1.712,(1.,.038,.109),24),
                 ('cross',1.232,8.302,1.381,(.097,.06,1.),27),
                 ('buckle',1.053,7.85,1.208,(.13,.061,-1.),52),
                 ('check',.733,11.98,1.51,(1.,.13,.135),21),
                 ('bearing',.644,13.144,1.499,(1.,.075,.28),30),
                 ('body',.714,11.63,1.674,(1.,-.37,.18),55),
                 ('keel',.522,11.585,1.081,(.148,-.31,-1.),46),
                 ('podline',.079,13.432,2.021,(1.,.241,.155),27),
                 ('lowerlip',.465,6.47,1.125,(.26,.51,-1.),36)]:
                for sign,tone in [(1,'sun'),(-1,'shade')]:
                    dx,dy,dz=ray
                    a[f'{name}_{hand}_{tone}']=dict(point((j*x,7.3405-d,z),(j*dx,dy,dz),1.5,f,0,'hangar',1.75,True),
                                direction=(j*(308 if dx>.34 else -714*sign),sign*836,(250 if dz>=0 else -318)))
                if name in ('cross','fastline','check','bearing','paint','body','keel','buckle','lowerlip'):
                    a[f'{name}_{hand}_5m']=dict(point((j*x,7.3405-d,z),(j*dx,dy,dz),5.,33,0,'sky',1.75,True),
                                       direction=(j*527,637,(486 if dz>=0 else -417)))
        return a
    if group=='finishproof':
        for hand,j in [('L',-1),('R',1)]:
            for name,x,d,z,ray,f,poses in [
                 ('keelplate',.46,12.91,1.17,(.09,.32,-1.),27,[0,41.65]),
                 ('keelrun',.41,12.13,1.1,(.158,.13,-1.),80,[0,40.,41.65]),
                 ('keellap',.657,11.28,1.084,(.47,-.014,-1.),28,[0]),
                 ('wedge',.48,12.881,1.919,(.58,-.35,.93),49,[0]),
                 ('pitch',.645,13.02,1.47,(1.,.52,.259),57,[0,22.92,25.12,26.3]),
                 ('stabs',1.088,13.1,1.443,(.48,.57,.87),60,[0,22.92,25.12]),
                 ('cuff',.963,7.606,1.193,(.148,.44,-1.),48,[0,27.5,29]),
                 ('rootland',1.118,7.943,1.389,(.17,.19,1.),37,[0]),
                 ('upper',1.453,8.615,1.373,(.117,.182,1.),66,[0,27.5,29]),
                 ('edge',1.77,10.,1.36,(.152,-.292,1.),54,[0,28.,29]),
                 ('trail',1.767,10.038,1.301,(.235,-.378,-1.),61,[0,28.,29]),
                 ('hinges',2.433,9.892,1.342,(.08,-.106,-1.),64,[0,28.,29]),
                 ('tipwing',3.615,9.917,1.342,(.145,-.22,.89),51,[0,29])]:
                for i,t in enumerate(poses):
                    dx,dy,dz=ray
                    for sign,tone in ([(1,'sun'),(-1,'shade')] if i==0 else [(1,'sun')]):
                        a[f'{name}_{hand}_{i}_{tone}']=dict(point((j*x,7.3405-d,z),(j*dx,dy,dz),1.5,f,t,'hangar',1.75,True),
                            direction=(j*(409 if dx>.35 else -643*sign),730*sign,365 if dz>0 else -367))
        return a
    if group=='wearcheck':
        for cat in ('joints','litchecks','detailproof','orbit','surround','finishproof','travel','mouth'):
            a.update({k:v for k,v in views(cat).items() if k.startswith((
                'plate_L_1.5_','plate_R_1.5_', 'open_L_', 'open_R_', 'stabs_','pitch_', 'keelplate_','keelrun_', 'keellap_',
                'wedge_', 'body_','fastline_','forwardlap_', 'plates_', 'check_','stencil_','at_underside','at_plan',
                'wellskin_','bay_', 'trail_', 'hinges_', 'lowerlip_', 'apron_', 'floor', 'lip_bottom_', 'lip_return_',
                'bow_R15','bow_L15','at_seal_right','front_pad_L', 'hatch_', 'heel_', 'at_pipes_skin','hot_','at_vanes'))})
        return a
    if group=='wingcheck':
        for cat in ('litchecks','detailproof','joints','orbit','finishproof'):
            a.update({k:v for k,v in views(cat).items() if k.startswith(('cross_', 'buckle_', 'flaplap_', 'walk_', 'flap_', 'step_rake_', 'root_plan_',
                   'cuff_', 'rootland_', 'upper_', 'edge_', 'trail_', 'hinges_', 'tipwing_'))})
        return a
    if group=='tailcheck':
        for cat in ('litchecks','detailproof','joints','travel','orbit'):
            a.update({k:v for k,v in views(cat).items() if k.startswith(('check_','bearing_','keel_','hatch_','aft_','body_',
                   'fastline_','hot_','elevator','at_underside','at_pipes_skin','at_tail','at_plan'))})
        return a
    if group=='paintcheck':
        for cat in ('litchecks','detailproof','closeout'):
            a.update({k:v for k,v in views(cat).items() if k.startswith(('paint_', 'stencil_', 'rescueall_'))})
        return a
    if group=='surfacecheck':
        for cat in ('litchecks','detailproof','joints','surround','receivers'):
            a.update({k:v for k,v in views(cat).items() if k.startswith(('catch_','fastener_','trough_','fastline_','forwardlap_',
                     'underlap_','plates_','nose_L','nose_R','static_','plateau_','cross_','seal_R','cheek_quarter_','plate_L_1.5','open_R_'))})
        return a
    if group=='devices':
        from views49 import detail
        a=detail('receivers')
        a.update(prior('at_pipes_skin at_tail at_underside'))
        a.update({k:v for k,v in views('litchecks').items() if k.startswith(('tailface_','pod_','config_'))})
        return a
    if group=='lockcheck':
        return {k:v for cat in ['litchecks','preview'] for k,v in views(cat).items()
                if k.startswith(('fastener_', 'catch_', 'heel_', 'at_seal_', 'front_pad_', 'seal_'))}
    if group=='litchecks':
        for hand,j in [('L',-1),('R',1)]:
            for tone,ym in [('sun',1),('return',-1)]:
                for name,x,d,z,el,fore,f in [
                    ('apron',.29,6.58,1.105,-1,.42,41),
                    ('wellskin',1.46,8.995,1.177,-.86,.32,40),
                    ('fastener',.42,3.962,1.544,.12,.18,25),
                    ('catch',.43,4.025,1.709,.41,-.19,27),
                    ('trough',.3,2.657,1.53,.71,-.27,47),
                    ('seal',.438,5.945,2.149,.15,-.51,28),
                    ('stencil',.47,4.841,1.73,.29,-.41,31),
                    ('config',.32,2.04,1.25,-.16,.74,29),
                    ('tailface',.63,14.195,1.65,.16,-2.87,17),
                    ('hatch',.715,12.94,1.682,.59,-.31,38),
                    ('flaplap',1.33,7.9,1.368,-1,.22,48),
                    ('walk',1.804,9.20,1.45,1,.21,52)]:
                    back=1. if abs(el)!=1 else .19
                    a[f'{name}_{hand}_{tone}']=dict(point((j*x,7.3405-d,z),(j*back,fore,el),1.5,f,0,'hangar',1.75,True),
                           direction=(j*(830 if abs(el)==1 else 334)*(-ym if abs(el)==1 else 1),ym*863,325 if el>-.5 else -275))
            for i,t in enumerate([0,47.8,48.85,53.65]):
                a[f'pod_{hand}_{i}']=dict(point((j*.06,-6.438,2.017),(j,-.19,.031),1.5,46,t,'hangar',1.75,True),
                    luma=2.3,direction=(j*512,703,208))
            for i,t in enumerate([0,18.92,23,40.3,118]):
                a[f'bay_{hand}_{i}']=dict(point((j*1.26,-2.031,1.177),(j*.35,.72,-.83),2.56,54,t,'hangar',1.75,True),direction=(j*242,812,-435))
        a['floor']=dict(point((0,.658,1.129),(.0001,.0001,-1),1.5,62,0,'hangar',1.75,True),direction=(-288,926,-410))
        return a
    if group=='inletcheck':
        from views49 import detail
        return {k:v for cat in ['mouth','joints','orbit'] for k,v in detail(cat).items()
                if k.startswith(('lip_','return_', 'front_pad_', 'heel_','bow_', 'at_seal_', 'at_open', 'near_shut'))}
    if group=='first':
        return prior('ramp_stance ramp_front ramp_glance ramp_eye_21_down at_open at_underside at_plan at_pipes_skin at_clean')
    if group=='surround':
        for side,j in [('L',-1),('R',1)]:
            for dist,fov in ((1.5,34),(5,23)):
                for i,light in enumerate([(-j*150,910,340),(j*210,-950,100),(j*680,70,710)]):
                    k=f'plate_{side}_{dist}_{i}'
                    a[k]=dict(point((j*.233,5.04,1.46),(j,.52,.86),dist,fov,0,'hangar',1.84,True),direction=light)
                a[f'open_{side}_{dist}']=dict(stock('details')['gun_'+side],range_m=dist)
                if dist==5:a[f'open_{side}_{dist}']=point((.29*j,4.739,1.55),(j,.73,.42),5,27,21.6,'hangar',1.75,True)
        return a
    from views49 import detail
    a=detail(group)
    return a or stock(group)
kit.views=views
if any(g.startswith(('E','r4')) for g in os.environ['F5_GROUPS'].split(',')) or set(os.environ['F5_GROUPS'].split(',')) & {'backdrops','hoodcycle','litchecks','devices','recheck'}:
    import screen49
    screen49.install(kit.rig)
kit.work=lambda tag:master if case=='v10' else (home/'temp'/case if (home/'temp'/case).exists() else work/case)
if case=='plate':
    kit.NEW=[kit.NEW[0],str(master/kit.NEW[1]),str(master/kit.NEW[2])]
import projection10
projection10.install=lambda *args:lambda t:'no lens overrides'


if case not in ('v10','plate'):
    from assembly49 import inspect
    scratch=home/'temp' if home.parent!=task else work/'scratch_lod0'
    if case=='unprinted':scratch=scratch/'no-legend'
    if case.startswith('metal'):
        scratch=task/'_renders/l0r7/metal59/verified/lod0/temp'
        assert json.loads((scratch/'identities.json').read_bytes())['f5e_exterior_lod0.glb']=='c53466429bb829a2b6d19db86b04bfa417ac5bcef67706bad270af4c98911caf'
        case=case[5:] or 'batch'
    if case.startswith('fixed'):
        scratch=task/'_renders/l0r7/clean/lod0/temp'
        assert json.loads((scratch/'identities.json').read_bytes())['f5e_exterior_lod0.glb']=='15ee75b1f22fccaa5eb54bd5381111689bcac3e14f27c6fde9ffb739ca0c5ffb'
        case=case[5:] or 'batch'
    if case.startswith('keep'):
        scratch=task/'_renders/l0r6d/review-72fbe1625439-d02b0e50db'
        assert json.loads((scratch/'identities.json').read_bytes())['f5e_exterior_lod0.glb']=='72fbe1625439a86495224fc50aab411276c55f8c95111b888fb74c12c5255a23'
        case=case[4:] or 'batch'
    if case.startswith('last'):
        scratch=task/'_renders/l0r6c/review-0666caf60838-5c961d136c'
        assert json.loads((scratch/'identities.json').read_bytes())['f5e_exterior_lod0.glb']=='0666caf60838439dc2d6ad47012f86d8a1bfb9d589ffaff7a0095542be829083'
        case=case[4:] or 'batch'
    if case=='middle':
        scratch=task/'_renders/l0r6/review-258cbfc11a22-44ffd13ea8'
        assert json.loads((scratch/'identities.json').read_bytes())['f5e_exterior_lod0.glb']=='258cbfc11a22c99025aac186ddd7f4f5fb6f3a8c37701bbe5ec8f311c745917f'
        case='batch'
    if case.startswith('before'):
        scratch=task/'_renders/l0r5/review-ed0a8a648e65-1cf2379d4c'
        assert json.loads((scratch/'identities.json').read_bytes())['f5e_exterior_lod0.glb']=='ed0a8a648e65280ef6f92c64bb5d111e025c1612b088960ef26cc9192990055f'
        case=case[6:] or 'batch'
    kit.rig.iterator=inspect(kit.rig,case,scratch,views)
