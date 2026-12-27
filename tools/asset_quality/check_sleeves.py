# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Triage thin sleeves and fittings on opaque rigid aircraft, in scene mm.

A hex and an octagon can have almost identical diameters and cut through
one another at several corners. A bent tube can leave a straight nut.
Neither a centreline check nor positive contact proves correct cover.
"""
import numpy as np


def rings(points):
    """Infer a possible turn axis from parallel, circular point rings."""
    if not 10 <= len(points) <= 300:
        return None
    centre = points.mean(axis=0)
    delta = points-centre
    _, scales, axes = np.linalg.svd(delta, full_matrices=False)
    for j, (a, b) in ((0, (1, 2)), (2, (0, 1))):
        if not scales[a] or abs(scales[a]-scales[b]) > .005*scales[a]:
            continue
        axis = axes[j]
        z = delta @ axis
        if np.ptp(z) < .2:
            continue
        order = np.argsort(z)
        levels = np.split(order, np.flatnonzero(np.diff(z[order]) > .01)+1)
        if len(levels) < 2:
            continue
        for row in levels:
            xy = delta[row]-np.outer(z[row], axis)
            r = np.linalg.norm(xy, axis=1)
            if (len(row) < 5 or np.ptp(z[row]) > .01 or np.linalg.norm(xy.mean(0)) > .02
                    or np.ptp(r) > .02 or r.mean() < .5):
                break
        else:
            return centre, axis, [points[row] for row in levels]
    return None


def basis(axis):
    x = np.cross(axis, np.eye(3)[np.argmin(abs(axis))])
    x /= np.linalg.norm(x)
    return np.column_stack((x, np.cross(axis, x)))


def ordered(points):
    return points[np.argsort(np.arctan2(points[:, 1], points[:, 0]))]


def cover(wall, points):
    """Minimum signed cover across the actual flats of a convex CCW polygon."""
    edge = np.roll(wall, -1, axis=0)-wall
    inward = np.column_stack((-edge[:, 1], edge[:, 0])) / np.linalg.norm(edge, axis=1)[:, None]
    return (points @ inward.T - (wall*inward).sum(axis=1)).min(axis=1)


def strips(profile, centre, axis):
    xy = basis(axis)
    levels = sorted(((np.mean((r-centre) @ axis), ordered((r-centre) @ xy))
                     for r in profile), key=lambda row: row[0])
    for (s, a), (t, b) in zip(levels, levels[1:]):
        if t-s < .04 or len(a) != len(b):
            continue
        b = np.roll(b, -np.argmin(np.linalg.norm(b-a[0], axis=1)), axis=0)
        # Interpolate only aligned rings with the same vertex count.
        u = a/np.linalg.norm(a, axis=1)[:, None]
        v = b/np.linalg.norm(b, axis=1)[:, None]
        if np.max(np.linalg.norm(u-v, axis=1)) <= .008:
            yield s, t, a, b


def compare(left, right, centre, axis):
    """Both profiles project past the other's flats at the same section."""
    checked, worst = 0, None
    for s, t, a, b in strips(left, centre, axis):
        for u, v, c, d in strips(right, centre, axis):
            low, high = max(s, u), min(t, v)
            if high-low < .1:
                continue
            checked += 1
            for w in (.02, .5, .98):
                z = low+(high-low)*w
                first = a+(b-a)*((z-s)/(t-s))
                second = c+(d-c)*((z-u)/(v-u))
                margin = max(cover(first, second).min(), cover(second, first).min())
                if margin < -.05 and (worst is None or margin < worst[0]):
                    worst = float(margin), centre+axis*z
    return checked, worst


def through_sleeve(triangles, start, end, axis):
    """Test a continuous tube inside a parallel-sided collar at a possible bend.

    Restrict the check to objects surrounding the axis near both ends.
    Include vertices inside the band and cut edges at each end.
    """
    origin = start.mean(axis=0)
    length = (end.mean(axis=0)-origin) @ axis
    xy = basis(axis)
    wall = ordered((start-origin) @ xy)
    radius = np.linalg.norm(wall, axis=1).mean()
    local = triangles-origin
    a = local.reshape(-1, 3)
    b = np.roll(local, -1, axis=1).reshape(-1, 3)
    x, y = a @ axis, b @ axis
    if x.min() > .002 or x.max() < length-.002:
        return None
    parts = [a[(x >= 0) & (x <= length)]]
    for z in (.002, length-.002):
        mask = (x-z)*(y-z) < 0
        if np.count_nonzero(mask) < 5:
            return None
        cut = a[mask]+(b[mask]-a[mask])*((z-x[mask])/(y[mask]-x[mask]))[:, None]
        pts = cut @ xy
        angles = np.sort(np.arctan2(pts[:, 1], pts[:, 0]))
        radii = np.linalg.norm(pts, axis=1)
        if (np.diff(np.r_[angles, angles[0]+2*np.pi]).max() >= np.pi or
                radii.min() < .12*radius or radii.max() > 1.65*radius or np.median(radii) > .93*radius):
            return None
        parts.append(cut)
    points = np.vstack(parts)
    margin = cover(wall, points @ xy)
    i = margin.argmin()
    return float(margin[i]), points[i]+origin, float(margin.max())


def survey(vertices, triangles, owners, labels):
    """Use the same welded opaque islands and original faces as the head sweep."""
    order = np.argsort(labels, kind="stable")
    components = np.split(order, np.flatnonzero(np.diff(labels[order]))+1)
    profiles = {}
    for i, faces in enumerate(components):
        if 10 <= len(faces) <= 680:
            points = np.unique(vertices[triangles[faces]].reshape(-1, 3).round(3), axis=0)
            profile = rings(points)
            if profile:
                profiles[i] = profile
    centres = np.asarray([row[0] for row in profiles.values()])
    axes = np.asarray([row[1] for row in profiles.values()])
    keys = list(profiles)
    lo = np.asarray([vertices[triangles[f]].min((0, 1)) for f in components])
    hi = np.asarray([vertices[triangles[f]].max((0, 1)) for f in components])
    counts = np.array(list(map(len, components)))
    leads = {}
    pairs, through = 0, 0

    def flag(i, j, kind, margin, point):
        key = tuple(sorted((i, j)))
        leads[key] = dict(kind=kind, first=owners[components[i][0]], second=owners[components[j][0]],
                          point_mm=point.round(4).tolist(), margin_mm=round(margin, 4))

    for k, (i, (centre, axis, profile)) in enumerate(profiles.items()):
        delta = centres-centre
        offset = delta-np.outer(delta @ axis, axis)
        coaxial = (np.abs(axes @ axis) > .999999) & (np.linalg.norm(offset, axis=1) < .025)
        for m in np.flatnonzero(coaxial):
            if m <= k:
                continue
            j = keys[m]
            checked, crossing = compare(profile, profiles[j][2], centre, axis)
            pairs += int(checked > 0)
            if crossing:
                flag(i, j, "crossing profiles", *crossing)
        if len(profile) != 2 or len(profile[0]) != len(profile[1]):
            continue
        a, b = profile
        delta = (a-a.mean(0))[:, None, :] - (b-b.mean(0))[None, :, :]
        if np.linalg.norm(delta, axis=2).min(axis=1).max() > .02:
            continue
        near = (counts <= 1800) & (hi > lo[i]).all(1) & (lo < hi[i]).all(1)
        near[i] = False
        for j in np.flatnonzero(near):
            result = through_sleeve(vertices[triangles[components[j]]], a, b, axis)
            if result is not None:
                through += 1
                margin, point, best = result
                if margin < -.05 and best > .05:
                    flag(i, j, "tube through sleeve", margin, point)
    return dict(profiles=len(profiles), coaxial_pairs=pairs, through_checks=through,
                flags=len(leads), suspects=list(leads.values()))
