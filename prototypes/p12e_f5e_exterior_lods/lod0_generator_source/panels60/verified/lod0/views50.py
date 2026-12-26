# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""P-12e. Matched single-seat controls, all lengths in metres. Same light on each aircraft."""
def group(tag,views,point):
    a={}
    def keep(g,names):
        v=views(g)
        for k in names.split():
            assert k in v,(k,g)
            a[k]=v[k]
    def shot(key,x,d,z,axis,r,lens,t=0,lamp=None,lum=None,light=1.75,rig='hangar'):
        v=point((x,7.3405-d,z),axis,r,lens,t,rig,light,True)
        if lamp:v.update(direction=lamp)
        if lum!=None:v.update(luma=lum)
        a[key]=v
    if tag in ('r4duct','r4air'):
        keep('mouth','lip_side_L lip_side_R lip_quarter_L lip_quarter_R lip_front_L lip_front_R lip_high_L lip_return_R')
        keep('orbit','at_plan root_plan_L root_plan_R')
        shot('waist',0,8.58,1.62,(0.00001,-.0001,1),10,32.5,0,(429,510,715))
        for side,j in [('L',-1),('R',1)]:
            shot('sweep_'+side,j*.71,8.44,1.63,(j*.54,1,.41),4.54,47,0,(j*568,630,285))
            shot('roof_'+side,j*.64,7.23,1.62,(j,0,.043),10,16,0,(j*264,826,168))
            shot('waist_'+side,j*.756,8.76,1.578,(j*.088,-.038,1),6,44,0,(j*835,-386,109))
            shot('outside_'+side,j*.82,8.9,1.629,(j*.28,-1,.203),4.4,37,0,(j*230,-802,293))
            shot('row_'+side,j*.778,9.64,1.399,(j,-.07,.077),1.5,21,0,(j*390,710,325),2.2)
            shot('wedge_'+side,j*.778,9.64,1.383,(j,.78,.094),1.5,18,0,(j*540,-740,326),.004)
    if tag=='r4roots':
        for side,j in [('L',-1),('R',1)]:
            for k,t in [('down',0.),('up',23.)]:
                for end,luma in [('pale',2.5),('dark',.004)]:
                    for v,direction in [('slot',(j,-.03,.075)),('rake',(j,1.36,.098))]:
                        shot('_'.join((v,side,k,end)),j*.778,9.625,1.391,direction,1.5,18,t,(j*428,732,288),luma)
    if tag=='r4deck':
        keep('nosecheck','plan_nose')
        shot('glass_plan',0,4.533,2.006,(.0001,1.e-4,1),3.7,37,0,(470,670,470))
        shot('glass_fore',0,4.52,2.03,(.12,1,.6),2.115,33,0,(250,845,162))
        shot('deck_join',0,4.228,1.959,(.0001,1.e-4,1),1.96,31,0,(-730,114,342))
        shot('forebody',0,3.846,1.791,(.09,1,.591),5,34,0,(603,328,443))
        shot('coaming',0,4.966,2.02,(0,-.742,1),2.55,28,2.6,(250,-673,460))
        for hand,j in [('L',-1),('R',1)]:
            shot('glass_oblique_'+hand,j*.15,4.503,2.065,(j*.63,1,.675),1.92,41,0,(j*706,265,372))
            shot('deck_cross_'+hand,j*.085,4.273,1.962,(j*.78,1,.275),1.5,32,0,(-j*421,736,282))
            shot('deck_outboard_'+hand,j*.376,4.625,1.941,(j*.921,.284,.578),1.86,47,0,(j*160,879,218))
            shot('corner_'+hand,j*.404,4.885,1.977,(j*.026,1,.093),1.5,20,0,(j*421,816,220),.005)
    if tag in ('r4rail','r4lift'):
        for hand,j in [('L',-1),('R',1)]:
            for t,state in [(0,'shut'),(1.2,'mid'),(2.6,'open')]:
                if (tag=='r4rail')!=(t==0):continue
                h=hand+'_'+state
                front=(j*695,436,201)
                low=(j*280,-830,128)
                shot('bow_'+h,j*.136,5.101,2.259,(j*.411,.919,1),1.7,37,t,front)
                shot('arch_'+h,j*.398,5.123,2.199,(j,0,.02),1.5,35,t,low,.005)
                shot('skirt_'+h,j*.268,6.223,2.315,(j,.208,.481),1.5,41,t,(j*843,-281,494))
                shot('spine_'+h,j*.304,6.256,2.239,(j,-.083,.06),1.5,31,t,low,.005)
                shot('along_'+h,j*.464,5.745,2.018,(j*.046,1,.127),1.74,24,t,front,.005)
                shot('ledge_'+h,j*.455,5.597,2.001,(j*.551,1,.362),1.5,39,t,low,.005)
                shot('sill_'+h,j*.43,5.786,2.038,(j,0,.042),3.22,41,t,(j*370,760,130))
                shot('rise_'+h,j*.453,6.292,2.046,(j*.298,-1,.323),1.75,36,t,low,.005)
                shot('heel_'+h,j*.418,6.22,2.011,(j*.436,.574,1),1.935,48,t,front,.005)
                shot('graze_'+h,j*.445,5.676,2.019,(j*.063,-1,.091),1.97,27,t,low,.005)
            if tag=='r4rail':
                shot('latch_'+hand,j*.455,5.076,1.973,(j*.77,-1,.33),1.5,28,0,(j*234,-790,331))
                shot('roofline_'+hand,j*.447,5.893,2.054,(j,.03,-.112),5.,36,0,(j*243,749,290))
    if tag=='r4move':
        keep('orbit','at_open front_pad_L front_pad_R near_open crown_open near_shut')
        shot('glass_vertical',0,4.692,2.037,(0,.001,1),4.62,33,0,(526,553,436))
        shot('long_deck',0,4.927,1.989,(.001,0,1),5.7,39,0,(286,-835,336))
        for t,state,d,z in [(0,'shut',5.924,2.469),(1.2,'mid',6.092,2.671),(2.6,'open',6.321,2.764)]:
            shot('crown_'+state+'_plan',0,d,z,(-.001,0,1),2.15,29,t,(568,385,390))
            shot('crown_'+state+'_high',0,d,z,(.127,-.132,1),1.895,34,t,(312,593,681))
            shot('crown_'+state+'_low',0,d,z,(-.375,1,.19),1.72,38,t,(-241,815,215),.004)
            shot('arc_'+state,0,d,z,(.01,1,.674),1.92,34,t,(575,-743,169),.004)
            shot('skylight_'+state,0,d,z,(0,.001,1),1.7,26,t,(524,518,435))
            shot('hoodpose_'+state,0,5.705,2.255,(1,-.012,.215),5.15,35,t,(512,645,224))
    if tag=='r4check':
        # Look behind the standby instrument, with and without the
        # obscuring rear-view mirror, then across its two lands.
        for name,ray,t in [('standoff',(-.41,-1.,-.174),1.34),('flush',(-.26,-1,.161),0.),
                            ('support',(-.98,-1.,-.181),2.6),('join',(-.41,1.,-.1),0.),
                            ('back',(-.31,1.,.204),1.28)]:
            shot('compass_'+name,.344,5.09,2.139,ray,.379,33.,t,(-378,-740,278))
        for h,j in [('L',-1),('R',1)]:
            shot('cove_'+h,j*.118,4.374,2.002,(j*.14,.113,1),1.5,15.,0,(j*763,212,412))
            shot('seal_'+h,j*.12,4.374,2.002,(j*.98,.85,.55),1.5,21.,0,(-j*315,431,712))
            shot('through_high_'+h,j*.337,5.19,2.156,(-j*.448,-1,.551),1.51,17.,0,(j*652,-746,296))
            shot('traverse_'+h,j*.287,13.08,1.913,(j*.37,.14,1.),1.69,37.,0,(j*352,830,243))
            shot('jacket_'+h,j*.224,13.115,1.911,(j*.96,-.406,.502),1.67,26.,0,(j*275,-723,417))
            shot('heel_back_'+h,j*.244,6.15,2.27,(j*.794,-.809,.254),3.257,39.,2.6,(j*427,-772,436))
    if tag=='r4pilot':
        # Fixed eye camera on the single-seat DesignEye_0 datum.
        shot('eye_seat',0,5.156,2.166,(0,-.494,.012),(.494**2+.012**2)**.5,91.,0,(262,642,456))
        shot('eye_gap',0,5.156,2.166,(0,-.494,.012),(.494**2+.012**2)**.5,91.,.62,(262,642,456))
        for hand,j in [('L',-1),('R',1)]:
            side=(j*626,-738,173)
            shot('eye_'+hand,j*.34,5.19,2.157,(-j*.34,-.46,.021),(.34**2+.46**2+.021**2)**.5,32.,0,side)
            shot('through_'+hand,j*.337,5.19,2.156,(-j*.684,-1,.513),1.47,19.8,0,side)
            shot('through_low_'+hand,j*.337,5.19,2.156,(-j*.88,-1,.164),1.51,20.7,0,(j*628,305,689))
            for t,state,d,z in [(0,'shut',5.18,2.155),(1.2,'mid',5.292,2.624),(2.6,'open',5.535,2.988)]:
                shot('mirror_'+hand+'_'+state,j*.34,d,z,(-j*.436,-1,.07 if t==0 else -.57),1.5,16,t,side)
                shot('mirror_bow_'+hand+'_'+state,j*.336,d,z,(-j*.74,-1,.163 if t==0 else -.332),1.5,28,t,(-j*542,690,471))
                shot('cup_'+hand+'_'+state,j*.35,d,z,(j*.323,1,.43),1.5,18,t,(j*298,775,270))
    if tag=='r4faces':
        for hand,j in [('L',-1),('R',1)]:
            side=(-j*306,-735,268)
            for t,state,d,z,tilt in [(0,'shut',5.189,2.157,.03),(1.2,'mid',5.298,2.626,-.319),(2.6,'open',5.542,2.994,-.72)]:
                # Stay inside the open aperture when looking at the front.
                shot('silver_'+hand+'_'+state,j*.335,d,z,(-j*.394,-1,tilt),.506,41.,t,side)
                shot('sight_'+hand+'_'+state,j*.335,d,z,(-j*.956,-1,tilt-.12),.558,36.,t,(j*411,713,575))
                shot('stay_'+hand+'_'+state,j*.352,d-.015,z,(-j*.686,1,-.137),.465,48.,t,(j*353,706,435))
            shot('opened_'+hand,j*.335,5.542,2.994,(-j*.92,-.73,-.415),1.5,21.,2.6,side)
            shot('front_on_'+hand,j*.340,5.189,2.157,(-j*.578,-1,.406),1.55,15.5,0,(j*314,614,587))
            shot('turned_'+hand,j*.336,5.189,2.157,(-j*.313,-1,.52),1.5,20,0,side)
    if tag=='r4lines':
        from angles10 import views as legacy
        dorsal=legacy('details')
        a.update({k:dorsal[k] for k in ('dorsal_L','dorsal_R')})
        keep('rootstrip','lowrow_L_key lowrow_R_key')
        for h,j in [('L',-1),('R',1)]:
            for l,step in [('fore',1),('aft',-1)]:
                sun=(j*287,step*813,196)
                side=(j*719,step*418,157)
                shot('cross_'+h+'_'+l,j*.144,12.011,1.985,(j,.12,.64),1.5,21,0,sun)
                shot('tangent_'+h+'_'+l,j*.143,12.003,1.98,(j*.227,step,.21),1.5,24,0,side)
                shot('fold_'+h+'_'+l,j*.196,10.197,2.008,(j*.557,step,.36),2.55,32,0,sun)
                shot('run_'+h+'_'+l,j*.252,9.04,2.019,(j,.22,.61),4.52,39,0,sun)
                shot('tailjoint_'+h+'_'+l,j*.208,12.691,1.963,(j*.636,step*.46,.89),2.78,39,0,sun)
                shot('bank_'+h+'_'+l,j*.672,11.366,1.615,(j,step*.273,.162),3.89,38,0,sun)
                shot('longeron_'+h+'_'+l,j*.714,10.194,1.531,(j,.36*step,.08),2.35,32,0,sun)
    if tag=='r4shoulder':
        for h,j in [('L',-1),('R',1)]:
            for l,step in [('fore',1),('aft',-1)]:
                sun=(j*356,step*789,204)
                shot('behind_'+h+'_'+l,j*.41,6.611,2.033,(j,step*.135,.246),1.65,39,0,sun)
                shot('datum_'+h+'_'+l,j*.362,7.195,2.045,(j,step*.42,.66),1.71,39,0,sun)
                shot('railside_'+h+'_'+l,j*.446,5.562,1.962,(j,step*.26,.16),3.28,34,0,sun)
                shot('leading_'+h+'_'+l,j*.37,4.391,1.885,(j,step*.767,.757),1.5,30,0,sun)
                shot('glare_'+h+'_'+l,j*.179,4.254,1.962,(j*.53,step*.69,.906),1.65,29,0,sun)
                shot('hatch_'+h+'_'+l,j*.696,7.264,1.703,(j*.797,step*.698,.65),1.51,39,0,sun)
                shot('rowline_'+h+'_'+l,j*.776,8.736,1.487,(j*.413,step,.12),1.75,38,0,sun)
                shot('across_'+h+'_'+l,j*.672,8.427,1.801,(j*.795,step*.159,.896),3.49,43,0,sun)
    if tag=='r4wing':
        from angles10 import views as legacy
        top=legacy('details')
        a.update({k:top[k] for k in ('top_L','top_R')})
        keep('w44','wing_plan clean_top')
        for h,j in [('L',-1),('R',1)]:
            # C08. Port light to the left. Survey and close-up at the
            # same shallow pitch from local vertical and the same roll.
            for mode,src in [('diffuse',(j*246,391,893)),('fore',(j*334,855,164)),('aft',(-j*334,-855,164))]:
                for r,key,x,d,fov in [(1.5,'15',1.958,9.415,79.5),(5.,'50',2.302,8.871,49.2)]:
                    name=h+key+'_'+mode
                    ray=(-j*.0068,-.096,1.)
                    shot('panels_'+name,j*x,d,1.399,ray,r,fov,0,src,.014)
                    shot('spar_'+name,j*2.126,9.553,1.407,(-j*.003,-.187,1.),r,44 if r<2 else 34.,0,src,.014)
                    shot('cuffcourse_'+name,j*1.742,8.949,1.401,(j*.08,-.32,1),r,45.2 if r<2 else 32.,0,src)
                    shot('flapjoint_'+name,j*1.844,9.911,1.383,(j*.54,-.441,.186),r,39 if r<2 else 26.,0,src)
                    shot('winglow_'+name,j*1.978,9.442,1.424,(j*.46,-.98,.207),r,43.8 if r<2 else 28.,0,src)
                    for label in ('panels','spar','cuffcourse','flapjoint','winglow'):
                        a[label+'_'+name]['diffuse']=mode=='diffuse'
            shot('fullwing_'+h,j*2.168,8.962,1.407,(-j*.003,-.08,1.),5.,45.,0,(j*395,750,346),.009)
            shot('metal_'+h,j*1.549,9.286,1.4,(j*.491,-.13,.168),1.5,19.,0,(-j*710,50,241),.009)
            shot('turnkey_'+h,j*1.186,8.27,1.418,(j*.251,-.526,.531),1.5,29.,0,(-j*465,732,294))
    if tag=='r4light':
        keep('signals',' '.join('cell_intake_'+h+'_'+label for h in 'LR' for label in ('off','nav','on','low')))
        for h,j in [('L',-1),('R',1)]:
            for label,t in [('off',0.),('nav',7.5)]:
                key=h+'_'+label
                shot('cap_'+key,j*.872,6.899,1.471,(j,.136,.042),1.5,17.8,t,(j*550,544,442))
                shot('nosecap_'+key,j*.876,6.84,1.473,(j*.748,1,.331),1.5,16.5,t,(j*429,798,244))
                shot('sidecap_'+key,j*.876,6.911,1.472,(j,.051,.263),1.5,16.8,t,(j*324,-670,562))
                shot('tailcap_'+key,j*.87,6.903,1.47,(j*.69,-1,.354),1.5,14.1,t,(j*560,698,384))
                shot('glint_'+key,j*.88,6.896,1.472,(j,.031,.127),1.5,19.,t,(j*931,184,92))
                shot('gasket_'+key,j*.873,6.882,1.466,(j*.31,1,.077),1.5,11.9,t,(j*393,-490,674))
                shot('seat_'+key,j*.867,6.876,1.479,(j*.19,-.24,1),1.5,19.,t,(j*506,589,401))
                shot('lightcontext_'+key,j*.825,6.94,1.567,(j*.779,.24,.336),5.,26,t,(j*294,-521,673))
    if tag=='r4main':
        keep('orbit','ramp_stance ramp_front ramp_glance ramp_L ramp_R ramp_eye_21_down ramp_eye_90_up at_underside at_clean at_gear at_bank at_deflected at_seal_right sky_top_8 rake_tarmac_5 sky_tarmac_5 at_pipes_skin')
        keep('nosecheck','profile_R profile_L quarter_L quarter_R front_high oblique_L oblique_R gun_closed_L gun_closed_R front_close')
        keep('shark','chin_L chin_R chine_L chine_R')
        for h,j in [('L',-1),('R',1)]:
            shot('outline_'+h,j*.48,6.54,1.786,(j,.001,.065),12.6,27,0,(j*721,402,463))
            shot('rolled_'+h,j*.477,6.91,1.922,(j*.521,1,.367),7.8,36,0,(j*493,-565,453))
            shot('banking_'+h,j*.42,8.292,1.568,(j*.37,-.72,.621),8.9,34,25.,(j*440,815,287))
            shot('standing_'+h,0,7.786,1.752,(j*.619,1,.253),19.7,43,0,(j*540,491,772),rig='hangar',light=1.72)
            for x,t in [('up',23.),('down',0.),('working',18.8)]:
                shot('well_'+h+'_'+x,j*.919,9.242,1.283,(j*.117,-.311,-1.),4.34,46,t,(j*340,-386,-581))
                shot('bay_'+h+'_'+x,j*1.194,9.107,1.203,(j*.478,.91,-.36),4.146,37,t,(j*308,513,-612))
                shot('riser_'+h+'_'+x,j*.754,9.613,1.438,(j,.08,.162),2.116,36,t,(j*385,-652,399))
            shot('intake_doors_'+h,j*.74,10.956,1.531,(j,.17,.113),2.836,40,7.5,(j*376,742,210))
            shot('porthole_'+h,j*.687,10.343,1.651,(j,-.316,.16),1.746,38,0.,(j*321,749,237))
        shot('apron_plan',0,7.89,1.553,(-.00001,.004,1.),17.8,42.,0.,(875,380,540))
        shot('overhead',0,6.308,1.561,(.001,0,1.),9.42,36.,0.,(806,-280,543))
    if tag=='r4edge':
        keep('r4main','ramp_glance ramp_eye_21_down rolled_L rolled_R quarter_L quarter_R')
        keep('r4deck','glass_oblique_L glass_oblique_R deck_outboard_L deck_outboard_R corner_L corner_R')
        keep('r4rail','graze_L_shut graze_R_shut latch_L latch_R')
        keep('r4duct','lip_side_L lip_side_R lip_quarter_L lip_quarter_R lip_high_L lip_return_R')
        keep('r4shoulder','glare_L_fore glare_R_aft')
    if tag=='r4retain':
        keep('r4main','ramp_stance ramp_front ramp_glance ramp_eye_21_down at_clean at_gear at_bank at_deflected at_pipes_skin at_underside quarter_L quarter_R front_close standing_L standing_R apron_plan')
        keep('r4deck','glass_plan forebody glass_oblique_L glass_oblique_R deck_outboard_L deck_outboard_R')
        keep('r4faces','silver_L_shut silver_R_shut silver_L_open silver_R_open')
        keep('r4duct','lip_side_L lip_side_R lip_high_L lip_return_R waist')
        keep('r4wing','top_L top_R panels_L15_fore panels_R15_aft spar_L15_diffuse spar_R15_diffuse')
        keep('r4roots','slot_L_down_pale slot_R_down_pale slot_L_up_pale slot_R_up_pale')
        for side in 'LR':
            keep('r4main',' '.join(x+'_'+side+'_'+y for x in ('well','riser','bay') for y in ('down','working','up')))
            keep('r4main','intake_doors_'+side)
    if tag=='r4clear':
        keep('r4deck','glass_plan deck_outboard_R')
        keep('r4move','crown_shut_plan crown_open_high')
        keep('r4pilot','through_L eye_seat eye_R')
        keep('r4faces','silver_L_shut silver_R_open')
        keep('r4rail','latch_R')
        keep('r4duct','waist lip_quarter_L')
        keep('r4light','cell_intake_L_off cell_intake_R_off')
        keep('r4lines','cross_L_fore')
    assert a,tag
    return a
