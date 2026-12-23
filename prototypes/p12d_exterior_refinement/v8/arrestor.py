# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Distinct ground inhibit, powered uplock and torsion journal, T.O. p. 1-70."""
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from f5e_exterior import F5E
from f5e_exterior import wings_gear_stores as wg
import finish
from shop import kit,turn,bolt,block,cable,split_sleeve,eye_plate,omit,motion,X,Y,Z,SIDES
from forging import hook_end


def create(objects,model,closure=None):
    mesh=objects['Airframe'].data
    tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],
                        [t.vertices[:] for t in mesh.loop_triangles],all_triangles=True)
    def foot(x,d,drop):
        return tree.ray_cast(F5E.point(x,d,0),Z)[0]-Z*drop
    pivot=foot(0,10.66,.058)
    jaw=foot(0,12.31,.062)
    axis=(jaw-pivot).normalized()
    up=axis.cross(X)
    span=(jaw-pivot).length
    lock=pivot.lerp(jaw,.862)
    fixed=kit('Fittings_Hook')
    arm=kit('Hook_arm')
    # Shoulder bolts and torque tube run in two fixed bosses. The centre
    # crank and shank rotate together, separated from both side plates.
    for side,_ in SIDES:
        x=X*side
        fixed.slab([foot(side*u,d,.006) for u,d in
            ((.046,10.51),(.129,10.51),(.120,10.79),(.061,10.91),(.046,10.91))],
            Z*.015,'aluminium','dark')
        q=pivot+x*.051
        split_sleeve(fixed,q,x,(.0235,.043),(0,.026),32,
                     ['Cadmium','steel','rim','Oleo','steel','dark'])
        fixed.slab([q+Y*y+Z*z for y,z in ((.099,.057),(.032,.012),(.012,.029),
                    (-.015,.032),(-.033,.013),(-.101,.054))],x*.025,'rim','steel')
        for d in (10.55,10.74,10.79): bolt(fixed,foot(side*.095,d,.006),-Z,.009,'steel')
        turn(arm,pivot,x,[(.035,.028),(.045,.029),(.046,.022),(.079,.022),
              (.080,.030),(.084,.030),(.087,.019),(.095,.017)],24,
             ['rim','steel','Cylinder','steel','Gunmetal','steel','Cadmium'],'rim')
        bolt(arm,pivot+x*.095,x,.014,'steel')
        # Damping cylinder shell and torsion keeper, concentric with the axle.
        split_sleeve(fixed,pivot,x,(.032,.043),(.078,.103),32,
                     ['dark','steel','Gunmetal','aluminium','dark','Gunmetal'])
        for y in (-.037,.037):
            fixed.rod(q+Y*y+Z*.013,q+x*.047+Y*y+Z*.013,.004,'steel',10, caps=True)
        cable(fixed,[q+x*.043+Z*.036,q+x*.043+Z*.056,q+x*.039+Y*.074+Z*.056],
              .004,'Hydraulic',radius=.012)
    arm.rod(pivot-X*.045,pivot+X*.045,.035,'Gunmetal',32,caps=True)
    turn(arm,pivot,axis,[(.006,.031),(.054,.043),(.12,.044),(.132,.04),(.32,.031),
         (.353,.031),(.362,.027),(span-.174,.021),(span-.16,.024),(span-.089,.024),
         (span-.078,.027),(span-.068,.026)],28,
         ['dark','grey','steel','grey','aluminium','dark','grey','steel','rim','dark','steel'],'dark')
    hook_end(arm,jaw,axis,lock)
    # Retain the v7 jaw forging. The two old bolt heads belonged to its
    # fixed cross-piece and must not come along for the ride.
    arm_obj=arm.emit(pivot)
    assert omit(arm_obj,lambda a,b,vs:abs((a.y+b.y)*.5+pivot.y-lock.y)<.014 and
                min(abs(a.x),abs(b.x))>.032 and a.x*b.x>0)
    motion(arm_obj,'Arrestor',X,0,38,solver='spring_to_runway',requires='gear_lever_down')
    # Replaceable hardened roller pad, separated from the keeper by a
    # working fit. The original centreline of the lock is unchanged.
    from shop import join
    sleeve=kit('WearPad')
    turn(sleeve,lock-pivot,axis,[(-.033,.022),(-.031,.026),(-.026,.027),
         (.026,.027),(.031,.026),(.033,.022)],32,
         ['steel','rim','Gunmetal','rim','steel'])
    join(arm_obj,sleeve)
    point=lock-up*.03725
    deck=foot(0,F5E.y(0)-lock.y,.005)
    block(fixed,deck+X*.074,(.334,.129,.019),'Gunmetal',.005)
    block(fixed,lock+up*.043,(.123,.083,.023),'rim',.005)
    block(fixed,lock+up*.030,(.037,.042,.005),'Packing',.002)
    # Transverse electric latch. Withdrawal puts the inner end in the
    # starboard housing before spring release. No fixed member spans the arm.
    for sign in (-1,1):
        x=X*sign
        q=point+x*.045
        split_sleeve(fixed,point,x,(.01055,.019),(.033,.061),26,
                   ['brass','rim','steel','Oleo','rim','dark'])
        fixed.slab([q-x*.009+up*h+axis*v for h,v in
            ((.012,-.011),(.011,.012),(.078,.037),(.098,.036),(.098,-.043),(.081,-.035))],
            x*.018,'aluminium','rim')
        bolt(fixed,q+x*.011+up*.044,x,.008,'steel')
        for y in (-.044,.044):
            bolt(fixed,deck+x*.074+Y*y-Z*.01,-Z,.006,'steel')
    for a,b,r in ((.060,.066,.022),(.066,.099,.020),(.099,.106,.021)):
        split_sleeve(fixed,point,X,(.0107,r),(a,b),28,
                     ['Cadmium','rim','steel','aluminium','rim','dark'])
    # The rear recess receives the plunger on actuation. An external
    # pull pin through the guide ears blocks the travel on the ground.
    stop=point+X*.124
    for side in (-1,1):
        q=stop+Y*side*.017
        eye_plate(fixed,q,Y*side,X,(.013,.016),.0048,.008,'rim','Cadmium')
        wg.forging(fixed,q+up*.012,q+up*.095,.006,.011,Y,1.25)
    block(fixed,point+X*.176+up*.060,(.092,.061,.069),'Gunmetal',.007)
    split_sleeve(fixed,point,X,(.013,.029),(.146,.222),32,
                 ['dark','rim','Gunmetal','steel','rim','dark'])
    turn(fixed,point,X,[(.223,.025),(.229,.025),(.236,.019)],24,
         ['steel','Gunmetal'],'dark')
    cable(fixed,[point+X*.213+Y*.022,point+X*.213+Y*.041,
          point+X*.194+Y*.044+Z*.067,point+X*.183+Y*.044+Z*.106],.005,'Hydraulic')
    fixed.emit()
    latch=kit('Hook_latch')
    turn(latch,point,X,[(-.059,.006),(-.056,.010),(.105,.010),(.109,.0118),(.115,.0118),
         (.117,.0095)],28,['steel','Cylinder','steel','Cadmium','steel'],'steel')
    slider=latch.emit(point)
    slider['inspection_slide_rfu_m']=[.102,0.,0.]
    slider['function']='Electric uplock release'
    safety=kit('GroundSafety_Hook')
    turn(safety,stop,Y,[(-.038,.002),(-.032,.004),(.027,.004),(.029,.008),(.036,.008)],
         16,['steel','Cylinder','rim','Red'],'steel')
    eye_plate(safety,stop+Y*.043-X*.0025,X,Y,(.011,.010),.005,.005,'Red','steel')
    ribbon(safety,stop+Y*.043-Z*.002)
    pin=safety.emit(stop)
    pin['fixture_only']='Remove before flight. Inhibits latch stroke.'
    import access
    access.install(objects)

def ribbon(s,eye):
    """Removable safety flag. Narrow doubled fold through the pull eye."""
    import math
    from ocs_mil_std.typography import MS33558_GLYPHS
    from shop import paint
    paint('Flag_Red',(.491,.014,.013),.83,.013)
    paint('Flag_Ivory',(.835,.78,.62),.71,.026)
    def pose(h,x,f):
        a=.45*math.sin(16*h)+.14*math.sin(48*h)
        q=eye-Z*h+X*(.004*math.sin(35*h))+Y*(.007*math.sin(19*h)-.002*math.sin(67*h))
        return q+X*(x*math.cos(a)-f*math.sin(a))+Y*(x*math.sin(a)+f*math.cos(a))
    # A folded canvas loop is caught between the two cheeks of the pull ring.
    strap=[]
    for y,z in ((.007,-.025),(.007,-.012),(.002,-.001),(-.002,.001),(-.004,-.002),
                    (-.006,-.014),(-.006,-.023)):
        strap.append([s.vertex(eye+Y*y+Z*z+X*x+Y*d)
                      for x,d in ((-.006,0),(-.006,.001),(.006,.001),(.006,0))])
    s.strips(strap,'Flag_Red',True,True,'Flag_Red')
    rows=[]
    for i in range(46):
        h=.015+.004*i
        wd=.0126 if i else .010
        rows.append([s.vertex(pose(h,x,d)) for x,d in
                    [(-wd,.00062),(-wd,-.00062),(wd,-.00062),(wd,.00062)]])
    s.strips(rows,'Flag_Red',True,True,'Flag_Red')
    # Print the project stroke alphabet on both faces of the twisting
    # ribbon. Stroke quads stay with the local fabric tangent.
    turn(s,pose(.021,0,0),Y,[(-.0012,.0027),(-.001,.0036),(.001,.0036),(.0012,.0027)],
         12,['Cadmium','steel','Cadmium'],'rim')
    for sign in (-1,1):
        for edge in (-.011,.011):
            path=[pose(.017+i*.004,edge,sign*.00064) for i in range(45)]
            s.pipe(path,.00029,'Red',5)
        for i,ch in enumerate('REMOVE BEFORE FLIGHT'):
            for line in MS33558_GLYPHS.get(ch,[]):
                for p,q in zip(line,line[1:]):
                    def local(v):
                        return Vector((.029+.0081*i+.00102*v[0],.00139*(v[1]-4.)))
                    a,b=local(p),local(q)
                    v=(b-a).normalized()
                    n=Vector((-v.y,v.x))*.00068
                    points=[a-v*.00042-n,b+v*.00042-n,b+v*.00042+n,a-v*.00042+n]
                    s.face([s.vertex(pose(h,-x*sign,sign*.00121)) for h,x in points],'Flag_Ivory')
