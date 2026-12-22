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


def reliefs(leaf, pivot, axis, side):
    """Small ring silhouettes from the open inset, built into the inner face.

    Their exact support is inferred. Keep all of it on the existing leaf node.
    Work in the sloping hinge frame so the two sides share a single section.
    """
    inward = Vector((-side,0,0))
    up = axis.cross(inward)
    # Work back from the silhouette in the open-position drawing. Match
    # the two circular outlines to the direction of the visible barrel.
    across = Matrix.Rotation(-radians(TRAVEL),3,axis) @ Vector((0,side,0))
    for along,offset,height in ((-.006,.117,-.029),(-.054,.104,-.032)):
        origin = pivot + along*side*axis
        center = origin + offset*inward + height*up
        turn(leaf,center,across,[(-.007,.022),(-.005,.025),(.005,.025),
             (.007,.022),(.007,.016),(.006,.014),(-.006,.014),
             (-.007,.016),(-.007,.022)],24,
             ["Titanium","Graphite","Titanium","Titanium","Frame","Graphite",
              "Frame","Titanium"])

        # Pressed web with a narrow rolled edge. The two feet follow the
        # curved skin across its width and terminate inside its thickness.
        def seat(u):
            v = .05
            for _ in range(4):
                pt = origin+u*inward+v*up
                z = section(leaf.model.frame.y(0)-pt.y,abs(pt.x))[1]
                v += (z-.003-pt.z)/up.z
            return u,v

        def web(t,w):
            x = offset
            outline = [(x-.012+t,height+.018),(x+.012-t,height+.018),
                       (x+.021-t,height+.021),(x+.020-t,.009),
                       seat(x+.022-t),seat(x),seat(x-.022+t),seat(x-.041+t),
                       (x-.028+t,.026),(x-.021+t,height+.021)]
            return [leaf.vertex(origin+u*inward+v*up+w*axis) for u,v in outline]

        rows = [web(t,w) for t,w in ((.002,-.005),(0,-.0035),(0,.0035),(.002,.005))]
        leaf.strips(rows,["Titanium","Graphite","Titanium"],loop=True,caps="Graphite")


def insert(m, side, grid, is_door):
    shell = m.hull
    w, h = len(grid[0])-1, len(grid)-1
    border = perimeter(w, h)
    outside = [grid[j][i] for i, j in border]
    reverse = side < 0

    def layout(i, j, lip=0):
        u, v = 2*i/w-1, 2*j/h-1
        if is_door:
            # Break the four corners without disturbing the grid shared with the nose.
            if abs(u)==abs(v)==1:
                u, v = u*.955, v*.968
            return .240-u*(.077-lip), 2.374+v*(.092-lip)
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
        # Plain tube with a fine edge roll, no flared collar.
        z = section(2.62,X)[1]
        tip = Vector(m.frame.point(side*X, 2.498, z))
        turn(m.trim,tip,(0,1,0),[(-.354,.016),(-.003,.016),(-.0005,.0159),
             (0,.0153),(0,.0106),(-.00065,.010)],
             32,["Graphite","Graphite","Gunmetal","Gunmetal","Boot"])
        # Keep direct editor light off the interior by giving it a separate
        # occluded strip at the end of the same alloy tile.
        axis = Vector((0,1,0))
        a = axis.orthogonal().normalized()
        b = axis.cross(a)
        def ring(distance,radius):
            return [m.trim.vertex(tip-distance*axis+radius*(a*cos(tau*i/32)+b*sin(tau*i/32)),
                    ((3810+5*i)/4096,1-(671.5+130*distance)/4096)) for i in range(33)]
        m.trim.strips([ring(.00065,.010),ring(.095,.010),ring(.096,0)],SKIN)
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
        return shell.pt(side*x,d,z,tile(i,j,718))

    # A stepped seat and a folded return lead down into a drained bay.
    # The bottom follows the hinge rake, leaving room for the moving insert.
    for lip, depth, mat in [(.0006,.001,SKIN),(.0008,.010,"Seal"),
                            (.0038,.011,"Graphite"),(.0045,.015,"Well")]:
        nxt = [skin(shell,*layout(i,j,lip),depth) for i,j in border]
        shell.bridge(rim,nxt,mat,reverse,loop=True)
        rim = nxt
    for lip,depth,mat in [(.005,.059,"Graphite"),(.012,.068,"Seal")]:
        nxt = [pan(i,j,lip,depth) for i,j in border]
        shell.bridge(rim,nxt,mat,reverse,loop=True)
        rim = nxt
    shell.strips([[pan(i,j,lip,depth) for i in range(w+1)]
                  for j in range(h+1)],SKIN,reverse)

    name = "GunGasDeflector_" + ("L" if reverse else "R")
    leaf = Surface(m, name)
    face = [[skin(leaf,*layout(i,j,.0022)) for i in range(w+1)] for j in range(h+1)]
    back = [[(skin(leaf,*layout(i,j,.010),.006)[0],tile(i,j,986))
             for i in range(w+1)] for j in range(h+1)]
    leaf.strips(face, SKIN, reverse)
    leaf.strips(back, SKIN, not reverse)
    wall = [[face[j][i] for i,j in border]]
    for gap,drop in [(.0018,.0008),(.0024,.0036),(.007,.0038)]:
        wall.append([skin(leaf,*layout(i,j,gap),drop) for i,j in border])
    wall.append([back[j][i] for i,j in border])
    leaf.strips(wall, ["Frame","Graphite","Titanium","Graphite"], not reverse, loop=True)
    reliefs(leaf,pivot,axis,side)

    # Short end bushings and shoulders, kept distinct from the long panel seam.
    for s in (-1,1):
        end_pin = pivot - .016*side*axis if s==-side else pivot
        turn(m.trim,end_pin,s*axis,[(.048,.003),(.049,.0045),(.057,.0045),
             (.057,.003),(.059,.003),(.059,.0045),(.073,.0045),(.074,.003),
             (.086,.003)],12,["Steel","Gunmetal","Steel","Graphite","Steel",
                            "Gunmetal","Steel","Graphite"],close="Gunmetal")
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
