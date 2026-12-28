# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Northrop pan, folded kit keeper and forward brace returns, local glTF mm.

Fig 1-70 gives the lower lap, fastened flange and folded calfguard.
Owner 32, 34 and 35 give the exposed edge below the Nomex. The die radii,
fastener pitch, short visible keeper and wear are estimates. Neither the
loaded cushion nor the handgrip-driven legbrace profile moves here.
"""
import numpy as np

from generate import unit
from quadrants import Batch, join
from tread import bell, field, indexed, smooth

SEAT = 'Northrop_Albedo_PBR'
# Independent shoulder wear. The stamped fastener courses share the
# two high-density metal strips between overlaid Northrop swatches.
LOBE = [(170+512*i, 504+54*j, 172, 54) for i in range(2) for j in range(2)]
PRESS = (1450, 770, 84, 272)
HINGE = (1538, 770, 84, 270)
NOSE = [(520+60*i, 1586, 60, 142) for i in range(2)] + [
        (1114+198*i, 1015, 134, 60) for i in range(2)]
SHOE = [(8+68*i, 1568, 68, 160) for i in range(2)]
RETURN = (1334, 1352, 214, 54)
BAND = (1024, 1352, 204, 64)
TAB = (255, 1050, 34, 92)
# Inset and height referenced to the original tilted kit. The shoulder
# between the paint and composite is a single return, without stacked caps.
SECTION = np.array([(0., -62.), (-2.7, -59.1), (-3., -44.9), (-1.8, -42.5),
                    (.35, -42.), (0., -30.), (1.9, -27.)])
SHOE_LINE = np.array([[-11., -189], [0, -193], [38, -193],
                      [53, -188], [62, -180], [64, -177]])
NOSE_LINE = np.array([[-59., -269], [-47, -303], [-20, -328], [13, -338],
                      [66, -338], [84, -326], [89, -312]])


def arc(q):
    return np.r_[0., np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]


def panel(p, n, uv):
    rows, count = p.shape[:2]
    j = np.arange(rows*count).reshape(rows, count)[:-1, :-1].ravel()
    f = np.vstack((np.c_[j, j+1, j+1+count], np.c_[j, j+1+count, j+count]))
    return p.reshape(-1, 3), n.reshape(-1, 3), uv.reshape(-1, 2), f


def caps(v, rise, pan):
    # Split the U at both inside tangencies. Fan the two toes separately
    # so that no diagonal bridges the notch, even on the smallest inset.
    if pan:
        end = 8
        toe = [(0, i, i+1) for i in range(1, 6)]+[(21, 0, 6), (21, 6, 7), (21, 7, 8)]
    else:
        end = 3
        toe = [(0, 1, 2), (0, 2, 3), (11, 0, 3)]
    step = end*2+2
    centre = [end, end+1, step, step+1, step+2, step+3]
    mirror = np.r_[np.arange(step)[::-1], np.arange(step, step+4)[::-1]]
    f = np.vstack((toe, mirror[np.array(toe)[:, ::-1]],
                   [(end, i, j) for i, j in zip(centre[1:-1], centre[2:])]))
    result = []
    for row, sign in ((v[0], -1), (v[-1], 1)):
        n = np.tile(unit(np.array([0., sign, rise*sign])), (len(row), 1))
        # Original shared unmarked swatches. Preserve an affine floor
        # projection across the complete caps, including the two heels.
        origin = 1792 if pan and sign < 0 else 1280
        t = [origin, 512]+(row[:, [0, 2]]+[0., 126])*1.15
        result.append((row, n, t, f[:, ::sign]))
    return result


def outline():
    # The same plan radii as ejection_seat.pan_outline(2). The back corners
    # terminate at the original rail stations. Coordinates are x, forward.
    stations = [(162, 287, 27, 0), (111, 290, 24, 90), (70, 238, 17, 0),
                (-70, 238, 17, -90), (-111, 290, 24, 0), (-162, 287, 27, 90),
                (-156, 19, 33, 180), (156, 19, 33, 270)]
    shape, normals = [], []
    for i, (x, z, radius, angle) in enumerate(stations):
        side = -1 if i in (2, 3) else 1
        theta = np.deg2rad(angle+side*np.linspace(0., 90., 3 if i < 6 else 2))
        radial = np.c_[np.cos(theta), np.sin(theta)]
        shape.extend([x, z]+radius*radial)
        normals.extend(radial*side)
    return np.array(shape), np.array(normals)


def bucket(rear):
    shape, out = outline()
    d, h = SECTION.T
    x, z = (shape[None, :, :]-d[:, None, None]*out).transpose(2, 0, 1)
    v = np.stack((x, h[:, None]+.039*(z-40.), -z), axis=2)
    pieces = caps(v, .039, True)
    for rows, theta in ((slice(0, 5), [-90, -7, 4, 61, 90]),
                        (slice(4, 7), [-4, 9, 90])):
        r = np.deg2rad(theta)[:, None]
        nx = np.cos(r)*out[:, 0]
        ny = np.sin(r)+0.*nx
        nz = -np.cos(r)*out[:, 1]+.039*ny
        normals = unit(np.stack((nx, ny, nz), axis=2))
        for i, ids in enumerate((range(6), range(12, 18), range(5, 13), [17, 18, 19, 20, 21, 0])):
            # The shoulder profile wraps through both inner corners and
            # round the back. The unmarked intervals share one paint strip.
            x0, y0, w, length = LOBE[2*rear+1-i] if i < 2 else RETURN
            run = arc(shape[ids])
            if i == 1:
                run = run[-1]-run
            u = x0+5+(w-10)*run/(run[0] if i == 1 else run[-1])
            t = y0+4+(length-8)*arc(SECTION)/arc(SECTION)[-1]
            uv = np.stack(np.meshgrid(u, t[rows]), axis=2)
            p, n = v[rows][:, ids], normals[:, ids]
            def course(section):
                if i != 3:
                    pieces.append(panel(p[section], n[section], uv[section]))
                    return
                # One separate projection per side and rear wall. Even
                # the shortest corner follows the physical direction.
                for j in range(len(ids)-1):
                    seg = slice(j, j+2)
                    chart = uv[section, seg].copy()
                    chart[:, :, 0] = x0+np.array([5., w-5.])
                    pieces.append(panel(p[section, seg], n[section, seg], chart))

            if rows.start == 0:
                # Three fasteners on the straight, one on each tangent.
                # Give each 45 degree bend the centre of the same die.
                # All cuts fall on existing rails and clear the seats.
                course(slice(None, 2))
                course(slice(2, None))
                for j in range(len(ids)-1):
                    pair = slice(j, j+2)
                    face = p[1:3, pair]
                    width = np.linalg.norm(face[:, 1]-face[:, 0], axis=1).mean()
                    length = arc(SECTION)[2]-arc(SECTION)[1]
                    u = PRESS[0]+42.+np.array([-2.5, 2.5])*length
                    w = PRESS[1]+136.+np.array([-2.5, 2.5])*width
                    if i >= 2:
                        # Continue between two domes past both tangents.
                        w = PRESS[1]+np.array([157., 200.])
                    chart = np.stack(np.meshgrid(u, w, indexing='ij'), axis=2)
                    if width > 72.:
                        # Unmarked longer spans have their own blank die.
                        u = BAND[0]+np.array([5., BAND[2]-5.])
                        w = BAND[1]+np.array([4., BAND[3]-4.])
                        chart = np.stack(np.meshgrid(u, w), axis=2)
                    pieces.append(panel(face, n[1:3, pair], chart))
            else:
                course(slice(None))
    return join(*pieces)


def support():
    # Preserve the horizontal mating lands under the rails and the rear
    # foot. Turn the exposed forward edges under the folded guard.
    edge = np.array([[194., 246], [165, 282], [104, 282], [96, 214]])
    outline = np.vstack((edge, edge[::-1]*[-1, 1],
                         [-194., -69], [-174., -92], [174., -92], [194., -69]))
    tangent = unit(np.roll(outline, -1, axis=0)-outline)
    out = tangent[:, ::-1]*[1., -1.]
    corners = out+np.roll(out, 1, axis=0)
    offset = corners/(corners*out).sum(1)[:, None]
    shape = np.tile(outline, (4, 1, 1))
    shape[0, :8] -= 3.2*offset[:8]
    shape[-1] -= 4.*offset
    height = np.array([-72., -68.7, -52., -48.])
    v = np.stack([shape[:, :, 0], height[:, None]+np.zeros(shape.shape[:2]),
                  -shape[:, :, 1]], axis=2)
    pieces = caps(v, 0., False)
    for i in range(12):
        ids = [i, (i+1) % 12]
        p = v[:, ids]
        n = np.tile([out[i, 0], 0., -out[i, 1]], (4, 2, 1))
        if i < 7:
            n[0] = (0., -1., 0.)
        n[3] = (0., 1., 0.)
        if i in (1, 5):
            # Four texels per mm between the two short returns.
            u = np.interp(p[:, :, 1], height, [5., 9., 75.8, 79.])
            uv = np.dstack([HINGE[0]+u, HINGE[1]+136.+4.*(abs(p[:, :, 0])-134.5)])
        else:
            u = (p[:, :, 0]*tangent[i, 0]-p[:, :, 2]*tangent[i, 1])
            uv = np.dstack((1280+u-u.mean(), 512.-p[:, :, 1]))
        pieces.append(panel(p, n, uv))
    return join(*pieces)


def keeper():
    # A short doubled-over end coming out from under the cushion at
    # the notch. The small metal shoe turns it back into the folded kit.
    # Points are forward reach from the centre wall and local height.
    section = np.array([[-4., -27.8], [-.8, -27.45], [1.5, -29.5], [2.1, -40.8],
                        [4.15, -45.5], [4.2, -48.8], [5.6, -49.5], [5.5, -57.7],
                        [3.9, -59.3], [1.8, -60.1], [-2., -60.1]])
    x0, y0, w, length = TAB
    # Clockwise viewed from +x. Each side is flat and separately mapped.
    h = section[:, 1]
    front = 221.+section[:, 0]
    yz = np.c_[h+.039*(front-40), -front]
    v = np.stack([np.c_[np.full(len(yz), i), yz] for i in (-12.5, 12.5)], axis=1)
    path = np.r_[np.arange(len(yz)), 0]
    run = arc(section)
    pieces = []
    for i in range(len(yz)):
        p = v[path[i:i+2]]
        dy, dz = p[1, 0, 1:]-p[0, 0, 1:]
        n = np.tile(unit(np.array([0., -dz, dy])), (2, 2, 1))
        u = x0+17.+p[:, :, 0]
        if i == len(yz)-1:
            uv = np.dstack((1280.+p[:, :, 0], 512.+p[:, :, 1]))
        else:
            uv = np.dstack((u, y0+5.+run[i:i+2, None]*1.80+u*0.))
        pieces.append(panel(p, n, uv))
    # From the buried, lower corner the keeper toe is convex. Split the
    # hook at its middle shoulder so that the rebate remains a real step.
    end = np.array([(10, i, i+1) for i in range(5)] +
                   [(10, 5, 9), (5, 6, 7), (5, 7, 8), (5, 8, 9)])
    for i in (0, 1):
        n = np.tile([2*i-1., 0., 0.], (len(yz), 1))
        uv = np.c_[x0+16.+section[:, 0], y0+3.+(-27-h)*2.]
        pieces.append((v[:, i], n, uv, end[:, ::(1-2*i)]))
    return join(*pieces)


def facing(b, side, line, box, moving):
    # Work in the shoe's own pivot coordinates. Only replace the UVs on
    # the forward extrusion and its eased edge. Preserve all other corners.
    x, h, z = b.v.T
    width = side*x
    near = ((width >= (212.99 if moving else 189.99)) & (width < (253.85 if moving else 250.01))
            & (h > line[:, 0].min()-4.) & (h < line[:, 0].max()+4.)
            & (z < line[:, 1].max()+4.))
    ids = np.flatnonzero(near)
    d = np.linalg.norm(b.v[ids, None, 1:]-line, axis=2)
    meet = np.zeros(len(b.v), bool)
    meet[ids] = d.min(1) < (1.58 if moving else 3.7)
    high = width[b.f].max(1)
    low = width[b.f].min(1)
    if moving:
        mask = meet[b.f].all(1) & (low < 253.8)
    else:
        mask = meet[b.f].all(1) & (low < 249.9) & (high > 246.)
    assert mask.sum() == (18 if moving else 24), (b.key, side, mask.sum())
    ids, indices = np.unique(b.f[mask], return_inverse=True)
    s = np.linalg.norm(b.v[ids, None, 1:]-line, axis=2).argmin(1)
    x0, y0, w, length = box
    u = (width[ids]-213.)/40.84 if moving else (width[ids]-190.)/60.
    v = arc(line)[s]/arc(line)[-1]
    if w > length:
        u, v = v, 1.-u
    uv = np.c_[x0+5+(w-10)*u, y0+5+(length-10)*v]
    b.replace(mask, (b.v[ids], b.n[ids], uv, indices.reshape(-1, 3)), 0)


def cradle(b, rear):
    x, y, z = b.v.T
    height = y+.039*(z+40.)
    base = np.isclose(y[:, None], [-72, -52, -48], atol=.001).any(1)
    base &= (abs(x) < 194.01) & (z >= -282.01) & (z < 92.01)
    kit = np.isclose(height[:, None], [-62, -58, -45, -42, -38, -30, -27], atol=.001).any(1)
    kit &= (abs(x) < 192.01) & (z > -317.01) & (z < 17.01)
    bed = base[b.f].all(1)
    stack = kit[b.f].all(1)
    assert 44 <= bed.sum() <= 68 and 204 <= stack.sum() <= 248, (b.key, bed.sum(), stack.sum())
    b.replace(bed, support(), 0)
    b.replace(stack, bucket(rear), 0)
    b.add(0, keeper())
    for j, side in enumerate((-1, 1)):
        facing(b, side, NOSE_LINE, NOSE[2*rear+j], False)


def paint(a, sheet, box, colour, height, occ, rough, metal):
    # All three native indexed maps use the same physical projection.
    x, y, w, h = box
    dv, du = np.gradient(height)
    normal = unit(np.dstack((-du, dv, np.ones_like(du))))
    if box in LOBE+[RETURN]:
        # Flat boundary where the higher density strip takes over.
        cuts = 4.+(h-8)*arc(SECTION)[1:3]/arc(SECTION)[-1]
        boundary = abs(np.arange(h)[:, None]+.5-cuts).min(1) < 1.02
        normal[boundary] = (0., 0., 1.)
    orm = np.dstack(np.broadcast_arrays(occ, rough, metal))
    for layer, data in ((9, 128+127*normal), (10, orm), (11, colour)):
        assert data.shape == (h, w, 3)
        indexed(sheet(a, layer), np.clip(data.round(), 0, 255).astype('uint8'), x, y)


def coords(box):
    y, x = np.indices(box[2:][::-1])
    return x+.5, y+.5


def head(radius, r):
    seat = bell((radius-r)/.57)
    dome = np.maximum(0., 1.-(radius/r)**2)
    edge = bell((radius-r-.78)/.43)
    return dome, seat, edge


def rivet(radius, r):
    # A low pressed crown and a narrow undercut. The original five-texel
    # head could not separate the outside lip from the seating groove.
    dome = smooth((r-.08-radius)/.48)*np.maximum(0., 1.-.48*(radius/r)**2)
    return dome, bell((radius-r)/.32), bell((radius-r-.5)/.25)


def lip(a, sheet, box, seed):
    x, y = coords(box)
    end = arc(outline()[0][:6])[-1]
    s = (x-5)*end/(box[2]-10)
    scale = (box[3]-8)/arc(SECTION)[-1]
    d = arc(SECTION)[4]-(y-4)/scale
    if box == PRESS:
        scale = 5.
        s = (y-136.)/scale
        d = arc(SECTION)[4]-arc(SECTION)[1:3].mean()-(x-42.)/scale
    elif box == BAND:
        scale = (box[3]-8)/(arc(SECTION)[2]-arc(SECTION)[1])
        d = arc(SECTION)[4]-arc(SECTION)[1]-(y-4.)/scale
    # Lower rolled heel, raised fixing strip, rolled silver-grey shoulder
    # and the tucked boot-green kit edge above. Fade all handling before
    # the seam with the neutral inside return.
    cut = smooth((d+.62)/1.24)
    roll = bell((d-2.76)/1.18)*smooth((4.86-d)/1.35)
    seam = bell((d-.25)/.97)
    step = bell((d-7.13)/.46)
    heel = bell((d-21.8)/1.1)
    band = smooth((d-7.1)/.92)*smooth((17.82-d)/1.12)
    welt = bell((d+4.3)/.88)
    tuck = bell((d+14.9)/2.8)
    wear = stud = hole = ring = 0.
    if box == PRESS:
        ds = s-17.*np.clip(np.rint(s/17.), -1., 1.)
        stud, hole, ring = rivet(np.hypot(ds, d-12.55), 2.16)
    elif box not in (RETURN, BAND):
        rng = field(s, d, 2.4, 305+seed)
        sweep = field(s, d, 9., 740+seed)
        drift = (15., -18., -8., 6.)[seed]
        track = bell((s-68.-drift)/30.)*bell((d-3.8-.07*(s-69.))/3.)
        wear = smooth(track*(1.14+.42*rng+.24*sweep))*roll*smooth(np.minimum(s, end-s)/14.)
    metal = 18.+7.*band+129.*stud+55.*ring+135.*wear+41.*roll
    rough = 178.-22.*cut-23.*roll-12.*band+8.*hole-54.*stud-33.*wear
    occ = 255.-62.*seam-85.*hole-25.*step-37.*tuck-29.*welt
    height = (.65*band+.68*roll-.3*seam-.19*step+.41*stud-.16*hole
              +.073*ring+.25*heel-.17*welt-.28*tuck)
    finish = (3.*band+12.*roll+25.*wear-27.*seam-24.*step-8.*heel
              -13.*welt-11.*tuck+34.*stud-47.*hole+12.*ring)
    colour = ([47., 61., 55.]+cut[:, :, None]*[44., 36., 47.]
              +finish[:, :, None])
    paint(a, sheet, box, colour, scale*height, occ, rough, metal)


def hinge(a, sheet):
    x, y = coords(HINGE)
    s, h = (y-136.)/4., (x-9.)/4.-8.7
    # Short folded piano hinge on the guard face. The two end fixings
    # lie on the parallel land between bends, not on the top return.
    roll = bell((h-3.9)/2.26)
    leaf = smooth((h+8.)/1.3)*smooth((2.-h)/1.2)
    tail = bell((h+7.72)/.74)
    pitch = s-12.2*np.clip(np.rint(s/12.2), -2, 2)
    gap = bell(pitch/.36)*roll
    seam = bell((h-1.43)/.45)+bell((h-6.31)/.53)
    radius = np.hypot(abs(s)-18.7, h+3.)
    stud, hole, ring = rivet(radius, 2.38)
    centre = bell(radius/.48)
    wear = roll*(.51+.28*bell((abs(pitch)-.7)/.38))
    tone = (37.+18.*leaf+31.*roll+38.*wear-45.*gap-19.*seam-17.*tail
            +55.*stud-34.*hole+25.*ring-30.*centre)
    height = 1.04*roll+.42*leaf-.26*gap-.18*seam+.52*stud-.18*hole-.19*tail-.18*centre
    paint(a, sheet, HINGE, np.clip(tone, 24, 130)[:, :, None]+[0., 4., 7.], 4.*height,
          255.-67.*hole-53.*seam-46.*tail-78.*gap, 159.-43.*roll-61.*stud-29.*wear,
          21.+100.*roll+76.*wear+152.*stud+38.*ring)


def cheek(a, sheet, box, seed, shoe):
    x, y = coords(box)
    span = 40.84 if shoe else 60.
    length = arc(SHOE_LINE if shoe else NOSE_LINE)[-1]
    w, h = box[2:]
    if w > h:
        x, y = h-y, x
        w, h = h, w
    scale = (h-10.)/length
    s = (x-5)*span/(w-10)
    h = (y-5)/scale
    # Developed along the actual formed edge. The fixed casting carries
    # only satin paint and local polish. The folded moving return carries
    # the flush fasteners in the wide land next to the side plate.
    wall = np.minimum(s, span-s)
    end = np.minimum(h, length-h)
    tooth = field(s, h, 1.28, 209+seed)
    arcmark = field(s, h, 5.6, 983+seed)
    key = seed+int(shoe)*4
    centre = length*(.44+.15*np.sin(3.91*key))
    line = s-1.96-.66*np.cos(.11*h+key)
    wipe = bell((h-centre)/(.31*length))*bell(line/2.4)
    rub = smooth(wipe*(.84+.47*tooth+.28*arcmark))
    edge = bell((wall-1.22)/1.65)
    corner = bell((end-2.)/2.6)
    stud = seat = ring = land = groove = 0.
    if shoe:
        radius = np.hypot(s-33.1, np.minimum(abs(h-19.), abs(h-54.)))
        stud, seat, ring = head(radius, 2.54)
        land = smooth((s-26.4)/2.5)
        groove = bell((s-26.9)/.75)
    weight = smooth(end/9.)*smooth(wall/4.)
    shade = weight*(1.85*arcmark+1.15*tooth)
    tone = (93.+shade+6.*edge+5.*corner+36.*rub+3.*land-22.*groove
            +30.*stud-49.*seat+12.*ring)
    height = weight*(.014*tooth+.28*land-.19*groove+.6*stud-.32*seat+.093*ring)
    paint(a, sheet, box, tone[:, :, None]+[0., 6., 11.], scale*height,
          255.-89.*seat-42.*groove, 158.-31.*edge-42.*rub-42.*stud-12.*corner,
          18.+78.*stud+105.*rub+26.*ring)


def web(a, sheet):
    x, y = coords(TAB)
    s, h = x-17., (y-5.)/1.8
    webbing = smooth((26.2-h)/.76)
    hem = bell((abs(s)-10.)/.81)
    stitch = smooth(1.28*np.cos(h*1.66))*hem
    weft = np.cos(4.17*h+.61*s)
    warp = np.cos(2.18*s)
    stud, seat, ring = head(np.hypot(abs(s)-7., h-31.28), 2.12)
    lip = bell((h-27.1)/.78)+bell((h-35.3)/.83)
    colour = ([69., 74., 78.]+webbing[:, :, None]*[27., 22., 3.]
              +((5.*weft+3.*warp-28.*hem+51.*stitch)*webbing
                +38.*lip+66.*stud-37.*seat+17.*ring)[:, :, None])
    height = ((.066*warp+.09*weft-.33*hem+.25*stitch)*webbing+.29*lip+.59*stud-.32*seat)
    paint(a, sheet, TAB, colour, height, 255.-97.*seat-32.*hem,
          118.+83.*webbing-19.*lip-28.*stud, 111.-108.*webbing+77.*stud)


def apply(a, sheet, repack):
    # Check whole triangle bounds on the shared sheet before painting.
    # Hidden faces can still be present at this stage of the build.
    used = []
    for key in a.parts:
        if key[1] == SEAT:
            _, _, t, f = a.unpack(key)
            used.append(t[f])
    tri = np.concatenate(used)
    lo, hi = tri.min(1), tri.max(1)
    for x, y, w, h in LOBE+NOSE+SHOE+[RETURN, TAB, PRESS, HINGE, BAND]:
        assert x+w <= 1024 or y >= 260
        assert not ((lo < [x+w, y+h]) & (hi > [x, y])).all(1).any(), (x, y)
    lip(a, sheet, RETURN, 0)
    web(a, sheet)
    lip(a, sheet, PRESS, 0)
    lip(a, sheet, BAND, 0)
    hinge(a, sheet)
    for i in range(4):
        lip(a, sheet, LOBE[i], i)
        cheek(a, sheet, NOSE[i], i, False)
    for i, box in enumerate(SHOE):
        cheek(a, sheet, box, i, True)

    done = set()
    for rear, station in enumerate(('Front', 'Rear')):
        b = Batch(a, ('EjectionSeat_'+station, SEAT))
        cradle(b, rear)
        b.end()
        key = 'EjectionSeat_braces_'+station, SEAT
        stream = a.parts[key]['indices']
        if stream not in done:
            b = Batch(a, key)
            for j, side in enumerate((-1, 1)):
                facing(b, side, SHOE_LINE, SHOE[j], True)
            b.end()
            done.add(stream)
