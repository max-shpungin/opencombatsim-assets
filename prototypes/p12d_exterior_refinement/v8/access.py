# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Recessed ground air service and paired underside purge doors. Metres RFU."""
import math
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from f5e_exterior import F5E
from f5e_exterior import wings_gear_stores as wg
from shop import X,Y,Z,SIDES,kit,turn,bolt,split_sleeve,cable,block,motion,paint


class Pocket:
    """Sample the original loft and press a new folded return into its opening."""
    def __init__(self,tree,x,d,w,l):
        self.tree=tree
        self.x,self.d,self.w,self.l=x,d,w,l

    def at(self,u,v,dz=0):
        origin=Vector(F5E.point(self.x+u*self.w,self.d-v*self.l,.65))
        hit=self.tree.ray_cast(origin,Z)[0]
        assert hit is not None,(self.x,self.d,u,v)
        return hit+Z*dz

    def window(self,z):
        return self.x-.5*self.w,self.x+.5*self.w,self.d-.5*self.l,self.d+.5*self.l,z

    def rim(self,s,path,cap='dark',nx=12,ny=12,inside=True):
        # Press the flange into the parent skin at the outer edge. The
        # inner reveal is visible behind the leaf in its closed position.
        rings=[]
        for inset,h,mat in path:
            a,b=.5-inset/self.w,.5-inset/self.l
            row=[]
            for i in range(nx): row.append(s.vertex(self.at(a*(2*i/nx-1),-b,h)))
            for i in range(ny): row.append(s.vertex(self.at(a,b*(2*i/ny-1),h)))
            for i in range(nx): row.append(s.vertex(self.at(a*(1-2*i/nx),b,h)))
            for i in range(ny): row.append(s.vertex(self.at(-a,b*(1-2*i/ny),h)))
            if rings: s.bridge(rings[-1],row,mat,inside,True)
            rings.append(row)
        if cap:
            tile(s,self.at,(a,b),path[-1][1],cap,True,nx,ny)

    def leaf(self,s,gap,thick,skin,inside,nx,ny):
        a,b=.5-gap/self.w,.5-gap/self.l
        tile(s,self.at,(a-.001/self.w,b-.001/self.l),-.0006,skin,True,nx,ny)
        tile(s,self.at,(a-.001/self.w,b-.001/self.l),thick,inside,False,nx,ny)
        self.rim(s,[(gap+.001,-.0006,None),(gap,.0006,'rim'),
                  (gap,thick-.001,'steel'),(gap+.001,thick,'rim')],False,nx,ny,False)


def tile(s,fn,half,h,mat,down,nx,ny):
    a,b=half
    rows=[]
    for j in range(ny+1):
        v=b*(2*j/ny-1)
        row=[s.vertex(fn(a*(2*i/nx-1),v,h)) for i in range(nx+1)]
        rows.append(row)
    s.strips(rows,mat,down)


def journal(fixed,mobile,o,u,v,length,scale):
    # Alternating fixed and turning knuckles with a continuous pin.
    span=length/2
    r=.004*scale
    for index,(lo,hi) in enumerate([(-.99,-.65),(-.62,-.24),(-.21,.21),(.24,.62),(.65,.99)]):
        s=mobile if index%2 else fixed
        split_sleeve(s,o,u,(r*.58,r*1.38),(lo*span,hi*span),20,
                     ['steel','rim','aluminium','rim','dark','Cadmium'])
        sign=1 if index%2 else -1
        # Bent leaves return to the moving lid and the outboard surround.
        w=o+u*(span*(lo+hi)/2)
        high=.018 if scale<.9 else .012
        s.slab([w+sign*v*dx*scale+Z*h-u*((hi-lo)*span*.35) for dx,h in
               ((.003,-.002),(.004,.0025),(.013,high-.002),(.021,high),
                (.021,high-.003),(.015,high-.005))],u*((hi-lo)*span*.70),'steel','aluminium')
    fixed.rod(o-u*span,o+u*span,r*.53,'Cylinder',20,caps=True)
    for k in (-1,1):
        turn(fixed,o+u*span*k,u*k,[(0,r*1.5),(.002*scale,r*1.49),(.003*scale,r)],
             16,['Cadmium','steel'],'rim')


def startup(p):
    fixed=kit('Fittings_StarterDoor')
    mobile=kit('Starter_leaf')
    p.rim(fixed,[(-.011,.002,None),(-.009,-.001,'rim'),(-.005,-.0015,'aluminium'),
          (0,-.001,'rim'),(.001,.002,'steel'),(.001,.021,'Gunmetal'),(.004,.029,'rim'),
          (.014,.046,'Primer'),(.017,.091,'Primer'),(.023,.110,'Graphite')],'Gunmetal')
    p.leaf(mobile,.0048,.0065,'FieldGrey','Primer',8,12)
    # Knuckles lie outside the loft with a 2 mm return to the wet side.
    a,b=p.at(-.505,-.46,-.009),p.at(-.505,.46,-.009)
    u=(b-a).normalized()
    hub=(a+b)/2
    journal(fixed,mobile,hub,u,X,(b-a).length,1.)
    # Folded angle perimeter, two pressed cross webs and local doubler.
    for x in (-.407,.421):
        mobile.slab([p.at(x,v,h) for v,h in
                    ((-.43,.006),(-.41,.016),(.41,.016),(.43,.006))],X*.007,'Primer','rim')
    for v in (-.352,.096,.402):
        mobile.slab([p.at(x,v,h) for x,h in
                    ((-.41,.006),(-.389,.018),(.402,.018),(.417,.006))],Y*.006,'Primer','Oleo')
    # Inset VEN actuator access is part of the moving starter door.
    inset=p.at(.12,-.16)
    block(mobile,inset-Z*.0005,(.119,.139,.005),'Gunmetal',.003)
    block(mobile,inset-Z*.0014,(.113,.133,.0056),'FieldGrey',.0025)
    block(mobile,inset+Z*.009,(.136,.156,.009),'Primer',.003)
    for k in (-1,1):
        q=p.at(.381,k*.362)
        turn(mobile,q,-Z,[(-.01,.011),(.001,.011),(.002,.008)],18,['rim','aluminium'],'steel')
        block(mobile,q-Z*.002,(.010,.0017,.0008),'Gunmetal',.0002)
        q=inset+Y*k*.051+X*.040
        bolt(mobile,q-Z*.0045,-Z,.005,'steel')
        mobile.rod(inset-X*.056+Y*(k*.043-.016)-Z*.004,
                   inset-X*.056+Y*(k*.043+.016)-Z*.004,.0025,'steel',10,caps=True)
        for j in (-.31,.24):
            bolt(mobile,p.at(j,.40*k,.007),Z,.0042,'steel')
    for v in (-.43,-.055,.43):
        for k in (-.525,.525):
            bolt(fixed,p.at(k,v,-.0016),-Z,.004,'steel')
    # Graphite packing, rolled lead-in, bayonet lugs, sleeve and wire guard.
    q=p.at(.052,.062,.026)
    turn(fixed,q,Z,[(.074,.095),(.066,.101),(.060,.094),(.060,.077),
        (.045,.074),(.043,.078),(.026,.078),(.024,.070),(.004,.071),
        (0,.068),(-.001,.062),(.001,.059),(.007,.059),(.010,.056),
        (.019,.056),(.020,.060),(.069,.060),(.073,.055)],48,
        ['Primer','rim','aluminium','steel','Gunmetal','Cadmium','rim','steel',
         'Cylinder','aluminium','Cylinder','rim','Packing','Packing','Gunmetal','Gunmetal','dark'])
    turn(fixed,q,Z,[(.069,.058),(.072,.056)],40,'Gunmetal','Depth')
    for j in range(12):
        angle=j*math.tau/12
        radial=X*math.cos(angle)+Y*math.sin(angle)
        side=Z.cross(radial)
        bolt(fixed,q+radial*.087+Z*.059,-Z,.005,'steel')
        if j%4==0:
            fixed.slab([q+radial*r+Z*h-side*.011 for r,h in
                     ((.069,.009),(.076,.009),(.081,.014),(.081,.02),(.069,.021))],
                     side*.022,'Cadmium','steel')
    # The wire ends seat in a turned annulus at the back of the bore.
    split_sleeve(fixed,q,Z,(.054,.0604),(.060,.068),48,
                 ['steel','rim','Gunmetal','steel','rim','Cylinder'])
    for s in (-1,1):
        for i in range(-4,5):
            h=.0095*i
            r=math.sqrt(.0575**2-h*h)
            v=X if s>0 else Y
            c=q+h*Z.cross(v)+Z*(.064+.0012*s)
            fixed.rod(c-v*r,c+v*r,.00095,'steel',7)
    # The coupling is deliberately deep enough for the rim of a real hose.
    c=p.at(-.24,-.248,.068)
    cable(fixed,[c+X*.063+Z*.046,c+X*.029,c,c-Y*.044,c-Y*.056+Z*.04],.008,'Hydraulic')
    for n,v in ((c-Y*.038,Y),(c+X*.041+Z*.016,(X*.034+Z*.046).normalized())):
        turn(fixed,n,v,[(-.005,.011),(.005,.011)],10,'Cadmium','rim')
    fixed.emit()
    leaf=mobile.emit(hub)
    motion(leaf,'StarterService',u,0,94.,inspection='manual opening',coupling_rfu=list(q))
    # Inspection-only void gauge. Kept out of the aircraft derivatives.
    gauge=kit('ServiceGauge_Air')
    turn(gauge,q,-Z,[(.0015,.0815),(.010,.090),(.071,.090),(.075,.071),(.26,.071)],40,
         ['steel','rim','dark','Hydraulic'],'rim')
    gauge.emit()


def vent(p,side,label,intake):
    part='Intake' if intake else 'Exhaust'
    name='Purge_'+part+'_'+label
    s=kit('PurgeBox_'+part+'_'+label)
    leaf=kit(name)
    p.rim(s,[(-.009,.002,None),(-.006,-.001,'rim'),(-.001,-.001,'FieldGrey'),
             (.0005,.002,'steel'),(.0005,.011,'Gunmetal'),(.003,.015,'dark'),
             (.007,.046,'Graphite'),(.011,.058,'Gunmetal')],'Depth',8,10)
    p.leaf(leaf,.0041,.0043,'FieldGrey','Graphite',8,10)
    sign=1 if intake else -1
    # Intakes face the incoming flow. Exhaust exits face aft.
    a,b=[p.at(f,-.499*sign,-.016) for f in (-.465,.465)]
    u=(b-a).normalized()
    hub=(a+b)/2
    journal(s,leaf,hub,u,Y*sign,(b-a).length,.79)
    # Visible cheek returns give the scoop a thin but supported edge.
    for x in (-.383,.383):
        leaf.slab([p.at(x,sign*v,h) for v,h in
             ((-.311,.003),(-.287,.011),(.346,.024),(.411,.013),(.413,.003))],
             .0038*X,'rim','aluminium')
    for x in (-.32,.32):
        bolt(leaf,p.at(x,.34*sign,-.0008),-Z,.003,'steel')
    for i in range(6):
        v=i*.122-.304
        a,b=p.at(-.432,v,.042),p.at(.432,v,.042)
        s.slab([a,b,b+sign*Y*.008+Z*.006,a+sign*Y*.008+Z*.006],Z*.0018,'dark','aluminium')
    s.emit()
    obj=leaf.emit(hub)
    motion(obj,'Vent'+part,u,0,(-31 if intake else 25.5),inspection='underside pair')


def deflector_drive(objects):
    # Keep both existing stamped ears and the documented group and axes.
    # The holes are reliefs. The long edge takes torque through a short
    # keyed shaft, whose protruding index mark travels with the leaf.
    from shop import join,omit
    import json
    from machining import bores
    fixed=objects['Fittings']
    relief=[]
    for side,key in SIDES:
        obj=objects['GunGasDeflector_'+key]
        x,z,my=json.loads(obj['ocs_motion'])['axis']
        axis=Vector((x,-my,z))*side
        m=kit('RotaryDrive')
        rotor=kit('DriveKey')
        # Former hinge cylinders intersected the turning edge. Transfer
        # torque from outside the exposed span of the moving panel.
        assert omit(fixed,lambda a,b,v: .310<side*a.x<.320 and .310<side*b.x<.320 and
                    4.86<a.y<b.y<5.09 and 1.42<a.z<b.z<1.53 and b.x-a.x<.008)
        for sign,heel in [(-1,.107),(1,.092)]:
            u=axis*sign
            o=obj.location
            relief.append((o.copy(),u,heel-.0415,heel+.017,.00285,10))
            split_sleeve(m,o,u,(.00195,.0052),(heel,heel+.017),18,
                         ['steel','rim','Gunmetal','steel','dark','brass'])
            turn(m,o,u,[(heel+.017,.005),(heel+.019,.0052),(heel+.021,.003)],
                14,['rim','Cadmium'],'steel')
            turn(rotor,Vector(),u,[(heel-.041,.0016),(heel-.035,.0023),
                (heel-.029,.0023),(heel-.028,.00165),(heel+.016,.00165)],18,
                ['steel','Gunmetal','aluminium','steel'],'dark')
        join(fixed,m)
        join(obj,rotor)
    bores(objects['Airframe'],relief)


def install(objects):
    paint('FieldGrey',(.272,.310,.352),.535,.19)
    obj=objects['Airframe']
    tree=BVHTree.FromPolygons([v.co for v in obj.data.vertices],
                      [t.vertices[:] for t in obj.data.loop_triangles],all_triangles=True)
    pocket=Pocket(tree,-.309,12.042,.276,.482)
    windows=[pocket.window(1.184)]
    startup(pocket)
    for side,label in SIDES:
        for intake,d,l in ((True,3.576,.188),(False,3.816,.158)):
            p=Pocket(tree,side*.285,d,.121,l)
            windows.append(p.window(1.245))
            vent(p,side,label,intake)
    wg.open_skin(obj,F5E,windows)
    deflector_drive(objects)
