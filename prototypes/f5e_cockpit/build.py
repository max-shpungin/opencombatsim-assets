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
from compass import install_saddle

EXPECTED = 'f4e411db0465bc7bf2b5e959058c4a7b9c6d5d1beef9264bae7ea28d317e387b'
MODEL = ROOT / 'f5e_single.glb'


def install_harness(doc, data, name):
    """Install the secured kit, sewn belts, buckles and fittings on the open tray."""
    node = next(n for n in doc['nodes'] if n['name'] == name)
    prim = doc['meshes'][node['mesh']]['primitives'][0]
    views = [doc['accessors'][a]['bufferView'] for a in (
        *(prim['attributes'][k] for k in ('POSITION', 'NORMAL', 'TEXCOORD_0')), prim['indices'])]
    deck = data[name + '_tray_mm']
    seat = np.array([0., -40., -760.])
    origin = np.array(node['translation'])[[0, 2, 1]] * [1000., -1000., 1000.]
    log = dict(rolls=[], links={})
    rows, triangles = [], []
    offset = 0
    for part, xyz, normal, uv, faces in install(name, deck, log):
        if not len(faces) or uv.min() < 0 or uv.max() > 2048:
            raise ValueError(f'Invalid faces or texture coordinates on {part}')
        triangles.append(faces + offset)
        rows.append(np.column_stack([xyz - seat + origin, normal, uv / 2048]))
        offset += len(xyz)
    # Keep the original vertex order and UV seams in the fixed seat.
    # Only the newly generated corners participate in this weld.
    unique, remap = np.unique(np.vstack(rows), axis=0, return_inverse=True)
    added = remap.ravel()[np.vstack(triangles)]
    active, ids = np.unique(added, return_inverse=True)
    unique = unique[active]
    added = ids.reshape(-1, 3)
    base = len(data[views[0]])
    if base + len(unique) > 65536:
        raise ValueError('Seat exceeds 16-bit indices')
    for view, tail in zip(views[:3], (gltf(unique[:, :3] - origin) / 1000, gltf(unique[:, 3:6]), unique[:, 6:]), strict=True):
        data[view] = np.vstack([data[view], tail]).astype('<f4')
    indices = np.vstack([data[views[3]].reshape(-1, 3), base + added])
    data[views[3]] = indices.astype('<u2').reshape(-1, 1)
    if sum(count for _, count in prim['extras']['source_runs']) != len(indices):
        raise ValueError('Unexpected seat triangle count')


def assemble():
    doc = json.loads((SOURCE / 'scene.json').read_bytes())
    with np.load(SOURCE / 'mesh.npz', allow_pickle=False) as archive:
        data = {int(k[1:]) if k.startswith('v') else k: archive[k] for k in archive.files}
    install_harness(doc, data, 'EjectionSeat_Front')
    for a in doc['accessors']:
        v = data[a['bufferView']]
        if len(v) != a['count']:
            raise ValueError(f"Unexpected row count for stream {a['bufferView']}: {len(v)} versus {a['count']}")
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
    return install_saddle(payload)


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
