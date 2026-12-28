# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 lumbar binding and loaded seat pan. Eye-relative millimetres.

The sewn roll, soft cheek and cotton rib follow studies 32 and 35.
Fig 1-70 shows the latched configuration. Local deflection of the cloth
and the creases at the keepers are inferred from the installed hardware.
"""
import numpy as np

from generate import unit
from seatwork import finish, neutral
from tread import bell, field, indexed, smooth


def bridge(a, b, along):
    # Walk the shorter projected diagonal when the row densities differ.
    i = j = 0
    while i+1 < len(a) or j+1 < len(b):
        if j+1 == len(b) or (i+1 < len(a) and
                             along[a[i]]+along[a[i+1]] <= along[b[j]]+along[b[j+1]]):
            tri = a[i], a[i+1], b[j]
            i += 1
        else:
            tri = a[i], b[j+1], b[j]
            j += 1
        if len(set(tri)) == 3:
            yield tri


def lumbar_chart(p, rear):
    # Unfold both returns from the welt. Carry the same continuous
    # projection across the old cap split, including its long diagonals.
    x, y, z = p.T
    h = z+687+16*(x/180)**2
    d = y+.12*h-19*(x/180)**2+1.52*np.sin((x+12*rear)*.038)
    d += 3.81*bell((abs(x)-86)/48)*bell((h-46)/39)
    arc = .46*np.maximum(0, 28-abs(d+60.5))
    return np.c_[512.5+(.67-1.34*rear)*x*(1+arc/187), 225-.389*h*(1+arc/80)]


def roll(job, p, n, t, f, keep, part, rear):
    faces = part([-187, -119.55, -779.02])
    ids = np.unique(f[faces])
    skin = ids[t[ids, 0] < 1024]
    t[skin] = lumbar_chart(p[skin], rear)
    assert np.all((t[skin] > [373, 184]) & (t[skin] < [653, 265]))
    # Replace the two 45 degree chords only at the upper turns. Keep
    # the cap outlines, the supported spine and the original lower tuck.
    q = p[f[faces]]
    use = (abs(q[:, :, 0]) > 125).all(1) & (q[:, :, 2] > -700).all(1)
    # The transverse cap ends at x=161 aft and 163 forward.
    reach = abs(q[:, :, 0]).max(1)
    use &= (abs(reach-161) > .01) & (abs(reach-163) > .01)
    assert use.sum() == 64
    keep[faces[use]] = False
    # Transverse profiles from ejection_seat.upholstery. Both stations
    # retain the initial bias of their sewn faces at every join.
    profile = [(26, -112, 2), (13, -98, 3), (5, -87, 4), (1, -72, 5),
               (0, -62, 6), (0, -59, 6), (4, -47, 5), (11, -40, 4), (24, -36, 2)]
    for side in (-1, 1):
        rows = []
        for inset, depth, count in profile:
            def shape(theta):
                r = 43-.77*inset
                x = side*(187-inset-r+r*np.sin(theta))
                h = 80.5-inset-r+r*np.cos(theta)
                bias = np.sin((x+12*rear)*.038)
                y = depth-.12*h+19*(x/180)**2-1.52*bias
                y -= 3.81*bell((abs(x)-86)/48)*bell((h-46)/39)
                z = -687+h-16*(x/180)**2+1.9*bias+.89*np.sin((x-.65*h)/16)
                return np.c_[x, y, z]

            original = shape(np.linspace(0, np.pi/2, 3))
            ref = ids[np.linalg.norm(original[:, None]-p[ids], axis=2).argmin(1)]
            assert np.max(abs(original-p[ref])) < .001
            angle = np.linspace(0, np.pi/2, count+1)
            ring = shape(angle)
            ring[::count] = p[ref[::2]]
            if count % 2 == 0:
                ring[count//2] = p[ref[1]]
            a = angle*2/np.pi
            normal = unit(np.stack([np.interp(a, [0, .5, 1], col)
                                    for col in n[ref].T], axis=1))
            rows.append(np.c_[ring, normal, a])

        for j, (left, right) in enumerate(zip(rows, rows[1:])):
            block = np.vstack([left, right])
            idx = np.arange(len(block))
            tri = list(bridge(idx[:len(left)], idx[len(left):], block[:, 6]))
            if j == 4:
                # Three millimetre binding, with the lockstitch along the arc.
                uv = np.c_[1532.125+side*(.5-block[:, 6])*215.25,
                           np.where(idx < len(left), 2004.71, 1987.79)]
            else:
                uv = lumbar_chart(block[:, :3], rear)
            job.patch(block[:, :3], block[:, 3:6], uv, np.array(tri)[:, ::side])


def linen(a, sheet):
    # Broad pulls from the corners and compressed nap under the web.
    # No periodic yarn at this sampling density.
    y, x = np.indices((97, 296))
    u, h = (x-147.5)/.67, (49-y)/.389
    cloud = field(u, h, 28, 853)+.3*field(u, h, 10, 412)
    folds = 0.
    for sign, level, angle, length in [(-1, 43, -.54, 29), (-1, 30, -.25, 18),
                                        (-1, -21, .37, 22), (1, 37, -.65, 20),
                                        (1, -26, .45, 33), (1, -39, .68, 18)]:
        d = 178-sign*u
        w = h-level-angle*d+.003*d*d+1.1*np.sin(.17*d+level)
        folds += bell((d-14)/length)*(.73*bell((w-6)/5)-bell(w/3.5))
    press = bell((u-68-.27*h)/22)+.81*bell((u+75+.25*h)/23)
    press *= bell((h-17)/56)
    shade = 130+1.53*cloud+8*folds-6.6*press
    finish(a, sheet, 365, 176, shade[:, :, None]+[0, 0, -3],
           181-12*press+1.8*cloud, 0, .45*folds-.44*press+.023*cloud)
    neutral(a, sheet, 365, 176, shade, range(121, 140, 3), [0, 0, -3])


def mattress(job, p, n, t, f, keep, part, rear):
    # Retain the surrounding pan, its piping and the notch. Set a
    # fitted strip inside its original boundary, sampled more densely
    # beneath the release tongue, belt eyes and two free fabric spans.
    group = part([-191, -55, -790])
    x, y, z = p[f[group]].transpose(2, 0, 1)
    patch = group[((x > -121) & (x < 139) & (y > 54) & (y < 144) &
                   (z > -760)).all(1) & (y.min(1) < 120)]
    ids = np.unique(f[patch])
    assert len(patch) == 32 and len(ids) == 29
    keep[patch] = False
    outer = ids[(abs(p[ids, 1]-99) > 5) | (p[ids, 0] < -110) | (p[ids, 0] > 122)]
    outer = outer[p[outer, 0].argsort()]
    rim = p[outer]
    ends = np.where(abs(rim[:, 1]-99) < 5)[0]
    assert len(ends) == 2

    # Molded rise on either side of the box. The tongue reaches lower
    # than the buckle back. The fabric is supported under both surfaces.
    across = [-107, -96, -85, -68, -44, -29, -18, 9, 24, 35, 63, 86, 107]
    station = [[85, 85, 85, 83, 80, 79, 78, 78, 79, 84, 81, 79, 79],
               [103, 103, 103, 103, 103, 98, 98, 98, 98, 103, 103, 103, 103],
               [125, 125, 125, 126, 129, 126, 126, 126, 126, 129, 125, 121, 121]]
    height = [[745.48, 746.2, 746.67, 745.69, 744.7, 748.91, 748.95, 748.95,
               748.93, 744.5, 744.97, 745.7, 744.59],
              [744.52, 745.51, 745.83, 744.57, 744.1, 748.94, 748.94, 748.94,
               748.94, 743.94, 744.66, 745.13, 744.53],
              [743.71, 744.88, 744.47, 743.826+.062*rear, 743.57, 746.11, 746.11, 746.11,
               746.11, 743.61, 744.24, 744.73, 743.62+.31*rear]]
    contact = np.c_[np.tile(across, 3), np.ravel(station), -np.ravel(height)]
    # Follow the original pan chart. A split on the far notch belongs
    # to the surrounding roll, outside this patch.
    uv = [256+512*rear, 650]+(contact[:, :2]-[0, 110])*[991/820, -991*748/(410*1024)]
    q = np.vstack([rim, contact])
    rows = [np.where(rim[:, 1] < 75)[0]]
    for row in np.arange(len(outer), len(q)).reshape(3, -1):
        rows.append(np.r_[ends[0], row, ends[1]])
    rows.append(np.where(rim[:, 1] > 126)[0])
    tri = np.array([face for a, b in zip(rows, rows[1:]) for face in bridge(a, b, q[:, 0])])
    h = q[tri]
    normals = unit(np.cross(h[:, 1]-h[:, 0], h[:, 2]-h[:, 0]))
    assert normals[:, 2].min() > .70
    sums = np.zeros_like(q)
    for j in range(3):
        np.add.at(sums, tri[:, j], normals)
    m = unit(sums)
    m[:len(outer)] = n[outer]
    job.patch(q, m, np.vstack([t[outer], uv]), tri)


def pressure(a, sheet, rear):
    # Close weave bunches beyond the load. Keep the independent pan
    # nap and the outer piping of settling.covers. These are developed
    # millimetres in each station's own 512 x 748 panel.
    y, x = np.indices((199, 352))
    u = (x-176)*820/991
    v = 110+(650-548-y)*410*1024/(991*748)
    edge = smooth((144-abs(u))/16)*smooth((v-53)/11)*smooth((165-v)/13)
    buckle = bell(np.maximum(0, abs(u+3)-29)/7)*bell(np.maximum(0, abs(v-109)-17)/7)
    tongue = bell(np.maximum(0, abs(u+3)-20)/6)*bell(np.maximum(0, abs(v-84)-12)/5)
    pressure = np.maximum(buckle, tongue)
    fold = 0.
    for sign in (-1, 1):
        # Two load points where each steel keeper bears, then the tape.
        dx = sign*(u+3)-42
        corners = bell((abs(v-105)-22)/5)*bell(np.maximum(0, abs(dx)-12)/6)
        track = np.where(sign < 0, 108+rear, 100+2*rear)
        strap = bell(np.maximum(0, abs(v-track)-16)/6)*bell((dx-48)/27)
        pressure = np.maximum(pressure, np.maximum(corners, .77*strap))
        for j, (base, side, length) in enumerate(((128, 38, 21), (128, 51, 12),
                                                  (82, 44, 17), (119, 98, 11))):
            offset = np.sin(2.5*j+sign*rear+.94*sign)
            reach = (v-base)*(1-2*(j == 2))
            w = sign*(u+3)-side-(.39+.47*offset)*reach+.005*reach**2
            fold += bell((reach-4)/(length+3*offset))*(.64*bell((w-3.8)/3.7)-bell(w/2.35))
    press = edge*pressure
    fold *= edge
    dv, du = np.gradient(1.04*fold-1.7*press)
    for layer in (9, 10, 11):
        left = 80+512*rear
        tile = sheet(a, layer)
        rgb = np.array(tile.crop((left, 548, left+352, 747)).convert('RGB')).astype(float)
        if layer == 9:
            change = np.stack([-du, dv, 0*dv], axis=2)
            rgb = 128+127*unit((rgb-128)*(1-.13*press[:, :, None])+127*change)
        elif layer == 10:
            rgb[:, :, 0] -= 58*press
            rgb[:, :, 1] -= 15*press+4*fold
        else:
            rgb += (10*fold-6*press)[:, :, None]
        indexed(tile, np.clip(np.rint(rgb), 0, 255).astype('uint8'), left, 548)


def apply(a, sheet, job, p, n, t, f, keep, part, rear):
    roll(job, p, n, t, f, keep, part, rear)
    mattress(job, p, n, t, f, keep, part, rear)
    pressure(a, sheet, rear)
    if not rear:
        linen(a, sheet)
