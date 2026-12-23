# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Independent tyre, swivel, stroke, scissor and gland hardware, authored in RFU."""
import bpy
import json
import math
from mathutils import Vector, Matrix
from f5e_exterior import wings_gear_stores as wg
from shop import kit, paint, turn, X, Y, Z, SIDES, bolt, split_sleeve, cable, block
from suspension import joint_frame,scissors,flexline,plane

PART=wg.Part
D=math.tau


def finish():
    for name,rgb,rough,metal in [
            ('Sidewall',(.029,.031,.036),.74,0.),('Tread',(.038,.04,.043),.8,0.),
            ('Sipes',(.009,.010,.011),.9,0.),('Hydraulic',(.016,.018,.023),.62,.1),
            ('Packing',(.044,.027,.016),.58,.03),('Cadmium',(.34,.255,.133),.35,.73),
            ('Cylinder',(.423,.467,.491),.21,.92),('Oleo',(.495,.52,.51),.4,.24),
            ('Primer',(.163,.173,.116),.44,.29)]:
        paint(name,rgb,rough,metal)


def wheels(m,tag,axle,pivot,side,stroke):
    nose=tag=='Nose'
    r=.205 if nose else .29
    moving=PART(m,'Wheel_'+tag)
    # Preserve the v7 dished forging, spoked webs and discs. Remove the
    # old circular casing and stationary brake bridge from the rotor.
    old=PART(m,'Stock')
    if not nose:
        stator=PART(m,'BrakeBridge_'+tag)
        old.rod,old.slab=stator.rod,stator.slab
    tyre_end=wg.wheel(old,Vector(),side,r)
    if not nose:
        bridge=stator.emit(parent=stroke)
        bridge.location=axle-pivot
    start=0
    for face,shader in zip(old.faces,old.shaders):
        tex=old.uv[start:start+len(face)]
        start+=len(face)
        if min(face)<tyre_end: continue
        vs=[old.verts[i] for i in face]
        moving.face([moving.vertex(p,uv) for p,uv in zip(vs,tex)],shader)
    n=96
    # Rotate the marked inner shoulder with the rim. The axisymmetric
    # grooved tread has its own load field. The footprint stays on the ramp.
    for sign in (-1,1):
        x=sign*side
        rows=[]
        for f,(u,v) in enumerate(((.216,.506),(.242,.528),(.256,.548),(.259,.562),
                  (.268,.572),(.285,.63),(.291,.681),(.289,.729),(.285,.756),(.283,.765))):
            row=[]
            for j in range(n+1):
                a=D*j/n
                y=1787-42*(v-.506)/.259
                row.append(moving.vertex(Vector((u*x,math.cos(a)*v,math.sin(a)*v))*r,
                   wg.uv(23+1000*(j if x<0 else n-j)/n,y)))
            rows.append(row)
        moving.strips(rows,'Equipment',x>0)
        for u,v in ((.257,.559),(.291,.693),(.289,.735)):
            turn(moving,Vector(),X*x,[(r*u-.001,v*r-.001),(r*u+.0006,v*r),(r*u-.001,v*r+.001)],
                 n,'Sidewall')
    wheel=moving.emit(parent=stroke)
    wheel.location=axle-pivot
    wheel['loaded_radius_m']=r
    casing=PART(m,'Carcass_'+tag)
    # Shoulder turn, stepped ribs and full-depth grooves. Retain the
    # established loaded radius and nominal axle position.
    section=[(-.283,.765),(-.271,.804),(-.247,.86),(-.220,.914),
             (-.196,.956),(-.176,.983),(-.157,.996),(-.145,1.)]
    run=list(section)
    for x in (-.117,-.039,.039,.117):
        run.extend([(x-.015,1.),(x-.01,.996),(x-.005,.969),
                    (x+.005,.969),(x+.01,.996),(x+.015,1.)])
    run.extend([(-x,y) for x,y in section[::-1]])
    rows=[]
    free={}
    extra=.009 if nose else .012
    for u,v in run:
        row=[]
        for j in range(n):
            theta=D*j/n
            radius=r*v+extra*wg.mix(0,1,max(0.,min(1.,(v-.765)/.21)))
            y,z=radius*math.cos(theta),radius*math.sin(theta)
            # Only the local shoulder moves. Broad flat at the centre,
            # with progressively less deflection out toward the sidewall.
            weight=max(0.,min(1.,(-math.sin(theta)-.757)/.243))
            foot=min(1.,max(0.,(v-.765)/.13))
            spread=(1.-min(1.,abs(y)/(.56*r))**2)**2
            width=r*u*(1+.093*foot*weight*spread)
            delta=max(0.,-(r+extra)*math.sin(theta)-r)
            p=Vector((r*u,y,z))
            id_uv=casing.vertex((width,y,z+delta*foot))
            free[id_uv[0]]=p
            row.append(id_uv)
        rows.append(row)
    names=[]
    for i in range(len(rows)-1):
        if i<6 or i>=len(rows)-7: mtl='Sidewall'
        elif max(abs(run[i][0]),abs(run[i+1][0]))<.155 and min(run[i][1],run[i+1][1])<.99:
            mtl='Sipes'
        else: mtl='Tread'
        names.append(mtl)
    casing.strips(rows,names,loop=True)
    tyre=casing.emit(parent=stroke)
    tyre.location=axle-pivot
    tyre.shape_key_add(name='Loaded')
    unloaded=tyre.shape_key_add(name='Airborne')
    for i,p in free.items(): unloaded.data[i].co=p
    unloaded.value=0.  # Static three-point attitude is the loaded shape.
    tyre['deflection_m']=extra
    tyre['loaded_radius_m']=r
    tyre['contact_axis']='Z'
    return wheel,tyre


def scissor_hardware(m,tag,upper,lower):
    from suspension import local
    axis,x,l,side=local(tag)
    a,b,joint,length=scissors(tag)
    # Pins carried in lower casting and upper gland. Each fork straddles
    # the other link in a different lateral plane along the pin.
    for start,base,width,kind in ((a,upper,.027,'ScissorTop_'),(b,lower,.011,'ScissorFoot_')):
        for k in (-1,1):
            q=start+x*(.038*k)
            base.slab([q+axis*h+Y*v for h,v in
                    ((-.021,.038),(-.016,-.004),(-.009,-.014),(.008,-.015),
                     (.016,-.006),(.026,.047))],x*k*.007,'Oleo','rim')
        turn(base,start,x,[(-.048,.010),(-.045,.012),(-.038,.012),(-.038,.007),
             (.038,.007),(.038,.012),(.045,.012),(.048,.010)],16,
             ['steel','Cadmium','steel','piston','steel','Cadmium','steel'],'dark')
        for k in (-1,1): bolt(base,start+k*.048*x,k*x,.007,'steel')
        arm=PART(m,kind+tag)
        for k in (-1,1):
            off=X*k*width
            wg.forging(arm,off+Z*.012,off+Z*(length-.012),.0064,.014,X,.79)
            for z in (0,length):
                split_sleeve(arm,off+Z*z,X,(.00745,.015),(-.007,.007),16,
                       ['steel','rim','white','rim','steel','Cadmium'])
        if kind=='ScissorFoot_':
            q=Z*length
            turn(arm,q,X,[(-.046,.011),(-.037,.011),(-.037,.007),(.037,.007),
                          (.037,.011),(.046,.011)],16,['rim','steel','piston','steel','rim'],'dark')
            for k in (-1,1): bolt(arm,q+k*.046*X,k*X,.008,'steel')
            arm.rod(-X*.011+Z*.051,X*.011+Z*.051,.008,'white',12)
        obj=arm.emit()
        obj['length_m']=length
        obj['pins_rfu']=[list(a),list(b)]
    # Keep the braided run seated in the two rotating swages. Each
    # ferrule covers the adjoining short bends even at full compression.
    run=flexline(tag)
    _,normal=plane(tag)
    inward=normal*side
    for p,boss in ((run[0],upper),(run[-1],lower)):
        q=p+inward*.014
        stem=axis*q.dot(axis)
        boss.rod(q,stem+(q-stem).normalized()*.037,.006,'Cadmium',8,caps=True)
        turn(boss,p,inward,[(-.011,.006),(-.009,.007),(-.008,.007),(-.008,.0043),
                (.008,.0043),(.009,.009),(.017,.009),(.021,.006)],14,
                ['steel','Cadmium','steel','Cylinder','steel','Cadmium','steel'],'dark')
        bolt(boss,p-inward*.011,-inward,.004,'steel')
    for i,(a,b) in enumerate(zip(run,run[1:])):
        s=PART(m,f'Flex_{tag}_{i:02}')
        d=(b-a).length
        last=i==len(run)-2
        u=.008 if not i else -.0017
        v=d-.008 if last else d+.0017
        turn(s,Vector(),Z,[(u,.0057),(u+.003,.0059),(v-.003,.0059),(v,.00575)],
                 12,'Hydraulic','Hydraulic')
        if i:
            turn(s,Vector(),Z,[(-.003,.0045),(-.001,.0063),(.001,.0063),(.003,.0058)],
                     12,'Hydraulic')
        if not i or last:
            split_sleeve(s,Z*(d if last else 0),X,(.0047,.0105),(-.006,.006),16,
                         ['steel','Cadmium','rim','Cadmium','steel','dark'])
            start=.009 if not i else d-.019
            turn(s,Vector(),Z,[(start,.0065),(start+.001,.0072),(start+.008,.0072),
                     (start+.010,.0058)],10,['steel','rim','Cadmium'])
        obj=s.emit()
        obj['length_m']=d


def lower_fork(m,s,tag,p,loc,axis,side,pivot,axle,fork):
    nose=tag=='Nose'
    if nose:
        fork=fork+Z*.014
        # Sloped webs, crown yoke, split axle bosses and bottom gland.
        # The fork and axle always steer and compress together.
        for k in (-1,1):
            q=axle+X*(k*.077)
            a=k*X
            wg.forging(s,q+Z*.242-Y*.006,q+Z*.023,.0117,.038,X,.66)
            wg.forging(s,q+Z*.241-Y*.006,fork+X*(k*.032)+Z*.012,.016,.025,Y,1.23)
            s.rod(q-a*.014,q+a*.014,.027,'rim',18,caps=True)
            turn(s,q,a,[(.011,.025),(.014,.024),(.015,.019),(.020,.019),(.023,.015)],
                 16,['Oleo','aluminium','Cadmium','steel'],'dark')
            bolt(s,q+a*.023,a,.011,'steel')
            s.rod(q+a*.025-Y*.011,q+a*.025+Y*.011,.0014,'brass',8,caps=True)
        turn(s,fork+Z*.006,X,[(-.081,.020),(-.065,.026),(-.04,.033),(.04,.033),
                  (.065,.026),(.081,.020)],20,['steel','Oleo','rim','Oleo','steel'],'Oleo')
        s.rod(axle-X*.094,axle+X*.094,.0138,'steel',16)
    else:
        x=X*side
        q=p(1.779,0,.29)
        # The circular shank becomes the cast ankle around the through axle.
        # Carry its two flats right around the bottom of the journal. No
        # intersecting barrel on the exposed side face of the forging.
        rows=[]
        dims=[(364,34,34,1),(348,39,39,1),(342,39,39,1),(332,36,36,1),
              (307,34,34,1),(260,32,32,1),(129,32,32,1),(92,32.4,33,.94),
              (72,32,34,.88),(57,31,36,.76),(42,30.6,39,.64),(28,30.5,42,.50),
              (16,30.5,43.7,.44),(0,30.5,44,.41)]
        dims+=[(-44*math.sin(a),30.5-2.3*(1-math.cos(a)),44*math.cos(a),.41)
               for a in (i*math.pi/26 for i in range(1,13))]
        def pow_signed(v,g):
            return math.copysign(abs(v)**g,v) if abs(v)>1e-6 else 0.
        for z,rx,ry,g in dims:
            rows.append([s.vertex(q+(X*rx*pow_signed(math.cos(t),g)
                     +Y*ry*pow_signed(math.sin(t),g)+Z*z)*.001)
                     for t in (i*D/36 for i in range(36))])
        s.strips(rows,['steel','rim','Oleo']+['Oleo']*(len(rows)-4),True,True,'Oleo')
        turn(s,q,x,[(-.044,.022),(-.042,.027),(-.040,.027),(-.039,.033),
                 (-.037,.035),(-.032,.037),(-.029,.038),(-.028,.026),(.028,.026),
                 (.029,.037),(.034,.037),(.044,.032),(.046,.029),(.173,.027)],32,
                 ['steel','Packing','rim','Oleo','Oleo','Oleo','Oleo','Oleo','Oleo',
                  'Oleo','rim','steel','steel'],'dark')
        turn(s,q,-x,[(.043,.017),(.044,.019),(.046,.019),(.047,.017)],24,
                 ['steel','Cadmium','steel'],'steel')
        turn(s,q,-x,[(.046,.016),(.047,.017),(.054,.017),(.055,.015)],6,
                 ['steel','steel','Cadmium'],'steel')
        turn(s,q,-x,[(.054,.0095),(.058,.0095),(.059,.0085)],20,'steel','dark')
        s.rod(q-x*.056-Y*.016,q-x*.056+Y*.019,.0014,'brass',9,caps=True)
        cable(s,[q-x*.056-Y*.016,q-x*.053-Y*.018,q-x*.048-Y*.017],.0012,'brass',8)
        # Rigid line, P clips and a compression union at the caliper.
        path=flexline(tag)
        cable(s,[pivot+path[-1]+plane(tag)[1]*side*.016,loc(.844,-.066,.026),loc(.887,-.063,-.014),p(1.755,-.044,.61),
                 p(1.759,-.045,.469),p(1.765,-.074,.402),p(1.782,-.091,.36),
                 p(1.826,-.104,.332)],.005,'Hydraulic',10)
        for z in (.563,.478):
            q=p(1.757,-.044,z)
            s.rod(p(1.779,-.014,z),q,.009,'Cadmium',10)
            turn(s,q,-Z,[(-.009,.008),(-.005,.009),(.006,.009),(.009,.007)],10,
                 ['steel','Oleo','steel'])
        q=p(1.824,-.104,.332)
        turn(s,q,x,[(-.005,.008),(.001,.011),(.01,.011),(.017,.008)],
             8,['steel','Cadmium','steel'],'Hydraulic')


def leg(m,side=1,label='_Nose'):
    from suspension import local,attachments
    finish()
    m.mats.update({mat.name:mat for mat in bpy.data.materials})
    nose=label=='_Nose'
    tag='Nose' if nose else 'Main'+label
    axis,x,l,_=local(tag)
    d=m.axle if nose else wg.MAIN_AXLE_D
    def point(x,q,z):
        return Vector(m.frame.point(side*x,d+q,z))
    pivot=point(0 if nose else wg.PIVOT,0,wg.NOSE_Z if nose else wg.LEG_Z)
    def p(x,q,z):
        return point(x,q,z)-pivot
    def loc(f,off=0.,dx=0.):
        return axis*(f*l)-Y*off+X*(side*dx)
    fork=loc(1)
    axle=p(0 if nose else wg.TREAD,0,.205 if nose else .29)
    fixed=PART(m,'LandingGear_'+tag)
    if nose:
        # The hike is a separate telescope above the rotating fork barrel.
        turn(fixed,pivot,X,[(-.132,.023),(-.108,.023),(-.108,.042),(-.092,.047),
               (.092,.047),(.108,.042),(.108,.023),(.132,.023)],20,
              ['steel','dark','aluminium','rim','aluminium','dark','steel'],'steel')
        turn(fixed,pivot,-Z,[(0,.051),(.044,.051),(.069,.042),(.11,.041),(.11,.039),
                (.232,.039),(.234,.047),(.25,.047),(.253,.041),(.26,.041),(.262,.049),
                (.287,.049),(.294,.041),(.307,.041),(.311,.036),(.311,.0364),(.142,.0364)],
                22,['Oleo','rim','white','steel','Oleo','rim','white','dark','steel','grey',
                'Oleo','rim','steel','Cadmium','Packing','dark'])
        wg.wrap(fixed,pivot,-Z,[(.118,.0395),(.218,.0395)],20,(71,1411,656,1730))
        for k in (-1,1):
            fixed.rod(pivot+loc(.071,.12,k*.068),pivot+loc(.325,.031,k*.032),.019,'rim',12,.013)
            fixed.rod(pivot+loc(.071,.12,k*.068),pivot+loc(.071,0,k*.03),.015,'steel')
        wg.ram(fixed,pivot+loc(.136,.016,-.045),pivot+loc(.381,.041,-.045),.017)
        fixed.rod(pivot+loc(.381,.041,-.055),pivot+loc(.381,.036,-.025),.012,'brass',10,caps=True)
        cable(fixed,[pivot+v for v in (loc(.071,-.038,.024),loc(.123,-.056,.029),
                  loc(.355,-.056,.029),loc(.384,-.044,.029))],.005,'Hydraulic',9)
        for t in (.155,.287,.38):
            fixed.rod(pivot+loc(t,-.058,.029),pivot+loc(t,-.025,.018),.0085,'Cadmium',9,caps=True)
        gear=fixed.rig(pivot,'Gear',X,[0,94],'ext_tricycle_gear_and_speedbrakes')
        for key,fraction,r,top,bottom in [('NoseStage',.5,.035,.109,.314),('NoseRam',1.,.030,.114,.321)]:
            s=PART(m,key)
            turn(s,Vector(),-Z,[(top,r),(bottom-.011,r),(bottom-.010,r+.001),
                 (bottom-.003,r+.001),(bottom,r),(bottom,r-.0026),(top,r-.0026)],20,
                 ['Cylinder','steel','Oleo','rim','Packing','dark'])
            # Nested elbows meet a rotary union on the yoke.
            s.rod((.029,.05,-top),(.029,.05,-bottom),.005 if fraction<1 else .003,'steel',10)
            s.rod((.029,.05,-bottom),(.021,.031,-bottom),.006,'Cadmium',9,caps=True)
            obj=s.emit(parent=gear)
            obj['hike_fraction']=fraction
    else:
        turn(fixed,pivot,axis,[(0,.057),(.064,.055),(.076,.047),(.102,.047),(.108,.043),
             (.242,.043),(.247,.046),(.254,.046)],20,
             ['rim','steel','Oleo','steel','Oleo','rim','white'])
        wg.wrap(fixed,pivot,axis,[(.119,.04335),(.241,.04335)],18,(71,1411,656,1730))
        turn(fixed,pivot,Y,[(-.119,.033),(-.116,.047),(-.07,.047),(-.055,.059),(.055,.059),
             (.07,.047),(.116,.047),(.119,.033)],18,['steel','rim','white','Oleo','white','rim','steel'])
        for k in (-1,1):
            wg.forging(fixed,pivot+loc(.01,k*.109),pivot+loc(.30,k*.036),.016,.020,X,.65)
        wg.ram(fixed,pivot+loc(.016,-.119,-.021),pivot+loc(.367,-.046,-.027),.016)
        fixed.rod(pivot+loc(.302,.033,-.035),pivot+loc(.302,.033,.035),.013,'steel',10,caps=True)
        wg.forging(fixed,pivot+loc(.139,.082,.01),pivot+loc(.302,.033,.018),.009,.014,X,.75)
        drag_brace(fixed,pivot,side)
        gear=fixed.rig(pivot,'Gear',Y,[0,side*wg.FOLD],'ext_main_gear'+label.lower())

    upper=PART(m,'NoseSlider' if nose else 'Gland_'+tag)
    stroke=PART(m,'Stroke_'+tag)
    # Knuckled torque collar and recessed bearing on the upper oleo.
    start=.312 if nose else .25
    outer=.046 if nose else .052
    r=.027 if nose else .032
    turn(upper,Vector(),axis,[(start,r+.0006),(start+.003,outer-.004),(start+.010,outer),
         (l*.459,outer),(l*.472,outer-.004),(l*.485,outer-.004),(l*.489,outer+.001),
         (l*.5,outer+.001),(l*.507,outer),(l*.507,r+.0006),(start,r+.0006)],
         22,['steel','rim','Oleo','rim','white','steel','rim','aluminium','Packing','dark'])
    # The chrome lands remain engaged at droop and compression.
    turn(stroke,Vector(),axis,[(l*.439,r),(l*.709,r),(l*.709,r+.009),(l*.716,r+.013),
             (l*.759,r+.013),(l*.771,r+.008),(l*.89,r+.008),
             (l*.895,r+.011),(l*.909,r+.011),(l*.914,r+.009),(l*.982,r+.008),(l,r+.004)],
             24,['Cylinder','Packing','dark','Oleo','rim','white','aluminium','rim','aluminium',
                 'Oleo','rim'],'steel')
    for u in (.842,.939):
        q=loc(u)
        turn(stroke,q,axis,[(0,r+.007),(.002,r+.011),(.011,r+.011),(.013,r+.007)],18,
             ['rim','Cadmium','rim'])
    path=flexline(tag)
    q=path[0]
    # Rigid entry to the flex line, with a straight capture under its clamp.
    if nose:
        cable(upper,[loc(.42,-.039,.015),loc(.42,-.053),q+X*.016],.0048,'steel')
        cable(stroke,[path[-1]+X*.016,loc(.864,-.053,-.038),p(-.057,-.052,.419),
              p(-.075,-.046,.38),p(-.081,-.033,.27),p(-.081,-.027,.227)],.0044,'Hydraulic')
        turn(stroke,p(-.079,-.027,.22),Z,[(-.006,.007),(.006,.009),(.014,.007)],10,'Cadmium','steel')
    else:
        cable(upper,[loc(.087,-.084,-.028),loc(.147,-.069,-.033),loc(.295,-.063,.026),q+plane(tag)[1]*side*.016],.005,'Hydraulic')
        upper.rod(loc(.156,-.041,-.015),loc(.156,-.07,-.033),.008,'steel',12,caps=True)
    lower_fork(m,stroke,tag,p,loc,axis,side,Vector(),axle,fork)
    scissor_hardware(m,tag,upper,stroke)
    if nose:
        driver=upper.emit(parent=gear)
        driver['hike_fraction']=1.
        driver['steering_axis']='Z'
    else:
        from shop import join
        join(gear,upper)
        driver=gear
    lower=stroke.emit(parent=driver)
    wheels(m,tag,axle,Vector(),side,lower)
    for name,mat in attachments(tag,0.).items():
        obj=bpy.data.objects[name]
        obj.parent=driver
        obj.rotation_mode='QUATERNION'
        obj.matrix_local=mat


def rig(objects):
    # Preserve P-12c brake extension in the longer bore.
    for side in 'LR':
        for v in objects['BrakeRod_'+side].data.vertices:
            if v.co.y>-.10: v.co.y=-.030
        objects['SpeedBrake_'+side].data.set_sharp_from_angle(angle=.31)
    for key in ('MainDoor_Inboard_L','MainDoor_Inboard_R','TrunnionDoor_L',
                'TrunnionDoor_R','NoseDoor_Forward','NoseDoor_Aft'):
        obj=objects[key]
        info=json.loads(obj['ocs_motion'])
        controlled=key.startswith('MainDoor_Inboard') or key=='NoseDoor_Forward'
        from events import DOORS
        opened=DOORS[key][0]
        if controlled:
            obj.rotation_mode='QUATERNION'
            obj.rotation_quaternion.identity()
        info.update(group=key,travel=[0,opened],open_degrees=opened,
                    rest_degrees=0 if controlled else opened,
                    returns_on_downlock=controlled,service=key.startswith('MainDoor_Inboard'))
        obj['ocs_motion']=json.dumps(info,separators=(',',':'))


# On a dropped oleo the inner shoulder sweeps through the old gooseneck.
# Move both bearing pairs along the same hinge, outside that swept volume.
press_stock=wg.press
arm_stock=wg.hinge_arm
HINGE_SHIFT=.097


def press(s,corner,nx,ny,depth,skin,**kwargs):
    if s.name=='NoseDoor_Forward':
        from gear_doors import inner
        return inner(s,corner)
    if s.name.startswith('MainDoor_Inboard'):
        depth=.018
    if s.name.startswith('MainDoor_Strut'):
        depth=.012
    return press_stock(s,corner,nx,ny,depth,skin,**kwargs)


def clevis(s,pivot,foot,reach):
    if s.name.startswith('NoseDoor_'):
        return
    if s.name.startswith('MainDoor_Inboard'):
        return
    if s.name.startswith('MainDoor_Strut'):
        finish()
        s.model.mats.update({m.name:m for m in bpy.data.materials})
        # A fork over the trunnion journal, outboard of the leg shoulder.
        origin=Vector(pivot)
        pad=Vector(foot)
        v=(pad-origin).normalized()
        split_sleeve(s,origin,Y,(.0222,.031),(-.013,.013),24,
                     ['Cadmium','rim','aluminium','rim','steel','dark'])
        wg.forging(s,origin+v*.026,pad,.010,.017,Y,.83)
        block(s,pad-Z*.006,(.042,.026,.023),'Oleo',.003)
        turn(s,pad,Y,[(-.018,.008),(-.013,.011),(.013,.011),(.018,.008)],12,'steel','dark')
        return
    arm_stock(s,pivot,foot,reach)


def bearing(objects):
    for side in 'LR':
        obj=objects['InboardBearing_'+side]
        for v in obj.data.vertices: v.co.y+=math.copysign(HINGE_SHIFT,v.co.y+2.0595)
        obj.data.update()


def drag_brace(s,pivot,side):
    # Same centres and 2-link solver as the approved P-12d brace. The
    # upper cylinder now carries its lower clevis in front of the slider.
    from brace import datum,knee
    m=s.model
    suffix='_R' if side>0 else '_L'
    upper_name='UpperSideBrace'+suffix
    lower_name='LowerSideBrace'+suffix
    b=datum(side)
    a=pivot+Matrix.Rotation(side*math.radians(107),4,'Y')@(b-pivot)+Z*.043
    length=(a-b).length*.508
    k=knee(side,a,b,length)
    outward=X*side
    mount=b-Y*.059+outward*.003+Z*.070
    base=pivot+Vector((side*.075,.049,-.281))
    wg.forging(s,base,mount,.012,.015,Y,.81)
    abutment=b+outward*.030+Z*.009
    wg.forging(s,mount,abutment-Y*.048,.015,.018,Y,.83)
    wg.forging(s,abutment-Y*.056,abutment,.014,.016,X)
    wg.forging(s,abutment,b,.010,.014,Y)
    split_sleeve(s,b,Y,(.0075,.018),(-.012,.012),18,'Oleo')
    turn(s,b,Y,[(-.032,.011),(-.028,.012),(-.028,.007),(.028,.007),(.028,.012),(.032,.011)],
         16,['steel','dark','steel','dark','steel'],'steel')
    bolt(s,b+Y*.032,Y,.007,'steel')
    bracket=PART(m,'SideBraceMount'+suffix)
    for sign in (-1,1):
        q=a+Y*(sign*.020)
        split_sleeve(bracket,q,Y,(.0074,.016),(-.004,.004),16,'rim')
        bracket.slab([q+Vector((side*x,-.004,z)) for x,z in
              ((-.028,.045),(-.015,.006),(.015,.006),(.029,.045))],Y*.008,'rim','aluminium')
    bracket.rod(a-Y*.028,a+Y*.028,.007,'steel',16,caps=True)
    bracket.emit()
    for top,p,n in ((True,a,upper_name),(False,b,lower_name)):
        v=(k-p).normalized()
        arm=PART(m,n)
        if top:
            turn(arm,p,v,[(f*length,r) for f,r in ((.037,.011),(.064,.016),
                  (.078,.016),(.084,.013),(.39,.013),(.41,.014),(.42,.012),(.83,.012),
                  (.845,.014),(.87,.014),(.95,.009),(.963,.009))],16,
                  ['rim','steel','dark','Oleo','aluminium','dark','steel','dark','rim','steel','rim'],'rim')
            for q in (p,k):
                split_sleeve(arm,q,Y,(.0085,.017),(-.012,.012),18,'Oleo')
        else:
            for sign in (-1,1):
                off=Y*(sign*.0205)
                wg.forging(arm,p+off+v*.012,k+off-v*.012,.0045,.017,Y,.77)
                for q in (p,k):
                    split_sleeve(arm,q+off,Y,(.008,.016),(-.005,.005),18,
                            ['steel','aluminium','Oleo','rim','steel','Cadmium'])
            arm.rod(k-Y*.028,k+Y*.028,.0072,'steel',16,caps=True)
            for sign in (-1,1): bolt(arm,k+Y*.028*sign,Y*sign,.009,'steel')
        obj=arm.emit(p)
        obj['ocs_motion']=json.dumps(dict(group='GearBrace',solver='two_equal_links',
             parent_leg=s.name,axis=wg.gl(Y),upper=wg.gl(a),lower=wg.gl(b),knee=wg.gl(k),
             length_m=length,role='upper' if top else 'lower'),separators=(',',':'))
