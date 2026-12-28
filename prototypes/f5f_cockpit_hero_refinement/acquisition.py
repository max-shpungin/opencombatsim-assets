# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 radar hand controls, installed dimensions in local glTF mm.

Owner 20 guides the dark cast finish and rubbed leading roll. The two
contact paths are inferred. The recessed well, button and ACQ insert
keep their original vertices. Slew dimensions follow f2_palm.cursor.
"""
import numpy as np
from consolework import coat
from generate import unit
from quadrants import Batch, F, place, spindle, join
from tread import bell, field, indexed, smooth


def enamel(a, sheet):
    # Two distinct crown strips with a common plain black face below.
    # Include the gutters and check whole triangles against the new area.
    for key in a.parts:
        if isinstance(key, tuple) and key[1] == F:
            _, _, t, f = a.unpack(key)
            p = t[f]
            overlap = ((p.max(1) > [8, 616]) & (p.min(1) < [202, 860])).all(1)
            if overlap.any():
                assert key[0] in ('Pilot_Panels', 'Instructor_Panels')
                assert overlap.sum() == 522
                assert (p[overlap] > [10, 656]).all() and (p[overlap] < [167, 817]).all()
    y, x = np.indices((244, 194))
    x, y = x+8.5, y+616.5
    grain = field(x, y, 1.10, 73)
    tooth = field(x, y, 2.9, 234)
    polish = np.zeros_like(x)
    rub = np.zeros_like(x)
    for center, height, length in ((51, 707, 31), (150, 695, 23)):
        # Peak of the roll between the last two transverse stations.
        u, w = x-center, (y-height)/length
        polish += bell((u-14)/25)*bell(w*.75)
        rub += bell((u-34.6-.45*tooth)/2.1)*bell(w)
    # A finger-width polished arc with occasional small losses at its
    # centre. Keep a softened halo at each break in the dark enamel.
    scuff = rub*smooth(.25+.50*tooth+.48*grain)
    spots = smooth((scuff-.55)*2.2)
    halo = sum(np.roll(spots,j,axis=k) for k in (0,1) for j in (-1,1))
    chips = .37*spots+.077*halo
    base = 26+np.rint(1.7*grain+.68*tooth+2*polish+16*scuff)
    coat(a, sheet, (8, 616), base[..., None]+[0, 2, 5]+chips[..., None]*[113, 99, 71],
         136-34*polish-32*rub-12*scuff+4*tooth, 24+22*scuff+110*chips, 255,
         .030*grain-.06*chips)


def selector_plate(a, sheet):
    # The matched plate under MODE and RANGE has round, pale patches
    # unrelated to its two selector shafts. Restore the original dry
    # paint there. Restrict the rubbed finish to the two 11.55 mm skirts.
    rect = (610, 463, 756, 742)
    paint, orm = (sheet(a, i) for i in (5, 4))
    color, response = (np.array(pic.crop(rect).convert('RGB')) for pic in (paint, orm))
    marks = ((color == [34, 36, 39]).all(2) & (response == [255, 133, 6]).all(2))
    assert marks.sum() > 900
    color[marks] = [28, 30, 33]
    response[marks] = [255, 148, 6]
    bare = (color == [28, 30, 33]).all(2) & (response[:, :, 2] == 6)
    y, x = np.indices(bare.shape)
    u = (x+rect[0]+.5-667.75)/2.875
    v = (y+rect[1]+.5-553.375)/2.875
    radius = np.minimum(np.hypot(u, v), np.hypot(u, v-41))
    contact = bare & (abs(radius-12.35) < .84)
    response[contact, 1] = np.minimum(111, response[contact, 1])
    indexed(paint, color, *rect[:2])
    indexed(orm, response, *rect[:2])


def casting(v, n, t, f, rear):
    select = ((t[:, 0] < 170) & (t[:, 1] > 650) & (t[:, 1] < 817))[f].all(1)
    assert select.sum() == 522
    p = v[f[select]]+[384, 480, 194]
    d = unit(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]))
    x, y, z = p.transpose(2, 0, 1)
    # Unroll the crown and ramp together. Ease the arc length over the
    # flatter crown and add the distance around the inboard fillet.
    angle = np.arctan2(z, y)
    pocket = ((x.min(1) > -15.6) & (x.max(1) < -6.4)
              & (z.max(1) < -11) & (y.min(1) > -17))
    roll = (d[:, 0] > .615) & (d[:, 0] < .93) & (x.max(1) > 22)
    crown = (~pocket & ((abs(d[:, 0]) < .615) | roll)
             & (d[:, 1] > -.60) & (abs(angle) < 2.24).all(1))
    assert crown.sum() == 264
    # The ACQ face and the wheel pocket returns each take a planar
    # projection. Put the narrow 0.1 mm rebates along the finer U axis.
    major = np.argmax(abs(d), axis=1)
    bottom = (d[:, 1] < -.60) & (y.mean(1) < -20)
    cross = np.where(((major == 0) | bottom)[:, None], z, x)
    vertical = np.where(bottom[:, None], x, np.where((major == 1)[:, None], z+16, -y))
    u = np.where(crown[:, None], 51+99*rear+1.32*(x+1.02*np.clip(x-22.7, 0, 3.4)),
                 86+27*rear+1.64*cross)
    w = np.where(crown[:, None], 700.1+34.2*angle-5*np.sin(1.55*angle),
                 820.1+1.32*vertical)
    uv = np.stack((u, w), axis=2)
    assert (uv > [16, 624]).all() and (uv < [194, 854]).all()
    # Check both float32 export and half-precision import in texels/mm.
    a, b = p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]
    axis = unit(a)
    projected = np.sum(axis*b, axis=1)
    frame = np.array([[np.linalg.norm(a, axis=1), np.zeros(len(a))],
                      [projected, np.linalg.norm(b-projected[:, None]*axis, axis=1)]]).transpose(2, 0, 1)
    winding = None
    for grid in (uv.astype('float32'), uv.astype('float32').astype('float16')):
        grid = grid.astype(float)
        j = np.linalg.solve(frame, grid[:, 1:]-grid[:, :1])
        s = np.linalg.svd(j, compute_uv=False)
        assert (s[:, 0] < 3.1*s[:, 1]).all()
        sign = np.sign(np.linalg.det(j))
        assert winding is None or np.array_equal(sign, winding)
        winding = sign
    # Split texture seams only. Preserve every geometric and shading datum.
    rows, faces = np.unique(np.c_[f[select].ravel(), uv.reshape(-1, 2)], axis=0, return_inverse=True)
    ids = rows[:, 0].astype(int)
    return select, (v[ids], n[ids], rows[:, 1:], faces.reshape(-1, 3))


# +X of the turned section points out of the 45 degree mounting face.
C = 2**-.5
FRAME = np.array([[0, 1, 0], [C, 0, -C], [-C, 0, -C]])


def slew(a):
    # Recreate both flanks of each flute. Reduction left one valley
    # on the upper ring. Hold the spindle, shoulder and 8 mm envelope.
    b = Batch(a, ('radar_tdc_slew_cap', F))
    rows = [(12, -.69, 1.78, 0, 1504), (12, 1.30, 1.78, -71, 1508),
            (18, 1.30, 7.25, -74, 1514), (36, 1.96, 8, -17, 1523),
            (36, 7.06, 8, 20, 1534), (18, 7.80, 7.29, 66, 1546)]
    p, d, uv, f = spindle(rows)
    # Center each fillet fan on its valley so the two flanks receive
    # the same facet width and the UV steps remain ordered at the seam.
    teeth = np.arange(18)
    for h, shade, rim, reverse in ((1.96, 1516, 26, False), (7.06, 1526, 119, True)):
        side = np.flatnonzero(abs(p[:, 0]-h) < .0001)
        assert len(side) == 37
        p[side[1::2], 1:] *= 7.51/8
        uv[side[1::2], 1] = shade
        lo, mid = rim+teeth, side[1::2]
        patch = np.vstack((np.c_[lo, mid, mid-1], np.c_[lo, lo+1, mid],
                           np.c_[lo+1, mid+1, mid]))
        span = np.isin(f, side).any(1) & np.isin(f, np.arange(rim, rim+19)).any(1)
        f[span] = patch[:, ::-1] if reverse else patch
    # A cut passes from one end of each axial flute to the other.
    # Radial normals alone removed the alternating reflection and left
    # the rim wavy with no discernible grooves. Retain a narrow roll
    # at the ends. Split the normal along each actual ridge and valley.
    axial = ((p[f, 0] > 1.95) & (p[f, 0] < 7.07)).all(1)
    assert axial.sum() == 72
    flank = p[f[axial]]
    normal = unit(np.cross(flank[:, 1]-flank[:, 0], flank[:, 2]-flank[:, 0]))
    assert np.max(np.abs(normal[:, 0])) < .0001
    end = d[f[axial]]
    milling = unit((.83*normal[:, None, :]+.17*end)*[0, 1, 1]+end*[.47, 0, 0])
    assert np.min((milling*normal[:, None, :]).sum(2)) > .95
    shared, idx = np.unique(np.c_[f[axial].ravel(), milling.reshape(-1, 3).round(8)],
                            axis=0, return_inverse=True)
    assert len(shared) == 144
    cut = shared[:, 0].astype(int)
    sides = p[cut], shared[:, 1:], uv[cut], idx.reshape(-1, 3)
    # An unbroken dished face, including a planar UV around the pole.
    face = np.vstack((p[-19:-1], [7.26, 0, 0]))
    normals = unit([1, 0, 0]-face*[0, .014, .014])
    texels = [1066, 1546]+face[:, 1:]*[2, 1]
    index = np.arange(18)
    dish = face, normals, texels, np.c_[index, (index+1) % 18, np.full(18, 18)]
    mesh = place(join((p, d, uv, f[~axial]), sides, dish), FRAME, [0, 0, 0])
    assert len(mesh[3])-len(b.f) == 84
    b.replace(b.keep.copy(), mesh, 0)
    b.end()


def apply(a, sheet, repack):
    enamel(a, sheet)
    selector_plate(a, sheet)
    slew(a)
    for rear, station in enumerate(('Pilot_Panels', 'Instructor_Panels')):
        b = Batch(a, (station, F))
        cut, patch = casting(b.v, b.n, b.t, b.f, rear)
        b.replace(cut, patch, 'Palm casting enamel')
        # Fixed bush. Retain both 5.92 mm bearing lands around the
        # moving collar. The rolled outside sits on the original ramp.
        origin = [-372, -469.6, -224.0375]
        h, y, z = ((b.v-origin)@FRAME).T
        ring = (abs(h) < 2) & (np.hypot(y, z) < 8) & (abs(b.t[:, 0]-1111) < 4)
        mask = ring[b.f].all(1)
        rows = [(22, -.23, 7.55, 0, 1287), (22, 1.08, 7.55, 29, 1304),
                (16, 1.34, 5.92, 124, 1287), (16, -.23, 5.92, 180, 1274)]
        sleeve = place(spindle(rows), FRAME, origin)
        assert mask.sum() == 82 and len(sleeve[3]) == 114
        b.replace(mask, sleeve, 'Black oxide steel')
        b.end()
