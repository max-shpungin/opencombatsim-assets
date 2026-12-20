"""Stress the delivered geometry with a vertical neck offset and paired eye motion.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from math import radians
from pathlib import Path
import re
import subprocess
import sys

from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
from verify_eyes import DATUM, IPDS, NECK, SPAN, X, Y, Z, cases, clipped, scene


def evaluate(raw, scenarios=((0, 0), (45, 0), (75, 0), (90, 0), (90, 15))):
    """Change one lever dimension at a time with no camera correction or clamping."""
    tree, _, _, _, tri, owners, _ = scene(raw)
    report = dict(sha256=sha256(raw).hexdigest(), cases={}, angular_slope=SPAN,
                  frame='Blender xyz, mm. Pole is behind and below the eye midpoint.')
    for height, lean in scenarios:
        for seat, datum in enumerate(DATUM):
            counts, surfaces, crossed, split, detail = Counter(), Counter(), [], Counter(), {}
            boundary = []
            minimum, nearest = 1000., None
            for radius in NECK:
                for ipd in IPDS:
                    for group, yaw, pitch, roll, shift in cases():
                        if group not in ('turn', 'tilt', 'lean', 'shoulder'):
                            continue
                        f = (Matrix.Rotation(radians(-yaw), 3, 'Z') @
                             Matrix.Rotation(radians(pitch), 3, 'X') @
                             Matrix.Rotation(radians(roll), 3, 'Y'))
                        right, forward, up = [f @ a for a in (X, Y, Z)]
                        # Reuse every original orientation and translation.
                        # The final separate sensitivity trial also moves the
                        # torso forward by 15 mm in the combined tilt set.
                        mid = datum + Vector(shift) + radius*(forward-Y) + height*(up-Z)
                        if group == 'tilt':
                            mid += lean*Y
                        pair = []
                        for sign in (-1, 1):
                            pose = [group, radius, ipd, yaw, pitch, roll, shift, sign]
                            counts['eyes'] += 1
                            eye = mid + right*(sign*ipd/2)
                            ray = eye-datum
                            pt, _, i, dist = tree.ray_cast(datum, ray, ray.length)
                            if i is not None:
                                counts['crossed'] += 1
                                crossed.append(dict(pose=pose, object=owners[i],
                                                    eye_mm=list(eye), hit_mm=list(pt),
                                                    past_first_contact_mm=ray.length-dist))
                                surfaces['crossed/' + owners[i]] += 1
                                pair.append(0)
                                continue
                            _, _, i, distance = tree.find_nearest(eye)
                            if distance < minimum:
                                minimum = distance
                                nearest = dict(pose=pose, object=owners[i], eye_mm=list(eye))
                            state = 41
                            for near in (3, 40):
                                # Traversal order can change after packing. Use the
                                # closest clipped depth across every overlapping face.
                                v = clipped(tree, tri, owners, eye, right, up, forward, near, distance,closest=True)
                                if v is not None:
                                    state = min(state, near)
                                    counts[f'clip_{near}'] += 1
                                    surfaces[f'{near}/'+v[1]] += 1
                                    detail.setdefault(f'clip_{near}', dict(pose=pose, first=v[1]))
                                    # Preserve the exact eye and first clipped
                                    # surface so isolated outliers remain
                                    # reproducible at either near setting.
                                    boundary.append(dict(near_mm=near,pose=pose,eye_mm=list(eye),
                                                         object=v[1],first_sample_mm=v[0]))
                            pair.append(state)
                        for near in (0, 3, 40):
                            if (pair[0] <= near) != (pair[1] <= near):
                                split[f'one_eye_{near}'] += 1
            row = dict(height_mm=height, tilt_extra_forward_mm=lean, seat=seat,
                       counts={k:counts[k] for k in ('eyes','crossed','clip_3','clip_40')},
                       asymmetric=dict(split), min_clear_eye_mm=minimum, nearest=nearest,
                       first_clip=detail, by_surface=surfaces, crossings=crossed,
                       near_clips=boundary)
            assert len(boundary)==counts['clip_3']+counts['clip_40']
            report['cases'][f'{seat}/{height}/{lean}'] = row
            print(seat, height, lean, row['counts'], dict(split), round(minimum, 4), flush=True)
            assert counts['eyes']==4188
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    revision = args.revision
    path = HERE / 'f5f_2seat.glb'
    if revision:
        assert re.fullmatch('[a-f0-9]{7,40}', revision)
        base = HERE.parents[1]
        raw = subprocess.check_output(['git', 'show', f'{revision}:{path.relative_to(base).as_posix()}'],
                                      cwd=base)
    else:
        raw = path.read_bytes()
    data = evaluate(raw)
    out = HERE / '_renders' / ('neck_'+revision+'.json' if revision else 'neck.json')
    out.write_text(json.dumps(data, indent=2)+'\n', encoding='utf8')
    if not revision:
        for row in data['cases'].values():
            # Include both vertical-offset extremes, with zero added lean.
            assert row['counts']['crossed'] == row['counts']['clip_3'] == 0, row['nearest']


if __name__ == '__main__':
    main()
