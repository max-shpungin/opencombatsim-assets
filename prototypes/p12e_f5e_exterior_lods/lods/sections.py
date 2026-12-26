# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Retain the working cross sections on repeated, narrow features.

Axes, support planes, nozzle rings, radii and deltas all come from the
approved mesh and its nodes. No complete level is used to derive another.
"""
import math

import numpy as np

from geometry import Part, face_cross, unit


def surface(pc, xyz, finish, material=3, normals=None, chart=None):
    xyz = np.asarray(xyz, float)
    n = unit(face_cross(xyz))
    if normals is None:
        normals = np.broadcast_to(n[:, None], xyz.shape)
    if chart is None:
        # Temporary. Develop the final chart in the destination finish pad.
        chart = np.broadcast_to([[.01, .01], [.02, .01], [.01, .02]], (*n.shape, 2))
    out = np.concatenate([xyz, normals, chart], axis=2)
    return Part(pc.name, pc.driver, out, np.full(len(xyz), finish, np.int32),
                np.full(len(xyz), material, np.int32))


def spar(pc, sides, finish=None):
    """Inscribed axial envelope for far-field pins and short sliding rods."""
    pts = pc.xyz.reshape(-1, 3)
    q = pts.mean(0)
    _, vecs = np.linalg.eigh((pts-q).T @ (pts-q))
    # Only the long axis is unique for the near-circular hose. Sign and
    # radial orientation must not depend on the LAPACK implementation.
    z = vecs[:, -1]
    if z[np.argmax(abs(z))] < 0:
        z = -z
    x = unit(np.cross(np.eye(3)[np.argmin(np.round(abs(z), 8))], z))
    y = np.cross(z, x)
    local = (pts-q) @ np.array([x, y, z]).T
    lo, hi = local.min(0), local.max(0)
    radius = (hi-lo)[:2]*.434
    ctr = (hi+lo)*.5
    c = q + x*ctr[0] + y*ctr[1]
    phi = np.arange(sides) * (math.tau/sides)
    ring = c + np.outer(np.cos(phi)*radius[0], x) + np.outer(np.sin(phi)*radius[1], y)
    p = np.vstack((ring+z*lo[2], ring+z*hi[2]))
    ids = []
    for i in range(sides):
        j = (i+1) % sides
        ids.extend([[i, j, i+sides], [j, j+sides, i+sides]])
    if finish is None:
        finish = int(pc.finish[np.linalg.norm(face_cross(pc.tri), axis=1).argmax()])
    return surface(pc, p[np.array(ids)], finish)


def feather(pc, air, lod):
    """Two staggered banks per engine. Preserve the overlapping metal returns.

    The exit is sampled at the approved centre datum and angular edges. The
    stagger is retained on both sides, including the dark inside of the bell.
    """
    n = pc.name
    i = int(n[-2:])
    outer = i % 2 == 0
    base = air.rest[n][:3, 3]
    center = air.rest[n[:14]+"08"][:3, 3].copy()
    center[1] = air.rest[n[:14]+"00"][1, 3]
    dx = unit(base - center)
    dy = np.cross([0., 0., 1.], dx)
    p = pc.xyz.reshape(-1, 3)
    z = p[:, 2]
    radial = np.linalg.norm(p[:, :2]-center[:2], axis=1)
    start = z.min()
    last = z.max()
    # Stay inside the actuator bases. At full travel the thinner blades slide
    # below the outer bank. The seam overlaps by several degrees throughout.
    root = np.median(radial[z < start+.002])
    rim = radial[z > last-.001].max()
    angle = math.radians(8.45 if outer else 8.35)
    gauges = [start, last]
    radii = [root, rim]
    if lod == 2:
        gauges.insert(1, start + .095)
        radii.insert(1, root + .0058)
    xyz = []
    norms = []
    fins = []
    for wall in range(2):
        band, normal = [], []
        for j, (depth, r) in enumerate(zip(gauges, radii)):
            dirs = np.array([math.cos(a)*dx+math.sin(a)*dy for a in [-angle, angle]])
            radius = r - (wall*(.0045 if outer else .0008))
            ring = center + radius*dirs
            ring[:, 2] = depth
            band.extend(ring)
            normal.extend(dirs*(1 if wall == 0 else -1))
        ids = []
        for j in range(0, len(band)-2, 2):
            ids.extend([[j, j+1, j+2], [j+1, j+3, j+2]])
        ids = np.array(ids)[:, ::-1 if wall else 1]
        xyz.extend(np.asarray(band)[ids])
        norms.extend(np.asarray(normal)[ids])
        fins.extend([67 if outer else 68] * len(ids) if wall == 0 else [70]*len(ids))
        if wall == 0:
            outside = band[-2:]
    if lod == 2:
        # A narrow bright land on the exit.
        rim = np.array(outside + band[-2:])[[[0, 1, 2], [1, 3, 2]]]
        xyz.extend(rim)
        norms.extend(np.broadcast_to([0., 0., 1.], rim.shape))
        fins.extend([69, 69])
    result = surface(pc, xyz, 67, normals=norms)
    result.finish[:] = fins
    return result


def rear_shell(pc, air, lod):
    """Sample the approved shroud, return and dark tube as concentric loops."""
    name = pc.name
    center = air.rest[f"J85_Feather_{name[-1]}_08"][:3, 3].copy()
    center[1] = air.rest[f"J85_Feather_{name[-1]}_00"][1, 3]
    pts = pc.xyz.reshape(-1, 3)
    z = pts[:, 2]
    r = np.linalg.norm(pts[:, :2]-center[:2], axis=1)
    resolution = {1: 36, 2: 24, 3: 12}[lod]
    ang = np.arange(resolution) * math.tau / resolution
    radial = np.column_stack([np.cos(ang), np.sin(ang), ang*0])
    def ring(radius, depth):
        k = np.argmin((r-radius)**2+(z-depth)**2)
        ret = center + radial*r[k]
        ret[:, 2] = z[k]
        return ret
    profile = [(.216, 6.9345), (.220, 7.0105), (.211, 7.0735), (.182, 7.0155), (.185, 6.297)]
    if lod == 3:
        profile.pop(1)
    loops = [ring(*rz) for rz in profile]
    xyz, normals, materials = [], [], []
    for j, (a, b) in enumerate(zip(loops, loops[1:])):
        inner = j >= len(loops)-2
        for i in range(resolution):
            k = (i+1) % resolution
            xyz.extend([[a[i], a[k], b[i]], [b[i], a[k], b[k]]])
            materials.extend([70 if inner else 68 if j == len(loops)-3 else 67]*2)
            axis = np.array([0., 0., 1.])
            for face in [(i, k, i), (i, k, k)]:
                normals.append([axis if j == len(loops)-3 else (-1 if inner else 1)*radial[u] for u in face])
    core = loops[-1].mean(0)
    for i in range(resolution):
        xyz.append([core, loops[-1][i], loops[-1][(i+1)%resolution]])
        normals.append([[0., 0., 1.]]*3)
        materials.append(70)
    out = surface(pc, xyz, 67, normals=normals)
    out.finish[:] = materials
    return out


def transfer(pc):
    """Two destination triangles at distance. Keep the measured 2K UV bounds."""
    corner = pc.tri.reshape(-1, 8)
    uv = corner[:, 6:8]
    lo, hi = uv.min(0), uv.max(0)
    target = lo + np.array([[0., 0.], [0., 1.], [1., 1.], [1., 0.]])*(hi-lo)
    fit = np.linalg.lstsq(np.column_stack([uv, np.ones(len(uv))]), corner[:, :6], rcond=None)[0]
    quad = np.column_stack([target, np.ones(4)]) @ fit
    quad[:, 3:6] = unit(quad[:, 3:6])
    quad[:, :3] += quad[:, 3:6]*.001
    out = np.column_stack([quad, target])[np.array([[0, 1, 2], [0, 2, 3]])]
    return Part(pc.name, pc.driver, out, pc.finish[:2], pc.mat[:2])
