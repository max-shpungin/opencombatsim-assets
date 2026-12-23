# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Captive control ends and pin-to-pin brake actuation. All dimensions in m."""
from math import cos,sin,atan2,degrees,hypot,pi,tau
import bpy
from mathutils import Vector
from f5e_exterior import F5E, STAB_AXIS_D, HULL, STAB, RUDDER_AXIS_D
from f5e_exterior import wings_gear_stores as wg
from f5e_exterior.fuselage_empennage import sample
from shop import X,Y,Z,SIDES,join,kit,bolt,turn,omit,split_sleeve

ZERO=Vector()
LIP=['dark','brass','steel','rim','aluminium','steel']


def brake_actuator(m,side,label,s,f,pt,base,pivot,mid):
    pd=8.655
    z=base(mid,pd)+.036
    axis=side*X
    loaded=Vector(pt(mid,pd,z))
    rest=Vector(pt(mid,8.36,1.20))
    # Narrow pressed feet and a turned pin between flanged outboard bushes.
    for u in (-axis,axis):
        s.slab([loaded+u*.011+Y*y+Z*h for y,h in
               ((.027,-.029),(.011,.003),(.004,.010),(-.004,.010),(-.011,.003),
                (-.024,-.029))],u*.005,'steel','rim')
        turn(s,loaded,u,[(.015,.008),(.017,.008),(.018,.0065)],18,'brass','rim')
    turn(s,loaded,axis,[(-.021,.005),(-.020,.006),(-.0185,.006),(-.018,.005),
          (.018,.005),(.0185,.006),(.020,.006),(.021,.005)],16,'piston','dark')
    s.rig(pivot,'Brakes',X,[0,48],'ext_speedbrake'+label.lower())
    f.emit()
    fixed=wg.Part(m,'JackBearing'+label)
    for sign in (-1,1):
        u=axis*sign
        support=[rest+u*.021+Y*y+Z*h for y,h in
              ((-.022,.038),(-.014,-.002),(-.008,-.012),(.008,-.012),
               (.014,-.002),(.022,.038))]
        fixed.slab(support,u*.006,'aluminium','steel')
        fixed.slab([rest+u*x+Z*.035+Y*y for x,y in
                   ((.018,-.026),(.037,-.026),(.037,.026),(.018,.026))],Z*.004,'steel')
        turn(fixed,rest,u,[(.026,.011),(.028,.011),(.030,.010)],18,'rim','brass')
    turn(fixed,rest,axis,[(-.034,.007),(-.033,.008),(-.031,.008),(-.030,.006),
         (.030,.006),(.031,.008),(.033,.008),(.034,.007)],20,'piston','dark')
    fixed.emit()
    spec=dict(origin=wg.gl(Vector(pivot)-rest),pin=wg.gl(loaded-Vector(pivot)))
    length=(loaded-rest).length
    angle=degrees(atan2(rest.z-loaded.z,rest.y-loaded.y))
    body=wg.Part(m,'BrakeJack'+label)
    split_sleeve(body,rest,axis,(.0067,.0138),(-.016,.016),22,LIP)
    turn(body,rest,-Y,[(.009,.010),(.014,.011),(.024,.017),(.030,.018),
         (.037,.018),(.199,.018),(.205,.020),(.220,.020),(.221,.016),(.221,.010),
         (.207,.0094),(.028,.0094)],20,
         ['steel','aluminium','rim','steel','white','brass','steel','rim','dark','brass','dark'])
    body.rig(rest,'Brakes',X,[0,48],rest=angle,jack=spec)
    rod=wg.Part(m,'BrakeRod'+label)
    pin=rest-Y*length
    split_sleeve(rod,pin,axis,(.0057,.0108),(-.008,.008),20,LIP)
    turn(rod,pin,Y,[(.009,.0065),(.014,.0075),(.017,.008),(.022,.008),
         (.023,.0078),(.251,.0078),(.256,.0074)],20,
         ['aluminium','dark','brass','steel','piston','steel'],'steel')
    rod.rig(rest,'Brakes',X,[0,48],rest=angle,jack=spec,extend=True)


def rib(s,row,normal,z):
    # Rolled perimeter and pressed channels along the exposed web.
    vs=[s.verts[i] for i,_ in row]
    low,high=min(v.y for v in vs),max(v.y for v in vs)
    x=vs[0].x
    centre=.5*(low+high)
    rings=[row]
    for scale,height,inset in ((.992,.942,.0003),(.983,.857,.0016),(.972,.793,.0031)):
        rings.append([s.vertex((v.x-normal*inset,centre+(v.y-centre)*scale,z+(v.z-z)*height)) for v in vs])
    s.strips(rings,['rim','aluminium','grey'],normal<0,True)
    s.face(rings[-1],'grey',normal<0)
    for f in (.31,.63):
        y=low+(high-low)*f
        heights=[v.z+(w.z-v.z)*(y-v.y)/(w.y-v.y)-z for v,w in zip(vs,vs[1:]+vs[:1])
                 if min(v.y,w.y)<=y<max(v.y,w.y)]
        h=max(heights)*.77
        if h<.005:continue
        rib=Vector((x-normal*.00335,y,z))
        for sign in (-1,1):
            a=rib+Y*(sign*.0025)
            s.slab([a+Y*d+X*normal*k-Z*h for d,k in ((-.0012,0),(0,.0014),(.0012,0))],
                   Z*2*h,'rim','aluminium')
        if h>.008:
            turn(s,rib,X*normal,[(0,.0021),(.0016,.0021),(.002,.0016)],10,
                 'aluminium','steel')


def wings(objs,side,tag):
    fixed=kit('spar')
    bearing=objs['WingBearing_'+tag]
    omit(bearing,lambda *_:True)
    # Triplets comprise fixed tang, short journal and moving shoulder.
    for x,span,sign,name,slope in (
        (1.441,.020,-1,'LeadingEdgeFlap',.516),(3.865,.013,1,'LeadingEdgeFlap',.516),
        (.909,.004,-1,'TrailingEdgeFlap',0.),(2.548,.002,1,'TrailingEdgeFlap',0.),
        (2.552,.002,-1,'Aileron',0.),(3.876,.002,1,'Aileron',0.)):
        leaf=objs[name+'_'+tag]
        d=wg.le_axis(x) if slope else wg.TE
        center=Vector(F5E.point(x*side,d,1.33))
        axis=sign*Vector((side,-slope,0))
        projected=axis.normalized()
        axis_x=X*sign*side
        moving=kit('shoulder')
        # The leading-edge axes are swept. Keep the inboard ends
        # parallel to the pin, and terminate clear of the tilted web.
        if slope:
            p=center+axis*.0036
            turn(fixed,p,projected,[(-.0038,.0048),(.0008,.0048),
                 (.0012,.0098),(.002,.0103),(span-.003,.0103),(span+.0005,.0097)],
                 20,['Cylinder','brass','rim','steel','Gunmetal'],'steel')
            split_sleeve(moving,center-leaf.location,projected,(.0056,.0095),
                         (-.0045,.0038),20,LIP)
        else:
            p=center
            turn(fixed,p,axis_x,[(-.0026,.0048),(.0002,.0048),(.0005,.0085),
                 (span+.0001,.0085)],20,['Cylinder','brass','steel'],'rim')
            split_sleeve(moving,p-leaf.location,axis_x,(.0055,.008),(-.0035,.00012),20,LIP)
        join(leaf,moving)
    hub=Vector(F5E.point(2.55*side,wg.TE,1.33))
    fixed.slab([hub-X*.00125+Y*y+Z*z for y,z in
               ((-.004,.006),(.008,.009),(.046,.011),(.046,-.011),(.008,-.009),(-.004,-.006))],
               X*.0025,'rim','steel')
    join(bearing,fixed)


def supports(objs):
    bearing=objs['Bearings']
    omit(bearing,lambda a,b,vs:abs(a.x)>.5 and a.z>1.38 and b.y<-5.5)
    # Keep the seal ahead of the moving cylindrical rudder nose. The
    # old rubber cut through the rolled skin for the length of the slot.
    for v in bearing.data.vertices:
        p=v.co
        if p.z>2.1 and abs(abs(p.x)-.009)<1e-5:
            p.y+=.00375
    spar=kit('arms')
    for side,tag in SIDES:
        wings(objs,side,tag)
        pivot=objs['TailplanePivot'].location
        root=sample(HULL[1:],STAB_AXIS_D,2)
        axis=X*side
        q=pivot+axis*root
        split_sleeve(spar,q,axis,(.0117,.019),(-.012,.0035),32,LIP)
        split_sleeve(spar,q,axis,(.012,.014),(.0033,.0045),28,'brass')
        mov=kit('trunnion')
        turn(mov,q-pivot,axis,[(.00225,.010),(.0048,.0105),(.0051,.0142),
             (.0065,.016),(.015,.016)],32,['Cylinder','steel','brass','rim'],'steel')
        join(objs['Stabilator_'+tag],mov)
    # Cover the three buried pintles with paired short folded lips at the
    # fixed-fin cut. The vane itself remains the original circular section.
    for height in (2.18,2.72,2.943):
        r=.030*(1.-.28*(height-2.10)/1.39)
        p=Vector(F5E.point(0,RUDDER_AXIS_D-r-.0025,height))
        for side,tag in SIDES:
            # Narrow end view lands on the rear wall of the fin.
            spar.slab([p+X*side*x+Z*z for x,z in
                 ((.00035,-.022),(.019,-.022),(.022,-.017),(.022,.017),(.019,.022),(.00035,.022))],
                 -Y*.0013,'Gunmetal','rim')
    join(bearing,spar)
    # Let the paddle and its spindle turn in a real bearing on the fixed
    # circular plate. Preserve the stud pattern and original common pivot.
    base=objs['Fittings']
    stem=Vector((-.4992,3.366,1.5397))
    count=omit(base,lambda a,b,vs: a.x<-.509 and -.477<b.x<-.445 and
             3.325<a.y<3.354 and b.y<3.4 and 1.5<a.z<1.52 and b.z<1.58)
    assert count,count
    cap=kit('probe')
    split_sleeve(cap,stem,X,(.0064,.018),(.013,.029),32,LIP)
    turn(cap,stem,X,[(.020,.018),(.024,.0255),(.030,.027),(.039,.027)],32,
         ['Steel','rim','Steel'],'Steel')
    join(base,cap)
    plate=kit('pin')
    turn(plate,stem,X,[(-.0136,.0045),(-.012,.0075),(-.010,.008),(.010,.008),
         (.011,.0055),(.019,.0054)],22,['Gunmetal','rim','Steel','Steel','Cylinder'],'seal')
    join(objs['AoA_Port'],plate)
