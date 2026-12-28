# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Northrop toe castings, common roller and four distinct contact lands.

Owner 29 shows the bright lower roll and dark embossed name. The extent
of polish and the roll-off into each cheek are visual estimates. Keep all
positions, UVs, name coverage, bearings and boot paths. Local glTF mm.
"""
import numpy as np

from generate import unit
from plate_ink_fit import swatches
from structure import SHELL
from tread import bell, field, indexed, smooth


def coat(maps, x, y, rgb, orm, height, rate):
    dv, du = np.gradient(height)
    m = unit(np.stack([-du*rate[0], dv*rate[1], np.ones_like(du)], axis=2))
    for pic, values in zip(maps, (128+127*m, orm, rgb), strict=True):
        indexed(pic, values.round().clip(0, 255).astype('uint8'), x, y)


def web(maps):
    # The final 17 mm of the tread has only eight vertical samples.
    # Use the actual cast shoulder here, suppressing the narrow vertical
    # streaks of the earlier stretched grain. The relief ends above 940.
    y, x = np.indices((38, 752))
    u = (x-375.5)/5.32
    v = np.interp(y+948.5, [948, 971.34, 975.08, 979], [21.33, 17, 8, 0])
    cheek = bell((69-abs(u))/5.6)
    seam = bell((v-13.9)/2.36)
    shoe = bell((v-15)/5)*bell(u/51)
    tone = 98-22*cheek-25*seam+8*shoe-13*bell((v-6)/5.5)
    tint = tone[:, :, None]+[0, 4, 5]
    orm = np.stack([255-42*cheek-31*seam, 149-19*shoe, 46+38*shoe], axis=2)
    fade = smooth((y-1)/19)[:, :, None]
    for pic, color in zip(maps[1:], (orm, tint), strict=True):
        old = np.array(pic.crop((0, 948, 752, 986)).convert('RGB'), dtype=float)
        indexed(pic, np.rint(old+fade*(color-old)).astype('uint8'), 0, 948)


def roller(maps):
    # Unwrap angle in the two coordinates of the shaft section. Lateral
    # brushing must not repeat the same axial noise up each meridian.
    # The x=204/308 seam has identical relief and six texels of padding.
    y, x = np.indices((280, 116))
    u = (y-139.5)*148.9/254
    theta = ((x+198.5-261.2) % 104)*np.pi/52
    c, s = 11*np.cos(theta), 11*np.sin(theta)
    satin = .52*field(.105*u, s, 1.62, 441)+.48*field(.075*u, c, 1.26, 612)
    load = bell((u-2.1)/48)*bell((s-3.1)/5.2)*smooth((c+1)/10)
    wear = smooth((68-abs(u))/12)*(.49+.51*load)
    end = smooth((abs(u)-60)/9)
    groove = bell((abs(u)-68.6)/1.16)
    rim = bell((abs(u)-71.5)/1.1)
    tone = 104+49*wear+3.3*satin-39*end-30*groove+59*rim
    rough = 137-41*wear-39*rim-11*groove+1.8*satin
    metal = 89+66*wear-42*end+112*rim
    # Restrict the companion relief to the lathe grooves, outside the
    # diffuse contact. Keep the broad working cylinder optically smooth.
    height = .055*rim-.11*groove
    coat(maps, 198, 1088, tone[:, :, None]+[0, 4, 5],
         np.stack([255-59*groove, rough, metal], axis=2), height,
         (104/(22*np.pi), 254/148.9))


def lands(maps):
    # Developed lip axes in mm. Match the four independent contact paths
    # in restraints.lips, including the second plant on the instructor's left.
    y, x = np.indices((43, 376))
    u = (x-187.5)*135.8/360
    d = np.interp(y+.5, [6, 15.2, 21.67, 28.14, 37], [-7.63, -3.16, 0, 3.16, 7.63])
    mask = smooth((68-abs(u))/11)
    for k, (center, width, skew, weight) in enumerate(
            ((12, 33, .018, 1.), (-13, 26, -.019, .86),
             (26, 39, .012, .69), (-2, 25, .028, .53))):
        grain = field(u*.22, d, .83, 928+k)
        fine = field(u, .38*d, 1.26, 512+k)
        toe = bell((u-center)/width)
        if k == 2:
            toe += .53*bell((u+25)/13)
        travel = d-.41-(u-center)*skew-.00036*(u-center)**2+.16*grain
        pressure = np.clip(toe*weight*(1+.075*fine+.038*grain), 0, 1)
        satin = mask*bell((d-.27)/5.4)
        polished = mask*pressure*bell(travel/(2.1+1.7*pressure))
        edge = mask*bell((travel+.86)/.79)*(.31+.69*pressure)
        root = bell((d+7.22)/.91)
        tone = (85+15*mask+54*satin+48*polished+17*edge
                +satin*(4*grain+2*fine)-25*root)
        rough = 150-39*satin-27*polished-13*edge+2.8*grain
        metal = 51+59*satin+49*polished+16*edge
        ao = 214+41*mask-50*root
        height = .011*grain*satin-.032*polished-.042*root
        coat(maps, 376*(k % 2), 986+43*(k//2), np.minimum(tone, 209)[:, :, None]+[0, 4, 5],
             np.stack([ao, rough, metal], axis=2), height, (360/135.8, 2.05))


def crests(a, key):
    # The existing casting charts meet exactly at 848 and 880, but the
    # two vertex normals formerly pointed almost at right angles there.
    # Ease each shoulder onto its local bisector along the whole return.
    v, n, t, f = a.unpack(key)
    x, y = t.T
    wall = (y >= 1743.99) & (y <= 2032.01) & (x >= 848) & (x <= 880)
    sides = np.isin(x, [848, 880]) & wall
    crest = np.flatnonzero(sides)
    groups, inverse, count = np.unique(v[crest], axis=0, return_inverse=True, return_counts=True)
    assert len(groups) == 18 and (count == 2).all()
    contact = np.argsort(inverse.ravel()).reshape(-1, 2)
    assert (np.ptp(x[crest[contact]], axis=1) == 32).all()
    crown = unit(n[crest[contact]].sum(1))
    n[crest] = crown[inverse.ravel()]
    shoulder = np.flatnonzero(wall & np.isin(x, [851, 877]))
    # Use the same longitudinal station even at the additional UV split
    # on the port flange. The two rubbed edges have different draft.
    same = (v[shoulder, None, 1] == groups[:, 1]) & (v[shoulder, None, 0]*groups[:, 0] > 0)
    assert (same.sum(1) == 1).all() and len(shoulder) == 45
    n[shoulder] = unit(n[shoulder]+.21*crown[same.argmax(1)])
    a.put(key, v, n, t, f)


def apply(a, sheet, repack):
    for station in ('Front', 'Rear'):
        for side in ('l', 'r'):
            crests(a, ('Brake_'+station+'_'+side, SHELL))
    maps = [sheet(a, i) for i in (21, 22, 23)]
    # The standard ramp ends at 179. Avoid stepping directly into ivory
    # on the rubbed alloy. Allocate only unreferenced palette entries.
    swatches(maps[2], np.array([[v, v+4, v+5] for v in (185, 191, 197, 203, 209)]))
    web(maps)
    roller(maps)
    lands(maps)
