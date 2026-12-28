# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""APQ hand station, flap paddles and instructor sequence selector.

Dimensions in local glTF mm. Owner views 20 and 06 and manual figs.
1-25, 1-28 and 1-31 guide the hardware. Plating, polish and handling
paths are estimates. Leave the original shaft, socket bore, actuator,
travel, arrow dies and pointer positions exactly where fitted.
"""
import numpy as np
from console_finish import check, write
from consolework import coat
from generate import unit
from patina import vacant
from quadrants import F
from tread import bell, field, smooth
from turning import insert


PAD = ((76, 54), (74, 1757))
SOCKET = ((8, 452), (98, 452))
POINTER = ((325, 200), (325, 276), (645, 645), (645, 722))
CHEEK = tuple((107, 1155+96*i) for i in range(4))
FLAP = ((736, 490), (78, 1640))
SEQUENCE = (320, 1040)
SKIRT = (305, 1606)
CELLS = [(p, w, h) for origins, w, h in (
    (PAD[:1], 86, 122), (PAD[1:], 76, 112), (SOCKET, 86, 54), (POINTER, 50, 74),
    (CHEEK, 44, 96), (FLAP, 60, 84), ((SEQUENCE,), 70, 100),
    ((SKIRT,), 66, 66)) for p in origins]


def tile(a, sheet, origin, colour, rough, metal, ao, height):
    # Keep the restrained pigment variation on coarser steps than the
    # metal and rubber response. All three layers have their own gutter.
    rgb = np.rint(colour/2.)*2
    coat(a, sheet, origin, rgb, rough, metal, ao, height)


def plating(a, sheet, i):
    y, x = np.indices((54, 86), dtype=float)+.5
    u = (x-7) % 72
    theta = u*np.pi/36
    mottle = field(u, y, 4., 501+i)
    grain = field(u, y, 1.38, 82+i)
    def ramp(row):
        return np.interp(y, [5, 12, 16, 20, 23, 26, 30, 35, 38, 41, 44, 48], row)
    # Dull cadmium flats, tool witness at each corner and the separate
    # turned bright lip. Run the compression line into the black bore.
    steel = ramp([54, 106, 137, 114, 54, 102, 121, 145, 166, 139, 117, 48])
    rough = ramp([167, 131, 103, 121, 156, 111, 98, 79, 72, 85, 111, 132])
    metal = ramp([95, 156, 176, 163, 133, 157, 179, 193, 190, 174, 162, 116])
    seat = bell((y-23)/1.5)
    flat = smooth((22-y)/2)
    tool = bell(((u+6) % 12-6)/.97)*bell((y-13)/4.)
    rub = (.5+.5*np.cos(theta-1.30+2.1*i))**2*bell((y-39)/5)
    tone = steel+2.4*grain+3.4*mottle+tool*(23+5*grain)+13*rub
    rgb = tone[..., None]+[3, 0, -5]+flat[..., None]*[7, 2, -11]
    tile(a, sheet, SOCKET[i], rgb, rough-25*tool-17*rub+4*grain, metal+17*tool,
         255-58*seat-54*smooth((y-44)/5), -.22*seat+.06*bell((y-37)/1.8))


def socket(a, key, i):
    v, n, t, f = a.unpack(key)
    center = np.array([-356.4, -479.4, -200.7375])
    p = v-center
    local = (np.linalg.norm(p, axis=1)<8)[f].all(1)
    tags = np.repeat(*zip(*a.parts[key]['extras']['source_runs']))
    zinc, nickel = 'CADMIUM_CHROMATE_STEEL', 'Turned nickel'
    side = local & (tags==zinc) & (p[f, 0].max(1)<0)
    land = local & (tags==zinc) & ~side
    turn = local & (tags==nickel)
    assert side.sum()==12 and land.sum()==17 and turn.sum()==54
    base = np.array(SOCKET[i])

    # Use the actual boundary loops of the untouched flats and bore
    # for the two welds. The former uneven 11, 6 and 9 point outer
    # sections gave the shoulder three backward-facing facets.
    def ring(select, radius):
        pts = np.unique(p[f[select]].reshape(-1, 3), axis=0)
        pts = pts[abs(np.linalg.norm(pts[:, 1:], axis=1)-radius)<.001]
        return pts[np.argsort(phase(pts))]

    def phase(row):
        a = np.arctan2(row[:, 2], row[:, 1])/(2*np.pi)+1/12
        return (a+.05) % 1-.05

    hexagon = ring(land, 6.97)
    throat = ring(turn, 4.38)
    assert len(hexagon)==6 and len(throat)==13
    assert np.allclose(hexagon[:, 0], -.22, atol=.001)
    assert np.allclose(throat[:, 0], 1.49, atol=.001)
    assert np.allclose(phase(hexagon), np.arange(6)/6, atol=.0001)

    def lathe(count, radius, x):
        angle = np.arange(count)*2*np.pi/count-np.pi/6
        return np.c_[np.full(count, x), radius*np.cos(angle), radius*np.sin(angle)]

    shoulder = lathe(12, 5.8, .18)
    barrel = lathe(12, 5.8, .96)
    edge = lathe(15, 5.43, 1.49)

    def section(*rows):
        pts, normals, uv, tris = [], [], [], []
        for j, (row, tilt, height) in enumerate(rows):
            start = len(pts)
            loop = np.vstack((row, row[0]))
            phi = phase(row)
            phi = np.r_[phi, 1+phi[0]]
            assert np.all(np.diff(phi)>0)
            direction = unit(loop*[0, 1, 1])
            pts.extend(loop+center)
            angle = np.deg2rad(tilt)
            normals.extend(direction*np.cos(angle)+[np.sin(angle), 0, 0])
            uv.extend(base+np.c_[7+72*phi, np.full(len(phi), height)])
            if j:
                # Advance at the nearer chord midpoint. At the six
                # wrench flats this gives a centred three-triangle fan.
                k = m = 0
                while k+1<len(prev) or m+1<len(phi):
                    b, c = last+k, start+m
                    if m+1==len(phi) or (k+1<len(prev) and sum(prev[k:k+2])<sum(phi[m:m+2])):
                        tris.append((b, b+1, c))
                        k += 1
                    else:
                        tris.append((b, c+1, c))
                        m += 1
            prev, last = phi, start
        mesh = tuple(map(np.asarray, (pts, normals, uv, tris)))
        check(*mesh)
        return mesh

    cone = section((hexagon, 48, 16), (shoulder, 63, 23))
    lip = section((shoulder, 0, 23), (barrel, 14, 30), (edge, 64, 38), (throat, 94, 48))
    assert len(cone[3])+len(lip[3])-land.sum()-turn.sum()==26

    def register(v, t, f):
        ids = np.unique(f[side])
        assert not np.isin(ids, f[~side]).any()
        angle = phase(p[ids])
        # A split vertex on each side of the first wrench edge.
        angle[(abs(angle)<.001) & (n[ids, 2]<-.5)] += 1
        t[ids] = base+np.c_[7+72*angle, np.where(p[ids, 0]<-1, 5, 16)]
        check(v, n, t, f[side])
        pad(v, n, t, f, tags, i)

    insert(a, key, [(zinc, land, cone), (nickel, turn, lip)], register)


def pad(v, n, t, f, tags, i):
    # Roll the sides outwards from all four corners of the actual
    # moulding. The four rows in plinth.plinth keep their positions.
    select = (tags=='Black rubber') & (((t[:, 0]>98) & (t[:, 0]<111)
             & (t[:, 1]>638) & (t[:, 1]<750))[f].all(1))
    assert 74<=select.sum()<=82
    ids = np.unique(f[select])
    assert not np.isin(ids, f[~select]).any()
    x, y, z = (v[ids]-[-384, -480, -194.7375]).T
    q = np.c_[x, z]
    outward = unit(q-np.clip(q, [-24.82, -39.82], [24.82, 39.82]))
    roll = np.interp(y, [-30.52, -29.83, -27.24, -26.4], [6.8, 5.1, 1.9, 0])
    uv = [43, 61]+1.16*q+roll[:, None]*outward
    assert (uv.min(0)>4).all() and (uv.max(0)<[82, 118]).all()
    t[ids] = PAD[i]+uv if not i else PAD[i]+(uv-[43, 61])*.86+[38, 56]
    check(v, n, t, f[select])


def rubber(a, sheet, i):
    z, x = np.indices((112, 76) if i else (122, 86), dtype=float)+.5
    z, x = ((z-56)/.86, (x-38)/.86) if i else (z-61, x-43)
    def distance(u, v):
        return np.hypot(np.maximum(0, u), np.maximum(0, v))+np.minimum(0, np.maximum(u, v))
    d = distance(abs(x)-28.79, abs(z)-46.19)-2.71
    # The palm casting narrows into the pad. Leave the pressure line
    # beneath the projecting cheek, with a little dry rubber beside it.
    foot = distance(abs(x+1.8)-15.2, abs(z)-43.4)-2.9
    press = smooth((4-foot)/5)
    grain = field(x, z, 1.75, 616+i)
    tooth = field(x, z, 5.3, 713+i)
    shoulder = bell((d-1.8)/1.85)
    joint = bell((d+1.67)/.67)
    floor = smooth((d-2.7)/3.9)
    reach = bell((z+15-37*i)/22)*smooth((x-20)/8)
    buff = reach*bell((d+.28)/4.3)
    rub = shoulder*smooth(.36+.31*grain+.37*tooth)*(.3+.7*reach)
    tone = 22+2*tooth+1.9*grain+10*shoulder+6*buff+18*rub-7*press-9*floor-6*joint
    tile(a, sheet, PAD[i], tone[..., None]+[0, 2, 5], 172+5*tooth-31*shoulder-36*buff-12*rub,
         0, 255-53*press-48*floor-26*joint, .044*grain-.137*joint+.096*shoulder)


def arrow_cap(a, sheet, v, t, ids, i):
    # The grey moulding already surrounds the die with an affine
    # opening. Use its actual sixteen-sided upper outline for the lip.
    q = (t[ids]-[1443, 201])/2.1
    uv = [25, 37]+3.20*q
    t[ids] = POINTER[i]+uv
    edge = np.unique(uv[abs(v[ids, 1]-18.92)<.001], axis=0)
    assert len(edge)==16
    edge = edge[np.argsort(np.arctan2(edge[:, 1]-37, edge[:, 0]-25))]
    y, x = np.indices((74, 50), dtype=float)+.5
    d = np.full_like(x, 80)
    for p, end in zip(edge, np.roll(edge, -1, axis=0)):
        u, w = (end-p)/np.linalg.norm(end-p)
        d = np.minimum(d, (y-p[1])*u-(x-p[0])*w)
    u, w = x-25, y-37
    grain = field(u, w, 1.61, 479+i)
    mottle = field(u, w, 6.2, 891+i)
    edge = bell((d-1.19)/1.57)
    a0 = (-2.22, .78, 2.96, -1.09)[i]
    grip = (.5+.5*np.cos(np.arctan2(w*.64, u)-a0))**4
    pressure = grip*bell((d-3)/7.)
    rub = pressure*edge*smooth(.53+.34*grain+.46*mottle)
    chip = smooth((rub-.56)*3.5)
    # A thin burnish, then a handful of lighter flecks on the loaded
    # edge. Keep the central grey clear beneath the white inlay.
    tone = (107, 110, 104, 106)[i]+3*mottle+2*grain+10*edge+7*pressure+16*rub
    rgb = tone[..., None]+[0, 3, 7]+chip[..., None]*[47, 41, 32]
    tile(a, sheet, POINTER[i], rgb, 135+4*mottle-18*edge-36*pressure-23*rub,
         16+106*chip, 255, .024*grain-.113*chip)


def cheeks(a, sheet, v, t, ids, i):
    # Follow both curved ends and both screw flats on a single strip.
    # Keep the screw, socket and the machined wall of each hole intact.
    angle = np.deg2rad(20)
    u, h, w = (v[ids]@[[np.cos(angle), 0, np.sin(angle)],
                        [0, 1, 0], [np.sin(angle), 0, -np.cos(angle)]]).T
    x = (h-2.48)/16.44
    face = t[ids, 0]>1461
    end = (t[ids, 0]-1486)/(20.10-1.31*x)
    side = -np.sign(u)*w/(5.18+.75*x)
    s = np.where(face, 12*(1+end)+42*(w<0), 33+9*side+42*(u<0))
    t[ids] = CHEEK[i]+np.c_[5+34*x, 6+s]

    y, x = np.indices((96, 44), dtype=float)+.5
    s = (y-6) % 84
    end = smooth((x-8)/30)
    foot = bell((x-5)/3.8)
    lip = bell((x-39)/2.6)
    grain = field(x, s, 1.94, 321+i)
    mottle = field(x, s, 4.64, 972+i)
    screw = bell((np.hypot(x-18.5, ((s-12) % 42-21)*1.27)-4.4)/1.45)
    worn = (4, 43, 57, 21)[i]
    grip = bell(((s-worn+42) % 84-42)/13)*bell((x-32)/12)
    rub = grip*lip*smooth(.54+.46*mottle+.37*grain)
    tone = 96+11*end+8*grip+7*lip+17*rub+2.4*mottle+1.7*grain-15*foot-21*screw
    tile(a, sheet, CHEEK[i], tone[..., None]+[0, 3, 7],
         153-22*end-34*grip-17*lip+4*grain, 16+28*rub, 255-48*screw-34*foot,
         .028*grain-.064*screw)


def dial(a, sheet, name, i):
    k = name, F
    v, n, t, f = a.unpack(k)
    cap = ((t[:, 0]>1400) & (t[:, 0]<1461))[f].all(1)
    cheeks_only = ((t[:, 0]>1461) | ((t[:, 0]>1020) & (t[:, 0]<1090)
                                    & (t[:, 1]>211) & (t[:, 1]<287)))[f].all(1)
    assert cap.sum()==57 and cheeks_only.sum()==60
    for mask, paint in ((cap, arrow_cap), (cheeks_only, cheeks)):
        ids = np.unique(f[mask])
        assert not np.isin(ids, f[~mask]).any()
        paint(a, sheet, v, t, ids, i)
        check(v, n, t, f[mask])
    write(a, k, v, n, t, f)


def wing_uv(v, roll):
    # Cut the wing-shaped grip at its perimeter. Solve two convex
    # charts, instead of projecting both faces through the end ribs.
    p = v[roll]
    d = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
    face = d@[.05, .60, .80]>0
    points, triangles = np.unique(p.reshape(-1, 3), axis=0, return_inverse=True)
    triangles = triangles.reshape(-1, 3)
    def edges(q):
        return np.c_[q.ravel(), np.roll(q, -1, axis=1).ravel()]

    direct = edges(triangles[face])
    _, ids, counts = np.unique(np.sort(direct, axis=1), axis=0,
                              return_inverse=True, return_counts=True)
    path = dict(direct[counts[ids.reshape(-1)]==1])
    assert len(path)==16
    seam = [min(path, key=lambda k: np.linalg.norm(points[k]-[-8.05, 9.8, 29.51]))]
    for j in range(15):
        seam.append(path[seam[-1]])
    assert path[seam[-1]]==seam[0] and len(set(seam))==16
    loop = points[seam]
    lengths = np.maximum(2.7, np.linalg.norm(loop-np.roll(loop, -1, axis=0), axis=1))
    phi = -2.38-2*np.pi*np.r_[0, lengths.cumsum()[:-1]]/sum(lengths)
    rim = np.c_[np.cos(phi), np.sin(phi)]
    rim /= (abs(rim)**2.65).sum(1, keepdims=True)**(1/2.65)
    uv = np.zeros((*triangles.shape, 2))
    for j, mask in enumerate((face, ~face)):
        faces = triangles[mask]
        links = np.zeros((len(points), len(points)))
        links[tuple(edges(faces).T)] = 1
        length = np.linalg.norm(points[:, None]-points[None, :], axis=2)
        weights = (links+links.T>0)*np.maximum(.1, length)**-1.1
        inside = np.setdiff1d(faces, seam)
        weights = weights[inside]/weights[inside].sum(1, keepdims=True)
        coords = np.zeros((len(points), 2))
        coords[seam] = rim*[25, 16]+[30, 21+42*j]
        coords[inside] = np.linalg.solve(np.eye(len(inside))-weights[:, inside],
                                         weights[:, seam]@coords[seam])
        uv[mask] = coords[faces]
        assert (np.linalg.det(np.diff(uv[mask], axis=1))*(-1 if j==0 else 1)>1).all()
    return uv


def flap(a, sheet):
    keys = [(name, F) for name in ('flap_lever', 'Rear_flap_lever')]
    data = [a.unpack(k) for k in keys]
    for i, (k, (v, n, t, f)) in enumerate(zip(keys, data)):
        select = (t[f, 0]>1028).all(1)
        assert select.sum()==80
        # Reuse the geometry and normal streams at both stations.
        # Consolidate only redundant split corners, preserving each
        # triangle's original order, position and shading.
        uv = wing_uv(v, f[select])
        pts = np.c_[v[f[select].ravel()], n[f[select].ravel()], uv.reshape(-1, 2)]
        parts, ids = np.unique(pts, axis=0, return_inverse=True)
        keep, others = np.unique(f[~select], return_inverse=True)
        faces = np.empty_like(f)
        faces[select] = ids.reshape(-1, 3)+len(keep)
        faces[~select] = others.reshape(-1, 3)
        xyz = np.vstack((v[keep], parts[:, :3]))
        norm = np.vstack((n[keep], parts[:, 3:6]))
        tex = np.vstack((t[keep], parts[:, 6:]+FLAP[i]))
        assert np.array_equal(xyz[faces], v[f]) and np.array_equal(norm[faces], n[f])
        check(xyz, norm, tex, faces)
        write(a, k, xyz, norm, tex, faces)

        y, x = np.indices((84, 60), dtype=float)+.5
        aft = y>42
        z, u = y % 42-21, x-30
        r = (abs(u/25)**2.65+abs(z/16)**2.65)**(1/2.65)
        rim = bell((r-.958)/.102)
        load = bell((u-9+16*i)/14)*bell((z-10)/10)
        heel = bell((u+3-8*i)/9)*bell((z+14)/5)
        grain = field(x, z, 1.7, 174+i)
        cast = field(x, z, 5.3, 360+i)
        polish = (load+.65*heel)*np.where(aft, .48+.52*rim, 1)
        loss = rim*smooth(.24+.67*grain+.45*cast)*(.82*heel+.91*load)
        grey = 147+3*i+10*polish+6*rim+2*grain+3*cast-8*heel
        rgb = grey[..., None]+[0, 3, 1]+loss[..., None]*[14, 13, -19]
        tile(a, sheet, FLAP[i], rgb, 149+5*cast-52*polish-14*rim, 18+117*loss,
             255, .031*grain-.12*loss)


def sequence(a, sheet):
    k = 'ejection_sequence', F
    v, n, t, f = a.unpack(k)
    tags = np.repeat(*zip(*a.parts[k]['extras']['source_runs']))
    ivory = tags=='MOLDED_PHENOLIC_IVORY'
    skirt = ivory & (v[f, 1].max(1)<5.1) & (v[f, 1].min(1)<4.3)
    skirt |= ivory & (abs(v[f, 1]-5.07)<.001).all(1)
    body = ivory & ~skirt & (v[f, 1].max(1)>4.36)
    assert 96<=skirt.sum()<=98 and body.sum()==42
    # Roll the tangents through the four chamfers and two exposed ends.
    # Keep a disjoint chart for the underside. Do not alter the arrow.
    ids = np.unique(f[body])
    assert not np.isin(ids, f[~body]).any()
    p = v[ids]
    center = np.clip(p, [-4.61, 5.66, -13.84], [4.61, 14.44, 13.84])
    outer = unit(p-center)
    n[ids] = unit(.88*outer+.12*n[ids]+.073*(center-[0, 10.05, 0])/[4.61, 4.39, 13.84])
    depth = np.maximum(0, 14.44-p[:, 1])
    width = p[:, [0, 2]]
    run = np.where(abs(width)>[5., 14.], np.sign(width), 0.)
    tex = 1.82*width+1.88*depth[:, None]*run
    tex[p[:, 1]<5.] = np.sign(width[p[:, 1]<5.])*[30, 45.5]
    t[ids] = SEQUENCE+tex+[35, 50]
    assert (np.linalg.det(np.diff(t[f[body]], axis=1))<0).all()
    check(v, n, t, f[body])

    z, x = np.indices((100, 70), dtype=float)+.5
    z, x = z-50, x-35
    edge = np.maximum(abs(x)-9.7, abs(z)-26.5)
    crown = bell(edge/2.06)
    root = smooth((edge-6)/10)
    end = bell((z-31)/6)*bell((x-2)/7)
    polish = bell((z-8)/17)*bell((x+11)/8)+.76*end
    grain = field(x, z, 2.08, 385)
    cast = field(x, z, 6.24, 846)
    # A warmer, duller underside and rubbed corners on the exposed
    # ivory. Keep any scuffs below the dark index.
    scuff = bell((x+.36*z-12)/.78)*bell((z-27)/4)
    v0 = 177+2.5*cast+1.8*grain-17*root+11*crown+8*polish-25*scuff
    rgb = v0[..., None]+[6, 2, -14]+root[..., None]*[3, 0, -5]
    tile(a, sheet, SEQUENCE, rgb, 144+4*cast-18*crown-41*polish+12*root,
         5, 255-30*root, .022*grain-.091*scuff)

    ids = np.unique(f[skirt])
    assert not np.isin(ids, f[~skirt]).any()
    radius = np.interp(v[ids, 1], [.17, 4.18, 5.07], [28, 24, 20])
    t[ids] = SKIRT+unit(v[ids][:, [0, 2]])*radius[:, None]+[33, 33]
    check(v, n, t, f[skirt])
    write(a, k, v, n, t, f)
    z, x = np.indices((66, 66), dtype=float)-32.5
    r = np.hypot(x, z)
    land = smooth((r-24)/4)
    lip = bell((r-22.5)/2)
    seam = bell((abs(x)-10.4)/2.3)*smooth((21-r)/4)
    grain = field(x, z, 2.77, 119)
    buff = lip*bell((z-5)/15)*smooth((-x-5)/12)
    grey = 166+2.4*grain+15*lip-23*land-16*seam+8*buff
    tile(a, sheet, SKIRT, grey[..., None]+[6, 2, -14],
         154-21*lip-33*buff+4*grain, 4, 255-63*land-43*seam, .018*grain)


def apply(a, sheet, repack):
    for p, w, h in CELLS:
        assert p[0]+w<1000
        vacant(a, F, *p, w, h)
    for i, node in enumerate(('Pilot_Panels', 'Instructor_Panels')):
        socket(a, (node, F), i)
        plating(a, sheet, i)
        rubber(a, sheet, i)
        for j, name in enumerate(('radar_mode_knob', 'radar_range_knob')):
            dial(a, sheet, ('Rear_' if i else '')+name, i*2+j)
    flap(a, sheet)
    sequence(a, sheet)
