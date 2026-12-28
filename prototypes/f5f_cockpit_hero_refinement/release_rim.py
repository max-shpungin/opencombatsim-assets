# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Fixed HOOK PUSH mounts. Local glTF mm, Z toward the crew.

T.O. 1F-5E-1 figures 1-13 and 1-14 show the port screw line on both
stations. Owner views 07 and 08 show the common slotted heads below the
guard. Head size, clocking and the transition into the plate are estimates.
Keep the two original inscription depths and all moving and lit parts.
"""
import numpy as np
from generate import unit
from rim_stock import SLOT
from turning import band, circle


def screws(rear, depth):
    # Reuse the turned slotted chart after rim_stock. The shallow crown
    # has a small flat over the drive and a steeper roll into the seat.
    rows = []
    faces = []
    for j, (y, d, angle) in enumerate(((-34, depth, 83 if rear else 71),
                                        (25, 5, 98 if rear else 104))):
        a = np.deg2rad(angle)
        c, s = np.cos(a), np.sin(a)
        outer, inner = circle(16), circle(5)
        p = np.vstack([2.63*outer, 1.29*inner+[0, 0, .96]])
        n = unit(np.vstack([.83*outer+[0, 0, .56], .31*inner+[0, 0, .95]]))
        uv = SLOT+(93.44/2.63)*p[:, :2]@np.array([[c, s], [s, -c]])
        rows.append(np.c_[p+[-3.32, y, d], n, uv])
        flats = [[16, 17, 18], [16, 18, 19], [16, 19, 20]]
        faces.append(np.vstack([band(16, 5), flats])+21*j)
    return np.vstack(rows), np.vstack(faces)


def casting(depth, print_corners):
    # Match the original 22 x 69 mm flange at the start of its bevel.
    # The upper face has a full seat for both roots of the striped guards.
    # Below them the casting rises to the existing HOOK PUSH plane. Carry
    # that plane down to the fixing so that PUSH cannot overshadow the slot.
    def row(points, d):
        return np.c_[points, np.full(len(points), d)]

    base = row([[-9, -38.5], [9, -38.5], [11, -36.5], [11, 28.5],
                [9, 30.5], [-9, 30.5], [-11, 28.5], [-11, -36.5]], 4.35)
    high = row([[-10.68, -19.15], [10.68, -19.15], [10.68, 28.25],
                [8.85, 29.85], [-8.85, 29.85], [-10.68, 28.25]], 5)
    low = row([[-8.85, -37.85], [8.85, -37.85], [10.68, -36.15],
               [10.68, -20.46], [-10.68, -20.46], [-10.68, -36.15]], depth-.55)
    front = row([[-8.37, -37.07], [8.37, -37.07], [9.30, -36.24],
                 [-9.30, -36.24]], depth)
    # Existing rectangle, ordered counterclockwise from the bottom right.
    face = np.vstack([front[:3], print_corners, front[3]])
    points = []
    triangles = []

    def strip(*corners, tris=None, ease=()):
        p = np.array(corners)
        if tris is None:
            tris = [[0, j, j+1] for j in range(1, len(p)-1)]
        tris = np.asarray(tris)
        a, b, c = p[tris].transpose(1, 0, 2)
        axes = unit(np.cross(b-a, c-a))
        n = np.zeros_like(p)
        for ids in tris.T:
            np.add.at(n, ids, axes)
        n = unit(n)
        # Blend the edge into the plate only across the actual bevel.
        if ease:
            n[list(ease)] += [0, 0, 1.5]
            n = unit(n)
        assert ((n[tris]*axes[:, None]).sum(2) > 0).all()
        # One planar chart per facet in the original black enamel swatch.
        direction = (p[1]-p[0])/np.linalg.norm(p[1]-p[0])
        uv = p@np.array([direction, np.cross(direction, axes.mean(0))]).T
        uv = [755, 7]+18*(uv-uv.min(0))/np.ptp(uv, axis=0)
        triangles.append(tris+sum(map(len, points)))
        points.append(np.c_[p, n, uv])

    b, h, l, p = base, high, low, face
    strip(b[0], b[1], l[1], l[0])
    strip(b[1], b[2], l[2], l[1])
    # Split the long sides at the two depths of the rake.
    strip(b[2], b[3], h[2], h[1], l[3], l[2],
          tris=[[0, 1, 3], [1, 2, 3], [0, 3, 4], [0, 4, 5]])
    for i in (3, 4, 5):
        strip(b[i], b[i+1], h[i], h[i-1], ease=(2, 3))
    strip(b[6], b[7], l[5], l[4], h[0], h[5],
          tris=[[0, 1, 4], [0, 4, 5], [1, 2, 3], [1, 3, 4]])
    strip(b[7], b[0], l[0], l[5])
    strip(*h)
    strip(h[1], h[0], l[4], l[3])

    strip(l[0], l[1], p[1], p[0], ease=(2, 3))
    strip(l[1], l[2], p[2], p[1], ease=(2, 3))
    strip(l[2], l[3], p[4], p[3], p[2], ease=(2, 3, 4))
    strip(l[3], l[4], p[5], p[4], ease=(2, 3))
    strip(l[4], l[5], p[7], p[6], p[5], ease=(2, 3, 4))
    strip(l[5], l[0], p[0], p[7], ease=(2, 3))

    # Continue with the same unmarked stock along the left margin of the
    # original HOOK PUSH chart. No second surface behind the lettering.
    seat = p[[0, 1, 2, 3, 6, 7]]
    uv = [965, 756]+(seat[:, [1, 0]]+[34, 0])*[.84, 2.2]
    cover = np.c_[seat, np.tile([0, 0, 1], (6, 1)), uv]
    cap = np.array([[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 5]])
    return (np.vstack(points), np.vstack(triangles)), (cover, cap)


def station(a, repack, rear):
    node = 'Instructor' if rear else 'Pilot'
    panels = node+'_Panels'
    fittings = (node+'_Fittings', 'F2_Finishes')
    art = (panels, 'E3_Legends_PBR')
    hardware = (panels, 'F2_hardware_Paint_PBR')
    origin = np.array([-244, -356, -700] if rear else [-278, -285, -700])
    depth = 10.51 if rear else 7.64

    v, n, t, f = a.unpack(art)
    x, y, z = (v-origin).T
    studs = (np.hypot(x, np.minimum(abs(y+34), abs(y-25)))<2.321)&(abs(z-5.5)<.57)
    remove = studs[f].all(1)
    legend = (abs(x)<9.31)&(abs(y+26.03)<5.01)&(abs(z-depth)<.001)
    ids = np.unique(f[legend[f].all(1)])
    assert remove.sum()==16 and len(ids)==4 and not np.isin(ids, f[remove]).any()
    corners = v[ids]-origin
    order = np.argsort(np.arctan2(corners[:, 1]+26.03, corners[:, 0]))
    assert np.max(abs(abs(corners[:, :2]+[0, 26.03])-[9.30, 5.]))<.001
    shell, land = casting(depth, corners[np.roll(order, -1)])

    def replace(key, label, drop, patch):
        v, n, t, f = a.unpack(key)
        data, tris = patch
        repack(a, key, np.vstack([v, data[:, :3]+origin]), np.vstack([n, data[:, 3:6]]),
               np.vstack([t, data[:, 6:]]), f, ~drop, (label, tris+len(v)))

    # The screws are passive hardware. Their new positions use the existing
    # slotted sheet. All printed corners and the coated guards remain intact.
    replace(art, 'F-2 mechanical inscriptions', remove, land)
    replace(hardware, 'F-2 hardware', np.zeros(len(a.unpack(hardware)[3]), bool),
            screws(rear, depth))

    v, n, t, f = a.unpack(fittings)
    x, y, z = (v-origin).T
    enamel = (abs(t[:, 0]-759)<1.01)&(abs(t[:, 1]-12)<2.01)
    rim = (abs(x)<11.01)&(abs(x)>8.73)&(abs(y+4)>32.2)&(abs(y+4)<34.51)
    rim &= (abs(z-4.35)<.001)|(abs(z-5)<.001)
    block = (abs(x)<10.26)&(abs(x)>8.7)&(abs(y+26.03)<5.62)&(z>4.93)&(z<depth)
    lip = (rim&enamel)[f].all(1)
    support = (block&enamel)[f].all(1)
    assert lip.sum()==14 and support.sum()==22
    replace(fittings, 'FS_37038_INSIGNIA_FLAT_BLACK', lip|support, shell)


def apply(a, sheet, repack):
    for rear in (False, True):
        station(a, repack, rear)
