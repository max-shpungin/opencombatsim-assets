# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Two rigid links sharing a pin. One attachment travels on the main leg."""
from math import sqrt, radians
from mathutils import Matrix, Vector

Y = Vector((0,1,0))
# Midplanes through the pins in aircraft coordinates. Use the same design
# on both sides and solve in the XZ plane from the exported leg transform.
def datum(side):
    from f5e_exterior import F5E
    return Vector(F5E.point(side*1.736,9.282,.873))


def knee(side,a,b,length):
    chord = b-a
    tangent = Vector((side*chord.z,0,-side*chord.x)).normalized()
    return (a+b)*.5+tangent*sqrt(length**2-chord.length_squared*.25)


def build(s,pivot,side):
    import json
    from f5e_exterior.wings_gear_stores import Part, forging, turn, gl
    from hardware import bolt
    suffix = "_R" if side>0 else "_L"
    lower = datum(side)
    origin = Vector(pivot)
    upper = origin+Matrix.Rotation(side*radians(107),4,'Y')@(lower-origin)+Vector((0,0,.043))
    length = (upper-lower).length*.508
    centre = knee(side,upper,lower,length)
    # Keep the lower pivot forward of the torque scissors.
    mount = lower+Vector((-.023*side,-.118,0))
    forging(s,mount,lower,.013,.020,(1,0,0),.79)
    s.rod(lower-Y*.029,lower+Y*.022,.009,"steel",14,caps=True)
    # Fixed fork on the bay roof, outboard of the tyre sweep.
    bracket = Part(s.model,"SideBraceMount"+suffix)
    for sign in (-1,1):
        p = upper+Y*(sign*.019)
        bracket.slab([p+Vector((side*x,-.004,z)) for x,z in
                     ((-.028,.044),(-.016,-.005),(-.008,-.013),(.009,-.013),
                      (.017,-.005),(.029,.044))],Y*.008,"rim","aluminium")
    bracket.rod(upper-Y*.026,upper+Y*.026,.008,"steel",12,caps=True)
    bracket.emit()
    # The two lower fork cheeks straddle a single telescoping-style
    # barrel at the knee. The visible links themselves are rigid.
    for top,start in ((True,upper),(False,lower)):
        name = ("UpperSideBrace" if top else "LowerSideBrace")+suffix
        part = Part(s.model,name)
        axis = (centre-start).normalized()
        if top:
            turn(part,start,axis,[(f*length,r) for f,r in ((.025,.011),(.064,.016),
                 (.078,.016),(.084,.013),(.39,.013),(.41,.014),(.42,.012),(.83,.012),
                 (.845,.014),(.87,.014),(.95,.009),(.969,.009))],14,
                 ["rim","steel","dark","white","aluminium","dark","steel","dark","rim","steel","rim"],"rim")
            for p in (start,centre):
                turn(part,p,Y,[(-.012,.009),(-.012,.012),(-.010,.016),(.010,.016),
                     (.012,.012),(.012,.009),(-.012,.009)],16,
                     ["dark","steel","rim","steel","dark","dark"])
        else:
            for sign in (-1,1):
                off = Y*(sign*.0205)
                forging(part,start+off,centre+off,.004,.018,Y,.8)
                for p in (start,centre):
                    part.rod(p+off-Y*.004,p+off+Y*.004,.015,"rim",14,caps=True)
                    bolt(part,p+Y*(sign*.0235),Y*sign,.011)
            part.rod(centre-Y*.025,centre+Y*.025,.008,"steel",12,caps=True)
        obj = part.emit(start)
        obj["ocs_motion"] = json.dumps(dict(group="GearBrace",solver="two_equal_links",
            parent_leg=s.name,axis=gl(Y),upper=gl(upper),lower=gl(lower),knee=gl(centre),
            length_m=length,role="upper" if top else "lower"),separators=(",",":"))


def solve(side,leg,rest,law):
    def point(name):
        x,z,ny = law[name]
        return Vector((x,-ny,z))
    a,b,k = (point(n) for n in ("upper","lower","knee"))
    d = leg@rest.inverted()@b
    joint = knee(side,a,d,law["length_m"])
    suffix = "_R" if side>0 else "_L"
    result = {}
    for name,p,q in (("UpperSideBrace",a,a),("LowerSideBrace",b,d)):
        rot = (k-p).rotation_difference(joint-q).to_matrix().to_4x4()
        matrix = Matrix.Translation(q)@rot
        assert (matrix@(k-p)-joint).length<2e-6
        result[name+suffix] = matrix
    return result
