# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Formed skins and fittings for the single-seat owner exterior."""
from math import cos, sin, pi, tau
from mathutils import Vector
from f5e_exterior.fuselage_empennage import turn, mix
from f5e_exterior.wings_gear_stores import Part, door_uv, fair_z, press
import brace

X,Y,Z = (Vector(v) for v in ((1,0,0),(0,1,0),(0,0,1)))


def bolt(s,p,axis,r,metal="steel"):
    # Captive washer, hex head and its chamfer.
    turn(s,p,axis,[(-.24*r,r),(.09*r,r),(.2*r,.90*r),(.2*r,.51*r)],10,
         ["dark","aluminium","rim"])
    turn(s,p,axis,[(.13*r,.71*r),(.48*r,.71*r),(.57*r,.57*r)],6,[metal,"steel"],metal)


def brake(m,side,label,base,pivot):
    s = Part(m,"SpeedBrake"+label)
    fixed = Part(m,"BrakeBearing"+label)
    pt = lambda x,d,z:Vector(m.frame.point(side*x,d,z))
    # Solid pressed leaf with a bevel inboard of the aft corner. Match
    # the parked cut with a fixed triangular return on the body side.
    left,right=.289,.616
    xx=[left+i*(right-left)/4 for i in range(5)]
    dd=[8.249,8.284,8.349,8.425,8.495,8.562,8.63,8.686,8.74,8.808,8.865,8.917,8.928]
    grid=[[base(x,d) for d in dd] for x in xx]
    def inset(d):return left+max(0,d-8.686)*.272
    def pos(x,d,h):return pt(x,d,base(x,d)+h)
    def line(d,h):
        return [s.vertex(pos(x,d,h),door_uv((d-dd[0])/(dd[-1]-dd[0]),
                 (9+212*k/6)/230)) for k in range(7)
                 for x in [mix(inset(d),right,k/6)]]
    outer=[line(d,0) for d in dd]
    inner=[line(d,.0045) for d in dd]
    s.strips(outer,'Equipment',side<0)
    s.strips(inner,'white',side>0)
    def rim(rows):
        return rows[0]+[r[-1] for r in rows[1:-1]]+rows[-1][::-1]+[r[0] for r in rows[-2:0:-1]]
    s.bridge(rim(outer),rim(inner),'aluminium',side>0,True)
    fixed.slab([pos(x,d,.001) for x,d in ((.284,8.69),(.284,8.939),(.352,8.939),(.349,8.927))],
               .008*Z,'grey','rim')
    # Pressed edge returns. The longitudinal ribs straddle the rod and
    # pick up both flanks of the pin saddle at station 8.655.
    for j in (0,1):
        courses=[]
        for d in dd:
            x=right-.004 if j else inset(d)+.004
            sign=1 if j else -1
            courses.append([s.vertex(pos(x+sign*u,d,h)) for u,h in
                           ((0,.004),(.003,.004),(.003,.016),(.002,.017),(0,.017))])
        s.strips(courses,'aluminium',sign*side<0,True,'rim')
    for d in (dd[0]+.004,dd[-1]-.008):
        s.slab([pos(x,d,h) for x,h in ((inset(d)+.005,.004),(right-.005,.004),(right-.005,.016),(inset(d)+.005,.016))],
               -.003*Y,'aluminium','white')
    for d in (8.303,8.391,8.479,8.567,8.781):
        for a,b in [(inset(d)+.003,.427),(.478,right-.003)]:
            mid=.427 if b==.427 else .478
            top=lambda x:.025-.011*abs(x-mid)/.144
            s.slab([pos(x,d,h) for x,h in ((a,.004),(b,.004),(b,top(b)),(a,top(a)))],
                   -.003*Y,'aluminium','white')
            s.slab([pos(x,u,top(x)-.001) for x,u in ((a,d-.003),(b,d-.003),(b,d+.006),(a,d+.006))],
                   .002*Z,'white','rim')
    for j in (-1,1):
        x=.4525+j*.0235
        # Segment the annular webs on common corner rays. In section,
        # positive d cross positive height points to port.
        def web(d,h,t):return s.vertex(pos(x+t,d,h))
        for k in range(5):
            d=8.303+.074*k
            def outline(t):
                return [web(d+a,h,t) for a,h in ((.037,.038),(-.037,.038),(-.037,.004),(.037,.004))]
            def hole(t,r):
                return [web(d+r*cos(a),.021+r*sin(a),t) for a in [pi/4+tau*i/20 for i in range(20)]]
            r=.010 if k in (0,4) else .0115
            rings=[hole(t,rad) for t,rad in ((-.002,r+.001),(-.001,r),(.001,r),(.002,r+.001))]
            s.strips(rings,['rim','aluminium','rim'],False,True)
            for t,bore in ((-.002,rings[0]),(.002,rings[-1])):
                rect=outline(t)
                for i in range(4):
                    a,b=rect[i],rect[(i+1)%4]
                    points=[bore[(i*5+p)%20] for p in range(6)]
                    for p in range(5):
                        s.face([a if p<2 else b,points[p+1],points[p]],'white',t>0)
                    s.face([a,b,points[2]],'white',t>0)
            for i in ([0,2]+([1] if k==0 else [])+([3] if k==4 else [])):
                a,b=outline(-.002),outline(.002)
                s.face([a[i],a[(i+1)%4],b[(i+1)%4],b[i]],'aluminium',True)
        s.slab([pos(x,d,h) for d,h in ((8.636,.004),(8.636,.038),(8.661,.035),(8.82,.012),(8.835,.004))],
               -j*.010*X,'aluminium','rim')
        s.slab([pos(x,d,h) for d,h in ((8.618,.004),(8.617,.012),(8.671,.012),(8.683,.004))],
               -j*.014*X,'white','rim')
    for d in (8.321,8.411,8.507,8.61,8.718,8.833,8.901):
        for x in (inset(d)+.012,right-.012):
            bolt(s,pos(x,d,.0047),Z,.0032,"aluminium")
    # Fixed through-pin and clevis ears. Each hollow moving knuckle is
    # centred on the true pivot, with its shoulders between the ears.
    z0 = pivot[2]
    axis = side*X
    mid = pt(.4525,8.233,z0)
    turn(fixed,mid,axis,[(-.161,.005),(-.159,.009),(-.154,.009),(-.153,.006),
                         (.153,.006),(.154,.009),(.159,.009),(.161,.005)],16,
         ["steel","rim","dark","piston","dark","rim","steel"],"steel")
    for i in (1,2,3):
        x = xx[i]
        p = pt(x,8.233,z0)
        for sign in (-1,1):
            q = p+axis*(sign*.020)
            turn(fixed,q,axis,[(-.006,.009),(-.005,.012),(.005,.012),(.006,.009)],
                 12,["aluminium","dark","steel"],"steel")
            # A folded heel bears on the forward wall of the well.
            high = max(.026,grid[i][0]-z0+.027)
            fixed.slab([q-axis*.004+Y*y+Z*z for y,z in
                        ((-.006,.002),(.002,-.008),(.016,-.005),(.016,high),
                         (.010,high),(.010,.017))],axis*.008,"rim","steel")
        profile = [(-.013,.007),(-.013,.010),(-.011,.0115),(.011,.0115),
                   (.013,.010),(.013,.007),(.012,.0068),(-.012,.0068),(-.013,.007)]
        turn(s,p,axis,profile,16,["rim","aluminium","steel","aluminium","rim","dark","dark","dark"])
        h = grid[i][0]-z0
        for sign in (-1,1):
            a = p+axis*(sign*.008)
            s.slab([a-Y*d+Z*z for d,z in
                    ((.003,.008),(.010,.002),(.019,h+.003),(.052,h+.005),
                     (.050,h+.012),(.020,h+.016),(.011,h+.013))],
                   axis*(sign*.0035),"rim","aluminium")
    fixed.emit()
    return s


