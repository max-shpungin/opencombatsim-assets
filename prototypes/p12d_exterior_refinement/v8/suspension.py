# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Articulation relative to the deployed trunnions. RFU, metres."""
from math import sqrt, sin,cos,radians,asin,atan2,hypot
from mathutils import Vector,Matrix

X,Y,Z=(Vector(v) for v in ((1,0,0),(0,1,0),(0,0,1)))
TAGS=('Nose','Main_L','Main_R')
DROOP={'Nose':.029,'Main_L':.021,'Main_R':.021}
CRUSH={'Nose':.062,'Main_L':.053,'Main_R':.053}
N=10


def local(tag):
    nose=tag=='Nose'
    sign=-1 if tag=='Main_L' else 1
    fork=Vector((0 if nose else .169*sign,0,-.761 if nose else -.607))
    axis=fork.normalized()
    return axis,axis.cross(Y).normalized(),fork.length,sign


def joint_frame(o,x,z):
    z=Vector(z).normalized()
    y=z.cross(x).normalized()
    return Matrix.Translation(o)@Matrix((y.cross(z),y,z)).transposed().to_4x4()


def scissors(tag,stroke=0.):
    axis,x,l,sign=local(tag)
    set_back=.064 if tag=='Nose' else .073
    upper=axis*(l*.444)-Y*set_back
    lower=axis*(l*.763+stroke)-Y*set_back
    half=l*(.763-.444)*.5
    reach=hypot(half,.080 if tag=='Nose' else .075)
    knee=(upper+lower)*.5-Y*sqrt(reach*reach-(half+.5*stroke)**2)
    return upper,lower,knee,reach


def plane(tag):
    axis,x,l,sign=local(tag)
    bow=Y if tag=='Nose' else (x*sign*.39-Y*.921).normalized()
    return bow,axis.cross(bow).normalized()


def flexline(tag,stroke=0.):
    """Solve a fixed-length run from collar to collar with N equal spans.

    A forward bow is tangent to swivel fittings on the crimped ends.
    Use a monotonic half-angle on the minor arc, extending past semicircle
    at maximum compression. Neither endpoint is free to drift.
    """
    axis,x,l,sign=local(tag)
    offset=Y*.052-x*.035 if tag=='Nose' else Y*.031+x*sign*.059
    bow,_=plane(tag)
    upper=axis*(l*.422)+offset
    lower=axis*(l*.775+stroke)+offset
    length=.316 if tag=='Nose' else .25
    gap=(lower-upper).length
    assert gap<length
    lo,hi=.00001,2.6
    for _ in range(25):
        a=(lo+hi)*.5
        if length*sin(a)/(N*sin(a/N))>gap: lo=a
        else: hi=a
    path=[upper]
    for j in range(N):
        k=a*(1.-(2*j+1)/N)
        path.append(path[-1]+(length/N)*(axis*cos(k)+bow*sin(k)))
    assert (path[-1]-lower).length<.000002
    return path


def attachments(tag,stroke):
    axis,x,l,sign=local(tag)
    upper,lower,knee,h=scissors(tag,stroke)
    p={'Stroke_'+tag:Matrix.Translation(axis*stroke)}
    p['ScissorTop_'+tag]=joint_frame(upper,x,knee-upper)
    p['ScissorFoot_'+tag]=joint_frame(lower,x,knee-lower)
    path=flexline(tag,stroke)
    _,x=plane(tag)
    for i,(a,b) in enumerate(zip(path,path[1:])):
        p[f'Flex_{tag}_{i:02}']=joint_frame(a,x,b-a)
    return p


def attitude(a,p,radii):
    # Keep all three nominal axle centres at their respective load heights.
    # Rotation X then Y about the aircraft datum. Rolling about Y changes
    # the pitch requirement only at second order.
    north,left,right=[a.world('Wheel_'+k,p).translation for k in TAGS]
    avg=(left+right)*.5
    main_height=(radii[1]+radii[2])*.5
    u,v=north-avg,right-left
    roll=pitch=0.
    for _ in range(3):
        rise=(radii[0]-main_height+sin(roll)*u.x)/cos(roll)
        pitch=asin(rise/hypot(u.y,u.z))-atan2(u.z,u.y)
        height=v.z*cos(pitch)+v.y*sin(pitch)
        roll=atan2(height,v.x)-asin((radii[2]-radii[1])/hypot(v.x,height))
    rot=Matrix.Rotation(roll,4,'Y')@Matrix.Rotation(pitch,4,'X')
    return Matrix.Translation(Z*(main_height-(rot@avg).z))@rot


def gear_pose(a,state,world=True):
    from brace import solve
    from events import DOORS
    p={}
    for key,(deg,controlled) in DOORS.items():
        p[key]=Matrix.Translation(a.rest[key].translation)@Matrix.Rotation(
                radians(deg*state.doors[key]),4,'X' if key=='NoseDoor_Aft' else 'Y')
    for key,k in (('NoseStage',.5),('NoseRam',1.),('NoseSlider',1.)):
        p[key]=Matrix.Translation(Z*(-k*.3302*state.hike))
    p['NoseSlider']@=Matrix.Rotation(radians(state.yaw),4,'Z')
    radii=[]
    for tag in TAGS:
        nose=tag=='Nose'
        sign=-1 if tag=='Main_L' else 1
        f=state.folds[tag]
        leg='LandingGear_'+tag
        p[leg]=a.rotate(leg,f*a.laws[leg]['travel'][1])
        if not nose:
            door='MainDoor_Strut_'+tag[-1]
            p[door]=a.rotate(door,f*a.laws[door]['travel'][1])
            p.update(solve(sign,p[leg],a.rest[leg],a.laws['UpperSideBrace_'+tag[-1]]))
        stroke=state.unloaded[tag]*DROOP[tag]-state.compression[tag]*CRUSH[tag]
        p.update(attachments(tag,stroke))
        wheel='Wheel_'+tag
        r=.205 if nose else .290
        radii.append(r+state.unloaded[tag]*(.009 if nose else .012)+state.approach[tag])
        p[wheel]=a.rest[wheel]@Matrix.Rotation(-state.distance/r,4,'X')
    if world:
        if any(state.folds.values()):
            # Pose the airframe on a virtual inspection support in flight.
            # Keep root attitude independent of the folding wheels.
            repose={**p}
            for k in TAGS:
                leg='LandingGear_'+k
                repose[leg]=a.rest[leg]
            p['F5E_1986']=attitude(a,repose,radii)
        else:
            p['F5E_1986']=attitude(a,p,radii)
        align_contact(a,p,state,radii)
        for k in TAGS:
            n='Carcass_'+k
            # Align compression to the runway normal. No rotation on the
            # fully round, unloaded tyre relative to the fork.
            mat=a.world(n,p)
            ground=mat.to_3x3().transposed()@Z
            kx=atan2(-ground.y,ground.z)*(1-state.unloaded[k])
            p[n]=a.rest[n]@Matrix.Rotation(kx,4,'X')
    return p

def align_contact(a,p,state,radii):
    """Fit the support plane to the actual deformed tread, including crossfall."""
    if any(state.folds.values()):return
    if not any(state.compression.values()) and not state.yaw and not any(state.approach.values()) and not any(state.unloaded.values()):return
    import numpy as np
    if not hasattr(a,'shoes'):
        a.shoes={}
        for k in TAGS:
            n='Carcass_'+k
            # At touchdown only the lower strip can be a support point.
            samples=[i for i,v in enumerate(a.geom[n][0]) if v.z<(-.19 if k=='Nose' else -.268)]
            a.shoes[k]=[np.array([tuple(cloud[i]) for i in samples]).T
                        for cloud in (a.geom[n][0],a.morph[n])]
    for _ in range(3):
        heights=[]
        for k in TAGS:
            n='Carcass_'+k
            unloaded=state.unloaded[k]
            normal=a.world(n,p).to_3x3().transposed()@Z
            kx=atan2(-normal.y,normal.z)*(1-unloaded)
            normal=Matrix.Rotation(-kx,3,'X')@normal
            v,w=a.shoes[k]
            motor=v if not unloaded else w if unloaded==1. else (1-unloaded)*v+unloaded*w
            heights.append(state.approach[k]-float(np.min(np.asarray(normal)@motor)))
        del p['F5E_1986']
        p['F5E_1986']=attitude(a,p,heights)
