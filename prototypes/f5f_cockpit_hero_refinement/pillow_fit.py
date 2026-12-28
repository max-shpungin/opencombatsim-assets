# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Loaded F-2 seat covers and harness, eye-relative millimetres.

Fig 1-70 supplies the fastened arrangement. Studies 26, 32 and 35 show
the wrapped corners, cloth grain and light tape over the lumbar cushion.
Slack and the depth of the gathers are estimates. Preserve the installed
Koch fittings, metal tongues, rollers and both working HBU releases.
"""
import numpy as np

from generate import unit
from seat_relief import bridge
from seatwork import Tools
from tread import bell, field, smooth
from webbing_fit import normals, cloth_color, stamp, envelope


def cubic(a, b, u, v, steps):
    """One Hermite span including the exit, with point and slope in mm."""
    t = np.arange(1, steps+1)[:, None]/steps
    return a+(b-a)*smooth(t)+t*(1-t)*((1-t)*u-t*v)


def shoulder(job, p, f, mask, side, rear):
    # The first section is a cut at the end of the original doubled
    # stitching. Reuse its four corners exactly, including the edge split.
    x, y, z = p.T
    span = mask & (side*x > 0) & (side*x < 141) & (y < 62)
    span &= -z > (536 if side < 0 else 511)
    cut = span[f].any(1)
    joint = np.unique(p[f[cut]][~span[f[cut]]], axis=0)
    assert joint.shape == (4, 3) and np.ptp(joint[:, 2]) < 1
    start = joint.mean(0)
    axis = unit(np.mean(joint[1::2]-joint[::2], axis=0))
    pitch = np.array([0., axis[2], -axis[1]])
    # The free run changes bias above the pad. A much smaller twist
    # follows the depressed cloth. Relax it before feeding the tang.
    hand = 2*rear-1
    bar = np.array([side*24-3.11, 48., -745.83])
    end = bar+[side*9, -28, -4.93]
    top = np.array([side*73+5.6*hand-2, -50.4+side*hand*.81, -611.])
    rest = np.array([side*65+4.5*hand-1, -33.1+hand*.48, -676.])
    heel = np.array([side*45-3.11, 1., -738.])
    a0 = (side*(1.3-4*rear)+1.5*hand)*.045
    a1 = side*.079+.022*hand
    a2 = side*.078-.014*hand
    across = [0.]
    route = [start]
    for a, b, d, e, count, tilt in (
            (start, top, pitch, [-side*.19, .72, -1.], 5, a1),
            (top, rest, [-side*.19, .72, -1.], [-side*.17, .22, -1.], 4, a2),
            (rest, heel, [-side*.17, .22, -1.], [-side*.39, .64, -.84], 4, -.045*side),
            (heel, end, [-side*.39, .64, -.84], [-side*.62, 1., 0.], 4, 0.)):
        length = np.linalg.norm(b-a)
        route.extend(cubic(a, b, unit(d)*length, unit(e)*length, count))
        s = np.arange(1, count+1)/count
        twist = across[-1]+(tilt-across[-1])*smooth(s)
        if a is start:
            twist += a0*np.sin(np.pi*s)**2
        across.extend(twist)
    pts = np.asarray(route)
    along = unit(np.gradient(pts, axis=0))
    along[0], along[-1] = pitch, [0, 1, 0]
    w = np.c_[np.cos(across), np.sin(across), np.zeros(len(pts))]
    h = unit(np.cross(w, along))
    # Inner and outer radii are concentric with the actual 7.04 mm bar.
    # The tail meets the standing part at the common stitched interface.
    first = len(pts)-1
    fold = [end, bar+[1.52*side, -15, -4.93], bar+[0., -7, -4.93]]
    theta = np.linspace(0, np.pi, 8)
    radial = np.c_[0*theta, np.sin(theta), -np.cos(theta)]
    fold.extend(bar+4.93*radial)
    fold.extend([bar+[0, -3.3, 4.57], bar+[0, -7, 1.65],
                 bar+[side*.48, -11, -1.38], fold[1]+[0, 0, 2.4],
                 end+[0, 0, 2.4]])
    fold = np.asarray(fold)
    up = unit(np.cross([1., 0., 0.], np.gradient(fold, axis=0)))
    up[:3], up[3:11], up[-2:] = [0, 0, 1], -radial, [0, 0, -1]
    w = np.vstack([w, np.tile([1., 0., 0.], (len(fold)-1, 1))])
    h = np.vstack([h, up[1:]])
    pts = np.vstack([pts, fold[1:]])
    profile = np.array([[-17, -1.2], [17, -1.2], [17, 1.2], [-17, 1.2]])
    ring = pts[:, None]+profile[:, 0:1]*w[:, None]+profile[:, 1:]*h[:, None]
    ring[0] = joint[[0, 2, 3, 1]]
    ring[-2:, 2:] = ring[first:first+2, 2:][::-1]
    # Both skins must choose the same diagonal on each twisted span.
    # Hand the longitudinal UV reset to the straight run above the lap.
    arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    for k, (left, right) in enumerate(((840.25, 1015.75), (1015.75, 1005.22),
                                       (1015.75, 840.25), (840.25, 850.78))):
        q = ring[:, [k, (k+1) % 4]].reshape(-1, 3)
        i = np.arange(len(pts)-1)*2
        if k == 2:
            i = np.delete(i, [first, -1])
        diag = ([[0, 1, 2], [1, 3, 2]] if k == 2 else [[0, 1, 3], [0, 3, 2]])
        tri = (i[:, None, None]+diag).reshape(-1, 3)[:, ::-1]
        m = normals(q, tri)
        for j in (0, 1):
            sign = np.sign(profile[(j+k) % 4])
            roll = sign[0]*w if k % 2 == 0 else sign[1]*h
            m[j::2] = unit(m[j::2]+(.105 if k % 2 == 0 else .24)*roll)
        for lo, hi in ((0, 7), (7, first), (first, len(pts)-2), (len(pts)-2, len(pts)-1)):
            use = tri[(tri.min(1) >= 2*lo) & (tri.max(1) < 2*hi+2)]
            if not len(use):
                continue
            seq = arc[lo:hi+1]-arc[lo]
            v = 1830-4.82*seq
            if k == 0 and lo == len(pts)-2:
                v = np.array([2025.55, 1890.78])
            assert v.min() > 1040
            ids = slice(lo*2, hi*2+2)
            uv = np.c_[np.tile([left, right], len(v)), np.repeat(v, 2)]
            job.patch(q[ids], m[ids], uv, use-2*lo)
    job.patch(ring[-1], np.tile([0., -1., 0.], (4, 1)),
              [[845, 1734], [1010, 1734], [1010, 1720], [845, 1720]],
              [[0, 2, 1], [0, 3, 2]])
    return cut


def pillow(rear):
    # A section is the seam allowance, depth, then the number of spans
    # on the top, shoulder, flank, tucked corner and bottom respectively.
    # Spend the dense samples on the silhouette and the two piping lips.
    sections = (
        (26, -112, 2, 1, 1, 1, 2), (11, -96, 2, 2, 1, 1, 2),
        (2.5, -78, 6, 3, 1, 1, 2), (0, -62, 14, 8, 2, 2, 2),
        (0, -59, 14, 8, 2, 2, 2), (3, -48, 10, 6, 2, 2, 2),
        (10, -40, 10, 4, 2, 2, 2), (22, -35, 10, 3, 3, 2, 3))
    blocks, rings, faces, binding = [], [], [], []
    def add(u, h, depth, extra):
        # Develop the face beyond its projected width as the foam rolls
        # back toward the stitching. Weld in position before separating UVs.
        k = sum(map(len, blocks))
        u, h, depth = np.broadcast_arrays(u, h, depth)
        blocks.append(np.c_[u, h, depth, u*(1+extra/185), h*(1+extra/83)])
        return np.arange(k, k+u.size)
    for j, (d, depth, width, arc, side, foot, bottom) in enumerate(sections):
        r = 43-.77*d
        x, z = 187-d-r, 80.5-d-r
        parts = [np.c_[np.linspace(-x, x, width+1), np.full(width+1, z+r)]]
        def quarter(k, count, a, b):
            t = np.linspace(k, k+1, count+1)*np.pi/2
            return np.c_[a+r*np.sin(t), b+r*np.cos(t)]
        parts.extend([quarter(0, arc, x, z),
                      np.c_[np.full(side+1, x+r), np.linspace(z, -z, side+1)],
                      quarter(1, foot, x, -z),
                      np.c_[np.linspace(x, -x, bottom+1), np.full(bottom+1, -z-r)],
                      quarter(2, foot, -x, -z),
                      np.c_[np.full(side+1, -x-r), np.linspace(-z, z, side+1)],
                      quarter(3, arc, -x, z)])
        u, h = np.vstack([s[:-1] for s in parts]).T
        row = add(u, h, depth, [0., 3., 9., 16., 16., 9., 3., 0.][j])
        starts = np.cumsum([0]+[len(s)-1 for s in parts])
        loop = np.r_[row, row[0]]
        ring = [loop[a:b+1] for a, b in zip(starts, starts[1:])]
        if j:
            for a, b in zip(rings[-1], ring):
                along = np.empty(loop.max()+1)
                along[a], along[b] = np.linspace(0, 1, len(a)), np.linspace(0, 1, len(b))
                tri = list(bridge(a, b, along))
                if j == 4:
                    binding.append((a, b, np.array(tri)))
                else:
                    faces.extend(tri)
        rings.append(ring)
    ring = np.concatenate([s[:-1] for s in rings[0]])
    center = add([0.], [0.], -115, 0.)[0]
    faces.extend((b, a, center) for a, b in zip(ring, np.roll(ring, -1)))
    # The rows follow the actual shoulder tracks as they turn in.
    # Each outside shoulder extends past the loaded width of the tape.
    a, b, right, c, d, e, left, g = rings[-1]
    rows = [np.r_[g[:-1], a[:-1], b]]
    for i, (h, y) in enumerate(((31, -31.8), (4, -28.7)), start=1):
        offset = (2*rear-1)*(5.15-.4*i)-1.35
        center = 73-4.6*i
        track = np.array([-39., -18.7, 0., 18.7, 39.])
        u = np.r_[track+offset-center, 0., track+offset+center]
        row = add(u, h, y, 0.)
        rows.append(np.r_[left[-1-i], row, right[i]])
    rows.append(np.r_[c[:-1], d[:-1], e][::-1])
    data = np.vstack(blocks)
    for a, b in zip(rows, rows[1:]):
        faces.extend(bridge(a, b, data[:, 0]))
    x, h, depth, u, w = data.T
    bias = 2*rear-1
    k = (x/180)**2
    track = (x-5*bias+1.65)
    cell = np.where(track < 0, -1., 1.)
    dist = np.abs(track)-65-.16*h
    load = bell(dist/22)*bell((h-53)/58)
    # Even the sewn top rolls through the two shallow depressions. Vary
    # seam tension continuously, including the ends behind the shoulder.
    lay = .84*np.sin(.029*x+rear)+.47*np.cos(.051*x+.032*h+1.3*bias)
    z = -687+h-15*k+lay
    z -= (3.6+.48*cell*bias)*bell(dist/34)*smooth((h-36)/46)*bell((depth+53)/32)
    y = depth-.12*h+17.2*k-.92*lay
    y -= smooth((depth+64)/22)*(6.6*load-1.15*bell((abs(dist)-32)/16)*bell((h-25)/45))
    y -= 2.3*smooth((-h-12)/49)*bell((depth+35)/13)
    x = x*(1-.012*(h/81)**2)-.29*bell(h/40)*np.sign(x)*k
    p = np.c_[x, y, z]
    tex = np.c_[256+512*rear+1.18*u, 392-1.08*w]
    back = depth <= -62
    tex[back] = np.c_[512+.64*u[back], 225-.38*w[back]]
    return p, tex, np.array(faces), binding


def support(p, tri, movable, flex):
    # Resist curvature across adjacent triangles. A longitudinal rib
    # must keep its tangent in oblique views of the latch on both sides.
    q = p[tri]
    dif = q[:, 1:, :2]-q[:, :1, :2]
    g = np.linalg.solve(dif, np.broadcast_to([[-1., 1., 0.], [-1., 0., 1.]], dif.shape[:1]+(2, 3)))
    edges = np.stack([tri, np.roll(tri, 1, axis=1)], axis=2).reshape(-1, 2)
    _, idx, count = np.unique(np.sort(edges, axis=1), axis=0, return_inverse=True, return_counts=True)
    adj = np.flatnonzero(count[idx.ravel()] == 2)
    a, b = adj[idx.ravel()[adj].argsort()].reshape(-1, 2).T//3
    bends = np.zeros((len(a), 2, len(p)))
    i, j = np.ogrid[:len(a), :2]
    for k, sign in ((a, 1), (b, -1)):
        bends[i[:, :, None], j[:, :, None], tri[k, None]] += g[k]*sign
    bends[:, 0] *= .47
    d = bends.reshape(-1, len(p))*flex
    free = np.flatnonzero(movable)
    term = d[:, free]
    stiff = np.eye(len(free))+term.T@term
    response = np.zeros((len(p), len(p)))
    response[np.ix_(free, free)] = np.linalg.inv(stiff)
    p[free, 2] -= response[np.ix_(free, free)]@(term.T@(d@p[:, 2]))
    return response


def cross(a, b):
    return a[..., 0]*b[..., 1]-a[..., 1]*b[..., 0]


def contact(p, tri, rig):
    """All extrema of the separation over each common projected triangle.

    Use the corners of either triangle inside the other AND the edge
    crossings. A raster sample alone can miss a roller or thin selvedge.
    The last coordinate is height above the seat or forward of its back.
    """
    a, b = p[tri], rig
    low, high = a.min(1), a.max(1)
    i, j = np.where(((low[:, None] <= b.max(1))[:, :, :2].all(2)) &
                    ((high[:, None] >= b.min(1))[:, :, :2].all(2)) &
                    (high[:, None, 2]+5 > b.min(1)[:, 2]))
    a, b = a[i], b[j]
    x, y = a[:, :, None, :2], b[:, None, :, :2]
    dx, dy = np.roll(x, -1, axis=1)-x, np.roll(y, -1, axis=2)-y
    den = cross(dx, dy)
    t = np.divide(cross(y-x, dy), den, out=np.full_like(den, -1.), where=abs(den)>1.e-8)
    z = x+np.clip(t, 0, 1)[:, :, :, None]*dx
    xy = np.concatenate([a[:, :, :2], b[:, :, :2], z.reshape(-1, 9, 2)], axis=1)

    def bary(q):
        r, s, t = q[:, :, None, :2].transpose(1, 0, 2, 3)
        area = cross(s-r, t-r)
        det = np.where(abs(area) < 1.e-9, np.nan, area)
        u, v = cross(xy-r, t-r)/det, cross(s-r, xy-r)/det
        return np.stack([1-u-v, u, v], axis=2)
    wa, wb = bary(a), bary(b)
    k, l = np.where(np.minimum(wa, wb).min(2) >= -1.e-7)
    return tri[i[k]], wa[k, l], (wb[k, l]*b[k, :, 2]).sum(1)


def bed(p, tri, rig, pad=False):
    # Press only where the actual hardware bears. Spread each load
    # across the underlying foam instead of cutting a hard-edged recess.
    active = np.zeros(len(p), bool)
    active[tri.ravel()] = True
    if pad:
        delta = p[:, None, :2]-p[None, :, :2]
        kernel = np.exp(-np.sum(delta**2, axis=2)/16**2)
        kernel[~active] = 0
    else:
        x, y, z = p.T
        free = active & (abs(x) < 132) & (y > -32) & (y < 139)
        kernel = support(p, tri, free, 32.)
    ids, w, limit = contact(p, tri, rig)
    for _ in range(64):
        gap = limit-(p[ids, 2]*w).sum(1)
        j = gap.argmin()
        if gap[j] > .065:
            break
        response = kernel[:, ids[j]]@w[j]
        delta = response[ids[j]]@w[j]
        assert delta > 1.e-7
        p[:, 2] -= response*((.095-gap[j])/delta)
    assert .06 < gap.min() < .22, gap.min()


def stuffed(job, rear, cloth):
    p, uv, tri, bands = pillow(rear)
    surface = p[:, [0, 2, 1]]
    front = tri[(uv[tri, 1] > 276).all(1)]
    bed(surface, front, cloth[:, :, [0, 2, 1]], pad=True)
    p[:, 1] = surface[:, 2]
    normal = normals(p, np.vstack([tri]+[s[2] for s in bands]))
    job.patch(p, normal, uv, tri)
    for a, b, faces in bands:
        # Keep the stitch period intact across the split charts.
        stride = np.r_[0., np.cumsum(np.linalg.norm(np.diff(p[a], axis=0), axis=1))]
        for start in range(0, len(a)-1, 3):
            end = min(start+3, len(a)-1)
            ids = np.r_[a[start:end+1], b[start:end+1]]
            s = stride[start:end+1]-stride[start]
            count = np.clip(round(s[-1]/4), 1, 19)
            t = 1424.5+s*count*11.96/s[-1]
            tex = np.c_[np.tile(t, 2), np.repeat([2004.71, 1987.79], len(t))]
            local = np.empty(len(p), int)
            local[ids] = np.arange(len(ids))
            job.patch(p[ids], normal[ids], tex, local[faces[2*start:2*end]])

    return p[front]


def pan_fit(p, n, t, f, top, rig):
    # Preserve the stick notch, gusset, side welt and compressed hems.
    # Remove the tall diagonal ridge between the tangs and hip rollers.
    # Fit a shallow, continuous rise from the rear to the two thigh pads.
    ids = np.flatnonzero(top)
    unique, remap = np.unique(p[ids], axis=0, return_inverse=True)
    lookup = np.full(len(p), -1)
    lookup[ids] = remap.ravel()
    tri = lookup[f[top[f].all(1)]]
    x, y, z = unique.T
    fade = smooth((147-abs(x))/37)*smooth((y+20)/34)*smooth((155-y)/23)
    fade *= smooth((z+764)/6)
    belt = bell((x/88)**2)*bell((y-32)/47)
    rise = bell((x/109)**2)*bell((y-109)/43)
    level = -746.9+.033*y-4.9*belt+.87*rise
    z += fade*(level-z)
    active = (abs(x) < 154) & (y > -36) & (y < 170) & (z > -763)
    bed(unique, tri[active[tri].all(1)], rig)
    m = normals(unique, tri)
    changed = (abs(x) < 152) & (y > -35) & (y < 166) & (z > -760)
    p[ids] = unique[lookup[ids]]
    update = ids[changed[lookup[ids]]]
    n[update] = m[lookup[update]]
    # The two 512-wide islands have ample fore-aft resolution. Recut the
    # crown at near-square pitch to give each lumbar cover its own chart.
    t[ids, 1] = 730+.645*(t[ids, 1]-650)
    return p[f[top[f].all(1)]]


def rear_enamel(p, t, f, rear):
    # The rear pressing and hundreds of small parts use the same grey.
    # One brighter island read as a matching paint loss above both serial
    # plates. Use two uninterrupted areas of the same enamel with distinct
    # roughness fields. Keep all fasteners, plates and other castings on
    # the original coordinates. No edits to the common paint swatch.
    x, y, z = p.T
    uv = t-[1792, 512]
    face = (y < -225) & (abs(uv[:, 0]-x*(238/146)) < .002)
    face &= abs(uv[:, 1]+(z+30.5)*(238/146)) < .002
    assert face[f].all(1).sum() >= 80
    assert not (face[f].any(1) ^ face[f].all(1)).any()
    t[face] = ([1824, 181] if rear else [1699, 565])+uv[face]/3


def seats(a, repack, rear):
    key = 'EjectionSeat_'+('Rear' if rear else 'Front'), 'Northrop_Albedo_PBR'
    v, n, t, f = a.unpack(key)
    p = v[:, [0, 2, 1]]*[1, -1, 1]+[0, -40, -760]
    m = n[:, [0, 2, 1]]*[1, -1, 1]
    u, w = t.T
    x, y, z = p.T
    web = (u > 640) & (u < 1024) & (w > 1024)
    cover = (u < 1024) & (w > 276) & (w < 1024)
    back = (u > 365) & (u < 661) & (w > 176) & (w < 273)
    seam = (u > 1424) & (u < 1653) & (w > 1984) & (w < 2006) & (z < -580)
    remove = (back | seam)[f].all(1)
    assert remove.sum() > 380 and not np.isin(f[remove], f[~remove]).any()
    job = Tools()
    for side in (-1, 1):
        remove |= shoulder(job, p, f, web, side, rear)
    straps = np.vstack(job.blocks)[:, :3][np.asarray(job.faces)]
    bolster = stuffed(job, rear, straps)
    # All four tongues and free spans are compared to the same padded
    # surface. The unmoved latch, hinge and central anchor stay in place.
    metal = ~cover & ~back & ~seam & (abs(x) < 181) & (y > -20) & (y < 145)
    metal &= (z > -768) & (z < -686)
    rig = np.vstack([p[f[metal[f].all(1) & ~remove]], straps])
    top = cover & (w < 950)
    crown = pan_fit(p, m, t, f, top, rig)
    rear_enamel(p, t, f, rear)
    extra = np.array(job.faces)+len(p)
    h = np.vstack(job.blocks)
    q = np.vstack([p, h[:, :3]])
    axes = np.vstack([m, h[:, 3:6]])
    tex = np.vstack([t, h[:, 6:]])
    run, = a.parts[key]['extras']['source_runs']
    repack(a, key, (q-[0, -40, -760])[:, [0, 2, 1]]*[1, 1, -1],
           axes[:, [0, 2, 1]]*[1, 1, -1], tex, f, ~remove, (run[0], extra))
    return crown, rig, bolster, straps


def imprint(surface, rig, pad):
    # Rasterize the fitted face and tape underside in the same chart.
    # Widths in texels include the softer depression surrounding the
    # crushed nap. Only procedural geometry contributes to the imprint.
    from PIL import Image, ImageFilter
    def project(tri):
        if pad:
            x, h, d = tri[:, :, [0, 2, 1]].transpose(2, 0, 1)
            u = 256+1.18*x
            v = 392-1.08*(h+687+15*(x/180)**2)
        else:
            x, y, d = tri.transpose(2, 0, 1)
            u = 256+991/820*x
            v = 730-.645*(991*748/(410*1024))*(y-110)
        return np.stack([(u-256)*820/991, 110+(650-v)*410*1024/(991*748), d], axis=2)
    gap = envelope(project(surface), False)+envelope(project(rig), True)
    gap = gap[:232] if pad else gap[232:672]
    def diffuse(width, radius):
        pic = Image.fromarray(np.rint(255*bell(gap/width)).astype('uint8'))
        return np.asarray(pic.filter(ImageFilter.GaussianBlur(radius)))/255.
    return diffuse(1.35, 2.9), diffuse(4.2, 7.7)


def dress(a, sheet, left, top, shade, rough, height, occ, hue):
    dv, du = np.gradient(height)
    xyz = unit(np.stack([-du, dv, np.ones_like(dv)], axis=2))
    stamp(sheet(a, 9), left, top, 128+127*xyz)
    stamp(sheet(a, 10), left, top, np.stack([occ, rough, rough*0], axis=2))
    cloth_color(sheet(a, 11), left, top, shade, hue)


def lumbar_cloth(a, sheet, rear, pillow, straps):
    close, crush = imprint(pillow, straps, True)
    row, col = np.indices(close.shape)
    x, h = (col-255.5)/1.18, (115.5-row)/1.08
    side = 2*rear-1
    # Different pull angles at each selvage, short fans toward the two
    # depressions, and restrained gathers where the cover is tucked.
    pulls = ([
        (-1, 46, -.66, 41), (-1, 32, -.32, 29), (-1, -24, .41, 28),
        (1, 23, -.40, 37), (1, -24, .35, 46), (1, -37, .14, 30)],
        [(-1, 26, -.46, 34), (-1, 13, -.17, 25), (-1, -26, .61, 44),
         (-1, -36, .11, 23), (1, 39, -.57, 48), (1, 26, -.37, 29),
         (1, -23, .24, 31)])[rear]
    folds = 0.
    for sign, level, slope, length in pulls:
        d = 175-sign*x
        w = h-level-d*slope-.0023*d*d+.81*np.sin(.154*d+level)
        folds += bell((d-11)/length)*(.65*bell((w+4)/4.2)-bell(w/2.37))
    for sign in (-1, 1):
        track = 65+.16*h+sign*(5*side-1.65)
        for j, (sense, level, length) in enumerate(((-1, 33, 28), (1, 21, 32), (-1, 12, 22))):
            angle = np.sin(2.3*j+.91*sign+1.4*rear)
            d = sense*(sign*x-track)-16
            w = h-level-8*angle+(.57+.44*angle)*d-.006*d*d+.46*np.sin(.39*d)
            folds += bell((d-9)/(length+6*angle))*(.49*bell((w-4)/3.6)-bell(w/2.22))
    lay = field(x, h, 29, 859+rear)+.42*field(x, h, 9, 412+rear)
    weight = smooth((94-abs(h))/21)*smooth((192-abs(x))/19)
    folds *= weight*(1-.59*close)
    nap = np.cos(.5*np.pi*(col+.5*row))
    shade = 130+1.87*lay+7.1*folds-7.6*crush-4.9*close
    height = .69*folds-1.23*close-.55*crush+.031*nap+.033*lay
    rough = 185+3.1*lay-18*crush-6*close-4.9*folds
    dress(a, sheet, rear*512, 276, shade, rough, height, 255-42*close-12*crush, [0, 0, -3])


def pan_cloth(a, sheet, rear, crown, rig):
    close, crush = imprint(crown, rig, False)
    row, col = np.indices(close.shape)
    u = (col-255.5)*820/991
    v = 110+(221.5-row)*410*1024/(991*748*.645)
    # Continuous longitudinal ribs. Bend them gently *with* the pressure
    # around the buckle. Keep the darker piping inside the folded U.
    side = abs(u)
    def corner(x, y, r):
        return np.hypot(np.maximum(0, x), np.maximum(0, y))+np.minimum(0, np.maximum(x, y))-r
    edge = np.maximum(corner(side-160, abs(v-110)-135, 21), -corner(side-70, 198-v, 24))
    seam = bell((edge+3.8)/1.01)
    folds = 0.
    for sign in (-1, 1):
        for j in range(6):
            d = 158-u*sign
            angle = np.sin(2.63*j+2*rear+sign)
            w = v+6-48*j-14*angle+d*(.52*angle)-1.8*np.sin(d/9+j)
            folds += bell(d/(37+9*angle))*(.64*bell((w-4)/4.1)-bell(w/2.8))
        for j, (x, y, rise, reach) in enumerate(((45, 24, -1, 16), (48, 48, 1, 13),
                (46, 82, -1, 14), (46, 129, 1, 21), (96, 122, 1, 14), (98, 180, 1, 29))):
            bias = np.sin(1.9*j+sign*1.63+rear*1.71)
            d = rise*(v-y)-4*bias
            w = sign*(u+3)-x-(.58+.63*bias)*d+.005*d*d+.5*np.sin(.19*d)
            folds += bell((d-6)/(reach+4*bias))*(.57*bell((w+4)/3.8)-bell(w/2.47))
    nap = field(u, v, 42, 770+rear)
    draw = .54*folds+.58*crush*np.sin(.079*u+.031*v)
    rib = np.cos((col+draw)*np.pi/2)*(1-.60*close)
    base = 3.6*nap+8.5*folds-8*crush-12*close-19*seam
    shade = 148+4*np.rint(base/4)+7.9*rib
    rough = 211+4*rib-12*crush-6*close-4*folds
    height = .101*rib+1.22*folds-1.17*close-.81*crush-1.05*seam
    dress(a, sheet, rear*512, 508, shade, rough, height, 255-41*close-15*crush, [0, -7, -30])


def apply(a, sheet, repack):
    for rear in (0, 1):
        crown, rig, bolster, webs = seats(a, repack, rear)
        lumbar_cloth(a, sheet, rear, bolster, webs)
        pan_cloth(a, sheet, rear, crown, rig)
