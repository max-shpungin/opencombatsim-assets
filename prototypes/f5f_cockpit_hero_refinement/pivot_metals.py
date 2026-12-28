# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Finish the F-2 balance arms, the slotted rocker and their fixed mounts.

Study 11 and owner 33 guide the subdued castings, turned lands and bright
breaks in the paint. The retaining detail, plating and service marks are
inferred. Keep the fitted F-2 bores, shafts, flats, gap and motion intact.
Coordinates in local glTF millimetres and native shell texels.
"""
import numpy as np

from land_stock import groups
from stay_hardware import LINKS
from structure import SHELL, unit
from tread import bell, field, indexed, smooth


ROCKER = 'TandemCanopy_Clamshell'
BULK = 'Intercockpit_Bulkhead'
FRAMES = ('PilotCanopy_Frame', 'InstructorCanopy_Frame')
WEB = np.array([[112, 118, 120], [125, 130, 122], [94, 101, 106]])
LAND = np.array([105, 111, 114])


def isolation(a):
    # The old web, cap, bearing and edge patches are dedicated. The four
    # cross dies are also read by the smaller runners beside the rocker.
    boxes = [
        (315, 1072, 357, 1642, (*LINKS, ROCKER)),
        (730, 1478, 774, 2042, (*LINKS, *FRAMES, ROCKER)),
        (1366, 1858, 1508, 2048, LINKS),
        (1508, 1858, 1660, 1948, (ROCKER,)),
        (187, 1076, 197, 1586, ()),
        (188, 1596, 307, 1643, ()),
        (892, 1480, 902, 2040, ()),
        (524, 1238, 564, 1874, (FRAMES[1], BULK)),
    ]
    for key, part in a.parts.items():
        if not isinstance(key, tuple):
            continue
        mat = a.doc['materials'][part['material']]['pbrMetallicRoughness']
        if 'baseColorTexture' not in mat:
            continue
        source = a.doc['textures'][mat['baseColorTexture']['index']]['source']
        if source != 23:
            continue
        _, _, t, f = a.unpack(key)
        lo, hi = t[f].min(1), t[f].max(1)
        for x, y, u, v, owners in boxes:
            if key[0] not in owners:
                assert not ((hi > [x, y]) & (lo < [u, v])).all(1).any(), (key, x, y)


def reserve(pic, values):
    # Only previously unreferenced swatches. Never recolour a live index.
    slots = np.flatnonzero(np.asarray(pic.histogram()) == 0)
    assert len(slots) >= len(values)
    palette = np.asarray(pic.getpalette(), dtype='uint8').reshape(-1, 3)
    palette[slots[:len(values)]] = values
    pic.putpalette(palette.tobytes())


def grid(w, h):
    v, u = np.indices((h, w), dtype=float)
    return u+.5, v+.5


def blend(a, b, mask):
    return a+(b-np.asarray(a))*mask[..., None]


def patch(maps, x, y, rgb, rough, metal, ao, relief, rate=(1., 1.)):
    # OpenGL tangent Y points up the image. Derive both slopes in mm.
    dy, dx = np.gradient(relief)
    normal = 128+127*unit(np.stack([-dx*rate[0], dy*rate[1], np.ones_like(dx)], axis=2))
    orm = np.stack(np.broadcast_arrays(ao, rough, metal, dx)[:3], axis=2)
    for pic, art in zip(maps, (normal, orm, rgb), strict=True):
        indexed(pic, np.rint(art).clip(0, 255).astype('uint8'), x, y)


def bearings(maps):
    # 5.45 bore, dark running land, fine ground seat and the raised
    # outer lip. The same cut appears at both ends of each 7 mm arm.
    u, v = grid(142, 146)
    x, y = (u-71)/4, (v-62)/4
    r = np.hypot(x, y)
    face = smooth((9.36-r)/.42)
    film = bell((r-9.74)/1.81)
    root = bell((r-9.38)/.29)
    rim = bell((r-8.84)/.25)
    seat = smooth((7.44-r)/.40)
    cut = bell((r-7.10)/.20)
    ring = bell((r-7.64)/.22)
    lap = (np.sin(9*r)+np.sin(5.51*r))*face
    rgb = LAND-((21*film+50*root)[..., None])
    rgb = blend(rgb, [140, 144, 145], face)
    rgb = blend(rgb, [60, 64, 64], seat)
    rgb += (34*rim+20*ring-29*cut+3*lap)[..., None]
    z = .30*face+.052*rim-.085*root-.10*seat-.063*cut+.018*ring+.003*lap
    patch(maps, 1366, 1858, rgb, 129-43*face-15*film+32*seat-15*rim,
          98+92*face-64*seat, 255-101*root-93*cut-36*seat, z, (4, 4))

    # A turned pin end inside its recessed retaining ring. The split and
    # the two plier seats turn together when clocked on the opposite arm.
    u, v = grid(86, 90)
    x, y = (u-43)/4.6, (v-45)/4.6
    r = np.hypot(x, y)
    edge = bell((r-7.60)/.22)
    foot = bell((r-6.83)/.33)
    pocket = smooth((6.88-r)/.45)
    core = smooth((4.60-r)/.36)
    centre = smooth((1.12-r)/.48)
    slot = smooth((.60-abs(x))/.32)*smooth((y-3.82)/.67)
    ears = np.hypot(abs(x)-1.41, y-5.38)
    eye = smooth((.71-ears)/.39)
    clip = smooth((6.26-r)/.32)*smooth((r-4.53)/.39)*(1-slot)
    lip = bell((r-4.13)/.25)
    lap = np.cos(7.76*r)+.5*np.cos(10.27*r)
    rgb = blend([132, 136, 137], [31, 35, 38], pocket)
    rgb = blend(rgb, [111, 117, 121], clip)
    rgb = blend(rgb, [176, 166, 137], core)
    rgb += (37*edge-24*foot+32*lip+5*lap*core-99*centre-74*eye)[..., None]
    z = -.25*pocket+.23*clip+.29*core-.19*centre-.18*eye+.037*edge+.004*lap*core
    patch(maps, 1508, 1858, rgb, 103-24*edge+34*pocket-42*clip-48*core+54*eye,
          184-73*pocket+66*clip+87*core, 255-81*pocket+78*clip+81*core-91*eye-82*centre,
          z, (4.6, 4.6))

    # Die-cut crown, clear of the six real bevel faces. The wrench
    # flats below are darker at the root, bright at their outer corners.
    u, v = grid(66, 60)
    x, y = (u-33)/4, (v-30)/4
    r = np.hypot(x, y)
    corner = np.maximum(abs(y), .8660254*abs(x)+.5*abs(y))
    rim = bell((corner-5.45)/.25)
    draw = field(x, y, .72, 501)
    seat = smooth((4.35-r)/.34)
    sheared = bell((r-4.46)/.22)
    lap = np.cos(7.1*r)*seat
    shade = 3*draw+2*lap-20*sheared-11*seat+16*rim
    rgb = [177, 168, 143]+shade[..., None]
    patch(maps, 1594, 1858, rgb, 92+10*draw+11*seat-14*rim, 188+9*rim,
          255-31*sheared, -.061*seat-.027*sheared+.004*draw, (4, 4))
    for i, base in enumerate(((142, 135, 114), (182, 175, 151), (77, 81, 83))):
        u, v = grid(22, 30)
        corner = smooth((abs(u-11)-5)/2.7)
        heel = smooth((9-v)/5)
        nick = (16*corner-26*heel+1.9*np.cos(1.5*u+.06*v))
        rgb = np.asarray(base)+nick[..., None]
        patch(maps, 1594+22*i, 1918, rgb, 102+23*heel-18*corner, 182-31*heel,
              255-62*heel, .022*corner)

def arms(a, maps):
    for i, (name, dims) in enumerate(LINKS.items()):
        key = name, SHELL
        p, n, t, f = a.unpack(key)
        orig = t.copy()
        x, y = orig.T
        _, fore, high, waist, neck, _ = dims
        half = np.hypot(fore, high)/2-19
        rate = np.array([16/max(waist, neck), 40/half])
        ends = (x > 1370) & (y > 1870)
        mid = (abs(x-337) < 18) & (y > 1200)
        turns = (abs(x-750) < 8) & (y > 1800)
        assert ends[f].all(1).sum() == 212 and mid[f].all(1).sum() == 16
        assert turns[f].all(1).sum() == 196
        t[ends, 1] -= 19
        # Separate wear histories for all six machined webs. Register
        # the exposed edge against the actual taper on each half.
        for side in (-1, 1):
            j = 2*i+int(side > 0)
            zone = (p[:, 0]*side > 0) & mid
            xy = (orig[zone]-[337, 1382])/[.82, 1.02]
            assert abs(xy[:, 0]).max() < max(waist, neck)+.001
            assert abs(abs(xy[:, 1]).max()-half) < .001
            t[zone] = [752, 1525+94*j]+rate*xy
            u, v = grid(44, 94)
            u, v = (u-22)/rate[0], (v-47)/rate[1]
            run = np.clip(abs(v)/half, 0, 1)
            d = waist+(neck-waist)*run-abs(u)
            end = smooth((1-run)*7)
            fine = field(u, v*.32, 2.8, 215+j)
            tint = field(u, v*.46, 9, 71+j)
            brush = .66*np.cos(1.44*u+.03*v)+.54*np.cos(1.1*u-.07*v)
            rub = bell((d-.54)/1.02)
            wear = rub*smooth(.30+.80*fine+.18*tint)
            edge = bell((d-1.4)/2.30)
            rgb = blend(LAND, WEB[i], end)
            rgb += (end*(1.22*tint+1.06*fine+1.16*brush-6*edge+35*wear))[..., None]
            patch(maps, 730, 1478+94*j, rgb,
                  129+end*(2.1*fine-1.7*tint+1.8*brush-14*edge-27*wear),
                  98+end*(14*edge+77*wear), 255., .009*fine*end, rate)

        # Developed outer edge plus its actual rolled chamfer. A single
        # tool finish is continuous across the two halves and both tips.
        q = orig[turns]-[750, 1900]
        # More than one texel per chord over the arc on the short tip.
        s = .67*q[:, 1]+6*np.tanh(q[:, 1]/6)
        t[turns] = [1437, 2012+14*i]+np.c_[s, .50*q[:, 0]]
        u, v = grid(142, 14)
        w = abs(v-8)
        oil = bell((u-71)/10)
        worn = smooth((w-1.0)/1.64)
        rub = .5+.5*np.cos(.21*u+i)*np.sin(.119*u-i)
        draw = 3*np.cos(v*2.1+.06*u)
        rgb = WEB[i]+(draw+14+19*worn-18*oil+21*rub*worn)[..., None]
        patch(maps, 1366, 2004+14*i, rgb, 124-19*rub-24*worn,
              73+59*worn+31*rub, 255-31*oil, .024*worn)
        a.put(key, p, n, t, f)


def boundary_distance(x, y, triangles):
    # Use the exported boundary, including any chord cuts made by
    # casting_reserve. Re-weld the UV seam at the tip of the slot.
    pts, ids = np.unique(triangles.reshape(-1, 2), axis=0, return_inverse=True)
    tris = ids.reshape(-1, 3)
    edges = np.sort(np.c_[tris.ravel(), np.roll(tris, 1, axis=1).ravel()], axis=1)
    edges, count = np.unique(edges, axis=0, return_counts=True)
    d = np.full_like(x, np.inf)
    for a, b in pts[edges[count == 1]]:
        u, v = b-a
        dx, dy = x-a[0], y-a[1]
        s = np.clip((dx*u+dy*v)/(u*u+v*v), 0., 1.)
        d = np.minimum(d, np.hypot(dx-s*u, dy-s*v))
    return d


def crank(p, n, orig, t, f, maps):
    x, y = orig.T
    vx, h, z = p.T
    for j, side in enumerate((-1, 1)):
        side_mask = vx*side > 0
        inside = side_mask & (abs(x-337) < 18) & (y > 1200)
        tri = f[inside[f].all(1)]
        assert 32 <= len(tri) <= 34
        assert abs(vx[inside]*side-374).max() < .001
        # Map the inboard cheek and the outboard face through one
        # physical plane. The aperture remains the real open slot.
        def project(a, b):
            y = a-243-(b+91)*.58
            x = (a-243)*.58+(b+91)
            return np.stack((x, y), axis=-1)/np.hypot(.58, 1)
        xy = project(h, z)
        assert abs((orig[inside]-[337, 1510])/[.71, 1.34]-xy[inside]).max() < .001
        outer = (side_mask & (abs(abs(vx)-387.4) < .001) &
                 (abs(n[:, 0]) > .9999) & (x < 256) & (h > 68) & (z < 6.01))
        face = inside | outer
        rate = np.array([.735, 1.26])
        centre = np.array([336., 1328.+j*285])
        t[face] = centre+xy[face]*rate
        assert ((t[face] > [318, 1077+285*j]) & (t[face] < [354, 1352+285*j])).all()
        u, v = grid(42, 285)
        u, v = (u-21)/rate[0], (v-256)/rate[1]
        d = boundary_distance(u, v, xy[tri])
        r = np.hypot(u, v)
        # Primer appears at the rubbed edge of the opening. Oil collects
        # against the 8.8 mm head and along the path of the other link.
        fine = field(u, v, 2.2, 1052+j)
        scuff = field(u, v, 6.5, 782+j)
        dry = field(u, v, 18., 621+j)
        edge = bell((d-.38)/1.28)
        exposed = edge*smooth(.12+fine+.22*scuff)
        root = bell((r-8.36)/1.08)
        seat = smooth((12.34-r-.25*scuff)/3.82)
        film = smooth((16.6-r-.85*scuff)/6.1)
        dirt = bell((d-2.15)/2.85)
        shade = 2.7*dry+2.1*scuff+1.6*fine+9*edge+33*exposed-10*dirt
        rgb = [125, 130, 118]+(shade-27*film-24*seat-32*root)[..., None]
        patch(maps, 315, 1072+285*j, rgb,
              135+3*fine+4*scuff-24*edge-23*exposed-21*film,
              76+20*edge+94*exposed+31*seat, 255-66*root-22*seat,
              .04*edge-.091*root+.024*fine-.034*exposed, rate)

        # Each return is mapped by its developed perimeter. The lip
        # carries a narrow light break and a different polish on each side.
        turn = side_mask & (abs(x-750) < 10) & (y > 1800)
        q = orig[turn]-[750, 1900]
        t[turn] = [192, 1203+255*j]+q*[.337, 1.40]
        u, v = grid(10, 255)
        oil = bell((v-128)/16)
        noise = field(u, v*.25, 2.6, 177+j)
        chip = smooth(noise-.13)*smooth((abs(u-5)-1)/2)
        wear = smooth((abs(u-5)-1.4)/1.98)
        rgb = [118, 123, 113]+(2.5*noise+25*wear+22*chip-19*oil)[..., None]
        patch(maps, 187, 1076+255*j, rgb, 129+5*noise-34*wear-20*chip,
              94+58*wear+27*chip, 255-33*oil, .041*wear)
        crown = side_mask & (abs(x-1584) < 39) & (abs(y-1903) < 39)
        assert 12 <= crown.sum() <= 24
        angle = (-.78, .53)[j]
        c, s = np.cos(angle), np.sin(angle)
        t[crown] = [1551, 1903]+(orig[crown]-[1584, 1903])@np.array([[c, s], [-s, c]])
        skirt = side_mask & (abs(x-750) < 10) & (abs(y-1774) < 13)
        t[skirt] = [1649, 1933]+(orig[skirt]-[750, 1774])*[.70, 1.]

def fasteners(name, p, n, orig, t, f):
    # Project the crown in its real plane. Leave the 0.5 mm running
    # clearance on each side of every flat and the 4.75 mm shafts intact.
    x, y = orig.T
    h = abs(p[:, 0])
    if name in FRAMES:
        zone = (abs(x-750) < 14) & (abs(y-1748) < 38)
        cap = zone & (abs(n[:, 0]) > .9999) & (y < 1750)
        bevel = zone & (abs(n[:, 0]) < .9999) & (y < 1750)
        side = zone & (y > 1750)
        assert cap[f].all(1).sum() == (16 if name == FRAMES[0] else 8)
        t[cap] = [1627, 1888]+(orig[cap]-[750, 1723])*(4*6.42/12)
        t[bevel] = [1627, 1933]+(orig[bevel]-[750, 1720.5])*[.62, 1.65]
        t[side] = [1605, 1933]+(orig[side]-[750, 1773])*[.60, .74]
    seats = {
        FRAMES[0]: [(387.4, 0, 0), (398, 18, -64)],
        FRAMES[1]: [(387.4, 0, 0)],
        BULK: [(386.4, 33, 497), (397, 60, 399)],
        ROCKER: [(386.4, 243, -91)],
    }
    for start, up, aft in seats[name]:
        d = h-start
        local = p[:, 1:]-[up, aft]
        r = np.linalg.norm(local, axis=1)
        pin = (abs(d-4.6) < 4.61) & (abs(r-4.75) < .001)
        assert pin[f].all(1).sum() == 40
        t[pin] = [1649, 1933]+(orig[pin]-[896, 128])*[.057, .093]
        if name in FRAMES:
            continue
        nut = (d > 9.09) & (d < 11.41) & (abs(r-7) < .001)
        assert nut[f].all(1).sum() == 40
        face = nut & (d > 11) & (abs(n[:, 0]) > .999)
        back = nut & (d < 11) & (abs(n[:, 0]) > .999)
        flank = nut & ~(face | back)
        xy = local[face, ::-1]*[-1, 1]
        t[face] = [1627, 1888]+xy*(4*6.42/7)
        t[flank] = [1605, 1933]+(orig[flank]-[1152, 128])*[.056, -.071]
        t[back] = [1605, 1933]+(orig[back]-[1152, 128])*.35


def fixed(p, n, orig, t, f, maps):
    welded = groups(p, f)

    def piece(point):
        j = np.argmin(np.linalg.norm(p-point, axis=1))
        assert np.linalg.norm(p[j]-point) < .001
        tag, = np.unique(welded[(f == j).any(1)])
        return f[welded == tag]

    for j, side in enumerate((-1, 1)):
        # The long post is a tapered octagon. Develop its narrow rolled
        # corners separately from the broad front mounting face.
        tri = piece([374*side, 72, 391])
        ids = np.unique(tri)
        ends = (abs(p[ids, 1]-72) < .001) | (abs(p[ids, 1]+102.9) < .001)
        cap = ids[ends & (abs(orig[ids, 1]-128) < 118)]
        web = np.setdiff1d(ids, cap)
        order = (orig[web, 0]-1801)/29.75
        assert abs(order-np.rint(order)).max() < .001
        width = [3, 7, 10, 15, 18, 23, 26, 41, 44]
        t[web, 0] = 192+54*j+(72-p[web, 1])*.266
        t[web, 1] = 1596+np.take(width, np.rint(order).astype(int))
        t[cap] = [213+54*j, 1608]+(orig[cap]-[1920, 128])*.21
        u, v = grid(54, 47)
        noise = field(u, v, 2.8, 804+j)
        flank = np.minimum.reduce([abs(v-w) for w in (4, 9, 16, 24, 42)])
        rub = bell(flank/1.31)
        chip = rub*smooth(noise-.25)
        heel = smooth((u-41)/9)
        # Retain the service-grey base and metal response of the
        # surrounding installation. The screw has a full-resolution
        # machined rim already. Keep the pressing clean beneath it.
        rgb = [110, 118, 124]+(1.6*noise+8*rub+16*chip-8*heel)[..., None]
        patch(maps, 188+54*j, 1596, rgb, 132-18*rub-19*chip+3*noise,
              57+19*rub+79*chip, 255-14*heel, .019*rub+.006*noise)
        # Contrast the dark bearing carrier against the thinner cheek.
        for k, point in enumerate(([367*side, 46, 503], [362*side, 29, 512])):
            idx = np.unique(piece(point))
            c = 128 if not k else 1920
            sy = 1480+140*(2*j+k)
            xy = orig[idx]-[c, 128]
            roll = abs(n[idx, 0]) < .99
            xy[roll] = xy[roll, ::-1]
            t[idx] = [896.8, sy+70]+xy*[.018, .525]
            u, v = grid(10, 140)
            edge = bell((abs(u-5)-2.44)/.78)
            fine = field(u, v*.27, 2.5, 621+2*j+k)
            rgb = [81, 87, 93]+(17*k+1.7*fine+19*edge)[..., None]
            patch(maps, 892, sy, rgb, 129+4*fine-22*edge, 87+42*edge, 255., .032*edge)

def countersinks(maps):
    # The 20 flush heads on the raked doubler and the 8 on its adjacent
    # runners use these two dies. Keep their pitch, radius and clocking.
    # Resolve a dark centre, four constant-width tangs and a distinct
    # burnished annulus even on the narrower 15 by 24 texel impressions.
    from cross_strips import ALONG, CENTRES, WIDTH
    for i in (1, 2):
        x, y = grid(28, 36)
        u, v = (x-14)/WIDTH[i], (y-18)/ALONG
        a = np.deg2rad((10, 57.5)[i-1])
        dx = abs(np.cos(a)*u-np.sin(a)*v)
        dy = abs(np.sin(a)*u+np.cos(a)*v)
        r = np.hypot(u, v)
        rim = bell((r-4.13)/.32)
        cut = bell((r-4.96)/.39)
        head = smooth((4.90-r)/.65)
        d = np.maximum(np.minimum(dx, dy)-.64, np.maximum(dx, dy)-2.84)
        cross = smooth(.5-d/.54)
        glint = bell((d-.32)/.23)
        rgb = blend([91, 99, 107], [129, 133, 134], head)
        rgb += (18*rim-44*cut+14*glint)[..., None]
        rgb = blend(rgb, [37, 41, 45], cross)
        z = .12*head+.052*rim-.14*cut-.34*cross
        patch(maps, 530, int(CENTRES[i])-18, rgb,
              143-38*head-24*rim+42*cross, 31+141*head-56*cross,
              255-108*cut-121*cross, z, (WIDTH[i], ALONG))


def apply(a, sheet, repack):
    isolation(a)
    maps = [sheet(a, i) for i in (21, 22, 23)]
    reserve(maps[2], [(111, 106, 93), (130, 124, 105), (145, 139, 119),
                      (160, 153, 130), (171, 164, 139), (182, 175, 151),
                      (194, 186, 165), (202, 197, 183)])
    reserve(maps[1], [(255, 77, 195), (255, 89, 196), (255, 97, 173),
                      (255, 111, 144), (255, 119, 117), (255, 124, 87),
                      (255, 131, 60), (255, 157, 40),
                      (255, 122, 99), (255, 125, 98), (255, 128, 98),
                      (255, 131, 98), (255, 134, 98), (255, 137, 97)])
    bearings(maps)
    arms(a, maps)
    countersinks(maps)
    for name in (ROCKER, BULK, *FRAMES):
        key = name, SHELL
        p, n, t, f = a.unpack(key)
        orig = t.copy()
        fasteners(name, p, n, orig, t, f)
        if name == ROCKER:
            crank(p, n, orig, t, f, maps)
        if name == BULK:
            fixed(p, n, orig, t, f, maps)
        a.put(key, p, n, t, f)
