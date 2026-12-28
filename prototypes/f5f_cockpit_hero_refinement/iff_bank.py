# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pilot APX panel, T.O. 1F-5E-1 Figs 1-25, 1-63 and owner study 22.

The five black fittings have no numbered control callouts. Their taper,
surface, clocking and size are estimates. Keep the eight toggle apertures,
both lamp seats, six digit charts, shafts and calibrated motion. Local
millimetres are right, forward and out of the MS25212 face respectively.
"""
import numpy as np
from catchwork import BASIS, ORIGIN
from forwardwork import swatch
from generate import unit, BLACK, WHITE, WELL
from optics_finish import unwrap
from patina import vacant
from quadrants import Batch, F, H, OXIDE, PILOT, join, place
from tread import bell, smooth
from turning import band, circle


CENTER = ORIGIN + np.array([0., 456.675, 4.6]) @ BASIS
TILE = np.array([1664, 336])


def paint(a, sheet):
    vacant(a, F, *TILE, 152, 104)

    def write(offset, shade, rough, metal, ao, relief):
        swatch(a, sheet, tuple(map(int, TILE+offset)), shade[:, :, None]+[0, 2, 4],
               np.dstack(np.broadcast_arrays(ao, rough, metal)), relief, 1.0)

    # Five similarly made caps. Four small raised grips interrupt the
    # slope, outside the round flat. Use a planar projection for the die.
    j, i = np.indices((64, 64)) + .5
    x, y = i-32, j-32
    r = np.hypot(x, y)
    lug = bell((np.maximum(abs(x), abs(y))-16.6)/3.8)*bell(np.minimum(abs(x), abs(y))/2.0)
    foot = bell((r-21.4)/1.02)
    inner = bell((r-11.2)/1.06)
    lip = bell((r-24.1)/1.27)
    seat = smooth((r-23)/4)
    write((0, 0), 22+6*lip+5*inner+5*lug-9*foot-6*seat,
          102-19*lug-14*inner+49*seat, 22+14*lip, 255-80*foot-52*seat,
          1.03*lug+.22*inner+.24*lip-.59*foot)

    # Axial ends of each wheel. Dark molded hub and a small rolled rim.
    j, i = np.indices((64, 56)) + .5
    r = np.hypot(i-28, j-32)
    edge = bell((r-19.5)/1.4)
    hub = bell((r-6.5)/1.25)
    root = smooth((9-r)/4)
    write((64, 0), 22+8*edge+4*hub-6*root, 121-23*edge-9*hub,
          12, 255-91*root, .22*edge+.27*hub-.21*root)

    # Two equal half-turns. A pressed transverse rib at each crest with
    # a finer pair on either side. No printed numbers on the finger wheel.
    j, i = np.indices((40, 120)) + .5
    angle = (i-12)*2*np.pi/24
    rib = np.cos(3*angle)
    crown = np.cos(angle)
    end = bell((abs(j-20)-11.3)/1.32)
    polish = .5+.5*crown
    write((0, 64), 24+4*crown+3*rib+8*end, 132-26*polish-11*rib-12*end,
          15, 243+12*crown, .39*rib+.15*end)

    # The four smaller slotted screws sit inside the rail fasteners.
    j, i = np.indices((32, 32)) + .5
    r = np.hypot(i-16, j-16)
    turn = bell((r-9.5)/.94)
    seat = smooth((r-10)/1.6)
    cut = smooth((1.62-abs(j-16))/.97)*smooth((10-r)/1.55)
    write((120, 0), 54+34*turn-27*seat-41*cut, 110-18*turn+52*cut,
          156+39*turn-79*cut, 255-100*cut-63*seat, .27*turn-1.23*cut-.21*seat)

    # Cylindrical lamp skirt, satin rim, then a dark return into the glass.
    j, i = np.indices((72, 32)) + .5
    row = [8, 13, 27, 32, 36, 40, 44, 49, 64]

    def across(values):
        return np.interp(j, row, values)

    write((120, 32), across([15, 24, 31, 68, 129, 97, 125, 27, 18]),
          across([170, 137, 121, 110, 89, 102, 87, 145, 166]),
          across([37, 48, 71, 150, 210, 179, 201, 96, 54]),
          across([148, 221, 255, 255, 255, 223, 252, 181, 147]),
          .38*bell((j-43)/1.2)-.29*bell((j-39)/1.1))


def panel(mesh, x=0, y=0):
    return place(mesh, BASIS.T, CENTER+np.array([x, y, 0]) @ BASIS)


def fan(ring, height, radial, center, density):
    # Shallow crowned disc. Split the turned shoulder from the die face.
    count = len(ring)
    v = np.vstack([ring, [0., 0., height]])
    d = unit(v*[radial, radial, 0]+[0, 0, 1])
    t = TILE+center+v[:, :2]*[density, -density]
    i = np.arange(count)
    return v, d, t, np.c_[i, (i+1) % count, i*0+count]


def cap(x, y, r, height, clock):
    lower = circle(16)
    waist = circle(12)
    upper = circle(8)
    v = np.vstack((r*lower-[0, 0, .026], .802*r*waist+[0, 0, .60],
                   .43*r*upper+[0, 0, height-.08]))
    n = unit(np.vstack([lower+[0, 0, .67], waist+[0, 0, 1.24], upper+[0, 0, .87]]))
    t = TILE+[32, 32]+v[:, :2]*[26/r, -26/r]
    wall = (v, n, t, np.vstack([band(16, 12), 16+band(12, 8)]))
    disk = fan(v[-8:], height, .13, [32, 32], 26/r)
    cs, sn = np.cos(clock), np.sin(clock)
    rotation = np.array([[cs, -sn, 0], [sn, cs, 0], [0, 0, 1.]])
    return panel(place(join(wall, disk), rotation, np.zeros(3)), x, y)


def screw(x, y, angle):
    disk = fan(circle(10)*3.21-[0, 0, .034], .71, .21, [136, 16], 11.75/3.21)
    cs, sn = np.cos(angle), np.sin(angle)
    rotation = np.array([[cs, -sn, 0], [sn, cs, 0], [0, 0, 1.]])
    return panel(place(disk, rotation, np.zeros(3)), x, y)


def strip(rings, normals, rows, start, width):
    v = np.vstack(rings)
    n = np.vstack(normals)
    level = np.repeat(rows, list(map(len, rings)))
    f = np.vstack([band(len(p), len(q))+sum(map(len, rings[:i]))
                   for i, (p, q) in enumerate(zip(rings, rings[1:]))])
    ids, u, f = unwrap(v, f, start, width)
    return v[ids], n[ids], np.c_[u, level[ids]], f


def lamp(x):
    # Turn the socket and lens together. Preserve the original twelve
    # radial points, panel contact and .09 mm front setback.
    outer, glass = circle(20), circle(24)
    rings = [outer*7.34-[0, 0, .021], outer*6.879+[0, 0, 3.8],
             glass*5.9+[0, 0, 3.8], glass*5.9]
    normals = [unit(outer+[0, 0, .04]), unit(outer+[0, 0, 1.22]),
               unit(-glass+[0, 0, 1.52]), -glass]
    return panel(strip(rings, normals, TILE[1]+np.array([40, 68, 76, 96]), TILE[0]+124, 24), x, 47)


def jewel(a):
    # Keep the two circuits on their original constant color and light
    # cells. The two lenses still share their geometry and normal streams.
    k=24
    radial=circle(k)[:,[0,2,1]]*[1.,1.,-1.]
    axis=np.array([0.,1.,0.])
    base=5.9*radial+.2*axis
    shoulder=5.9*radial+3.16*axis
    face=4.012*radial+3.71*axis
    v=np.vstack([base,shoulder,face,base,face,.2*axis,3.71*axis])
    plane=np.tile(axis,(k,1))
    n=np.vstack([radial,unit(.83*radial+.56*axis),unit(.28*radial+.96*axis),
                 -plane,plane,-axis,axis])
    i=np.arange(k)
    fan=np.c_[i,(i+1)%k,np.full(k,2*k)]
    f=np.vstack([band(k,k),band(k,k)+k,fan[:,::-1]+3*k,fan+[4*k,4*k,3*k+1]])
    outer=radial[:,[0,2]]
    xy=np.vstack([outer*6.6,outer*5.,outer*3.4,outer*6.6,outer*5.7,[0.,0.],[0.,0.]])
    xyz=v[f]
    normals=unit(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]))
    assert (normals[:,None]*n[f]).sum(2).min()>.54
    for name in ('iff_reply_lamp','iff_test_lamp'):
        key=name,'F2_Annunciators'
        p,_,t,before=a.unpack(key)
        assert len(before)==68
        assert np.min(np.linalg.norm(p[:,None]-v,axis=2),axis=1).max()<.0001
        center=t.min(0)+[2.,4.]
        runs=a.parts[key]['extras']['source_runs']
        assert runs==[[name+'_LensMat',68]]
        runs[0][1]=len(f)
        a.put(key,v,n,xy+center,f)


def switches(a):
    # Round recessed lock rings on the APX unit. Preserve the existing
    # octagonal edge down to its last exported point and the bat pivot.
    b = Batch(a, (PILOT, H))
    centers = [(x, -3) for x in (-54, -31.95, -10.65, 10.65, 31.95, 54)]
    for x, y in centers+[(-54, -39), (54, -39)]:
        p = (b.v-CENTER) @ BASIS.T-[x, y, 0]
        radius = np.hypot(p[:, 0], p[:, 1])
        take = (radius<8.26) & (abs(p[:, 2]-2.1)<2.11)
        cut = take[b.f].all(1)
        assert cut.sum()==62
        ring = p[take & (radius<3)]
        bore = 2.68*circle(8)+[0, 0, 3.92]
        delta = np.linalg.norm(bore[:, None]-ring, axis=2)
        assert delta.min(1).max()<.001
        bore = ring[delta.argmin(1)]
        radial = circle(12)
        rim = 5.955*radial+[0, 0, 4.2]
        # Use the existing dark barrel and metal seat, avoiding the
        # exposed screw thread of a standard open MS toggle.
        body = strip([7.05*radial-[0, 0, .025], rim],
                     [unit(radial+[0, 0, .09]), unit(radial+[0, 0, .86])],
                     [1377, 1389], 1382.5, 330.)
        land = strip([rim, bore],
                     [unit(.33*radial+[0, 0, 1]), unit(-.21*circle(8)+[0, 0, 1])],
                     [1402, 1376.5], 1382.5, 330.)
        b.replace(cut, panel(join(body, land), x, y), 0)
    b.end()


def wheel(a):
    # Eight tactile lobes about the unchanged X journal. Preserve both
    # thrust faces and all six pick bounds. Each identical wheel shares
    # its four streams and the dial remains a separate instrument.
    keys = [('iff_digit_wheel_'+str(i+1), F) for i in range(6)]
    index = a.parts[keys[0]]['indices']
    shared = {k for k, p in a.parts.items() if isinstance(k, tuple) and p['indices']==index}
    assert shared == set(keys)
    b = Batch(a, keys[0])
    half = b.v[:, 0].max()
    assert abs(half-2.38)<.001
    # Relieve the outboard shoulder toward the next numeral. The inboard
    # edge carries the finger grip and the original 4.70 mm maximum radius.
    radial = circle(16)[:, [2, 0, 1]]
    rim = radial*(4.7-.407*(np.arange(16) % 2))[:, None]
    out = circle(8)[:, [2, 0, 1]]
    rings = [rim-[half, 0, 0], .949*rim+[-.68, 0, 0], 3.14*out+[half, 0, 0]]
    directions = [unit(radial-[.14, 0, 0]), unit(radial+[.27, 0, 0]), unit(out+[.97, 0, 0])]
    sides = np.vstack(rings)
    faces = np.vstack([band(16, 16), 16+band(16, 8)])
    phase = np.r_[np.arange(16), np.arange(16), 2*np.arange(8)]
    cycle = phase[faces] % 8
    seam = (np.ptp(cycle, axis=1)[:, None]>4) & (cycle<4)
    ids, triangles = np.unique(faces+len(sides)*seam, return_inverse=True)
    kk = ids % len(sides)
    u = 12+12*(phase[kk] % 8+8*(ids//len(sides)))
    uv = TILE+np.c_[u, np.repeat([72, 82, 96], [16, 16, 8])[kk]]
    tread = sides[kk], np.vstack(directions)[kk], uv, triangles.reshape(-1, 3)
    parts = []
    for side, plate, normal in ((-1, rings[0], radial), (1, rings[-1], out)):
        axis = np.array([side, 0., 0.])
        rad = np.linalg.norm(plate[0, 1:])
        h = np.arange(len(plate))
        parts.append((np.vstack([plate, half*axis]),
                      np.vstack([unit(.21*normal+axis), axis]),
                      TILE+[92, 32]+np.vstack([plate[:, 1:], [0, 0]])*[21.4/rad, -21.4/rad],
                      np.c_[h, (h+1) % len(h), h*0+len(h)][:, ::side]))
    mesh = join(tread, *parts)
    assert all(np.allclose(bound(mesh[0], axis=0), bound(b.v, axis=0), atol=1.e-6, rtol=0)
               for bound in (np.min, np.max))
    b.replace(b.keep.copy(), mesh, 0)
    b.end()


def returns(a, index):
    # Each curved dial strip ended 2.17 mm above the plate. Run dark
    # cheeks down to the plate from every registered sample on the arc.
    name = 'Dial_iff_digit_'+str(index+1)
    root = next(n for n in a.doc['nodes'] if n['name']==name)
    offset = (np.array(root['translation'])*1000-CENTER) @ BASIS.T
    v = a.unpack((name, 'Console_Color_PBR'))[0]
    top = offset+v[:, [0, 2, 1]]*[1, -1, 1]
    assert len(top)==14 and np.ptp(top[:, 0])>6.14
    pieces = []
    for side in (-1, 1):
        edge = top[side*v[:, 0]>0]
        edge = edge[np.argsort(edge[:, 1])]
        p = np.vstack([edge, edge[[6, 0]]*[1, 1, 0]-[0, 0, .03]])
        # Triangulate from the centre of the arc to both lower corners.
        f = np.array([(8, 0, 1), (8, 1, 2), (8, 2, 3), (8, 3, 7),
                      (7, 3, 4), (7, 4, 5), (7, 5, 6)])[:, ::-side]
        uv = WELL+np.c_[np.arange(9) % 2*3, np.r_[np.full(7, 1), 8, 8]]
        pieces.append((p, np.tile([side, 0., 0.], (9, 1)), uv, f))
    for ids, sign in (([0, 8], -1), ([6, 7], 1)):
        p = np.vstack([pieces[0][0][ids], pieces[1][0][ids]])
        pieces.append((p, np.tile([0., sign, 0.], (4, 1)),
                       WELL+np.array([[0, 0], [0, 7], [3, 0], [3, 7]]),
                       np.array([[0, 2, 1], [1, 2, 3]])[:, ::sign]))
    return panel(join(*pieces))


def wheel_supports(b):
    # Enclose the top of each original 2.06 mm axle in its bearings.
    # Preserve both 0.275 mm thrust gaps and the 0.192 mm strip gap.
    q = (b.v-CENTER) @ BASIS.T
    for i in range(6):
        x = (i-2.5)*13.6+3.48
        point = q-[x, -44, 0]
        keep = ((abs(abs(point[:, 0])-2.97)<.316) & (abs(point[:, 1])<1.746)
                & (abs(point[:, 2]-2.87)<2.871) & (abs(b.t[:, 0]-1112)<3))
        cut = keep[b.f].all(1)
        assert cut.sum()==20 and not keep[b.f[~cut]].any()
        upper = keep & (point[:, 2]>5)
        # The 0.41 mm foot clears the divider under the second wheel.
        # Each ear flares out at the bearing, leaving the axle ends
        # seated by at least 0.10 mm. The pin has a 0.16 mm top wall.
        foot = keep & ~upper & (abs(point[:, 0])>3.2)
        b.v[foot, 0] -= .22*np.sign(point[foot, 0])
        b.v[upper] += .45*BASIS[2]-.42*np.sign(point[upper, 1:2])*BASIS[1]
        face = b.n[keep] @ BASIS.T
        outside = face[:, 0]*point[keep, 0]>0
        face[outside, 2] -= .22/6.19
        face[:, 2] += .42/6.19*abs(face[:, 1])
        b.n[keep] = unit(face) @ BASIS
        side = b.n[upper] @ BASIS.T
        corner = np.c_[np.sign(np.abs(point[upper, 0])-2.97)*np.sign(point[upper, 0]),
                       np.sign(point[upper, 1]), np.ones(upper.sum())]
        b.n[upper] = unit(side+.21*corner) @ BASIS
        b.t[keep] += np.subtract(BLACK, [1110, 182])


def leader(points):
    # A passive painted separator. The active TEST rule, switch labels,
    # tick positions and complete powered engraving stay on their chart.
    p = np.array(points, dtype=float)
    u = unit(np.diff(p, axis=0))[:, [1, 0]]*[-1, 1]
    n = np.vstack([u[0], unit(u[1:]+u[:-1]), u[-1]])
    miter = .38*n/(n*np.vstack([u, u[-1]])).sum(1)[:, None]
    xy = np.stack([p-miter, p+miter], axis=1).reshape(-1, 2)
    v = np.c_[xy, np.full(len(xy), .046)]
    i = np.arange(0, len(v)-2, 2)
    f = np.vstack((np.c_[i, i+2, i+1], np.c_[i+1, i+2, i+3]))
    j = np.arange(len(v))
    t = WHITE+np.c_[3*(j % 2), 7*(j//2 % 2)]
    return panel((v, np.tile([0., 0., 1.], (len(v), 1)), t, f))


def apply(a, sheet, repack):
    paint(a, sheet)
    wheel(a)
    switches(a)
    jewel(a)
    b = Batch(a, (PILOT, F))
    q = (b.v-CENTER) @ BASIS.T
    for side in (-1, 1):
        dx = q[:, 0]-11*side
        inside = (q[:, 2]>-.01) & (q[:, 2]<4.04)
        collar = inside & (np.hypot(dx, q[:, 1]-47)<7.35)
        cut = collar[b.f].all(1)
        assert cut.sum()==78
        b.replace(cut, lamp(11*side), OXIDE)
        base = inside & (np.hypot(dx, q[:, 1]-28)<5.47)
        cut = base[b.f].all(1)
        assert cut.sum() in (63, 64, 66) and not base[b.f[~cut]].any()
        b.replace(cut, cap(11*side, 28, 5.46, 4.03, .19*side), 'SATIN_BLACK_PHENOLIC')
        b.add(OXIDE, screw(58.8*side, 27, .07+.43*side))
        b.add(OXIDE, screw(51.5*side, -57, 1.25-.72*side))
    # The lower row must fit between the OUT and MODE inscriptions.
    for x, clock in ((-31.95, .27), (0., -.13), (31.95, .04)):
        b.add('SATIN_BLACK_PHENOLIC', cap(x, -20.57, 4.31, 3.04, clock))
    wheel_supports(b)
    for index in range(6):
        b.add('Deep slots', returns(a, index))
    # Fig 1-63. Fit the left divider around HOLD and the vertical OUT
    # legends. The short horizontal rule at y=14 is already engraved.
    for path in (
        ((0, 60), (0, 28), (-5.8, 28)),
        ((-16.2, 28), (-18, 28), (-18, 20.3),
         (-38.6, 20.3), (-40.6, 18.3), (-40.6, 14.42)),
        ((-40.6, 13.58), (-40.6, -16.5), (-43.6, -19.5), (-43.6, -49), (-45.6, -51)),
        ((44.9, 13.3), (44.9, -18.4), (58.7, -18.4), (60.3, -16.8))):
        b.add('FS_37038_INSIGNIA_FLAT_BLACK', leader(path))
    b.end()
