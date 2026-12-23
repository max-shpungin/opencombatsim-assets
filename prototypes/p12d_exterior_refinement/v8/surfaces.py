# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Motion demonstrations for the equipment and surfaces, authored in RFU."""
import math
from mathutils import Matrix,Vector
from events import pulse,ramp,power


def rollout(a,t):
    from events import chute,LINE_TRAVEL,LINE_RFU,LINE_STOWED
    state=chute(t)
    p={'Chute_Link':a.rest['Chute_Link']@Matrix.Diagonal((1.,1.+LINE_TRAVEL*state['bundle']/LINE_STOWED,1.,1.)),
        'Chute_Anchor':a.rest['Chute_Anchor']@Matrix.Translation((.061*state['catch'],0,0)),
        'Chute_Lid':a.rotate('Chute_Lid',-81*state['lid']),
        'Chute_Pilot':a.rest['Chute_Pilot']@Matrix.Translation(
             Vector(LINE_RFU)*LINE_TRAVEL*state['bundle'])}
    for s in 'LR':
        name='Chute_Latch_'+s
        p[name]=a.rest[name]@Matrix.Translation((0,.036*state['latch'],0))
    return p


def equipment(a,t):
    p=rollout(a,t)
    for name in ('Light_Landing_L','Light_Landing_R'):
        if name in a.rest:p[name]=a.rotate(name,power(t)['angle_deg'])
    jack=45*pulse(t,29.75,31.35,32.65,34.25)
    if not hasattr(a,'jack_bases'):
        def eye(name):
            spec=a.laws[name]['jack']
            return -(Vector(spec['pin'])+Vector(spec['origin'])).length
        a.jack_bases={k:eye(k) for k in ('BrakeRod_L','BrakeRod_R')}
    for i,label in enumerate('LR'):
        plate,body,rod=[k+'_'+label for k in ('SpeedBrake','BrakeJack','BrakeRod')]
        p[plate]=a.rotate(plate,jack)
        pin=a.laws[body]['jack']['pin']
        anchor=a.rest[body].translation
        target=p[plate]@Vector((pin[0],-pin[2],pin[1]))
        delta=target-anchor
        orientation=Matrix.Rotation(math.atan2(-delta.z,-delta.y),4,'X')
        p[body]=Matrix.Translation(anchor)@orientation
        p[rod]=Matrix.Translation(target-orientation@Vector((0,a.jack_bases[rod],0)))@orientation
        # Independent electrical demonstrations. The offset is not a
        # statement about real-time generator or air-data behaviour.
        phase=t-.63*i
        intake=pulse(phase,5.25,6.65,9.35,10.75)
        throat=pulse(t-.8*i,6,7.65,8.7,10.35)
        for j in range(8):
            n=f'Aux_{label}_{j}'
            p[n]=a.rotate(n,a.laws[n]['travel'][1]*intake)
        for j in range(32):
            n=f'J85_Feather_{label}_{j:02}'
            p[n]=a.rotate(n,a.laws[n]['travel'][1]*throat)
            if j%2==0 and 'PetalJack_L_00' in a.rest:
                jack_key=f'PetalJack_{label}_{j:02}'
                rod_key=f'PetalRod_{label}_{j:02}'
                mount=a.rest[jack_key].translation
                target=p[n]@(a.rest[rod_key].translation-a.rest[n].translation)
                x,z,ny=a.laws[n]['axis']
                axis=Vector((x,-ny,z))
                delta=target-mount
                angle=math.atan2(delta.dot(axis.cross(Vector((0,-1,0)))),-delta.y)
                r=Matrix.Rotation(angle,4,axis)
                p[jack_key]=Matrix.Translation(mount)@r
                p[rod_key]=Matrix.Translation(target)@r
        n='Compressor_'+label
        if n in a.rest:
            # Slow index test, with margin under the 28-blade Nyquist rate.
            p[n]=a.rest[n]@Matrix.Rotation(-math.tau*ramp(t-.55*i,4.95,12.35),4,'Y')
    for n,law in a.laws.items():
        if n=='Starter_leaf':
            p[n]=a.rotate(n,law['travel'][1]*pulse(t,4.65,5.65,6.71,7.71))
        elif n.startswith(('GunGasDeflector','Purge_')):
            p[n]=a.rotate(n,law['travel'][1]*pulse(t,19.85,20.65,21.6,22.4))
    return p


def controls(a,t):
    noseup=pulse(t,21.7,22.9,23.45,24.55)
    nosedown=pulse(t,24.55,25.1,25.65,26.25)
    tail=-17*noseup+5*nosedown
    yaw=30*(pulse(t,22.4,23.4,23.8,24.8)-pulse(t,24.8,25.8,26.2,27.2))
    left=pulse(t,23.4,24.4,24.85,25.85)
    right=pulse(t,25.85,26.85,27.3,28.3)
    p={'Rudder':a.rotate('Rudder',yaw)}
    for label,roll in [('L',25*left-35*right),('R',25*right-35*left)]:
        for tag,deg in [('Stabilator',tail),('Aileron',roll),
                 ('LeadingEdgeFlap',-24*pulse(t,26.7,28.3,30.25,31.85)),
                 ('TrailingEdgeFlap',20*pulse(t,27.25,28.85,30.8,32.4))]:
            part=tag+'_'+label
            p[part]=a.rotate(part,deg)
    stem=Vector((-.4992,3.366,1.5397))
    rad=math.radians(12*noseup-5*nosedown)
    p['AoA_Port']=Matrix.Translation(stem)@Matrix.Rotation(rad,4,'X')@Matrix.Translation(-stem)
    return p
