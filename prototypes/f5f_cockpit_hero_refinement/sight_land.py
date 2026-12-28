# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""ASG-31 legends, camera lands, indexer covers and compass light mount.

T.O. 1F-5E-1, figures 1-13, 1-58 and 1-66. Sight detail from 1F-5E-34-1-1,
figure 1-19. Local glTF mm. The folds, paint, edge radii and fits are
estimates. The original sight stops, readouts and switch travel are fixed.
"""
import numpy as np
from generate import unit
from tread import bell, field, indexed, smooth
from turning import band, insert


PILOT = ('Pilot_Fittings', 'F2_Finishes')
REAR = ('Instructor_Fittings', 'F2_Finishes')
PLATE = ('Pilot_Panels', 'E3_Legends_PBR')
BOW = ('WindscreenBow_Front', 'E3_shell_Paint_PBR')


def pixels(box):
    u, v, right, bottom = box
    j, i = np.mgrid[v:bottom, u:right]+.5
    return i, j


def coat(a, sheet, box, paint, rough, ao, height, density, stock=None):
    # Keep each original stroke and its antialiasing, including the relief
    # next to the ink. All layers stay on the installed indexed palettes.
    dy, dx = np.gradient(height)
    n = np.dstack([-dx*density, dy*density, np.ones_like(dx)])
    n = 127.5+127.5*n/np.linalg.norm(n, axis=2, keepdims=True)
    orm = np.stack(np.broadcast_arrays(ao, rough, 4), axis=2)
    if stock is not None:
        old = np.asarray(sheet(a, 14).crop(box).convert('RGB'))
        strokes = ~np.isin(old[:, :, 0], stock)
    for layer, values in ((12, n), (13, orm), (14, paint)):
        pic = sheet(a, layer)
        values = np.rint(values).clip(0, 255).astype('uint8')
        if stock is not None:
            before = np.asarray(pic.crop(box).convert('RGB'))
            keep = strokes
            if layer == 12:
                keep = keep | (before[:, :, :2] != 128).any(2)
            values[keep] = before[keep]
        indexed(pic, values, *box[:2])


def magazine(a, sheet):
    # The aperture and prism are bored along the optical axis. Work in
    # that projection, but take height gradients on the sloping face.
    box = (691, 1762, 872, 2048)
    i, j = pixels(box)
    x, y = (i-781.5)/6, (1905-j)/(6*np.hypot(1, 1.27))
    edge = 13.67-np.hypot(x, y)
    bore = np.hypot(x, y+4.35)-3.77
    land = np.minimum(edge, bore)
    lip = bell((land-.31)/.17)
    turn = bell((bore-.86)/.14)
    seat = bell((bore-.08)/.24)
    grain = field(x, y, 1.12, 119)*smooth((land+.7)/1.4)
    touch = smooth(.5+.35*field(x, y, 2.3, 120))
    wear = lip*(.55+.70*touch)
    shade = 34+1.45*grain+20*wear-13*seat-9*turn
    rough = 4*np.rint((156+2.1*grain-39*wear+11*turn)/4)
    cut = .052*lip-.055*turn-.056*seat
    coat(a, sheet, box, shade[:, :, None]+[0, 2, 4], rough, 255-58*seat-25*turn,
         cut, 6, (22, 57))

    # Small separate LOAD/LOCK plate. A fine broken edge and a rounded
    # shoulder stop short of the screen print, especially at the D and K.
    box = (1909, 685, 2048, 791)
    i, j = pixels(box)
    x, y = (i-1978.5)/6, (738-j)/6
    u, v = abs(x)-9.95, abs(y)-7.2
    d = .8-np.hypot(np.maximum(0, u), np.maximum(0, v))-np.minimum(0, np.maximum(u, v))
    grain = field(x, y, .73, 121)
    rim = bell((d-.35)/.18)
    gap = smooth(1-d/.34)
    rub = bell((x-9)/2.5)*bell(y/5)
    shade = 53+1.9*grain+3*rub+20*rim-30*gap
    coat(a, sheet, box, shade[:, :, None]+[0, 1, 2], 148-17*rub-25*rim,
         255-65*gap, .039*rim-.078*gap, 6, (38,))

    # Hand contact on the two slopes. The ruled well is darker inside
    # than on the raised cheek. Preserve both line centres and the slot.
    box = (395, 1523, 597, 1613)
    i, j = pixels(box)
    x, y = (i-496)/4, (1568-j)/4
    grain = field(x, y, .76, 122)
    rim = bell((abs(x)-23.5)/.41)
    low = bell((abs(x)-3.5)/2.5)+bell((abs(y)-9.6)/.71)
    wipe = bell((abs(x)-8)/4.7)*bell((y+1.4)/5.9)
    shade = 47+1.75*grain+17*rim-15*low+7*wipe
    coat(a, sheet, box, shade[:, :, None]+[0, 2, 5], 150-30*wipe-24*rim+9*low,
         255-66*low, .057*rim-.045*low, 4, (55,))


# Centre lines in a six by eight stroke grid. Match the clipped bowls
# of the adjacent A/A legends, without moving or retracing any of them.
LETTERS = {
    'G': (((6, 6.6), (4.6, 8), (1.5, 8), (0, 6.5), (0, 1.5), (1.5, 0),
           (6, 0), (6, 3.5), (3.5, 3.5)),),
    'U': (((0, 8), (0, 1.6), (1.6, 0), (4.4, 0), (6, 1.6), (6, 8)),),
    'N': (((0, 0), (0, 8), (6, 0), (6, 8)),),
    'S': (((6, 6.9), (4.9, 8), (1.2, 8), (0, 6.8), (0, 5.3), (1.2, 4),
           (4.8, 4), (6, 2.8), (6, 1.2), (4.8, 0), (1.2, 0), (0, 1.2)),),
    'B': (((0, 0), (0, 8), (4.6, 8), (6, 6.7), (6, 5.25), (4.6, 4), (0, 4)),
          ((4.6, 4), (6, 2.7), (6, 1.3), (4.6, 0), (0, 0))),
    'R': (((0, 0), (0, 8), (4.6, 8), (6, 6.7), (6, 5.25), (4.6, 4), (0, 4)),
          ((3, 4), (6, 0))),
    'T': (((0, 8), (6, 8)), ((3, 8), (3, 0))),
}


def legends(a, sheet, guns):
    # The E3 spare strip is [806,1052) x [1245,1349), gutters included.
    if guns:
        box = (806, 1245, 907, 1349)
        origin = [-31.10, -128.45]
        corner = [813, 1253]
        step = 6.
        outline = [[-31.10, -133.68], [-19.28, -133.68], [-19.28, -138.54],
                   [-16.55, -138.54], [-16.55, -128.45], [-31.10, -128.45]]
        faces = [[0, 1, 5], [1, 4, 5], [1, 2, 4], [2, 3, 4]]
    else:
        box = (907, 1245, 999, 1349)
        origin = [3.96, -143.1]
        corner = [914, 1255]
        step = 4.55
        outline = [[10.54, -160.95], [21.1, -160.95], [21.1, -143.1],
                   [3.96, -143.1], [3.96, -148.7], [10.54, -154.7]]
        faces = [[0, 1, 2], [0, 2, 5], [2, 4, 5], [2, 3, 4]]
    i, j = pixels(box)
    x = (i-corner[0])/step+origin[0]
    y = (corner[1]-j)/step+origin[1]
    ink = np.zeros_like(x)

    def stroke(path, width):
        for (u, v), (s, t) in zip(path, path[1:]):
            dx, dy = s-u, t-v
            p = np.clip(((x-u)*dx+(y-v)*dy)/(dx*dx+dy*dy), 0, 1)
            d = np.hypot(x-u-p*dx, y-v-p*dy)
            np.maximum(ink, np.clip(.5+step*(width*.5-d), 0, 1), out=ink)

    def word(name, cx, cy):
        for k, char in enumerate(name):
            center = cx+2.7*(k-.5*(len(name)-1))
            for path in LETTERS[char]:
                stroke((np.array(path)-[3, 4])*[.304, .342]+[center, cy], .392)

    if guns:
        word('GUNS', -24.63, -131.84)
        stroke([(-30.86, -132.49), (-30.28, -132.49)], .42)
        stroke([(-18.96, -131.83), (-17.58, -131.83),
                (-17.58, -136.56), (-18.96, -136.56)], .41)
    else:
        word('BRT', 16.31, -158.1)
        theta = np.deg2rad(np.linspace(21, 69, 15))
        trail = 13.7*np.c_[np.sin(theta), np.cos(theta)]+[0, -158]
        stroke(trail, .53)
        # Taper in the clockwise tangent direction.
        u, v = (x-trail[-1, 0]), (y-trail[-1, 1])
        across = abs(u*np.sin(theta[-1])+v*np.cos(theta[-1]))
        along = u*np.cos(theta[-1])-v*np.sin(theta[-1])
        head = np.minimum(along+1.22, .39*(1.34-along)-across)
        np.maximum(ink, np.clip(.5+step*head, 0, 1), out=ink)
    paint = [38, 40, 43]+ink[:, :, None]*[198, 195, 185]
    coat(a, sheet, box, paint, 148-5*ink, 255, -.14*ink, step)
    uv = (np.array(outline)-origin)*[step, -step]+corner
    vertices = np.c_[outline, np.full(6, -630.88)]
    return vertices, np.tile([0, 0, 1], (6, 1)), uv, np.array(faces)


def counter(a, sheet, plane, n, f):
    # Paint the full fixed bed and the inset FILM/FT label on the same
    # stock. The NO FILM shutter still covers both through its full stroke.
    box = (999, 1245, 1052, 1349)
    i, j = pixels(box)
    x, y = 67+(j-1297)/1.6, -79.7+(i-1025.5)/1.6
    reveal = bell((abs(y+85.1)-5.20)/.7)+bell((abs(x-67)-24.8)/1.1)
    gap = smooth((x-71.9)/.8)*smooth((87-x)/1.3)
    shade = 19-6*gap-5*reveal
    coat(a, sheet, box, shade[:, :, None]+[0, 2, 5], 148+12*gap,
         255-55*reveal-18*gap, -.08*reveal, 1.6)
    xy = plane[:, :2]-[67, -79.7]
    return plane, n, xy[:, ::-1]*1.6+[1025.5, 1297], f


def wheels(a):
    # Two halves of a circular drum, sharing one normal stream. Use the
    # circle through the three existing axial samples to shade the join.
    for i in range(2):
        key = (f'Dial_Film_{i}', 'E3_Legends_PBR')
        v, n, t, f = a.unpack(key)
        half = v[:, 1].max()
        sag = np.ptp(v[:, 2])
        assert abs(half-3.59)<.001 and abs(sag-.17)<.001
        r = (half*half+sag*sag)/(2*sag)
        y = v[:, 1]/r
        a.put(key, v, np.c_[np.zeros_like(y), y, np.sqrt(1-y*y)], t, f)


def rim():
    # Narrow turned-under edge of the readout. Its high point stays
    # behind the travelling flag, with a return clear of the rollers.
    sign = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])

    def loop(w, h, z):
        return np.c_[sign*[w, h]+[79.4, -85.1], np.full(4, z)]

    outside = loop(7.06, 4.68, -560.25)
    crown = loop(6.40, 4.22, -559.8)
    inside = loop(6.02, 3.89, -560.25)
    v = np.vstack([outside, crown, crown, inside])
    n = unit(np.c_[np.vstack([.5*sign, .2*sign, -.54*sign, -1.33*sign]), np.ones(16)])
    uv = np.vstack([[1976, 16]+sign*q for q in (9, 6)]+[[1552, 16]+sign*q for q in (9, 6)])
    return v, n, uv, np.vstack([band(4, 4), band(4, 4)+8])


def leaders():
    # Follow the flat plate, then the .35 mm return to the ruled slopes.
    # The last two corners land on the existing rule on either side.
    rows = []
    normals = []
    for sign in (-1, 1):
        for x, h, z, nx in ((-27.14, 4.26, -557.84, 0), (-26.27, 4.26, -557.84, 0),
                            (-25., 3.15, -557.89, .15), (-23.8, 3.15, -558.35, .37)):
            for side in (-1, 1):
                rows.append([x, -74.6+sign*h+side*.31, z])
                normals.append([nx, 0, 1])
    v = np.array(rows)
    uv = (v[:, :2]+[25.5, 74.6])*[4, -2]+[1491, 16]
    quads = np.array([[0, 2, 3], [0, 3, 1]])
    return v, unit(np.array(normals)), uv, np.vstack([quads+i for i in (0, 2, 4, 8, 10, 12)])


def index_cover(v, n, t, f, rear):
    # Extend the existing oxide and lower seating around both blind
    # ends. Stay inside the first side of each cover seam.
    if rear:
        center, tile, scale = [0, -60, -692], [1062, 645], [-2.3, -1.8]
    else:
        center, tile, scale = [-102.7, -14.5, -642.48], [1948, 100], [-1.31, -1.84]
    x, y, z = (v-center).T
    on = (abs(x)<10.5)&(abs(y)<33.1)&(abs(z)<.001)&(n[:, 2]<-.999)
    assert on.sum()==8 and on[f].any(1).sum()==on[f].all(1).sum()==6
    t[on] = np.c_[x[on], y[on]]*scale+tile


def panel(a, sheet):
    v, n, t, f = a.unpack(PILOT)
    x, y, z = v.T
    bed = ((abs(x-67)<26.51)&(abs(y+79.7)<12.11)&(abs(z+560.25)<.001))[f].all(1)
    face = ((abs(x)<67)&(abs(y+149.5)<43.1)&(abs(z+631)<.001))[f].all(1)
    assert bed.sum()==2 and face.sum()==6

    def transfer(mask):
        ids, new = np.unique(f[mask], return_inverse=True)
        return v[ids], n[ids], new.reshape(-1, 3)

    # Keep the ASG casting on its physical fitting. The selector and
    # dimmer spindles seat against that plane. Use matching unlit paint
    # under the separate GUNS and BRT markings, preserving all six faces.
    guns = legends(a, sheet, True)
    bright = legends(a, sheet, False)
    stock = counter(a, sheet, *transfer(bed))
    p, normal, tris = transfer(face)
    from patina import vacant
    vacant(a, 'F2_Finishes', 128, 856, 144, 96)
    for layer, color in [(29,(38,40,43)),(28,(255,148,4)),(30,(128,128,255))]:
        sheet(a, layer).paste(color, (128,856,272,952))
    uv = (p[:, :2]+[0, 149.5])*[.80, -.80]+[200, 904]
    empty = np.zeros(len(a.unpack(PLATE)[3]), dtype=bool)
    label = 'F-2 sight backlit artwork'
    insert(a, PLATE, [('F-2 mechanical inscriptions', empty, stock),
                      (label, empty, guns), (label, empty, bright)])

    def covers(v, t, f):
        index_cover(v, n, t, f, False)

    # Keep the two new magazine lines independently identifiable from
    # the original white inlays. They fold over the edge of the recess.
    label = 'ASG-31 magazine witness lines'
    a.parts[PILOT]['extras']['source_runs'].append([label, 0])
    insert(a, PILOT, [('Instrument well', bed, rim()),
                      ('CAST_GRIP_WRINKLE_BLACK', face, (p, normal, uv, tris)),
                      (label, np.zeros_like(face), leaders())], covers)
    v, n, t, f = a.unpack(REAR)
    index_cover(v, n, t, f, True)
    a.put(REAR, v, n, t, f)


def socket(outer, pivot):
    # Replace the sealed fan with a rolled sleeve and a dark conical
    # seat. The seat reaches the swivel centre and drops faster than
    # the underside of the stem at either end of travel.
    x, y, z = (outer-pivot).T
    outer = outer[np.argsort(np.arctan2(y, x))]
    radial = unit((outer-pivot)*[1, 1, 0])
    crown = pivot+3.61*radial+[0, 0, .32]
    throat = pivot+2.32*radial-[0, 0, 1.8]
    v = np.vstack([outer, crown, crown, throat, throat, pivot])
    up = np.array([0, 0, 1])
    n = unit(np.vstack([up+.39*radial, up-.27*radial, .97*up-.69*radial,
                        .43*up-radial, up+.77*radial, up]))
    uv = (v-pivot)[:, :2]*[13, -13]+[896, 128]
    uv[48:, 0] -= 256
    i = np.arange(12)
    f = np.vstack([band(12, 12), band(12, 12)+24,
                   np.c_[48+i, 48+(i+1)%12, np.full(12, 60)]])
    return v, n, uv, f


def cheek():
    # The lower return passes under the right fixing, clear of the bowl.
    # Keep the flat against the hanger and the full footprint of the light
    # plate. Develop the small paint radius along the ten edge segments.
    xy = np.array([[157.2, 78.95], [155.15, 76.38], [155.15, 55.05],
                   [151.3, 48.15], [142.4, 39.95], [150.5, 29.8],
                   [190.4, 66.6], [190.75, 81.2], [166, 109.405], [157.2, 113.047]])
    delta = np.roll(xy, -1, axis=0)-xy
    out = unit(delta[:, ::-1]*[1, -1])
    prev = np.roll(out, 1, axis=0)
    mitre = (prev+out)/(1+(prev*out).sum(1, keepdims=True))
    back = np.c_[xy, np.full(10, -559.)]
    edge = np.c_[xy, np.full(10, -555.34)]
    front = np.c_[xy-.38*mitre, np.full(10, -555.)]
    v = [back, front]
    n = [np.tile([0, 0, k], (10, 1)) for k in (-1, 1)]
    uv = [(p[:, :2]-[167, 71])*[3, -2.6]+128 for p in v]
    fan = (np.c_[np.zeros(8, int), np.arange(1, 9), np.arange(2, 10)]+7)%10
    f = [fan[:, ::-1], fan+10]
    length = np.r_[0, np.cumsum(np.linalg.norm(delta, axis=1))]
    for i, direction in enumerate(out):
        pair = [i, (i+1)%10]
        v.append(np.vstack([p[pair] for p in (back, edge, front)]))
        r = .91*direction+.09*mitre[pair]
        n.append(unit(np.vstack([np.c_[r, [-.12]*2], np.c_[r, [.31]*2],
                                 np.c_[.23*r, [1.]*2]])))
        u = 18+220*length[i:i+2]/length[-1]
        uv.append(np.c_[np.tile(u, 3), np.repeat([143, 130, 128], 2)])
        f.append(20+6*i+np.array([[0, 1, 2], [1, 3, 2], [2, 3, 4], [3, 5, 4]]))
    return tuple(map(np.vstack, (v, n, uv, f)))


def compass(a, repack):
    v, n, t, f = a.unpack(BOW)
    x, y, z = v.T
    pivot = 1000*np.array(next(node['translation'] for node in a.doc['nodes']
                               if node['name']=='CompassLight_Front'))
    r = np.hypot(x-pivot[0], y-pivot[1])
    top = ((abs(r-5.955)<.002)&(abs(z+548.8)<.001))[f].all(1)
    outer = np.unique(v[f[top].ravel()], axis=0)
    tab = np.array([[157.2, 79.8], [159.3, 58.95], [173.9, 58.95], [176.75, 61.8],
                    [176.75, 88.4], [173.9, 91.25], [159.3, 91.25], [157.2, 91.25]])
    profile = (np.abs(v[:, None, :2]-tab).max(2)<.001).any(1)
    mount = (profile&((abs(z+558)<.001)|(abs(z+555)<.001)))[f].all(1)
    assert len(outer)==12 and top.sum()==10 and mount.sum()==22

    # Seat the same lower screw through the new thickness on its own
    # axis, level with the upper one. Leave the instrument flange in place.
    screw = (np.hypot(x-149.2, y-39)<3.741)&(abs(z+558.89)<.111)
    assert screw.sum()==9 and screw[f].all(1).sum()==screw[f].any(1).sum()==8
    v[screw, 2] += 4
    p, m, s, tris = cheek()
    q, normal, uv, faces = socket(outer, pivot)
    extra = np.vstack([tris, faces+len(p)])+len(v)
    name, = [row[0] for row in a.parts[BOW]['extras']['source_runs']]
    repack(a, BOW, np.vstack([v, p, q]), np.vstack([n, m, normal]), np.vstack([t, s, uv]),
           f, ~(top|mount), (name, extra))


def apply(a, sheet, repack):
    magazine(a, sheet)
    panel(a, sheet)
    wheels(a)
    compass(a, repack)
