# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Supplemental checks on registered interfaces. The caller owns registration."""
import numpy as np


def fit(rod_range, supports, outer_edge):
    """Bar ends in mm along a shared axis. Each support is (low, high, outer face).
    Compare the projected bar envelope with both seats. An intentional overhang
    needs a different design check. Values do not establish bore alignment.
    """
    a, b = supports
    if not np.isfinite([*a, *b, *rod_range, outer_edge]).all():
        raise ValueError("Non-finite registration")
    if not a[0] < a[1] < b[0] < b[1] or rod_range[0] >= rod_range[1]:
        raise ValueError("Disordered supports or bar ends")
    return dict(front_seated=bool(a[0] <= rod_range[0] <= a[1]),
                rear_seated=bool(b[0] <= rod_range[1] <= b[1]),
                front_inset=round(float(rod_range[0]-a[0]), 3),
                rear_inset=round(float(b[1]-rod_range[1]), 3),
                face_overhang=[round(float(outer_edge-x[2]), 3) for x in supports])


def affine_error(xy, uv):
    """Return the maximum residual in texels on one planar chart.
    Supply independent in-plane positions and their unwrapped pixel coordinates.
    Do not mix curved parts or multiple charts. A nonzero result is a lead.
    """
    xy = np.asarray(xy, dtype=float)
    uv = np.asarray(uv, dtype=float)
    if (xy.ndim != 2 or xy.shape[1] != 2 or xy.shape != uv.shape or len(xy) < 4
            or not np.isfinite(xy).all() or not np.isfinite(uv).all()):
        raise ValueError("Need four or more matching finite coordinate pairs")
    a = np.column_stack([xy-xy.mean(axis=0), np.ones(len(xy))])
    transform, _, rank, _ = np.linalg.lstsq(a, uv, rcond=None)
    if rank != 3 or np.linalg.matrix_rank(transform[:2]) != 2:
        raise ValueError("Degenerate plate or UV projection")
    return float(np.linalg.norm(a @ transform-uv, axis=1).max())
