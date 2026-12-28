# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Carry the fitted substrate through the isolated engraved fields.

Box limits are exclusive and include only each chart's own mip padding.
The two hydraulic columns each wrap seven separate letter quads per seat.
"""
import numpy as np
from PIL import Image


FLAT = (
    (904, 674, 956, 912), (1955, 0, 2007, 238),       # UTILITY, FLT CONT
    (582, 685, 676, 721), (676, 685, 770, 721),      # RWR AUDIO and DIM
    (1650, 1181, 1894, 1233), (1157, 1949, 1371, 2007),  # RADIO CALL, 00306
    (2007, 0, 2047, 136), (1091, 1540, 1131, 1676),  # FAST, ERECT
    (1947, 1233, 2047, 1285), (1763, 1882, 1869, 1934),  # FCR pair
)
ARROWS = (770, 685, 844, 721)
CAST = (
    (395, 1482, 627, 1523), (1091, 1676, 1157, 1711),  # IP-1310/ALR, INT
    ARROWS,                                           # both diagonal arrows
    (1371, 1995, 1537, 2043),                         # RADAR
    (1661, 1329, 1754, 1368), (1661, 1368, 1754, 1407),  # PITCH, SCALE
    (1267, 2007, 1370, 2046), (1921, 644, 2024, 683),    # front CURSOR, BRIGHT
    (892, 912, 1002, 951), (1157, 2007, 1267, 2046),     # rear CURSOR, BRIGHT
    (1661, 1407, 1754, 1446), (1002, 906, 1078, 945),    # VIDEO, PER
    (1736, 1233, 1763, 1323), (1002, 879, 1079, 906),    # PNEU, ELECT
)
SATIN = ((1371, 1949, 1585, 1995),)  # instructor VIDEO TRIM
ACQ = (1640, 214, 1824, 303)


def swatches(pic, colors):
    """Only allocate unused entries. Never change a shared palette value."""
    assert pic.mode == 'P'
    palette = np.array(pic.getpalette(), dtype=np.uint8).reshape(-1, 3)
    vacant = iter(np.flatnonzero((np.array(pic.histogram()) == 0) &
                                 ~np.any((palette[:, None] == colors).all(2), axis=1)))
    ids = []
    for color in colors:
        found = np.flatnonzero((palette == color).all(1))
        if len(found):
            ids.append(found[0])
        else:
            index = next(vacant)
            palette[index] = color
            ids.append(index)
    pic.putpalette(palette.tobytes())
    return np.array(ids, dtype=np.uint8)


def plates(a, sheet):
    color, orm = sheet(a, 14), sheet(a, 13)
    # The full E3 palette has no spare colours. Fit a 2x2 linear-light
    # average to each actual finish on sheet 29. Put opposing values on
    # adjacent samples. At the first mip all channels match to one code.
    palette = np.array(color.getpalette()).reshape(-1, 3)
    assert np.array_equal(palette[[11, 21, 47, 103, 244]], [
        [38, 40, 43], [31, 31, 32], [26, 27, 31], [27, 29, 32], [33, 34, 38]])
    flat, cast, satin = swatches(orm, ((255, 173, 5), (255, 148, 36), (255, 102, 15)))
    for boxes, tile, response in (
            (FLAT, [[21, 103], [103, 21]], flat),     # FS 37038, 29/30/33
            (CAST, [[11, 244], [244, 11]], cast),    # wrinkle, 35/38/41
            (SATIN, [[244, 47], [103, 244]], satin)):  # phenolic, 30/31/35
        for box in boxes:
            rgb, pbr = (np.array(pic.crop(box)) for pic in (color, orm))
            # Retain even the faintest antialiased stroke and its relief.
            ground = 21 if box == ARROWS else 11
            bare = rgb == ground
            assert bare.any() and np.all(palette[rgb[~bare], 0] > palette[ground, 0])
            y, x = np.nonzero(bare)
            rgb[bare] = np.asarray(tile)[y % 2, x % 2]
            pbr[bare] = response
            for pic, data in ((color, rgb), (orm, pbr)):
                pic.paste(Image.frombytes('P', data.shape[::-1], data.tobytes()), box)


def acquisition(a, sheet, repack):
    # The insert is flush with the +X face at -357.8 mm. Its U axis
    # runs opposite the two castings' Z projections. Sample both dies
    # at the same physical point because the inscription is shared.
    color, orm, normal = (sheet(a, i) for i in (2, 1, 0))
    from patina import vacant
    material = 'F2_Finishes'
    vacant(a, material, 190, 610, 192, 92)
    paint = np.array(color.crop(ACQ).convert('RGB'))
    bare = (np.asarray(color.crop(ACQ).convert('RGB')) == [27, 29, 31]).all(2)
    assert bare.sum() == 14133
    y, x = np.indices(bare.shape)
    u = 63.3065 - (x + ACQ[0] - 1648) * 1.64 / 16
    v = 819.506 + (y + ACQ[1] - 222) * 1.32 / 16
    i, j = np.floor(u - .5).astype(int), np.floor(v - .5).astype(int)
    dx, dy = (u - .5 - i)[..., None], (v - .5 - j)[..., None]

    def paired(layer):
        # The instructor die is 27 texels to the right.
        patch = np.asarray(sheet(a, layer).crop((42, 816, 95, 830)))
        both = .5*patch[:, :-27] + .5*patch[:, 27:]

        def row(k):
            return (1 - dx)*both[k, i - 42] + dx*both[k, i - 41]

        return (1 - dy)*row(j - 816) + dy*row(j - 815)

    paint[bare] = np.rint(paired(29)[bare])
    pbr, detail = (np.array(pic.crop(ACQ)) for pic in (orm, normal))
    pbr[bare] = np.rint(paired(28)[bare])
    # Preserve the recessed letter edges even beyond the coloured ink.
    plain = bare & (detail == [128, 128, 255]).all(2)
    grain = paired(30)
    grain[:, :, 0] = 256 - grain[:, :, 0]
    detail[plain] = np.rint(grain[plain])
    # The text, normals and casting use one finish on one material.
    # Keep the original engraved strokes at their full resolution.
    # An isolated editor test found a visible response seam with
    # identical material inputs on two different shader paths.
    origin = np.array([194, 612])
    for layer, field in ((29, paint), (28, pbr), (30, detail)):
        sheet(a, layer).paste(Image.fromarray(field), tuple(origin))
    for side in ('Pilot_Panels', 'Instructor_Panels'):
        key = (side, 'F2_hardware_Paint_PBR')
        host = (side, material)
        v, n, t, f = a.unpack(key)
        use = ((t > ACQ[:2]) & (t < ACQ[2:])).all(1)[f].all(1)
        ind, tri = np.unique(f[use], return_inverse=True)
        assert len(ind) == 4 and use.sum() == 2
        assert np.max(abs(v[ind, 0]+357.8)) < .001 and n[ind, 0].min() > .99999
        p, r, uv, faces = a.unpack(host)
        repack(a, key, v, n, t, f, ~use)
        shift = origin - ACQ[:2]
        repack(a, host, np.vstack([p, v[ind]]), np.vstack([r, n[ind]]),
               np.vstack([uv, t[ind]+shift]), faces, np.ones(len(faces), bool),
               ('Palm casting enamel', tri.reshape(-1, 3)+len(p)))


def apply(a, sheet, repack):
    plates(a, sheet)
    acquisition(a, sheet, repack)
