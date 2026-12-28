# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 pressure-demand regulators. Plate coordinates are right, forward, up, mm.

Figs 1-25 and 1-26 give the common installation. Owner 21 guides the
rolled ivory ends, blackened ferrule and plated edges. The radii and
finish transitions are estimates. Keep the engraved panel, pressure
scale, lens, needle, tether route, through-slots and six binding frames.
"""
import numpy as np
from PIL import Image
from patina import vacant
from quadrants import Batch, F, OXIDE, join, patch
from structure import gltf, rfu, unit
from thumbwheel import bands, circle


_C, _S = np.cos(np.deg2rad(8.5)), np.sin(np.deg2rad(8.5))
_RAIL = np.array([[1., 0., 0.], [0., _C, -_S], [0., _S, _C]])
_PLATE = [0., 0., -515.] + np.array([355., 642.4125, 4.6]) @ _RAIL
# role, drum width, blade thickness, tip radius from shaft, chart left, pigment
_LEVERS = (('emergency', 8.55, 4.9, 28.3, 128, [143, 23, 25]),
           ('diluter', 8.90, 5.3, 30.2, 360, [204, 195, 177]),
           ('supply', 9.20, 6.1, 29.4, 592, [17, 68, 61]))
_NICKEL = 'Turned nickel'
_DARK = 'SATIN_BLACK_PHENOLIC'
_STEEL = 'CADMIUM_CHROMATE_STEEL'


def finishes(a, sheet):
    # The two strips contain no artwork. No directional wear or scratches
    # on shared parts. Grade the lacquer sheen and the small contact lands
    # along their physical sections. Every chart has a neutral normal map.
    vacant(a, F, 1088, 227, 292, 60)
    vacant(a, F, 128, 1730, 887, 28)

    def strip(box, stops, horizontal=False):
        x, y, w, h = box
        pos = np.arange(w if horizontal else h) + .5
        samples = np.asarray(stops)
        vals = [np.interp(pos, samples[:, 0], v) for v in samples.T[1:]]
        rgb, orm = np.column_stack(vals[:3]), np.column_stack(vals[3:])
        for layer, colors in ((28, orm), (29, rgb)):
            tile = colors[None, :, :] if horizontal else colors[:, None, :]
            pix = np.broadcast_to(np.rint(tile).astype('uint8'), (h, w, 3))
            sheet(a, layer).paste(Image.fromarray(pix), (x, y))
        sheet(a, 30).paste((128, 128, 255), (x, y, x+w, y+h))

    # Dark bead on the pressure dial, with a low-reflectance inner return.
    strip((1088, 227, 120, 60), [
        (8, 14, 16, 19, 134, 167, 31), (13, 24, 26, 29, 235, 150, 52),
        (21, 31, 34, 38, 255, 128, 61), (24, 46, 49, 52, 255, 104, 104),
        (28, 33, 35, 39, 255, 123, 64), (32, 24, 26, 29, 250, 145, 30),
        (37, 21, 23, 26, 234, 164, 25), (52, 14, 15, 17, 170, 177, 18)])
    # Central black cap. The nickel break continues all the way round.
    strip((1208, 227, 88, 60), [
        (8, 16, 18, 20, 125, 164, 23), (12, 38, 40, 43, 255, 118, 32),
        (15, 18, 19, 21, 172, 157, 24), (22, 28, 29, 32, 254, 129, 23),
        (28, 39, 41, 44, 255, 110, 63), (31, 22, 23, 27, 235, 154, 57),
        (42, 34, 35, 38, 255, 113, 65), (45, 49, 51, 55, 255, 108, 105),
        (49, 171, 169, 160, 255, 89, 203), (52, 142, 139, 134, 255, 98, 178)])
    # Wrench flats, steel stem, dark underside and rolled tether collar.
    strip((1296, 227, 84, 60), [
        (8, 29, 30, 34, 148, 159, 81), (13, 49, 51, 54, 255, 124, 132),
        (16, 121, 119, 115, 255, 91, 191), (19, 91, 94, 96, 207, 109, 174),
        (24, 135, 137, 136, 255, 92, 196), (27, 64, 66, 68, 181, 122, 154),
        (30, 26, 28, 31, 167, 149, 56), (32, 82, 84, 84, 255, 107, 165),
        (36, 109, 110, 108, 255, 100, 186), (38, 158, 155, 150, 255, 87, 193),
        (42, 58, 60, 62, 246, 118, 115), (44, 30, 31, 34, 204, 139, 75),
        (49, 47, 49, 51, 255, 112, 119), (52, 103, 105, 106, 255, 91, 174)])
    for _, _, _, _, x, body in _LEVERS:
        strip((x, 1730, 232, 28), [
            (10, *body, 104, 165, 9), (27, *body, 188, 137, 9),
            (48, *body, 255, 114, 10), (73, *body, 255, 111, 11),
            (85, *body, 233, 123, 11), (110, *body, 255, 106, 11),
            (126, *body, 255, 103, 12), (146, 215, 210, 200, 255, 104, 4),
            (158, 225, 221, 211, 255, 87, 4), (177, 218, 214, 203, 255, 94, 4)
        ], True)
    strip((824, 1730, 64, 28), [(0, 32, 34, 37, 255, 128, 60)], True)
    strip((888, 1730, 127, 28), [
        (6, 32, 34, 37, 159, 158, 45), (11, 58, 60, 64, 254, 116, 113),
        (15, 131, 129, 126, 255, 97, 182), (20, 91, 89, 85, 255, 116, 143)])


def ring(rows, chart, cap=False):
    # Axial height, radius, normal roll and developed finish station.
    # Duplicate the meridian only for the texture seam.
    x, y, width = chart
    v, n, uv, f = bands([(circle(count, z, r, angle), y+level-762)
                         for count, z, r, angle, level in rows])
    uv[:, 0] = x + width*(uv[:, 0]-768)/228
    if cap:
        count, _, radius, _, _ = rows[-1]
        disc = v[-count-1:-1]
        # Plane projection across the entire face, including the closing chord.
        k = np.arange(1, count-1)
        v, n, uv, f = join((v, n, uv, f), (disc, np.tile([1., 0., 0.], (count, 1)),
                         [856, 1744]+7*disc[:, 1:]/radius, np.c_[0*k, k, k+1]))
    return v, n, uv, f


def hardware(a, station):
    b = Batch(a, (station, F))
    xyz = (rfu(b.v)-_PLATE) @ _RAIL.T

    def replace(x, y, low, high, count, chart, rows, runs, cap=None, hexagon=False):
        r = np.hypot(xyz[:, 0]-x, xyz[:, 1]-y)
        inside = ((r > low) & (r < high) & (xyz[:, 2] > -.1) & (xyz[:, 2] < 25))[b.f]
        mask = inside.all(1)
        assert mask.sum() == count and np.array_equal(inside.any(1), mask)
        b.keep[mask] = False
        v, n, t, f = ring(rows, chart, cap is not None)
        # Convert from the local turning axis to the raked engraved plane.
        v = gltf((v[:, [1, 2, 0]]+[x, y, 0.]) @ _RAIL + _PLATE)
        n = gltf(n[:, [1, 2, 0]] @ _RAIL)
        sizes = [p[0]+q[0] for p, q in zip(rows, rows[1:])]
        if cap:
            sizes.append(rows[-1][0]-2)
            runs = (*runs, cap)
        assert sum(sizes) == len(f)
        groups = np.repeat(runs, sizes)
        if hexagon:
            # Flat tools bear on the six original lands. Only those faces
            # have hard longitudinal edges. Keep the shoulder circular.
            h = f[:12]
            p = v[h]
            normals = unit(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]))
            b.add(runs[0], (p.reshape(-1, 3), np.repeat(normals, 3, axis=0),
                            t[h].reshape(-1, 2), np.arange(36).reshape(-1, 3)))
            groups, f = groups[12:], f[12:]
        for role in dict.fromkeys(groups):
            b.add(str(role), patch((v, n, t, f), f[groups == role]))

    # Back the 24-corner scale and crystal under the return, including
    # their chord midpoints. Leave both original GLB charts and the
    # 1.13 mm hand centre untouched. The shoulder stays 3.2 mm high.
    replace(29.25, 18.65, 15., 20., 122, (1096, 227, 104),
            [(20, -.035, 18., -32, 8), (36, 3.2, 19.91, 13, 24),
             (36, 3.2, 18.76, 114, 32), (20, -.035, 15.57, 135, 52)],
            [OXIDE]*3)
    replace(-4.4, 9.99, 0., 8.9, 138, (1216, 227, 72),
            [(18, -.035, 8.88, 11, 8), (18, 1.82, 8.36, 29, 12),
             (16, 5.2, 6.38, 39, 22), (14, 7.76, 3.94, 22, 31),
             (12, 15.37, 3.83, 7, 45), (12, 16.05, 3.25, 71, 52)],
            [_DARK, _DARK, _DARK, OXIDE, _NICKEL], OXIDE)
    replace(57.7, 15.67, 0., 8.45, 152 if station == 'Pilot_Panels' else 150,
            (1304, 227, 68),
            [(6, -.035, 8.43, 0, 8), (6, 4.01, 8.43, 45, 13),
             (14, 5.51, 5.66, 17, 19), (14, 13.7, 5.66, -12, 27),
             (18, 14.62, 7.12, -24, 32), (18, 18.10, 6.96, 21, 38),
             (12, 19.85, 4.96, 71, 42), (10, 19.85, 2.86, 61, 44),
             (8, 23.97, 2.63, 8, 49), (8, 24.54, 2.02, 72, 52)],
            [OXIDE, 'Graphite', _STEEL, OXIDE, 'Graphite', _STEEL,
             'Graphite', OXIDE, _STEEL], 'Graphite', True)
    replace(46.6, 35.1, 0., 3.06, 26, (896, 1730, 110),
            [(10, -.035, 3.04, 4, 6), (10, 1.2, 2.93, 24, 11),
             (8, 2.84, 1.36, 63, 20)], [OXIDE, _NICKEL], OXIDE)
    b.end()


def lever(a, role, width, thickness, reach, x, _):
    # Keep the actual 12.65 mm drum and the 0.05 mm cheek clearance.
    # Loft both sides from the same circular section. The wide face
    # has no transverse normal component, even across a tip paint seam.
    b = Batch(a, ('oxygen_'+role+'_lever', F))
    radius, fillet, edge = 12.65, 3.77, .48
    w, h = width/2, thickness/2
    shoulder = h+fillet
    end = np.arccos(shoulder/(radius+fillet))
    rise = (radius+fillet)*np.sin(end)
    outline = [(radius*np.cos(t), radius*np.sin(t), np.cos(t), np.sin(t), w)
               for t in np.linspace(np.deg2rad(-8.), end, 5)]
    for t, weight in ((end/2, .95), (0., .89)):
        outline.append((shoulder-fillet*np.cos(t), rise-fillet*np.sin(t),
                        np.cos(t), np.sin(t), w*weight))
    outline.extend([(h-.08, reach-3.41, 1., 0., w*.96),
                    (h, reach-.96, 1., 0., w*1.04),
                    (h-.96, reach, 0., 1., w*1.05)])
    p, n = np.empty((10, 2, 4, 3)), np.empty((10, 2, 4, 3))
    for i, (y, z, ny, nz, half) in enumerate(outline):
        for j, sign in enumerate((1., -1.)):
            for k, side in enumerate((-1., 1.)):
                p[i, j, 3*k] = (side*half, sign*(y-edge*ny), z-edge*nz)
                p[i, j, 1+k] = (side*(half-edge), sign*y, z)
                n[i, j, 3*k] = (side, 0., 0.)
                n[i, j, 1+k] = (0., sign*ny, nz)
    b.keep[:] = False

    def surface(run, q, directions, u, v):
        i = np.arange(q.size//3).reshape(q.shape[:2])
        a0, a1, a2, a3 = (r.ravel() for r in (i[:-1, :-1], i[:-1, 1:],
                                               i[1:, 1:], i[1:, :-1]))
        faces = np.vstack((np.c_[a0, a1, a2], np.c_[a0, a2, a3]))
        points = q.reshape(-1, 3)
        normals = directions.reshape(-1, 3)
        tri = points[faces]
        axis = unit(np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0]))
        dots = (normals[faces]*axis[:, None]).sum(2)
        if np.max(dots) < 0:
            faces = faces[:, ::-1]
        else:
            assert np.min(dots) > 0
        t = np.stack(np.broadcast_arrays(x+u, 1744+v), axis=-1)
        b.add(run, (gltf(points), gltf(normals), t.reshape(-1, 2), faces))

    # Develop each finger pad separately, wrapping the same finish
    # around the two cheeks. Use affine projections on both closing faces.
    for run, (ids, steps) in enumerate(((slice(0, 8), [10, 27, 44, 61, 78, 85, 92, 126]),
                                         (slice(7, 10), [146, 158, 177]))):
        u = np.array(steps)[:, None]
        for j in (0, 1):
            q = p[ids, j]
            surface(run, q, n[ids, j], u, np.array([-7., -6., 6., 7.]))
        for k in (0, 3):
            q = p[ids, :, k]
            surface(run, q, n[ids, :, k], u, q[..., 1]*.60)
    surface(0, p[0], np.broadcast_to([0., 0., -1.], p[0].shape),
            12+1.45*p[0, ..., 0], .58*p[0, ..., 1])
    surface(1, p[-1], n[-1], 202+3*p[-1, ..., 0], 2.5*p[-1, ..., 1])
    b.end()


def apply(a, sheet, repack):
    finishes(a, sheet)
    for station in ('Pilot_Panels', 'Instructor_Panels'):
        hardware(a, station)
    # Each pair of corresponding controls shares all four accessors.
    # Batch propagates only the corresponding material run counts.
    for spec in _LEVERS:
        lever(a, *spec)
