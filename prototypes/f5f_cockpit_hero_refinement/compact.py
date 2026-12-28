# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Share exact vertex data between the two stations of the finished P-11 GLB."""
from collections import Counter
import json
import struct

import numpy as np


# Only independent static streams. Keep the engraved plates, controls, displays,
# quadrant legends and optional hood in their approved vertex and index order.
_PAIRS = (
    ('EjectionSeat_Front', 'EjectionSeat_Rear', 'Northrop_Albedo_PBR'),
    ('CockpitTub_Front', 'CockpitTub_Rear', 'E3_shell_Paint_PBR'),
    ('Pilot_Panels', 'Instructor_Panels', 'F2_Finishes'),
    ('Pilot_Panels', 'Instructor_Panels', 'F2_hardware_Paint_PBR'),
    ('Pilot_Panels', 'Instructor_Panels', 'E3_shell_Paint_PBR'),
)
_ATTRIBUTES = ('POSITION', 'NORMAL', 'TEXCOORD_0')


def compact(raw: bytes) -> bytes:
    """Overlap the tail of one bufferView with the identical head of its mate.

    The row permutation is bijective even at seams. Keep the index at every
    triangle corner pointed at the same original row, preserving source_runs.
    """
    length = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20+length])
    blob = memoryview(raw)[28+length:]
    views = doc['bufferViews']
    accessors = doc['accessors']
    streams = [blob[v['byteOffset']:v['byteOffset']+v['byteLength']] for v in views]
    parts = {}
    uses = Counter()
    for node in doc['nodes']:
        if 'mesh' in node:
            for p in doc['meshes'][node['mesh']]['primitives']:
                parts[node['name'], doc['materials'][p['material']]['name']] = p
                for i in (*p['attributes'].values(), p['indices']):
                    uses[accessors[i]['bufferView']] += 1

    def read(p):
        assert set(p['attributes']) == set(_ATTRIBUTES) and 'targets' not in p
        attrs = [accessors[p['attributes'][name]] for name in _ATTRIBUTES]
        index = accessors[p['indices']]
        ids = [a['bufferView'] for a in attrs + [index]]
        assert all(uses[i] == 1 and 'byteStride' not in views[i] for i in ids)
        assert all(not a.get('byteOffset') and 'sparse' not in a for a in attrs + [index])
        assert all(a['componentType'] == 5126 and a['count'] == attrs[0]['count'] for a in attrs)
        assert index['componentType'] == 5123
        # Opaque 32-byte records preserve the exact float32 bits, including signed zero.
        fields = [np.frombuffer(streams[i], '<u4').reshape(attrs[0]['count'], width)
                  for i, width in zip(ids[:3], (3, 3, 2))]
        rows = np.column_stack(fields).view('V32').ravel()
        faces = np.frombuffer(streams[ids[3]], '<u2')
        assert len(faces) == index['count'] and faces.max() < len(rows)
        return ids, rows, faces

    def reorder(ids, rows, faces, order):
        remap = np.argsort(order)[faces].astype('<u2')
        assert np.array_equal(order[remap], faces)
        assert rows[order][remap].tobytes() == rows[faces].tobytes()
        for i, width in zip(ids[:3], (12, 12, 8)):
            streams[i] = np.frombuffer(streams[i], f'V{width}')[order].tobytes()
        streams[ids[3]] = remap.tobytes()

    overlap = {}
    for left, right, material in _PAIRS:
        a, x, ix = read(parts[left, material])
        b, y, iy = read(parts[right, material])
        # Prefer the last left occurrence and first right occurrence. Duplicate
        # seam vertices remain distinct and a second packing gives the same order.
        shared, u, v = np.intersect1d(x[::-1], y, return_indices=True)
        u = len(x) - 1 - u
        reorder(a, x, ix, np.r_[np.delete(np.arange(len(x)), u), u])
        reorder(b, y, iy, np.r_[v, np.delete(np.arange(len(y)), v)])
        for i, j, width in zip(a[:3], b[:3], (12, 12, 8)):
            size = len(shared) * width
            assert size and streams[i][-size:] == streams[j][:size]
            overlap[i] = (j, size)

    data = bytearray()
    tails = {j for j, size in overlap.values()}
    for i, stream in enumerate(streams):
        if i in tails:
            continue
        views[i]['byteOffset'] = len(data)
        data.extend(stream)
        if i in overlap:
            j, size = overlap[i]
            views[j]['byteOffset'] = len(data) - size
            data.extend(streams[j][size:])
        data.extend(bytes(-len(data) % 4))

    # Check every stored stream, including untouched images and shared controls.
    for v, stream in zip(views, streams):
        start = v['byteOffset']
        assert start % 4 == 0 and data[start:start+v['byteLength']] == stream
    doc['buffers'][0]['byteLength'] = len(data)
    head = json.dumps(doc, separators=(',', ':'), allow_nan=False).encode()
    head += b' ' * (-len(head) % 4)
    return (struct.pack('<4sIII4s', b'glTF', 2, len(head)+len(data)+28, len(head), b'JSON') +
            head + struct.pack('<I4s', len(data), b'BIN\0') + data)
