# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pilot compass light, front bow. All stations are in glTF millimetres."""
import numpy as np

from quadrants import Batch, join
from sill_fit import bodies, ears, strip, surface
from structure import SHELL, unit

BOW = 'WindscreenBow_Front', SHELL
BAT = 'CompassLight_Front', SHELL
CAST, STEEL, ALLOY, OXIDE = 128, 896, 1152, 1664


def circle(count, phase=0.):
    a = np.arange(count)*(2*np.pi/count) + phase
    return np.c_[np.cos(a), np.sin(a)]


def section(xy, z):
    return np.c_[xy, np.full(len(xy), z)]


def roll(out, degrees):
    a = np.deg2rad(degrees)
    return section(out*np.cos(a), np.sin(a))


def fan(p, n, center, uv, origin, dz):
    i = np.arange(len(p))
    return surface(np.vstack((p, center)), np.vstack((n, [0, 0, dz])),
                   np.vstack((uv, origin)), np.c_[i, np.roll(i, -1), np.full(len(i), len(i))])


def band(p, q, n, m, chart, height=28):
    # Unroll each strip on a clean part of the shared paint sheet. Give
    # narrow breaks enough chart width to survive half precision UVs.
    ids = np.r_[np.arange(len(p)), 0]
    step = np.linalg.norm(np.diff(p[ids], axis=0), axis=1)
    arc = np.maximum(step, step.sum()/115).cumsum()
    s = (np.r_[0., arc]/arc[-1] - .5)*216 + chart
    return strip(p[ids], q[ids], n[ids], m[ids], section_uv(s, 128-height),
                 section_uv(s, 128+height))


def section_uv(s, h):
    return np.column_stack((s, np.full(len(s), h)))


def lathe(center, count, stations, chart, first=False, last=False):
    axis = circle(count)
    profiles = [(section(axis*r, z)+center, roll(axis, angle)) for r, z, angle in stations]
    parts = []
    for (p, n), (q, m) in zip(profiles, profiles[1:]):
        parts.append(band(p, q, n, m, chart))
    for cap, i, sign in [(first, 0, -1), (last, -1, 1)]:
        if cap:
            p, n = profiles[i]
            pole = center + np.array([0., 0., stations[i][1]])
            parts.append(fan(p, roll(axis, sign*90), pole, axis*[102, -102]+[chart, 128],
                             [chart, 128], sign))
    return join(*parts)


def lever():
    # Original swivel datum, root diameter, taper and tip plane. Short
    # tangent fillets on each side of the crown retain the small end flat.
    return lathe(np.zeros(3), 48, [
        (1.80, 0., -2.52), (2.07, 6.125, -3.9), (3.024, 15.74, -5.4),
        (3.05, 16.1275, 1.), (3.009, 16.445, 17.), (2.858, 16.745, 39.),
        (2.600, 16.992, 56.), (2.268, 17.167, 71.), (1.891, 17.256, 84.),
        (1.755, 17.256, 90.)], STEEL, first=True, last=True)


def socket(pivot):
    lip = lathe(pivot, 56, [
        (5.955, -2.30, 0.), (5.955, -.48, 10.), (5.875, -.269, 34.),
        (5.66, -.108, 65.), (4.22, .276, 80.), (3.91, .319, 88.),
        (3.61, .32, 106.), (3.382, .197, 134.), (3.24, -.038, 155.)], STEEL)
    seat = lathe(pivot, 56, [(3.24, -.038, 155.), (2.32, -1.8, 151.)], OXIDE)
    axis = circle(56)
    floor = fan(section(axis*2.32, -1.8)+pivot, roll(axis, 52.), pivot,
                axis*[99, -99]+[1664, 128], [1664, 128], 1)
    # The toggle foot leans into the cup as the x-axis detent is engaged.
    assert np.tan(np.deg2rad(34)) < 1.80/2.32
    return join(lip, seat, floor)


def fillet(corners, cuts):
    """Tangent arcs. Each pair is the trim along its adjoining edges and segment count."""
    path = []
    for j, (trim, steps) in enumerate(cuts):
        p = corners[j]
        if not steps:
            path.append(p)
            continue
        before = unit(p-corners[j-1])
        after = unit(corners[(j+1)%len(corners)]-p)
        cross = before[0]*after[1] - before[1]*after[0]
        angle = np.arctan2(cross, before@after)
        side = before[::-1]*[-1, 1]
        radius = trim/np.tan(.5*angle)
        a = np.linspace(0., angle, steps+1)[:, None]
        arc = radius*(np.sin(a)*before + (1-np.cos(a))*side)
        path.extend(p - trim*before + arc)
    return np.array(path)


def perimeter(xy, stations, chart):
    edge = unit(np.roll(xy, -1, axis=0)-xy)
    out = edge[:, ::-1]*[1, -1]
    prev = np.roll(out, 1, axis=0)
    mitre = (out+prev)/(1+(out*prev).sum(1))[:, None]
    axis = unit(mitre)
    rings = [(section(xy-d*mitre, z), roll(axis, angle)) for d, z, angle in stations]
    parts = [band(p, q, n, m, chart) for (p, n), (q, m) in zip(rings, rings[1:])]
    return join(*parts), rings[0][0], rings[-1][0]


def cover(p, uv, sign):
    return surface(p, np.tile([0., 0., sign], (len(p), 1)), uv, ears(uv))


def bracket():
    # Keep both ends of the upper chord that land on the bow. Roll the
    # sheared edge around the bottom fastener and up the outside shoulder.
    outline = np.array([[157.2, 78.95], [155.15, 76.38], [155.15, 55.05],
                        [151.3, 48.15], [142.4, 39.95], [150.5, 29.8],
                        [190.4, 66.6], [190.75, 81.2], [166., 109.405], [157.2, 113.047]])
    xy = fillet(outline, [(.92, 3), (.9, 3), (1.52, 3), (1.55, 3), (2.82, 8),
                          (2.92, 8), (2.4, 5), (2.2, 5), (0, 0), (0, 0)])
    wall, back, face = perimeter(xy, [
        (.32, -559., -90.), (.094, -558.906, -45.), (0., -558.68, 0.),
        (0., -555.42, 0.), (.056, -555.21, 30.), (.21, -555.056, 60.),
        (.42, -555., 90.)], CAST)
    def uv(p):
        return [126.1, 129] + (p[:, :2]-[167, 71])*[4.2, -2.55]
    return join(wall, cover(back, uv(back), -1), cover(face, uv(face), 1))


def legend(pivot):
    xy = pivot[:2] + np.array([[-11.1, -17.3], [11.1, -17.3], [11.1, 17.3], [-11.1, 17.3]])
    wall, _, face = perimeter(fillet(xy, [(1.8, 9)]*4), [
        (0., -555., 0.), (0., -553.11, 0.), (.042, -552.955, 30.),
        (.155, -552.842, 60.), (.31, -552.80, 90.)], CAST)
    uv = [1664, 824] + (face[:, :2]-pivot[:2])*[270/22.2, -478/34.6]
    up = np.tile([0., 0., 1.], (len(face), 1))
    return join(wall, fan(face, up, np.r_[pivot[:2], -552.8], uv, [1664, 824], 1))


def nut(pivot):
    corners = pivot[:2] + circle(6)*7.86
    xy = fillet(corners, [(.28, 4)]*6)
    flank, _, face = perimeter(xy, [
        (.29, -552.57, -90.), (.08, -552.49, -45.), (0., -552.28, 0.),
        (0., -551.13, 0.), (.09, -550.91, 45.), (.35, -550.8, 90.)], STEEL)
    # A real annular land around the bush. The shank seats 0.10 into
    # the locknut. A dark compressed washer separates steel from paint.
    bore = section(pivot[:2]+unit(face[:, :2]-pivot[:2])*5.77, -550.8)
    up = np.tile([0., 0., 1.], (len(face), 1))
    land = band(face, bore, up, up, STEEL)
    washer = lathe(pivot, 48, [(7.28, -4.205, 0.), (7.28, -4.05, 0.),
                               (7.19, -3.97, 90.), (6.02, -3.97, 90.)], OXIDE)
    return join(flank, land, washer)


def screw(at, radius, phase):
    # Keep the original procedural cross recess. Form the shallow dome
    # and split the countersink shadow off the lit edge of the head.
    axis = circle(28 if radius > 3 else 22, phase)
    a = section(axis*radius, -.012)+at
    b = section(axis*(radius*.955), .10)+at
    c = section(axis*(radius*.88), .241)+at
    origin = np.array([1928, 696])
    return join(band(a, b, roll(axis, 12), roll(axis, 30), OXIDE),
                band(b, c, roll(axis, 30), roll(axis, 76), ALLOY),
                fan(c, roll(axis, 76), at+[0., 0., .398], circle(len(axis))*[104, -104]+origin, origin, 1))


def widen_bat(a):
    # The original 8-bit index view is two bytes short of a word boundary.
    # Work on rail_ends_p3.expand's independent, padded views.
    i = a.parts[BAT]['indices']
    acc = a.doc['accessors'][i]
    if acc['componentType'] == 5123:
        return
    assert acc['componentType'] == 5121
    view = a.doc['bufferViews'][acc['bufferView']]
    pos, length = view['byteOffset'], view['byteLength']
    end = pos + length + (-length % 4)
    raw = a.array(i).astype('<u2').tobytes()
    block = raw + bytes(-len(raw) % 4)
    for other in a.doc['bufferViews']:
        if other is view:
            continue
        if other['byteOffset'] >= end:
            other['byteOffset'] += pos+len(block)-end
        else:
            assert other['byteOffset']+other['byteLength'] <= pos
    a.blob = a.blob[:pos] + block + a.blob[end:]
    acc['componentType'] = 5123
    view['byteLength'] = len(raw)
    a.doc['buffers'][0]['byteLength'] = len(a.blob)


def apply(a, sheet, repack):
    node = next(item for item in a.doc['nodes'] if item.get('name') == BAT[0])
    pivot = np.array(node['translation'])*1000
    assert np.allclose(pivot, [168.35, 74.2, -548.6], atol=.001)
    assert node['extras']['ocs_range_deg'] == 34 and node['extras']['ocs_axis'] == 'x'
    widen_bat(a)
    batch = Batch(a, BOW)
    ids, _, lo, hi = bodies(batch.v, batch.f)

    def patch(low, high, mesh):
        match = (np.abs(lo-low).max(1) < .02) & (np.abs(hi-high).max(1) < .02)
        j, = np.flatnonzero(match)
        batch.replace(ids == j, mesh, 0)

    patch([142.4, 29.8, -559.], [190.75, 113.047, -555.], bracket())
    patch([157.25, 56.9, -555.], [179.45, 91.259, -552.8], legend(pivot))
    patch([160.49, 67.393, -552.8], [176.209, 81.007, -550.8], nut(pivot))
    patch([162.395, 68.245, -550.9], [174.305, 80.155, -548.28], socket(pivot))
    points = [(98.8, 39., -559.), (98.8, 91., -555.), (149.2, 39., -555.), (149.2, 91., -555.)]
    points += [(x, y, -542.5) for x in (109.1, 138.9) for y in (45.2, 84.8)]
    for j, at in enumerate(points):
        r = 3.74 if j < 4 else 2.2
        p = np.array(at)
        patch(p-[r, r, 0], p+[r, r, .22], screw(p, r, j*.34))
    batch.end()
    bat = Batch(a, BAT)
    bat.replace(np.ones(len(bat.f), bool), lever(), 0)
    bat.end()
