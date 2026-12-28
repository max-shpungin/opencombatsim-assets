# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Northrop lumbar tuck, cushion and fastened lap links in eye-relative mm.

Studies 32 and 35 show the pale lumbar cover and finely ribbed tan pan.
Use the latched F-2 arrangement of f2_harness. The return profiles,
seam allowance, fixed link shoulders and textile loads are visual fits.
"""
import numpy as np

from generate import unit
from seat_relief import bridge
from tread import bell, field, smooth
from webbing_fit import cloth_color, normals, stamp
from pillow_fit import imprint


LATCH = np.array([-3.11, 105., -737.64])


def links(p, f):
    # The old tongue reached only one side, ending 0.78 mm shy of each
    # cheek there. Seat two fixed steel links in the housing and both
    # pairs of cheeks. Keep the existing 7.04 mm rollers, brass adjusters,
    # shoulder eyes and release kinematics. The eyes pass under the throat.
    x, y, z = (p-LATCH).T
    plate = (x > 4.99) & (x < 36.01) & (abs(y) < 18.01)
    plate &= np.isin(z.round(3), [-4.32, .12, 1.07])
    cut = plate[f].all(1)
    assert 24 <= cut.sum() <= 44 and np.array_equal(cut, plate[f].any(1))

    parts, faces = [], []
    # Ends at |y|=20.18 sit 1.40 mm inside the cheek walls. Keep the
    # outer rolled edge clear of the adjacent 2.55 mm radius pin.
    cap = [[0, 1, 4], [0, 4, 5], [1, 2, 3], [1, 3, 4]]
    walls = [[[0, 1, 7], [0, 7, 6]], [[1, 2, 12], [1, 12, 8], [1, 8, 7]],
             [[2, 3, 13], [2, 13, 12]], [[12, 13, 9], [12, 9, 8]],
             [[3, 4, 13], [4, 10, 13], [10, 9, 13]], [[4, 5, 11], [4, 11, 10]],
             [[5, 0, 6], [5, 6, 11]]]
    for side, outer in ((-1, 33.2), (1, 33.92)):
        ring = np.array([[23.52, -12.75], [29., -20.18], [outer, -20.18],
                         [outer, 20.18], [29., 20.18], [23.52, 12.75]])
        lower = np.c_[ring, np.full(6, -4.32)]
        upper = np.c_[ring, np.full(6, 1.07)]
        upper[2:4, 0] -= .95
        lip = np.c_[ring[2:4], [.12, .12]]
        shape = np.vstack([lower, upper, lip])
        for group in (np.array(cap)[:, ::-1], np.array(cap)+6, *walls):
            ids, remap = np.unique(np.ravel(group), return_inverse=True)
            tri = remap.reshape(-1, 3)
            q = shape[ids]
            a, b, c = q[tri[0]]
            n = unit(np.cross(b-a, c-a))
            # One planar steel projection per formed face. The existing
            # metal chart is read only, including its original milling.
            along = unit(q[1]-q[0])
            uv = [1280, 1216]+4.9*(q-q.mean(0))@np.array([along, np.cross(n, along)]).T
            assert np.all(abs(uv-[1280, 1216]) < [112, 130])
            m = np.broadcast_to(n, q.shape).copy()
            if n[0] > .6:
                # Roll the highlight into the outer flat.
                m[ids >= 12] = unit(np.array([1., 0., .42]))
                m[(ids == 8) | (ids == 9)] = unit(np.array([.42, 0., 1.]))
            signs = [side, 1, 1]
            faces.append(sum(map(len, parts))+tri[:, ::side])
            parts.append(np.c_[LATCH+q*signs, m*signs, uv])
    return cut, np.vstack(parts), np.vstack(faces)


def fold(p, m, t, f, rear, pan, pad):
    x, y, z = p.T
    v = t[:, 1]
    # Depress only the last course under the lumbar cushion. The U-notch,
    # occupied hardware bed and side piping retain their original positions.
    sunk = pan & (abs(v-889.43) < .03) & (abs(x) < 150)
    assert sunk.sum() == 7
    z[sunk] -= 1.02+.4*np.sin(.033*x[sunk]+2.6*rear)
    crown = f[pan[f].all(1)]
    m[sunk] = normals(p, crown)[sunk]

    # Reuse the two rolls that used to turn under the surface of the
    # pan. Keep all the vertices and stitch splits outside this panel.
    shoulder = pad & ((abs(v-387.68) < .03) | (abs(v-403.68) < .03))
    courses = [np.flatnonzero(shoulder)]
    columns = [np.array([-138., -94., -46., 0., 46., 94., 138.]),
               np.array([-140.4, -73., 0., 73., 140.4]), np.array([-141.73, 0., 141.73])]
    old = shoulder.copy()
    extension = []
    for i, (outer, mid) in enumerate(((446.94, 455.18), (459.32, 470.89), (470.51, 484.78))):
        wing = pad & (abs(v-outer) < .03)
        row = pad & (abs(v-mid) < .03)
        assert wing.sum() == 2
        old |= wing | row
        # The contact cull can remove the hidden end of the last row
        # from a compact study. Restore that knot in a section replay.
        ids = []
        for u in columns[i]:
            hit = np.flatnonzero(row & (abs(x-u) < .10))
            if len(hit):
                ids.append(hit.item())
            else:
                ids.append(len(p)+len(extension))
                extension.append([u, 0., 0.])
        assert row.sum() == np.isin(ids, np.flatnonzero(row)).sum()
        courses.append(np.r_[np.flatnonzero(wing), ids])
    cut = old[f].all(1)
    assert 28 <= cut.sum() <= 34
    p = np.vstack([p, extension])
    m = np.vstack([m, np.zeros((len(extension), 3))])
    t = np.vstack([t, np.zeros((len(extension), 2))])
    courses = [idx[np.argsort(p[idx, 0])] for idx in courses]
    assert list(map(len, courses)) == [13, 9, 7, 5]

    # Lower panel, turn and buried return. The inner corner follows
    # the cross-seat curvature, with a different pull on each cover.
    for i, course in enumerate(courses[1:]):
        inner = course[1:-1]
        u = p[inner, 0]
        bend = (u/145)**2
        tension = np.sin(.044*u+rear*2.1)+.44*np.cos(.079*u-1.6*rear)
        p[inner, 1] = [-26.8, -29.4, -36.7][i]+[7.3, 7.1, 6.9][i]*bend+.88*tension
        p[inner, 2] = [-732.4, -747.4, -757.7][i]+[-1.8, 1.25, 2.8][i]*bend+.84*tension
        t[inner, 0] = 256+512*rear+[1.188, 1.211, 1.251][i]*u
        t[inner, 1] = [436., 455., 471.5][i]-.65*tension
        edge = course[[0, -1]]
        p[edge, 1] -= [1.25, 2.35, 1.85][i]
        p[edge, 2] += [9.8, 7.75, 4.35][i]
        t[edge, 1] = [441.5, 455.8, 468.2][i]
    tri = np.array([face for a, b in zip(courses, courses[1:]) for face in bridge(a, b, p[:, 0])])
    cloth = np.vstack([f[pad[f].all(1) & ~cut], tri])
    update = np.concatenate(courses[1:])
    m[update] = normals(p, cloth)[update]
    return p, m, t, cut, tri, cloth, crown


def footprint(p, t, cloth, crown):
    """Project both sets of intersections into their own chart in texels."""
    def hits(a, b):
        edges = np.stack([a, np.roll(a, -1, axis=1)], axis=2).reshape(-1, 2)
        edges = np.unique(np.sort(edges, axis=1), axis=0)
        seg = p[edges]
        tri = p[b]
        i, j = np.where(((seg.min(1)[:, None] < tri.max(1)) &
                         (seg.max(1)[:, None] > tri.min(1))).all(2))
        start, end = seg[i].transpose(1, 0, 2)
        base, s, r = tri[j].transpose(1, 0, 2)
        basis = np.stack([end-start, base-s, base-r], axis=2)
        good = abs(np.linalg.det(basis)) > 1.e-8
        l, u, v = np.linalg.solve(basis[good], (base-start)[good, :, None])[:, :, 0].T
        ok = (l >= 0) & (l <= 1) & (u >= 0) & (v >= 0) & (u+v <= 1)
        first = t[edges[i[good][ok]]]
        second = t[b[j[good][ok]]]
        position = start[good][ok]+l[ok, None]*(end-start)[good][ok]
        uv = first[:, 0]+l[ok, None]*(first[:, 1]-first[:, 0])
        st = second[:, 0]+u[ok, None]*(second[:, 1]-second[:, 0])+v[ok, None]*(second[:, 2]-second[:, 0])
        return position, uv, st

    a, u, v = hits(cloth, crown)
    b, y, x = hits(crown, cloth)
    contour = np.vstack([np.c_[a, u, v], np.c_[b, x, y]])
    # Ignore the buried return behind the pan. It can survive intact
    # before culling while the installed export retains only its flanks.
    contour = contour[(contour[:, 1] > -37.) & (contour[:, 2] > -758.)]
    return contour[contour[:, 0].argsort()]


def gathers(x, y, paths):
    # Short pulls from an edge, shoulder tape or pressure point. The
    # crest spreads and dies out before it reaches the opposite edge.
    result = 0.
    for a, b, c, d, bow, width, load in paths:
        dx, dy = c-a, d-b
        length = np.hypot(dx, dy)
        s = ((x-a)*dx+(y-b)*dy)/length**2
        w = ((y-b)*dx-(x-a)*dy)/length
        w -= 4*bow*s*(1-s)+.39*np.sin((x+y)*.17)
        tension = smooth((s+.14)/.38)*smooth((1-s)/.61)
        result += load*tension*(.46*bell((w-1.55*width)/(1.67*width))-bell(w/width))
    return result


def tan_ramp(pic):
    # Reserve darker yarn only where the bolsters touch. No pixel of
    # the hardware or webbing can refer to a previously unused index.
    pal = np.array(pic.getpalette()).reshape(-1, 3)
    free = list(np.setdiff1d(np.arange(len(pal)), np.unique(np.asarray(pic))))
    for r in (105, 113, 121):
        value = [r, r-7, r-30]
        if not np.any((pal == value).all(1)):
            assert free, 'No spare colour in the seat atlas'
            pal[free.pop()] = value
    pic.putpalette(pal.ravel().tolist())


def weave(a, sheet, left, top, shade, height, occ, rough, hues):
    dv, du = np.gradient(height)
    n = unit(np.stack([-du, dv, np.ones_like(du)], axis=2))
    stamp(sheet(a, 9), left, top, 128+127*n)
    stamp(sheet(a, 10), left, top, np.stack([occ, rough, rough*0], axis=2))
    cloth_color(sheet(a, 11), left, top, shade, hues)


def distance(xs, ys, uv):
    # Inward distance in the developed map, fading around the two
    # rounded ends. Split vertices in the pan can differ by one texel.
    q, r = uv[uv[:, 0].argsort()].T
    edge = np.interp(xs, q, r)
    reach = np.maximum(0., np.maximum(q[0]-xs, xs-q[-1]))
    return np.hypot(np.maximum(0., edge-ys), reach)


def back_cover(a, sheet, rear, pad, tape, contour):
    close, crushed = imprint(pad, tape, True)
    iy, ix = np.indices(close.shape)
    x, h = (ix-255.5)/1.18, (115.5-iy)/1.08
    d = distance(512*rear+ix+.5, 276+iy+.5, contour[:, 3:5])
    # The lower hem turns just above the compressed edge. Soft thread
    # and a narrow return take up the tension at either stitched end.
    lay = field(x, h, 27, 411+rear)+.42*field(x, h, 7, 840+rear)
    pinch = bell(d/4.3)
    tuck = bell(d/14.)
    b = d-9.2-.53*np.sin(.060*x+rear)-.31*lay
    seam = bell(b/1.24)*smooth((194-abs(x))/26)
    thread = bell((b-.45)/.76)*smooth(.63+np.sin(1.51*x+rear))*smooth((194-abs(x))/26)
    paths = ([
        (-189, 23, -108, 5, -3, 3.2, .77), (-185, -30, -127, -35, 4, 2.3, .62),
        (-74, 35, -108, -5, -3, 2.6, .58), (-69, -5, -15, 15, 3, 2.8, .68),
        (53, 17, 4, -6, 3, 2.6, .79), (70, 8, 115, -26, -3, 3.1, .74),
        (185, 36, 110, 23, 6, 2.8, .64), (186, 24, 151, 14, 1, 2.2, .45),
        (126, -61, 107, -29, 3, 2.4, .58), (-112, -62, -87, -38, -2, 2.2, .51)],
        [(-188, -17, -97, -1, 6, 2.7, .90), (-179, -27, -131, -17, 1, 2.4, .48),
         (-67, 31, -145, 37, -6, 2.8, .72), (-75, 6, -116, 20, 3, 2.4, .55),
         (-50, 23, 17, -9, -4, 3.1, .71), (64, -8, -1, -22, 3.9, 2.6, .76),
         (86, 32, 127, 4, 1, 2.7, .68), (188, 4, 123, -22, -5, 3.2, .87),
         (87, -65, 132, -34, 5, 2.6, .66), (-145, -50, -114, -40, -2, 2.5, .58)])
    fold = gathers(x, h, paths[rear])*smooth((195-abs(x))/21)*smooth((d-5)/14)*(1-.55*close)
    nap = np.cos(.5*np.pi*(ix+.5*iy))
    shade = 130+1.84*lay+8.1*fold-6*crushed-6*close-23*pinch-11*tuck-13*seam+16*thread+.78*nap
    height = .84*fold-1.2*close-.59*crushed+.03*nap-.44*seam+.29*thread-.54*pinch
    rough = 183+3.2*lay-15*crushed-7*close-4*fold+9*tuck
    occ = 255-42*close-12*crushed-44*pinch-22*tuck-15*seam
    weave(a, sheet, 512*rear, 276, shade, height, occ, rough,
          [[0, 0, -3], [0, 0, -4], [0, 0, -5], [0, -1, -8], [0, 0, -8]])


def pan_cover(a, sheet, rear, crown, rig, contour):
    # Keep five rows of padding above the separate pressing at y=931.
    close, crushed = (q[:418] for q in imprint(crown, rig, False))
    iy, ix = np.indices(close.shape)
    x, y = (ix-255.5)*820/991, 110+(221.5-iy)*410*1024/(991*748*.645)
    d = distance(512*rear+ix+.5, 508+iy+.5, contour[:, 5:7])
    pinch = bell(d/4.6)
    tuck = bell(d/14.2)

    def corner(a, b, r):
        return np.hypot(np.maximum(0, a), np.maximum(0, b))+np.minimum(0, np.maximum(a, b))-r

    # Follow the existing U-shaped seam and notch. Keep the fabric
    # quiet between the hip rollers and the two loose shoulder loops.
    edge = np.maximum(corner(abs(x)-160, abs(y-110)-135, 21), -corner(abs(x)-70, 198-y, 24))
    seam = bell((edge+3.8)/1.01)
    paths = ([
        (-169, -17, -93, 6, 4, 3.4, .85), (-178, 75, -115, 39, -4, 2.9, .69),
        (-52, 73, -85, 44, -1, 2.6, .63), (-30, 128, -60, 161, 1, 2.9, .65),
        (54, 76, 85, 58, 3, 2.8, .78), (91, 126, 121, 153, -3, 3.1, .73),
        (181, 29, 114, 22, -6, 3.4, .71), (177, 64, 141, 45, 1, 2.6, .45),
        (-174, 194, -124, 151, 3, 3.4, .68), (183, 185, 141, 198, 2, 2.7, .57)],
        [(-165, 25, -94, -11, 4, 3.7, .78), (-186, 51, -111, 68, 4, 2.9, .65),
         (-48, 70, -82, 27, -3, 3.1, .78), (-87, 119, -132, 144, -1, 3.1, .86),
         (31, 126, 53, 155, -3, 2.6, .62), (48, 66, 94, 36, -4, 3.1, .76),
         (170, -18, 115, 12, 4, 2.9, .64), (181, 91, 119, 54, -3, 3.1, .70),
         (-182, 178, -123, 207, -8, 3.5, .73), (177, 168, 126, 145, 4, 3.3, .66)])
    fold = gathers(x, y, paths[rear])*smooth(-edge/10)*smooth(d/16)
    nap = field(x, y, 44, 623+rear)+.43*field(x, y, 8, 731+rear)
    # Reduce the coarse rib contrast. The warp wanders with the turn
    # of a fold and with the nap flattened under the fastened links.
    bend = .61*fold+.55*crushed*np.sin(.079*x+.031*y)+.32*tuck
    rib = np.cos((ix+bend)*np.pi/2)*(1-.63*close-.37*tuck)
    base = 3.05*nap+8.7*fold-11*crushed-14*close-17*seam
    shade = 148+3*np.rint(base/3)+3.7*rib-30*pinch-12*tuck
    height = .057*rib+.87*fold-1.15*close-.69*crushed-.7*seam-.39*pinch-.62*tuck
    occ = 255-47*close-14*crushed-55*pinch-18*tuck
    rough = 211+3*rib-12*crushed-6*close-4*fold+6*tuck
    weave(a, sheet, 512*rear, 508, shade, height, occ, rough, [0, -7, -30])


def apply(a, sheet, repack):
    tan_ramp(sheet(a, 11))
    for rear, station in enumerate(('Front', 'Rear')):
        key = 'EjectionSeat_'+station, 'Northrop_Albedo_PBR'
        v, n, t, f = a.unpack(key)
        p = v[:, [0, 2, 1]]*[1, -1, 1]+[0, -40, -760]
        m = n[:, [0, 2, 1]]*[1, -1, 1]
        x, y, z = p.T
        u, w = t.T
        pad = (u < 1024) & (w > 276) & (w < 508)
        pan = (u < 1024) & (w > 508) & (w < 926)
        tape = (u > 640) & (u < 1024) & (w > 1024) & (z < -535)
        hardware = ~pad & ~pan & (abs(x) < 181) & (y > -20) & (y < 145)
        hardware &= (z > -768) & (z < -686)
        plate, metal, links_tri = links(p, f)
        p, m, t, cut, tri, cloth, crown = fold(p, m, t, f, rear, pan, pad)
        web = p[f[tape[f].all(1)]]
        rig = np.vstack([web, p[f[hardware[f].all(1) & ~plate]], metal[links_tri, :3]])
        contour = footprint(p, t, cloth, crown)
        assert contour[0, 0] < -176 and contour[-1, 0] > 176
        back_cover(a, sheet, rear, p[cloth], web, contour)
        pan_cover(a, sheet, rear, p[crown], rig, contour)

        extra = np.vstack([tri, len(p)+links_tri])
        p = np.vstack([p, metal[:, :3]])
        m = np.vstack([m, metal[:, 3:6]])
        t = np.vstack([t, metal[:, 6:]])
        q = p[extra]
        face = unit(np.cross(q[:, 1]-q[:, 0], q[:, 2]-q[:, 0]))
        assert (face[:, None]*m[extra]).sum(2).min() > .60
        uv = t[extra]
        det = np.linalg.det(np.diff(uv, axis=1))
        half = np.linalg.det(np.diff(uv.astype('f2').astype(float), axis=1))
        assert (det*half > 0).all()
        run, = a.parts[key]['extras']['source_runs']
        repack(a, key, (p-[0, -40, -760])[:, [0, 2, 1]]*[1, 1, -1],
               m[:, [0, 2, 1]]*[1, 1, -1], t, f, ~(cut | plate), (run[0], extra))
