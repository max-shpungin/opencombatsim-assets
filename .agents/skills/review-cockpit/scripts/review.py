# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read-only OCS cockpit inventory and review history. Python 3.11+."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
QUALITY = ROOT.parents[2] / 'tools' / 'asset_quality'


def fingerprint():
    h = sha256()
    for name in ('SKILL.md', 'references/defects.md', 'scripts/review.py'):
        h.update(name.encode() + b'\0' + (ROOT / name).read_bytes().replace(b'\r\n', b'\n'))
    for name in ('defect.schema.json', 'defect_log.py'):
        h.update(name.encode() + b'\0' + (QUALITY / name).read_bytes().replace(b'\r\n', b'\n'))
    return h.hexdigest()[:16]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def history(path):
    """Use the joint aircraft validator. Keep first detection and latest disposition distinct."""
    if not path.is_file():
        return {'logged_cases': 0, 'status': 'unverified', 'note': 'No defect history available'}
    if not (QUALITY / 'defect_log.py').is_file():
        raise ValueError('Run from the project skill alongside tools/asset_quality/defect_log.py')
    sys.path.insert(0, str(QUALITY))
    import defect_log
    events = defect_log.read_log(path)
    summary = defect_log.summarize(events)
    by_family = defaultdict(Counter)
    for rows in defect_log.histories(events).values():
        family = by_family[rows[0]['family']]
        family['first_' + rows[0]['first_detector']] += 1
        family[rows[-1]['state']] += 1
    return {'logged_cases': summary['cases'], 'by_family': by_family,
            'unresolved': [case['case_id'] for case in summary['active']],
            'recurring_families': sorted(summary['recurring_families']),
            'maintenance_signals': sorted({e['case_id'] for e in summary['signals']})}


def inventory(folder):
    manifest = tomllib.loads((folder / 'asset_manifest.toml').read_text(encoding='utf-8-sig'))
    if manifest.get('asset_class') != 'cockpit':
        raise ValueError('Expected a cockpit manifest')
    path = (folder / manifest['primary_file']).resolve()
    if not path.is_relative_to(folder) or path.suffix.lower() != '.glb':
        raise ValueError('Expected a task-local cockpit GLB')
    data = path.read_bytes()
    magic, version, size, length, chunk = struct.unpack_from('<4sIII4s', data)
    if (magic, version, size, chunk) != (b'glTF', 2, len(data), b'JSON') or length > size-20:
        raise ValueError('Malformed GLB header')
    doc = json.loads(data[20:20+length])
    flags = defaultdict(list)
    counts = Counter()
    for node in doc['nodes']:
        if 'mesh' not in node:
            continue
        for p in doc['meshes'][node['mesh']]['primitives']:
            counts['primitives'] += 1
            mode = p.get('mode', 4)
            if mode != 4:
                raise ValueError('Triangle list inventory required')
            accessor = p['indices'] if 'indices' in p else p['attributes']['POSITION']
            count = doc['accessors'][accessor]['count']
            if count % 3:
                raise ValueError('Incomplete triangle')
            counts['triangles'] += count // 3
            mat = doc['materials'][p['material']] if 'material' in p else {}
            name = mat.get('name', '(default)')
            if mat.get('alphaMode', 'OPAQUE') != 'BLEND':
                texture = mat.get('pbrMetallicRoughness', {}).get('baseColorTexture')
                if texture is None:
                    flags['no_base_map'].append(name)
                else:
                    transform = texture.get('extensions', {}).get('KHR_texture_transform', {})
                    channel = transform.get('texCoord', texture.get('texCoord', 0))
                    if f'TEXCOORD_{channel}' not in p['attributes']:
                        flags['check_uv_channel'].append(name)
                if mat.get('doubleSided'):
                    flags['opaque_two_sided'].append(name)
    counts.update(materials=len(doc.get('materials', [])), bytes=len(data))
    return {'model': path.name, 'sha256': sha256(data).hexdigest(),
            'seats': manifest.get('seat_count'), 'instance_counts': counts,
            'review_signals': {k: dict(Counter(v)) for k, v in flags.items()}}


def survey(folder, index, model):
    index = (folder / (index or 'detail_review.json')).resolve()
    if not index.is_relative_to(folder):
        raise ValueError('View index must be in the task directory')
    scratch = folder / '_renders' / 'pass2'
    path, targets = scratch / 'surface_summary.json', scratch / 'surface_targets.csv'
    if not path.exists():
        return {'status': 'unverified', 'reason': 'No compatible surface survey'}
    data = json.loads(path.read_bytes())
    if (data['candidate_sha256'] != model or not index.is_file() or
            digest(index) != data['index_sha256'] or
            json.loads(index.read_bytes())['candidate_sha256'] != model or not targets.is_file() or
            digest(targets) != data['targets_sha256']):
        raise ValueError('Stale or incomplete survey. Recompute on this candidate and frame index.')
    counts = Counter()
    with targets.open(encoding='utf8', newline='') as handle:
        for row in csv.DictReader(handle):
            counts[row['risk']] += 1
    seats = {}
    for seat, record in data['stations'].items():
        b = record['bindings']
        seats[seat] = {'cameras': record['unique_cameras'], 'mesh_nodes': b['mesh_nodes'],
                       'outside_500mm': b['outside_500mm'], 'outside_all': b['outside_all']}
    return {'status': 'matched', 'stations': seats, 'target_rows_by_signal': counts}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('task', type=Path)
    cli.add_argument('--index', type=Path, help='Task-relative index, default detail_review.json')
    cli.add_argument('--history-only', action='store_true')
    args = cli.parse_args()
    folder = args.task.resolve(strict=True)
    result = {'skill': fingerprint(), 'history': history(folder/'defects.jsonl')}
    if not args.history_only:
        result['asset'] = inventory(folder)
        result['survey'] = survey(folder, args.index,
                                  result['asset']['sha256'])
    result['verdict'] = 'Evidence inventory only. Run the task gates and independent visual review.'
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, IndexError, struct.error) as exc:
        raise SystemExit(f'Unverified cockpit evidence: {exc}') from exc
