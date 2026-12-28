# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Northrop Improved seat. Fig 1-70, photo 11, owner 31, 34 and 35.

Retain the fitted covers, welts and back frame in eye-relative millimetres.
The transverse rivet levels and head diameter follow ejection_seat.frame.
Intermediate fasteners, vertical pitch and paint finish are visual estimates.
"""
import numpy as np

from seatwork import BACK, FWD, UP, X, finish
from tread import bell, smooth, field


def charts(a, rear):
    key = 'EjectionSeat_'+('Rear' if rear else 'Front'), 'Northrop_Albedo_PBR'
    v, n, t, f = a.unpack(key)
    p = v[:, [0, 2, 1]]*[1, -1, 1]+[0, -40, -760]
    x, h, d = np.stack([X, UP, FWD])@(p-BACK).T

    def face(on_plane, count):
        selected = on_plane[f].all(1)
        ids = np.unique(f[selected])
        assert selected.sum() == count and not np.isin(ids, f[~selected]).any()
        return ids

    # Stack the two independent pads beside the pan. Retain all three
    # original planar projections and the separate stitched edging.
    u, w = t.T
    pad = (u < 640) & (w > 1024) & (w < 1536) & (p[:, 2] > -170) & (abs(x) < 129)
    assert pad.sum() > 300 and not (pad[f].any(1) ^ pad[f].all(1)).any()
    assert abs(u[pad]-160-320*rear).max() < 114
    t[pad] = [142, 1152+268*rear]+(t[pad]-[160+320*rear, 1280])*[1.08*660/607, .97*330/479]

    # The black swatch behind the belts also appears on the grip, switches
    # and fittings. Isolate the existing fan and the two raised inner ribs.
    pan = face((abs(d) < .01) & (abs(x) < 190) & (abs(h) < 334), 28)
    t[pan] = np.c_[466-x[pan]*342/378, 1298-h[pan]*560/666]
    ribs = face((abs(d-2) < .01) & (abs(abs(x)-148) < 6) & (abs(h) < 309), 12)
    across = x[ribs]-148*np.sign(x[ribs])
    t[ribs] = np.c_[344+h[ribs]*1.08, 938-across*1.25]
    a.put(key, v, n, t, f)


def creases(x, z, rear):
    # The two sewn covers retain the same pulls as settling.covers.
    levels = (([-128, -117, -81, -36, 27, 43], [-138, -90, -64, 7, 47]),
              ([-137, -104, -44, -27, 12, 43], [-126, -118, -73, -16, 33]))
    fold = 0.
    for side, heights in zip((-1, 1), levels[rear]):
        for j, level in enumerate(heights):
            d = 79-.218*level-side*x
            rise = np.sin(level*1.39)
            pull = z-level-.43*rise*d+.004*d*d+2.3*np.sin(j+side+x*.067)
            reach = bell((d-7)/(18+7*rise))*smooth((d+11)/14)
            fold += reach*(.58*bell((pull-3.3)/3)-bell(pull/1.86))
    return fold


def pad(a, sheet, rear):
    row, col = np.indices((268, 284))
    x = (col+.5-142)/1.08
    z = (128-row-.5)/.97-25
    side = 2*rear-1
    fold = creases(x, z, rear)
    # Match the actual depression under each helmet. The slight sweep
    # of the pressure mark differs between the two resting positions.
    xx = x-17*side
    zz = z+18+16*side
    cloud = field(x, z, 21, 711+rear)+.4*field(x, z, 8, 575+rear)
    load = bell((xx+.19*side*zz)/48)*bell(zz/68)
    load += .28*bell((xx-14*side)/36)*bell((zz+33)/46)
    polish = np.clip(load*(.91+.066*cloud), 0, 1)

    # Flatten the embossed grain at contact. Keep the diffuse colour nearly
    # constant there so a low contrast stain cannot break into large steps.
    rng = np.random.default_rng(6312+rear)
    tooth = rng.standard_normal(x.shape)
    grain = .6*field(x, z, 1.65, 1384+rear)+.6*tooth
    grain *= smooth((132-abs(x)-.185*(z+155))/11)*(1-.28*polish)
    tone = 35+.38*cloud+1.15*polish+6.6*fold+1.7*grain
    rough = np.clip(149-27*polish+2*cloud-1.8*grain*polish, 123, 146)
    height = .71*fold+.032*cloud+.024*grain-.75*polish
    finish(a, sheet, 0, 1024+268*rear, np.clip(tone, 30, 43)[:, :, None]+[0, 3, 6],
           rough, 4, height)


def heads(a, sheet, left, top, radius, bed, edge, cloud):
    # Shallow round painted heads. The rolled shoulder and narrow seating
    # ring change both the reflected highlight and the local enamel.
    dome = np.maximum(0, 1-(radius/3.2)**2)
    rim = bell((radius-3.3)/.56)
    seat = bell((radius-3.65)/.98)
    rough = 158+2.6*cloud-21*dome+6*rim-6*edge
    tone = 35+.18*cloud+9*dome-8*seat+3*edge-4*bed
    height = .83*dome-.17*rim+.07*edge
    finish(a, sheet, left, top, np.clip(tone, 27, 46)[:, :, None]+[0, 3, 6],
           rough, 20, height)


def back(a, sheet):
    # The common pressing has factory rivets and no individual scuff marks.
    row, col = np.indices((568, 352))
    x = (466-288-col-.5)*378/342
    h = (1298-1016-row-.5)*666/560
    du = np.minimum.reduce([abs(abs(x)-k) for k in (25, 52, 79, 105, 131)])
    dv = np.minimum.reduce([abs(h-k) for k in (-59, 83, 226)])
    radius = np.hypot(du, dv)
    joint = abs(abs(x)-148)
    end = smooth((309-abs(h))/6)
    bed = bell((joint-5.5)/1.4)*end
    edge = bell((joint-7.3)/1.2)*end
    cloud = field(x, h, 48, 395)+.24*field(x, h, 12, 935)
    # Step around the grip stripe on 8-texel boundaries to protect its
    # first mip. The lower left corner of the fan sits inside the bucket.
    for start, stop, cut in ((0, 560, 0), (560, 564, 40), (564, 568, 96)):
        zone = np.s_[start:stop, cut:]
        heads(a, sheet, 288+cut, 1016+start, radius[zone], bed[zone], edge[zone], cloud[zone])

    # On the 11 mm ribs the normal follows the long axis of the strip.
    row, col = np.indices((28, 688))
    h = (col+.5-344)/1.08
    x = (row+.5-14)/1.25
    dv = h-24*np.clip(np.rint(h/24), -12, 12)
    edge = bell((abs(x)-4.8)/.65)
    heads(a, sheet, 0, 924, np.hypot(x, dv), 0., edge, field(x, h, 27, 113))


def apply(a, sheet, repack):
    for rear in (0, 1):
        charts(a, rear)
        pad(a, sheet, rear)
    back(a, sheet)
