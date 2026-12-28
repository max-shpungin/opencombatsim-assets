# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Breaker finger flanges and the four fixed coaming returns, local glTF mm.

Keep f2_trim.breaker's attachment, shank, grip and captive pin. The roll
and clearance under the support web are inferred. The seated black foot
follows enclosure.brow_shoe and owner views 27 and 32. Both stations keep
their own arch rise and the original metal land, eye and hinge positions.
"""
import numpy as np
from generate import unit

SHELL = 'E3_shell_Paint_PBR'


def bridge(m, n):
    """Join two developed bands with their seams at the same meridian."""
    i = j = 0
    faces = []
    while i < m or j < n:
        if (i+1)*n <= (j+1)*m:
            faces.append((i, i+1, m+1+j))
            i += 1
        else:
            faces.append((i, m+2+j, m+1+j))
            j += 1
    return np.array(faces)


def breaker(a, frame, origin, repack):
    # Ease the inner toe of the support web away from the 18 mm flange.
    # The original toe was 16 mm from the shaft at the outer rim.
    key = frame, SHELL
    v, n, t, f = a.unpack(key)
    x, y, z = (v-origin).T
    web = (abs(abs(y)-7.64) < .001) & (x > 15) & (x < 23) & (z >= -18.001) & (z < 4.001)
    toe = web & (abs(x-16) < .001) & (abs(z-4) < .001)
    assert toe.sum() == 6
    v[toe, 0] += 2.55
    t[toe & (abs(n[:, 1]) > .99), 0] += 2.55*2.479
    # Both straight faces have independent normals on the pressed plate.
    for face in f[web[f].all(1) & toe[f].any(1)]:
        p, q, r = v[face]
        n[face] = unit(np.cross(q-p, r-p))
    a.put(key, v, n, t, f)

    # Keep the exact perimeter of the first diamond-knurled course.
    key = frame, 'F2_hardware_Paint_PBR'
    v, n, t, f = a.unpack(key)
    local = v-origin
    bronze = (t[:, 0] >= 256) & (t[:, 0] <= 413) & (v[:, 0] > 0)
    old = bronze[f].all(1)
    assert old.sum() == 160 and not np.isin(f[old], f[~old]).any()
    rim = np.unique(v[~bronze & (v[:, 0] > 0) & (abs(local[:, 2]-8.6) < .001)], axis=0)
    assert len(rim) == 16
    d = (rim-origin)[:, :2]
    order = np.rint(np.arctan2(d[:, 1], d[:, 0])*8/np.pi).astype(int) % 16
    rim = rim[np.argsort(order)]

    # One continuous chart across the bronze shoulder and outer roll.
    # The axial normal component follows the turned section. Use a
    # separate planar projection on the face around the rectangular shank.
    verts, faces, offset = [], [], len(v)
    for count, radius, depth, axial, row in (
            (40, 16.82, 1., -.66, 11),
            (40, 18., 3., -.17, 29),
            (40, 18., 6., .36, 57),
            (32, 13.35, 8.6, .95, 96),
            (16, 11.12, 8.6, 1., 116)):
        theta = np.arange(count+1)*2*np.pi/count
        radial = np.c_[np.cos(theta), np.sin(theta)]
        radial[-1] = radial[0]
        xy = radial*radius
        p = np.c_[xy, np.full(count+1, depth)] + origin
        if count == 16:
            p = rim[np.arange(count+1) % count]
        normal = np.c_[radial*np.sqrt(1-axial**2), np.full(count+1, axial)]
        uv = np.c_[np.linspace(256.5, 412.5, count+1), np.full(count+1, row)]
        if verts:
            faces.append(bridge(len(verts[-1])-1, count) + offset-len(verts[-1]))
        verts.append(np.c_[p, normal, uv])
        offset += count+1
    # Continue the original shallow taper inward. Its old 8 mm opening
    # showed daylight around the parked 10.50 mm wide rectangular stem.
    ring = verts[0][:-1]
    hub = np.r_[origin+[0, 0, -.91], 0, 0, -1, 334.5, 64.]
    verts.append(np.vstack([np.c_[ring[:, :6], (ring[:, :2]-origin[:2])*1.68+[334.5, 64]], hub]))
    i = np.arange(len(ring))
    faces.append(np.c_[i, np.full(len(i), len(i)), (i+1) % len(i)]+offset)
    mesh = np.vstack([np.c_[v, n, t], *verts])
    repack(a, key, mesh[:, :3], mesh[:, 3:6], mesh[:, 6:], f, ~old,
           ('F-2 hardware', np.vstack(faces)))


def foot(rear):
    # End the rubber on top of the returned metal flange. Wrap the lower
    # edge under the roll along the full run, including the short aft toe.
    rows = []
    def add(forward, profile):
        rows.append(np.c_[profile, np.full(len(profile), -forward)])

    add(593 if rear else 590.45, [
        (424.8, -237.1), (424.8, -230.4), (424.3, -229.6), (423.7, -229.1),
        (423., -229.1), (422.4, -229.7), (422., -230.7), (421.8, -232.5),
        (421.9, -234.7), (422.4, -237.1)])
    add(597.5 if rear else 595, [
        (424.8, -237.1), (424.8, -228.6), (422.8, -224.5), (421.1, -223.6),
        (419.6, -223.9), (418.6, -225.5), (418., -227.7), (418., -231.5),
        (418.4, -234.5), (419.7, -237.1)])
    add(605, [
        (424.8, -237.1), (424.8, -228.6), (419.6, -219.6), (417.3, -218.1),
        (415.2, -218.5), (414., -220.1), (413.8, -223.7), (415., -228.6),
        (416.5, -233.5), (418.9, -237.1)])
    heights = (-216, -213, -210, -207, -208, -211) if rear else (-215, -207, -196, -191, -192, -196)
    for forward, x, h in zip((622, 637, 650, 662, 694, 701),
                             (408, 403, 398, 397, 398, 400), heights, strict=True):
        add(forward, [
            (424.8, -237.1), (424.8, -228.6), (x+4.6, h-1.6), (x+2.4, h+.42),
            (x+.15, h-.12), (x-.8, h-1.9), (x-1.2, -222.45), (x+.53, -228.4),
            (.67*x+.33*419.5, -233.35), (418.9, -237.1)])

    rows = np.array(rows)
    # Inboard highlight follows both the arch and the rolled cross section.
    dx = unit(np.roll(rows, -1, axis=1) - rows)
    along = unit(np.diff(rows, axis=0))
    normal = unit(np.cross(np.concatenate((along[:1], along)) + np.concatenate((along, along[-1:])),
                           dx + np.roll(dx, 1, axis=1)))
    # Duplicate the underside seam. Develop the chart in mm from the
    # visible inboard edge to keep its grain stable as the toe narrows.
    p = np.concatenate([rows, rows[:, :1]], axis=1)
    d = np.concatenate([normal, normal[:, :1]], axis=1)
    s = np.cumsum(np.linalg.norm(np.diff(p, axis=1), axis=2), axis=1)
    s = np.c_[np.zeros(len(rows)), s]
    uv = np.stack([388+(s-s[:, 6:7])*1.2, 29+(p[:, :, 2]+701)*1.76], axis=-1)
    mesh = np.concatenate([p, d, uv], axis=2).reshape(-1, 8)
    faces = [bridge(10, 10)[:, ::-1]+11*i for i in range(len(rows)-1)]
    # Close both ends with a strip. Map the end faces in their own plane.
    cap = np.array([(0, 1, 9), (9, 1, 8), (8, 1, 7), (7, 1, 6),
                    (6, 1, 2), (6, 2, 5), (5, 2, 3), (5, 3, 4)])
    for section, sign in ((rows[0], 1), (rows[-1], -1)):
        faces.append(cap[:, ::sign] + len(mesh))
        mesh = np.vstack([mesh, np.c_[section, np.tile([0, 0, sign], (10, 1)),
                                      (section[:, :2]-[411, -218])*2+[384, 128]]])
    assert (mesh[:, 6:] > [265, 9]).all() and (mesh[:, 6:] < [503, 247]).all()
    return mesh, np.vstack(faces)


def apply(a, sheet, repack):
    for rear, station in enumerate(('Pilot', 'Instructor')):
        breaker(a, station+'Canopy_Frame', np.array([383, -168+170*rear, -1220+92*rear]), repack)
        key = station+'_Panels', SHELL
        v, n, t, f = a.unpack(key)
        x, y, z = v.T
        stud = np.isin(np.round(-z, 2), [603, 622, 637, 650, 662, 694, 701])
        shoe = stud & (abs(x) > 394) & (abs(x) < 427) & (y < -180) & (y > -237)
        old = shoe[f].all(1)
        assert old.sum() == (208 if rear else 211)
        assert not np.isin(f[old], f[~old]).any()
        part, faces = foot(rear)
        both = np.vstack([np.c_[v, n, t], part, part*[-1, 1, 1, -1, 1, 1, 1, 1]])
        patch = np.vstack([faces, faces[:, ::-1]+len(part)])+len(v)
        repack(a, key, both[:, :3], both[:, 3:6], both[:, 6:], f, ~old,
               ('F5E | Gull gray - castings and trim', patch))
