# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Sills, bushed supports and waterlines of the free well doors."""
import bpy
import bmesh
import json
import math
from mathutils import Vector,Matrix,Quaternion
from f5e_exterior import wings_gear_stores as wg
from shop import X,Y,Z,SIDES,kit,turn,bolt,join,omit,split_sleeve,block,cable,eye_plate
from events import DOORS


def knuckle(moving,fixed,p,origin,axis,skin,up,offset,scale=1.):
    """A drive spindle keyed into the centre lug between fixed cheeks."""
    u=Vector(axis)
    q=p-origin
    l=scale
    split_sleeve(moving,q,u,(.0053*l,.010*l),(-.014*l,.014*l),18,
                     ['Cadmium','rim','white','aluminium','brass','steel'])
    # A stepped arm returns the turning cheek to the inner panel.
    a=skin-origin
    bend=q+up*(.009 if l<.9 else .018)*l+offset*.032*l
    wg.forging(moving,q+offset*.005*l+up*.002*l,bend,.011*l,.007*l,u)
    wg.forging(moving,bend,a,.009*l,.008*l,u)
    wg.forging(moving,a+up*.003,a-up*.009,.013,.015,u)
    for k in (-1,1):
        base=p+u*k*.021*l
        split_sleeve(fixed,base,u,(.0058*l,.0115*l),(-.0045*l,.0045*l),18,
                     ['brass','steel','rim','aluminium','brass','dark'])
        w=base-u*.004*l
        fixed.slab([w+up*f*l+offset*t*l for f,t in
                     ((.001,-.009),(.007,-.004),(.018,-.013),(.034,-.013),
                      (.036,-.022),(.014,-.023))],
                     u*.008*l,'Oleo','steel')
    # Through-shaft with retaining heads outside the two bushings.
    turn(moving,q,u,[(f*l,r*l) for f,r in
          ((-.032,.006),(-.03,.008),(-.027,.008),(-.027,.005),(.027,.005),
           (.027,.008),(.03,.008),(.032,.006))],14,
          ['steel','Cadmium','steel','Cylinder','steel','Cadmium','steel'],'dark')
    for k in (-1,1): bolt(moving,q+u*k*.032*l,k*u,.004*l,'steel')
    # The splined end runs inside a rotary drive, the other cheek carries
    # only the bushing and nut. The case reacts into the fixed abutment.
    end=1 if abs(u.y) else (1 if p.x>0 else -1)
    if .26<abs(p.x)<.29: end=1 if p.y>-2.0595 else -1
    axis=end*u
    split_sleeve(fixed,p,axis,(.0086*l,.014*l),(.025*l,.036*l),18,
                 ['brass','rim','Oleo','rim','steel','dark'])
    turn(fixed,p,axis,[(.035*l,.012*l),(.039*l,.014*l),(.046*l,.014*l),
         (.047*l,.012*l),(.049*l,.011*l)],16,['steel','Oleo','Cadmium','rim'],'steel')
    bolt(fixed,p+axis*.049*l,axis,.006*l,'steel')


def nose(objects):
    # 13 shows the inner face on the far side, 07 the plain outer face.
    # The short shield is behind the strut on the transverse aft bulkhead.
    f=objects['NoseDoor_Forward']
    aft=objects['NoseDoor_Aft']
    holder=objects['NoseBearing']
    omit(holder,lambda a,b,v: True)
    fixed=kit('NoseHinge')
    for side,_ in SIDES:
        split_sleeve(fixed,Vector((side*.124,3.0965,1.211)),X,(.024,.039),(-.0115,.0115),
                     20,['steel','rim','Oleo','rim','steel','Cadmium'])
    f.data.transform(Matrix.Translation((0,0,.009))@Matrix.Diagonal((-1,1,1,1)))
    f.data.flip_normals()
    f.location.x*=-1
    f.location.z-=.009
    m=kit('ForwardLink')
    for y in (3.3895,4.2435):
        knuckle(m,fixed,Vector((.147,y,.996)),f.location,Y,Vector((.065,y,1.037)),Z,-X)
    # Edge doubler, latch and door-mounted inspection aperture cover.
    for i,y in enumerate((3.438,3.919,4.299)):
        block(m,Vector((-.128,y,1.021))-f.location,(.028,.064,.011),'Oleo',.002)
        turn(m,Vector((-.139,y,1.028))-f.location,Z,
             [(-.004,.009),(.003,.01),(.006,.008)],12,'steel','dark')
        block(fixed,(-.149,y,1.048),(.021,.039,.014),'rim')
    for end in (-.11,.106):
        cable(m,[Vector((end,t,1.03))-f.location for t in (3.305,3.51,4.03,4.36)],
              .003,'rim')
    join(f,m)
    # Retain the sealed exterior belly curvature. Rebase in the undeformed,
    # gear-up frame, with distinct hinge axes and stops.
    origin=Vector((0,2.8895,.9825))
    aft.data.transform(Matrix.Translation(aft.location-origin))
    aft.location=origin
    shield=kit('Shield')
    for side,_ in SIDES:
        x=side*.089
        knuckle(shield,fixed,origin+X*x,origin,X,Vector((x,2.995,1.031)),Z,Y)
        # Riveted inner edge channel, pierced torsion bracket and upper pip pin.
        q=Vector((side*.092,3.079,1.038))-origin
        eye_plate(shield,q,X*side,Y,(.032,.022),.009,.008,'Oleo','aluminium')
        for y in (.028,-.028):
            wg.forging(shield,q+Y*y,q+Y*y*1.35-Z*.029,.005,.011,X)
        cable(shield,[Vector((side*.128,y,1.026))-origin for y in (2.926,3.09,3.25)],
              .004,'rim')
    turn(shield,Vector(),X,[(-.060,.008),(-.053,.009),(-.049,.006),(.049,.006),
              (.053,.009),(.060,.008)],14,['Cadmium','steel','Cylinder','steel','Cadmium'],'dark')
    join(aft,shield)
    join(holder,fixed)
    for obj,u in [(f,Y),(aft,X)]:
        law=json.loads(obj['ocs_motion'])
        deg,controlled=DOORS[obj.name]
        angle=0. if controlled else deg
        law.update(axis=wg.gl(u),travel=[0,deg],rest_degrees=angle,open_degrees=deg)
        obj['ocs_motion']=json.dumps(law,separators=(',',':'))
        obj.rotation_mode='QUATERNION'
        obj.rotation_quaternion=Quaternion(u,math.radians(angle))


def main_spindle(objects,side,label):
    holder=objects['MainBearing_'+label]
    omit(holder,lambda a,b,v:True)
    box=kit('Suspension')
    gear=objects['LandingGear_Main_'+label]
    m=kit('Axle')
    for k in (-1,1):
        axis=k*Y
        turn(m,Vector(),axis,[(.108,.029),(.126,.029),(.129,.021),
               (.205,.021),(.208,.018)],24,
               ['steel','rim','Cylinder','steel'],'rim')
        p=gear.location+axis*.189
        split_sleeve(box,p,axis,(.022,.037),(-.018,.018),28,
                     ['Cadmium','rim','Oleo','rim','steel','dark'])
        turn(box,p,axis,[(.021,.032),(.025,.032),(.029,.024)],
             20,['steel','Oleo'],'rim')
        bolt(box,p+axis*.029,axis,.013,'steel')
        for h in (-1,1):
            wg.forging(box,p+X*(.019*h)+Z*.022,p+X*(.039*h)+Z*.072,
                       .016,.012,Y,1.25)
    join(gear,m)
    join(holder,box)


def main(objects):
    for side,label in SIDES:
        main_spindle(objects,side,label)
        for center,part,rack,out,span,foot,h in [
                (.274,'MainDoor_Inboard','InboardBearing',1,.196,.114,.022),
                (1.731,'TrunnionDoor','CuffBearing',-1,.094,.057,.011)]:
            door=objects[part+'_'+label]
            holder=objects[rack+'_'+label]
            omit(holder,lambda a,b,v:True)
            fixed=kit('TorqueCase')
            mobile=kit('TorqueTube')
            scale=1. if out>0 else .66
            thickness=.014*scale
            # Offset the cuff shaft just beyond the outboard return. Its
            # arc then clears the leg shield in the locked-down pose.
            delta=Vector((side*.015 if out<0 else 0,0,-thickness))
            door.data.transform(Matrix.Translation(-delta))
            door.location+=delta
            for k in (-1,1):
                pivot=door.location+Y*(span*k)
                pad=Vector((side*(center+out*foot),pivot.y,wg.fair_z(center+out*foot)+h))
                knuckle(mobile,fixed,pivot,door.location,Y,pad,Z,X*(out*side),scale)
                if out>0:
                    block(mobile,pad-door.location-Z*.005,(.034,.041,.012),'Oleo',.004)
            if out>0:
                # Crush strip carried on the free door. The 6 mm joint is
                # otherwise open all the way to the bright tyre shoulder.
                seal=Vector((side*.5839,-2.0595,wg.fair_z(.583)+.0047))
                block(mobile,seal-door.location,(.0056,.671,.0046),'Hydraulic',.0008)
                turn(mobile,Vector(),Y,[(-.165,.006),(-.15,.006),(-.146,.008),(-.13,.008),
                  (-.129,.006),(.13,.006),(.131,.008),(.146,.008),(.15,.006),(.165,.006)],16,
                     ['steel','dark','aluminium','dark','rim','dark','aluminium','dark','steel'])
            join(door,mobile)
            join(holder,fixed)

# The long nose leaf has a cut-out through its inner stamping. In 13 the
# background shows through it. On 07 there is a cover with an aft hinge.
# Install the cover for powered inspection, preserving the folded return.
from door_stock import LAYOUT,A,B,HALF
stock_rim=wg.rim


def rim(s,outline,thickness=.009,first=True,last=True):
    if s.name!='NoseDoor_Forward':
        return stock_rim(s,outline,thickness,first,last)
    length=LAYOUT[s.name][3]
    def station(i,d,z):
        p,t,f=outline[i]
        other=outline[3-i][0]
        return (Vector(p).lerp(Vector(other),d/length)+Z*z,d/length,f)
    inside=abs(.5*(outline[0][0][0]+outline[1][0][0]))<HALF
    for a,b in [(0.,A),(A,B),(B,length)]:
        seat=inside and a==A
        z0,z1=(.0022,.0048) if seat else (0.,thickness)
        path=((0,a),(1,a),(1,b),(0,b))
        lower=[s.vertex(v,wg.uv(586+1415*u,1411+320*f))
               for v,u,f in (station(i,d,z0) for i,d in path)]
        upper=[s.vertex(v,wg.door_uv(u,f)) for v,u,f in (station(i,d,z1) for i,d in path)]
        s.face(lower,'Equipment')
        s.face(upper,'Equipment',True)
        # Close the two sheet edges only at the perimeter and the reveal.
        edges=[a==0 or (inside and a==B),last or (a==A and not inside and
                   abs(outline[1][0][0]+HALF)<1e-5),b==length or (inside and b==A),
                   first or (a==A and not inside and abs(outline[0][0][0]-HALF)<1e-5)]
        for i,close in enumerate(edges):
            if close:
                j=(i+1)%4
                s.face([lower[i],upper[i],upper[j],lower[j]],'steel')


def inner(s,corner):
    # Work in the undeformed, original mould frame, before the handed flip.
    length=LAYOUT[s.name][3]
    def p(d,x,h):
        return Vector(corner(d/length,.5+x/.285))+Z*h
    # Carry the ribs around the cut-out. A smooth-edge inner tray separates
    # each of the two full cells from the local aperture reinforcement.
    for a,b in ((.04,A-.013),(B+.013,length-.04)):
        for x in (-.109,.109):
            k=math.copysign(1,x)
            rows=[]
            for d in (a,a+.009,b-.009,b):
                f=.37 if d==a or d==b else 1.
                rows.append([s.vertex(p(d,x+dx*k,.006+h*f)) for dx,h in
                     [(-.014,0),(-.009,.014),(-.008,.015),(.008,.015),(.01,.014),(.013,0)]])
            s.strips(rows,'Oleo',k>0,True,'rim')
    for d in (.085,.448,A-.013,B+.013,.953):
        rows=[]
        for i in range(-3,4):
            rows.append([s.vertex(p(d+dd,i*.0375,.006+h)) for dd,h in
                     [(-.013,0),(-.01,.012),(-.008,.013),(.008,.013),(.01,.012),(.013,0)]])
        s.strips(rows,'Oleo',False,True,'rim')
        for x in (-.097,.097):
            bolt(s,p(d,x,.019),Z,.004,'steel')
    # Vertical returns down into the recess are visible from both shoulders.
    for x in (-HALF-.007,HALF+.007):
        k=math.copysign(1,x)
        rows=[[s.vertex(p(d,x+dx*k,h)) for dx,h in
               [(-.007,.006),(-.007,.018),(-.005,.02),(.005,.02),(.007,.017),(.007,.006)]]
               for d in (A-.003,B+.003)]
        s.strips(rows,'rim',k>0,True,'Oleo')
    for k in range(-2,2):
        x=.0375*k
        a,b=p(B-.0008,x,-.0006),p(B-.0008,x+.0365,-.0006)
        s.rod(a,b,.0037,'aluminium' if k%2 else 'steel',12,caps=True)
    # Resilient stops and the rib-mounted keep distinguish the two sides.
    for x in (-.043,.043):
        q=p(.479,x,.007)
        block(s,q+Z*.0029,(.059,.067,.006),'Hydraulic',.0021)
        for d in (-.016,.016):
            bolt(s,q+Y*d+Z*.006,Z,.003,'dark')
    q=p(A-.012,.031,.019)
    block(s,q+Z*.002,(.045,.021,.006),'steel',.002)
    turn(s,q+Z*.005,Z,[(0,.01),(.002,.01),(.004,.007)],14,['Cadmium','steel'],'dark')


def skins(objects):
    for n,ob in objects.items():
        name=n.removesuffix('_L').removesuffix('_R')
        if name not in LAYOUT:continue
        a,b,scale,w,h=LAYOUT[name]
        mesh=ob.data
        uv=mesh.uv_layers.active
        count=0
        for face in mesh.polygons:
            if face.normal.z>-.85 or mesh.materials[face.material_index].name!='Equipment':continue
            old=(1-uv.data[face.loop_start].uv[1])*2048
            if not (1400<=old<=1732 or (name=='TrunnionDoor' and 890<=old<=1129)):continue
            for j in face.loop_indices:
                v=mesh.vertices[mesh.loops[j].vertex_index].co
                if name.startswith('Nose'):
                    x,y=(0. if name.endswith('Forward') else .390)-v.y,v.x+(.297 if name.endswith('Forward') else .15)
                else:
                    x=abs(ob.location.x+v.x)-{'MainDoor_Inboard':.279,'MainDoor_Strut':.589,
                                                   'TrunnionDoor':1.605}[name]
                    y=h*.5-v.y
                assert -.001<x<w+.001 and -.001<y<h+.001,(name,v,x,y)
                uv.data[j].uv=wg.uv(a+scale*x,b+scale*y)
            count+=1
        assert count,(name,'exterior')
        mesh.update()
