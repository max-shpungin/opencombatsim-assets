# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Improved seat, empty and latched. Work in eye-relative mm.

Manual 1-70 distinguishes the pilot's gas block. Study 32/35 shows the
webbing resting on the roll and 33 the exposed service loop. Slack, crease
locations, radii and obscured rear routing are fits to the installed ends.
"""
import numpy as np

from generate import unit
from seatwork import finish, neutral, X, Y, Z, FWD
from tread import bell, field, smooth


def islands(p, f):
    # Match the original pieces through split UVs and rolled edges. The
    # compactor orders vertices differently on the two seats.
    _, idx = np.unique(p, axis=0, return_inverse=True)
    root = list(range(idx.max()+1))

    def parent(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i

    for i, j, k in idx.ravel()[f]:
        root[parent(i)] = root[parent(j)] = parent(k)
    groups = {}
    for i, h in enumerate(idx.ravel()[f[:, 0]]):
        groups.setdefault(parent(h), []).append(i)
    boxes = [(g, p[f[g]].min((0, 1))) for g in groups.values()]

    def part(lo):
        group, = [g for g, box in boxes if np.max(abs(box-lo)) < .8]
        return np.array(group)

    return part


def hide(a, sheet, p, t, f, faces, k):
    # Four free rectangles flanking the lumbar and turned metal tiles.
    # Retain the unwrap of the long sides, with a separate patch for
    # each planar end tucked below the far side of the roll.
    left = (0, 180, 664, 844)[k]
    q = p[f[faces], 1]
    ends = np.ptp(q, axis=1) < .01
    skin = np.unique(f[faces[~ends]])
    assert t[skin, 0].max() < 217 and t[skin, 1].min() >= 1040
    t[skin] = [left+9, 9]+(t[skin]-[16.5, 1040.5])*[.79, 250/479]
    for j, sign in enumerate((-1, 1)):
        ids = np.unique(f[faces[ends & (q[:, 0]*sign > 90)]])
        assert len(ids) and not np.intersect1d(ids, skin).size
        x, _, z = p[ids].T
        t[ids] = np.c_[left+139+(x-x.mean()), 52+145*j+z.mean()-z]

    row, col = np.indices((268, 176))
    # u runs around the roll, v along the inclined shield, in mm.
    u = (col-47)/1.20
    v = (row-9)*1.055
    centre = (-5, 7, 2, -8)[k]
    peak = (162, 114, 132, 180)[k]
    press = bell((u-centre)/18)*bell((v-peak)/(48+6*k))
    # Short local pulls from the binding, never the headrest's creases.
    patterns = (
        [(-1, 22, .91, 14), (-1, 33, .57, 16), (1, 202, -.3, 22)],
        [(1, 41, -.4, 10), (-1, 178, .24, 25), (-1, 244, -.5, 12)],
        [(-1, 86, .18, 13), (1, 213, .43, 19), (1, 227, .81, 16)],
        [(1, 29, .48, 20), (-1, 54, -.6, 12), (1, 119, -.54, 14),
         (-1, 232, .34, 19)],
    )
    pull = 0.
    for side, level, slope, length in patterns[k]:
        d = 24-side*u
        w = v-level-d*slope+.009*d*d
        pull += bell((d-6)/length)*(.66*bell((w+3.2)/3.2)-bell(w/1.8))
    crown = smooth((29-abs(u))/9)
    roll = bell((abs(u)-24)/1.6)
    grain = field(u, v, 7, 720+k)
    tone = 35+.43*grain+3.2*press+6.3*pull*crown-3.2*roll
    finish(a, sheet, left, 0, tone[:, :, None]+[0, 3, 6],
           153+2*grain-37*press-12*roll, 4,
           .58*pull*crown-.22*roll+.037*grain-.55*press)
    neutral(a, sheet, left, 0, tone, range(30, 42), [0, 3, 6])


def drape(p, n, t, f, part, rear):
    """Shape the free tape between fixed bars and folded returns."""
    x, y, z = p.T
    before = p.copy()
    bias = 2*rear-1
    web = (t[:, 0] > 640) & (t[:, 0] < 1024) & (t[:, 1] > 1024)
    for side in (-1, 1):
        sel = web & (x*side > 0) & (x*side < 141) & (y < 30)
        for lower, (lo, hi) in enumerate(((190, 395 if side < 0 else 368),
                                         (539 if side < 0 else 512, 732))):
            use = sel & (-z > lo) & (-z < hi)
            r, inv = np.unique(p[use], axis=0, return_inverse=True)
            rows = np.argsort(-r[:, 2]).reshape(-1, 4)
            for ids in rows:
                cx, cy, cz = r[ids].mean(0)
                d = -cz
                s = (d-lo)/(hi-lo)
                wave = np.sin(np.pi*s)
                if not lower:
                    # Small differences of slack and edge loading feed
                    # into the same two unaltered cast adjusters.
                    tilt = wave*(.11*bias-.085*side)*np.sin(4*s+.5)
                    r[ids, 1] += (r[ids, 0]-cx)*tilt + wave*(3.4+1.5*bias)
                    r[ids, 0] += (4.2*bias-3.7*side)*wave**2
                    continue

                # The loose length sweeps inwards over the roll. Ease the
                # opening twist into a cross slope along its raised cheek.
                cx += (4*bias-8*side)*wave**2
                wrap = smooth((d-568)/59)*smooth((721-d)/54)
                slope = side*(.115 if side < 0 else .14)
                tilt = wrap*slope + wave*(1-wrap)*(.22*bias-.125*side)
                rise = (.29*rear + (.104 if side < 0 else .122)*(abs(cx)-74))
                depths = [lo-7, 569, 594, 607, 620, 635, 656, 672, 692, 713, 739]
                levels = [-115 if side < 0 else -106, -86 if side < 0 else -81,
                          -64, -53, -44.4, -39.1, -36, -33.5, -27.6, -15, .35 if side < 0 else 2.95]
                j = np.clip(np.searchsorted(depths, d)-1, 0, len(depths)-2)
                length = depths[j+1]-depths[j]
                h = (d-depths[j])/length
                m = np.gradient(levels, depths)
                cy = levels[j]+(levels[j+1]-levels[j])*smooth(h)
                cy += length*h*(1-h)*((1-h)*m[j]-h*m[j+1])
                # Ease the inner selvedge over the fuller part of each
                # cheek. The two longest diagonals need extra allowance.
                fit = ((.22, 1.54), (1.16, .35))[rear][int(side > 0)]
                cy += wrap*(rise+fit)
                across = unit(np.array([1., tilt, 0.]))*17
                thick = unit(np.array([-tilt, 1., m[j]]))*1.2
                for k, pair in enumerate(ids[r[ids, 0].argsort()].reshape(2, 2)):
                    order = pair[r[pair, 1].argsort()]
                    r[order] = [cx, cy, cz]+(2*k-1)*across+np.array([-thick, thick])
            p[use] = r[inv.ravel()]

        # The lap tapes dip onto the forward edge of the seat pan.
        lap = web & (x*side > 69) & (x*side < 157) & (y > 74) & (z < -710)
        sag = smooth((abs(x[lap])-69)/23)*smooth((157-abs(x[lap]))/37)
        z[lap] -= sag*((.19, .76), (.52, .23))[rear][int(side > 0)]
        z[lap] -= sag*smooth((123-y[lap])/34)*(2.8+.48*side*bias)

    moved = np.any(p != before, axis=1)
    q = p[f]
    normals = unit(np.cross(q[:, 1]-q[:, 0], q[:, 2]-q[:, 0]))
    sums = np.zeros_like(n)
    for j in range(3):
        np.add.at(sums, f[:, j], normals)
    n[moved] = unit(sums[moved])


def sweep(job, start, spans, radius, sides, coat, pitch=None):
    """Transport each hoop without twisting it through a bend.

    Each tuple holds the two control points, end and number of intervals.
    Ends and both terminal tangents are explicit, including short swages.
    """
    centre = [np.array(start, float)]
    tangent = [unit(np.array(spans[0][0])-centre[0])]
    for left, right, end, count in spans:
        p = centre[-1]
        q, r, s = map(np.array, (left, right, end))
        assert unit(q-p)@tangent[-1] > .998
        for t in np.arange(1, count+1)/count:
            u = 1-t
            centre.append(u**3*p+3*u*t*(u*q+t*r)+t**3*s)
            tangent.append(unit(u*u*(q-p)+2*u*t*(r-q)+t*t*(s-r)))
    rings = []
    h = tangent[0]
    a = unit(np.cross(h, X if abs(h[0]) < .9 else Y))
    theta = np.linspace(0, 2*np.pi, sides+1)
    for c, axis in zip(centre, tangent):
        a = a-(axis+h)*(axis@a)/(1+axis@h)
        h = axis
        normal = np.outer(np.cos(theta), a)+np.outer(np.sin(theta), np.cross(h, a))
        normal[-1] = normal[0]
        rings.append(np.c_[c+radius*normal, normal])
    # Tube ends are captive inside the existing nuts. Each corrugation
    # spans one full hoop. Keep chart pitch proportional to arc length.
    arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(centre, axis=0), axis=1))]
    # Each crest in the corrugated tile repeats after exactly 30 rows.
    # Unwrap at a fixed number of mm per crest along the tube. Cut at
    # existing hoops, subtracting only WHOLE periods at each new chart.
    # Keep a full period in reserve at each end to protect filtered mips.
    rows = [0]
    if coat == 'hose':
        periods = arc/pitch
        for i in range(1, len(rings)):
            if periods[i]-np.floor(periods[rows[-1]]) > 14:
                assert i-1 > rows[-1]
                rows.append(i-1)
    rows.append(len(rings)-1)
    for start, end in zip(rows, rows[1:]):
        block = np.vstack(rings[start:end+1])
        u = np.tile(np.linspace(0, 1, sides+1), end-start+1)
        v = np.repeat((arc[start:end+1]-arc[start])/(arc[end]-arc[start]), sides+1)
        if coat == 'spring':
            uv = [1040.5, 1508.94]+[479, -84.44]*np.c_[u, v]
        elif coat == 'hose':
            along = periods[start:end+1]-np.floor(periods[start])
            rows_v = 1070.+30.*np.repeat(along, sides+1)
            assert rows_v.min() >= 1070. and rows_v.max() <= 1490.
            uv = np.c_[1552.5+479*u, rows_v]
        else:
            uv = [410, 14+20*coat]+[200, 12]*np.c_[u, v]
        j = np.arange((end-start)*(sides+1)).reshape(-1, sides+1)[:, :-1].ravel()
        m = j+sides+1
        job.patch(block[:, :3], block[:, 3:], uv,
                  np.vstack([np.c_[j, j+1, m+1], np.c_[j, m+1, m]]))


def rear_ports(job, cut):
    # Open the stand-off behind the service plate to carry each return
    # around a radius larger than its own section. The short silver nut
    # travels with the reform, its axis still on the joined vertical leg.
    cut([18, -279, -141], 184)
    sweep(job, [50, -270, -42], [
        ([50, -279, -42], [50, -284, -46], [48, -284, -54], 5),
        ([43, -284, -74], [22, -284, -104], [22, -284, -125], 5),
        ([22, -284, -132], [22, -280, -137], [22, -270, -137], 5)],
        4.2, 9, 4)
    cut([22, -280, -67], 62)
    sweep(job, [27, -273, -53], [
        ([27, -280, -53], [24, -284, -57], [24, -284, -63], 6),
        ([24, -284, -64], [24, -284, -66], [24, -284, -67], 1)],
        3.35, 8, 4)
    cut([-24, -278, -139], 137)
    sweep(job, [24, -284, -69], [
        ([24, -284, -91], [-20, -284, -104], [-20, -284, -127], 7),
        ([-20, -284, -133], [-20, -280, -137], [-20, -270, -137], 5)],
        2.48, 7, 1)


def shoulder(job, cut, rear, shoulder_z):
    # The pilot has the sequenced gas block and three connections. The
    # instructor has no corresponding block or exposed elbow in 1-70.
    if not rear:
        cut([-206, -224, -192], 126)
        sweep(job, [-203, -201, -192], [
            ([-203, -201, -174], [-203, -212, -150], [-199, -216, -142], 6),
            ([-195, -220, -134], [-191, -220, -132], [-178, -220, -132], 6),
            ([-173, -220, -132], [-167, -220, -132], [-164, -220, -132], 1)],
            3.51, 8, 5)
        cut([-208, -227, -282], 84)
        sweep(job, [-203, -221, -250], [
            ([-203, -221, -272], [-201, -223, -277], [-185, -223, -277], 6),
            ([-173, -223, -277], [-167, -219, -279], [-164, -219, -279], 2)],
            4.21, 7, 5)

    # Fig. 1-70 and f2_services.suit. The slender wound return pulls
    # on the dust-cap barrel. Seat it squarely in a crimp, then take
    # the curve between two straight lands. The crimp detail is inferred.
    base = np.array([-195.7, -153.5, -240.4])
    job.turn(base, Y, [(-.6, 5.88), (1.5, 5.88), (2.85, 4.4), (6.2, 4.4),
                        (6.75, 2.68)], [2, 1, 7, 1], 9, roll=(2, 3))
    cut([-196.45, -157.80, -307.03], 112)
    post = np.array([-181., -73., -304.])
    sweep(job, base-1.5*Y, [
        (base+2*Y, base+5*Y, base+8*Y, 1),
        (base+38*Y, post-24*Y, post-2*Y, 7),
        (post-Y, post, post+1.5*Y, 1)],
        3.13, 7, 'spring')

    # Turn down the tops of all six flats to fit the decagonal
    # knurled ring. End at its lower face with no shared cap.
    cut([-218.3, -179.52, -219.], 16)
    job.turn(np.array([-205., -168., -218.]), Z,
             [(-1, 12.94), (3.25, 12.94), (shoulder_z+218, 11.19)],
             [1, 6], 6, flat=True, clock=np.pi/2)

    # Broad suit loop, from the shoulder clamp to the dust cap ferrule.
    cut([-216, -179, -294], 396)
    sweep(job, [-205, -168, -207], [
        ([-205, -168, -168], [-205, -157, -151], [-202, -133, -151], 8),
        ([-196, -85, -151], [-181, -56, -193], [-181, -56, -242], 10),
        ([-181, -56, -257], [-181, -56, -279], [-181, -56, -294.3], 2)],
        10.7, 11, 'hose', pitch=5.5)

    # Oxygen hose. Reuse the exact socket, two Adel clip centres, the
    # transverse retention strap, plug and headset jack from f2_services.
    root = np.array([173., -126.60, -245.60])
    clamp = np.array([173., -104.38, -347.7])
    upper = unit(np.array([0., -.173, -.985]))
    clip = np.array([172.97, -102.32, -446.12])
    lower = unit(np.array([-.005, .172, -.985]))
    tip = np.array([136., 151., -634.])
    axis = unit(-X+.54*Y-.3*Z)
    cut([129, -128, -646], 600)
    sweep(job, root, [
        (root+25*FWD, [173, -85, -255], [173, -85, -282], 9),
        ([173, -85, -305], clamp-21*upper, clamp, 3),
        (clamp+32*upper, clip-32*lower, clip, 3),
        (clip+73*lower, [167, -72, -525], [167, -18, -573], 3),
        ([167, 9, -597], [167, 26, -611], [167, 48, -611], 4),
        ([167, 54, -611], [167, 62, -611], [167, 68, -611], 1),
        ([167, 114, -611], tip-34*axis, tip, 6)],
        13., 12, 'hose', pitch=6.1)
    cut([134, -158, -657], 294)
    jack = tip-20*Z
    root = np.array([148., -157.68, -294.97])
    sweep(job, root, [
        (root+37*FWD, [152, -103, -305], [152, -103, -343], 6),
        ([152, -103, -381], [152, -113, -449], [152, -78, -505], 4),
        ([152, -43, -561], [142, 23, -628], [142, 80, -636], 5),
        ([142, 137, -644], jack-17*axis, jack, 7)],
        3.13, 7, 5)


def feed(job, cut, rear):
    # Console-side hose under ANTI-G TEST. The two valve positions are
    # distinct, the seat-side plug is common.
    y = -16.57 if rear else -83.25
    cut([-277, -179, -510], 320)
    mid = np.array([-250, -105, -402] if rear else [-249, -121, -429])
    direction = np.array([12, -42, 35] if rear else [11, -29, 37])
    sweep(job, [-268, y, -509.78], [
        ([-268, y, -467], mid-direction, mid, 7),
        (mid+direction, [-205, -168, -339], [-205, -168, -268], 9)],
        8.8, 10, 'hose', pitch=4.5)


def apply(a, sheet, repack):
    from seatwork import Tools
    for rear, (station, console) in enumerate((('Front', 'Pilot'), ('Rear', 'Instructor'))):
        for seat, name in ((True, 'EjectionSeat_'+station), (False, console+'_Panels')):
            key = name, 'Northrop_Albedo_PBR'
            v, n, t, f = a.unpack(key)
            offset = np.array([0, -40, -760]) if seat else np.zeros(3)
            p = v[:, [0, 2, 1]]*[1, -1, 1]+offset
            axes = n[:, [0, 2, 1]]*[1, -1, 1]
            part = islands(p, f)
            keep = np.ones(len(f), bool)
            job = Tools()

            def cut(lo, count):
                rows = part(lo)
                assert len(rows) == count and keep[rows].all()
                keep[rows] = False

            if seat:
                for k, left in enumerate((-247, 193)):
                    hide(a, sheet, p, t, f, part([left, -117, -647]), k+2*rear)
                drape(p, axes, t, f, part, rear)
                import seat_relief
                seat_relief.apply(a, sheet, job, p, axes, t, f, keep, part, rear)
                nut = np.unique(f[part([20, -281, -74])])
                p[nut, 1] -= 8
                # Keep the original stepped section. Match density across
                # nearby rolled shoulders, use fewer sectors on the small
                # recessed leads and inside of the knurled plug. No axial
                # dimension, trunnion position or wrench flat moves.
                cut([157.05,-261.66,-114.22],1284)
                from seatwork import barrel
                barrel(job,[12,14,14,14]+[14,16,18,18,16,14]+[14,16]+
                       [16,18,20,20,18,16]+[16,16,14,14]+[12,12,10,8,8,8])
                rear_ports(job, cut)
                # Use the actual local plane after float32 packing.
                collar = part([-217.3, -179.7, -213.6])
                shoulder(job, cut, rear, p[f[collar], 2].min())
            else:
                feed(job, cut, rear)
            block = np.vstack(job.blocks)
            q = np.vstack([p, block[:, :3]])-offset
            h = np.vstack([axes, block[:, 3:6]])
            run, = a.parts[key]['extras']['source_runs']
            repack(a, key, q[:, [0, 2, 1]]*[1, 1, -1], h[:, [0, 2, 1]]*[1, 1, -1],
                   np.vstack([t, block[:, 6:]]), f, keep, (run[0], len(v)+np.array(job.faces)))
