# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Additional F-5F artist preflight. A clean file-integrity run is not visual acceptance."""
import argparse
import json
from pathlib import Path

from verify_sections import HERE, digest

FAMILIES = {'throttles', 'arches', 'console_edges', 'canopies', 'seat_connections',
            'walls', 'contact', 'guards', 'sight', 'seats', 'trim', 'unprompted'}
SEATS = ('pilot', 'instructor')
OUT = HERE / '_renders' / 'pass2'


def read(path):
    return json.loads(path.read_bytes())


def hold_reasons(log, report, frames, current, images):
    if log['candidate_sha256'] != current or report['candidate_sha256'] != current:
        yield 'Stale surface review or survey'
        return
    families = log['families']
    if not FAMILIES <= families.keys():
        yield 'Missing inspection families'
    if sorted({i for row in families.values() for i in row['images']}) != list(range(1, 29)):
        yield 'The original 28 examples are not accounted for'
    reviewers = set()
    used = set()
    for key, family in families.items():
        for seat, name in enumerate(SEATS):
            entry = family.get(name, {})
            label = f'{name} {key}'
            if entry.get('defects') != 'accepted' or entry.get('art') != 'accepted':
                yield f"{label}  defects {entry.get('defects')}  art {entry.get('art')}"
                continue
            if not all(isinstance(entry.get(k), str) and entry[k].strip() for k in
                       ('reviewer', 'reference', 'construction', 'finish', 'neighbor_check')):
                yield f'{label} lacks independent observations'
            reviewers.add(entry.get('reviewer'))
            poses = set()
            for shot in entry.get('views', []):
                if shot not in images or shot not in frames or frames[shot]['seat'] != seat:
                    yield f'{label} invalid view {shot}'
                    continue
                poses.add(tuple(frames[shot]['eye_rfu_mm']))
                used.add(shot)
            if len(poses) < 2:
                yield f'{label} needs a second physical viewpoint'
    for shot in sorted(used):
        path = images[shot][0]
        if not path.is_file() or digest(path) != images[shot][1]:
            yield f'Unverified image {shot}'
    integration = log['integration']
    if (not integration.get('reviewer') or integration['reviewer'] in reviewers or
            integration.get('decision') != 'accepted' or not integration.get('observations') or
            integration.get('targets_sha256') != report['targets_sha256']):
        yield 'Independent integration review of the current targets is outstanding'
    for name in SEATS:
        missing = report['stations'][name]['bindings']['missing_close_targets']
        # An off-limits, buried or deliberately shared part needs a recorded
        # explanation. A reachable surface needs new shots in the view index.
        excluded = log['missing_close_views'].get(name, {})
        unresolved = []
        for node in missing:
            reason = excluded.get(node, {})
            if (reason.get('basis') not in ('not_player_visible', 'shared_geometry')
                    or not reason.get('evidence') or not reason.get('reviewer')
                    or reason['reviewer'] != integration.get('reviewer')):
                unresolved.append(node)
        if unresolved:
            yield f'{name}  {len(unresolved)} direct mesh bounds without close coverage or disposition'


def check(index_path, ledger_path):
    model = digest(HERE/'f5f_2seat.glb')
    report = read(OUT/'surface_summary.json')
    index = read(index_path)
    if (index['candidate_sha256'] != model or digest(index_path) != report['index_sha256'] or
            digest(OUT/'surface_targets.csv') != report['targets_sha256']):
        raise ValueError('Stale input. Run surface_audit.py on this export and view index first.')
    frames = dict(index['run']['frames'])
    hashes = dict(index['frames'])
    if 'oblique' in index:
        extra = index['oblique']
        for key, sha in extra['models'].items():
            if sha == model:
                more = extra['runs'][key]['frames']
                frames.update(more)
                hashes.update({name: extra['frames'][name] for name in more})
    images = {k: (HERE/'evidence'/index_path.stem.removesuffix('_review')/(k+'.png'), h)
              for k, h in hashes.items()}
    return list(hold_reasons(read(ledger_path), report, frames, model, images))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--index', type=Path, default=HERE/'detail_review.json')
    parser.add_argument('--ledger', type=Path, default=HERE/'surface_review.json')
    args = parser.parse_args()
    reasons = check(args.index, args.ledger)
    if reasons:
        print('HOLD  Do not issue a cockpit review packet.', *reasons, sep='\n')
        raise SystemExit(1)
    print('Surface review records complete. Check all other gates and owner approval separately.')
