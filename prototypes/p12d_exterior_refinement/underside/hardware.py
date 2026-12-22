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
    # The leading margin now lies outside the shaft's swept cylinder.
    # Preserve the 32 hole centres and the full 48 mm clear diameters.
    left,right = .289,.616
    dx,dy = (right-left)/4,(8.928-8.236)/8
    xx = [left+i*dx for i in range(5)]
    dd = [8.249]+[8.236+j*dy for j in range(1,9)]
    grid = [[base(x,d) for d in dd] for x in xx]
    edge,mates = {},{}
    for i in range(4):
        for j in range(8):
            def node(x,d,h):
                u,v = (x-xx[i])/dx,(d-dd[j])/(dd[j+1]-dd[j])
                z = mix(mix(grid[i][j],grid[i+1][j],u),
                        mix(grid[i][j+1],grid[i+1][j+1],u),v)
                # The equipment atlas puts its fastener rows at 906 and
                # 1112 px. Keep them 6 mm inboard of the two solid edges.
                v = (902+214*(x-left)/(right-left)-895)/230
                return s.vertex(pt(x,d,z+h),door_uv((d-dd[0])/(dd[-1]-dd[0]),v))
            cx,cd = left+(i+.5)*dx,8.236+(j+.5)*dy
            def ring(r,h):
                return [node(cx+r*cos(a),cd+r*sin(a),h)
                        for a in (pi/4+tau*k/16 for k in range(16))]
            bore = [ring(.0258,0),ring(.024,.0016),ring(.024,.0076),ring(.0255,.009)]
            s.strips(bore,["rim","steel","aluminium"],side<0,True)
            for level,h in enumerate((0,.009)):
                corners = [node(xx[i+a],dd[j+b],h) for a,b in ((1,1),(0,1),(0,0),(1,0))]
                rim = bore[-1 if level else 0]
                mat = "white" if level else "Equipment"
                flip = (side<0)^bool(level)
                for k in range(4):
                    a,b = corners[k],corners[(k+1)%4]
                    r = [rim[(k*4+t)%16] for t in range(5)]
                    for tri in ((a,b,r[2]),(a,r[2],r[1]),(a,r[1],r[0]),
                                (b,r[4],r[3]),(b,r[3],r[2])):
                        s.face(tri,mat,flip)
                    # Cancel internal edges. The hem must use *every* skin
                    # vertex, including the intermediate bends across the nose.
                    if level==0:
                        if (b[0],a[0]) in edge:
                            del edge[b[0],a[0]]
                        else:
                            edge[a[0],b[0]] = (a,b)
                if level:
                    mates.update((p[0],q) for p,q in zip(outer,corners))
                else:
                    outer = corners
    assert len(edge)==24
    for (a,b),(p,q) in edge.items():
        s.face([q,p,mates[a],mates[b]],"steel",side<0)

    # Five tapered pressed ribs with a radiused crown terminate at the
    # return flange. They follow the same station grid as the skins.
    for i,x in enumerate(xx):
        rows = []
        shift = .007 if not i else -.007 if i==4 else 0
        for j,d in enumerate(dd):
            top = (.023 if i%2==0 else .017) - (.006 if j==8 else 0)
            rows.append([s.vertex(pt(x+shift+u,d,grid[i][j]+h)) for u,h in
                         ((-.006,.006),(-.005,.011),(-.003,top-.001),(-.002,top),
                          (.002,top),(.003,top-.001),(.005,.011),(.006,.006))])
        s.strips(rows,lambda k:("rim","grey","aluminium","white","aluminium","grey","rim","dark")[k],
                 side>0,True,"rim")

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


def shoe(s,pt,k,d,low):
    """Pocketed sway brace, locknut, threaded stem and round swivel foot."""
    a = Vector((-k*.26,0,1)).normalized()
    toe = pt(k*.107,d,low-.028)
    # A cast web with a relieved centre and rolled edges on both cheeks.
    outside = [(.040,.087),(.046,.092),(.059,.086),(.104,.038),
               (.110,.019),(.099,.009),(.068,.022),(.040,.036)]
    inside = [(.048,.069),(.053,.072),(.060,.067),(.085,.039),
              (.085,.033),(.081,.029),(.063,.036),(.048,.044)]
    for sign in (-1,1):
        rings = []
        for t,y in ((0,.011),(.075,.014),(.86,.014),(1,.010)):
            rings.append([s.vertex(pt(k*mix(x,u,t),d+sign*y,low+mix(z,v,t)))
                          for (x,z),(u,v) in zip(outside,inside)])
        s.strips(rings,["rim","steel","dark"],k*sign>0,True)
        if sign<0:
            first = rings
    s.bridge(first[0],rings[0],"rim",k>0,True)
    s.bridge(first[-1],rings[-1],"dark",k<0,True)
    turn(s,toe,a,[(0,.019),(.001,.022),(.005,.022),(.006,.024),(.010,.024),(.013,.017),
                  (.014,.011),(.017,.010),(.021,.0075),(.063,.0075),(.065,.006)],16,
         ["seal","rubber","dark","steel","rim","steel","dark","rim","piston","steel"],"seal")
    turn(s,toe,a,[(.025,.008),(.025,.013),(.027,.016),(.037,.016),(.039,.013),(.039,.008)],
         6,["dark","steel","brass","rim","steel"])
    turn(s,toe,a,[(.039,.008),(.039,.016),(.042,.017),(.052,.016),(.054,.009)],
         12,["dark","rim","steel","rim"])
    bolt(s,pt(k*.052,d-.014,low+.081),Y,.006)


def end_rib(s,row,normal,z):
    # Close each exposed flap end with a folded return and a slightly
    # sunken web. Share the complete outline with the airfoil skins.
    section = [s.verts[i] for i,_ in row]
    centre = .5*(min(p.y for p in section)+max(p.y for p in section))
    rings = [row]
    for scale,height,inset in ((.981,.875,0),(.971,.805,.0016)):
        rings.append([s.vertex((p.x-normal*inset,mix(centre,p.y,scale),mix(z,p.z,height)))
                      for p in section])
    s.strips(rings,["rim","steel"],normal<0,True)
    s.face(rings[-1],"aluminium",normal<0)


def hook(s,pt,d,sign,low):
    outline = [(-14,43),(-9,47),(9,47),(14,43),(14,-5),(12,-12),
               (6,-21),(-1,-25),(-9,-26),(-22,-26),(-27,-24),(-29,-20),
               (-29,-16),(-26,-13),(-13,-10),(-10,-7),(-9,-2)]
    s.slab([pt(-.010,d+sign*u*.001,low+.001*v) for u,v in outline],
           (.020,0,0),"steel","rim")
    s.rod(pt(-.045,d,low+.026),pt(.045,d,low+.026),.008,"steel",12,caps=True)
    for side in (-1,1):
        bolt(s,pt(side*.044,d,low+.026),side*X,.0105)


def rim(s,hub,axis,r,n):
    # Double the resolution around the lip and join it to the coarser
    # web without a T junction at the edge of the casting.
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    def circle(depth,rad,count):
        return [s.vertex(hub+r*(axis*depth+rad*(u*cos(tau*i/count)+v*sin(tau*i/count))))
                for i in range(count)]
    lip = [circle(d,h,2*n) for d,h in ((0,.506),(.228,.536),(.244,.533),(.25,.522),(.247,.468))]
    s.strips(lip,["dark","aluminium","white","white"],loop=True)
    a,b = lip[-1],circle(.121,.442,n)
    for i in range(n):
        j = (i+1)%n
        s.face([a[2*i],a[2*i+1],b[i]],"rim")
        s.face([a[2*i+1],b[j],b[i]],"rim")
        s.face([a[2*i+1],a[2*j],b[j]],"rim")
    s.bridge(b,circle(.108,.413,n),"white",loop=True)


def vents(s,hub,axis,r):
    # Share both boundary circles with the turned brake pack. Each swept
    # slot has a narrow cut edge and a recessed floor, including at grazing angles.
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    def point(a,rad,depth):
        return s.vertex(hub+r*(axis*depth+rad*(u*cos(a)+v*sin(a))))
    for j in range(20):
        a,b = j*tau/20,(j+1)*tau/20
        surrounds = [[point(a,.382,.228),point(b,.382,.228),
                      point(b,.263,.232),point(a,.263,.232)]]
        for inset,w in ((0,1),(.003,.84),(.018,.76)):
            surrounds.append([point((a+b)/2+w*(x*.044+y*.037),.323+y*w*.036,
                                     .230-y*.001-inset)
                              for x,y in ((-1,1),(1,1),(1,-1),(-1,-1))])
        s.strips(surrounds,["burnt","steel","dark"],loop=True)
        s.face(surrounds[-1],"black")


def cuff(s,pt,side):
    """Rounded trunnion cover with two pressed pockets and a folded return."""
    def panel(u,v,h=0):
        x = 1.605+.126*u
        return Vector(pt(x,9.235+.33*v,fair_z(x)+h))
    path = [(0,.03),(.035,.006),(.09,0),(.92,0),(.98,.008),(1,.025),
            (1,.975),(.98,.992),(.92,1),(.09,1),(.035,.994),(0,.97)]
    rows = [[s.vertex(panel(mix(.5,u,t),mix(.5,v,t),z),door_uv(u,v)) for u,v in path]
            for t,z in ((.978,0),(1,.0015),(1,.005),(.975,.006))]
    s.strips(rows,["aluminium","rim","white"],side>0,True,"Equipment")
    # The retracted trunnion leaves only 12 mm over the inboard edge.
    press(s,lambda u,v:panel(.04+.92*u,.025+.95*v),1,2,.011,.006)
    for v in (.20,.80):
        s.rod(panel(.89,v,.007),panel(.986,v,.007),.005,"steel",10,caps=True)


def hem(s,edges,depth):
    """A folded section along each exposed edge, with light on both bends."""
    rows = []
    for point in edges:
        rows.append([s.vertex(point(x)+Z*z) for x,z in
                    ((.0006,.004),(.0006,depth-.0016),(.002,depth),(.005,depth),
                     (.0066,depth-.0016),(.0066,.004))])
    a,b,c = (s.verts[r[i][0]] for r,i in [(rows[0],2),(rows[0],3),(rows[1],2)])
    s.strips(rows,lambda i:("rim","aluminium","white","aluminium","rim","dark")[i],
             (b-a).cross(c-a).z<0,True,"rim")


def main_return(s,pt,xx,edge,side,inner):
    h = .015 if inner else .010
    for sign in (-1,1):
        def at(x,t):
            return Vector(pt(x,9.40+sign*(edge(x)-t),fair_z(x)))
        hem(s,[lambda t,x=x:at(x,t) for x in xx],h)
        for x in xx[1:-1:2]:
            if inner or x>1.14:
                bolt(s,at(x,.0035)+h*Z,Z,.003)
    # The two short edges use the same closure as the long sides.
    for x,inward in [(xx[0],1),(xx[-1],-1)]:
        def at(d,t):
            return Vector(pt(x+inward*t,d,fair_z(x+inward*t)))
        hem(s,[lambda t,k=k:at(9.4+(edge(x)-.007)*k,t) for k in (-1,1)],h)


def nose_return(s,pt,m,lo,hi,width):
    for sign in (-1,1):
        def at(d,t):
            x = sign*(width-t)
            return Vector(pt(x,d,m.belly(x,d)-.003))
        hem(s,[lambda t,d=d:at(d,t) for d in (lo,hi)],.014)
        for f in (.085,.49,.915):
            bolt(s,at(mix(lo,hi,f),.0036)+Z*.014,Z,.003)
    for d,sg in [(lo,1),(hi,-1)]:
        def at(x,t):
            return Vector(pt(x,d+sg*t,m.belly(x,d+sg*t)-.003))
        hem(s,[lambda t,x=x:at(x,t) for x in (-width+.007,0,width-.007)],.012)


def oleo(s,p,loc,axis,side,nose):
    """Gland rings, scissor hardware, hose clips and a castellated axle cap."""
    for t,offset in ((.444,.032),(.587,.112),(.761,.031)):
        for k in (-1,1):
            a = X*(k*side)
            q = loc(t,offset,k*.042)
            turn(s,q,a,[(-.003,.010),(-.002,.013),(.002,.013),(.004,.010)],
                 12,["dark","rim","steel"],"dark")
            bolt(s,q+.003*a,a,.009)
    # Retaining bands, with the actual break at the telescoping joint
    # kept free of hardware so that the nose hike remains independent.
    for u,r in ((.333,.038 if nose else .043),(.821,.035 if nose else .039)):
        if nose and u<.4:
            continue
        q = loc(u)
        turn(s,q,axis,[(0,r-.002),(.001,r+.002),(.004,r+.002),
             (.005,r+.0015),(.013,r+.0015),(.014,r+.002),(.017,r+.002),(.019,r-.002)],16,
             ["rim","steel","dark","olive","dark","steel","rim"])
    for u,dx in ((.225,.030),(.768,.023)):
        q = loc(u,-.050,dx)
        turn(s,q,axis,[(-.009,.007),(-.007,.010),(.007,.010),(.009,.007)],
             10,["rim","aluminium","rim"])
        bolt(s,q+Y*.007,Y,.005)
    for k in ((-1,1) if nose else (-1,)):
        a = k*side*X
        q = p(.094*k if nose else 1.736,0,.205 if nose else .29)
        r = .018 if nose else .031
        turn(s,q,a,[(-.28*r,.84*r),(-.06*r,r),(.07*r,r),(.14*r,.85*r),
                    (.14*r,.61*r),(.12*r,.58*r)],16,
             ["rim","steel","aluminium","dark","rim"],"dark")
        bolt(s,q+.13*r*a,a,.65*r)
        s.rod(q+.29*r*a-Y*.53*r,q+.29*r*a+Y*.53*r,r*.057,"brass",6,caps=True)
    if not nose:
        # The oil line doglegs around the lower torque fitting.
        for z,r in ((.605,.035),(.475,.033),(.348,.033)):
            turn(s,p(1.779,0,z),-Z,[(-.005,r-.003),(-.003,r+.003),(.005,r+.003),(.007,r-.003)],
                 14,["rim","aluminium","rim"])
        for z in (.555,.465):
            q = p(1.774,-.046,z)
            s.rod(p(1.779,-.026,z),q,.006,"dark",10)
            turn(s,q,-Z,[(-.007,.007),(-.005,.010),(.005,.010),(.007,.007)],10,["rim","steel","rim"])
