# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 split throttle palms and lower retainers. Local glTF mm.

Manual 12, 19 and 06 establish the unmarked inner faces and pilot-only
lift arms. Owner 05, 06 and 25 guide the pale finishes. The faint circular
seat opposite the uncage button, contact wear and edge radii are estimates.
"""
import numpy as np
from consolework import coat
from generate import unit
from quadrants import Batch, F, join
from tread import bell, field, smooth


def retainer(b):
    # The old rear corner at (38, 7) reached through the lower screw.
    # Cut the opposite corner back from the pilot lift clevis as well.
    # Both pairs retain 0.15 mm embedment in the 4.60 mm side wall.
    x, y, z = b.v.T
    pad = (((abs(x-4.45) < .001) | (abs(x-4.94) < .001)) &
           (y > 20.) & (y < 39.) & (abs(z) < 7.1))
    cut = pad[b.f].all(1)
    assert cut.sum() == 10 and pad.sum() == 20
    assert np.allclose([y[pad].min(), y[pad].max()], [21., 38.])
    edge = np.array([(21.15, -4.42), (29.71, -5.08), (30.63, -4.27),
                     (34.62, 6.03), (33.97, 6.83), (22.14, 6.28)])
    tangent = unit(np.roll(edge, -1, axis=0)-edge)
    outward = tangent[:, ::-1]*[1., -1.]

    # Measure the full projected head and the pilot clevis against
    # the separating planes of the pad before adding its chamfer.
    def separation(points):
        gap = ((points[None]-edge[:, None])*outward[:, None]).sum(2)
        return gap.min(1).max()

    head = ~pad & (x > 4.599) & (x < 6.) & (np.hypot(y-39., z-5.) < 2.82)
    assert head.sum() == 11 and separation(b.v[head, 1:]) > 1.67
    lug = np.isclose(x, 5.67) & (y > 32.) & (y < 47.) & (z < -3.)
    assert lug.any() == b.key[0].startswith('ThrottleLever_')
    if lug.any():
        assert separation(b.v[lug, 1:]) > 1.02
    radial = unit(outward + np.roll(outward, 1, axis=0))
    inset = edge - .14*radial/(outward*radial).sum(1)[:, None]
    # Keep the machined flats separate. Each turns toward a common
    # flat front where the existing oxide stock has a uniform response.
    index = np.arange(6)
    pairs = np.c_[index, np.roll(index, -1)]
    bands = []
    side = np.c_[np.zeros(6), outward]
    face = np.tile([1., 0., 0.], (6, 1))
    for width, section, normal, level in ((4.45, edge, side, 178),
                                          (4.80, edge, unit(side+.32*face), 182),
                                          (4.94, inset, face, 185)):
        v = np.c_[np.full(12, width), section[pairs.ravel()]]
        t = np.tile([[1108., level], [1114., level]], (6, 1))
        bands.append(np.c_[v, np.repeat(normal, 2, axis=0), t])
    i = np.arange(0, 24, 2)
    f = np.vstack((np.c_[i, i+1, i+12], np.c_[i+1, i+13, i+12]))
    rows = np.vstack(bands)
    rim = (rows[:, :3], rows[:, 3:6], rows[:, 6:], f)
    lid = (np.c_[np.full(6, 4.94), inset], face,
           [1111., 185.] + (inset[:, ::-1]-[1., 28.])*[.78, -.82],
           np.array([[0, 1, 2], [0, 2, 5], [5, 2, 4], [4, 2, 3]]))
    mesh = join(rim, lid)
    assert len(mesh[3]) == 28
    b.replace(cut, mesh, 'Black oxide steel')


def casting(a, sheet, origin, width, right, rear):
    # Re-use the original developed palm cell. Protect the adjacent
    # sight-cage returns, which end at v=659.73 on the pilot left tile.
    margin = 10 if not right else 0
    u0, length = (11, 222) if right else (10, 176)
    v0 = 8 if right else 16
    y, x = np.indices((83-margin, width))
    v = y+.5+margin
    u = (x+.5-u0) % length
    s = u/length
    seed = 2291+127*right+43*rear

    def grain(step):
        # Periodic across the underside. Fade into the cap colour before
        # the final turn to avoid drawing the chart border on the roll.
        blend = smooth((s-.59)/.35)
        return (1-blend)*field(u, v, step, seed) + blend*field(u-length, v, step, seed)

    def arc(center, spread):
        return bell(((s-center+.5) % 1.-.5)/spread)

    soft = grain(14.)
    speckle = grain(1.58)
    end = smooth((v-v0-1.2)/5.1)*smooth((73.-v)/5.)
    heel = .37-.035*right+.029*rear
    crown = arc(heel, .208)*bell((v-37-5*rear+1.4*np.sin(2*np.pi*(s-heel)))/25.)
    slide = arc(.52+.075*rear, .12)*bell((v-24-6*right)/9.)
    lip = bell((v-65.7)/3.25)*(.3+.7*arc(.32, .27))
    channel = bell((v-(60 if right else 61))/1.55)
    polish = .85*crown+.36*slide+.53*lip
    # Local breaks at hand contact, clear elsewhere. Keep the rolled
    # ends smooth. A repeated row of nicks looks like axial fluting.
    nick = smooth((1.14*speckle+.48*soft-1.22)*1.48)*lip
    tone = (4.4*soft + 2.15*speckle + 8.5*polish - 7*arc(.82, .115)
            - 32*channel - 43*nick)*end
    colour, rough = enamel(rear)
    rgb = colour + np.rint(tone/2)[:, :, None]*2
    contact = rough + (4*soft-42*polish+13*channel-11*nick)*end
    coat(a, sheet, (origin[0], origin[1]+margin), rgb, contact,
         14+94*nick*end, 255-52*channel*end, (.018*speckle-.20*channel-.22*nick)*end)


def enamel(rear):
    # Owner direction for both stations, including the chaff-switch neck.
    # Vary hand contact and wear independently over one warm ivory enamel.
    return np.array([173, 169, 157]), 139+9*rear


def check_chart(b, faces):
    # A 0.17 mm step on the right cap must survive UE's half-precision UVs.
    for precision in ('float32', 'float16'):
        t = b.t[faces].astype('float32').astype(precision).astype(float)
        assert np.linalg.det(t[:, 1:]-t[:, :1]).max() < -.05


def close_end(b, sheet, origin, right, rear, outer):
    # Use independent affine charts. Both inside faces previously used
    # disconnected tint samples from the stem's metal ramp.
    if right:
        station, area, center, plot, scale = -20., (244, 325), (80.37, 2.65), (284., 41.5), 1.70
    elif outer:
        station, area, center, plot, scale = -23., (266, 325), (81., 0.), (296., 44.), 1.29
    else:
        station, area, center, plot, scale = 15.5, (194, 266), (81.6, 1.45), (230., 44.), 1.56
    sign = np.sign(station)
    u, v = b.t.T
    plane = np.isclose(b.v[:, 0], station, atol=.0001)
    cap = plane & (u > 1580.) & (u < 1610.) & (v > 380.) & (v < 540.)
    assert cap.sum() == (30 if right else 33 if outer else 17)
    rim = plane & ((b.t-origin >= [9., 7.9]) & (b.t-origin <= [234., 74.1])).all(1)
    assert rim.sum() == (31 if right else 18)
    # Roll the wall out to the tangent of the unbroken planar end.
    b.n[rim] = [sign, 0., 0.]
    step = np.array([-sign, -1.])*scale
    b.t[cap] = origin + plot + (b.v[cap, 1:]-center)[:, ::-1]*step
    triangles = b.f[cap[b.f].all(1)]
    assert not np.any(cap[b.f].any(1) ^ cap[b.f].all(1))
    assert np.all(b.t[cap]-origin > [area[0]+5., 6.])
    assert np.all(b.t[cap]-origin < [area[1]-5., 77.])
    check_chart(b, triangles)

    # Retain a gutter against the switch ear above and the individual
    # fitting charts beginning at u=1031 next to the pilot's pair.
    margin = 0 if right else 5
    y, x = np.indices((83-margin, area[1]-area[0]))
    z = (x+area[0]+.5-plot[0])/step[0]+center[1]
    h = (y+margin+.5-plot[1])/step[1]+center[0]
    # Measure the outside roll from the actual triangulated boundary.
    # Exclude the 6.85 mm uncage bore, which sits below a metal bezel.
    points = np.stack([h, z], axis=-1)
    edges = {(i, j) for row in triangles for i, j in zip(row, np.roll(row, 1))}
    distance = np.full(x.shape, 100.)
    for i, j in edges:
        if (j, i) in edges:
            continue
        start, end = b.v[[i, j], 1:]
        if outer and np.linalg.norm(start-[82., 0.]) < 7.:
            continue
        delta, offset = end-start, points-start
        w = np.clip((offset@delta)/(delta@delta), 0., 1.)
        distance = np.minimum(distance, np.linalg.norm(offset-w[:, :, None]*delta, axis=2))
    seed = 569+89*rear+13*right+37*outer
    spot = field(h, z, 6.5, seed)
    grain = field(h, z, .94, seed+1)
    edge = smooth((distance-.36)/1.75)
    turn = bell((distance-2.2)/1.22)
    land = bell((h-93.+2*rear)/6.8)*bell((z+4-7*rear)/14.)
    wear = turn*smooth(.49*spot+.54*grain-.41)*land
    shade = 4.8*spot + 2*grain + 5*turn + 7*land - 39*wear
    shade -= 15*bell((h-65.)/4.8)*bell((z-1.)/13.)
    response = 6*spot-13*turn-26*land-18*wear
    metal = 14+108*wear
    occlusion = 255.
    relief = .03*grain-.16*wear+.08*turn
    if not right:
        # The visible arc in owner 06 is registered to the actual axis.
        # The outer side gets a contact shadow under the existing ferrule.
        radius = np.hypot(h-82., z)
        r = radius - (9.4 if outer else 8.84)
        shoulder = bell((r-1.04)/(.99 if outer else .64))
        sink = smooth(.58-r)
        line = bell((r+.065*grain)/(1.05 if outer else .49))
        # At the outer ferrule the projection is only 1.29 px/mm.
        # Carry a soft shadow under the rim. A sub-texel cut in the
        # normal field aliases into separate strokes in profile.
        shade += 7*shoulder - ((23 if outer else 56)+6*spot)*line - (26 if outer else 11)*sink
        response += 26*line - 21*shoulder - 10*sink
        occlusion = 255-(49 if outer else 98)*line
        metal += 12*sink
        relief += (.04*shoulder-.056*line-.07*sink if outer else .11*shoulder-.48*line-.21*sink)
    colour, rough = enamel(rear)
    rgb = colour + np.rint(shade*edge/2)[:, :, None]*2
    coat(b.a, sheet, (origin[0]+area[0], origin[1]+margin), rgb, rough+response*edge,
         metal, occlusion, relief*edge)


def palm(b, sheet, rear, right):
    origin = np.array(((1344 if right else 224), 64) if rear else (700, 654+83*right))
    original = b.t-origin
    skin = ((original >= [10.99, 7.99]) & (original <= [316.01, 73.01])).all(1)
    assert skin[b.f].all(1).sum() == (968 if right else 546)
    assert not np.any(skin[b.f].all(1) ^ skin[b.f].any(1))
    # Redistribute pixels from the wide flats to the short, steep shoulder.
    # The longitudinal profile still follows the actual parting groove.
    u, v = original[skin].T
    if right:
        warp = np.interp(v, [8, 8.582, 10.086, 47, 53, 57, 63, 73],
                         [8, 11, 15, 52, 56, 60, 66, 74])
        b.t[skin] = origin+np.c_[11+(u-11)*(222/305), warp]
    else:
        warp = np.interp(v, [8, 9.088, 10.721, 45, 53, 57, 63, 73],
                         [16, 19, 22, 53, 57, 61, 66, 74])
        b.t[skin] = origin+np.c_[10+(u-11)*(176/305), warp]
    check_chart(b, b.f[skin[b.f].all(1)])
    casting(b.a, sheet, origin, 244 if right else 194, right, rear)
    close_end(b, sheet, origin, right, rear, False)
    if not right:
        close_end(b, sheet, origin, right, rear, True)


def apply(a, sheet, repack):
    for rear, prefix in enumerate(('', 'Rear_')):
        for right, side in enumerate('LR'):
            b = Batch(a, (prefix+'ThrottleLever_'+side, F))
            retainer(b)
            palm(b, sheet, rear, right)
            b.end()
