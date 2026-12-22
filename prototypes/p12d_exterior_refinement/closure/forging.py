# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Replace the flat hook end, retaining the existing shank axis and lock."""
from mathutils import Vector
from f5e_exterior.fuselage_empennage import turn
from finish import X,Y,Z


def hook_end(part,jaw,axis,lock):
    def section(profile,depth,bevel,materials,cap):
        # Offset each corner perpendicular to both adjacent tangents.
        # Section dimensions here are millimetres in the aircraft YZ plane.
        polygon = [Vector(q) for q in profile]
        step = []
        for j,p in enumerate(polygon):
            a = (p-polygon[j-1]).normalized()
            b = (polygon[(j+1)%len(polygon)]-p).normalized()
            step.append(Vector((-a.y-b.y,a.x+b.x))/(1+a.dot(b)))
        rows = []
        for side,r in [(-1,1),(-1,.31),(-1,0),(1,0),(1,.31),(1,1)]:
            row = []
            for p,v in zip(polygon,step):
                y,z = p+v*(r*bevel)
                x = side*(depth(*p)-(1-r)*bevel)
                row.append(part.vertex(jaw+.001*Vector((x,y,z))))
            rows.append(row)
        # Inset is greatest at the two flat cheek faces.
        part.strips(rows,materials,loop=True,caps=cap)

    # Bell, witness groove and lock ring where the shank enters the fork.
    turn(part,jaw,axis,[(-.123,.023),(-.12,.025),(-.106,.025),(-.105,.024),
         (-.101,.024),(-.100,.026),(-.094,.027),(-.09,.027),(-.088,.025),
         (-.084,.025),(-.082,.028),(-.076,.029),(-.066,.028),(-.056,.023)],24,
         ["steel","rim","dark","steel","rim","steel","aluminium","dark","dark",
          "rim","steel","rim","steel"],"steel")
    # Rounded crown, heel, tapered toe, radiused throat and pin housing.
    outline = [(72,22),(62,26),(42,29),(8,30),(-10,29),(-24,25),(-36,20),
        (-48,12),(-57,1),(-62,-11),(-63,-22),(-60,-34),(-54,-45),(-46,-53),
        (-35,-60),(-20,-66),(3,-69),(23,-69),(44,-67),(69,-62),(90,-55),
        (99,-50),(103,-46),(101,-42),(94,-42),(70,-46),(45,-49),(24,-48),
        (10,-45),(-3,-38),(-12,-32),(-16,-24),(-15,-17),(-11,-11),(-3,-8),
        (9,-8),(29,-13),(49,-19),(64,-21),(72,-18)]
    section(outline,lambda y,z:32-max(0,y-44)*.235-max(0,-z-33)*.13,
            2.4,["steel","aluminium","steel","rim","steel"],"steel")
    # A darker narrow joint runs between the shoe and the forged cheek.
    wear = [(-52,-46),(-42,-56),(-29,-61),(-17,-65),(9,-67),(29,-66),
            (49,-64),(69,-60),(89,-53),(98,-48),(101,-46),(104,-46),
            (103,-51),(94,-58),(76,-66),(52,-73),(31,-77),(10,-79),
            (-13,-77),(-31,-71),(-45,-62),(-53,-53)]
    section(wear[::-1],lambda y,z:32-max(0,y-41)*.218,1.15,
            ["dark","steel","aluminium","steel","dark"],"rim")
    for side in (-1,1):
        n = side*X
        pin = jaw+Y*.034+Z*.007
        turn(part,pin,n,[(.030,.016),(.0325,.017),(.034,.016),(.035,.014),
             (.035,.011),(.034,.010)],20,["dark","rim","steel","dark","steel"],"dark")
        turn(part,pin,n,[(.033,.0105),(.036,.0105),(.037,.0095),(.037,.006),
             (.036,.0055)],16,["steel","aluminium","rim","steel"],"dark")
        turn(part,pin,n,[(.035,.005),(.037,.005),(.0376,.0045)],6,["dark","steel"],"rim")
        for y,z in ((-.037,-.016),(-.029,-.040)):
            turn(part,jaw+Y*y+Z*z,n,[(.029,.005),(.032,.0055),(.033,.0045)],
                 12,["dark","steel"],"rim")
        turn(part,lock,n,[(.036,.012),(.038,.013),(.040,.012),(.040,.008)],
             16,["dark","steel","rim"],"steel")
        turn(part,lock,n,[(.041,.0095),(.045,.0095),(.046,.008)],6,["dark","steel"],"rim")
