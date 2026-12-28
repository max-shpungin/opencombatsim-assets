# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Right shoulder oxygen unions, eye-relative mm. The two stations use the
same rail and outlet. The taper and shoulder widths are installation fits.
"""
import numpy as np

from loadpaths import islands
from seatwork import FWD, Tools, UP, X


# The knurled socket in hose_shoulder.oxygen starts 6.7 mm along this axis.
SOCKET = np.array([173., -119-.12*508, -252.])+23.74*FWD
OFFSET = np.array([0., -40., -760.])


def shoulder():
    # Start half a millimetre inside the plate. Clear both screw heads at
    # R20.004. Leave a full annular land inside all six flats at each end.
    job = Tools()
    job.turn(SOCKET, FWD, [(-12.24, 19.7), (-1.3, 15.8), (-1.3, 20.)],
             [3, 1], [16, 16, 6], clock=np.pi)
    job.turn(SOCKET, FWD, [(6.7, 20.), (6.7, 15.8)],
             [1], [6, 10], clock=np.pi)
    body, back, front = job.blocks
    # One axial strip in the existing casting enamel. Use the uncut
    # metal tile for each plane through to its inner and outer boundary.
    body[:, 6] = np.repeat([1758, 1826], 17)
    body[:, 7] = np.tile(np.linspace(192, 832, 17), 2)
    for ring in (back, front):
        ring[:, 6:] = [1280, 1216]+7.25*(ring[:, :3]-SOCKET)@np.stack((X, -UP)).T
    mesh = np.vstack(job.blocks)
    xyz = (mesh[:, :3]-OFFSET)[:, [0, 2, 1]]*[1, 1, -1]
    normals = mesh[:, [3, 5, 4]]*[1, 1, -1]
    return xyz, normals, mesh[:, 6:], np.array(job.faces)


def apply(a, sheet, repack):
    xyz, normals, uv, faces = shoulder()

    def match(points):
        dist = np.linalg.norm(points[:, None]-xyz, axis=2)
        assert dist.min(1).max() < .001
        return xyz[dist.argmin(1)]

    for station in ('Front', 'Rear'):
        key = 'EjectionSeat_'+station, 'Northrop_Albedo_PBR'
        v, n, t, f = a.unpack(key)
        p = v[:, [0, 2, 1]]*[1, -1, 1]+OFFSET
        part = islands(p, f)
        casting = part([151.4, -170.99, -271.03])
        nut = part([153., -159.45, -266.49])
        socket = part([153., -151.53, -267.61])
        depth = (p-SOCKET)@FWD
        flats = np.ptp(depth[f[nut]], axis=1) > 7.99
        assert len(casting) == 47 and len(nut) == 20 and flats.sum() == 12
        keep = np.ones(len(f), bool)
        keep[casting] = False
        keep[nut[~flats]] = False

        # The ten-sided flare belongs to the existing outlet. Require an
        # exact weld across the chart split after float32 glTF storage.
        inlet = np.unique(f[socket])
        rim = np.unique(v[inlet[abs(depth[inlet]-6.7) < .001]], axis=0)
        assert len(rim) == 10
        assert np.array_equal((rim*.001).astype('f4'), (match(rim)*.001).astype('f4'))

        # Move the 8 mm stock back 0.3 mm to the start of the knurl flare.
        # Preserve the flat normals and charts, matching both end rings
        # exactly even where the inherited corners differ by a few microns.
        ids = np.unique(f[nut[flats]])
        v[ids] = match(v[ids]-.3*FWD[[0, 2, 1]]*[1, 1, -1])
        run, = a.parts[key]['extras']['source_runs']
        repack(a, key, np.vstack((v, xyz)), np.vstack((n, normals)),
               np.vstack((t, uv)), f, keep, (run[0], len(v)+faces))
