# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Local, endpoint-preserving reduction with independent material wedges."""
import numpy as np

from geometry import Part
from decimate import Reducer


def collapse(pc, count, locks=None, seam=.1, quality=.000025, strict=0):
    if len(pc) <= count:
        return pc
    tri = np.ascontiguousarray(pc.tri, dtype=np.float64)
    _, ids, inv = np.unique(np.rint(pc.xyz.reshape(-1, 3)*1e6).astype(np.int32),
                            axis=0, return_index=True, return_inverse=True)
    pts = np.ascontiguousarray(pc.xyz.reshape(-1, 3)[ids], dtype=np.float64)
    ix = np.ascontiguousarray(inv.reshape(-1, 3), np.int32)
    mask = np.zeros(len(pts), np.uint8)
    if locks is not None:
        mask[ix[locks]] = 1
    job = Reducer(pts, ix, tri, pc.finish, mask, seam, quality, strict)
    keep = job.run(count)
    assert job.count == len(keep) > 0, pc.name
    out = pc.select(keep)
    r = np.array([job.faces[k]+job.corner[k] for k in keep], np.int32)
    out.tri = tri.reshape(-1, tri.shape[-1])[r[:, 3:]]
    out.tri[:, :, :3] = pts[r[:, :3]]
    if tri.shape[-1] > 8:
        # The deformation belongs to the retained endpoint even when
        # it straddles a hard normal or a different rubber finish.
        out.tri[:, :, 8:11] = tri.reshape(-1, tri.shape[-1])[ids[r[:, :3]], 8:11]
    return out
