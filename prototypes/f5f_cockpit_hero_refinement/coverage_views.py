# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Supplemental UE inspections. RFU mm relative to each physical design eye."""
from pathlib import Path
import sys
import math

R4='d0696665ac24be27fffdd0f5ce0468b2f5f05a5c825df06079caf979cac5761b'

def views(seat):
    return dict(
        uhf=((-45,310,-279),(0,662,-456),41),
        pedestal=((146,369,-364),(0,655,-494),51),
        oxygen=((219,378,-310),(355,561,-582),45),
        regulator=((297,463,-286),(353,602,-596),40),
        caution=((185,309,-253),(351,529,-582),47),
        panels=((184,198,-335),(368,396,-536),59),
        lamps=((138,299,-121),(244,684,-378),57),
        gear=((-202,356,-161),(-319,684,-311),42),
        hook=((-129,472,-207),(-244 if seat else -278,684,-226 if seat else -285),24),
        starters=((-245,380,-403),(-337,668,-519),44),
        shutoff=((-175,449,-517),(-351,668,-547),44),
        weapons=((-145,335,-337),(-222,670,-466),51),
        acquisition=((-131,311,-294),(-361,198,-494),47),
        marks=((-190,482,-293),(-343,374,-429),49),
        aero=((-171,118,-60),(-397,392,-208),55),
        pin=((126,113,-77),(390,310,-201),54),
        utility=((149,51,-153),(389,-142,-343),51),
        aftdeck=((-89,23,-27),(-284,-268,-212),54),
        leftgrip=((-116,352,-368),(-220,168,-656),46),
        frame=((0,130,-90),(0,539,126),69),
        overhead=((76,-450,66),(0,-817,278),89),
        link=((182,29,55),(221,-293,-72),63),
        cushion=((81,410,-158),(0,99,-603),61),
        back=((-327,15,64),(-95,-298,-89),69),
        sideplate=((349,82,-40),(111,-169,-87),54),
        rearface=((228,-389,62),(0,-194,-76),72),
        underside=((158,190,-382),(419,440,-267),57),
        chin=((-95,244,-213),(-383,612,-603),56),
        slot=((-76,282,80),(0,600,-54),41),
        camera=((137,308,25),(27,620,-56),41),
        cell=((-160,333,-41),(-74,624,-38),41),
        index=((-91,271,-111),(-102,618,-21),30),
        glove=((71,244,-314),(58,675,-500),43),
        heelSheen=((38,144,-525),(2,508,-843),61),
        hinge=((318,-139,88),(145,-399,-174),70),
        hatches=((92,214,-48),(301,488,153),86),
        tandem=((234,-215,-41),(371,-482,-74),62) if not seat else ((289,-112,-102),(367,-329,-137),58),
        mount=((-169,473,78),(-70,629,-28),38),
        railEnd=((152,147,-223),(410,-90,-467),52),
        panelEdge=((264,393,-191),(418,573,-322),65),
        crown=((-105,75,-152),(-328,355,-149),62),
    )


def joins(seat):
    # Second physical origins for bearings and contact points, plus
    # reachable views of the near canopy side plates and harness.
    return dict(
        sillR=((81,-10,-105),(422,2,-211),92),
        sillL=((-81,-10,-105),(-422,2,-211),92),
        crownPad=((76,201,22),(0,-162,-48),69),
        shoulder=((-60,165,-242),(0,-160,-310),86),
        web=((181,118,-413),(81,-45,-551),75),
        lap=((112,261,-636),(-17,59,-704),59),
        toeL=((-59,420,-571),(-163,802,-772),44),
        toeR=((55,417,-570),(163,801,-759),46),
        axle=((356,-258,8),(175,-204,-100),53),
        bracket=((-103,-456,21),(-25,-239,-77),53),
        toePolish=((-81,328,-624),(-171,568,-836),58),
        track=((87,309,-647),(147,533,-843),60),
        socket=((286,-201,-185),(400,-117,-360),70) if seat else ((262,-310,-175),(405,-84,-355),61),
        portStay=((-248,-105,-34),(-384,-352,-151),71),
        cabL=((-236,281,-427),(-420,391,-311),63),
        cabR=((243,265,-403),(421,406,-322),69),
        bridge=((-79,437,-722),(-180,747,-569),62),
        contour=((-71,185,-125),(-253,593,-70),41),
        breakers=((198,-205,-275),(346,-212,-498),55),
        palm=((-154,600,-335),(-345,378,-438),49),
        throttle=((-93,222,-204),(-344,394,-400),44),
        annunciators=((8,40,-70),(0,663,-244),68),
        release=((-153,495,-315 if seat else -224),(-244 if seat else -278,686,-356 if seat else -285),22),
        tuning=((-5,493,-440),(-5,661,-464),37),
    )


def plan():
    return dict(
        cold='uhf oxygen gear camera',
        dim='uhf oxygen',
        night='uhf oxygen starters pedestal',
        day='pedestal regulator frame slot heelSheen',
        bench=' '.join(k for k in views(0) if k not in ('panelEdge','cushion')),
        test='oxygen caution',
        mid='pin link hatches marks starters tandem',
        raised='pin link hatches marks starters tandem',
        closed='pin link hatches marks starters tandem',
    )


def hook_motion(rig,state,tag,homes):
    import unreal as ue
    distance=4. if tag=='pressed' else 0.
    state['hook_stroke_mm']=distance
    # Interchange maps local glTF (X,Y,Z) to (X,Z,Y). The Scene
    # component then yaws 90 degrees. Test world travel separately.
    state['hook_world_delta_mm']={}
    for node,(home,origin) in homes.items():
        obj=rig.cockpit[node]
        obj.set_relative_location(home+ue.Vector(0,-distance/10,0),False,True)
        delta=rig.scene.position(obj.get_world_location()-origin)
        assert math.dist(delta,[distance/10,0.,0.])<.0001,(node,delta)
        state['hook_world_delta_mm'][node]=[round(v*10,4) for v in delta]


def configure(rig,materials,state,tag):
    if tag=='test':
        state['lamps']=sorted(set(state['lamps'])|{k for k in materials.lamps if 'caution_lamp_' in k})
    if tag not in ('mid','raised','closed'):
        return
    import unreal as ue
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/blender/f5e_cockpit'))
    from f2_kinematics import CHAINS,PIVOTS,motion,turn,LIMIT
    stroke={'mid':.5,'raised':1.,'closed':0.}[tag]
    angle=LIMIT*stroke
    for chain,station in zip(CHAINS,('Front','Rear')):
        for name in chain:
            value=math.degrees(turn(name,angle))
            rig.cockpit[name].set_relative_rotation(ue.Rotator(roll=value),False,True)
        rig.cockpit['CanopyHandle_'+station].set_relative_rotation(ue.Rotator(roll=45. if angle else 0.),False,True)
        for side in 'lr':
            key=station.lower()+'_throttle_'+side
            state['controls'][key]=stroke
    errors={}
    for name,(theta,y,z) in motion((angle,angle)).items():
        x,u,v=PIVOTS[name]
        c,s=math.cos(theta),math.sin(theta)
        expected=((c*u-s*v+y)/10,x/10,(s*u+c*v+z)/10)
        obj=rig.cockpit[name]
        gap=math.dist(rig.scene.position(obj.get_world_location()),expected)
        err=math.dist(rig.scene.position(obj.get_up_vector()),(-s,0,c))
        assert gap<.001 and err<.00001,(name,gap,err)
        errors[name]=[gap,err]
    state.update(canopies_deg=angle,transform_errors=errors)
