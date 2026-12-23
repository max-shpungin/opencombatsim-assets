# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Single-seat source installation, in right / forward / up metres."""
import json
from math import pi, sin, cos
from pathlib import Path

from mathutils import Vector
from f5e_cockpit import tub_canopy_pedals as tub
from f5e_cockpit.ejection_seat import build_improved_ejection_seat
from f5e_exterior import F5E, BAY_END_D
from f5e_exterior import fuselage_empennage as hull
from f5e_exterior.fuselage_empennage import Surface, empty, turn, arch_dims
from f5e_exterior.wings_gear_stores import Part, gl

HERE = Path(__file__).resolve().parent
DATUMS = json.loads((HERE.parent / 'p11a_cockpit_audit/cockpit_audit.json').read_bytes()
                    )['measurements']['interfaces']['P-11b']['datums_mm']


def motion(obj, group, axis, start, end, **kwargs):
    obj['ocs_motion'] = json.dumps(dict(group=group, axis=gl(Vector(axis)), travel=[start,end],
                                        **kwargs), separators=(',',':'))


def bleed(s, side, a, b):
    """Pressed recesses within the existing four-sided boundary. Avoid T joints."""
    corners = [s.verts[i] for i,_ in (a[-1],a[0],b[0],b[-1])]
    def point(u,v,drop=0):
        p = corners[0].lerp(corners[1],v).lerp(corners[3].lerp(corners[2],v),u)
        p.x -= side*drop
        return s.vertex(p,((4030-250*u)/4096,1-(3115-(p.z-1.495)*785)/4096))
    # One recessed grille, a rolled edge and transverse machined webs.
    def ring(l,r,t,b,drop):
        return [point(u,v,drop) for u,v in ((l,t),(l,b),(r,b),(r,t))]
    rim = [ring(*k) for k in ((0,1,0,1,0),(.08,.9,.055,.945,0),
                              (.09,.89,.06,.94,.002),(.095,.885,.065,.935,.006))]
    s.strips(rim,[hull.SKIN,'Steel','Graphite'],side<0,True)
    s.face(rim[-1],'Depth',side<0)
    # Keep the closed duct manifold. Louvers have independent thickness.
    for j in range(17):
        v = .085+j*.051
        tab = [ring(.091,.889,v,v+.012,d) for d in (.001,.0063)]
        s.strips(tab,'Graphite',side<0,True,'Gunmetal')


def auxiliary(m,side):
    """Paired banks of inward-opening vanes above each trailing edge."""
    label = 'L' if side<0 else 'R'
    def anchor(j,d,off):
        i = int(j)
        a,b = [Vector(hull.aft_side(d,k/hull.LOW)) for k in (i,i+1)]
        x,z = a.lerp(b,j-i)
        return Vector(m.frame.point(side*(x+off),d,z))
    for i in range(8):
        name = f'Aux_{label}_{i}'
        s = Surface(m,name)
        start = 9+i*7/8
        pivot = anchor(start+.105,10.895,-.014)
        for a,b in ((10.724,10.887),(10.903,11.066)):
            rows = [[s.vertex(anchor(start+h,d,off)) for h,off in
                     ((.071,-.016),(.067,-.010),(.10,-.006),(.771,-.005),
                      (.797,-.008),(.792,-.013),(.165,-.016))] for d in (a,b)]
            s.strips(rows,lambda j: ('Graphite','Steel','Gunmetal','Steel','Seal','Well','Well')[j],
                     side<0,True,'Graphite')
        turn(s,pivot,(0,1,0),[(-.021,.004),(.021,.004)],8,'Steel','Graphite')
        motion(s.emit(pivot),'Aux_'+label,(0,1,0),0,-side*32)
    bearing = Surface(m,'AuxBearing_'+label)
    bearing.strips([[bearing.vertex(anchor(j,10.895+t,off)) for t,off in
                   [(-.006,-.073),(-.006,-.017),(0,-.012),(.006,-.017),(.006,-.073)]]
                   for j in range(9,17)],'Gunmetal',side<0)
    bearing.emit()


def block(s, centre, size, mat, bevel=.004):
    x,y,z = centre
    a,b,c = [t/2 for t in size]
    k = min(bevel,a*.7,b*.7,c*.7)
    rows = []
    for h,delta in ((-c,k),(-c+k,0),(c-k,0),(c,k)):
        l,r = a-delta,b-delta
        rows.append([s.vertex((x+i,y+j,z+h)) for i,j in
                     ((-l,-r+k),(k-l,-r),(l-k,-r),(l,k-r),(l,r-k),(l-k,r),(k-l,r),(-l,r-k))])
    s.strips(rows,mat,loop=True,caps=mat)


def bay(m):
    eye = Vector(m.frame.eye)
    def local(x,y,z):
        return eye+Vector((x,y,z))
    root = empty('DesignEye_0',m.root,eye)
    seat = build_improved_ejection_seat(root,detail='assembly')
    assert (seat.root.location-Vector(DATUMS['seat_reference'][0])*.001).length<1e-6
    s = tub.Station(root,0,-.37,1.09,[m.mats['Seal']]*3)
    s.tandem = False
    s.stations = tub.screen_stations(s.forward)
    tub.build_glareshield(s)
    # Fit the loft to the exact glazing heel, including the inclined rear rim.
    lining = Part(m,'PressureBay')
    crown = hull.arch(m,1,BAY_END_D,False,False)+hull.arch(m,-1,BAY_END_D,False,False)[-2::-1]
    dome = [m.hull.verts[i] for i,_ in crown]
    left,right = m.rims[-1],m.rims[1]
    transom = [Vector((v.x,v.y,right[-1].z)) for v in dome]
    m.hull.bridge(crown,[m.hull.vertex(v) for v in transom],'Well',True)
    # Return the back of the pressure band to the diaphragm. The original
    # outer sheet alone disappears from the far side with backface culling.
    for side in (-1,1):
        rings = [hull.arch(m,side,6.295,False,False)]
        for d,inset in ((6.298,.007),(6.306,.014),(6.374,.016),(6.40,.016)):
            w,z,h = arch_dims(d)
            rings.append([lining.pt(side*(w-inset)*cos(a),
                         d-.255*cos(a)**2*hull.ease(5.41,6.32,d),
                         z+(h-z-inset)*sin(a)) for a in
                         [pi/2*j/hull.HIGH for j in range(hull.HIGH+1)]])
        rings[0] = [lining.vertex(m.hull.verts[i]) for i,_ in rings[0]]
        lining.strips(rings,['Seal','Gunmetal','Tub','Tub'],side>0)
    path = right+transom[1:-1]+left[:0:-1]
    def section(f,level):
        # Break aft below the instrument shelf to clear the entire nose
        # well roof (aft edge y=2.8795), retaining the pedal plane y=2.5305.
        return [lining.vertex((p.x*f, F5E.y(5.31)+(p.y-F5E.y(5.31))*f
                               -(.155*hull.ease(2.54,2.96,p.y) if level>.1 else 0.),
                               p.z-level if level<.1 else level)) for p in path]
    rows = [section(f,h) for f,h in [(1,0),(.98,.003),(.97,.021),(.959,1.7),(.89,1.31),(.8,1.19)]]
    lining.strips(rows,['Seal','Seal','Tub','Tub','Well'],True,True)
    lining.face(rows[-1],'Well',True)
    block(lining,local(0,-.446,-.194),(.76,.105,.069),'Tub')
    for side in (-1,1):
        for j in range(4):
            block(lining,local(side*(.20+j*.045),-.432,-.157),(.026,.062,.009),'Graphite')
        block(lining,local(side*.355,.23,-.58),(.14605,.86,.13),'Tub')
        for j in range(1,7):
            block(lining,local(side*.355,-.23+j*.12,-.507),(.139,.114,.017),'Seal')
            for k in (-1,1):
                turn(lining,local(side*.355+.034*k,-.23+j*.12,-.50),(0,0,1),
                     [(0,.012),(.016,.011),(.019,.009)],8,'Graphite','Steel')
    block(lining,local(0,.709,-.251),(.795,.023,.293),'Tub')
    block(lining,local(0,.711,-.086),(.202,.15,.093),'Seal')
    for side in (-1,1):
        block(lining,local(side*.071,.685,-.025),(.013,.062,.13),'Gunmetal')
    lining.emit()
    sight = Part(m,'OpticalSight_CombinerGlass')
    p = local(*[x*.001 for x in DATUMS['combiner_origin']])
    sight.slab([p+Vector((x,y,h)) for x,y,h in
                ((-.067,.003,0),(.067,.003,0),(.067,-.034,.103),(-.067,-.034,.103))],
               (0,.004,0),'Optical')
    sight.emit(p)
    # The windscreen stays on its fixed bow. The lid has its own rolled frame.
    lid = m.lid
    for side in (-1,1):
        # A captured bead fills the 6 mm land, isolated from rigid contact
        # tests. Follow the same section samples as the glazing.
        bead = Surface(m,'SillSeal_'+('L' if side<0 else 'R'))
        rail = [v for v in m.rims[side] if F5E.y(6.041)<v.y<F5E.y(5.119)]
        bead.strips([[bead.vertex(v+Vector((side*dx,0,dz))) for dx,dz in
                      [(-.009,-.004),(.003,-.004),(.003,.006),(0,.007),(-.009,.006)]]
                     for v in rail],'Seal',side<0,True,'Seal')
        bead.emit()
        for d in (5.14,6.267):
            rows = []
            for t,h in [(-.015,-.011),(-.015,.001),(-.011,.004),(.011,.004),(.015,0),(.015,-.011)]:
                w,z,top = arch_dims(d+t)
                rows.append([lid.pt(side*(w+h)*cos(a),d+t-.255*cos(a)**2*hull.ease(5.41,6.32,d+t),
                                    z+(top-z+h)*sin(a)) for a in [pi/2*i/hull.HIGH for i in range(hull.HIGH+1)]])
            lid.strips(rows+[rows[0]],['Seal','Steel','Frame','Steel','Seal','Seal'],side<0)
        rows = []
        for d in hull.sweep([5.124,5.65,6.10,6.278],.065):
            w,z,_ = arch_dims(d)
            at = d-.255*hull.ease(5.41,6.32,d)
            rows.append([lid.pt(side*(w+dx),at,z+dz) for dx,dz in
                         ((-.010,.009),(.002,.009),(.004,.012),(.004,.035),(0,.039),(-.010,.037))])
        lid.strips(rows,'Frame',side<0,True,'Seal')
        # The supports run inboard of the sill, outboard of the headbox.
        suffix = 'L' if side<0 else 'R'
        a = Vector((side*.335,1.389,1.479))
        b = Vector((side*.335,1.49,2.061))
        turn(lid,b,(side,0,0),[(-.008,.013),(.013,.013),(.028,.009),(.106,.009)],
             12,['Steel','Gunmetal','Steel'],'Steel')
        turn(m.bearings,a,(side,0,0),[(-.022,.013),(.025,.013),(.082,.02)],12,'Steel','Steel')
        for tag,point,profile in [
                ('Stay_',a,[(0,.018),(.013,.016),(.522,.014),(.528,.016),(.536,.015),(.536,.009)]),
                ('Piston_',b,[(-.537,.008),(-.016,.008),(-.012,.011),(0,.011)])]:
            strut = Surface(m,tag+suffix)
            turn(strut,point,(0,0,1),profile,12,'Graphite' if tag=='Stay_' else 'Steel','Steel')
            part = strut.emit(point)
            part.rotation_mode = 'QUATERNION'
            part.rotation_quaternion = (b-a).to_track_quat('Z','Y')
    # Carry the glass clear of the swept heel casting. The rolled rail
    # overlaps the glazing edge in the remaining gasket channel.
    for v in lid.verts:
        # Keep the rolled angles clear of the fixed shoulder. The silicone
        # bead below the pane takes the closed contact.
        if abs(v.x)>.418:
            d = 7.3405-v.y
            # Invert the swept lower edge to recover its sill height.
            for _ in range(8):
                d = 7.3405-v.y+.255*hull.ease(5.41,6.32,d)
            z = arch_dims(d)[1]
            v.z += .006*(1-hull.ease(z,z+.043,v.z))
        if abs(v.x)>.41 and 1.28<v.y<1.35 and v.z<2.071:
            v.y = max(v.y,1.306)
    obj = lid.emit(local(0,tub.HINGE*.001,tub.SILL*.001))
    motion(obj,'Canopy_0',(1,0,0),0,38,lift_m=.046,virtual_center=gl(Vector(m.frame.point(0,6.50,2.033))))
