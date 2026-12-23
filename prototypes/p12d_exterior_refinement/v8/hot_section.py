# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""J85 inspection section. Preserve the liner, petal sweep and outlet lands."""
from math import cos,sin,tau,atan2
from mathutils import Vector,Quaternion
from f5e_exterior import NOZZLE_D,NOZZLE_X,NOZZLE_Z,NOZZLE_EXIT_RADIUS
from f5e_exterior.wings_gear_stores import AFT,Part,wrap,close_feather,uv,mix
from shop import split_sleeve,turn,paint,Y


def tube(s,c,axis,a,b,inner,outer):
    split_sleeve(s,c,axis,(inner,outer),(a,b),18,
                 ['Metal_In','Shoe_Out','Metal_Out','Shoe_Out','Metal_In','Hot_Back'])


def journal(s,leaf,base,axis,out,inner):
    # The fixed shoulder is ahead of the leaf. The leaf carries the
    # bored centre and the casing carries the two end lugs and spindle.
    fix=base+axis*.00005
    turn(s,fix,axis,[(-.016,.0019),(.016,.0019)],16,'Shoe_Out','Metal_In')
    tube(leaf,base,axis,-.007,.007,.0022,.0041)
    for sign in [-1,1]:
        v=axis*sign
        sleeve=base+v*.008
        turn(s,sleeve,v,[(0,.0037),(.006,.0037),(.007,.0031)],16,'Metal_In','Metal_Out')
        p=base+v*.0082
        s.slab([p+Y*f+out*r for f,r in ((-.001,.002),(.002,.003),(.009,.003),
               (.009,-.003),(.002,-.003),(-.001,-.002))],v*.0052,'Metal_In','Metal_Out')
        p=base+v*.003
        lift=.001 if inner else 0
        leaf.slab([p-Y*f+out*(r+lift) for f,r in ((.003,-.0015),(.010,-.002),
                     (.018,-.0002),(.019,.0016),(.012,.0025),(.003,.0015))],
                  v*.0033,'Metal_In','Metal_Out')


def jack(m,body,leaf,pivot,tangent,radial,tag):
    # A short visible linkage through each rim window. Both eye centres
    # remain pinned as the barrel turns and the piston changes extension.
    base=pivot-Y*.012+radial*.015
    pin=pivot-Y*.091+radial*.0118
    t=tangent
    for end,anchor,q in ((body,base,.007),(leaf,pin,.009)):
        for side in (-1,1):
            v=side*t
            p=anchor+v*.0041
            foot=([(-.003,-.001),(-.003,.002),(.001,.0027),(.013,-.003),
                   (.013,-.007),(.001,-.007)] if end==body else
                  [(-.010,-q),(-.002,.002),(.002,.002),(.009,-q)])
            end.slab([p+Y*k+radial*r for k,r in foot],v*.0025,'Metal_In','Shoe_Out')
        turn(end,anchor,t,[(-.008,.002),(-.007,.002),(-.007,.00135),(.007,.00135),
                       (.007,.002),(.008,.002)],16,'Metal_Out','Shoe_Out')
    a=Part(m,'PetalJack_'+tag)
    b=Part(m,'PetalRod_'+tag)
    tube(a,base,t,-.0034,.0034,.00163,.00335)
    tube(b,pin,t,-.0034,.0034,.00163,.0031)
    turn(a,base,-Y,[(.0028,.0025),(.005,.003),(.034,.003),(.038,.0033),
         (.043,.0033),(.044,.003),(.044,.002),(.010,.002)],16,
         ['Shoe_Out','Metal_In','Metal_Out','Shoe_Out','Metal_Out','Metal_In','Hot_Back'])
    turn(b,pin,Y,[(.0026,.00196),(.005,.0021),(.007,.0021),(.008,.00165),(.059,.00165)],
         16,['Shoe_Out','Metal_Out','Shoe_Out','Ram_Out'],'Metal_In')
    for part,loc in ((a,base),(b,pin)):
        obj=part.emit(loc)
        obj.rotation_mode='QUATERNION'
        obj.rotation_quaternion=Quaternion(t,atan2((pin-base).dot(radial),base.y-pin.y))
        obj['inspection_drive']='J85_Feather_'+tag


def tile(index,x,k):
    return uv(512*(index%4)+13+486*x,57*(index//4)+29+k*23)


def nozzle(m,side,label,formed=False):
    for name,rgb,rough,metal in (
           ('Hot_Back',(.012,.011,.012),.765,.28),('Reheat',(.031,.025,.021),.712,.42),
           ('Metal_In',(.073,.063,.055),.547,.73),('Metal_Out',(.144,.132,.119),.449,.81),
           ('Shoe_Out',(.099,.088,.073),.514,.74),('Ram_Out',(.205,.185,.154),.377,.86)):
        m.mats[name]=paint(name,rgb,rough,metal)
    centre = Vector(m.frame.point(side*NOZZLE_X,NOZZLE_D,NOZZLE_Z))
    s = Part(m,"J85"+label)
    def pt(a,l,r):
        return centre+Vector((r*cos(a),-l,r*sin(a)))

    # Socket, sliding collar and the aft bearing race.
    turn(s,centre,AFT,[(-.025,.216),(.044,.219),(.051,.22),(.055,.213),(.066,.213),
         (.069,.219),(.084,.219),(.087,.216),(.112,.213),(.114,.211),(.114,.209),
         (.100,.208),(.099,.189),(.128,.186),(.128,.183),(.056,.182)],48,
         ["Metal_In","Metal_Out","Shoe_Out","Hot_Back","Metal_Out","Metal_In","Shoe_Out",
          "Metal_In","Shoe_Out","Metal_Out","Hot_Back","Hot_Back","Reheat","Metal_In","Reheat"])
    # Annular tiles, raised cooling ribs and axial expansion joints.
    rings = [(.06,.183)]
    for i in range(9):
        q = .056-i*.078
        rings.extend([(q,.185),(q-.046,.188),(q-.070,.182)])
    rings.append((-.662,.182))
    wrap(s,centre,AFT,rings,32,(2018,535,24,855),repeat=8)
    for i in range(12):
        a = tau*i/12
        s.rod(pt(a,-.654,.183),pt(a,.067,.183),.0035,"Reheat",5)
    # Stator blades in front of the recessed turbine case, spinner and
    # three V-section flame gutters held off the ceramic by spray bars.
    turn(s,centre,AFT,[(-.65,.195),(-.69,.189),(-.696,.065),(-.65,.064),(-.596,.059),
         (-.523,.044),(-.463,.022),(-.451,.009),(-.45,0)], 40,
         ["Reheat","Hot_Back","Hot_Back","Reheat","Hot_Back","Metal_In","Reheat","Hot_Back"])
    for j in range(36):
        a = tau*j/36
        s.face([s.vertex(pt(a+da,l,r)) for da,l,r in
                [(0,-.674,.061),(.113,-.647,.064),(.21,-.644,.186),(.125,-.675,.186)]],
               "Hot_Back" if j%3 else "Reheat")
    for r in (.077,.121,.16):
        turn(s,centre,AFT,[(-.371,r),(-.344,r+.010),(-.341,r+.008),(-.354,r),
             (-.341,r-.008),(-.344,r-.010),(-.371,r)],36,["Reheat","Metal_In","Hot_Back","Hot_Back","Metal_In","Reheat"])
    for j in range(12):
        a = j*tau/12
        s.rod(pt(a,-.374,.052),pt(a,-.374,.186),.006,"Metal_In",7)
        s.rod(pt(a,-.372,.053),pt(a,-.391,.186),.003,"Metal_In",5)
        if j%2==0:
            s.rod(pt(a,-.592,.051),pt(a,-.375,.072),.004,"Reheat",6)
    liner_end = len(s.verts)
    for i in range(16):
        a = tau*i/16
        step = tau/16
        hinge = pt(a,.108,.202)
        # Independent tangent axes keep the seals centred on the moving
        # gaps. The sleeve overlaps both roots axially. Neither leaf has
        # a forward extension that can swing through the liner.
        for inner in (False,True):
            angle = a+(.5*step if inner else 0)
            pivot = pt(angle,.108,.193) if inner else hinge
            tangent = Vector((-sin(angle),0,cos(angle)))
            leaf = Part(m,"J85_Feather"+label+"_%02d"%(2*i+int(inner)))
            profile = ([(.108,.193),(.15,.197),(.30,.202),(.377,.201),(.379,.2015)] if inner else
                       [(.108,.201),(.127,.205),(.215,.207),(.358,.216),(.381,NOZZLE_EXIT_RADIUS),
                        (.381,.210),(.37,.207)])
            rows = []
            for l,r in profile:
                row = []
                t = (l-.108)/.273
                width = mix(.414,.38,t) if inner else mix(.458,.396,t)
                for k,offset in ([(-1,-.002),(-.48,0),(.48,0),(1,-.002)] if inner else
                                 [(-1,-.002),(-.84,0),(.43,0),(.85,.001),(1,-.002)]):
                    end = l-(.006*abs(k)**4 if l>=.37 else 0)
                    if l==.108:
                        end+=.0065
                    index=(32+i%4) if inner else i+16*(side>0)
                    fraction=(l-.108)/.273
                    # Preserve area on the folded rear edge.
                    if not inner and l==.381:
                        fraction=.974 if r==NOZZLE_EXIT_RADIUS else .988
                    elif not inner and l==.37:
                        fraction=1.
                    row.append(leaf.vertex(pt(angle+step*width*k,end,r+offset),
                                           tile(index,fraction,k)))
                rows.append(row)
            leaf.strips(rows,"Equipment",inner)
            if formed:
                close_feather(leaf,rows,centre,inner)
            radial=Vector((cos(angle),0,sin(angle)))
            journal(s,leaf,pivot,tangent,radial,inner)
            if not inner:
                jack(m,s,leaf,pivot,tangent,radial,label[1:]+'_%02d'%(2*i))
            leaf.rig(pivot,"Nozzles",tangent,[0,-7.5])
    obj = s.emit()
    # Verification includes the socket and fixed heat shield and excludes
    # only the pivot hardware that intentionally captures the outer roots.
    obj.vertex_groups.new(name="Liner").add(list(range(liner_end)),1.,'REPLACE')


