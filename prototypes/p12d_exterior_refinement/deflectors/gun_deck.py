# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Paired F-5E exterior recesses. Dimensions and deployment are visual estimates."""
from math import cos, sin, sqrt, tau, radians
from mathutils import Matrix, Vector
from f5e_exterior.fuselage_empennage import Surface, SKIN, forward, fore_uv, turn, mix, ease


lo, hi = 24, 40
start, split, end = 2.20, 2.478, 3.02
front_rows = 6
stations = ([mix(start, split, i/front_rows) for i in range(front_rows)] +
            [mix(split, end, i/12) for i in range(12)] + [end])
X = .262
GROUP = "GunGasDeflectors"
TRAVEL = 78.  # Full visual pose only. No calibrated limit or time law.


def section(d, x):
    """Locate the upper skin by projected lateral distance, even past the collar blend."""
    a, b = 22., 48.
    for _ in range(19):
        j = (a+b)*.5
        if forward(d, j)[0] > x:
            a = j
        else:
            b = j
    return j, forward(d, j)[1]


def perimeter(w, h):
    # Front outboard corner, front edge inboard, then aft and around.
    return ([(i, 0) for i in range(w)] + [(w, i) for i in range(h)] +
            [(w-i, h) for i in range(w)] + [(0, h-i) for i in range(h)])


def atlas(x,y):
    return x/4096,1-y/4096


def reliefs(leaf, pivot, axis, side):
    """Each aperture is part of one formed rib. Both land on a curved pad."""
    inward = Vector((-side,0,0))
    up = axis.cross(inward)
    frame = leaf.model.frame
    def plate(x,d,rx,rd,y,depth):
        # Follow the double curvature of the door even at the foot of each rib.
        w,h = 8,4
        def pt(i,j,lip,drop):
            u,v = 2*i/w-1,2*j/h-1
            if abs(u)==abs(v)==1:
                u *= .89
                v *= .91
            a,b = x-u*(rx-lip),d+v*(rd-lip)
            cx,span = (346,136) if rx>.02 else (104,23)
            return leaf.pt(side*a,b,section(b,a)[1]-drop,atlas(cx+span*u,y+128*v))
        edge = perimeter(w,h)
        rows = [[pt(i,j,t,k) for i,j in edge] for t,k in
                ((.0006,.002),(0,depth-.0014),(.0017,depth))]
        leaf.strips(rows,["Graphite","Titanium"],side>0,loop=True)
        leaf.strips([[pt(i,j,.0006,.002) for i in range(w+1)] for j in range(h+1)],
                    "Graphite",side<0)
        leaf.strips([[pt(i,j,.0017,depth) for i in range(w+1)] for j in range(h+1)],
                    SKIN,side>0)
    plate(.221,2.384,.049,.064,1112,.012)
    plate(.303,2.374,.010,.080,1112,.010)

    across = Matrix.Rotation(-radians(TRAVEL),3,axis) @ Vector((0,side,0))
    lateral = (inward-inward.dot(across)*across).normalized()
    vertical = across.cross(lateral)
    for index,(along,offset,height) in enumerate(((-.006,.113,-.033),(-.054,.101,-.036))):
        center = pivot + along*side*axis + offset*inward + height*up

        def local(x,y):
            # Blend the rounded end into a swept, flared foot at the door.
            return center+(x*lateral+y*vertical).lerp(x*inward+y*up,ease(.012,.069,y))

        def foot(x):
            y = .108
            for _ in range(4):
                pt = local(x,y)
                z = section(frame.y(0)-pt.y,abs(pt.x))[1]
                y += (z-.008-pt.z)/up.z
            return x,y

        n = 24
        circle = [(cos(tau*i/n),sin(tau*i/n)) for i in range(n)]
        outline = [(.025,0),(.025,.012),(.024,.023),(.022,.040),
                   (.021,.058),foot(.023),foot(.009),foot(-.018),foot(-.045),
                   (-.043,.050),(-.034,.031),(-.028,.015)]
        outline += [(.025*c,.026*s) for c,s in circle[12:]]
        def ring(radius,t,depth):
            row = []
            for (c,s),(u,v) in zip(circle,outline):
                x,y = mix(radius*c,u,t),mix(radius*s,v,t)
                # Draw the opening into the flare. Keep the round UV dial
                # so the rubbed highlight follows the drawn edge.
                rise = (1-t)*max(s,0)**1.3
                flare = ease(.051,.087,y)
                point = local(x-.003*rise,y+.010*rise)
                row.append(leaf.vertex(point+depth*(1+.86*flare)*across,
                           atlas(191+310*index+x*2210,846-y*1840)))
            return row

        # Continuous loft around the hole and its web, including the outer
        # return. No second cylinder or disconnected ring at the free end.
        profile = [(.017,0,-.0045),(.0182,0,-.0058),(.0202,0,-.0058),
                   (.0214,0,-.0052),(.0214,.28,-.0037),(.0214,.58,-.0036),(.0214,.86,-.0037),
                   (.0214,.977,-.0045),(.0214,1,-.0034)]
        rows = [ring(*r) for r in profile]
        rows += [ring(r,t,-d) for r,t,d in reversed(profile)]
        face = ["Titanium"]+[SKIN]*7
        leaf.strips(rows+[rows[0]],face+["Graphite"]+face[::-1]+["Graphite"],loop=True)


def muzzle(m,side):
    """Wrapped metal strip with a narrow worn end and dark bore."""
    z = section(2.62,X)[1]
    tip = Vector(m.frame.point(side*X,2.498,z))
    def ring(d,r,y):
        return [m.trim.vertex(tip+Vector((r*cos(tau*i/32),-d,-r*sin(tau*i/32))),
                              atlas(48+600*i/32,y)) for i in range(33)]
    rows = [ring(*p) for p in ((.354,.016,42),(.115,.016,95),(.032,.016,152),
            (.003,.016,191),(.0005,.0159,202),(0,.0153,210),
            (0,.0106,248),(.00065,.010,258),(.002,.010,278),
            (.095,.010,296),(.096,0,300))]
    m.trim.strips(rows,SKIN)


def insert(m, side, grid, is_door):
    shell = m.hull
    w, h = len(grid[0])-1, len(grid)-1
    reverse = side < 0
    # Split the last interval at each end. Fan the extra samples out from
    # the existing corner vertices, leaving the surrounding loft untouched.
    def steps(n):
        if not is_door:
            return list(range(n+1))
        return [0,.5,*range(1,n),n-.5,n]

    cols,rows_d = steps(w),steps(h)
    border = [(cols[i],rows_d[j]) for i,j in perimeter(len(cols)-1,len(rows_d)-1)]
    outside = [grid[round(j)][round(i)] for i,j in border]

    def layout(i, j, lip=0):
        u, v = 2*i/w-1, 2*j/h-1
        if is_door:
            # Narrow the forward, inboard end. Keep the hinge line straight
            # and concentrate the end rows in the rolled corners.
            # Quadratic corner in parameter space. Apply before tapering so
            # the four returns and the moving lip follow the same curve.
            a,b = min(i,w-i),min(j,h-j)
            if a+b<1:
                t = .5+.5*(a-b)
                i = t*t if i<w/2 else w-t*t
                j = (1-t)**2 if j<h/2 else h-(1-t)**2
                u = 2*i/w-1
            u = .84*u+.16*u**3
            spacing = (-1.,-.805,-.46,0.,.46,.825,1.)
            k = min(int(j),h-1)
            v = mix(spacing[k],spacing[k+1],j-k)
            cut = .021*max(0,-v)**1.55 * ((1+u)*.5)**2
            x = .240-u*(.077-lip)+cut
            d = 2.374+v*(.092-lip)+.005*max(0,-v)**2*((1+u)*.5)**4
            return x,d
        # Rounded heel and shallow runout just behind the panel seam.
        a = u*sqrt(1-.5*v*v)
        b = v*sqrt(1-.5*u*u)
        return X-a*(.034-lip)*(1-.13*b), 2.675+b*(.190-lip)

    def skin(s, x, d, drop=0):
        k, z = section(d, x)
        return s.pt(side*x, d, z-drop, fore_uv(d, k))

    # Continue the same interpolated skin and UV field right up to the cut.
    rim = outside
    for t in (.38, .72, .94, 1.):
        ring = []
        for (i,j), (idx, _) in zip(border, outside):
            p = shell.verts[idx]
            x, d = layout(i, j)
            ring.append(skin(shell, mix(abs(p.x),x,t), mix(m.frame.y(0)-p.y,d,t)))
        shell.bridge(rim, ring, SKIN, reverse, loop=True)
        rim = ring

    if not is_door:
        # The forward end is painted, with no separate long stainless liner.
        # The short, shadowed slot begins where the tube enters the deck.
        def tile(i,j,lip):
            u, v = 2*i/w-1, 2*j/h-1
            scale = 1-26*lip
            return ((3904+110*scale*u*sqrt(1-.5*v*v))/4096,
                    1-(414+240*scale*v*sqrt(1-.5*u*u))/4096)
        rim = [(point[0],tile(i,j,0)) for point,(i,j) in zip(rim,border)]
        for lip, depth in [(.002,.00045),(.004,.002),(.006,.005),
                           (.007,.009),(.009,.033),(.012,.050)]:
            def scoop(i, j):
                x,d = layout(i,j,lip)
                rear = ease(2.560,2.716,d)
                return skin(shell,x,d,depth*(.14+.86*rear))[0],tile(i,j,lip)
            nxt = [scoop(*ij) for ij in border]
            shell.bridge(rim,nxt,SKIN,reverse,loop=True)
            rim = nxt
        shell.strips([[scoop(i,j) for i in range(w+1)] for j in range(h+1)],
                     SKIN, reverse)
        muzzle(m,side)
        return

    # Keep the approved straight hinge datum independent of corner rounding.
    p, q = [Vector(m.frame.point(side*.3148,d,section(d,.3148)[1]))
            for d in (2.2842,2.4478)]
    axis = (p-q).normalized()*side
    pivot = (p+q)*.5
    pivot.z -= .002

    # Reuse the lower half of the gun atlas for the floor and stamped back.
    def tile(i,j,y):
        return ((3794+220*i/w)/4096,1-(y+220*j/h)/4096)

    def pan(i,j,lip,depth):
        x,d = layout(i,j,lip)
        z = pivot.z+(pivot.y-m.frame.y(d))*(q.z-p.z)/(p.y-q.y)-depth
        # The forward end of the liner turns up toward the sill.
        z += .025*max(0,1-j/2)**2
        return shell.pt(side*x,d,z,tile(i,j,718))

    # A stepped seat and a folded return lead down into a drained bay.
    # The bottom follows the hinge rake, leaving room for the moving insert.
    for lip, depth, mat in [(.0006,.001,SKIN),(.0008,.008,"Seal"),
                            (.0035,.009,"Graphite"),(.004,.011,"Well")]:
        nxt = [skin(shell,*layout(i,j,lip),depth) for i,j in border]
        shell.bridge(rim,nxt,mat,reverse,loop=True)
        rim = nxt
    # Unroll the four sides into a continuous strip. The seams follow
    # the corners even where the liner depth changes on the curved deck.
    rows = []
    span = [i+j if j==0 or i==w else 2*(w+h)-i-j for i,j in border]
    span.append(2*(w+h))
    for points,y in [(rim,354),([pan(i,j,.005,.056) for i,j in border],556),
                     ([pan(i,j,.008,.062) for i,j in border],586)]:
        rows.append([(point[0],atlas(48+600*k/span[-1],y))
                     for k,point in zip(span,points+points[:1])])
    shell.strips(rows,SKIN,reverse)
    lip,depth = .014,.067
    rim = [pan(i,j,lip,depth) for i,j in border]
    shell.bridge(rows[-1][:-1],rim,"Graphite",reverse,loop=True)
    shell.strips([[pan(i,j,lip,depth) for i in cols] for j in rows_d],SKIN,reverse)

    name = "GunGasDeflector_" + ("L" if reverse else "R")
    leaf = Surface(m, name)
    face = {(i,j):skin(leaf,*layout(i,j,.0022)) for i in cols for j in rows_d}
    back = {(i,j):(skin(leaf,*layout(i,j,.010),.006)[0],tile(i,j,986))
            for i in cols for j in rows_d}
    for points,flip in ((face,reverse),(back,not reverse)):
        leaf.strips([[points[i,j] for i in cols] for j in rows_d],SKIN,flip)
    wall = [[face[ij] for ij in border]]
    for gap,drop in [(.0018,.0008),(.0024,.0033),(.007,.0038)]:
        wall.append([skin(leaf,*layout(i,j,gap),drop) for i,j in border])
    wall.append([back[ij] for ij in border])
    leaf.strips(wall, ["Frame","Graphite","Titanium","Graphite"], not reverse, loop=True)
    reliefs(leaf,pivot,axis,side)

    # Short end bushings and shoulders, kept distinct from the long panel seam.
    for s in (-1,1):
        end_pin = pivot - .016*side*axis if s==-side else pivot
        turn(m.trim,end_pin,s*axis,[(.048,.0021),(.049,.0033),(.057,.0033),
             (.057,.002),(.059,.002),(.059,.0033),(.073,.0033),(.074,.0022),
             (.086,.0022)],12,["Gunmetal","Graphite","Steel","Graphite","Steel",
                            "Graphite","Gunmetal","Graphite"],close="Gunmetal")
    obj = leaf.emit(pivot)
    m.assembly.motion(obj, GROUP, axis, 0, TRAVEL)
    obj["ocs_part"] = name
    obj["ocs_hinge"] = list((axis.x,axis.z,-axis.y))
    obj["ocs_limits_deg"] = [0.,TRAVEL]
    obj["ocs_range_deg"] = TRAVEL


def install(m, side, grid):
    assert len(grid) == len(stations) and not m.frame.tandem
    insert(m, side, grid[:front_rows+1], True)
    insert(m, side, grid[front_rows:], False)
