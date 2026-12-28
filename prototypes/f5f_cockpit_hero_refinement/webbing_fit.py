# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Northrop restraint cloth and compressed covers, in eye-relative mm.

Fig. 1-70 supplies the latched layout. Studies 32 and 35 show the doubled
tape on the roll, and photo 10 shows the cut pile and coloured binding.
Slack, fold locations and compression are fitted to the installed hardware.
"""
import numpy as np

from generate import unit
from seat_relief import bridge, lumbar_chart
from seatwork import Tools
from tread import bell, field, indexed, smooth


def normals(p, tri):
    """Angle-weighted corner normals on a continuous cloth surface."""
    xyz = p[tri]
    edges = unit(np.roll(xyz, -1, axis=1)-xyz)
    turns = np.sum(-edges*np.roll(edges, 1, axis=1), axis=2)
    weights = np.arccos(np.clip(turns, -1, 1))
    face = unit(np.cross(edges[:, 0], edges[:, 1]))
    accum = np.zeros_like(p)
    for i in range(3):
        np.add.at(accum, tri[:, i], weights[:, i, None]*face)
    return accum/np.maximum(1.e-12, np.linalg.norm(accum, axis=1, keepdims=True))


def tapes(p, n, t, f, keep, rear):
    web = (t[:, 0] > 640) & (t[:, 0] < 1024) & (t[:, 1] > 1024)
    changed = np.zeros(len(p), bool)
    bias = 2*rear-1
    x, y, z = p.T
    for side in (-1, 1):
        shoulder = web & (x*side > 0) & (x*side < 141) & (y < 30)
        for lower, (lo, hi) in enumerate(((190, 395 if side < 0 else 368),
                                         (539 if side < 0 else 512, 732))):
            use = shoulder & (-z > lo) & (-z < hi)
            ids = np.flatnonzero(use)
            r, inv = np.unique(p[ids], axis=0, return_inverse=True)
            rows = np.argsort(-r[:, 2]).reshape(-1, 4)
            if not lower:
                # Spend three nearly straight spans on the yielding upholstery.
                # Never bridge a wrap, a doubled end or a change of gauge.
                assert len(rows) == 13
                for j in (1, 5, 10):
                    a, b = [ids[np.isin(inv.ravel(), row)] for row in rows[j:j+2]]
                    assert len(a) == len(b) == 8
                    u = p[a]-p[a].mean(0)
                    v = p[b]-p[b].mean(0)
                    err = np.linalg.norm(u[:, None]-v, axis=2)
                    err += 6*np.linalg.norm(n[a, None]-n[b], axis=2)
                    q = b[err.argmin(1)]
                    assert len(np.unique(q)) == 8 and np.allclose(t[q, 0], t[a, 0])
                    assert np.max(abs(t[q, 1]-t[a, 1])) < 150
                    for old, new in zip(a, q):
                        f[f == old] = new
            # Use the same diagonal through both layers. An opposite
            # pair can cross inside a thin, twisted tape even when the
            # gauge is correct at both ends. Keep the bearing face fixed.
            broad = use[f].all(1) & (np.ptp(t[f, 0], axis=1) > 300)
            broad &= ~(f == np.roll(f, 1, axis=1)).any(1)
            outer = np.flatnonzero(broad & (t[f[:, 0], 0] > 900))
            assert len(outer) == (len(rows)-1 if lower else 9)*2
            first, second = outer[::2], outer[1::2]
            assert np.array_equal(f[first][:, [0, 2]], f[second, :2])
            f[first, 2], f[second, 0] = f[second, 2], f[first, 1]
            for row in rows:
                cx, cy, cz = r[row].mean(0)
                d = -cz
                s = (d-lo)/(hi-lo)
                ease = np.sin(np.pi*s)**2
                if not lower:
                    # Unequal take-up above the two adjusters. One selvedge
                    # feeds first. Width and the two fixed roller poses stay put.
                    angle = ease*(.19*bias-.21*side+.14*np.sin(5*s+side))
                    cx += ease*(4.3*bias+1.9*side)
                    cy += ease*(5.3-1.8*bias*side)
                    slope = -.21+.19*s+.075*side
                else:
                    # Bias changes hands at the bend. Seat the underside
                    # on the roll, then let the lower flight peel away.
                    wrap = smooth((d-575)/45)*smooth((712-d)/39)
                    tilt = (r[row, 1][r[row, 0].argsort()[2:]].mean()
                            -r[row, 1][r[row, 0].argsort()[:2]].mean())/34
                    angle = (1-wrap)*(tilt+.18*ease*bias*side)
                    angle += wrap*(.086*side+.015*bias)
                    cx += 2.1*bias*ease*(1-wrap)
                    cy += (3.4+side*bias)*ease*(1-wrap)-1.35*wrap
                    cy += .82*bell((d-665)/5.4)
                    slope = np.interp(d, [lo, 585, 609, 634, 658, 682, 711, hi],
                                      [.53, .91, .72, .23, .13, .32, .65, .65])
                across = np.array([np.cos(angle), np.sin(angle), 0.])
                depth = unit(np.array([-np.sin(angle), np.cos(angle), slope]))
                half = across*(17 if lower else 17.5)
                for k, pair in enumerate(row[r[row, 0].argsort()].reshape(2, 2)):
                    order = pair[r[pair, 1].argsort()]
                    r[order] = [cx, cy, cz]+(2*k-1)*half+np.outer([-1.2, 1.2], depth)
            p[ids] = r[inv.ravel()]
            changed[ids] = True

        # The lap section is stiffer. Roll slightly around its own warp
        # between the sewn tabs, clear of the two flat box tacks.
        lap = web & (x*side > 79.2) & (x*side < 131) & (y > 74) & (z < -710)
        lay = smooth((abs(x[lap])-79.2)/18)*smooth((131-abs(x[lap]))/20)
        z[lap] -= lay*(1.21+.25*side*bias+.029*side*(y[lap]-105))
        changed[lap] = True
    collapsed = (f == np.roll(f, 1, axis=1)).any(1)
    assert collapsed.sum() == 48
    keep[collapsed] = False
    moved = np.unique(f[keep & changed[f].any(1)])
    moved = moved[changed[moved]]
    n[moved] = normals(p, f[keep & changed[f].any(1)])[moved]
    # Reunite the two sides of each UV wrap on the same face only.
    # The 2.4 mm edge of the tape retains its separate corner normals.
    _, groups = np.unique(p[moved], axis=0, return_inverse=True)
    for group in np.unique(groups):
        ids = moved[groups.ravel() == group]
        if len(ids) > 1:
            smooth_join = n[ids]@n[ids].T > .79
            n[ids] = unit(smooth_join@n[ids])


def rows_patch(rows, points):
    return np.array([tri for a, b in zip(rows, rows[1:]) for tri in bridge(a, b, points[:, 0])])


def roll(job, p, n, t, f, keep, rear):
    x, y, z = p.T
    skin = (t[:, 0] > 373) & (t[:, 0] < 653) & (t[:, 1] > 184) & (t[:, 1] < 265)
    welt = (t[:, 0] >= 1424) & (t[:, 0] < 1653) & (t[:, 1] > 1984)
    # Keep the cap outline and its side returns. Pick the original
    # transverse rings on either side of the 3 mm lockstitched binding.
    top = skin & (abs(x) < 145) & (z > -646) & (z < -595) & (y < 0)
    values, first = np.unique(p[top], axis=0, return_index=True)
    lookup = np.flatnonzero(top)[first]
    cols = []
    for lo, hi in ((-145, -136), (-73, -68), (-1, 1), (68, 73), (136, 145)):
        col = lookup[(values[:, 0] > lo) & (values[:, 0] < hi)]
        cols.append(col[y[col].argsort()][-6:])
    upper = np.asarray(cols).T
    assert np.allclose(x[upper[:, -1]], [143.77, 144, 144, 143.08, 141.47, 138.48], atol=.01)
    rim = skin & (abs(x) < 164) & (y > -45) & (z < -628) & (z > -756)
    rim &= (abs(x) > 1) | (z > -750)
    rim &= (abs(x) < 139) | ((abs(x) > 154) & (z < -645))
    _, first = np.unique(p[rim], axis=0, return_index=True)
    rim_ids = np.flatnonzero(rim)[first]
    assert len(rim_ids) == 18, p[rim_ids]
    central = np.isin(x, x[upper.ravel()]) & (skin | welt) & (abs(x) < 145)
    central &= (z < -595) & (z > -646) & (y > -83) & (y < -25)
    remove = central[f].all(1) | rim[f].all(1)
    assert remove.sum() == 56, remove.sum()
    keep[remove] = False
    # Preserve the two outside copies and add shoulder, trough and lip
    # samples within the common welt. The two tape paths are unequal.
    rows, blocks = [], []
    def add(block):
        first = sum(map(len, blocks))
        rows.append(np.arange(first, first+len(block)))
        blocks.append(block)
    for j, row in enumerate(upper):
        src = np.c_[p[row], n[row], t[row]]
        if j:
            # Linear interpolation of the original unwrap, including
            # the shoulders where the UV projection turns onto the top.
            u = np.array([0, .57, 1, 1.39, 2, 2.60, 3, 3.42, 4])
            src = np.stack([np.interp(u, np.arange(5), c) for c in src.T], axis=1)
            a = src[1:-1, 0]
            track = np.where(a < 0, -78+8*rear, 68+8*rear)
            delta = abs(a-track)
            ridge = bell((delta-32)/11)
            load = bell(delta/20)
            ripple = np.sin(.072*a-1.3*rear)
            src[1:-1, 1] += (.9*ridge-2.65*load+.2*ripple)*(.56 if j < 3 else 1)
            src[1:-1, 2] += (1.25*ridge-3.5*load+.61*ripple)*(1 if j < 4 else .61)
            if j == 5:
                # Extra clearance where the inner selvedge rolls onto
                # the narrower return on the instructor's left.
                src[[3, 5], 1] -= [1.61 if rear else .28, .32]
        add(src)

    for j, (d, width) in enumerate(((650, 155.818), (679, 163.), (710, 163.))):
        ids = rim_ids[(abs(abs(x[rim_ids])-width) < .01) &
                      ((z[rim_ids] > -700) if j < 2 else (z[rim_ids] < -700))]
        assert len(ids) == 2
        if j < 2:
            row = [[0, -35+5.3*j-.51*rear, -d]]
            for side in (-1, 1):
                take = (t[:, 0] > 640) & (t[:, 0] < 1024) & (t[:, 1] > 1024)
                take &= (x*side > 0) & (x*side < 130) & (y < 0) & (abs(z+d) < 9)
                section = np.unique(p[take], axis=0)
                # Contact points on the underside of each tape. The two
                # flanking knots are the shoulders of the compressed nap.
                pairs = section[(side*section[:, 0]).argsort()].reshape(2, 2, 3)
                bed = pairs[np.arange(2), pairs[:, :, 1].argmin(1)]
                dx, dy, dz = bed[1]-bed[0]
                tangent = np.array([dx, dy, dz])/abs(dx)
                a, b = bed[0]-1.55*tangent, bed[1]+1.55*tangent
                a[1] -= .27
                b[1] -= .27
                c = (a+b)*.5
                c[1] += .16
                inside = a+[-16*side, 4.4+.8*side, side]
                outside = b+[17*side, 5.6-.4*side, -1.3]
                row.extend([inside, a, c, b, outside])
            q = np.array(row)
            q = q[q[:, 0].argsort()]
        else:
            a = np.array([-95, -61, -29, 0, 28, 59, 95])
            q = np.c_[a, -27+6*(a/104)**2+.8*np.sin(a*.086+rear),
                      -d-3.1*(a/110)**2+1.2*np.sin(.062*a+rear)]
        ears = np.c_[p[ids], n[ids], t[ids]]
        add(np.vstack([ears[0], np.c_[q, np.zeros_like(q), lumbar_chart(q, rear)], ears[1]]))
    bottom = rim_ids[(abs(x[rim_ids]) < 162) & (z[rim_ids] < -730)]
    assert len(bottom) == 7
    add(np.c_[p[bottom], n[bottom], t[bottom]])
    allrows = np.vstack(blocks)
    q, m, tex = allrows[:, :3], allrows[:, 3:6], allrows[:, 6:]
    tri = rows_patch(rows, q)
    normal = normals(q, tri)
    for row in rows[1:-1]:
        m[row[1:-1]] = normal[row[1:-1]]
    # Split only the sewn line, maintaining matched normals through
    # the two borders. Keep the original stitch pitch on all four bays.
    seam = np.isin(tri, np.r_[rows[1], rows[2]]).all(1)
    job.patch(q, m, tex, tri[~seam])
    for i in range(4):
        ids = np.hstack([row[2*i:2*i+3] for row in rows[1:3]])
        u = (q[ids, 0]-q[ids[0], 0])/72
        patch = np.c_[1639.75-215.25*u, np.repeat([2004.71, 1987.79], 3)]
        job.patch(q[ids], m[ids], patch, np.array([[0, 1, 3], [1, 4, 3], [1, 2, 4], [2, 5, 4]]))


def cushion(job, p, n, t, f, keep, rear):
    x, y, z = p.T
    pan = (t[:, 0] < 1024) & (t[:, 1] > 276) & (t[:, 1] < 1024)
    patch = pan & (abs(x) < 140) & (y > 9) & (y < 144) & (z > -759)
    patch = patch[f].all(1) & (y[f].min(1) < 137)
    keep[patch] = False
    ids = np.unique(f[patch])
    rim = ids[(y[ids] < 16) | (y[ids] > 137) | (abs(x[ids]) > 116)]
    _, first = np.unique(p[rim], axis=0, return_index=True)
    rim = rim[first]
    assert len(rim) == 26
    # Retain the original piping, notch and the two folded corners.
    # Ease the cloth up to the two shoulder returns behind the rings.
    aft = pan & (abs(x) < 80) & (abs(y-13) < .1) & (z > -759)
    z[aft] = np.interp(x[aft], [-77, -34, 9, 52], [-751.51, -752.34, -752.21, -752.04])
    lip = pan & (abs(x) < 54) & (abs(y-142) < .1) & (z > -759)
    z[lip] += 2.3 + .56*np.sin(.086*x[lip]+rear)

    # Unloaded pillow beyond the short metal landing. Span the entire
    # tongue and both shoulder loops before the free lap tapes take up.
    stations = [
        ([-62, -47, -20, 8, 40, 53],
         [30, 31, 31, 31, 31, 29],
         [752.1, 752.1, 752.1, 752.1, 752.1, 750.6]),
        ([-81, -51, -35, -7, 15, 39, 54, 80],
         [49, 45, 45, 45, 45, 45, 46, 49],
         [747.6, 752.35, 752.35, 752.36, 752.4, 752.46, 748.4, 747.1]),
        ([-98, -67, -48, -32, -9, 14, 34, 46, 73, 95],
         [68, 66, 63, 65, 67, 67, 65, 63, 61, 67],
         [742.8, 741.95, 749.87, 749.86, 749.11, 749.91, 749.32, 747.64, 741.55, 741.1]),
        ([-108, -90, -72, -51, -36, -25, 0, 19, 28, 45, 63, 85, 110],
         [91, 85, 85, 79, 80, 78, 78, 78, 80, 79, 81, 80, 80],
         [745.95-.68*rear, 747.76-.76*rear, 745.43-.8*rear, 743.51, 743.74, 749,
          749, 749.22, 746.63, 743.89, 743.91, 745.58+.38*rear, 744.58+.38*rear]),
        ([-108, -91, -71, -51, -34, -25, 0, 19, 28, 45, 62, 86, 109],
         [108, 105, 104, 103, 104, 98, 98, 98, 104, 103, 103, 101, 103],
         [745.09-.22*rear, 746.95-.71*rear, 744.63-.10*rear, 743.51, 746.25, 748.92,
          748.92, 748.93, 746.3, 743.8, 744.35, 745.96+.63*rear, 744.72+.45*rear]),
        ([-109, -94, -74, -51, -35, -25, 0, 19, 28, 45, 61, 85, 109],
         [128, 125, 125, 129, 129, 126, 126, 126, 129, 129, 125, 121, 121],
         [743.95, 746.01-.7*rear, 744.15, 743.58, 745.77, 746.52, 746.23, 746.23, 745.92,
          743.6, 744.14, 745.73+.84*rear, 745.47+.51*rear])]
    contact = np.vstack([np.c_[a, b, -np.array(c)] for a, b, c in stations])
    q = np.vstack([p[rim], contact])
    rows = [np.flatnonzero(y[rim] < 16)]
    start = len(rim)
    for j, (a, b, c) in enumerate(stations):
        end = start+len(a)
        edges = np.flatnonzero(abs(y[rim]-(56 if j < 3 else 99)) < 1)
        rows.append(np.r_[edges[0], np.arange(start, end), edges[1]])
        start = end
    rows.append(np.flatnonzero(y[rim] > 137))
    tri = rows_patch(rows, q)
    uv = [256+512*rear, 650]+(contact[:, :2]-[0, 110])*[991/820, -991*748/(410*1024)]
    # Refit the shared shading normals through both sides of the splice,
    # including duplicate chart corners left on the old cover.
    adjacent = f[keep & pan[f].all(1) & (z[f] > -767).all(1)]
    vertices, lookup = np.unique(np.vstack([q, p[adjacent.ravel()]]),
                                 axis=0, return_inverse=True)
    index, old = np.split(lookup.ravel(), [len(q)])
    m = normals(vertices, np.vstack([index[tri], old.reshape(-1, 3)]))
    common = np.isin(old, index[:len(rim)])
    n[adjacent.ravel()[common]] = m[old[common]]
    job.patch(q, m[index], np.vstack([t[rim], uv]), tri)


def cloth_color(pic, x, y, shade, offset):
    """Match on the cloth ramp only, so a dark yarn never turns to metal."""
    from PIL import Image
    pal = np.array(pic.getpalette()).reshape(-1, 3)
    offsets = np.atleast_2d(offset)
    delta = pal-pal[:, :1]
    ok = np.flatnonzero((delta[:, None] == offsets).all(2).any(1))
    ok = ok[np.argsort(pal[ok, 0])]
    levels = pal[ok, 0]
    lut = ok[abs(np.arange(256)[:, None]-levels).argmin(1)]
    data = lut[np.clip(np.rint(shade), 0, 255).astype(int)].astype('uint8')
    pic.paste(Image.frombytes('P', data.shape[::-1], data.tobytes()), (x, y))


def stamp(pic, x, y, array):
    indexed(pic, np.clip(np.rint(array), 0, 255).astype('uint8'), x, y)


def envelope(triangles, upper):
    """Rasterize the nearest loaded face onto its actual 512 x 748 chart."""
    z = np.full((748, 512), np.inf)
    q = triangles.copy()
    q[:, :, :2] = [255.5, 373.5]+(q[:, :, :2]-[0, 110])*[991/820, -991*748/(410*1024)]
    for tri in q:
        low = np.maximum(0, np.ceil(tri[:, :2].min(0)).astype(int))
        high = np.minimum([512, 748], np.floor(tri[:, :2].max(0)).astype(int)+1)
        if np.any(high <= low):
            continue
        dx, dy = tri[1:]-tri[0]
        area = dx[0]*dy[1]-dy[0]*dx[1]
        if abs(area) < 1.e-7:
            continue
        box = np.s_[low[1]:high[1], low[0]:high[0]]
        y, x = np.ogrid[box]
        u, v = x-tri[0, 0], y-tri[0, 1]
        b, c = (u*dy[1]-v*dy[0])/area, (v*dx[0]-u*dx[1])/area
        depth = tri[0, 2]+dx[2]*b+dy[2]*c
        np.minimum(z[box], depth if upper else -depth, out=z[box],
                   where=(b >= -1.e-6) & (c >= -1.e-6) & (b+c <= 1.000001))
    return z


def pan_maps(a, sheet, p, t, f, rear):
    from PIL import Image, ImageFilter
    x, y, z = p.T
    fabric = (t[:, 0] < 1024) & (t[:, 1] > 276) & (t[:, 1] < 1024)
    pan = fabric & (z > -764) & (y > -45) & (y < 194)
    harness = ~fabric & (abs(x) < 181) & (y > 0) & (y < 145) & (z > -765) & (z < -680)
    gap = (envelope(p[f[pan[f].all(1)]], False)
           +envelope(p[f[harness[f].all(1)]], True))
    assert .005 < gap.min() < .20
    # Pressure depends on the real distance from cloth to metal and tape.
    # Short, broad kernels model crushed nap and the softer padding below.
    def diffuse(amount, radius):
        src = Image.fromarray(np.rint(amount*255).astype('uint8'))
        return np.asarray(src.filter(ImageFilter.GaussianBlur(radius)))/255

    close = diffuse(bell(gap/1.45), 3.6)
    seat = diffuse(bell(gap/3.9), 8.5)
    y, x = np.indices(gap.shape)
    u = (2*x-511.5)*410/991
    v = 110+(511.5-y*1024/748)*410/991
    # Keep the piping and differentiated wear outside the loaded patch.
    mask = smooth((157-abs(u))/28)*smooth((v+22)/22)*smooth((169-v)/20)
    folds = 0.
    for sign in (-1, 1):
        for j, (start, across, reach, length) in enumerate((
                (21, 50, -1, 15), (36, 51, 1, 10), (58, 45, 1, 14),
                (82, 55, -1, 16), (127, 32, 1, 17), (128, 43, 1, 10),
                (121, 96, 1, 12), (90, 107, -1, 19))):
            bias = np.sin(j*2.1+sign*1.14+rear*1.73)
            q = reach*(v-start)-2*bias
            w = sign*(u+3)-across-(.57+.65*bias)*q+.008*q*q+.7*np.sin(q/4+j)
            tension = .72+.33*np.cos(.9*j-1.7*rear+2*sign)
            folds += tension*bell((q-5)/(length+4*bias))*(.64*bell((w-4.2)/3.6)-bell(w/2.46))
    cloud = field(u, v, 42, 770+rear)
    # The woven courses bend around the corners without dark bands
    # continuing across the catch. Vary the nap, not the dye beneath it.
    draw = .86*folds+.57*seat*np.sin(.117*u+.053*v)
    rib = np.cos((x+draw)*np.pi/2)*(1-.66*close)
    tone = 148+4*np.rint((4*cloud+11*folds-9*seat)/4)+7*rib-6*close
    rough = 211+4*rib-11*seat-4*close-4*folds
    occ = 255-36*close-16*seat
    dv, du = np.gradient(.09*rib+1.48*folds-1.31*close-.78*seat)
    tangent = 128+127*unit(np.stack([-du, dv, np.ones_like(du)], axis=2))
    left = rear*512
    for layer, data in ((9, tangent), (10, np.stack([occ, rough, 0*rough], axis=2)), (11, tone)):
        tile = sheet(a, layer)
        prev = np.asarray(tile.crop((left, 276, left+512, 1024)).convert('RGB'))
        if layer == 11:
            shade = prev[:, :, 0]*(1-mask)+mask*data
            cloth_color(tile, left, 276, shade, [0, -7, -30])
        else:
            stamp(tile, left, 276, prev+(data-prev)*mask[:, :, None])
    rgb = np.asarray(sheet(a, 11).crop((left, 276, left+512, 1024)).convert('RGB'), int)
    assert np.all(rgb-rgb[:, :, :1] == [0, -7, -30])


def pad_maps(a, sheet):
    # Both lumbar rolls use this chart, turned over at the rear station.
    # Keep the asymmetry of the end seams, add short gathers where the
    # two shoulder runs press into the roll and release again at the foot.
    y, x = np.indices((97, 296))
    u, h = (x-147.5)/.67, (49-y)/.389
    left = u+66+.21*h
    right = u-67-.16*h
    load = (bell(left/23)+.92*bell(right/22))*bell((h-25)/46)
    bunch = 0.
    for d, level, slope, length in (
            (left-23, 38, -.97, 16), (-left-20, 22, -.38, 21),
            (left-20, 8, -.66, 20), (right-21, 47, .48, 20),
            (-right-21, 33, -.72, 17), (right-18, -5, .51, 14)):
        w = h-level-slope*d-.01*d*d
        bunch += bell((d-8)/length)*(.73*bell((w-6)/4.4)-bell(w/3.1))
    dv, du = np.gradient(.77*bunch-1.29*load)
    for layer in (9, 10, 11):
        tile = sheet(a, layer)
        prev = np.asarray(tile.crop((365, 176, 661, 273)).convert('RGB')).astype(float)
        if layer == 11:
            cloth_color(tile, 365, 176, prev[:, :, 0]-4*load+11*bunch, [0, 0, -3])
        elif layer == 10:
            prev[:, :, 0] -= 33*load
            prev[:, :, 1] -= 14*load+4*bunch
            stamp(tile, 365, 176, prev)
        else:
            v = prev-128+127*np.stack([-du, dv, 0*dv], axis=2)
            stamp(tile, 365, 176, 128+127*unit(v))


def tape_maps(a, sheet):
    # The doubled ends keep the original rows, edge stitching and
    # box-X reinforcement. Separate the softer lower drop from the
    # stiffer lap belt and the standing length above the adjuster.
    y, x = np.indices((1024, 192))
    edge = np.minimum(x, 191-x)
    stitch = bell((edge-23.25)/.92)*smooth((.57+np.sin(.44*y))*4)
    orig = np.asarray(sheet(a, 11).crop((640, 1024, 1024, 2048)).convert('RGB'))
    tack = (y > 875) & (edge > 26) & (orig[:, :, 0].reshape(1024, 192, 2).max(2) > 166)
    channels = bell((edge-23.25)/1.68)
    cord = bell((edge-15)/1.89)
    edge = smooth((20-edge)/8)
    for drop, start in enumerate((640, 832)):
        # Slight cross grain and a softer edge curl on the return.
        warp = np.cos(2*np.pi*(x+.24)/(5+drop))
        fill = np.sin(2*np.pi*(x+y)/(7+drop))
        belly = bell((x-94)/(54+11*drop))
        rub = belly*(.5+.45*np.cos((y-130)*np.pi/498))
        tone = (119+11*drop+6.4*warp+2.4*fill+6.5*belly+5*rub-19*edge
                -24*channels+55*stitch+16*cord+52*tack)
        rough = 203-23*drop-7*warp+11*edge-13*rub-6*belly
        height = (.076*warp+.023*fill-.43*channels+.22*stitch+.16*tack
                  +.49*cord+(2.2+.57*drop)*belly)
        dv, du = np.gradient(height)
        v = unit(np.stack([-du, dv, np.ones_like(du)], axis=2))
        stamp(sheet(a, 9), start, 1024, 128+127*v)
        stamp(sheet(a, 10), start, 1024, np.stack([0*rough+255, rough, 0*rough], axis=2))
        cloth_color(sheet(a, 11), start, 1024, tone, [[0, 10, -5], [0, 12, -1]])


def apply(a, sheet, repack):
    for rear, station in enumerate(('Front', 'Rear')):
        key = 'EjectionSeat_'+station, 'Northrop_Albedo_PBR'
        v, n, t, f = a.unpack(key)
        p = v[:, [0, 2, 1]]*[1, -1, 1]+[0, -40, -760]
        axes = n[:, [0, 2, 1]]*[1, -1, 1]
        job = Tools()
        keep = np.ones(len(f), bool)
        tapes(p, axes, t, f, keep, rear)
        roll(job, p, axes, t, f, keep, rear)
        cushion(job, p, axes, t, f, keep, rear)

        x, y, z = p.T
        web = (t[:, 0] > 640) & (t[:, 0] < 1024) & (t[:, 1] > 1024)
        drop = web & (abs(x) < 141) & (y < 58) & (z < -452)
        assert (drop[f].all(1) == drop[f].any(1)).all()
        t[web, 0] = 640+(t[web, 0]-640)*.5+192*drop[web]
        extra = np.array(job.faces)+len(p)
        h = np.vstack(job.blocks)
        q = np.vstack([p, h[:, :3]])
        m = np.vstack([axes, h[:, 3:6]])
        tex = np.vstack([t, h[:, 6:]])
        tri = np.vstack([f[keep], extra])
        pan_maps(a, sheet, q, tex, tri, rear)
        run, = a.parts[key]['extras']['source_runs']
        repack(a, key, (q-[0, -40, -760])[:, [0, 2, 1]]*[1, 1, -1],
               m[:, [0, 2, 1]]*[1, 1, -1], tex, f, keep, (run[0], extra))
    pad_maps(a, sheet)
    tape_maps(a, sheet)
