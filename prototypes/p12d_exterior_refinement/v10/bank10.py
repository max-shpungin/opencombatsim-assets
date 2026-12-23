# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Six levels with the upper and lower half leaves on separate journals."""
from mathutils import Vector
from f5e_exterior import fuselage_empennage as hull
from f5e_exterior.fuselage_empennage import Surface,turn,SKIN
from installation import motion
from finish import X,Y
from contours import plain_uv


def auxiliary(m,side):
    label = "L" if side<0 else "R"
    def pos(j,d,off):
        i = int(j)
        a,b = [Vector(hull.aft_side(d,k/hull.LOW)) for k in (i,i+1)]
        x,z = a.lerp(b,j-i)
        return Vector(m.frame.point(side*(x+off),d,z))
    def vertex(s,j,d,off):
        uv = ((1816+470*(d-10.685))/4096,1-(1238-52*(j-9))/4096)
        return s.vertex(pos(j,d,off),uv)

    # Roll the two wide old jambs back to the cut, preserving the
    # original inner wall. A centre rail carries both inner journals.
    frame = Surface(m,"AuxBearing_"+label)
    for wall in (-1,0,1):
        mid = 10.895+.205*wall
        if wall:
            profile = [(-.002,-.004),(.002,-.001),(.008,-.001),
                       (.026,-.002),(.029,-.005),(.029,-.055),(.021,-.067)]
            profile = [(mid-wall*t,h) for t,h in profile]
        else:
            profile = [(mid+t,h) for t,h in ((-.005,-.078),(-.005,-.005),
                       (-.003,-.002),(.003,-.002),(.005,-.005),(.005,-.078))]
        rows = [[vertex(frame,j,d,off) for d,off in profile] for j in range(9,17)]
        flip = side>0 if wall<=0 else side<0
        faces = (["Steel",SKIN,SKIN,"Steel","Graphite","Well"] if wall
                 else ["Graphite","Steel",SKIN,"Steel","Graphite"])
        frame.strips(rows,faces.__getitem__,flip,False,"Steel")

    for i in range(8):
        s = Surface(m,f"Aux_{label}_{i}")
        level=(0,1,2,3,4,5,0,5)[i]
        start=9+level*7/6
        pivot = pos(start+.105,10.895,-.014)
        bays=((10.722,10.888),(10.902,11.068))
        if level in (0,5):bays=bays[1:] if i>=6 else bays[:1]
        for a,b in bays:
            rows = []
            for d,lip in ((a,-.002),(a+.002,0),(b-.002,0),(b,-.002)):
                rows.append([vertex(s,start+h*4/3,d,off+lip) for h,off in
                    ((.030,-.015),(.023,-.008),(.058,-.0038),(.095,-.0026),
                     (.787,-.0024),(.839,-.004),(.847,-.008),(.807,-.013),(.158,-.016))])
            s.strips(rows,lambda j:("Graphite","Steel",SKIN,SKIN,SKIN,"Steel",
                                     "Seal","Well","Well")[j],side<0,True,"Graphite")
            for d,sg in ((a,-1),(b,1)):
                joint = pivot+Y*(10.895-d)
                # Each eye is solidly seated in the blade and projects
                # across the reveal into the fixed cheek.
                turn(s,joint,-sg*Y,[(-.009,.004),(-.003,.004),(-.001,.005),
                     (.0003,.005),(.0009,.004),(.0016,.0036)],10,
                     ["Steel","Titanium","Gunmetal","Steel","Graphite"],"Steel")
        # The centre of the common spindle runs in a fixed bush.
        # The middle bearing covers the meeting faces of the two stub axles.
        plain_uv(s)
        motion(s.emit(pivot),"Aux_"+label,(0,1,0),0,-side*32)
    for j in (9.26,11.43,13.53,15.57):
        for wall in (-1,1):
            p = pos(j,10.895+wall*.187,-.0015)
            turn(frame,p,side*X,[(-.003,.0038),(.0004,.0038),(.0008,.0027)],10,
                 ["Titanium","Steel"],"Gunmetal")
    plain_uv(frame)
    frame.emit()
