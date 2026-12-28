# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 shelf below the main instruments, return cheeks and LG DOWN release.

Owner 01, 02, 07 and figures 1-19 and 1-20 locate the ledges relative to
SILENCE, the cabin vents, pressure instruments and pilot-only release.
Bend radius, finish grain, polish and contact paths are estimates.
All coordinates in local glTF mm. No camera-dependent mesh decisions.
"""
import numpy as np
from PIL import Image
from generate import unit
from patina import vacant
from quadrants import Batch, F, join
from tread import field, bell, smooth
from turning import band

SHELL = "E3_shell_Paint_PBR"
GRAY = "FS_36231_DARK_GULL_GRAY"
TURNS = ((211, 139, 336, 40), (150, 1182, 392, 40),
         (150, 1456, 392, 40), (111, 2004, 426, 40))
UPPER = ((96, 941, 59, 126), (1, 1866, 61, 136))
LOWER = ((95, 278, 124, 68), (178, 1344, 110, 66))
END = (385, 1080, 85, 65)
BOSS = (255, 899, 148, 48)
BOW = (178, 1024, 60, 107)
PULL = 'alternate_gear_handle'


def paint(a, sheet, box, rgb, rough, metal, ao, h):
    x, y, w, l = box
    dy, dx = np.gradient(h)
    normal = 128+127*unit(np.dstack([-dx, dy, np.ones_like(dx)]))
    for layer, raw, step, bias in (
            (29, rgb, 3, 0), (28, np.dstack([ao, rough, metal]), 5, 0),
            (30, normal, 6, 128)):
        assert raw.shape == (l, w, 3)
        data = np.clip(bias + step*np.rint((raw-bias)/step), 0, 255)
        sheet(a, layer).paste(Image.fromarray(data.astype('uint8')), (x, y))


def raster(box):
    j, i = np.indices(box[2:][::-1], dtype=float)
    return i+.5, j+.5


def stock(a, sheet):
    boxes = (*TURNS, *UPPER, *LOWER, END, BOSS, BOW)
    for i, (x, y, w, h) in enumerate(boxes):
        vacant(a, F, x, y, w, h)
        for u, v, dw, dh in boxes[:i]:
            assert x+w <= u or u+dw <= x or y+h <= v or v+dh <= y
    # One developed leading edge per panel. The aft contact is partly
    # rubbed through, with a few intermittent glints at the rolled radius.
    for j, box in enumerate(TURNS):
        x, y = raster(box)
        length = (x-7)*360.06/(box[2]-14)
        turn = y-4
        seed = 3728+11*j
        grain = field(x, y, 1.45, seed)
        drift = field(x, y, 8.7, seed+1)
        rip = field(x, 2*y, 2.25, seed+2)
        # The seam at the buried root has common neutral stock.
        front = bell((turn-14.1)/3.6)
        press = (bell((length-319+12*j)/32)+.67*bell((length-155-8*j)/29))
        rub = front*(.48+.7*press)
        nickel = bell((turn-14.2+.17*grain)/.94)*smooth(-.22+.46*rip+.32*drift+.27*press)
        bed = bell((turn-4)/2.4) + .62*bell((turn-26.1)/2.9)
        fade = smooth((16-abs(turn-16))/2)
        shade = 28+fade*(.8*grain+1.15*drift+8*rub-6*bed+31*nickel)
        paint(a, sheet, box, shade[:, :, None]+[0, 3, 6],
              151+(4*drift-36*rub-40*nickel+9*bed)*fade,
              13+fade*(21*rub+158*nickel), 255-69*bed*fade,
              fade*(.013*grain-.047*nickel-.073*bed))
    x, y = raster(END)
    grain = field(x, y, 2.2, 601)
    wear = bell((x-15)/5.5)*bell((y-32)/14)
    paint(a, sheet, END, (28+1.2*grain+6*wear)[:, :, None]+[0, 3, 6],
          156+4*grain-30*wear, 13+14*wear, 250+0*wear, .017*grain)
    for upper, boxes in enumerate((LOWER, UPPER)):
        for side, box in enumerate(boxes):
            # Unmarked, neutral enamel. The chevron at the upper join
            # sits on a different plane from the lower emergency panel.
            x, y = raster(box)
            seed = 807+4*upper+11*side
            grit = field(x, y, 1.1, seed)
            drift = field(x, y, 8.7, seed+1)
            rim = bell((x-box[2]+7)/1.83)
            foot = bell((y-(box[3]-7 if upper else 7))/3.2)
            dark = foot+.81*rim
            rub = bell((x-box[2]+11)/4.)*smooth(.36+.32*drift+.65*grit)
            cast = 90+.97*grit+1.25*drift-11*dark+9*rub
            paint(a, sheet, box, cast[:, :, None]+[0, 6, 12],
                  157+5*drift-27*rub+7*dark, 18+30*rub, 252-51*dark,
                  .014*grit-.095*dark)

def rail(j):
    sign = -1 if j % 2 == 0 else 1
    # At the free end, sweep back the nose of the lip towards the
    # abutting sidewall. Retain both faces above and below the divider.
    profile = np.array([[-402.08, -705.], [-401.17, -686.], [-401., -681.],
                        [-400.67, -679.85], [-399.94, -679.16],
                        [-399., -679.], [-397.97, -679.34],
                        [-396.53, -680.88], [-395.5, -686.],
                        [-396.5, -703.], [-399., -705.]])
    q = len(profile)
    tangent = unit(np.roll(profile, -1, axis=0)-profile)
    face = tangent[:, [1, 0]]*[-1, 1]
    radial = unit(face+np.roll(face, 1, axis=0))
    # Keep the flat land at the foot. Limit rounding of the underside
    # at its forward root where the upper and lower plates meet it.
    radial[0] = unit(np.array([-.832, -.555]))
    radial[9] = unit(np.array([.959, -.286]))
    radial[10] = unit(np.array([.226, -.974]))
    x, y, w, h = TURNS[j]
    points, normals, uv = [], [], []
    for r, section in enumerate((75.60, 430.86, 435.4)):
        nose = np.clip((profile[:, 1]+705)/26, 0., 1.)
        p = profile.copy()
        bend = (0., .06, .86)[r]
        p[:, 1] -= 4.63*bend*nose*nose
        p[:, 0] -= (p[:, 0]+399.)*.25*bend*nose
        yaw = np.array([-.058, .11, .80])[r]*nose**1.2
        if r == 2:
            yaw = .23+.66*nose**1.2
        n = unit(np.c_[sign*yaw, radial])
        points.append(np.c_[np.full(q, sign*section), p])
        normals.append(n)
        uv.append(np.c_[np.full(q+1, x+7+(w-14)*(section-75.6)/359.8),
                        y+np.array([4, 13, 15, 16, 17, 18, 19, 20, 23, 32, 34, 36])])
    i = np.arange(q*2)
    i += i // q
    k = i+q+1
    f = np.vstack([np.c_[i, k, k+1], np.c_[i, k+1, i+1]])[:, ::sign]
    order = np.arange(q+1) % q
    body = (np.vstack([p[order] for p in points]),
            np.vstack([n[order] for n in normals]), np.vstack(uv), f)
    caps = []
    for end, m in ((0, -sign), (2, sign)):
        v = points[end]
        n = unit(np.tile([m, 0., 0.], (q, 1))+.28*normals[end])
        # Separate end-plane charts avoid interpolation across the
        # length of the strip. Both cap fans stay inside their boundary.
        t = [END[0]+11, END[1]+32]+(v[:, [2, 1]]-[-679., -399.])*[-2.38, -4.]
        tri = np.array([[0, 1, 9], [0, 9, 10], [1, 2, 8], [1, 8, 9],
                        [2, 3, 7], [2, 7, 8], [3, 4, 6], [3, 6, 7], [4, 5, 6]])
        caps.append((v, n, t, tri[:, ::-m]))
    mesh = join(body, *caps)
    v, n, t, f = mesh
    _, ids = np.unique(v, axis=0, return_inverse=True)
    ids = ids.ravel()[f]
    edges = np.vstack([ids[:, [k-1, k]] for k in range(3)])
    assert len(set(map(tuple, edges))) == len(edges)
    assert set(map(tuple, edges)) == set(map(tuple, edges[:, ::-1]))
    p = v[f]
    fn = unit(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]))
    assert (fn[:, None]*n[f]).sum(2).min() > .28
    return mesh


def cheeks(b, rear, upper):
    # The old 3 by 9 paint sample spanned these entire castings.
    # Project the exposed metal as a whole so the broad diagonal between
    # fixing holes cannot introduce an artificial colour transition.
    x, y, z = b.v.T
    runs = np.concatenate([np.full(count, name) for name, count in b.runs])
    for side, sign in enumerate((-1, 1)):
        u = sign*x
        mask = ((u >= (370.20 if upper else 77.34)) & (u <= 435.01) &
                (y >= (-398.01 if upper else -621.)) & (y <= (-203. if upper else -401.1)))
        if upper:
            edge = 379.213 if rear else 404.125
            slope = 11.6/(435-edge)
            mask &= (u > edge-.01) & (abs(z+693.2+slope*(435-u)) < .004)
            u0, u1, y0, y1 = edge, 435, -398, -203
        else:
            mask &= abs(z+687.) < .001
            u0, u1, y0, y1 = 77.35, 432.8, -621., -401.2
        pick = mask[b.f].all(1) & (runs == GRAY) & (b.n[b.f, 2] > .88).all(1)
        assert pick.sum() >= (5 if upper else 9)
        ids, local = np.unique(b.f[pick], return_inverse=True)
        x0, ybase, w, h = (UPPER if upper else LOWER)[side]
        # Offset from the pilot texture by a few texels on the instructor
        # cheeks. The oxide is plain and carries no registered markings.
        pos = (u[ids]-u0)/(u1-u0)
        height = (y1-y[ids])/(y1-y0)
        t = np.c_[x0+6+2*rear+(w-12-3*rear)*pos,
                  ybase+6+2*rear+(h-12-3*rear)*height]
        b.replace(pick, (b.v[ids], b.n[ids], t, local.reshape(-1, 3)), GRAY)


def ledges(b, seat, rear):
    source = Batch(b.a, (seat+'_Panels', SHELL))
    x, y, z = source.v.T
    for side, sign in enumerate((-1, 1)):
        sel = ((abs(sign*x-435.66) < .002) | (abs(sign*x-75.6) < .002))
        sel &= (y > -402.1) & (y < -395.4) & (z > -705.1) & (z < -678.9)
        old = sel[source.f].all(1)
        assert 18 <= old.sum() <= 20
        source.keep[old] = False
        b.add('Black rubber', rail(2*rear+side))
    crown(source, (412.82, -460.2+6*rear, -680), .22, 16)
    source.end()

def crown(b, origin, depth, sides=18):
    # Retain each individual drive angle and its engraving chart.
    # The original fan interpolated from a single high centre straight
    # to eight low edge points. Use the normal of a spherical crown.
    x, y, z = origin
    p = b.v-origin
    center = np.linalg.norm(p-[0, 0, depth], axis=1) < .012
    assert center.sum() == 1
    origin = b.v[center][0]-[0, 0, depth]
    p = b.v-origin
    take = center[b.f].any(1)
    ids = np.unique(b.f[take])
    ids = ids[~center[ids]]
    assert len(ids) in (8, 10, 11)
    pole = b.v[center][0]
    old_uv = b.t[center][0]
    basis = np.linalg.lstsq(p[ids, :2], b.t[ids]-old_uv, rcond=None)[0]
    assert abs(p[ids, :2]@basis+old_uv-b.t[ids]).max() < .001
    r = np.linalg.norm(p[ids, :2], axis=1)
    assert np.ptp(r) < .001
    angle = 2*np.pi*np.arange(sides)/sides
    radial = np.c_[np.cos(angle), np.sin(angle)]
    ring = radial*r.mean()
    lip = np.c_[ring, np.full(sides, p[ids, 2].mean())]+origin
    sag = pole[2]-lip[0, 2]
    normal = unit(np.c_[2*r.mean()*sag*radial, np.full(sides, r.mean()**2-sag**2)])
    xyz = np.vstack((lip, pole))
    normals = np.vstack((normal, [0., 0., 1.]))
    tex = np.vstack((ring@basis+old_uv, old_uv))
    j = np.arange(sides)
    tri = np.c_[j, (j+1)%sides, np.full(sides, sides)]
    run = np.searchsorted(np.cumsum([count for name, count in b.runs]),
                          np.flatnonzero(take), side='right')
    assert np.ptp(run) == 0
    b.replace(take, (xyz, normals, tex, tri), int(run[0]))


def fasteners(a, seat, rear):
    # Extend treatment around the related lower row on each plate.
    panel = seat+'_Panels'
    cross = Batch(a, (panel, 'F2_hardware_Paint_PBR'))
    shift = 41*rear
    crown(cross, (-379+shift, -383, -700), 1.3, 16)
    crown(cross, (-363+shift, -384, -694.5), 1.3, 16)
    if not rear:
        crown(cross, (-327, -384, -694.5), 1.3, 16)
    cross.end()
    dials = Batch(a, (panel, 'E3_Legends_PBR'))
    for x, y, z in ([(331.61, -455.61, -687), (343.61, -379.61, -700)] if rear
                    else [(373.61, -384.61, -700), (318.61, -384.61, -700)]):
        crown(dials, (x, y, z), .48, 18)
    dials.end()

def collar(b, sheet):
    p = b.v-[-415., -432., -677.]
    r = np.linalg.norm(p[:, :2], axis=1)
    zone = ((r > 7.24) & (r < 10.81) & (p[:, 2] > -10.002) & (p[:, 2] < -.599))
    old = zone[b.f].all(1)
    runs = np.concatenate([np.full(q, name) for name, q in b.runs])
    assert old.sum() == 280
    # Keep the cast seat and seal rings exactly as delivered. The six
    # exposed courses between them now follow the same 26 meridians.
    data = ((20, 10.8, -10., 6), (26, 10.48, -7.8, 27),
            (26, 9.75, -7.32, 68), (26, 9.51, -4.45, 14),
            (26, 8.78, -3.88, 73), (26, 7.78, -3.88, 76),
            (26, 7.78, -1., 11), (20, 7.25, -.6, 48))
    yvals = [7, 12, 15, 24, 27, 31, 38, 41]
    def ring(j, sides):
        count, rad, height, angle = data[j]
        phase = np.arange(count+1)*2*np.pi/count
        ray = np.c_[np.cos(phase), np.sin(phase)]
        ray[-1] = ray[0]
        v = np.c_[rad*ray, np.full(count+1, height)]+[-415., -432., -677.]
        if j in (0, 7):
            stock = b.v[zone & (abs(p[:, 2]-height) < .001)]
            err = np.linalg.norm(v[:, None]-stock, axis=2)
            assert err.min(1).max() < .001
            v = stock[err.argmin(1)]
        angle = np.deg2rad(sides if sides is not None else angle)
        norm = np.c_[ray*np.cos(angle), np.full(count+1, np.sin(angle))]
        uv = np.c_[263+132*np.arange(count+1)/count, np.full(count+1, BOSS[1]+yvals[j])]
        return v, norm, uv
    def span(i):
        a, c = data[i][0], data[i+1][0]
        faces = band(a, c)
        u = faces >= a
        v = faces-a*u
        w = v/np.where(u, c, a)
        wrap = (np.ptp(w, axis=1)[:, None] > .5) & (w < .5)
        f = faces+u+wrap*np.where(u, c, a)
        # The annular valley and upper facing of each metal step remain
        # separate from the vertical wall beside them.
        angles = ((None, None), (None, None), (2, None),
                  (None, None), (None, 89), (2, None), (None, None))
        lower = ring(i, angles[i][0])
        upper = ring(i+1, angles[i][1])
        if i == 2:
            lower[2][:, 1] += 5
        return (*[np.vstack(q) for q in zip(lower, upper)], f)
    for name, first, last in [('Graphite', 0, 2), ('FS_13538_ORANGE_YELLOW', 2, 7)]:
        b.replace(old & (runs == name), join(*[span(i) for i in range(first, last)]), name)
    # A generated circumferential polish interrupted by local hand wear,
    # with an undisturbed crevice where the two shoulders meet.
    x, y = raster(BOSS)
    theta = 2*np.pi*(x-8)/132
    streak = .5*np.sin(theta*3)+.7*np.cos(theta*5)
    grain = field((x-8)%132, y, 1.65, 977)
    valley = bell((y-15.)/1.2)+bell((y-20.)/1.2)+.75*bell((y-31)/1.09)
    rub = bell((y-26.3)/1.56)+.71*bell((y-39.35)/1.14)
    nick = rub*smooth(-.51+.49*streak+.58*grain)
    oxide = bell((y-12.65)/1.26)
    metal = (y < 17)
    color = np.where(metal[:, :, None], [87, 82, 78], [229, 163, 21])
    rgb = color+(2*grain+2*streak+11*rub-39*valley+22*oxide)[:, :, None]
    rgb += nick[:, :, None]*[-53, 2, 93]
    rough = np.where(metal, 106, 113)-21*rub-17*oxide+3*grain+27*valley
    paint(b.a, sheet, BOSS, rgb, rough, 9+metal*184+137*nick,
          255-82*valley, .018*grain-.23*valley-.057*nick)

def release(a, sheet):
    # The pressure plate and its LG DOWN insert remain in their original
    # frame. Form the two long edges of the D around an extra shoulder on
    # each bend. Keep the flare, slide and guide completely unchanged.
    b = Batch(a, (PULL, F))
    co, si = np.cos(np.deg2rad(-14)), np.sin(np.deg2rad(-14))
    axis = np.array([[co, 0, -si], [-si, 0, -co], [0, 1, 0]])
    u, v, w = (b.v@axis.T).T
    select = (abs(abs(u)-3.71) < .001) & (w >= 6.829) & (w <= 21.621)
    pick = select[b.f].all(1)
    assert pick.sum() == 88
    old = np.unique(np.round(np.c_[v[select], w[select]], 3), axis=0)
    outside = np.array([[-16.76, 21.62], [-15.6, 16.21], [-13.9, 12.44],
                        [-11.58, 9.84], [-9.47, 8.54], [-7.1, 7.65], [-3.94, 6.83]])
    inside = np.array([[-13.72, 21.62], [-12.38, 16.96], [-10.76, 13.77],
                       [-8.51, 11.70], [-7.2, 10.94], [-5.75, 10.45], [-3.68, 10.16]])
    curves = [np.vstack([s, s[::-1]*[-1, 1]]) for s in (outside, inside)]
    assert np.max(np.linalg.norm(old[:, None]-np.vstack(curves), axis=2).min(1)) < .001
    q = len(curves[0])
    j = np.arange(q-1)
    cells = np.vstack([np.c_[j, j+q, j+q+1], np.c_[j, j+q+1, j+1]])
    x, y, _, _ = BOW
    wall, sides = [], []
    def stock_width(curve):
        # The pulled bow thickens smoothly toward the slide boss. Leave
        # the narrow blade at the stencil and preserve the guide diameter.
        return 3.71+1.05*smooth((13.-curve[:,1])/5.4)
    for index, curve in enumerate(curves):
        step = np.diff(curve, axis=0)
        length = np.r_[0., np.cumsum(np.linalg.norm(step, axis=1))]
        d = unit(step)[:, ::-1]*[1., -1.]
        n = unit(np.vstack([d[:1], d])+np.vstack([d, d[-1:]]))*(1-2*index)
        p = np.vstack([np.c_[s*stock_width(curve), curve] for s in (-1, 1)])
        normals = unit(np.vstack([np.c_[np.full(q, s), n] for s in (-.31, .31)]))
        chart = np.vstack([np.c_[x+7+46*length/length[-1], np.full(q, y+62+29*index+s)]
                           for s in (-6., 6.)])
        wall.append((p@axis, normals@axis, chart, cells[:, ::2*index-1]))
        sides.append(n)
    for sign in (-1, 1):
        profile = np.vstack(curves)
        v = np.c_[stock_width(profile)*sign, profile]
        n = np.c_[np.full(q*2, sign), .22*np.vstack(sides)]
        n[:,2]+=.19*bell((profile[:,1]-10.3)/2.1)
        n=unit(n)
        uv = [x+30, y+8]+(profile-[0., 6.83])*[1.28*sign, 2.46]
        wall.append((v@axis, n@axis, uv, cells[:, ::-sign]))
    b.replace(pick, join(*wall), 'FS_13538_ORANGE_YELLOW')
    b.end()
    x, y = raster(BOW)
    hand = smooth((y-74.)/10.)
    grain = field(x, y, 1.5, 112)
    patina = field(x, y, 9.25, 193)
    hinge = bell((abs(x-30)-22)/4.)
    polish = hand*bell((x-35)/12)+.39*bell((y-23)/5.1)
    lip = bell((abs(y-62)-6)/1.3)+.8*bell((abs(y-91)-6)/1.25)
    cast = 1.6*grain+2.1*patina-15*hinge+9*polish+5*lip
    paint(a, sheet, BOW, cast[:, :, None]+[229, 162, 21],
          117+4*grain-31*polish-21*lip, 4+14*polish+12*lip,
          253-39*hinge, .02*grain-.06*lip)

def apply(a, sheet, repack):
    stock(a, sheet)
    for rear, seat in enumerate(('Pilot','Instructor')):
        b = Batch(a, (seat+'_Panels', F))
        cheeks(b, rear, False)
        ledges(b, seat, rear)
        if not rear:
            collar(b, sheet)
        b.end()
        upper = Batch(a, (seat+'_Fittings', F))
        cheeks(upper, rear, True)
        if rear:
            for sign in (-1, 1):
                crown(upper, (358*sign, -382, -700.13), 1.87, 16)
        upper.end()
        fasteners(a, seat, rear)
    release(a, sheet)
