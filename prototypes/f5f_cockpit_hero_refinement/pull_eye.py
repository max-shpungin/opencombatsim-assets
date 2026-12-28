# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 canopy breaker pull eyes. Pin-local glTF axes in millimetres."""

import numpy as np
from generate import unit
from land_stock import groups


def eye(stock):
    # Keep the wire section from f2_trim.breaker, including the part
    # buried in the pin shoulder. Bisect the section tangents for a rolled
    # highlight. Split the chart on the outboard crown and under the cap.
    section = np.array([(1.36, 8.13), (0, 7.11), (-1.36, 8.13),
                        (-.86, 9.68), (.86, 9.68), (1.36, 8.13)])
    tangent = unit(np.diff(section, axis=0))
    dx, dr = unit(tangent + np.roll(tangent, 1, axis=0)).T
    nx, nr = np.r_[-dr, -dr[0]], np.r_[dx, dx[0]]

    # Six intervals in each quarter next to the shank, seven around
    # the free end. Preserve each station's exact four cardinal limits.
    angle = np.r_[np.linspace(0, 90, 6, endpoint=False),
                  np.linspace(90, 270, 14, endpoint=False),
                  np.linspace(270, 360, 7)]
    s, c = np.sin(np.deg2rad(angle)), np.cos(np.deg2rad(angle))
    s[[0, 13, 26]] = c[[6, 20]] = 0
    lo, hi = stock.min(0), stock.max(0)
    assert np.allclose([lo, hi], [[-1.36, -9.68, 5.82], [1.36, 9.68, 25.18]], atol=.001)
    center, scale = (hi + lo) / 2, (hi - lo) / [2.72, 19.36, 19.36]

    # Integral repeats of the existing 8 px STEEL grain on E3_shell.
    # Both stations share a UV accessor. Keep its positions independent
    # of sub-micron rounding differences in the source sections.
    rows = []
    for sn, cs, deg in zip(s, c, angle):
        for j, (x, r) in enumerate(section):
            point = center + scale * [x, r * sn, -r * cs]
            rows.append([*point, nx[j], nr[j] * sn, -nr[j] * cs,
                         880 + 32 * j / 5, 232 - 208 * deg / 360])
    grid = np.arange(len(rows)).reshape(len(angle), len(section))
    start = grid[:-1, :-1].reshape(-1, 1, 1)
    width = len(section)
    faces = start + [[0, width, width + 1], [0, width + 1, 1]]
    return np.array(rows), faces.reshape(-1, 3)


def apply(a, sheet, repack):
    for station in ('Front', 'Rear'):
        key = 'BreakerPin_' + station, 'E3_shell_Paint_PBR'
        v, n, t, f = a.unpack(key)
        # Isolate the wire in the moving pin's own coordinates. The steel
        # shank, shoulder, cap and separate fluted grip stay untouched.
        labels = groups(v, f)
        group, = np.unique(labels[(v[f, 2] > 24).any(1)])
        ring = labels == group
        assert ring.sum() == 160 and len(f) == 242
        source, = a.parts[key]['extras']['source_runs']
        rows, faces = eye(v[f[ring]].reshape(-1, 3))
        repack(a, key, np.vstack((v, rows[:, :3])), np.vstack((n, rows[:, 3:6])),
               np.vstack((t, rows[:, 6:])), f, ~ring, (source[0], faces + len(v)))
