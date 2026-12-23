# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Visible exterior subassemblies. Preserve the established sockets and axes."""
from math import cos, sin, pi, copysign
from types import SimpleNamespace

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from f5e_exterior import F5E
from f5e_exterior.fuselage_empennage import turn, arch_dims, ease, HIGH, SKIN
from f5e_exterior.wings_gear_stores import Part
from finish import join, X, Y, Z
from installation import block


def fin_fittings(objects, model):
    fin = objects["VerticalFin"]
    mesh = fin.data
    skin = mesh.materials.find(SKIN)
    assert skin >= 0
    for face in mesh.polygons:
        if face.center.z > 3.755:
            face.material_index = skin
    tree = BVHTree.FromPolygons([v.co for v in mesh.vertices],
                                [p.vertices[:] for p in mesh.polygons])
    kit = Part(model, "CapHardware")
    for side in (-1,1):
        axis = X*side
        def mount(d,z):
            return tree.ray_cast(F5E.point(.25*side,d,z),-axis)[0]

        # A dark perimeter set into the swept surface, a pale retainer and
        # a softly rounded red insert, independent of rudder movement.
        p = mount(12.64,3.426)
        block(kit,p,(.012,.185,.098),"Seal",.004)
        block(kit,p+axis*.006,(.009,.179,.092),"Ivory",.003)
        block(kit,p+axis*.011,(.012,.15,.073),"Seal",.004)
        def curve(t):
            return copysign(abs(t)**.48,t)
        rows = []
        for rise,width,height in ((.014,.07,.034),(.02,.069,.033),(.026,.061,.027),
                                  (.029,.044,.018),(.03,.018,.009)):
            rows.append([kit.vertex(p+axis*rise+Y*width*curve(cos(a))+Z*height*curve(sin(a)))
                         for a in [pi*i/10 for i in range(20)]])
        kit.strips(rows,"Red",side<0,True,"Red")
        for j in (-1,1):
            turn(kit,p+Y*(j*.081),axis,[(.009,.005),(.013,.004)],7,"Seal","Seal")

        p = mount(13.053,3.613)
        turn(kit,p,axis,[(-.005,.054),(.006,.054),(.011,.05),(.014,.043),
                         (.014,.032),(.019,.03),(.026,.026),(.028,.018)],
             20,["Seal","Ivory","Ivory","Seal","Seal","Steel","Steel"],"Seal")
        for j in (-1,1):
            turn(kit,p+Z*(j*.038),axis,[(.013,.004),(.016,.003)],7,"Steel","Steel")
        p = mount(13.322,3.092)
        turn(kit,p,axis,[(-.002,.032),(.004,.032),(.006,.028),(.006,.020),(.008,.016)],
             14,["Seal","Steel","Steel","Seal"],"Ivory")
    join(fin,kit)


def painted_chute(obj):
    # The parachute housing shared a narrow strip of the original alloy
    # chart with the fixed exhaust surround. Keep its UVs on painted skin.
    mesh = obj.data
    uv = mesh.uv_layers.active.data
    count = 0
    for face in mesh.polygons:
        if mesh.materials[face.material_index].name != SKIN:
            continue
        if not all(abs(mesh.vertices[i].co.x)<.101 and mesh.vertices[i].co.y<F5E.y(13.)
                   and mesh.vertices[i].co.z>1.88 for i in face.vertices):
            continue
        for i in face.loop_indices:
            x = uv[i].uv.x*4096
            assert 2941 < x < 3820
            uv[i].uv.x = (2942+(x-2942)*.56)/4096
        count += 1
    assert count


def coaming(objects,kit,point):
    # Seat the demister grilles directly on the curved upper cowl. Project
    # each rib individually so the shoulders can roll away from the sight.
    bpy.context.view_layer.update()
    cowl = objects["Glareshield_Front"]
    tree = BVHTree.FromPolygons([cowl.matrix_world@v.co for v in cowl.data.vertices],
                                [p.vertices[:] for p in cowl.data.polygons])
    for side in (-1,1):
        def deck(x,y):
            return tree.ray_cast(point(x*side,y,.3),-Z)[0]
        for y in (.858,1.056):
            size = .067 if y<1 else .052
            centre = .197 if y<1 else .134
            path = []
            for j in range(13):
                x = centre+size*(j/6-1)
                v = y-(x-centre)*.4
                path.append((deck(x,v-.025),deck(x,v+.025)))
            rows = [[kit.vertex(p+Z*.0015) for p in pair] for pair in path]
            kit.strips(rows,"Depth",side>0)
            for i in (0,1):
                kit.pipe([pair[i]+Z*.001 for pair in path],.0026,"Gunmetal",5)
            for a,b in path[::2]:
                kit.rod(a+Z*.002,b+Z*.002,.002,"Graphite",5)


def bay(objects,model):
    eye = Vector(F5E.eye)
    def p(x,y,z):
        return eye+Vector((x,y,z))

    kit = Part(model,"SightAndShelf")
    # Upper projector and the rolled edge of the forward cover.
    block(kit,p(0,.766,-.067),(.212,.064,.061),"Graphite",.009)
    block(kit,p(0,.795,-.073),(.179,.013,.040),"Seal")
    block(kit,p(0,.737,-.04),(.124,.088,.013),"Gunmetal")
    turn(kit,p(0,.732,-.037),Z,[(0,.038),(.007,.038),(.014,.034),(.014,.029),
                                 (.011,.027)],20,["Seal","Graphite","Steel","Seal"],"Well")
    for side in (-1,1):
        axis = X*side
        # Tapered supports flank the combiner. Leave the three boresight
        # rays and the clear centre of the original glass unobstructed.
        kit.slab([p(.079*side,y,z) for y,z in
                  ((.643,.036),(.667,.036),(.761,-.042),(.757,-.069),(.658,-.066))],
                 axis*.009,"Graphite","Gunmetal")
        kit.pipe([p(side*.067,.679,-.048),p(side*.067,.648,.046),
                  p(side*.067,.649,.053),p(side*.059,.649,.053)],.0035,"Seal")
        turn(kit,p(side*.086,.685,.001),axis,[(0,.017),(.006,.017),(.009,.014),
                       (.01,.011),(.016,.011),(.018,.008)],14,
             ["Seal","Steel","Steel","Seal","Gunmetal"],"Graphite")
        for y in (.668,.762):
            turn(kit,p(side*.10,y,-.069),axis,[(0,.01),(.009,.009),(.011,.006)],
                 8,["Gunmetal","Steel"],"Seal")
        for j in range(4):
            block(kit,p(side*(.034+.014*j),.802,-.072),(.006,.004,.024),"Graphite")
        kit.pipe([p(side*x,y,z) for x,y,z in
                  ((.097,.713,-.063),(.118,.71,-.061),(.128,.718,-.068),
                   (.136,.736,-.084),(.153,.748,-.105),(.19,.737,-.131))],.005,"Seal")

        # Two boxes of unequal height sit on the rear ledge. Short loops
        # disappear behind the seat and clear the opening stay.
        x = .247*side
        h = .080 if side>0 else .054
        block(kit,p(x,-.443,-.156+h/2),(.122,.083,h),"Graphite",.007)
        block(kit,p(x,-.439,-.153+h),(.114,.078,.009),"Gunmetal")
        block(kit,p(x,-.398,-.15+h/2),(.108,.009,h*.71),"Seal")
        for i in (-1,0,1):
            q = p(x+.032*i,-.397,-.15+h/2)
            turn(kit,q,Y,[(0,.012),(.009,.012),(.014,.009)],8,["Steel","Graphite"],"Seal")
            kit.pipe([q+Vector((side*a,b,c)) for a,b,c in
                      ((0,.012,0),(0,.028,0),(.005,.042,.008),(.009,.045,.028),
                       (.015,.038,.051),(.019,.017,.065),(.02,-.02,.065),
                       (.02,-.033,.045),(.02,-.033,.012))],.0045,
                     "Seal" if i else "Gunmetal")
    # Break up the otherwise repeated console tops visible across the sill.
    # The functional front station remains a separate assembly.
    for i in range(3):
        y = .01+.12*i
        block(kit,p(.358,y,-.495),(.041,.091,.009),"Graphite")
        for j in (-1,0,1):
            q = p(.358,y+.026*j,-.491)
            turn(kit,q,Z,[(0,.007),(.004,.006),(.005,.003)],7,"Steel","Seal")
            kit.rod(q,q+Z*.023+Y*(.009 if i!=j else -.009),.0025,"Ivory",6,caps=True)
    block(kit,p(-.349,.127,-.488),(.048,.225,.033),"Graphite")
    for i in (-1,1):
        q = p(-.349+.011*i,.106+.009*i,-.472)
        block(kit,q,(.007,.195,.005),"Seal")
        kit.rod(q,q+Z*.058-Y*.041,.007,"Gunmetal",7)
        block(kit,q+Z*.057-Y*.041,(.020,.047,.032),"Seal")
    coaming(objects,kit,p)
    join(objects["PressureBay"],kit)


def bead(objects,model,sweep=None):
    lid = objects["Canopy"]
    trim = Part(model,"GlazingChannel")
    for d in (5.16,6.244):
        w,z,h = arch_dims(d)
        def point(a):
            return Vector(F5E.point((w-.004)*cos(a),
                          d-.255*cos(a)**2*ease(5.41,6.32,d),
                          z+(h-z-.004)*sin(a)))-lid.location
        trim.pipe([point(pi*j/(2*HIGH)) for j in range(1,2*HIGH)],.006,"Seal")
    if sweep:
        # Form the aft bead with its two mating surfaces before adding
        # the rigid pin brackets or the equipment on the rear shelf.
        join(lid,trim)
        sweep(objects)
        trim = Part(model,"StayBrackets")
    for side in (-1,1):
        # A gusset on the inside of the rear rail carries the existing
        # horizontal pin. Both cheeks travel rigidly with the canopy.
        axis = side*X
        p = Vector((side*.374,1.49,2.061))-lid.location
        trim.slab([p+Y*y+Z*z for y,z in
                   ((-.144,-.006),(.014,-.012),(.019,.009),(-.106,.093),(-.147,.087))],
                  axis*.014,"Seal","Steel")
        turn(trim,p,-axis,[(-.016,.022),(.008,.022),(.012,.017),(.014,.01)],
             12,["Steel","Seal","Steel"],"Steel")
        trim.pipe([p+Y*y+Z*z for y,z in
                   ((.013,.006),(-.1,.085),(-.125,.089),(-.136,.082))],.006,"Steel")
        for i in range(3):
            q = p-Y*(.048+.036*i)+Z*(.014+.01*i)
            turn(trim,q,-axis,[(-.003,.009),(.002,.009),(.003,.006)],8,"Steel","Seal")
        trim.rod(p-Y*.12+Z*.036,p-Y*.12+Z*.036+axis*.057,.012,"Seal")
    join(lid,trim)
    bs = bpy.data.materials["Optical"].node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (.140,.222,.25,1.)
    bs.inputs["Alpha"].default_value = .42


def refine(objects,sweep=None,*,own_chute_uv=False):
    model = SimpleNamespace(root=objects["TigerII"],mats=bpy.data.materials,frame=F5E)
    if not own_chute_uv:
        painted_chute(objects["Fittings"])
    fin_fittings(objects,model)
    bead(objects,model,sweep)
    bay(objects,model)
