# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 throttle castings. Local glTF axes in mm, chart coordinates in texels.

Figures 1-25, 1-26 and 1-31 distinguish the paired pilot lifts and bare
instructor stalks. Views 05, 06 and 25 guide the pale chaff switch neck
and handled edges. Fillet radii and contact patterns are estimates.
"""
import numpy as np
from generate import unit
from quadrants import Batch, F, Q, BUTTON, patch, join, track


def diagonals(quads, v, n):
    # Align each triangle to its local tangent at the tighter turns.
    options = quads[:, [[[0, 1, 3], [1, 2, 3]], [[0, 1, 2], [2, 3, 0]]]]
    pos = v[options]
    sides = unit(np.cross(pos[..., 1, :]-pos[..., 0, :], pos[..., 2, :]-pos[..., 0, :]))
    score = (n[options]*sides[..., None, :]).sum(-1).min((2, 3))
    return options[np.arange(len(options)), score.argmax(1)].reshape(-1, 3)


def closed(f):
    edges = np.vstack([f[:, [j-1, j]] for j in range(3)])
    assert len(set(map(tuple, edges))) == len(edges)
    assert set(map(tuple, edges)) == set(map(tuple, edges[:, ::-1]))


def neck(b, prefix):
    # The cheek used to cross the blind end of the turned sleeve. Exchange
    # this patch for one casting, from the old palm to the ferrule. The
    # loaded faces and the complete bore remain part of the original turn.
    node = next(n for n in b.a.doc['nodes'] if n['name'] == prefix+BUTTON)
    _, s, _, c = node['rotation']
    axis = np.array([1-2*s*s, 0, -2*s*c])
    origin = np.array(node['translation'])*1000
    height = (b.v-origin)@axis
    u, v = b.t.T
    skirt = (u > 1035) & (u < 1097) & (v > 1040) & (v <= 1101)
    cut = skirt[b.f].all(1)
    rim = np.unique(b.f[cut])
    rim = rim[abs(height[rim]-.62) < .001]
    rim = rim[np.argsort(u[rim])]
    assert len(rim) == 29 and cut.sum() == 364 and not cut[b.runs[0][1]:].any()
    rim = rim[:-1]
    tip = b.v[rim]

    # Across the back of the non-circular grip, two original spans between
    # the lower roll and the crown. Use its developed chart throughout.
    palm = b.t - ([644, -673] if prefix else [0, 0])
    skin = ((palm >= [710, 744]) & (palm <= [1017, 811])).all(1)
    rows = np.flatnonzero(skin)
    grid = rows[np.lexsort((palm[rows, 0], b.v[rows, 0]))].reshape(12, 31)
    frame = grid[2:8, :3]
    plate = np.isin(b.f, frame).all(1)
    assert plate.sum() == 20 and not np.any(cut & plate)
    old = b.f[plate]
    ring = np.r_[frame[::-1, 2], frame[0, 1], frame[:, 0], frame[-1, 1]]
    c, s = np.cos(np.arange(28)*np.pi/14), np.sin(np.arange(28)*np.pi/14)
    xy = np.c_[-16.0*s, 68+12.9*c]

    def interpolate(xy, values):
        p = b.v[old, :2]
        uv = (xy[None]-p[:, :1])@np.linalg.inv(p[:, 1:]-p[:, :1])
        w = np.dstack([1-uv.sum(2), uv])
        j = w.min(2).argmax(0)
        blend = w[j, np.arange(len(j))]
        assert blend.min() > -.00001
        return (blend[:, :, None]*values[old[j]]).sum(1)

    foot = interpolate(xy, b.v)
    start = unit(interpolate(xy, b.n))
    paint = interpolate(xy, b.t)
    centre = interpolate(np.array([[0., 68.]]), b.t)
    # Leave the parent on its local tangent, turn into the inclined
    # sleeve and roll around the short undercut on the inboard side.
    leading = np.c_[s, -c, np.zeros_like(s)]
    tangent = unit(leading-(start*leading).sum(1)[:, None]*start)
    turn = np.deg2rad(20+20*np.clip((-s-.2)/.8, 0, 1))[:, None]
    radial = unit(tip-origin-.62*axis)
    end = np.cos(turn)*radial+np.sin(turn)*axis
    advance = unit(axis-(end@axis)[:, None]*end)
    p1 = foot + tangent*(3.75+2.3*s[:, None])
    p2 = tip - advance*(3.9+2.85*s[:, None])
    steps = np.array([0., .11, .27, .50, .71, .87, 1.])
    take = np.clip((-s-.05)/.86, 0., 1.)
    f = steps[:, None, None]
    f = f+.16*np.sin(f*np.pi)*take[None, :, None]
    g = 1.-f
    points = g**3*foot+3*g*g*f*p1+3*g*f*f*p2+f**3*tip
    points[0], points[-1] = foot, tip
    along = g*g*(p1-foot)+2*g*f*(p2-p1)+f*f*(tip-p2)
    around = np.roll(points, -1, axis=1)-np.roll(points, 1, axis=1)
    normals = unit(np.cross(around, along))
    normals[0], normals[-1] = start, end
    uv = paint[None]+np.linspace(0., .59, len(steps))[:, None, None]*(centre-paint)
    indices = np.arange(len(steps)*28).reshape(-1, 28)
    lo, hi = indices[:-1], indices[1:]
    a, d = np.roll(lo, -1, axis=1), np.roll(hi, -1, axis=1)
    quads = np.stack([lo, a, d, hi], axis=-1).reshape(-1, 4)
    faces = diagonals(quads, points.reshape(-1, 3), normals.reshape(-1, 3))

    # Bridge the two nested outlines in angular order. Match every
    # original outer edge and roll over the shorter intervening arcs.
    stops = (24, 26, 28, 30, 31, 33, 35, 38, 40, 42, 44, 45, 48, 51)
    seam = []
    offset = indices.size
    for j, stop in enumerate(stops):
        prev = stops[j-1] if j else stops[-1]-28
        seam.append((offset+j, offset+(j+1)%len(ring), stop%28))
        seam.extend((offset+j, k%28, (k-1)%28) for k in range(prev+1, stop+1))

    xyz = np.vstack((points.reshape(-1, 3), b.v[ring]))
    normal = np.vstack((normals.reshape(-1, 3), b.n[ring]))
    chart = np.vstack((uv.reshape(-1, 2), b.t[ring]))
    triangles = np.vstack((faces, seam))
    # Temporarily cap both boundaries to check the annulus for missing,
    # duplicated or reversed edges. These caps never enter the asset.
    outside = offset+np.arange(len(ring))
    inside = indices[-1]
    closed(np.vstack((triangles,
                      np.c_[outside, np.roll(outside, 1), np.full(len(ring), len(xyz))],
                      np.c_[inside, np.roll(inside, -1), np.full(28, len(xyz)+1)])))


    # Oxide ferrule and cast shank have different finishes. Continue
    # the surface normal across the duplicated material boundary.
    border = np.flatnonzero(skirt & (v == 1101))
    nearest = np.linalg.norm(b.v[border, None]-tip, axis=2)
    assert len(border) == 58 and nearest.min(1).max() < .001
    b.n[border] = end[nearest.argmin(1)]
    b.replace(cut | plate, (xyz, normal, chart, triangles), 0)



def finger(a, side):
    # Transfer the immutable pilot pressure surface by its six transverse
    # stations. The aft corner on the starboard part has two fewer points.
    name = 'ThrottleFingerLift_'+side
    p, _, uv, locked = a.unpack((name, Q))
    w = np.max(p[:, 0])
    # Full, rounding and outer sections of the pressure die. Each follows
    # its registered crest through the front radius and underneath, then
    # runs over the arm. Keep the front, bottom and width extrema.
    center = [(2.03, -31.96), (1.04, -32.56), (-.28, -32.68),
              (-1.56, -32.16), (-2.52, -30.96),
              (-3.25, -28.68), (-3.83, -21.2), (-3.35, -17.47),
              (-1.62, -15.33), (.50, -15.)]
    roll = [(1.80, -31.51), (.91, -32.09), (-.36, -32.23),
            (-1.55, -31.80), (-2.44, -30.62),
            (-3.05, -28.48), (-3.55, -21.37), (-3.11, -17.62),
            (-1.55, -15.78), (.42, -15.43)]
    outer = [(1.19, -29.90), (.76, -30.92), (-.31, -31.36),
             (-1.43, -30.99), (-2.10, -29.85),
             (-2.44, -27.92), (-2.81, -21.52), (-2.49, -18.87),
             (-1.49, -17.47), (-.18, -17.13)]
    # A single fair side cheek. The underside no longer pinches towards
    # the pressure groove at z = -26. Keep a soft radius to the front.
    cheek = [(.12, -19.03), (.16, -21.15), (.085, -23.79),
             (-.005, -25.94), (.08, -27.98), (.13, -29.42),
             (-.055, -30.08), (-.58, -30.40),
             (-1.14, -30.15), (-1.54, -29.25), (-1.70, -27.66),
             (-1.94, -21.77), (-1.75, -19.56),
             (-1.24, -18.52), (-.59, -18.35)]
    count = len(cheek)
    grid = np.arange(8*count).reshape(8, count)
    xyz = np.empty((8, count, 3))
    transfer = np.empty(len(p), int)
    for j, x in enumerate(np.unique(p[:, 0]), 1):
        ids = np.flatnonzero(p[:, 0] == x)
        ids = ids[np.argsort(-p[ids, 2])]
        k = 5-len(ids)
        xyz[j, :, 0] = x
        if k:
            xyz[j, :k, 1:] = [(.64, -18.6), (1.06, -21.04), (.48, -23.71)][:k]
        xyz[j, k:5] = p[ids]
        xyz[j, 5:, 1:] = (outer, roll, center, center, roll, outer)[j-1]
        transfer[ids] = grid[j, k:5]
    for j, sign in ((0, -1), (-1, 1)):
        xyz[j, :, 1:] = cheek
        xyz[j, :, 0] = sign*(w+.49-.20*((xyz[j, :, 2]+23.79)/6.4)**2)
    v = xyz.reshape(-1, 3)
    assert np.array_equal(v[transfer], p)
    fixed = transfer[locked]
    skip = {(min(t//count), min(t%count)) for t in fixed}
    assert 2*len(skip) == len(fixed)
    cells = []
    for j in range(7):
        for k in range(count):
            if (j, k) not in skip:
                h = (k+1)%count
                cells.append([grid[j, k], grid[j+1, k], grid[j+1, h], grid[j, h]])
    cells = np.array(cells)
    ends = np.array([(0, 1, 12), (0, 12, 13), (0, 13, 14), (1, 2, 11),
                     (1, 11, 12), (2, 3, 11), (3, 10, 11), (3, 4, 10),
                     (4, 5, 10), (5, 9, 10), (5, 6, 9), (6, 8, 9), (6, 7, 8)])
    ends = np.vstack((grid[0, ends], grid[-1, ends[:, ::-1]]))
    # Use the tangent of the return and the roll between adjacent
    # sections, including the ends of the upper pressure land.
    d = unit(np.roll(xyz, -1, axis=1)-xyz)
    along = unit(d+np.roll(d, 1, axis=1))
    chord = unit(np.diff(xyz, axis=0))
    across = unit(np.vstack((chord[:1], chord[1:]+chord[:-1], chord[-1:])))
    n = unit(np.cross(across, along))
    n[0] = unit(n[0]+[-1.9, 0., 0.])
    n[-1] = unit(n[-1]+[1.9, 0., 0.])
    # The last pressure quadrilateral banks toward the centre. Use its
    # actual slope as well as the exposed side at this change of direction.
    for j, sign in ((1, -1), (6, 1)):
        across = xyz[j, 3]-xyz[j-sign, 3]
        side_normal = unit(np.cross(sign*across, xyz[j, 4]-xyz[j, 3]))
        n[j, 3:5] = unit(side_normal+[sign, 0., 0.]+.35*n[j, 3:5])
    # On the two outside radii, carry the tangent around the tip
    # independently of the triangular diagonals in the cut-off cell.
    for j, sign in ((0,-1), (7,1)):
        for q,b in ((j,.16),(j-sign,.50),(j-2*sign,.84)):
            radial=unit((xyz[q,5:10,1:]-[-.30,-30.10])*[1.,.93])
            target=np.c_[np.full(5,sign*np.sqrt(1.-b*b)),radial*b]
            n[q,5:10]=unit(n[q,5:10]+.67*target)
    n = n.reshape(-1, 3)
    wall = diagonals(cells, v, n)
    # Check the shared boundaries before splitting UVs on the flat ends.
    whole = np.vstack((fixed, wall, ends))
    closed(whole)

    # Develop the return in one strip. Both cheeks have direct planar
    # projections in the same stock. No isolated triangular samples.
    x = np.array([1764, 1765, 1766, 1767, 1777, 1778, 1779, 1780])
    y = np.array([176, 177.5, 179, 180.5, 182, 183.5, 185, 186.5, 188, 191.5,
                  193.5, 195, 196, 197, 198.5, 200])
    profile = np.c_[grid[:, 2:], grid[:, :3]].ravel()
    t = np.stack(np.broadcast_arrays(x[:, None], y[None, :]), axis=-1).reshape(-1, 2)
    row, col = np.divmod(wall, count)
    col = (col-2)%count
    wrap = (col == 0) & (col.max(1)[:, None] == count-1)
    body = patch((v[profile], n[profile], t, None), row*(count+1)+col+count*wrap)
    tex = [1774, 191]+(v[:, 1:]+[.7, 24])*[4., 1.32]
    cap = patch((v, n, tex, ends), ends)
    a.put((name, Q), p, n[transfer], uv, locked)
    b = Batch(a, (name, F))
    assert b.runs[0][1]+b.runs[1][1] == 82
    b.replace(np.arange(len(b.f)) >= 82, join(body, cap), 2)
    b.end()



def rails(b):
    # The end stops run to 13.545. The old shrinking cap cut back to
    # 13.434, leaving the black corners proud of the nickel. Carry the
    # outer face past both stops and round off to one actual end plane.
    u, v = b.t.T
    stock = (u > 1034) & (u < 1098) & (v > 1279) & (v < 1358)
    cut = stock[b.f].all(1)
    assert cut.sum() == 184
    pieces = []
    for side in (-1, 1):
        points, normals, chart, caps = [], [], [], []
        # Keep the captured fit across the full 8.4 mm throw. The end
        # round starts 0.79 mm beyond the furthest point of the shoe.
        for i, z in enumerate((-13.675, -13.49, -13.06, 13.06, 13.49, 13.675)):
            k = min(i, 5-i)
            r = (.40, .105, 0.)[k]
            step = np.sign(z)*np.array([.90, .48, 0.])[k]
            shape = np.array([(.18, 3.54), (1.91, 3.54), (1.91, 2.80+.32*r),
                              (2.37-.67*r, 2.80+.32*r), (2.64-r, 3.15+.11*r),
                              (2.64-r, 4.06-.12*r), (2.39-.72*r, 4.31-.28*r),
                              (.18, 4.31-.28*r)])
            roll = np.array([(-.72, -.69), (-.50, -.87), (-.71, -.70),
                             (.37, -.93), (.972, -.235), (.967, .25),
                             (.34, .94), (-.50, .87)])
            q = np.arange(9)%8
            exposed = np.array([0., 0., .14, .62, 1., 1., .64, .12])[q]
            dz = exposed*step
            points.extend(np.c_[shape[q]*[1, side], np.full(9, z)])
            normals.extend(np.c_[roll[q]*[1, side]*np.sqrt(1.-dz[:, None]**2), dz])
            station = (1035, 1037, 1039, 1093, 1095, 1097)[i]
            level = np.array([1287, 1298, 1304, 1321, 1332, 1336, 1344, 1351, 1357])
            chart.extend(np.c_[np.full(9, station), level-30*exposed*r])
        a = np.array(points)
        h = np.arange(54).reshape(-1, 9)
        j = h[:-1, :-1].ravel()
        quads = np.c_[j, j+1, j+10, j+9][:, ::side]
        n = unit(np.asarray(normals))
        f = diagonals(quads, a, n)
        # Planar registration at both ends. The exposed sides of the
        # lower and upper strip receive the same nickel treatment.
        for sign, base in ((-1, 0), (1, 45)):
            p = a[base:base+8]
            uv = np.c_[1066+13*(abs(p[:, 1])-3.6), 1290+14*p[:, 0]]
            face = np.array([(0, 1, 7), (1, 6, 7), (1, 5, 6),
                             (1, 4, 5), (1, 3, 4), (1, 2, 3)])
            normals = unit(np.tile([0., 0., sign], (8, 1))+.20*n[base:base+8])
            caps.append((p, normals, uv, face[:, ::side*sign]))
        mesh = join((a, n, np.array(chart), f), *caps)
        _, inv = np.unique(mesh[0], axis=0, return_inverse=True)
        closed(inv.ravel()[mesh[3]])
        pieces.append(mesh)
    v, n, t, f = join(*pieces)
    mesh = v@track().T+[22, 65, 5], n@track().T, t, f
    b.replace(cut, mesh, 'CADMIUM_CHROMATE_STEEL')


def handling(a, sheet):
    # Existing swatches are shared by the matching hardware. Keep local
    # polish broad, with no repeated stamp or scratch. All three windows
    # are within the throttle stock, clear of the lettering and panels.
    from PIL import Image

    def rub(box, contact):
        x0, y0, x1, y1 = box
        y, x = np.indices((y1-y0, x1-x0))
        gain, rough = contact(x+x0+.5, y+y0+.5)
        for layer, change in ((29, gain), (28, rough)):
            pic = sheet(a, layer)
            data = np.array(pic.crop(box)).astype(float)
            if layer == 29:
                data += np.rint(change)[:, :, None]
            else:
                data[:, :, 1] += np.rint(change)
            assert data.min() >= 0 and data.max() <= 255
            pic.paste(Image.fromarray(data.astype('uint8')), (x0, y0))

    def lift(x, y):
        # Polish on the radius below the registered pressure face.
        crown = np.exp(-((y-183.6)/1.82)**2-((x-1771.4)/5.5)**2)
        back = np.exp(-((y-191)/3.)**2-((x-1772)/5.2)**2)
        return 5*crown-4*back, -25*crown+9*back

    def shank(x, y):
        # The two exposed chamfers run along u=1588 and 1604.
        edge = np.exp(-((y-447-.53*(x-1597))/11.)**2)
        touch = edge*(np.exp(-((x-1588)/2.6)**2)+.79*np.exp(-((x-1604)/2.3)**2))
        return 9*touch, -23*touch

    def guide(x, y):
        polish = np.exp(-((y-1335)/2.4)**2-((x-1062)/15.)**2)
        return 5*polish, -14*polish

    rub((1760, 172, 1785, 204), lift)
    rub((1580, 408, 1624, 485), shank)
    rub((1028, 1330, 1104, 1348), guide)


def apply(a, sheet, repack):
    # Keep the engraved cheek and MIC collar intact in both stations.
    handling(a, sheet)
    for side in ('L', 'R'):
        finger(a, side)
    for prefix in ('', 'Rear_'):
        b = Batch(a, (prefix+'ThrottleLever_R', F))
        neck(b, prefix)
        rails(b)
        b.end()
