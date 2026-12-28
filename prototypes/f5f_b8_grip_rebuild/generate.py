# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Install the approved master at the ferrules of the two P-11c columns."""
from copy import deepcopy
import io
import json
from pathlib import Path
import struct
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'f5f_cockpit_polish/f5f_2seat.glb'
sys.path.insert(0, str(HERE.parent / 'p11b_f5f_cockpit_vr_coalesce'))
from pack import Input

JOINT = np.array([0., .113, .030])  # glTF metres in the roll frame
FROZEN = 'f806e2864f61c41bcb7e30f3fd21a9735a00905c87df4d096d9ae335bb2b715c'
PREVIOUS = 'a756c2c87b234c6a0c552367b9e140c526bcf4b4e0ff12ddaf68cda93e7f4221'


def stock(base, old):
    # P-11c welded the two cutoff ears and the entire column to the roll mesh.
    keep = np.r_[2470:2708, 3421:4155]
    faces = base.array(old['indices']).reshape(-1, 3)
    mask = np.isin(faces, keep)
    assert (mask.any(axis=1) == mask.all(axis=1)).all()
    saved = faces[mask.all(axis=1)]
    assert len(saved) == 952 and np.array_equal(np.unique(saved), keep)
    v = {k: base.array(i)[keep] for k, i in old['attributes'].items()}
    assert v['POSITION'][:, 1].max() < JOINT[1] + .00026
    return v, np.searchsorted(keep, saved).reshape(-1, 1)


def install(base, grip):
    approved = json.loads((HERE/'owner_approval.json').read_bytes())
    assert (approved['decision'], approved['owner']) == ('approved', 'Max')
    assert grip.hash == FROZEN == approved['master_sha256'] and base.hash == PREVIOUS
    doc = deepcopy(base.doc)
    doc['asset']['generator'] = 'OpenCombatSim / F-5F P-11c with frozen OTTO B-8'
    nodes = {n['name']: n for n in doc['nodes']}
    edits = {}
    for index, part in enumerate(grip.nodes):
        key = part['name'].removeprefix('B8_')
        pair = [nodes[('stick_roll' if key == 'mould' else key) + '_' + s]
                for s in ('Front', 'Rear')]
        if 'translation' in part:
            for n in pair:
                n['translation'] = (JOINT + part['translation']).tolist()
        if 'mesh' not in part:
            assert key == 'trim_pitch'
            continue
        new, = grip.sections(index)
        a, b = [doc['meshes'][n['mesh']]['primitives'][0] for n in pair]
        assert a == b and a['material'] == 16
        arrays = {k: grip.array(i) for k, i in new['attributes'].items()}
        arrays['TEXCOORD_0'] = arrays['TEXCOORD_0'] * [.25, .50] + .0625
        faces = grip.array(new['indices']).astype('i')
        if key == 'mould':
            fixed, lower = stock(base, a)
            arrays['POSITION'] = arrays['POSITION'] + JOINT
            faces = np.vstack([lower, faces + len(fixed['POSITION'])])
            arrays = {k: np.vstack([fixed[k], v]) for k, v in arrays.items()}
        for section in (a, b):
            section['extras']['source_runs'][0][1] = len(faces)//3
        assert faces.max() < len(arrays['POSITION']) < 65536
        for label, accessor in dict(a['attributes'], indices=a['indices']).items():
            acc = doc['accessors'][accessor]
            if label == 'indices':
                data = faces.astype('<u2')
                acc['componentType'] = 5123
            else:
                data = arrays[label].astype('<f4')
                assert acc['componentType'] == 5126 and not acc.get('normalized')
            acc['count'] = len(data)
            if 'min' in acc:
                acc.update(min=data.min(0).tolist(), max=data.max(0).tolist())
            assert not acc.get('byteOffset') and acc['bufferView'] not in edits
            edits[acc['bufferView']] = data.tobytes()

    # The right edge of the old mould region also holds P-11b fittings.
    # Leave that strip, the duck seals and all lower hardware untouched.
    for dest, src, fill in [(18, 2, (128,128,255)), (19, 1, (255,150,0)), (20, 0, (42,42,42))]:
        sheet = base.chart(dest).copy()
        sheet.paste(fill, (0, 0, 1024, 1536))
        sheet.paste(grip.chart(src), (128, 128))
        png = io.BytesIO()
        sheet.save(png, 'PNG', optimize=True)
        edits[doc['images'][dest]['bufferView']] = png.getvalue()
    assert len(edits) == 27
    data = bytearray()
    for i, view in enumerate(doc['bufferViews']):
        chunk = edits.get(i, base.view(i))
        view.update(byteOffset=len(data), byteLength=len(chunk))
        data.extend(chunk)
        data.extend(bytes(-len(data) % 4))
    doc['buffers'][0]['byteLength'] = len(data)
    head = json.dumps(doc, separators=(',', ':'), allow_nan=False).encode()
    head += b' ' * (-len(head) % 4)
    return (struct.pack('<4sIII4s', b'glTF', 2, len(head)+len(data)+28, len(head), b'JSON') +
            head + struct.pack('<I4s', len(data), b'BIN\0') + data)


if __name__ == '__main__':
    target = HERE/BASE.name
    target.write_bytes(install(Input(BASE), Input(HERE/'b8_grip.glb')))
    print(target, target.stat().st_size, Input(target).hash)
