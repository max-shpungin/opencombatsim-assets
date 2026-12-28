# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Northrop webbing and HBU release cover. Local right, forward, up in mm.

Fig 1-70 supplies the fastened layout. Studies 32 and 35 show the soft
doubled drop, bias and muted sage tape. Slack, cut finish and the pressing
profile are estimates. Retain the fitted pan, lumbar pad, tangs, hinge
bore, catch plate height, button, rest poses and full travel.
"""
import numpy as np

from generate import unit
from pad_join import weave
from seatwork import Tools
from tread import bell, field
from webbing_fit import normals


SEAT = 'Northrop_Albedo_PBR'


def pressing():
    # The cheeks and the curled nose used to be three crossing extrusions.
    # Use a single pressing with an inset pocket for the squeeze plate.
    # Section in YZ runs from the heel under the lip and back over its top.
    edge = np.array([[4., -3.2], [8.4, -3.77], [30.4, -3.77], [32.62, -3.2],
                     [35.23, -.57], [35.94, .97], [36.14, 3.58], [35.8, 4.54],
                     [34.95, 5.22], [30.68, 5.14], [27., 3.2], [4., 3.2]])
    tangent = unit(np.roll(edge, -1, axis=0)-edge)
    out = tangent[:, ::-1]*[1, -1]
    bisect = unit(out+np.roll(out, 1, axis=0))
    inset = edge-.47*bisect/np.sum(out*bisect, axis=1, keepdims=True)
    throat = np.array([edge[0], [5.4, -3.2-.57*1.4/4.4], [5.4, -1.25],
                       [30.06, -1.25], [30.06, 4.52], *edge[9:]])
    job = Tools()

    def strip(points, faces, shading=None, black=False):
        # Planar projection in the local face. Share the metal chart with
        # the hinge. Preserve the dark finish of the recessed seat only.
        q = np.asarray(points)
        tri = np.asarray(faces)
        if tri.ndim == 1:
            tri = tri[None]
        a, b, c = q[tri[0]]
        axis = unit(np.cross(b-a, c-a))
        along = unit(b-a)
        uv = (q-q.mean(0))@np.stack([along, np.cross(axis, along)]).T
        tex = [1280, 512 if black else 1216]+4.15*uv
        m = np.broadcast_to(axis, q.shape) if shading is None else np.asarray(shading)
        job.patch(q, m, tex, tri)

    def quad(a, b, c, d, shading=None, black=False):
        strip([a, b, c, d], [[0, 1, 2], [0, 2, 3]], shading, black)

    def section(x, yz):
        return np.c_[np.full(len(yz), x), yz]

    # Normal roll across the 0.47 mm shoulder, never across the button
    # pocket. Each end of the long front band has the same radial normal.
    def radial(x):
        return unit(section(x, bisect))

    side, back = [], []
    for sign in (-1, 1):
        rim = section(sign*17.98, edge)
        cap = section(sign*18.45, inset)
        lip = section(sign*16.07, throat)
        side.append(rim)
        back.append(lip)
        roll = radial(.24*sign)
        flat = radial(5.8*sign)
        tri = np.array([[10, i, (i+1) % 12] for i in (11, *range(9))])
        strip(cap, tri[:, ::sign], flat)
        for i in range(12):
            j = (i+1) % 12
            border = [rim[i], rim[j], cap[j], cap[i]]
            shades = [roll[i], roll[j], flat[j], flat[i]]
            strip(border, np.array([[0, 1, 2], [0, 2, 3]])[:, ::sign], shades)

        # Side wall inside the button pocket. Keep the heel in the hinge
        # and preserve the full 32.14 mm clear span between the uprights.
        inside = [[0, 1, 2], [0, 2, 7], [2, 3, 6], [2, 6, 7], [3, 4, 6], [4, 5, 6]]
        strip(lip, np.array(inside)[:, ::-sign])
        for i in (9, 10, 11):
            j = (i+1) % 12
            u, v = i-4, (i-3) % 8
            points = [lip[u], lip[v], rim[j], rim[i]]
            shading = [radial(0)[i], radial(0)[j], roll[j], roll[i]]
            strip(points, np.array([[0, 1, 2], [0, 2, 3]])[:, ::sign], shading)
        strip([lip[0], lip[1], rim[1], rim[0]],
              np.array([[0, 1, 2], [0, 2, 3]])[:, ::sign],
              [radial(0)[0], radial(0)[1], roll[1], roll[0]])

    left, right = side
    a, b = back
    l, r, c = radial(-.24), radial(.24), radial(0)
    quad(a[1], left[1], right[1], b[1], [c[1], l[1], r[1], c[1]])
    for i in range(1, 8):
        j = i+1
        quad(left[i], left[j], right[j], right[i], [l[i], l[j], r[j], r[i]])
    strip([left[8], left[9], a[5], b[5], right[9], right[8]],
          [[0, 1, 2], [0, 2, 3], [0, 3, 5], [3, 4, 5]],
          [l[8], l[9], c[9], c[9], r[9], r[8]])
    for i in (1, 2, 3, 4):
        quad(a[i+1], a[i], b[i], b[i+1], black=i < 3)
    return np.vstack(job.blocks), np.asarray(job.faces)


def release(a, repack, station):
    key = 'hbu_release_'+station, SEAT
    v, n, t, f = a.unpack(key)
    # The bored hinge is the sole connected shell behind the origin.
    # Follow positional splits too, including its full buried bearings.
    _, inverse = np.unique(v, axis=0, return_inverse=True)
    faces = inverse.ravel()[f]
    hinge = v[f, 2].max(1) > 0
    while True:
        more = np.isin(faces, faces[hinge]).any(1)
        if np.array_equal(more, hinge):
            break
        hinge = more
    assert abs(v[f[hinge], 2].min()+9.4) < .001 and v[f[~hinge], 2].max() < -3.99
    data, tri = pressing()
    run, = a.parts[key]['extras']['source_runs']
    repack(a, key, np.vstack([v, data[:, [0, 2, 1]]*[1, 1, -1]]),
           np.vstack([n, data[:, [3, 5, 4]]*[1, 1, -1]]), np.vstack([t, data[:, 6:]]),
           f, hinge, (run[0], tri+len(v)))


def drape(job, p, n, t, f, side, rear, lower):
    x, y, z = p.T
    lo, hi = (680, 732) if lower else (537 if side < 0 else 513, 605)
    free = (t[:, 0] > 832) & (t[:, 0] < 1024) & (t[:, 1] > 1024)
    free &= (x*side > 0) & (x*side < 141) & (y < 0) & (-z > lo) & (-z < hi)
    work = free[f].any(1)
    ids = np.unique(f[work])
    pts, inverse = np.unique(p[ids], axis=0, return_inverse=True)
    rows = np.argsort(-pts[:, 2]).reshape(-1, 4)
    assert len(rows) == (5 if lower else 6)
    # Each transverse section has two 2.4 mm selvedges. Keep their
    # separation and the full width even where the unloaded edge twists.
    rows = np.array([s[np.lexsort((pts[s, 1], np.sign(pts[s, 0]-pts[s, 0].mean())))]
                     for s in rows])
    rings = pts[rows]
    centers = rings.mean(1)
    hand = 2*rear-1
    if lower:
        # At the toe, the lap tang pulls the inner edge in first. Both
        # ends and the loaded courses of the cushion stay in place.
        dx = (.86*side+.52*hand)*np.array([.89, 2.24, 1.13])
        dy = (.91-.44*hand*side)*np.array([.96, 2.23, 1.37])
        yaw = (.74*side+.34*hand)*np.array([.047, .139, .088])
        bank = (.62*hand-.45*side)*np.array([.041, .107, .074])
    else:
        # Two different lengths emerge from the adjusters. The bias of
        # the longer run changes later and the two chairs carry unequal slack.
        dx = (.86*side-.31*hand)*np.array([1.22, 3.83, 4.79, 2.45])
        dy = (.53*side-.71*hand)*np.array([.46, 2.65, 3.36, 1.66])
        yaw = (.73*side-.34*hand)*np.array([.054, .164, .214, .117])
        bank = (.4*side+.69*hand)*np.array([.041, .113, .137, .065])
    for k, (u, v, a, b) in enumerate(zip(dx, dy, yaw, bank), 1):
        ca, sa, cb, sb = np.cos(a), np.sin(a), np.cos(b), np.sin(b)
        rot = np.array([[ca*cb, sa*cb, -sb], [-sa, ca, 0], [ca*sb, sa*sb, cb]])
        rings[k] = (rings[k]-centers[k])@rot+centers[k]+[u, v, 0.]
    pts[rows] = rings
    p[ids] = pts[inverse.ravel()]
    wide = work & (np.ptp(t[f, 0], axis=1) > 170)
    front = wide & (n[f, 1].mean(1) > .25)
    assert front.sum() == 2*(len(rows)-1)
    for mask, amount in ((work & ~wide, .24), (wide, .105)):
        moved = np.unique(f[mask])
        moved = moved[free[moved]]
        m = normals(p, f[mask])
        # Preserve the eased edge between the fabric face and its narrow
        # return. Do not blend the two skins through the thickness.
        near = rows.ravel()
        order = np.argsort(near)[inverse.ravel()[np.searchsorted(ids, moved)]]
        i, j = np.divmod(order, 4)
        dirn = rings[i, j]-rings[i, j ^ (1 if amount > .2 else 2)]
        n[moved] = unit(m[moved]+amount*unit(dirn))
    if lower:
        return np.zeros(len(f), bool)

    # Three intermediate warp samples carry the shallow arch through the
    # unloaded length. Both skins share every diagonal, tuck and station.
    # Use the original longitudinal chart and stitch pitch without a reset.
    line = np.unique(t[f[front], 1])[::-1]
    assert len(line) == 6
    gauge = unit((rings[:, 1]-rings[:, 0])+(rings[:, 3]-rings[:, 2]))
    middle = np.array([2, 3, 4])
    bias = np.array([.37, .47, .60]) if hand*side > 0 else np.array([.62, .49, .38])
    depth = [1.22, 1.83, .91] if side < 0 else [1.04, 1.66, 1.41]
    tri = np.array([[0, 1, 3], [0, 3, 2], [2, 3, 12], [3, 5, 12], [12, 4, 2],
                    [4, 12, 13], [4, 13, 6], [12, 5, 7], [12, 7, 13],
                    [6, 13, 14], [6, 14, 8], [13, 7, 9], [13, 9, 14],
                    [8, 14, 10], [14, 11, 10], [14, 9, 11]])
    for outer in (0, 1):
        edge = rings[:, [outer, outer+2]]
        xyz = edge[middle, 0]+bias[:, None]*(edge[middle, 1]-edge[middle, 0])
        xyz += gauge[middle]*np.array(depth)[:, None]
        q = np.vstack([edge.reshape(-1, 3), xyz])
        uv = np.vstack([np.c_[np.tile([840.25, 1015.75], 6), np.repeat(line, 2)],
                        np.c_[840.25+175.5*bias, line[middle]]])
        faces = tri[:, ::(1 if outer else -1)]
        m = normals(q, faces)
        across = unit(edge[:, 1]-edge[:, 0])
        m[:12:2] = unit(m[:12:2]-.105*across)
        m[1:12:2] = unit(m[1:12:2]+.105*across)
        # The longitudinal grain and highlight continue into the fitted
        # area at the roll. Match both sides of that chart boundary.
        terminals = np.unique(f[wide])
        for j in (0, 1, 10, 11):
            hit = terminals[(p[terminals] == q[j]).all(1)]
            if len(hit):
                m[j] = unit(m[j]+n[hit[0]])
                n[hit] = m[j]
        job.patch(q, m, uv, faces)
    return wide


def terminations(p, n, t, f):
    # Register the cap against its actual sewn face. The two anchor ends
    # and the lower loops do not share the same unwind or chart direction.
    width = np.ptp(t[f, 0], axis=1)
    web = ((t[:, 0] > 640) & (t[:, 0] < 1024) & (t[:, 1] > 1024))[f].all(1)
    sewn = web & (width > 170) & (abs(t[f, 1].max(1)-2025.55) < .01)
    cut = web & (abs(width-165) < .1) & (abs(t[f, 1].max(1)-1734) < .3)
    seam, edge = np.unique(f[sewn]), np.unique(f[cut])
    assert len(seam) == len(edge) == 40
    assert not np.isin(f[~(sewn | cut)], np.r_[seam, edge]).any()
    distance = np.linalg.norm(p[edge, None]-p[seam], axis=2)
    match = seam[distance.argmin(1)]
    outer = distance.min(1) < .001
    assert outer.sum() == 20 and np.max(distance.min(1)) < 2.45
    # Round over the fused ends. The narrow strip has its own relief,
    # not the longitudinal courses of the wide face seen end-on.
    outward = unit(n[match])
    n[match[outer]] = unit(outward[outer]+.154*n[edge[outer]])
    n[edge] = unit(n[edge]+np.where(outer, .38, -.09)[:, None]*outward)
    # Match the width of the two charts, stitching to the outer selvedge.
    t[seam, 0] = 1426+(t[seam, 0]-640) % 192
    t[seam, 1] = np.where(t[seam, 1] > 2000, 160, 88)
    t[edge, 0] = t[match, 0]
    t[edge, 1] = np.where(outer, 28, 42)


def ends(a, sheet):
    # Small charts in the vacant part of the Northrop sheet. Pale sage
    # thread, a compacted channel, and a less reflective face at the cut.
    hues = [[0, 10, -5], [0, 12, -1]]
    y, x = np.indices((48, 192))
    v = (y-18.5)/7
    tooth = field(x, y, 1.46, 718)
    rim = bell((v+.64)/.24)
    shade = 117+2.7*tooth+6*rim-10*np.clip(v, 0, 1)
    height = -.91*np.minimum(v*v, 1)+.062*tooth+.18*rim
    weave(a, sheet, 1426, 16, shade, height, 254-29*bell((v-1)/.36),
          211+2*tooth-12*rim, hues)

    y, x = np.indices((120, 192))
    u, v = x-95.5, y-59.5
    thread = channel = 0.
    # Develop each row of stitches along its own arc length. Full pitches
    # on the diagonals and the same needle spacing at both short ends.
    a0, b0, c0, d0 = (-68, -26), (68, -26), (68, 26), (-68, 26)
    for start, end in ((a0, b0), (b0, c0), (c0, d0), (d0, a0), (a0, c0), (d0, b0)):
        dx, dy = np.subtract(end, start)
        length = np.hypot(dx, dy)
        s = ((u-start[0])*dx+(v-start[1])*dy)/length
        step = length/round(length/13.)
        h = (s % step)-step/2
        lane = ((u-start[0])*dy-(v-start[1])*dx)/length
        lane += .14*np.sin(.37*s+dx)
        r = np.hypot(lane, np.maximum(-s, np.maximum(0, s-length)))
        channel = np.maximum(channel, bell(r/2.17))
        thread = np.maximum(thread, bell(r/1.16)*bell((h/(step*.405))**4))
    side = np.minimum(x, 191-x)
    channel = np.maximum(channel, bell((side-23.25)/1.68))
    rib = np.cos(2*np.pi*(x+.24)/5)
    grain = field(x, y, 2.2, 967)
    cord = bell((side-15)/1.89)
    depth = .063*rib+.029*grain-.44*channel+.36*thread+.37*cord
    fade = bell((side-7)/6)
    shade = 126+5*rib+1.6*grain-16*fade+13*cord-16*channel+75*thread
    weave(a, sheet, 1426, 64, shade, depth, 255-10*channel,
          194+16*fade-4*rib-17*thread, hues)


def apply(a, sheet, repack):
    for rear, station in enumerate(('Front', 'Rear')):
        release(a, repack, station)
        key = 'EjectionSeat_'+station, SEAT
        v, m, t, f = a.unpack(key)
        p = v[:, [0, 2, 1]]*[1, -1, 1]+[0, -40, -760]
        n = m[:, [0, 2, 1]]*[1, -1, 1]
        job = Tools()
        cut = np.zeros(len(f), bool)
        for side in (-1, 1):
            for lower in (False, True):
                cut |= drape(job, p, n, t, f, side, rear, lower)
        terminations(p, n, t, f)
        data = np.vstack(job.blocks)
        run, = a.parts[key]['extras']['source_runs']
        q = np.vstack([p, data[:, :3]])
        axes = np.vstack([n, data[:, 3:6]])
        repack(a, key, (q-[0, -40, -760])[:, [0, 2, 1]]*[1, 1, -1],
               axes[:, [0, 2, 1]]*[1, 1, -1], np.vstack([t, data[:, 6:]]),
               f, ~cut, (run[0], np.asarray(job.faces)+len(v)))
    ends(a, sheet)
