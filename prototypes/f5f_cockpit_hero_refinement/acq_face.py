# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Smooth the final ACQ casting without moving its die, legend or bearing."""
import numpy as np


def apply(a, sheet, repack):
    for station in ('Pilot_Panels', 'Instructor_Panels'):
        key = station, 'F2_Finishes'
        v, n, t, f = a.unpack(key)
        # Select the two front rings and the four corners of the opening
        # for the separate ACQ legend. Keep the rolled rim's side mapping.
        face = ((v[:, 0] > -361.2) & (v[:, 0] < -357.7) & (n[:, 0] > .89)
                & (t[:, 0] < 170) & (t[:, 1] > 650) & (t[:, 1] < 817))
        take = face[f].all(1)
        assert take.sum() == 52
        p, first, index = np.unique(v[f[take]].reshape(-1, 3), axis=0,
                                    return_index=True, return_inverse=True)
        outer = np.isin(f[take].ravel()[first], np.unique(f[~take]))
        assert len(p) == 36 and outer.sum() == 16

        # The former fan used a separate normal for each incident triangle.
        # Match the fillet at the outer ring. Ease the lower and aft returns
        # into the flat die at x = -357.8, shared with the engraved insert.
        d = n[f[take].ravel()[first]].copy()
        x, y, z = p[~outer].T
        down = np.minimum(y+484.05, 0.)*.010
        aft = np.maximum(z+185.5, 0.)*.0034
        slope = np.column_stack([np.ones_like(x), down, aft])
        slope[np.abs(x+357.8) < .001] = [1., 0., 0.]
        d[~outer] = slope / np.linalg.norm(slope, axis=1, keepdims=True)

        # Project the whole face in one frame. Stay within the plain
        # lacquer between the two bands of rubbed edges on this chart.
        uv = [88., 734.] + (p[:, [2, 1]]+[194., 482.])*[1.12, -1.12]
        assert (uv > [48, 710]).all() and (uv < [128, 758]).all()
        rest = np.unique(f[~take])
        f[~take] = np.searchsorted(rest, f[~take])
        f[take] = len(rest)+index.reshape(-1, 3)
        a.put(key, np.vstack([v[rest], p]), np.vstack([n[rest], d]),
              np.vstack([t[rest], uv]), f)
