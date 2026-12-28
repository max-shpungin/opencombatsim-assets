# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Port light plate ends in glTF millimetres, T.O. 1F-5E-1 Figs. 1-25 and 1-26.

Use the outboard foot of the pilot AOA box at the quadrant. The cheek
and the light plate are both registered. Estimate the intervening press
tool and fit its two exposed ends against the installed cheek faces.
"""
import numpy as np

from generate import unit
from plate_lands import fold
from quadrants import Batch, F, H, OXIDE, PILOT, INSTRUCTOR, boxes, place, plate_frame
from rim_stock import SLOT


def foot(frame, inboard):
    # The 3 mm cheek has a constant x in the cockpit. Solve for the
    # matching edge on each station of the pitched light plate.
    wall = 7.85 if inboard else 4.85
    extent = 9.78 if inboard else -9.63
    side = 1 if inboard else -1

    def outline(z, flare):
        inner = (wall-z*frame[0, 2])/frame[0, 0]
        outer = extent+side*flare
        a, b = -43.73-flare, -31.67+flare
        edge = outer-.82*side
        points = [(inner,a,z), (edge,a,z), (outer,a+.82,z),
                  (outer,b-.82,z), (edge,b,z), (inner,b,z)]
        return np.array(points[::side])

    top = outline(.66, 0)
    low = outline(-.81, .14 if inboard else .28)
    # The inboard shoulder meets a second bevel just under the
    # legend. Return it into the flat only, short of the quadrant.
    if inboard:
        low[2:] = outline(-.08, .14)[2:]
    front = np.tile([0., 0., 1.], (6, 1))
    d = np.diff(top, axis=0)
    out = unit(np.cross(d, front[:5]))
    radial = unit(np.vstack((out[0], out[1:]+out[:-1], out[-1])))
    v = np.vstack((top, top, low))
    n = np.vstack((front, unit(radial+.83*front), radial))
    # Use the planar case back and the developed ferrule shoulder.
    u = 1038+52*(top[:, 0]-top[:, 0].min())/np.ptp(top[:, 0])
    s = np.r_[0, np.cumsum(np.linalg.norm(d, axis=1))]
    s = 21+95*s/s[-1]
    t = np.vstack((np.c_[u, 1820-4*(top[:, 1]+37.7)], np.c_[s, s*0+1070],
                   np.c_[s, s*0+1096]))
    j, k = np.arange(1, 5), np.arange(6, 11)
    f = np.vstack((np.c_[0*j, j, j+1], np.c_[k+1, k, k+6], np.c_[k+1, k+6, k+7]))
    return v, n, t, f


def apply(a, sheet, repack):
    angle = np.deg2rad(np.arange(12)*30-75)
    ring = 5.84*np.c_[np.cos(angle), np.sin(angle)]
    j = np.arange(1, 13)
    fan = np.c_[0*j, j, np.roll(j, -1)]
    for rear, node in enumerate((PILOT, INSTRUCTOR)):
        caps = Batch(a, (node, H))
        steel = Batch(a, (node, F))
        poles = np.linalg.norm(caps.t-SLOT, axis=1) < .001
        for origin, tilt, width, length in boxes(rear):
            if origin[0] > 0:
                continue
            frame = plate_frame(tilt)
            up = frame[:, 2]
            u, v, z = ((caps.v-origin)@frame).T
            ends = poles & (abs(u)<width/2) & (abs(v)<length/2) & (abs(z-1.15)<.001)
            assert ends.sum() == 2 and abs(abs(v[ends])-length/2+6.38).max() < .001
            for i in np.flatnonzero(ends):
                sign = np.sign(v[i])
                axis = sign*frame[:, 1]
                tangent = np.cross(up, axis)
                base = caps.v[i]-1.15*up
                cut = (caps.f == i).any(1)
                ids = np.unique(caps.f[cut])
                rim = ids[ids != i]
                # Recover the fitted drive direction even when the rear
                # sectors of the pilot screw have already been culled.
                plane = np.array([axis, tangent])
                old = (caps.v[rim]-base)@plane.T
                assert abs(np.linalg.norm(old, axis=1)-4.75).max() < .001
                clock = np.linalg.lstsq(old, caps.t[rim]-SLOT, rcond=None)[0]
                assert abs(old@clock+SLOT-caps.t[rim]).max() < .002
                assert abs(np.linalg.svd(clock, compute_uv=False)-16).max() < .001
                radial = ring@plane
                if not rear and origin[2] == -356 and sign < 0:
                    # Preserve both engraved meshes and the entire OFF
                    # margin. Cover the cut seat on each side of the cheek.
                    assert 8 <= cut.sum() <= 10
                    base = origin+frame@[-3.55, -37.78, .66]
                    for inside in (False, True):
                        steel.add(OXIDE, place(foot(frame, inside), frame, origin))
                else:
                    assert cut.sum() == 10
                    vtx, normals, uv, faces = fold(radial[1:5], axis, tangent, up, 5.28, 1.50, 1.03)
                    steel.add(OXIDE, (base+vtx, normals, uv, faces))
                face = (np.vstack((base+1.15*up, base+radial)),
                        np.vstack((up, unit(up+.109*radial))),
                        np.vstack((SLOT, SLOT+ring@clock)), fan)
                caps.replace(cut, face, 0)
        steel.end()
        caps.end()
