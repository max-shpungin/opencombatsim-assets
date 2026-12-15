"""Verified sRGB BaseColor, Linear ORM (R=AO, G=Roughness, B=Metallic), and OpenGL +Y Normal map synthesizer.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

import numpy as np


def write_rgb8_png(path: Path, rgb_uint8: np.ndarray) -> Path:
    """Write a deterministic unfiltered/Sub-filtered RGB8 PNG with zero color-profile corruption on linear maps."""
    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    arr = np.clip(np.rint(rgb_uint8), 0, 255).astype(np.uint8, copy=True)
    h, w = arr.shape[:2]
    filtered = arr.copy()
    filtered[:, 1:] = arr[:, 1:] - arr[:, :-1]
    scanlines = b"".join(b"\x01" + row.tobytes() for row in filtered)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(scanlines, 7))
        + chunk(b"IEND", b"")
    )
    return path


def heightfield_to_opengl_normal_rgb8(height_mm: np.ndarray, px_per_mm: float, strength: float = 1.0) -> np.ndarray:
    """Convert a top-down heightfield (row 0 = top/+V, negative height = engraved recess) to glTF OpenGL +Y tangent normal RGB8.

    Convention verification:
      - In top-down image coordinates, row index increases downward (-V in glTF/OpenGL UV where +V points UP).
      - Inside a horizontal engraved groove (height < 0), at the bottom inner wall (larger row index),
        height increases as row increases (`dH/drow > 0`), which means `dH/dV < 0`, so the surface normal points
        UPWARD (`+V` / `+Y` green > 128) to catch top-down Noon/Glint light as CONCAVE.
    """
    step_mm = 1.0 / float(px_per_mm)
    dh_drow, dh_dcol = np.gradient(height_mm.astype(np.float32), step_mm, step_mm)
    nx = -dh_dcol * float(strength)
    ny = dh_drow * float(strength)
    nz = np.ones_like(nx, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    rgb = np.stack(
        [
            (nx * inv_len * 0.5 + 0.5) * 255.0,
            (ny * inv_len * 0.5 + 0.5) * 255.0,
            (nz * inv_len * 0.5 + 0.5) * 255.0,
        ],
        axis=-1,
    )
    return np.clip(np.rint(rgb), 0, 255).astype(np.uint8)


def verify_normal_concavity() -> bool:
    """Self-test ensuring recessed grooves produce +Y (green > 128) on their lower inner wall and -Y (green < 128) on their upper inner wall."""
    h = np.zeros((32, 32), dtype=np.float32)
    for r in range(12, 21):
        depth = -0.35 * np.sin((r - 11) * np.pi / 10.0)
        h[r, 6:26] = depth
    n_rgb = heightfield_to_opengl_normal_rgb8(h, px_per_mm=8.0)
    upper_wall_green = float(n_rgb[13, 16, 1])
    lower_wall_green = float(n_rgb[19, 16, 1])
    if not (upper_wall_green < 126.0 and lower_wall_green > 130.0):
        raise AssertionError(
            f"Inverted OpenGL +Y normal concavity! upper_wall_G={upper_wall_green}, lower_wall_G={lower_wall_green}"
        )
    return True


def pack_orm_rgb8(ao: np.ndarray, roughness: np.ndarray, metallic: np.ndarray) -> np.ndarray:
    """Pack Linear glTF 2.0 ORM texture: R = Ambient Occlusion, G = Roughness, B = Metallic."""
    rgb = np.stack(
        [
            np.clip(ao, 0.0, 1.0) * 255.0,
            np.clip(roughness, 0.0, 1.0) * 255.0,
            np.clip(metallic, 0.0, 1.0) * 255.0,
        ],
        axis=-1,
    )
    return np.clip(np.rint(rgb), 0, 255).astype(np.uint8)
