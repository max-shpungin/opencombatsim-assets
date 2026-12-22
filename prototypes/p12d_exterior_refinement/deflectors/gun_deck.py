# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Paired F-5E exterior recesses. Dimensions and deployment are visual estimates."""
from math import cos, sin, sqrt, tau
from mathutils import Vector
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


def insert(m, side, grid, is_door):
    shell = m.hull
    w, h = len(grid[0])-1, len(grid)-1
    border = perimeter(w, h)
    outside = [grid[j][i] for i, j in border]
    reverse = side < 0

    def layout(i, j, lip=0):
        u, v = 2*i/w-1, 2*j/h-1
        if is_door:
            return X-u*(.055-lip), 2.366+v*(.084-lip)
        # Rounded heel and shallow runout just behind the panel seam.
        a = u*sqrt(1-.5*v*v)
        b = v*sqrt(1-.5*u*u)
        return X-a*(.034-lip)*(1-.13*b), 2.680+b*(.185-lip)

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
                    1-(685+480*scale*v*sqrt(1-.5*u*u))/4096)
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
        turn(m.trim,tip,(0,1,0),[(-.354,.016),(-.003,.016),(-.0005,.0157),
             (0,.015),(0,.0104),(-.00065,.010)],
             32,["Graphite","Gunmetal","Gunmetal","Graphite","Boot"])
        # Keep direct editor light off the interior by giving it a separate
        # occluded strip at the end of the same alloy tile.
        axis = Vector((0,1,0))
        a = axis.orthogonal().normalized()
        b = axis.cross(a)
        def ring(distance,radius):
            return [m.trim.vertex(tip-distance*axis+radius*(a*cos(tau*i/32)+b*sin(tau*i/32)),
                    ((3810+5*i)/4096,1-(1200+260*distance)/4096)) for i in range(33)]
        m.trim.strips([ring(.00065,.010),ring(.095,.010),ring(.096,0)],SKIN)
        return

    # A real blind pocket remains behind the closed leaf, with a turned-down
    # jamb and a dark sill. Keep the outside paint continuous across the gap.
    for lip, depth, mat in [(.0006,.001,SKIN),(.0008,.006,"Seal"),(.002,.038,"Well"),
                            (.008,.044,"Graphite")]:
        nxt = [skin(shell,*layout(i,j,lip),depth) for i,j in border]
        shell.bridge(rim,nxt,mat,reverse,loop=True)
        rim = nxt
    shell.strips([[skin(shell,*layout(i,j,lip),depth) for i in range(w+1)]
                  for j in range(h+1)],"Well",reverse)
    # The manual inset shows two circular features on the forward wall.
    for x in (X-.021, X+.020):
        stem = Vector(m.frame.point(side*x,2.293,section(2.293,x)[1]-.024))
        turn(m.trim,stem,(0,-1,0),[(-.004,.012),(.002,.012),(.003,.009),
             (.001,.008),(.001,0)],16,["Graphite","Steel","Gunmetal","Depth"])

    name = "GunGasDeflector_" + ("L" if reverse else "R")
    leaf = Surface(m, name)
    def panel(gap, drop):
        return [[skin(leaf,*layout(i,j,gap),drop) for i in range(w+1)] for j in range(h+1)]
    face = panel(.0022,0)
    back = panel(.0027,.004)
    leaf.strips(face, SKIN, reverse)
    leaf.strips(back, "Titanium", not reverse)
    wall = [[row[j][i] for i,j in border] for row in (face, panel(.0018,.0008), back)]
    leaf.strips(wall, ["Frame","Graphite"], not reverse, loop=True)

    # Outboard hinge line through the long edge. Its rake follows the deck.
    p, q = [leaf.verts[row[0][0]].copy() for row in (face[0],face[-1])]
    axis = (p-q).normalized()
    pivot = (p+q)*.5
    pivot.z -= .002
    axis *= side
    for dist in (-.052,.052):
        turn(m.trim,pivot+dist*axis,axis,[(-.012,.0029),(.012,.0029)],
             12,"Gunmetal",close="Gunmetal")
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
