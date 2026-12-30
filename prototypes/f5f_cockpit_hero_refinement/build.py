# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Rebuild the approved F-5 cockpit from scene, mesh, texture and procedural inputs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'source'
sys.path.insert(0, str(SOURCE))
from belt import install
from geometry import gltf
from compact import compact

EXPECTED = '1c4b67f5aff7d64c70aa2f3ba567358690f0775d6aacdef16e5b2bf3defb26cd'
MODEL = ROOT / 'f5f_2seat.glb'


def install_harness(doc, data, name, rear):
    """Install the secured kit, sewn belts, buckles and fittings on the open tray."""
    node = next(n for n in doc['nodes'] if n['name'] == name)
    prim = doc['meshes'][node['mesh']]['primitives'][0]
    views = [doc['accessors'][a]['bufferView'] for a in (
        *(prim['attributes'][k] for k in ('POSITION', 'NORMAL', 'TEXCOORD_0')), prim['indices'])]
    deck = data[name + '_tray_mm']
    seat = np.array([0., -40., -760.])
    log = dict(rolls=[], links={})
    rows, triangles = [], []
    offset = 0
    for part, xyz, normal, uv, faces in install(name, rear, deck, log):
        if not len(faces) or uv.min() < 0 or uv.max() > 2048:
            raise ValueError(f'Invalid faces or texture coordinates on {part}')
        triangles.append(faces + offset)
        rows.append(np.column_stack([gltf(xyz - seat) / 1000, gltf(normal), uv / 2048]))
        offset += len(xyz)
    # Keep the original vertex order and UV seams in the fixed seat.
    # Only the newly generated corners participate in this weld.
    unique, remap = np.unique(np.vstack(rows).astype('<f4'), axis=0, return_inverse=True)
    added = remap.ravel()[np.vstack(triangles)]
    base = len(data[views[0]])
    if base + len(unique) > 65536:
        raise ValueError('Seat exceeds 16-bit indices')
    for view, tail in zip(views[:3], (unique[:, :3], unique[:, 3:6], unique[:, 6:]), strict=True):
        data[view] = np.vstack([data[view], tail]).astype('<f4')
    indices = np.vstack([data[views[3]].reshape(-1, 3), base + added])
    data[views[3]] = indices.astype('<u2').reshape(-1, 1)
    if sum(count for _, count in prim['extras']['source_runs']) != len(indices):
        raise ValueError('Unexpected seat triangle count')


def assemble():
    doc = json.loads((SOURCE / 'scene.json').read_bytes())
    with np.load(SOURCE / 'mesh.npz', allow_pickle=False) as archive:
        data = {int(k[1:]) if k.startswith('v') else k: archive[k] for k in archive.files}
    install_harness(doc, data, 'EjectionSeat_Front', 0)
    install_harness(doc, data, 'EjectionSeat_Rear', 1)
    for a in doc['accessors']:
        v = data[a['bufferView']]
        if len(v) != a['count']:
            raise ValueError(f"Unexpected row count for stream {a['bufferView']}")
    for image in doc['images']:
        data[image['bufferView']] = (SOURCE / 'maps' / (image['name'] + '.png')).read_bytes()
    binary = bytearray()
    for index, view in enumerate(doc['bufferViews']):
        stream = data[index]
        raw = stream if isinstance(stream, bytes) else stream.tobytes()
        view.update(byteOffset=len(binary), byteLength=len(raw))
        binary.extend(raw)
        binary.extend(bytes(-len(binary) % 4))
    doc['buffers'][0]['byteLength'] = len(binary)
    header = json.dumps(doc, separators=(',', ':'), allow_nan=False).encode()
    header += b' ' * (-len(header) % 4)
    payload = (struct.pack('<4sIII4s', b'glTF', 2, 28 + len(header) + len(binary),
                           len(header), b'JSON') + header +
               struct.pack('<I4s', len(binary), b'BIN\0') + binary)
    return compact(payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--check', action='store_true', help='Compare in memory with the shipped model')
    group.add_argument('--out', type=Path, help='Write to a new file without replacing any existing file')
    args = parser.parse_args()
    result = assemble()
    actual = sha256(result).hexdigest()
    if actual != EXPECTED:
        raise SystemExit('Rebuilt digest differs from the approved cockpit: ' + actual)
    path = args.out or MODEL
    if args.check or (not args.out and path.exists()):
        if path.read_bytes() != result:
            raise SystemExit(f'Delivered file differs from the approved assembly: {path}')
    else:
        with path.open('xb') as stream:
            stream.write(result)
    print(actual, path.name, len(result))


if __name__ == '__main__':
    main()
