# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Local F-2 joint and material diagnostics. Each pose is relative to one seat.
These are maintenance angles. Operational lighting and the flight views are
kept in their own passes. The reflected bar crosses the horizontal heel
pan without changing exposure, sun, viewing direction or surface material.
"""
import math
import coverage_views

def angles(seat):
    # Eye-relative right, forward and up in millimetres. Separate
    # local inspection poses from the existing design-eye comparisons.
    return dict(
        portHeel=((-176,230,-684),(-176,554,-849),46),
        starHeel=((176,230,-684),(176,554,-849),46),
        knee=((-19,433,-722),(-219,831,-524),56),
        outerFoot=((114,282,-660),(268,765,-585),53),
        arch=((181,395,-506),(442,185,-419),52),
        innerLamp=((232,58,-437),(442,188,-381),38),
        outerLamp=((-227,354,-318),(-442,188,-398),46),
        fastener=((-185,32,-313),(-442,442,-316),44),
        cable=((256,-41,-388),(414,-139,-401),49),
        sleeve=((229,-186,-227),(415,-116,-363),54),
        wire=((320,93,-320),(409,-140,-406),47),
        saddle=((215,55,-362),(414,104,-221),53),
        manifold=((-333,-368,-60),(-202,-211,-172),47),
        gasBlock=(((-340,-240,-331),(-205,-178,-269),55) if seat else
                  ((-312,-327,-275),(-199,-201,-230),51)),
        panLine=((-182,181,-615),(-19,59,-726),65),
        shoulderLine=((-166,88,-439),(-62,-89,-593),59),
        plateEnd=((210,130,-371),(422,366,-301),48),
        switchFoot=((-193,171,-433),(-358,212,-490),44),
        mountPort=((-174,392,-43),(-31,667,-96) if seat else (-87,604,-11),58),
        breakerType=((298,-228,-288),(353,-226,-485),73),
        archRim=((267,323,-475),(440,197,-411),66),
        seamRake=((-247,251,-303),(-360,406,-486),52),
        thrust=((-169,590,-339),(-313,425,-459),42),
        rockers=((-159,469,-350),(-306,386,-389),39),
        radioEdge=((-63,511,-423),(-4,657,-463),36),
        cameraFoot=(((126,457,7),(12,666,-58),43) if seat else
                    ((121,362,28),(15,601,-40),43)),
        leadSeat=((-63,-442,-18),(7,-266,-86),43),
        socketEnd=((243,-255,-399),(386,-132,-353),46),
        phaseInk=((336,-182,-344),(336,-189,-483),72),
        pinBack=((160,330,-280),(383,285.5,-204),32),
        flapWindow=((-223 if seat else -258,476,-270 if seat else -154),
                    (-244 if seat else -288,692,-278 if seat else -160),23),
        gateSide=((-206 if seat else -375,485,-368 if seat else -446),
                  (-322 if seat else -328,669,-533 if seat else -537),46),
        pan=((0,307,-332),(0,32,-683),63),
        padEnd=((184,389,-377),(418,440,-249),54),
        crownEdge=((-152,381,-342),(-418,450,-263),51),
        forwardArch=((183,350,-424),(442,613 if seat else 616,-371),56),
        portArch=((-224,226,-401),(-441,445,-364),51),
        stay=((224,-122,-5),(386,-555,81 if seat else 150),79),
        drive=((-225,-222,-21),(-389,-574,66 if seat else 130),87),
        tdc=((-165,29,-306),(-364,199,-485),53),
        acq=((-208,363,-411),(-367,193,-492),51),
        edge=((-154,275,-314),(-387,478,-356),47),
        footNut=((204,471,-363),(385,557,-554),49),
        reducer=((208,330,-278),(356,602,-591),36),
        upper=((183,463,-377),(322,673,-541),49),
        ridge=((-170,347,-249),(-333,355,-403),48),
        paddles=((-236,592,-395),(-351,352,-408),52),
        contact=((-101,309,-523),(-96,1,-675),52),
        lumbar=((28,410,-181),(0,-97,-382),58),
        exit=((291,-61,-15),(166,-218,-85),63),
        hoses=((-302,20,-210),(-184,-176,-256),55),
        keeper=((-171,509,-393),(-278 if seat else -319,690,-356),22),
        latch=((-326,495,-234),(-245 if seat else -278,688,-356 if seat else -285),24),
        overValve=((193,577,-461),(352,599,-575),40),
        underSight=((196,399,-131),(25,681,-61),43),
        underBoss=((197,525,-503),(338,673,-546),44),
    )


def details(seat):
    # Opposing tangents and end views in each physical cockpit. A
    # maintenance lens outside the normal head volume establishes
    # installation and thickness. It never substitutes for either eye.
    result=dict(
        scopeBack=(((125,815,-22),(0,680,-60),48) if seat else
                   ((-96,869,49),(-30,655,-26),65)),
        readout=(((-125,315,-3),(0,670,-58),28) if seat else
                 ((-85,306,-72),(14,640,-48),49)),
        compassSide=(((91,318,-219),(127,680,-269),47) if seat else
                     ((-62,359,35),(144,554,66),35)),
        flare=(((-221,348,-410),(-221,666,-435),31) if seat else
               ((-160,183,-148),(-316,109,-495),21)),
        bat=(((-355,429,-363),(-222,666,-427),43) if seat else
             ((-311,37,-268),(-311,118,-492),41)),
        guardEnd=(((-85,534,-385),(-222,666,-425),52) if seat else
                  ((-116,88,-436),(-311,116,-483),44)),
        toePull=((0,408,-557),(0,604,-628),39),
        railSplit=((-422,216,-289),(-344,389,-416),59),
        insideSplit=((-139,476,-349),(-334,387,-409),61),
        releaseLow=((-194,482,-411 if seat else -346),(-244 if seat else -278,680,-363 if seat else -292),37),
        lining=((311,-291,-300),(411,-120,-342),52),
        trimFoot=((214,-227,-461),(432,-94,-300),56),
        post=((120,10,-18),(277,-238,-214),58),
        shellTop=((0,70,69),(0,-180,95),65),
        header=((-90,188,15),(-245,550,123) if seat else (-230,530,110),66),
        seatRail=((298,-183,-186),(151,-174,-271),72),
        clasp=((-115,269,-675),(0,42,-731),59),
        sideLamp=((299,348,-451),(441,214,-392),32),
        footRear=((-43,913,-779),(-166,755,-735),65),
        controlEnd=((242,328,-359),(350,436,-539 if seat else -572),46),
        wing=((-132,405,-609),(5,602,-575),57),
        reel=((238,206,-55),(93,-219,-133),46),
        rimUnder=((205,577,-585),(324,669,-489),39))
    for side,label in ((-1,'L'),(1,'R')):
        result['post'+label]=(((side*90,235,-58),(side*226,746,-111),33) if seat else
                               ((side*170,331,-107),(side*106,640,-91),29))
        result['strut'+label]=(((side*192,153,-104),(side*357,717,-171),41) if seat else
                                ((side*302,-94,-22),(side*367,-587,-105),52))
        result['boot'+label]=((side*170,120,-415),(side*18,260,-793),61)
    return result


def poses(seat,trial,tag):
    base={**angles(seat),**details(seat)}
    if tag=='inboard':
        # Fixed far bulkhead at RFU F = 1064 front or 1014 rear.
        # Peer across each well from behind the rudder horns. The
        # retained bridge and knee views establish their locations.
        y=1008 if seat else 1058
        x=278.51 if seat else 211.4
        r={}
        for side,label in ((-1,'left'),(1,'right')):
            for h,name in ((-263,'High'),(-518,'Mid'),(-806,'Low')):
                r[label+name]=((side*94,895,h+(-38 if h>-600 else 61)),(side*x,y,h),55)
        r.update(knee=angles(seat)['knee'],outerFoot=angles(seat)['outerFoot'],
                 palmEnd=((-139,298,-413),(-367,202,-475),44),
                 switchRow=((-236,262,-275),(-370,201,-472),58))
        return r
    if tag in ('closed','mid','raised'):
        # Both upper eyes of the forward four-bar. The rear hinge has its
        # own rigid rocker and follows an entirely different path.
        pilot=dict(closed=((-375,-665,155),(-393,-744,-27),55),
                   mid=((-215,-595,115),(-393,-635,287),57),
                   raised=((-215,-480,155),(-393,-495,347),55))
        back=dict(closed=((-202,-480,-110),(-392,-684,-206),52),
                  mid=((-203,-570,45),(-392,-781,-68),56),
                  raised=((-245,-530,43),(-392,-765,160),58))
        return {**base,'knuckle':(back if seat else pilot)[tag]}
    if trial or tag in ('firstStop','lastStop','centerStroke','flipTest'):
        return {**coverage_views.views(seat),**coverage_views.joins(seat),**base}
    return base


def plan(trial):
    if trial:
        return dict(bench='utility sleeve cable wire palm throttle paddles marks tuning camera slot release regulator tdc acq bracket web lap rearface back padEnd arch innerLamp hinge')
    stroke='regulator oxygen sleeve wire release keeper latch overValve starters flapWindow gateSide toePull bat guardEnd railSplit insideSplit releaseLow'
    return dict(bench=' '.join(poses(0,False,'bench')),firstStop=stroke,lastStop=stroke,centerStroke=stroke,
                flipTest='bat guardEnd',
                nextFlap='flapWindow',prevFlap='flapWindow',
                uplight='innerLamp outerLamp forwardArch portArch sideLamp postL postR',
                reflection='portHeel starHeel',crosslight='portHeel starHeel',
                sidelight='innerLamp outerLamp fastener crownEdge padEnd exit hoses arch sleeve ridge tdc acq lumbar contact pan saddle panLine manifold switchFoot archRim strutL strutR lining trimFoot shellTop controlEnd releaseLow wing',
                inboard=' '.join(poses(0,False,'inboard')),
                closed='stay drive knuckle',mid='stay drive knuckle',raised='stay drive knuckle')


def auxiliary(ue,rig,state,tag):
    # Start each independent set at its own rest. Open the protective
    # lids through the middle with the bat still on its first detent.
    # An additional open-lid pair tests each switch independently.
    stroke={'firstStop':0.,'lastStop':1.,'centerStroke':.5,'flipTest':1.}.get(tag)
    bat=1. if tag=='lastStop' else 0.
    angles={}
    for prefix,mount in (('flare_jettison',0.),('comm_nav_override',90.),('radar_recon_override',90.)):
        angles[prefix+'_guard']=mount-105.*(stroke or 0.)
        angles[prefix+'_sw']=mount+(17.-34.*bat if stroke is not None else 0.)
    if stroke is not None:
        for prefix,cid in (('','front_'),('Rear_','rear_')):
            for side,setting in (('l',stroke),('r',1.-stroke)):
                state['controls'][cid+'throttle_'+side]=setting
                angles[prefix+'ThrottleLever_'+side.upper()]=29.-58.*setting
    elif tag not in ('closed','mid','raised'):
        for prefix in ('front_','rear_'):
            for side in 'lr':
                state['controls'][prefix+'throttle_'+side]=.5
    for name,angle in angles.items():
        if 'ThrottleLever_' not in name:
            rig.cockpit[name].set_relative_rotation(ue.Rotator(roll=angle),False,True)
    state['aux_angles']={name:{'total_deg':a} for name,a in angles.items()}


def installed(rig,state):
    # This runs after all regular instrument and control bindings.
    for name,record in state['aux_angles'].items():
        r=math.radians(record['total_deg'])
        axis=rig.scene.position(rig.cockpit[name].get_up_vector())
        assert math.dist(axis,[-math.sin(r),0.,math.cos(r)])<.00001,(name,record,axis)
        record['axis']=axis


def diagnostic(ue,rig,state,tag,strokes):
    u={'firstStop':0.,'lastStop':1.,'centerStroke':.5}.get(tag,0.)
    # Separate from the hood states. The four fuel guards each rotate
    # through -105 degrees around local X under their 90 degree mounting.
    state['fuel_guards']={}
    for side in ('l','r'):
        for suffix in ('','_001'):
            name='fuel_shutoff_'+side+'_guard'+suffix
            obj=rig.cockpit[name]
            angle=90.-u*105.
            obj.set_relative_rotation(ue.Rotator(roll=angle),False,True)
            axis=rig.scene.position(obj.get_up_vector())
            r=math.radians(angle)
            assert math.dist(axis,[-math.sin(r),0.,math.cos(r)])<.00001,(name,angle,axis)
            state['fuel_guards'][name]={'opening':-105.*u,'axis':axis}
    # The five true drum faces are 72 degrees apart around the local
    # glTF X shaft. The normal AUTO registration stays at zero degrees.
    state['flap_drum']={}
    deg={'firstStop':-144.,'prevFlap':-72.,'nextFlap':72.,'lastStop':144.}.get(tag,0.)
    for name in ('flap_position_indicator','Rear_flap_position_indicator'):
        obj=rig.cockpit[name]
        obj.set_relative_rotation(ue.Rotator(roll=deg),False,True)
        axis=rig.scene.position(obj.get_up_vector())
        a=math.radians(deg)
        assert math.dist(axis,[-math.sin(a),0.,math.cos(a)])<.00001
        state['flap_drum'][name]={'angle':deg,'axis':axis}
    auxiliary(ue,rig,state,tag)
    state['pedal_delta_mm']={}
    state['starter_delta_mm']={}
    state['press_delta_mm']={}
    for name,(home,origin) in strokes.items():
        obj=rig.cockpit[name]
        if name.endswith('rudder_pedal_adjust'):
            # Ancillary sleeves run along glTF local +Y of the
            # 76-degree body. World F,R,U in cm, then report mm.
            r=math.radians(76.)
            obj.set_relative_location(home+ue.Vector(0,u*math.sin(r),u*math.cos(r)),False,True)
            delta=rig.scene.position(obj.get_world_location()-origin)
            assert math.dist(delta,[-u*math.sin(r),0.,u*math.cos(r)])<.0001,(name,delta)
            state['pedal_delta_mm'][name]=[round(v*10,4) for v in delta]
            continue
        starter=name.startswith('engine_start_')
        mm=u*(4. if name.endswith('ArrestingHook_Plunger') else 1.8)
        obj.set_relative_location(home+ue.Vector(0,-mm/10,0),False,True)
        delta=rig.scene.position(obj.get_world_location()-origin)
        assert math.dist(delta,[mm/10,0.,0.])<.0001,(name,delta)
        state['starter_delta_mm' if starter else 'press_delta_mm'][name]=[round(v*10,4) for v in delta]
    if tag in ('firstStop','lastStop','centerStroke','nextFlap','prevFlap','flipTest'):
        # Signed travel from switch_checks.regulators and trim_checks.lamp.
        # Apply local glTF X as roll beneath the parent interchange frame.
        u={'firstStop':0.,'lastStop':1.,'centerStroke':.5}.get(tag,0.)
        measured={}
        for prefix,station in (('','Front'),('Rear_','Rear')):
            axes={prefix+'oxygen_'+k+'_lever':(-8.5,deg) for k,deg in
                  (('emergency',44.),('supply',-36.),('diluter',-36.))}
            axes['UtilityLight_'+station]=(0.,46.)
            for name,(mount,span) in axes.items():
                obj=rig.cockpit[name]
                angle=mount+(u-.5)*span
                obj.set_relative_rotation(ue.Rotator(roll=angle),False,True)
                axis=rig.scene.position(obj.get_up_vector())
                a=math.radians(angle)
                gap=math.dist(axis,[-math.sin(a),0.,math.cos(a)])
                assert gap<.00001,(name,angle,gap)
                measured[name]={'total_deg':angle,'axis':axis}
        state.update(normalized_stroke=u,signed_motion=measured)
        key=rig.lights[2][0]
        state['fill']=(.74,-.42,.56)
        key.get_owner().set_actor_rotation(ue.MathLibrary.find_look_at_rotation(
            ue.Vector(*state['fill']),ue.Vector()),False)
        key.set_light_color(ue.LinearColor(1.,.986,.95,1.))
        key.set_specular_scale(1.)
        key.set_intensity(4.15)
        rig.lights[1][0].set_intensity(2.65)
        return
    if tag not in ('reflection','crosslight','sidelight','uplight','inboard'):
        return
    key=rig.lights[2][0]
    # World coordinates forward, right, up. Equal elevation for the heel
    # pair. Rotate above the contact patch to distinguish color from gloss.
    vector={'reflection':(324.,0.,165.), 'crosslight':(0.,324.,165.),'sidelight':(-35.,-63.,26.),'uplight':(-5.,-11.,-70.),'inboard':(-180.,-21.,-28.)}[tag]
    spec=1.0
    key.get_owner().set_actor_rotation(ue.MathLibrary.find_look_at_rotation(ue.Vector(*vector),ue.Vector()),False)
    key.set_light_color(ue.LinearColor(1.,.986,.95,1.))
    key.set_specular_scale(spec)
    key.set_intensity(2.65)
    rig.lights[1][0].set_intensity(1.95)
    state['inspection_fill']={'source':vector,'specular_scale':spec,'casts_shadows':False,
                              'direction':'Forward, right, up','intensity':2.65}
