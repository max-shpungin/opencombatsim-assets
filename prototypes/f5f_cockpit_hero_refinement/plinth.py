# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 console fastener seats and formed ACQ base. Local glTF mm.

Use the existing AJ5 crown and case interfaces. Owner 03, 19, 20
and 23 guide the rubbed black hardware and the softened controller.
Hidden turns and finish intensity are estimates.
"""
import numpy as np
from PIL import Image

from generate import unit
import quadrants
from quadrants import Batch, F, H, join, place


ORIGIN = np.array([-384., -480., -194.])


def pressing():
    # Use five intervals around the exposed lip and seven on the
    # inboard side. Keep the full 11.20 mm grommet inside every flat.
    angle = np.deg2rad(np.arange(12)*30.-75.)
    radial = np.c_[np.cos(angle), np.sin(angle)]
    ring = 5.84 * radial
    assert np.linalg.norm((ring+np.roll(ring, 1, axis=0))*.5, axis=1).min() > 5.60
    top = np.c_[ring, np.zeros(12)]
    fan = np.array([(0, i, i+1) for i in range(1, 11)])
    lid = (top, np.tile([0., 0., 1.], (12, 1)), [68.5, 992.5]+ring*[8, -8], fan)

    # The two middle feet bear inside the rail. Return each end to
    # the acrylic, inside its 3.7725 mm ledge. The old two-point foot
    # leaned back under the screw and missed the rail on both sides.
    sides = np.vstack([top[:6], [3.53, -4.02, -5.75], [5.44, -1.82, -5.75],
                       [5.44, 1.82, -5.75], [3.53, 4.02, -5.75]])
    facets = np.array([(0, 6, 1), (1, 6, 7), (1, 7, 2), (2, 7, 8),
                       (2, 8, 3), (3, 8, 4), (4, 8, 9), (4, 9, 5)])
    upper = unit(np.c_[radial[:6], np.full(6, .54)])
    lower = unit([[.59, -.80, -.075], [.94, -.33, -.075], [.94, .33, -.075], [.59, .80, -.075]])
    uv = np.vstack([np.c_[np.linspace(16, 118, 6), np.full(6, 1070)],
                    np.c_[[27, 52, 82, 107], np.full(4, 1096)]])
    return join(lid, (sides, np.vstack([upper, lower]), uv, facets))


def rails(b, a, rear):
    h, d, u, g = a.unpack((b.key[0], H))
    center = np.linalg.norm(u-[1544.5, 104.5], axis=1)<.001
    rail = abs(abs(abs(h[:, 0])-355)-136.525/2)<.001
    heads = np.flatnonzero(center&rail)
    assert len(heads) == (52 if rear else 64)
    band = ((b.t[:, 0]>8)&(b.t[:, 0]<128)&(b.t[:, 1]>932)&(b.t[:, 1]<1116))
    mask = band[b.f].all(1)
    assert not (band[b.f].any(1)&~mask).any()
    die = pressing()
    patches = []
    for i in heads:
        up = d[i]
        across = np.array([np.sign(h[i, 0]-355*np.sign(h[i, 0])), 0., 0.])
        basis = np.array([across, np.cross(up, across), up])
        origin = h[i]-1.15*up
        rim = np.unique(g[(g==i).any(1)])
        p = (h[rim[rim!=i]]-origin)@basis.T
        assert (abs(p[:, 2])<.001).all()
        assert (abs(np.linalg.norm(p[:, :2], axis=1)-4.75)<.001).all()
        patches.append(place(die, basis.T, origin))
    b.replace(mask, join(*patches), 'Black oxide steel')


def ends(b, a, rear):
    # The original legends stop 1.95 mm short of the sides. The
    # short bevel begins before the last 0.32 mm of the AJ5 rim.
    # Continue the flat up to 1.34 mm from each end before the roll.
    h, _, u, g = a.unpack((b.key[0], H))
    for origin, angle, w, length in quadrants.boxes(rear):
        R = quadrants.plate_frame(angle)
        x, y, z = ((b.v-origin)@R).T
        pick = (abs(abs(x)-w/2+2.45)<.001) & (abs(abs(y)-length/2+1.14)<.001)
        pick &= (abs(z+.38)<.001) & (abs(b.t[:, 1]-1392)<.01)
        assert pick.sum() == 4
        b.v[pick] += np.c_[.10*np.sign(x[pick]), -.20*np.sign(y[pick]), np.full(4, .38)]@R.T
        b.n[pick] = unit(np.c_[.11*np.sign(x[pick]), .28*np.sign(y[pick]), np.ones(4)])@R.T
        b.t[pick, 1] = 1399
        x, y, z = ((h-origin)@R).T
        heads = (np.linalg.norm(u-[1544.5, 104.5], axis=1)<.001) & (abs(z-1.15)<.001)
        heads &= (abs(x)<w/2) & (abs(y)<length/2)
        assert heads.sum() == 2
        rim = np.unique(g[heads[g].any(1)])
        rim = rim[~heads[rim]]
        assert (abs(z[rim])<.001).all()
        assert (abs(y[rim])<length/2-1.50).all()
        assert (abs(x[rim])<w/2-2.45).all()


def lacquer(a, sheet):
    # Check every painted triangle including the padding, before
    # touching either the ACQ ink or the narrow gap between its rolls.
    for key in a.parts:
        if not isinstance(key, tuple) or key[1] not in (F, H):
            continue
        _, _, uv, faces = a.unpack(key)
        lo, hi = ((95, 628), (114, 753)) if key[1]==F else ((1640, 214), (1824, 303))
        tri = uv[faces]
        hit = (tri.min(1)<hi).all(1) & (tri.max(1)>lo).all(1)
        if hit.any():
            assert key[1] == H and key[0] in ('Pilot_Panels', 'Instructor_Panels')
            assert hit.sum()==2
            assert np.allclose(tri[hit].min((0, 1)), [1648.5, 222.5])
            assert np.allclose(tri[hit].max((0, 1)), [1816.5, 294.5])

    # The 16 px/mm ACQ die and its 1.64 x 1.32 px/mm painted socket
    # meet on one plane. Match the black lacquer right up to the ink.
    # Keep every antialiased sample and the relief around the letters.
    rect = (1640, 214, 1824, 303)
    base = sheet(a, 2)
    paint = np.asarray(base.crop(rect).convert('RGB'))
    unmarked = (paint==[29, 31, 34]).all(2)
    assert unmarked.sum()==14133
    tile = np.array(base.crop(rect))
    palette = np.array(base.getpalette()).reshape(-1, 3)
    tile[unmarked] = np.where((palette==[27, 29, 31]).all(1))[0][0]
    base.paste(Image.frombytes('P', tile.shape[::-1], tile.tobytes()), rect)
    response = sheet(a, 1)
    data = np.array(response.crop(rect))
    assert (data[unmarked]==[252, 110, 48]).all()
    data[unmarked] = [255, 137, 24]
    response.paste(Image.fromarray(data), rect)
    assert (np.array(base.crop(rect).convert('RGB'))[~unmarked]==paint[~unmarked]).all()

    # Moulded rubber pressing. Satin on the raised shoulder, matte
    # on the flat. Both stations use the same vulcanised section.
    for x in range(95, 114):
        v, r = [int(np.rint(np.interp(x, [99, 102, 106, 110], s)))
                for s in ([14, 20, 29, 19], [191, 171, 133, 177])]
        for i, rgb, flat in ((29, (v, v+3, v+7), (19, 22, 26)),
                             (28, (255, r, 0), (255, 177, 0)),
                             (30, (128, 128, 255), (128, 128, 255))):
            pic = sheet(a, i)
            pic.paste(rgb, (x, 628, x+1, 724))
            pic.paste(flat, (x, 724, x+1, 753))


def plinth(b):
    # Keep the bearing surface at -26.40. The bottom rolls under
    # the panel at -30.40. Use the actual top of the console and the
    # existing footprint of the pad, easing each corner in plan.
    p = b.v-ORIGIN
    x, y, z = p.T
    base = (abs(x)<29)&(abs(z)<44)&(abs(y+28.40)<2.1)&(abs(b.t[:, 0]-359)<1.1)
    cut = base[b.f].all(1)
    old = p[b.f[cut]].reshape(-1, 3)
    assert np.allclose(old.min(0), [-28, -30.4, -43.7375], atol=.001)
    assert np.allclose(old.max(0), [28, -26.4, 42.2625], atol=.001)
    vertices, normals, uv, faces = [], [], [], []
    profile = [(-30.52, .38, -42, 99), (-29.83, 0, -6, 102),
               (-27.24, 0, 18, 106), (-26.40, .84, 90, 110)]
    for quarter in range(4):
        a = np.deg2rad(quarter*90 + np.array([0, 45, 90, 90]))
        direction = np.c_[np.cos(a), -np.sin(a)]
        center = np.sign(direction[1])*[24.82, 39.82]
        centers = np.tile(center, (4, 1))
        centers[-1, quarter%2]*=-1
        start = len(vertices)
        for j, (height, inset, roll, u) in enumerate(profile):
            c, s = np.cos(np.deg2rad(roll)), np.sin(np.deg2rad(roll))
            section = centers + (3.18-inset)*direction
            vertices.extend(np.c_[section[:, 0], np.full(4, height), section[:, 1]-.7375])
            normals.extend(np.c_[direction[:, 0]*c, np.full(4, s), direction[:, 1]*c])
            uv.extend(np.c_[np.full(4, u), [639, 642, 645, 713]])
            if j:
                for i in start+4*(j-1)+np.arange(3):
                    faces.extend([(i, i+1, i+4), (i+4, i+1, i+5)])
    v = np.array(vertices)
    cap = v.reshape(4, 4, 4, 3)[:, -1, :3].reshape(-1, 3)
    top = (cap, np.tile([0., 1., 0.], (12, 1)), [104.5, 738]+cap[:, [0, 2]]*[.17, .21],
           np.array([(0, i, i+1) for i in range(1, 11)]))
    mesh = join((v, np.array(normals), np.array(uv), np.array(faces)), top)
    mesh[0][:] += ORIGIN
    b.replace(cut, mesh, 'Black rubber')


def cheek(b):
    # Between the ramp and the sole, a single chord crossed a 45 degree
    # change of tangent. Roll the three free sections into the cheek.
    # Keep the two end chords intact, including the underside seam.
    p = b.v-ORIGIN
    x, y, z = p.T
    region = (x>21)&(z<-25)&(y<12)&(b.t[:, 1]<700)
    run = np.repeat(*zip(*b.runs))=='Palm casting enamel'
    cut = run & region[b.f].all(1)
    assert cut.sum()==8
    old = np.unique(b.f[cut])
    assert len(old)==10
    sides = old[np.argsort(x[old])].reshape(2, 5)
    sides = np.array([ids[np.argsort(-y[ids])] for ids in sides])
    va, vb = b.v[sides]
    na, nb = b.n[sides]
    ua, ub = b.t[sides]
    delta = vb-va
    length = np.linalg.norm(delta, axis=1, keepdims=True)

    def tangent(d):
        return unit(delta-d*(delta*d).sum(1, keepdims=True))*length

    rows = []
    for s in (0, .25, .50, .75, 1):
        r = 1-s
        v = r*va+s*vb+s*r*(r*tangent(na)-s*tangent(nb)+(s-r)*delta)
        n = unit(r*na+s*nb)
        rows.append(np.c_[v, n, r*ua+s*ub])
    pts = np.array(rows).transpose(1, 0, 2)
    # Use the complete five-point sections only in the interior. Fans
    # terminate inside the original chord to avoid T-junctions.
    blocks = np.vstack((pts[0, [0, -1]], pts[1:-1].reshape(-1, 8), pts[-1, [0, -1]]))
    faces = [(0, 1, 4), (0, 4, 3), (0, 3, 2), (1, 5, 4), (1, 6, 5)]
    for j in (2, 7):
        for i in range(j, j+4):
            faces.extend([(i, i+1, i+6), (i, i+6, i+5)])
    faces.extend([(14, 18, 17), (13, 14, 17), (12, 13, 17), (14, 15, 18), (15, 16, 18)])
    f = np.array(faces)
    q = blocks[f, :3]
    geom = unit(np.cross(q[:, 1]-q[:, 0], q[:, 2]-q[:, 0]))
    assert (geom[:, None]*blocks[f, 3:6]).sum(2).min()>.52
    for precision in ('float32', 'float16'):
        uv = blocks[f, 6:].astype('float32').astype(precision).astype(float)
        assert (np.linalg.det(np.diff(uv, axis=1))<0).all()
    b.replace(cut, (blocks[:, :3], blocks[:, 3:6], blocks[:, 6:], f), 'Palm casting enamel')


def apply(a, sheet, repack):
    lacquer(a, sheet)
    for rear, station in enumerate(('Pilot_Panels', 'Instructor_Panels')):
        b = Batch(a, (station, F))
        rails(b, a, rear)
        ends(b, a, rear)
        cheek(b)
        plinth(b)
        b.end()
