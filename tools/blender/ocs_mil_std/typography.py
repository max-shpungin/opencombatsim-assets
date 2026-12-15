"""Clean-room MS33558 engraved cockpit legend rasterizer & MIL-DTL-7788 hazard-field helpers.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

from __future__ import annotations

import numpy as np

# Normalized (x in [0..6], y in [0..8]) open-aperture MS33558 vector polylines.
MS33558_GLYPHS: dict[str, list[list[tuple[float, float]]]] = {
    "A": [[(0.0, 0.0), (3.0, 8.0), (6.0, 0.0)], [(1.1, 2.6), (4.9, 2.6)]],
    "B": [
        [(0.4, 0.0), (0.4, 8.0), (4.3, 8.0), (5.6, 7.1), (5.6, 5.1), (4.3, 4.2), (0.4, 4.2)],
        [(4.3, 4.2), (5.8, 3.2), (5.8, 1.0), (4.4, 0.0), (0.4, 0.0)],
    ],
    "C": [[(5.7, 6.6), (4.5, 8.0), (1.6, 8.0), (0.3, 6.5), (0.3, 1.5), (1.6, 0.0), (4.5, 0.0), (5.7, 1.4)]],
    "D": [[(0.4, 0.0), (0.4, 8.0), (3.8, 8.0), (5.6, 6.4), (5.6, 1.6), (3.8, 0.0), (0.4, 0.0)]],
    "E": [[(5.6, 8.0), (0.4, 8.0), (0.4, 0.0), (5.6, 0.0)], [(0.4, 4.2), (4.6, 4.2)]],
    "F": [[(0.4, 0.0), (0.4, 8.0), (5.6, 8.0)], [(0.4, 4.2), (4.5, 4.2)]],
    "G": [
        [(5.7, 6.6), (4.5, 8.0), (1.6, 8.0), (0.3, 6.5), (0.3, 1.5), (1.6, 0.0), (4.6, 0.0), (5.7, 1.4), (5.7, 3.6), (3.3, 3.6)]
    ],
    "H": [[(0.4, 0.0), (0.4, 8.0)], [(5.6, 0.0), (5.6, 8.0)], [(0.4, 4.2), (5.6, 4.2)]],
    "I": [[(1.5, 8.0), (4.5, 8.0)], [(3.0, 8.0), (3.0, 0.0)], [(1.5, 0.0), (4.5, 0.0)]],
    "J": [[(4.8, 8.0), (4.8, 1.6), (3.6, 0.0), (1.6, 0.0), (0.4, 1.4)]],
    "K": [[(0.4, 0.0), (0.4, 8.0)], [(5.6, 8.0), (0.4, 3.4)], [(2.2, 5.0), (5.8, 0.0)]],
    "L": [[(0.4, 8.0), (0.4, 0.0), (5.6, 0.0)]],
    "M": [[(0.2, 0.0), (0.2, 8.0), (3.0, 3.4), (5.8, 8.0), (5.8, 0.0)]],
    "N": [[(0.4, 0.0), (0.4, 8.0), (5.6, 0.0), (5.6, 8.0)]],
    "O": [[(1.6, 0.0), (4.4, 0.0), (5.7, 1.5), (5.7, 6.5), (4.4, 8.0), (1.6, 8.0), (0.3, 6.5), (0.3, 1.5), (1.6, 0.0)]],
    "P": [[(0.4, 0.0), (0.4, 8.0), (4.4, 8.0), (5.7, 6.9), (5.7, 5.0), (4.4, 3.9), (0.4, 3.9)]],
    "Q": [
        [(1.6, 0.0), (4.4, 0.0), (5.7, 1.5), (5.7, 6.5), (4.4, 8.0), (1.6, 8.0), (0.3, 6.5), (0.3, 1.5), (1.6, 0.0)],
        [(3.6, 2.2), (6.0, -0.2)],
    ],
    "R": [
        [(0.4, 0.0), (0.4, 8.0), (4.4, 8.0), (5.7, 6.9), (5.7, 5.0), (4.4, 3.9), (0.4, 3.9)],
        [(3.4, 3.9), (5.8, 0.0)],
    ],
    "S": [
        [(5.5, 6.8), (4.3, 8.0), (1.6, 8.0), (0.4, 6.9), (0.4, 5.4), (1.6, 4.4), (4.4, 3.8), (5.7, 2.7), (5.7, 1.2), (4.4, 0.0), (1.5, 0.0), (0.3, 1.2)]
    ],
    "T": [[(0.2, 8.0), (5.8, 8.0)], [(3.0, 8.0), (3.0, 0.0)]],
    "U": [[(0.4, 8.0), (0.4, 1.5), (1.6, 0.0), (4.4, 0.0), (5.6, 1.5), (5.6, 8.0)]],
    "V": [[(0.2, 8.0), (3.0, 0.0), (5.8, 8.0)]],
    "W": [[(0.0, 8.0), (1.4, 0.0), (3.0, 4.6), (4.6, 0.0), (6.0, 8.0)]],
    "X": [[(0.3, 8.0), (5.7, 0.0)], [(0.3, 0.0), (5.7, 8.0)]],
    "Y": [[(0.3, 8.0), (3.0, 4.0), (5.7, 8.0)], [(3.0, 4.0), (3.0, 0.0)]],
    "Z": [[(0.3, 8.0), (5.7, 8.0), (0.3, 0.0), (5.7, 0.0)]],
    "0": [
        [(1.6, 0.0), (4.4, 0.0), (5.6, 1.6), (5.6, 6.4), (4.4, 8.0), (1.6, 8.0), (0.4, 6.4), (0.4, 1.6), (1.6, 0.0)]
    ],
    "1": [[(1.4, 6.4), (3.0, 8.0), (3.0, 0.0)], [(1.2, 0.0), (4.8, 0.0)]],
    "2": [[(0.5, 6.4), (1.7, 8.0), (4.4, 8.0), (5.6, 6.7), (5.6, 5.1), (0.4, 0.0), (5.7, 0.0)]],
    "3": [
        [(0.6, 6.8), (1.8, 8.0), (4.4, 8.0), (5.5, 6.8), (5.5, 5.2), (4.1, 4.2), (2.4, 4.2)],
        [(4.1, 4.2), (5.7, 3.0), (5.7, 1.2), (4.4, 0.0), (1.6, 0.0), (0.4, 1.2)],
    ],
    "4": [[(4.4, 0.0), (4.4, 8.0), (0.3, 2.4), (5.8, 2.4)]],
    "5": [[(5.5, 8.0), (0.6, 8.0), (0.4, 4.6), (1.8, 5.2), (4.4, 5.2), (5.7, 3.9), (5.7, 1.3), (4.4, 0.0), (1.5, 0.0), (0.4, 1.1)]],
    "6": [[(5.2, 7.0), (4.0, 8.0), (1.7, 8.0), (0.4, 6.3), (0.4, 1.4), (1.7, 0.0), (4.4, 0.0), (5.6, 1.4), (5.6, 3.4), (4.4, 4.6), (1.6, 4.6), (0.4, 3.4)]],
    "7": [[(0.3, 8.0), (5.7, 8.0), (2.2, 0.0)]],
    "8": [
        [(1.7, 4.2), (0.6, 5.1), (0.6, 6.9), (1.8, 8.0), (4.2, 8.0), (5.4, 6.9), (5.4, 5.1), (4.3, 4.2), (1.7, 4.2)],
        [(1.7, 4.2), (0.4, 3.1), (0.4, 1.2), (1.6, 0.0), (4.4, 0.0), (5.6, 1.2), (5.6, 3.1), (4.3, 4.2)],
    ],
    "9": [[(0.8, 1.0), (2.0, 0.0), (4.3, 0.0), (5.6, 1.7), (5.6, 6.6), (4.3, 8.0), (1.6, 8.0), (0.4, 6.6), (0.4, 4.6), (1.6, 3.4), (4.4, 3.4), (5.6, 4.6)]],
    "-": [[(1.0, 4.0), (5.0, 4.0)]],
    "/": [[(0.6, 0.0), (5.4, 8.0)]],
    ".": [[(2.7, 0.0), (3.3, 0.0), (3.3, 0.6), (2.7, 0.6), (2.7, 0.0)]],
    "+": [[(1.0, 4.0), (5.0, 4.0)], [(3.0, 1.8), (3.0, 6.2)]],
    "&": [[(5.6, 0.0), (1.2, 5.5), (1.2, 7.0), (2.4, 8.0), (3.8, 8.0), (4.6, 6.8), (0.5, 2.2), (0.5, 0.9), (1.8, 0.0), (3.9, 0.0), (5.6, 2.4)]],
    " ": [],
}


def draw_rounded_segment_mm(
    mask: np.ndarray,
    x_grid_mm: np.ndarray,
    z_grid_mm: np.ndarray,
    p0_mm: tuple[float, float],
    p1_mm: tuple[float, float],
    stroke_width_mm: float,
    px_per_mm: float,
    canvas_w_mm: float,
    canvas_h_mm: float,
) -> None:
    ax, az = p0_mm
    bx, bz = p1_mm
    pad = stroke_width_mm * 0.65 + 1.0 / px_per_mm
    c0 = max(0, int((min(ax, bx) - pad + canvas_w_mm * 0.5) * px_per_mm))
    c1 = min(mask.shape[1], int((max(ax, bx) + pad + canvas_w_mm * 0.5) * px_per_mm) + 1)
    r0 = max(0, int((canvas_h_mm * 0.5 - max(az, bz) - pad) * px_per_mm))
    r1 = min(mask.shape[0], int((canvas_h_mm * 0.5 - min(az, bz) + pad) * px_per_mm) + 1)
    if c1 <= c0 or r1 <= r0:
        return
    u = x_grid_mm[r0:r1, c0:c1] - ax
    v = z_grid_mm[r0:r1, c0:c1] - az
    dx, dz = bx - ax, bz - az
    denom = dx * dx + dz * dz
    t = np.clip((u * dx + v * dz) / denom, 0.0, 1.0) if denom > 1e-9 else 0.0
    dist = np.hypot(u - t * dx, v - t * dz)
    sub = mask[r0:r1, c0:c1]
    np.maximum(sub, np.clip((stroke_width_mm * 0.5 - dist) * px_per_mm + 0.5, 0.0, 1.0), out=sub)


def draw_ms33558_text(
    mask: np.ndarray,
    x_grid_mm: np.ndarray,
    z_grid_mm: np.ndarray,
    text: str,
    center_x_mm: float,
    center_z_mm: float,
    cap_height_mm: float = 3.97,
    px_per_mm: float = 8.0,
    canvas_w_mm: float = 256.0,
    canvas_h_mm: float = 256.0,
    tracking: float = 0.96,
) -> None:
    """Rasterize clean-room MS33558 engraved capitals centered at (center_x_mm, center_z_mm)."""
    upper = text.upper()
    if not upper:
        return
    step = cap_height_mm / 8.0
    stroke = cap_height_mm * 0.145
    advance = cap_height_mm * tracking
    n = len(upper)
    for idx, ch in enumerate(upper):
        polylines = MS33558_GLYPHS.get(ch, [])
        left_x = center_x_mm + (idx - (n - 1) * 0.5) * advance - 3.0 * step
        for poly in polylines:
            pts = [(left_x + gx * step, center_z_mm + (gy - 4.0) * step) for gx, gy in poly]
            for a, b in zip(pts, pts[1:]):
                draw_rounded_segment_mm(mask, x_grid_mm, z_grid_mm, a, b, stroke, px_per_mm, canvas_w_mm, canvas_h_mm)


def draw_diagonal_hazard_field(
    mask: np.ndarray,
    x_grid_mm: np.ndarray,
    z_grid_mm: np.ndarray,
    center_x_mm: float,
    center_z_mm: float,
    half_w_mm: float,
    half_h_mm: float,
    stripe_period_mm: float = 14.0,
    px_per_mm: float = 8.0,
) -> None:
    """Rasterize 45-degree MIL-DTL-7788 FS 13538 yellow/black diagonal hazard stripes."""
    inside = (np.abs(x_grid_mm - center_x_mm) <= half_w_mm) & (np.abs(z_grid_mm - center_z_mm) <= half_h_mm)
    phase = ((x_grid_mm - center_x_mm) - (z_grid_mm - center_z_mm)) % stripe_period_mm
    half_p = stripe_period_mm * 0.5
    band = np.clip((half_p * 0.52 - np.abs(phase - half_p)) * px_per_mm + 0.5, 0.0, 1.0)
    mask[inside] = np.maximum(mask[inside], band[inside])
