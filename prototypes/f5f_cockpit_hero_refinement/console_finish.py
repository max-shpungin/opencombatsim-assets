# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 console fittings in local glTF millimetres and native map texels.

Owner 01, 17, 19, 20 and 22 guide the separation of the ivory tuning
wheels, lacquered selectors and retaining metal. The gloss, saturation
and handling paths are estimates. Keep all fitted corners, spindle
sections, wrench flats, engraving, pointer dies and switch settings.
"""
import numpy as np
from PIL import Image

from generate import unit
from patina import unique_uv, vacant
from quadrants import F, H, boxes, plate_frame
from tread import bell, field, smooth


def store(pic, origin, data):
    pic.paste(Image.fromarray(np.clip(np.rint(data), 0, 255).astype('uint8')), origin)


def finish(a, sheet, origin, rgb, rough, metal, ao=255):
    orm = np.stack(np.broadcast_arrays(ao, rough, metal), axis=-1)
    store(sheet(a, 29), origin, rgb)
    store(sheet(a, 28), origin, orm)


def check(v, n, t, f):
    p = v[f]
    face = unit(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]))
    assert (face[:, None]*n[f]).sum(2).min() > .02
    tex = t[f].astype('f4')
    full = np.linalg.det(np.diff(tex, axis=1))
    half = np.linalg.det(np.diff(tex.astype('f2').astype(float), axis=1))
    assert np.all(full*half > 0)


def write(a, k, v, n, t, f):
    # Keep geometry, normals and index sharing across identical hardware.
    # Only fork UVs when the same accessor needs a second registration.
    accessor = a.parts[k]['attributes']['TEXCOORD_0']
    if accessor in a.pending and a.pending[accessor] != (t/2048).astype('<f4').tobytes():
        unique_uv(a, k, t)
    a.put(k, v, n, t, f)


def ivory(a, sheet):
    # The cap is on one die in the approved artwork for all twelve
    # wheels. Keep the entire inked groove, its walls and relief exactly.
    box = (1925, 174, 2021, 268)
    paint, orm = [np.array(sheet(a, i).crop(box)) for i in (29, 28)]
    bare = (paint == [209, 207, 193]).all(2)
    y, x = np.indices(bare.shape, dtype=float)
    x += box[0]+.5-1973
    y += box[1]+.5-221
    assert np.array_equal(~bare, abs(x) < 6)
    r = np.hypot(x, y)
    touch = bell((abs(x)-23)/12)*bell(y/25)
    roll = bell((r-36)/4)
    shade = 168+7*touch+4*roll-6*bell((abs(x)-8)/2.5)
    paint[bare] = np.rint(shade[bare, None]+[2, 1, -8])
    orm[bare, 1] = np.rint((139-26*touch-19*roll)[bare])
    store(sheet(a, 29), box[:2], paint)
    store(sheet(a, 28), box[:2], orm)

    # Reuse the developed flute strip. Each setting has its own axial
    # polish, with an even crest at both ends of every four-flute repeat.
    # The other seat uses a different order. No identifiable nick occurs
    # on these shared dies. Preserve the original transverse relief.
    origin = (1822, 176)
    normal = np.asarray(sheet(a, 30).crop((1822, 221, 1921, 222))).copy()
    normal[:, :7] = normal[:, 84:91]
    normal[:, 91:] = normal[:, 7:15]
    for i in range(6):
        y, x = np.indices((19, 99), dtype=float)
        u = (x-7)*2*np.pi/21
        w = np.clip((y-3)/12, 0, 1)
        crest = (.5+.5*np.cos(u))**1.6
        touch = crest*bell((w-(.30, .44, .56, .38, .52, .41)[i])/.40)
        bed = smooth((w-.64)/.36)
        top = smooth((.20-w)/.20)
        shade = (146, 138, 143, 150, 144, 140)[i]+23*crest+9*touch-19*bed
        shade += (169-shade)*top
        rgb = shade[..., None]+[2, 0, -10]
        rough = 151-16*crest-34*touch+11*bed-9*top
        offset = (origin[0], origin[1]+i*19)
        finish(a, sheet, offset, rgb, rough, 5, 255-33*bed)
        store(sheet(a, 30), offset, np.broadcast_to(normal, rgb.shape))

    for rear, prefix in enumerate(('', 'Rear_')):
        for i in range(6):
            name = f'uhf_tuning_{i}_knob' if i else 'uhf_channel_knob'
            k = (prefix+name, F)
            v, n, t, f = a.unpack(k)
            (_, wall), (paint, cap), _ = a.parts[k]['extras']['source_runs']
            assert paint == 'Console engraved faces' and wall == 2*cap
            side = np.unique(f[:wall])
            face = np.unique(f[wall:wall+cap])
            assert not np.isin(side, f[wall:]).any()
            assert not np.isin(face, f[wall+cap:]).any()
            assert np.allclose(t[side].min(0), [1829.5, 181.5])
            assert np.allclose(t[side].max(0), [1913.5, 284.125])
            j = (i+3*rear) % 6
            t[side, 1] = 179.5+19*j+12*(t[side, 1]-181.5)/102.625
            # Blend the tangent through the crown. Leave the underside,
            # shaft, cap pole and all stripe coordinates untouched.
            for ids, angle in ((side, 36.), (face, 50.)):
                rim = ids[(v[ids, 1] > 9.8) & (v[ids, 1] < 10.)]
                assert len(rim) >= cap
                radial = unit(v[rim]*[1, 0, 1])
                n[rim] = unit(radial+[0, np.tan(np.radians(angle)), 0])
            check(v, n, t, f[:wall+cap])
            write(a, k, v, n, t, f)


def bars(a, sheet):
    # Use the original MODE/RANGE mould swatch. The stations can share
    # the clean moulding. Vary the contact area on each skirt separately.
    # Both cheeks have an independent, full-size recess in selector_key.
    box = (1020, 211, 1090, 287)
    col, orm = [np.array(sheet(a, i).crop(box)) for i in (29, 28)]
    y, x = np.indices(col.shape[:2], dtype=float)
    height = (70-y)/66
    shoulder = smooth((height-.14)/.72)
    tint = 98+9*shoulder-10*bell((np.hypot(x-34.5, y-43.5)-7)/3)
    col[:] = np.rint(tint[..., None]+[0, 3, 7])
    orm[:, :, 1] = np.rint(146-22*shoulder)
    store(sheet(a, 29), box[:2], col)
    store(sheet(a, 28), box[:2], orm)

    # The new cap is affine through the original arrow opening. The
    # round ends have a separate cylindrical projection, with a gate
    # between the end and flat maps. Keep these coatings free of marks.
    y, x = np.mgrid[176:226, 1424:1513]+.5
    u, v = (x-1443)/2.1, (y-201)/2.1
    edge = np.hypot(np.maximum(0, abs(u)-1.91+.046*v), np.maximum(0, abs(v)-5.88))-3.34
    lip = bell((edge-.26)/.48)
    contact = bell((u+.3)/4.2)*bell((v+2.2)/6.4)
    h = (220-y)/37
    end = bell((x-1486)/11)*bell((h-.61)/.41)
    cap = x < 1461
    shade = np.where(cap, 107+11*lip+3*contact, 98+9*smooth(h)+4*end)
    rough = np.where(cap, 126-25*lip-15*contact, 148-20*smooth(h)-19*end)
    finish(a, sheet, (1424, 176), shade[..., None]+[0, 3, 7], rough, 18)


def bar_normals(v, n, t, f):
    # Keep the two screw flats and the milled face flat. At each
    # rounded end recover a single normal around every split corner.
    # Roll the final 0.64 mm into the arrow plane, preserving the line
    # where the flat cheek meets the cylindrical end.
    w = np.deg2rad(20)
    x, y, z = (v @ [[np.cos(w), 0, np.sin(w)], [0, 1, 0],
                    [np.sin(w), 0, -np.cos(w)]]).T
    mould = (t[:, 0] > 1400)[f].all(1)
    top = mould & (y[f].min(1) > 18)
    end = mould & ~top
    ids = np.unique(f[top])
    side = np.unique(f[end])
    assert top.sum() == 57 and end.sum() == 28 and not np.isin(ids, side).any()
    t[ids] = [1443, 201]+2.1*np.c_[x[ids], z[ids]]
    angle = np.sign(z[side])*np.arctan2(x[side], abs(z[side])-5.9)
    t[side] = np.c_[1486+12*angle, 220-2.25*(y[side]-2.48)]
    rim = np.unique(f[mould])
    for p in np.unique(v[rim], axis=0):
        q = rim[(v[rim] == p).all(1) & (n[rim, 1] < .99)]
        if not len(q):
            continue
        course = unit(n[q].sum(0)*[1, 0, 1])
        if p[1] > 19:
            n[q] = unit(course+[0, 3.8, 0])
        elif p[1] > 18:
            n[q] = unit(course+[0, .27, 0])
        else:
            n[q] = unit(n[q].sum(0))


def skirt(a, sheet, k, index):
    v, n, t, f = a.unpack(k)
    base = np.array([54+105*max(0, index-3), 572])
    radius = np.linalg.norm(t-base, axis=1)
    ids = np.flatnonzero(radius < 38)
    assert len(ids) == (67 if index < 4 else 57)
    assert not np.any(np.isin(f, ids).any(1) ^ np.isin(f, ids).all(1))
    if index < 4:
        bar_normals(v, n, t, f)
    # Match wall and top highlights at the same tangent. Neither the
    # lower seat nor the original central pole takes a new normal.
    rim = ids[(radius[ids] > 29) & (radius[ids] < 33)]
    assert len(rim) == (48 if index < 4 else 40)
    n[rim] = unit(unit(v[rim]*[1, 0, 1])+[0, 1.20, 0])

    # Four APQ dies fit inside the original 92 by 92 tile. Leave the
    # two ALE dies at their native pitch. The axis and pointer do not
    # rotate with the independently finished contact patch.
    center = base.copy()
    size = 46
    if index < 4:
        center += [46*(index % 2)-23, 46*(index//2)-23]
        size = 23
        r = radius[ids]
        scale = np.interp(r, [0, 30, 32.25, 37], [0, 13, 14.5, 18.5])
        t[ids] = center+(t[ids]-base)*(scale/np.maximum(.1, r))[:, None]
    else:
        # Leave four clear texels before the neighbouring ACQ inscription.
        center[1] -= 4
        t[ids, 1] -= 4
    y, x = (np.mgrid[-size:size, -size:size]+.5)*(46/size)
    r = np.hypot(x, y)
    phase = (1.6, -.65, -2.8, .18, -1.1, 2.4)[index]
    sector = np.cos(np.arctan2(y, x)-phase)
    casting = field(x, y, 6.3, 2029+index)
    grain = field(x, y, 2.5, 2083+index)
    foot = smooth((r-31)/6)
    edge = bell((r-29.6)/3.)
    pressure = bell((r-29)/8)*(.5+.5*sector)**2
    contact = pressure*(.91+.11*casting+.08*grain)
    color = (100, 106, 105, 101, 90, 99)[index]
    tone = color+1.9*casting+grain+4*edge+7*contact-29*foot-14*bell(r/18)
    rough = 139+3*casting-10*edge-38*contact+18*foot
    crop = slice(None) if index < 4 else slice(4, -4)
    origin = (int(center[0]-size), int(center[1]-size) if index < 4 else 526)
    finish(a, sheet, origin, tone[crop, :, None]+[0, 3, 7], rough[crop], 14, 255-54*foot[crop])
    sheet(a, 30).paste((128, 128, 255), (*origin, int(center[0]+size), origin[1]+len(tone[crop])))
    check(v, n, t, f)
    write(a, k, v, n, t, f)


def selectors(a, sheet):
    bars(a, sheet)
    names = ('radar_mode_knob', 'radar_range_knob',
             'Rear_radar_mode_knob', 'Rear_radar_range_knob',
             'ale40_chaff_knob', 'ale40_flare_knob')
    for index, name in enumerate(names):
        skirt(a, sheet, (name, F), index)


def paddles(a, sheet):
    # Reclaim the unoccupied paddle band in quadrants.samples, with a
    # separate pressure field at each station. This oblique projection
    # clears even the small gussets at half precision. Apply smooth
    # pigment and polish only, without a directional relief or scratches.
    vacant(a, F, 1028, 1578, 76, 62)
    y, x = np.indices((62, 38), dtype=float)
    for rear, name in enumerate(('flap_lever', 'Rear_flap_lever')):
        k = name, F
        v, n, t, f = a.unpack(k)
        use = (abs(t[:, 0]-328) < 4)[f].all(1)
        assert use.sum() == 80
        ids = np.unique(f[use])
        assert not np.isin(ids, f[~use]).any()
        for point in np.unique(v[ids], axis=0):
            row = ids[(v[ids] == point).all(1)]
            n[row] = unit(n[row].sum(0))
        offset = 38*rear
        proj = [[1.466, -.13149], [.26968, -.9301], [.57088, 3.2102]]
        t[ids] = (v[ids]-[0, 3, 34.7])@proj+[1047.5614+offset, 1608.1567]
        check(v, n, t, f[use])
        write(a, k, v, n, t, f)
        polish = bell((x-17-5*rear)/10)*bell((y-16-5*rear)/15)
        tip = bell((y-53)/5)*bell((x-24+7*rear)/12)
        grain = field(x, y, 4., 2072+rear)
        tone = 143+6*rear+12*polish+7*tip+2*grain
        rough = 143-44*polish-25*tip+3*grain
        finish(a, sheet, (1028+offset, 1578), tone[..., None]+[0, 4, 6], rough, 18)


def bands(a, sheet, rear, v, n, t, f):
    # The original GAGE and three left wall plates share one return.
    # Keep each formed band on its own course in the original chart.
    # Allocate more of its circumference to the two long edges.
    band = ((t >= [1036, 1426]) & (t <= [1092, 1458])).all(1)
    assert np.array_equal(band[f].all(1), band[f].any(1))
    for j, (origin, angle, width, length) in enumerate(boxes(rear)):
        local = (v-origin)@plate_frame(angle)
        use = band & (abs(local) <= [width/2+.01, length/2+.01, 7.11]).all(1)
        mask = use[f].all(1)
        assert 38 <= mask.sum() <= 48
        index = j+3*rear
        y0 = 1418+11*index
        u, w = t[use].T
        edges = [0, 2, 11, 13, 32, 34, 43, 45, 64]
        if index:
            edges = [0, 2, 8, 10, 32, 34, 40, 42, 64]
        t[use] = np.c_[1034+np.interp(u, np.arange(9)*7+1036, edges),
                       y0+np.interp(w, [1426, 1438, 1448, 1458], [2, 4, 7, 9])]
        check(v, n, t, f[mask])
        band[use] = False
        y, x = np.indices((11, 76), dtype=float)
        s = (x-5.5) % 64
        high = bell((y-6)/2.2)
        grain = field(s, y, 2.3, 493+index)
        near = (18, 51, 57, 49)[index]
        rub = bell((s-near)/6)*high
        tone = 44+21*high+21*rub+2.5*grain
        rough = 164-19*high-33*rub+3*grain
        finish(a, sheet, (1028, y0), tone[..., None]+[0, 3, 6], rough, 44+60*rub)
    assert not band.any()


def collars(a, node, rear):
    # Only the exposed threaded sleeves, never the short stock under
    # the guards. Preserve all six flats. Join each pair of split
    # highlights around the 12-sided lip above the wrench seat.
    from land_stock import groups
    k = node, H
    v, n, t, f = a.unpack(k)
    labels = groups(v, f)
    unique, counts = np.unique(labels, return_counts=True)
    done = 0
    for group in unique[counts == 50]:
        take = labels == group
        ids = np.unique(f[take])
        x, y, z = v[ids].mean(0)
        if y > -400 or z > -100:
            continue
        assert (abs(t[ids, 0]-1547.5) < 166).all()
        rim = ids[abs(t[ids, 1]-t[ids, 1].max()+37.025) < .01]
        assert len(rim) == 26
        for point in np.unique(v[rim], axis=0):
            row = rim[(v[rim] == point).all(1)]
            n[row] = unit(n[row].sum(0))
        check(v, n, t, f[take])
        done += 1
    assert done == (3 if rear else 29)
    a.put(k, v, n, t, f)


def pedestal(a, node, rear, sheet):
    k = node, F
    v, n, t, f = a.unpack(k)
    bands(a, sheet, rear, v, n, t, f)
    # Satin finish on the retainers around TONE and TACAN TEST.
    # Reuse the parked steel swatch. No change to plate ink, the bore
    # or the two moving buttons. The rear panel has a local datum.
    for name in ('uhf_tone_btn', 'tacan_test_btn'):
        source = next(q for q in a.doc['nodes'] if q['name'] == name)
        radius = np.linalg.norm(v-1000*np.array(source['translation']), axis=1)
        use = (radius < 7) & (abs(t[:, 0]-296) < 3)
        mask = use[f].all(1)
        assert 60 <= mask.sum() <= 72
        assert not np.isin(f[mask], f[~mask]).any()
        t[use] += [1642-294, 10-182]
        check(v, n, t, f[mask])
    a.put(k, v, n, t, f)


def apply(a, sheet, repack):
    ivory(a, sheet)
    selectors(a, sheet)
    paddles(a, sheet)
    for rear, node in enumerate(('Pilot_Panels', 'Instructor_Panels')):
        collars(a, node, rear)
        pedestal(a, node, rear, sheet)
