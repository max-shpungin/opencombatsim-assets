# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Secondary exterior details. Work in aircraft coordinates before export."""
from math import pi, cos, sin, exp
from types import SimpleNamespace
import bpy
from mathutils import Vector
from f5e_exterior import F5E
from f5e_exterior.fuselage_empennage import turn, arch_dims, ease, SKIN, HIGH
from f5e_exterior.wings_gear_stores import Part
from finish import join, X, Y, Z


def spine(obj):
    # Project from the finished mesh. The old station coordinate predates
    # the inclined cut, which sheared each screw on the dorsal arch.
    mesh = obj.data
    uv = mesh.uv_layers.active.data
    alloy = mesh.materials.find(SKIN)
    rail = {}
    for face in mesh.polygons:
        if face.material_index!=alloy:
            continue
        for i in face.loop_indices:
            p = mesh.vertices[mesh.loops[i].vertex_index].co+obj.location
            d = F5E.y(0)-p.y
            u,v = uv[i].uv
            x,y = 4096*u,4096*(1-v)
            if 3293<=x<=3743 and 20<=y<=318:
                uv[i].uv.x = (18+560*(d-.55))/4096
            elif 2691<=y<=2773 and 160<x<750 and 6.0<=d<=6.6:
                key = round((x-171)*HIGH/(.26*2184))
                rail.setdefault((key,round(y)),[]).append((i,Vector((abs(p.x),p.y,p.z))))
    # Develop the land from its actual 3D centreline. A varying amount
    # of the axial distance is tangent to the curved rear frame. Remove
    # that shear before mapping the round screw heads onto the metal.
    centres = [(rail[j,2692][0][1]+rail[j,2772][0][1])*.5 for j in range(HIGH+1)]
    arc = 171.
    for j,p in enumerate(centres):
        axis = (centres[min(HIGH,j+1)]-centres[max(0,j-1)]).normalized()
        chord = rail[j,2772][0][1]-rail[j,2692][0][1]
        scale = 96/chord.cross(axis).length
        if j:
            arc += (p-centres[j-1]).length*(scale+previous)/2
        previous = scale
        for y in (2692,2772):
            for i,q in rail[j,y]:
                uv[i].uv.x = (arc+(q-p).dot(axis)*scale)/4096


def heel(objects,model):
    lid = objects["Canopy"]
    trim = Part(model,"Heel")
    for side in (-1,1):
        def pos(x,d,z):
            return Vector(F5E.point(side*x,d,z))-lid.location
        # Form the last piece of the horizontal rail into a rounded boot
        # under the bow. The upper edge tucks inside the moving frame.
        rows = []
        for d,w,k in [(5.837,.437,.41),(5.864,.441,.62),(5.885,.441,.9),
                      (5.907,.441,1),(5.997,.439,1),(6.014,.438,.95),(6.022,.437,.75)]:
            rows.append([trim.vertex(pos(w+x,d,2.064+(h+.018)*k-.018)) for x,h in
                        ((-.004,-.017),(.004,-.017),(.006,-.014),(.006,-.007),
                         (.007,-.005),(.007,.011),(.005,.017),(.002,.019),(-.008,.02))])
        trim.strips(rows,lambda i:("Seal","Steel","Seal","Steel","Frame","Frame",
                                   "Steel","Frame","Seal")[i],side<0,True,"Frame")
        for d,w in ((5.918,.448),(5.991,.446)):
            turn(trim,pos(w,d,2.068),X*side,[(-.004,.0055),(.0006,.0055),(.0011,.004)],
                 12,["Seal","Steel"],"Gunmetal")
        # An elastomer return follows the aft bead down to the sill.
        def arch(d,a,r):
            w,z,c = arch_dims(d)
            h = z+(c-z+r)*sin(a)
            s = d-.255*cos(a)**2*ease(5.41,6.32,d)
            t = max(0.,h-2.073)
            s += .756*(t-.032*(1-exp(-t/.032))) - .255*(t/.45)**2
            return pos((w+r)*cos(a),s,h)
        seal = []
        for j in range(1,2*HIGH+1):
            a = pi*j/(4*HIGH)
            seal.append([trim.vertex(arch(d,a,r)) for d,r in
                         ((6.273,-.006),(6.273,.001),(6.284,.0015),(6.29,.0005),(6.29,-.005))])
        trim.strips(seal,"Seal",side>0,True)
        trim.face(seal[0],"Seal",side<0)
        for j in range(3,HIGH,3):
            a = j*pi/(2*HIGH)
            axis = X*(side*cos(a))+Z*sin(a)
            turn(trim,arch(6.224,a,.006),axis,[(-.004,.0048),(.0005,.0048),(.0008,.0036)],
                 10,["Seal","Steel"],"Gunmetal")
    join(lid,trim)


def refine(objects):
    model = SimpleNamespace(root=objects["TigerII"],mats=bpy.data.materials,frame=F5E)
    spine(objects["Airframe"])
    heel(objects,model)
