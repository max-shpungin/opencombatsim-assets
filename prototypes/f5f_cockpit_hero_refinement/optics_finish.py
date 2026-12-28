# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""ASG-31 supports, camera barrel and both F-2 indexer mounts, glTF mm.

The two indexers have different installations. Keep the pilot's splay,
unglazed mouth and dividers and the instructor's three exposed cells.
Edge radii, black oxide, service joins and contact polish are estimates.
"""
import numpy as np
from generate import unit
from forwardwork import swatch
from patina import vacant
from tread import bell, field, smooth
from turning import band, circle, insert

F = 'F2_Finishes'
PILOT = ('Pilot_Fittings', F)
REAR = ('Instructor_Fittings', F)
CAST = 'CAST_GRIP_WRINKLE_BLACK'
FLAT = 'FS_37038_INSIGNIA_FLAT_BLACK'
PARK = 'Parkerized steel'


def paint(a, sheet):
    # Four private charts. The collar and slotted head strips use the
    # unused right-hand strip alongside the shade interior.
    def patch(x, y, w, h):
        vacant(a, F, x, y, w, h)
        j, i = np.mgrid[:h, :w] + .5
        return i, j

    def coat(xy, shade, rough, metal, ao, relief):
        swatch(a, sheet, xy, (4*np.rint(shade/4))[:, :, None] + [0, 4, 4],
               np.dstack([ao, rough, metal]), relief, 1.25)

    # Side of the hooked cheek. The left 20 pixels carry the developed
    # edge, including the inside of the hook and the small radius below.
    i, j = patch(216, 200, 108, 136)
    z = (i-63)/1.07-650
    y = (68-j)/1.68-17.5
    grain = field(i, j, 1.6, 162)
    dry = field(i, j, 9, 163)
    bed = bell((y+51)/2)
    for d, h, r in ((70.98, 56.2, 1.72), (52.25, 36.12, 1.64),
                    (50.46, 10.7, 3.01), (77.22, 42.95, 4.49)):
        bed += bell((np.hypot(z+700-d, y+51-h)-r)/.84)
    bed = np.where(i < 20, 0, bed)
    rub = np.where(i < 20, bell((i-10)/6)*bell((j-56)/16),
                   bell((z+614.3)/1.35)*bell((y+19)/13))
    coat((216, 200), 30+2*grain+1.4*dry-10*bed+9*rub,
         158+6*dry-29*rub, 18+26*rub, 255-80*bed, .023*grain-.13*bed)

    # Longitudinal coordinates are physical depth from the camera datum.
    # Use an integral period and matching border texels round the cylinder.
    i, j = patch(548, 60, 188, 96)
    phase = 2*np.pi*(i-10)/168
    depth = j-9+51.32
    grain = field((i-10) % 168, j, 1.8, 115)
    d = np.minimum(abs(depth-64.18), abs(depth-68.57))
    tip = 110.42-1.27*14.38*np.sin(phase)-depth
    grease = bell(d/1.4)
    rub = bell((d-2.2)/.84)+.68*bell(tip/1.18)
    ridge = bell((depth-52.1)/.62)
    sheen = np.sin(2*phase)+.53*np.cos(5*phase)
    coat((548, 60), 34+1.3*grain+sheen+13*rub+20*ridge-8*grease,
         151+5*sheen-34*rub-31*ridge, 31+43*rub+83*ridge,
         255-63*grease, .015*grain+.055*ridge-.09*grease)

    # Two different shell lengths. A narrow return just behind the cover,
    # a darker seating at the base, and a rubbed crest on the folded lip.
    i, j = patch(1024, 576, 88, 276)
    for rear in (True, False):
        if rear:
            u, h = (i[:138]-44)/2.35+15, (69-j[:138])/1.8
            xy = (1024, 576)
            end, joint, height = 30., 27.72, 32.8
        else:
            x, y = patch(1924, 32, 108, 136)
            u, h = (x-8)/1.8, (68-y)/1.84
            xy = (1924, 32)
            end, joint, height = 51.20, 19.32, 27.5
        tooth = field(u, h, .87, 841+rear)
        mist = field(u, h, 5.4, 416+rear)
        joint_d = u-joint
        seam = bell(joint_d/.39)
        lip = bell((joint_d-.66)/.40)
        over = bell((u-end+.5)/.75)
        corner = bell((abs(h)-height+1.2)/1.22)
        bed = bell((h+height)/2.45) * (1 if rear else bell((u-6)/8))
        rub = .68*corner+.94*over+.5*bell((u-.41)/.73)
        wear = rub*smooth(.28+.47*mist+.32*tooth)
        coat(xy, 35+1.7*tooth+1.6*mist+14*lip-16*seam+29*wear-11*bed,
             155+5*mist-25*rub-24*wear, 29+93*wear, 255-72*seam-85*bed,
             .023*tooth-.22*seam+.063*lip-.052*wear)

    i, j = i[138:], j[138:]-138
    grain = field(i, j, 1.7, 501)
    depth = (i-7)/1.92
    edge = bell((depth-26.85)/.72)
    root = bell(depth/5)
    shade = 26+1.5*grain+8*edge-5*root
    rough = 178+4*grain-35*edge
    metal = 10+24*edge
    height = .014*grain
    # A dark foot and a rolled bright rim at each existing screw head.
    # The f-stop wheel has its own short, circumferential turned track.
    for screw in (True, False):
        on = (i > 66) & ((j < 53) == screw)
        s = (j-16)/28 if screw else (i-70)/12
        ridge = bell((s-.63)/.18) if screw else bell((abs(s-.5)-.34)/.095)
        line = 0 if screw else np.cos((j-62)*2*np.pi*18/66)
        shade[on] = (44+37*s+41*ridge)[on] if screw else (57+25*ridge+6*line)[on]
        rough[on] = (124-35*ridge+6*line)[on]
        metal[on] = (157+46*ridge)[on]
        height[on] = (.10*ridge+.023*line)[on]
    coat((1024, 714), shade, rough, metal, 255-55*root, height)


def unwrap(v, f, u0, period):
    # Split the seam without introducing an extra face or changing winding.
    angle = (np.arctan2(v[:, 1], v[:, 0])/(2*np.pi)+1.e-7) % 1
    p = angle[f]
    high = (np.ptp(p, axis=1)[:, None] > .5) & (p < .5)
    ids, faces = np.unique(f+len(v)*high, return_inverse=True)
    return ids % len(v), u0+period*(angle[ids % len(v)]+ids//len(v)), faces.reshape(-1, 3)


def barrel(a):
    v, n, t, f = a.unpack(PILOT)
    x, y, d = (v-[0, -37.55, -700]).T
    r = np.hypot(x, y)
    inner = abs(r-10.83) < .001
    outer = abs(r-14.38) < .001
    ends = []
    edits = []
    for z, sign, material, uv in ((51.32, -1, 'SATIN_BLACK_PHENOLIC', [1070, 10]),
                                  (64.18, 1, PARK, [1642, 10])):
        plane = abs(d-z) < .001
        pick = ((outer | inner) & plane)[f].all(1)
        assert pick.sum() == 40
        hub = np.unique(v[plane & inner], axis=0)
        assert len(hub) == 20
        angle = np.arctan2(hub[:, 1]+37.55, hub[:, 0])
        hub = hub[np.argsort((angle+.001) % (2*np.pi))]
        rim = circle(32)*14.38+[0, -37.55, z-700]
        ends.append(rim)
        # Keep the exact bearing and objective seats. Turn only the outer
        # shoulders. The thirty-six-sided engraved end is unchanged.
        p = np.vstack([hub, rim])
        norm = np.tile([0, 0, sign], (52, 1))
        coords = uv+np.c_[3*(np.arange(52) % 2), np.repeat([0, 9], [20, 32])]
        edits.append((material, pick, (p, norm, coords, band(20, 32)[:, ::-sign])))

    rear = (outer & ((abs(d-51.32) < .001) | (abs(d-64.18) < .001)))[f].all(1)
    nose = (outer & (d > 68.56) & (d < 129))[f].all(1)
    assert rear.sum() == 40 and nose.sum() == 56
    ids, tri = np.unique(f[nose], return_inverse=True)
    p = np.vstack([*ends, v[ids]])
    # A slight break in the highlight at the two turned shoulders.
    norm = np.vstack([unit(circle(32)-[0, 0, .12]), unit(circle(32)+[0, 0, .09]), n[ids]])
    tri = np.vstack([band(32, 32), 64+tri.reshape(-1, 3)])
    keep, u, tri = unwrap(p-[0, -37.55, -700], tri, 558, 168)
    coords = np.c_[u, 69+p[keep, 2]+700-51.32]
    edits.append((CAST, rear | nose, (p[keep], norm[keep], coords, tri)))
    return edits


def collar(a):
    key = 'sight_camera_f_stop', F
    v, n, t, f = a.unpack(key)
    select = (abs(np.linalg.norm(v[:, :2], axis=1)-15) < .001)[f].all(1)
    assert select.sum() == 40
    ids, phase, faces = unwrap(v, f[select], 776, 66)
    tc = np.c_[1100+v[ids, 2]*12/3.6, phase]
    f[select] = len(v)+faces
    # Keep every original triangle on this moving part, including stops,
    # index and bore. Only the cylindrical metal gets a different chart.
    a.put(key, np.vstack([v, v[ids]]), np.vstack([n, n[ids]]), np.vstack([t, tc]), f)


def brackets(v, n, t, f):
    # Rounded nose of the pair of hooked clips. Unfold by distance around
    # the YZ section. Keep the two feet, glass pads and flat screw lands.
    x, y, z = v.T
    stock = (abs(abs(x)-77.93) < 3.48) & (y >= -51.01) & (y < 16.01) & (z < -610) & (z > -690)
    stock &= abs(t[:, 0]-760) < 4
    face = stock[f].all(1) & (np.ptp(x[f], axis=1) < .01)
    ids = np.unique(f[face & (abs(x[f]).mean(1) > 81)])
    assert len(ids) == 44
    t[ids] = np.c_[279+1.07*(z[ids]+650), 268-1.68*(y[ids]+17.5)]
    # Actual returns from the combiner clip profile. Stop at the straight
    # leg rather than carrying the blend down to the machined base.
    profile = np.array([(-1.31, 85.58), (-21.70, 86.76), (-25.79, 86.26),
                        (-28.16, 84.22), (-29.14, 81.69), (-28.88, 79.10),
                        (-27.15, 76.89), (-16.60, 68.70), (-15.24, 66.13),
                        (-15.78, 63.47), (-17.25, 61.52), (-25.09, 55.64)])
    tangent = np.diff(profile, axis=0)
    distance = np.r_[0, np.cumsum(np.linalg.norm(tangent, axis=1))]
    direction = unit(tangent)[:, ::-1]*[1, -1]
    rounded = unit(np.vstack([direction[0], direction])+np.vstack([direction, direction[-1]]))
    wall = stock[f].all(1) & (np.ptp(x[f], axis=1) > 5)
    ids = np.unique(f[wall])
    pos = v[ids, 1:]+[0, 700]
    dist = np.linalg.norm(pos[:, None]-profile, axis=2)
    valid = dist.min(1) < .001
    turn = np.zeros(len(v), bool)
    turn[ids[valid]] = True
    strip = wall & turn[f].all(1)
    q = np.unique(f[strip])
    assert strip.sum() == 44 and not np.isin(q, f[~strip]).any()
    row = dist[np.searchsorted(ids, q)].argmin(1)
    n[q, 1:] = rounded[row]
    t[q] = np.c_[226+1.30*(abs(x[q])-77.93), 217+1.20*distance[row]]
    # Carry the same tangent round the two 0.43 mm edge bevels. Preserve
    # each original normal's tilt across the width of its edge.
    edge = (abs(t[:, 0]-1845) < 106) & (abs(t[:, 1]-543.5) < 11)
    edge &= (abs(abs(x)-77.93) < 3.48) & (y > -31) & (z > -645) & (z < -610)
    q = np.flatnonzero(edge)
    ds = np.linalg.norm((v[q, 1:]+[0, 700])[:, None]-profile, axis=2)
    ok = ds.min(1) < .8
    q = q[ok]
    n[q, 1:] = rounded[ds[ok].argmin(1)]*np.linalg.norm(n[q, 1:], axis=1)[:, None]


def heads(v, n, t, f, rear):
    # Four slotted screws sit 0.06 mm into their real seats. Preserve
    # both rings at each end and every pixel on the separate slot faces.
    x, y, d = (v-([0, -60, -662] if rear else [-102.7, -14.5, -618.84])).T
    h = y-np.sign(y)*(28.62 if rear else 28.84)
    r = np.hypot(x, h)
    select = ((r < (3.67 if rear else 3.15)) & (r > 2.71) & (d > -.07) & (d < 1.16))[f].all(1)
    ids = np.unique(f[select])
    assert select.sum() == 96 and not np.isin(ids, f[~select]).any()
    course = np.where(d[ids] < .1, 0, np.where(d[ids] < .95, 1, 2))
    theta = np.deg2rad(np.take([1., 18., 73.], course))
    n[ids] = np.c_[unit(np.c_[x[ids], h[ids]])*np.cos(theta)[:, None], np.sin(theta)]
    phase = np.rint(np.arctan2(h[ids], x[ids])*6/np.pi).astype(int) % 2
    t[ids] = np.c_[1099+phase*3, np.take([730, 745, 758], course)]


def housings(v, n, t, f, rear):
    x, y, z = (v-([0, -60, -692] if rear else [-102.7, -14.5, -642.48])).T
    depth, width = (29.47, 9.8) if rear else (20.17, 10.4)
    shell = (abs(x) < width+.01) & (abs(y) < 33.01) & (abs(t[:, 0]-2002) < 4)
    shell &= (abs(z) < .001) | (abs(z-depth) < .001)
    long = shell[f].all(1) & (np.ptp(z[f], axis=1) > 19)
    # The shallow diagonal corner conveys the change between flat side
    # and lid. Use tangent normals only on that narrow strip.
    q = np.unique(f[long])
    assert len(q) >= 28 and not np.isin(q, f[~long]).any()
    along = abs(abs(x[q])-width) < .005
    n[q] = unit(np.c_[np.sign(x[q])*np.where(along, 1., .12),
                      np.sign(y[q])*np.where(along, .033, 1.), .026*np.sign(z[q]-1)])
    # Each real plane has a single affine chart, even across its diagonal.
    # The last short return keeps a separate hard split at the mating face.
    up = abs(n[f, 1]).min(1) > .95
    for top in (True, False):
        ids = np.unique(f[long & (up == top)])
        h = x[ids] if top else y[ids]
        if rear:
            t[ids] = np.c_[1068+(z[ids]-15)*2.35, 645-1.8*h]
        else:
            t[ids] = np.c_[1932+1.8*z[ids], 100-1.84*h]


def visor(v, n, t, f):
    # Preserve the whole interior cone and both open mouth perimeters.
    # Add one course to the outside roll, entirely outside that cone.
    x, y, z = (v-[-102.7, -14.5, -642.48]).T
    edge = (abs(z-51.20) < .001) & (abs(x) < 18.1) & (abs(y) < 27.2)
    flat = (abs(t[:, 0]-760) < 4)
    outer = ((edge | (abs(z-24.75) < .001)) & flat)[f].all(1) & (np.ptp(z[f], axis=1) > 26)
    inner = ((edge | (abs(z-24.24) < .001)) & flat)[f].all(1) & (np.ptp(z[f], axis=1) > 26)
    assert outer.sum() == inner.sum() == 16
    for top in (True, False):
        ids = np.unique(f[inner & ((abs(n[f, 1]).mean(1) > .85) == top)])
        h = x[ids] if top else y[ids]
        t[ids] = np.c_[1031+1.92*(z[ids]-24.24), 783-2.05*h]
    # Preserve the blackening in the throat. Let the corner breaks carry
    # the change in tangent between the nearly planar returns.
    ids = np.unique(f[inner])
    wide = abs(y[ids]) < np.where(edge[ids], 25., 23.)
    core = x[ids]-np.where(edge[ids], 4.37, 0)
    n[ids] = unit(np.c_[-np.sign(core)*np.where(wide, 1., .12),
                         -np.sign(y[ids])*np.where(wide, .07, 1.),
                         np.where(wide & (core > 0), .32, .06)])
    pieces = []
    for left, right in f[outer].reshape(-1, 2, 3):
        a, b, c = left
        assert right[0] == a and right[1] == c
        d = right[2]
        p = v[[a, b, d, c]].copy()
        back, front = p[:2], p[2:]
        u = front[:, 0]+98.33
        h = front[:, 1]+14.5
        wide = abs(h) < 26
        radial = np.c_[np.sign(u)*np.where(wide, 1., .08),
                       np.sign(h)*np.where(wide, .045, 1.), np.zeros(2)]
        normal = radial.copy()
        normal[:, 2] = -np.sum(radial*(front-back), axis=1)/26.45
        # Centre the return just behind the unchanged mouth. Split at the
        # strip boundaries so the chamfer retains its true tangent plane.
        mid = front+(back-front)*(.53/26.45)+.23*radial
        points = np.vstack([back, mid, front])
        norms = np.vstack([unit(normal), unit(normal+[0, 0, .09]), unit(radial+[0, 0, 2.8])])
        up = abs(n[a, 1]) > .85
        h = points[:, 0]+102.7 if up else points[:, 1]+14.5
        uv = np.c_[1932+(points[:, 2]+642.48)*1.8, 100-1.84*h]
        tri = np.array([[0, 1, 3], [0, 3, 2], [2, 3, 5], [2, 5, 4]])
        pieces.append((points, norms, uv, tri))
    part = tuple(np.vstack([piece[i] if i < 3 else piece[i]+j*6
                            for j, piece in enumerate(pieces)]) for i in range(4))
    return FLAT, outer, part


def rear_land(a):
    # The original reduced cap skipped alternate corners of the return.
    # Its sloping triangles fell behind the ends of the two screw rims.
    # Restore the full planar land from the two measured cross sections.
    v, n, t, f = a.unpack(REAR)
    x, y, z = v.T
    case = (abs(x) < 9.81) & (abs(y+60) < 33.01) & (abs(t[:, 0]-2002) < 4)
    wall = case & (abs(z+662.53) < .001)
    face = case & (abs(z+662.) < .001)
    select = (wall | face)[f].all(1)
    outer = np.unique(v[wall], axis=0)
    assert len(outer) == 8 and select.sum() == 14
    outer = outer[np.argsort(np.arctan2(outer[:, 1]+60, outer[:, 0]))]
    wide = abs(outer[:, 0]) > 9.
    inner = np.c_[np.sign(outer[:, 0])*np.where(wide, 9.27, 8.038),
                  np.sign(outer[:, 1]+60)*np.where(wide, 31.238, 32.47)-60,
                  np.full(8, -662.)]
    assert np.linalg.norm(v[face, None]-inner, axis=2).min(1).max() < .001
    axis = np.c_[np.sign(outer[:, 0])*np.where(wide, 1., .12),
                 np.sign(outer[:, 1]+60)*np.where(wide, .033, 1.), np.zeros(8)]
    p = np.vstack([outer, inner, inner])
    normal = np.vstack([unit(axis+[0, 0, .22]), unit(.22*axis+[0, 0, 1]), np.tile([0, 0, 1], (8, 1))])
    # The original solid black swatch. A planar chart over the complete
    # cap preserves each of the two slotted screw seats at half precision.
    uv = np.vstack([np.c_[2003+9*(np.arange(16) % 2), np.repeat([10, 19], 8)],
                    [2008, 16]+(inner[:, :2]+[0, 60])*[.91, -.31]])
    fan = np.array([[0, j, j+1] for j in range(1, 7)])
    insert(a, REAR, [(CAST, select, (p, normal, uv, np.vstack([band(8, 8), 16+fan])))])


def shoe(a, repack):
    # The raised channel seats the rear indicator between z=-692 and
    # z=-662. Roll the exposed ends only. Keep the complete footprint of
    # the shoe and the centre land under the housing at their datums.
    key = 'Instructor_Panels', 'E3_shell_Paint_PBR'
    v, n, t, f = a.unpack(key)
    x, y, z = v.T
    row = (abs(x) < 21.01) & (y > -99.51) & (y < -92.99)
    row &= (abs(z+694.4) < .001) | (abs(z+659) < .001)
    side = row[f].all(1) & (np.ptp(z[f], axis=1) > 35)
    crown = side & (y[f].min(1) > -97.01)
    q = np.unique(f[crown])
    assert crown.sum() == 10 and not np.isin(q, f[~side]).any()
    angle = np.deg2rad(np.interp(abs(x[q]), [15, 19, 21], [0., 24., 78.]))
    n[q] = np.c_[np.sign(x[q])*np.sin(angle), np.cos(angle), angle*0]
    ends = []
    for sign, end in ((-1, -694.4), (1, -659)):
        on = abs(z-end) < .001
        plane = (on & row)[f].all(1)
        cap = np.unique(f[plane])
        assert plane.sum() == 6 and not np.isin(cap, f[~plane]).any()
        cap = cap[y[cap] > -97.01]
        cap = cap[np.argsort(x[cap])]
        assert len(cap) == 6
        top = q[on[q]]
        match = np.linalg.norm(v[cap, None]-v[top], axis=2)
        assert match.min(1).max() < .001
        # Chart seams introduce coincident points on both shoulders.
        z[top[abs(x[top]) < 20]] -= sign*.55
        y[cap[1:-1]] -= .55
        t[cap[1:-1], 1] += 2.479*.55
        top = top[match.argmin(1)]
        ids = np.r_[top, cap[1:-1]]
        p = v[ids]
        rim = n[top]+[0, 0, sign*.18]
        normal = unit(np.vstack([rim, .18*n[top[1:-1]]+[0, 0, sign]]))
        uv = np.c_[1664+2.479*p[:, 0], [129, 127, 127, 127, 127, 129, 131, 131, 131, 131]]
        faces = np.array([[0, 1, 6], [1, 2, 7], [1, 7, 6], [2, 3, 8],
                          [2, 8, 7], [3, 4, 9], [3, 9, 8], [4, 5, 9]])[:, ::-sign]
        ends.append((p, normal, uv, faces))
    extra = (a.parts[key]['extras']['source_runs'][0][0],
             len(v)+np.vstack([ends[0][3], 10+ends[1][3]]))
    p, normal, uv = (np.vstack([data, ends[0][i], ends[1][i]]) for i, data in enumerate((v, n, t)))
    repack(a, key, p, normal, uv, f, np.ones(len(f), bool), extra)


def apply(a, sheet, repack):
    from finish import refresh
    paint(a, sheet)
    shoe(a, repack)
    collar(a)
    for key in (REAR, PILOT):
        v, n, t, f = a.unpack(key)
        heads(v, n, t, f, key == REAR)
        housings(v, n, t, f, key == REAR)
        if key == PILOT:
            brackets(v, n, t, f)
            lip = visor(v, n, t, f)
        a.put(key, v, n, t, f)
    refresh(a)
    rear_land(a)
    insert(a, PILOT, [*barrel(a), lip])
