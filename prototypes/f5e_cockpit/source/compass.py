# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Form the fixed E-3 compass saddle after installing the secured restraints."""
from collections import Counter
from hashlib import sha256
import json
from struct import unpack_from

import numpy as np

SOURCE = '4ecffb4a283b110a0f59db94f439983faeec7ffc050656e6af2b2c04d6afae05'
FRAME = 'WindscreenBow_Front'
DIAL = 'Dial_MagneticCompass'
CORNER = [12101, 12102, 12110, 12111, 12113, 12116]
BODY = slice(14728, 14752)


def streams(data):
    size = unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20+size])

    def array(index):
        a = doc['accessors'][index]
        b = doc['bufferViews'][a['bufferView']]
        assert 'byteStride' not in b and 'sparse' not in a
        start = 28 + size + b['byteOffset'] + a.get('byteOffset', 0)
        dtype = {5126: '<f4', 5123: '<u2', 5121: 'u1'}[a['componentType']]
        width = {'VEC2': 2, 'VEC3': 3, 'SCALAR': 1}[a['type']]
        return np.frombuffer(data, dtype, width*a['count'], start).reshape(-1, width)

    def node(name):
        result, = [n for n in doc['nodes'] if n.get('name') == name]
        return result

    frame = node(FRAME)
    part = doc['meshes'][frame['mesh']]['primitives'][0]
    dial = node(DIAL)
    card, = doc['meshes'][dial['mesh']]['primitives']
    assert json.loads(dial['extras']['ocs_instrument'])['axis'] == 'y'
    pos = array(card['attributes']['POSITION']).astype(float)*1000
    center = np.array(dial['translation'])*1000
    fields = {'indices': array(part['indices']).reshape(-1, 3)}
    fields.update({k: array(a) for k, a in part['attributes'].items()})
    return fields, center, pos


def form(fields):
    p = fields['POSITION']
    n = fields['NORMAL']
    uv = fields['TEXCOORD_0']
    f = fields['indices']
    assert np.allclose(p[CORNER, :2]*1000, (268, -59))
    p[CORNER, :2] = (.288, -.0365)
    # Both end caps now radiate from the single re-entrant corner.
    # The +Z cap already uses this diagonal pattern. Reverse on -Z.
    f[14728:14733] = [(12101, k, k+1) for k in range(12095, 12100)]
    # Retain the original 1 px/mm planar registration on both caps.
    uv[CORNER[:2]] += np.array([20., 22.5])/2048
    for base, fixed, moving in ((12109, 12109, [12110, 12111]), (12113, 12114, [12113, 12116])):
        # The cut edges are separate paint islands. Keep the two fixed
        # ends anchored and preserve the handedness of each local chart.
        a, b, c, _ = p[base:base+4].astype(float)*1000
        axis = np.cross(b-a, c-a)
        n[base:base+4] = axis/np.linalg.norm(axis)
        uv[moving, 0] = float(uv[fixed, 0]) - np.linalg.norm(b-a)/2048


def check_shell(fields):
    f = fields['indices'][BODY]
    t = fields['POSITION'][f].astype(float)*1000
    edges = Counter((tuple(p), tuple(q)) for tri in t for p, q in zip(tri, np.roll(tri, -1, axis=0)))
    assert len(edges) == 72 and all(edges[b, a] == 1 for a, b in edges)
    areas = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    area = np.linalg.norm(areas, axis=1)/2
    assert area.min() > 70 and np.all(areas[:5, 2] < 0) and np.all(areas[5:10, 2] > 0)
    assert np.allclose(fields['NORMAL'][f], (areas/(2*area[:, None]))[:, None, :], atol=1e-5)
    texels = fields['TEXCOORD_0'][f].astype(float)*2048
    assert np.all(np.abs(texels - [1920, 128]) < 64)
    for zone in (slice(0, 5), slice(5, 10), slice(10, 12), slice(12, 14)):
        lengths = lambda a: np.linalg.norm(a - np.roll(a, -1, axis=1), axis=2)
        assert np.allclose(lengths(t[zone]), lengths(texels[zone]), atol=.0003)
    return dict(minimum_area_mm2=round(float(area.min()), 5), paired_edges=len(edges)//2)


def radial_range(triangle, low, high):
    """Restrict a triangle to the swept axial interval, then project to XZ."""
    poly = list(triangle)
    for limit, sign in ((low, 1), (high, -1)):
        clipped = []
        for a, b in zip(poly[-1:]+poly[:-1], poly):
            da, db = sign*(a[1]-limit), sign*(b[1]-limit)
            if da*db < 0:
                clipped.append(a + da/(da-db)*(b-a))
            if db >= 0:
                clipped.append(b)
        poly = clipped
    plane = np.array(poly)[:, [0, 2]]
    edge = np.roll(plane, -1, axis=0) - plane
    side = edge[:, 0]*plane[:, 1] - edge[:, 1]*plane[:, 0]
    furthest = np.linalg.norm(plane, axis=1).max()
    # Test the projected interior, then the clamped foot of each edge.
    if np.all(side > 0) or np.all(side < 0):
        return 0., furthest
    frac = -(plane*edge).sum(1) / np.maximum((edge*edge).sum(1), 1e-24)
    closest = plane + frac.clip(0, 1)[:, None]*edge
    return np.linalg.norm(closest, axis=1).min(), furthest


def sweep(fields, center, card):
    """Full turn about Y. Enclose the polygonal dial in its circumscribed cylinder."""
    lo, hi = card[:, 1].min(), card[:, 1].max()
    radius = np.linalg.norm(card[:, [0, 2]], axis=1).max()
    tris = fields['POSITION'][fields['indices']].astype(float)*1000 - center
    lower, upper = tris.min(1), tris.max(1)
    # Anything outside this box is at least 40 mm radially from the axis
    # or entirely outside the axial interval.
    select = ((lower <= [40, hi, 40]) & (upper >= [-40, lo, -40])).all(1)
    ranges = {int(i): radial_range(tris[i], lo, hi) for i in np.where(select)[0]}
    spindle = [i for i, (a, b) in ranges.items() if b < 1.01]
    assert spindle == list(range(1576, 1594))
    fixed = {i: a for i, (a, b) in ranges.items() if i not in spindle}
    def clearance(group):
        dist, face = min((a, i) for i, a in group.items())
        assert dist < 40
        return {'face': face, 'radial_clearance_mm': round(float(dist - radius), 5)}
    return dict(swept_radius_mm=round(float(radius), 5),
                axial_limits_mm=np.array([lo, hi]).round(5).tolist(),
                spindle_faces=spindle,
                spindle_radius_mm=round(float(max(ranges[i][1] for i in spindle)), 5),
                rim_crossing_faces=[i for i in fixed if fixed[i] < radius < ranges[i][1]],
                saddle=clearance({i: d for i, d in fixed.items() if i >= BODY.start}),
                frame_excluding_spindle=clearance(fixed))


def hits(triangles, y, z):
    """Intersect the X axis at a registered YZ station with an exported strip."""
    out = []
    for a, b, c in triangles:
        edges = np.stack([b-a, c-a], axis=1)
        if abs(np.linalg.det(edges[1:])) < 1e-8:
            continue
        v, w = np.linalg.solve(edges[1:], [y, z]-a[1:])
        if min(v, w, 1-v-w) >= -1e-8:
            out.append(float((a + edges @ [v, w])[0]))
    return sorted(set(round(x, 5) for x in out))


def seats(fields):
    tris = fields['POSITION'][fields['indices']].astype(float)*1000
    sections = []
    for y in (-54.5, -57.15):
        for z in (-585.2, -580., -575.2):
            inside, = hits(tris[1544:1546], y, z)
            edge, foot = hits(tris[BODY], y, z)
            outside, = hits(tris[1498:1500], y, z)
            assert inside < edge < outside < foot
            sections.append(dict(y_mm=y, z_mm=z, opening_margin_mm=round(edge-inside, 4),
                                 flange_bearing_mm=round(outside-edge, 4)))
    inner, outer = hits(tris[BODY], -26., -583.5)
    bow, = hits(tris[6851:6859], -26., -583.5)
    assert inner < bow < outer
    return dict(case_sections=sections, bow_at_yz_mm=[-26., -583.5], bow_bearing_mm=round(outer-bow, 4))


def install_saddle(original):
    assert sha256(original).hexdigest() == SOURCE
    export = bytearray(original)
    before, center, card = streams(original)
    fields, _, _ = streams(export)
    form(fields)
    changes = {name: np.where((before[name] != a).any(axis=1))[0].tolist()
               for name, a in fields.items()}
    assert changes == dict(indices=list(range(14728, 14733)), POSITION=CORNER,
                           NORMAL=list(range(12109, 12117)), TEXCOORD_0=CORNER)
    triangles = fields['indices']
    modified_faces = np.where((before['indices'] != triangles).any(axis=1) |
                              np.isin(triangles, CORNER + changes['NORMAL']).any(axis=1))[0].tolist()
    assert modified_faces == list(range(14728, 14742))
    # Undo only these named rows on a copy and compare every byte, including
    # texture payloads, GLB padding, node metadata and all other geometry.
    restored = bytearray(export)
    copy, _, _ = streams(restored)
    for name, rows in changes.items():
        copy[name][rows] = before[name][rows]
    assert restored == original
    baseline = sweep(before, center, card)
    final = sweep(fields, center, card)
    assert baseline['rim_crossing_faces'] == [14731, 14732, 14733, 14740, 14741]
    assert not final['rim_crossing_faces']
    assert final['saddle']['radial_clearance_mm'] > 6.25
    assert final['frame_excluding_spindle']['radial_clearance_mm'] > 2.62
    proposed = seats(fields)
    prior = before['POSITION'][before['indices']].astype(float)*1000
    assert hits(prior[BODY], -26., -583.5) == hits(fields['POSITION'][triangles[BODY]].astype(float)*1000,
                                                   -26., -583.5)
    check_shell(fields)
    return bytes(export)
