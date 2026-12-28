# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 selective jettison cup and four red vertical panel guards.

Owner 15 shows a narrow reflective lip returning into a dark well.
Owner views 14 and 17 inform the flat pressing and folded shoulders. Manual
1-19 and 1-20 govern the installations. Finish and radii are estimates.
All lengths in local glTF mm.
"""
import numpy as np

from land_stock import zip_sectors
from rotary_fits import read
from turning import circle


PANEL = 'Pilot_Panels', 'F2_Finishes'
RED = 'Anodized protection cup'
BASE = 'Black oxide steel'
BORE = 'FS_37038_INSIGNIA_FLAT_BLACK'
GUARDS = ('master_arm_guard', 'cabin_press_guard',
          'radar_recon_override_guard', 'comm_nav_override_guard')


def enamel(a, sheet):
    # The 32 px square is the existing anodized cup cell. Develop the
    # section down the tile, with continuous colour across each repeat.
    # The satin foot sits below the rolled edge and the black plunger
    # guide interrupts the darker return at the bottom of the well.
    for key in a.parts:
        if not isinstance(key, tuple) or key[1] != PANEL[1]:
            continue
        uv, f = a.unpack(key)[2:]
        hit = ((uv[f].max(1) > [1324, 172]) & (uv[f].min(1) < [1356, 204])).all(1)
        assert hit.sum() == (114 if key == PANEL else 0), key
    # Developed ordinate, sRGB, occlusion, roughness and metal fraction.
    stops = np.array([
        [177,  83, 18, 24, 217,  91, 128],
        [180, 109, 24, 31, 252,  73, 122],
        [184, 113, 25, 32, 255,  69, 123],
        [186, 134, 37, 44, 255,  50, 154],
        [188, 115, 25, 33, 255,  61, 128],
        [191,  87, 18, 25, 227,  83, 121],
        [194,  50, 14, 19, 198, 103, 101],
        [197,  66, 17, 23, 229,  98, 101],
        [199,  35, 13, 17, 192, 117,  79],
    ])
    for y in range(172, 204):
        row = [round(np.interp(y+.5, stops[:, 0], col)) for col in stops.T[1:]]
        for layer, rgb in ((29, row[:3]), (28, row[3:])):
            sheet(a, layer).paste(tuple(rgb), (1324, y, 1356, y+1))


def cup(a, repack):
    # Recover the dimensions in avionics.selective about the installed
    # spindle. Keep all surviving meridians on the three 24-sided lip
    # courses. The rear and inner lands meet 20 equally spaced chords.
    node, = (q for q in a.doc['nodes'] if q['name'] == 'select_jett_btn')
    origin = 1000*np.array(node['translation'])
    block, runs = read(a, PANEL)
    d = block[:, :3]-origin
    r = np.hypot(d[:, 0], d[:, 1])
    selected = (r < 12.) & (d[:, 2] > -2.81) & (d[:, 2] < 7.82)
    old = block[selected, :3]
    for role, count in ((BASE, 35), (RED, 114), (BORE, 29)):
        f = runs[role]
        replace = selected[f].all(1)
        if role == BORE:
            # Leave every original 4.17 mm journal facet and its mapping.
            replace &= (r[f] > 5.).any(1)
        assert replace.sum() == count
        runs[role] = f[~replace]

    # Samples per turn, radius, depth from the plunger, normal angle
    # from radial, and chart ordinate. Preserve the original gauge and
    # the height of the crown. Break the normal at the oxide and floor.
    def course(count, radius, depth, angle, ordinate, oxide=False):
        axis = circle(count)
        p = origin + radius*axis + [0., 0., depth]
        delta = np.linalg.norm(p[:, None]-old, axis=2)
        match = delta.min(1) < .001
        if count == 16 or (oxide and depth < -2.):
            assert match.all()
        p[match] = old[delta[match].argmin(1)]
        theta = np.deg2rad(angle)
        n = np.cos(theta)*axis + [0., 0., np.sin(theta)]
        index = (np.arange(4)[:, None]*(count//4) + np.arange(count//4+1)) % count
        u = np.linspace(1108., 1124., count//4+1) if oxide else np.linspace(1329., 1351., count//4+1)
        return np.c_[p[index.ravel()], n[index.ravel()], np.tile(u, 4),
                     np.full(index.size, ordinate)]

    def strip(role, rows):
        nonlocal block
        start = len(block)
        faces = []
        for low, high in zip(rows, rows[1:]):
            m, n = len(low)//4-1, len(high)//4-1
            for j in range(4):
                bases = (start+j*(m+1), start+len(low)+j*(n+1))
                for tri in zip_sectors(m, n):
                    faces.append([bases[i]+k for i, k in tri])
            start += len(low)
        runs[role] = np.vstack((runs[role], faces))
        block = np.vstack([block, *rows])

    slope = np.degrees(np.arctan2(.68, 1.75))
    strip(BASE, [course(20, 11.92, -2.80, slope, 181, True),
                 course(20, 11.24, -1.05, slope, 191, True)])
    strip(RED, [course(20, 11.24, -1.05,   0., 177),
                course(24, 11.22,  7.51,  13., 184),
                course(24, 10.94,  7.81,  79., 186),
                course(24, 10.28,  7.62, 156., 188),
                course(20, 10.26,   .93, 180., 194)])
    floor = np.degrees(np.arctan2(10.26-4.17, -.26))
    strip(RED, [course(20, 10.26, .93, floor, 194),
                course(16,  4.17, .67, floor, 199)])
    for row in a.parts[PANEL]['extras']['source_runs']:
        row[1] = len(runs[row[0]])
    f = np.vstack(list(runs.values()))
    repack(a, PANEL, *np.split(block, [3, 6], axis=1), f, np.ones(len(f), bool))


def pressings(a):
    keys = [(name, 'F2_hardware_Paint_PBR') for name in GUARDS]
    attrs = [a.parts[k]['attributes'] for k in keys]
    source, = {q['NORMAL'] for q in attrs}
    # The four fuel shutoffs retain their unaltered normal stream. Split
    # only the normals of the four red switches, sharing the new copy.
    spec = a.doc['accessors'][source]
    view = a.doc['bufferViews'][spec['bufferView']]
    for q in attrs:
        q['NORMAL'] = len(a.doc['accessors'])
    a.doc['accessors'].append(dict(spec, bufferView=len(a.doc['bufferViews'])))
    a.doc['bufferViews'].append(dict(view, byteOffset=len(a.blob)))
    assert view['byteLength'] == 340*12 and len(a.blob) % 4 == 0
    a.blob += a.array(source).tobytes()
    for key in keys:
        v, n, t, f = a.unpack(key)
        assert len(f) == 332
        # Use a single shade from the existing darker interior strip.
        # The outer cheeks and sheared edges read the clean enamel left
        # by flare_channel.red. The 60 face triangles, Master Arm arrow
        # and contact wear keep their original UVs.
        back = t[:, 0] > 900.
        inner = back & (abs(v[:, 0]) < 7.11) & (abs(n[:, 0]) > .1)
        assert back[f].all(1).sum() == back[f].any(1).sum() == 272
        assert inner[f].all(1).sum() == inner[f].any(1).sum() == 114
        outer = back & ~inner
        t[inner] = [1076., 1638.] + (t[inner]-[1077.5, 1638.])[:, ::-1]*[-.29, .42]
        t[outer] = [336., 1680.] + .49*(t[outer]-[1077.5, 1638.])

        # Exact cheek plane on the flats and tangent along both seams.
        # Each 90 degree shoulder turns through a 45 degree middle row.
        side = abs(n[:, 0]) > .92
        n[side, 0] = np.sign(n[side, 0])
        n[side, 1:] = 0.
        turn = (abs(n[:, 0]) > .1) & ~side
        q = n[turn]
        flat = abs(v[turn, 0]) < 6.3
        assert np.all(abs(abs(v[turn, 0][flat])-6.19) < .001)
        crown = abs(q[:, 2]) < .30*np.hypot(q[:, 1], q[:, 2])
        q[crown, 2] = 0.
        q[:, 0] = np.where(flat, 0., np.sign(q[:, 0])/np.sqrt(2.))
        q[:, 1:] *= (np.sqrt(1.-q[:, 0]**2)/np.hypot(q[:, 1], q[:, 2]))[:, None]
        n[turn] = q
        a.put(key, v, n, t, f)


def apply(a, sheet, repack):
    enamel(a, sheet)
    cup(a, repack)
    pressings(a)
