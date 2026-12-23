# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-5E lighting fit per Fig. 1-65. Recesses and travel are interpreted."""
import math
import bpy
import json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from f5e_exterior import F5E
from f5e_exterior import wings_gear_stores as wg
from shop import X,Y,Z,SIDES,paint,kit,turn,bolt,split_sleeve,block,motion,omit,cable,join
from access import Pocket


def emit(s,mode,point=Vector()):
    obj=s.emit(point)
    obj['inspection_lamp']=mode
    return obj


def materials():
    paint('LampClear',(.398,.473,.514),.12,.16,.34)
    for tag,col in [('Beam',(.421,.427,.387)),('White',(.596,.584,.495)),
           ('Tail',(.56,.569,.543)),('Belly',(.523,.517,.47)),
           ('Red',(.41,.006,.009)),('Green',(.0019,.163,.076)),('Form',(.315,.35,.304))]:
        mat=paint('Lens_'+tag,col,.159,.28)
        mat['lamp_channel']=tag


def surround(case,p,o):
    # Match the duct's transverse curvature to the flat face of the lamp.
    # One continuous pressed skin, a folded return below both bearings
    # and a closed inner liner. Each course has the same corner topology.
    def plan(a,b,r,cy=0,back=None):
        pts=[]
        for quadrant in range(4):
            x=1 if quadrant in (0,3) else -1
            y=1 if quadrant<2 else -1
            radius=back if y<0 and back else r
            centre=Vector((p.x+x*(a-radius),o.y+cy+y*(b-radius),0))
            arc=[]
            for j in range(7):
                phi=(quadrant+j/6)*math.pi*.5
                arc.append(centre+radius*(math.cos(phi)*X+math.sin(phi)*Y))
            pts.append(arc)
        line=[]
        for i,k in enumerate(pts):
            line+=k
            line.extend(k[-1].lerp(pts[(i+1)%4][0],j/10) for j in range(1,10))
        return line
    def skin(q,h):
        return p.at((q.x-p.x)/p.w,(q.y-o.y)/p.l+.355,h)
    def foot(a,b,r,h):
        return [skin(q,h) for q in plan(a,b,r,-.355*p.l)]
    def face(a,b,h):
        return [q+Z*h for q in plan(a,b,.014,-.075,.035)]
    rings=[]
    def line(points,mat):
        row=[case.vertex(q) for q in points]
        if rings:case.bridge(rings[-1],row,mat,True,True)
        rings.append(row)
    line(foot(.142,.151,.035,.003),'rim')
    line(foot(.140,.149,.033,-.001),'rim')
    line(foot(.1385,.1475,.0315,-.0014),'aluminium')
    start=foot(.129,.138,.028,-.0014)
    line(start,'FieldGrey')
    sill=face(.094,.1025,1.0395)
    for f in (.14,.29,.48,.67,.84,.94,1.):
        formlaw=f*f*(3-2*f)
        row=[]
        for a,b in zip(start,sill):
            q=a.lerp(b,f)
            # Finish tangentially against the local skin and the lower rim.
            q.z=skin(q,-.0014).z*(1-formlaw)+b.z*formlaw
            row.append(q)
        line(row,'FieldGrey')
    line(face(.079,.094,1.0395),'FieldGrey')
    line(face(.0765,.0915,1.0402),'aluminium')
    line(face(.0755,.0905,1.0412),'rim')
    line(face(.0755,.0905,1.0422),'rim')
    line(face(.078,.093,1.043),'steel')
    line(face(.0955,.1045,1.043),'Gunmetal')
    line(foot(.0955,.108,.013,.022),'Gunmetal')
    line(foot(.093,.105,.015,.071),'Graphite')
    line(foot(.085,.097,.022,.078),'dark')
    # A dished backplate covers the return all the way around the aperture.
    cap=case.vertex(p.at(0,0,.081))
    for a,b in zip(rings[-1],rings[-1][1:]+rings[-1][:1]):
        case.face([a,cap,b],'Depth')
    for x in (-1,1):
        for y in (-.103,-.035,.035,.103):
            q=Vector((p.x+.134*x,o.y-.355*p.l+y,0))
            n=(skin(q+X*.001,0)-skin(q-X*.001,0)).cross(skin(q+Y*.001,0)-skin(q-Y*.001,0))
            bolt(case,skin(q,-.0014),-n.normalized(),.0032,'steel')
        for y in (-1,1):
            q=Vector((p.x+.052*x,o.y-.355*p.l+.143*y,0))
            n=(skin(q+X*.001,0)-skin(q-X*.001,0)).cross(skin(q+Y*.001,0)-skin(q-Y*.001,0))
            bolt(case,skin(q,-.0014),-n.normalized(),.0032,'steel')


def unit(tree,side,key):
    # Turn approximately about a transverse axis. A circular rim clears the
    # foreshortened cut-out, with the hinge motor outboard of the beam.
    p=Pocket(tree,side*.553,7.475,.194,.219)
    case=kit('Light_Bay_'+key)
    o=p.at(0,.355)
    o.z=1.056
    centre=o-Y*.085-Z*.003
    surround(case,p,o)
    m=kit('Light_Landing_'+key)
    for k in (-1,1):
        axis=X*k
        split_sleeve(case,o,axis,(.0063,.012),(.077,.094),20,
                    ['Cadmium','rim','steel','aluminium','rim','dark'])
        block(case,o+axis*.086+Z*.026,(.012,.024,.035),'rim',.003)
        turn(m,o,axis,[(.004,.009),(.072,.009),(.074,.0057),(.090,.0057)],18,
                 ['rim','steel','Cylinder'],'steel')
        pad=centre+axis*.0618+Z*.0265
        wg.forging(m,o+axis*.065,pad,.006,.012,X,.76)
        bolt(m,pad,axis,.007,'steel')
        block(case,o+axis*.092+Z*.022,(.011,.018,.013),'steel',.002)
    turn(m,o,X,[(-.009,.009),(.009,.009)],20,'steel')
    # Turned bucket and a rabbeted double rim around the lenticular glass.
    turn(m,centre,-Z,[(-.064,.012),(-.061,.023),(-.056,.030),(-.047,.043),
        (-.033,.056),(-.021,.064),(-.017,.066),(-.014,.068),(-.011,.068),
        (-.010,.066),(-.006,.066),(-.004,.069),(-.001,.069),(.001,.066),
        (.001,.059),(-.002,.057),(-.005,.055),(-.017,.055),(-.031,.049),
        (-.041,.039),(-.047,.025),(-.049,.009)],40,
        ['Gunmetal','Gunmetal','steel','Gunmetal','Gunmetal','steel','rim','steel','dark',
         'seal','steel','aluminium','rim','FieldGrey','steel','Seal','Reflector',
         'Lens_Beam','Lens_Beam','Lens_Beam','Lens_Beam'],'Gunmetal')
    # The rear of the reflector is a sealed metal cup. The socket, leads
    # and strain relief move rigidly with it to the trunnion arm.
    turn(m,centre,Z,[(.062,.014),(.064,.014),(.065,.012),(.066,.009)],24,
         ['steel','rim','seal'],'Seal')
    for k in (-1,1):
        root=centre+X*.0043*k
        turn(m,root,Z,[(.065,.0036),(.0665,.0036),(.0675,.0028)],12,
             ['steel','Gunmetal'],'Seal')
        # Conform to the back of the bowl and enter the casting well
        # ahead of the face. Wiring continues inside the arm and spindle.
        route=[(.0043,.000,.066),(.005,.000,.070),(.014,.003,.070),
               (.026,.008,.065),(.042,.013,.054),(.055,.016,.041),
               (.060,.019,.032),(.064,.020,.021)]
        cable(m,[centre+X*(k*x)+Y*y+Z*z for x,y,z in route],.00175,'Seal',8,.005)
        block(m,centre+X*k*.062+Y*.020+Z*.023,(.008,.006,.007),'steel',.001)
    turn(m,centre,-Z,[(-.048,.009),(-.035,.009),(-.030,.006),(-.029,.003)],
         18,['Lens_Beam','Lens_Beam','Lens_Beam'],'Lens_Beam')
    # Press prisms into the transparent lens itself. A row of opaque
    # filaments here flickers in a forward view of a powered reflector.
    lens=[]
    for i in range(97):
        x=i/48.-1.
        rib=.00017*math.cos(2*math.pi*i/6)
        edge=math.sqrt(max(0.,1.-x*x))
        profile=[]
        for j in range(13):
            y=edge*(j/6.-1.)
            rr=x*x+y*y
            depth=.00135-.00415*rr+rib*min(1.,(1.-rr)*5.)
            profile.append(m.vertex(centre+.057*(X*x+Y*y)-Z*depth))
        lens.append(profile)
    m.strips(lens,'LampClear')
    for j in range(8):
        q=centre+.062*(X*math.cos(j*math.pi/4)+Y*math.sin(j*math.pi/4))
        bolt(m,q-Z*.001,-Z,.0022,'steel')
    obj=emit(m,'LandingTaxi',o)
    motion(obj,'LandingTaxi',X,0,85.,taxi_deg=73.,dependency='position_and_gear_down')
    case.emit()
    return p.window(1.145)


def tree(obj):
    return BVHTree.FromPolygons([v.co for v in obj.data.vertices],
                    [t.vertices[:] for t in obj.data.loop_triangles],all_triangles=True)


def locator(s,p,n,r,mat,wing=False):
    turn(s,p,n,[(-.012,r*1.23),(.001,r*1.22),(.002,r*1.18),
            (.003,r*1.12),(.003,r),(.004,r*.955)],28,
            ['Seal','steel','aluminium','rim','Seal'])
    if wing:
        u=X
        v=n.cross(u)
        def pt(angle,value,h):
            return s.vertex(p+n*h+(u*math.cos(angle)+v*math.sin(angle))*r*value)
        for i in range(36):
            angle=i*math.tau/36
            arc=[angle,angle+math.tau/36]
            panel=[[pt(a,t,h) for a in arc] for t,h in (
                (.965,.0038),(.973,.006),(.85,.010),(.62,.012),(.22,.014),(0,.0145))]
            # The glass window in the upper quadrant faces inboard.
            inside=math.cos(angle+math.pi/36)*(1 if p.x>0 else -1)
            use='Lens_White' if n.z>0 and inside<-.55 else mat
            if n.z>0 and -.55<inside<.2 and math.sin(angle)*p.x>0:use='Seal'
            s.strips(panel,use)
    else:
        turn(s,p,n,[(.0038,r*.963),(.006,r),(.009,r*.835),(.012,r*.601),(.014,0)],24,mat)


def install(objects):
    materials()
    # Isolate the fin beacon pair. The prior small red dome on the
    # centreline was not supported by the E exterior lighting plate.
    assert omit(objects['Fittings'],lambda a,b,v:
             -1.018<a.y<-.9 and b.y<-.883 and a.z>1.87 and a.x>-.057 and b.x<.057)
    t=tree(objects['Airframe'])
    windows=[]
    fin=tree(objects['VerticalFin'])
    for side,key in SIDES:
        windows.append(unit(t,side,key))
        x=X*side
        pale=kit('Light_White_'+key)
        q=t.ray_cast(Vector(F5E.point(side*.173,6.797,.7)),Z)[0]
        locator(pale,q,(x*.22-Z).normalized(),.025,'Lens_Belly')
        q=fin.ray_cast(Vector(F5E.point(side*.28,13.053,3.613)),-x)[0]
        turn(pale,q,x,[(-.003,.020),(.003,.022),(.008,.018),(.011,.012),(.012,0)],24,'Lens_Tail')
        emit(pale,'Position')
        pair=kit('Light_Wing_'+key)
        w=tree(objects['WingBox_'+key])
        for u in (1,-1):
            q=w.ray_cast(Vector(F5E.point(side*3.723,9.612,1.33+.33*u)),-Z*u)[0]
            assert q is not None
            locator(pair,q,Z*u,.038,'Lens_Red' if side<0 else 'Lens_Green',True)
        emit(pair,'Position')
        formation=kit('Light_Form_'+key)
        q,normal,*_=t.ray_cast(Vector(F5E.point(side*.177,6.672,2.9)),-Z)
        locator(formation,q,normal,.020,'Lens_Form')
        q=Vector(F5E.point(side*3.995,10.50,1.33))
        # The exporter splits this contiguous group at the lens boundary
        # to bind red and green on the aft rails. See formation.split.
        locator(formation,q,-Y,.016,'Lens_Form')
        emit(formation,'Formation')
    wg.open_skin(objects['Airframe'],F5E,windows)
