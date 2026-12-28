# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Port headbox fitting and starboard hose union in RFU eye-relative mm.

Fig 1-70 and owner 33, 35 give the location of the projecting dark shoe
under the drogue cover. Its profile dimensions and captive end are inferred.
Keep the warning cover, gas lead, rail and oxygen shoulder datums intact.
"""
import numpy as np

from generate import unit
from quadrants import Batch, join
from rail_union import FWD, OFFSET, SOCKET, UP, X
from seat_cradle import SEAT, coords, paint, panel
from tread import bell, field, smooth


SHOE = [(1026, 768+135*i, 86, 135) for i in range(2)]
FLAT = [(1962, 744+148*i, 82, 148) for i in range(2)]
# Outer contour in the port plane. Pin centre falls aft of the gas lead.
SECTION = np.array([[-248., -140.65], [-220.7, -140.65], [-218., -143.35],
                    [-218., -155.6], [-221.25, -158.85], [-248.45, -158.85],
                    [-253.05, -155.4], [-254.6, -147.2]])
CENTRE = np.array([-236.3, -149.75])


def lug(box):
    # The rear face is buried in the curved cheek. Form the nose with
    # a continuous rolled arris terminating in the flat port face.
    yz = SECTION
    delta = np.roll(yz, -1, 0)-yz
    out = unit(np.c_[-delta[:, 1], delta[:, 0]])
    prev = np.roll(out, 1, 0)
    inset = (prev+out)/(1.+(prev*out).sum(1, keepdims=True))

    def ring(x, bevel):
        return np.c_[np.full(len(yz), x), yz-bevel*inset]

    rows = np.stack([ring(-138.25, 0.), ring(-171., 0.), ring(-172.85, 1.85)])
    pieces = []
    ends = np.array([(0, i, i+1) for i in range(1, len(yz)-1)])
    uv = np.array(box[:2])+.5*np.array(box[2:])+3.25*(rows[-1, :, 1:]-CENTRE)[:, ::-1]
    pieces.append((rows[-1], np.tile(-X, (len(yz), 1)), uv, ends))
    pieces.append((rows[0], np.tile(X, (len(yz), 1)), [1280., 512.]+yz-CENTRE, ends[:, ::-1]))
    # The same unmarked black enamel as the supporting rail. Develop
    # each of the eight walls from its own plane through the bevel.
    for i in range(len(yz)):
        ids = [i, (i+1) % len(yz)]
        p = rows[:, ids]
        wall = np.c_[np.zeros(2), unit(.5*unit(inset[ids])+out[i])]
        n = np.stack([wall, wall, np.tile(-X, (2, 1))])
        s = (p[:, :, 1:]-yz[ids].mean(0))@unit(delta[i])
        t = np.array([-18., 14.75, 17.375])[:, None]+0.*s
        pieces.append(panel(p, n, [1280., 512.]+np.dstack((s, t))))
    v, n, t, f = join(*pieces)
    return ((v-OFFSET)[:, [0, 2, 1]]*[1, 1, -1],
            n[:, [0, 2, 1]]*[1, 1, -1], t, f)


def flats(b, box):
    # These corners belong only to the six planar wrench flats. Keep the
    # annular faces and the exact weld to the knurled flare on the stock die.
    p = b.v[:, [0, 2, 1]]*[1, -1, 1]+OFFSET-SOCKET
    depth = p@FWD
    radius = np.linalg.norm(p@np.stack((X, UP)).T, axis=1)
    rim = (abs(radius-20.) < .03) & (depth > -1.31) & (depth < 6.71)
    mask = rim[b.f].all(1)
    ids = np.unique(b.f[mask])
    assert mask.sum() == 12 and len(ids) == 24 and not np.isin(ids, b.f[~mask]).any()
    n = b.n[ids][:, [0, 2, 1]]*[1, -1, 1]
    along = (p[ids]*np.cross(FWD, n)).sum(1)
    assert np.allclose(abs(along), 10., atol=.001)
    # Shift the brush direction phase on neighbouring facets without
    # shifting the two polished edge lands at the ends of each facet.
    shift = n@(7.5*X+4.25*UP)
    b.t[ids] = np.array(box[:2])+[41., 74.]+np.c_[6.5*(depth[ids]-2.7)+shift, 6.5*along]


def enamel(a, sheet, box, station):
    x, y = coords(box)
    s = (y-67.5)/3.25
    h = (x-43.)/3.25
    r = np.hypot(s+9.45, h+.15)
    # A low, dark captive pin on the aft end. Its shoulder is worn
    # where the pin seats, leaving the broad field of enamel intact.
    crown = smooth((4.72-r)/.74)
    ring = bell((r-4.66)/.375)
    polish = bell((r-4.)/.53)
    dish = smooth((3.53-r)/.72)
    grain = field(s, h, 1.16, 3051+station)
    wear = polish*smooth(.48+.25*grain+.39*np.sin(h+.16*s+station*2.3))
    shoulder = bell((abs(h)-6.5)/.94)
    tint = (36.+11.*crown-25.*ring+12.*polish-8.*dish+33.*wear+4.*shoulder+1.17*grain)
    height = .65*crown-.18*ring+.098*polish-.27*dish+.008*grain
    paint(a, sheet, box, np.maximum(20., tint)[:, :, None]+[0., 3., 6.],
          3.25*height, 255.-81.*ring, 155.-16.*crown-56.*wear-27.*polish,
          20.+54.*crown+57.*polish+98.*wear)


def satin(a, sheet, box, station):
    x, y = coords(box)
    s = (x-41.)/6.5
    h = (y-74.)/6.5
    # No chips cut through the wrench faces. A light brush and a narrow
    # polish at the edges leave the underlying turned stock legible.
    grain = field(.14*s, h, .21, 144+station)
    wash = field(s, h, 2.55, 218+station)
    land = bell((abs(h)-9.68)/.53)
    tone = (173.+1.45*grain+1.92*wash+5.8*land)
    paint(a, sheet, box, tone[:, :, None]+[0., 6.5, 10.5], .021*grain,
          np.full_like(h, 255.), 80.+2.6*wash+2.5*grain-7.*land, 214.)


def apply(a, sheet, repack):
    used = []
    for key in a.parts:
        if key[1] == SEAT:
            _, _, t, f = a.unpack(key)
            used.append(t[f])
    tri = np.concatenate(used)
    lo, hi = tri.min(1), tri.max(1)
    for x, y, w, h in SHOE+FLAT:
        assert x+w <= 1024 or y > 260
        assert not ((lo < [x+w, y+h]) & (hi > [x, y])).all(1).any(), (x, y)
    for rear, station in enumerate(('Front', 'Rear')):
        enamel(a, sheet, SHOE[rear], rear)
        satin(a, sheet, FLAT[rear], rear)
        b = Batch(a, ('EjectionSeat_'+station, SEAT))
        flats(b, FLAT[rear])
        b.add(0, lug(SHOE[rear]))
        b.end()
