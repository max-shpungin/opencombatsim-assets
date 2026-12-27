# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Flag shading normals that oppose an exported triangle. Read-only GLB check.

Uses mesh-local glTF coordinates in
metres, before pose or skinning. Reports each mesh once, irrespective of
how many instances use it. Investigate exposed faces in editor views.
Hidden caps, deliberate smoothing and small bevels need interpretation.
A clear result does not establish correct absolute winding or fit.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'proto'))
from rigid_skin import _rows
from verify_exterior import parse_glb


def inspect(path):
    doc, blob = parse_glb(path)
    counts = Counter(triangles=0, degenerate=0, non_unit_corners=0, opposed_corner=0, nonpositive_mean=0)
    flags = []
    for mi, mesh in enumerate(doc['meshes']):
        for pi, prim in enumerate(mesh['primitives']):
            if prim.get('mode', 4) != 4 or prim.get('targets'):
                raise ValueError('Only undeformed GLB triangle lists are supported')
            a = prim['attributes']
            def read(name):
                _, rows = _rows(doc, blob, a[name], 'VEC3', (5126,))
                values = np.asarray(list(rows))
                if not np.isfinite(values).all():
                    raise ValueError('Nonfinite ' + name)
                return values
            p = read('POSITION')
            n = read('NORMAL')
            if len(p) != len(n):
                raise ValueError('Unmatched positions and normals')
            lengths = np.linalg.norm(n, axis=1)
            n = n / np.maximum(lengths[:, None], 1e-16)
            if 'indices' in prim:
                _, rows = _rows(doc, blob, prim['indices'], 'SCALAR', (5121, 5123, 5125))
                ix = np.asarray(list(rows)).reshape(-1, 3)
            else:
                ix = np.arange(len(p)).reshape(-1, 3)
            tri = p[ix]
            face = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
            double_area = np.linalg.norm(face, axis=1)
            cos = (face[:, None, :] * n[ix]).sum(axis=2) / np.maximum(double_area[:, None], 1e-16)
            # Ignore numerical jitter at right angles. Record even a
            # single opposing corner so averaging cannot hide a hard turn.
            non_unit = np.abs(lengths[ix]-1.) > .001
            flat = double_area < 1e-10
            bad = cos.min(axis=1) < -.001
            mean = cos.mean(axis=1) <= 0.
            counts.update(triangles=len(ix), degenerate=int(flat.sum()),
                          non_unit_corners=int(non_unit.sum()), opposed_corner=int(bad.sum()), nonpositive_mean=int(mean.sum()))
            for j in np.flatnonzero(flat | bad | mean | non_unit.any(axis=1)):
                flags.append(dict(mesh=mi, name=mesh.get('name'), primitive=pi, triangle=int(j),
                                  center_m=tri[j].mean(axis=0).round(7).tolist(),
                                  area_mm2=round(float(double_area[j])*500000, 4),
                                  normal_lengths=lengths[ix[j]].round(6).tolist(),
                                  vertex_cosines=cos[j].round(6).tolist()))
    if not counts['triangles']:
        raise ValueError('Empty candidate')
    return dict(glb_sha256=sha256(path.read_bytes()).hexdigest(), counts=dict(counts), flags=flags)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('glb', type=Path)
    report = inspect(parser.parse_args().glb)
    print(json.dumps(report, indent=2))
    raise SystemExit(int(bool(report['flags'])))
