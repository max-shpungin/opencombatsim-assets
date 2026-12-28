# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check the historical signals against the current production comparison, in memory."""
from pathlib import Path
import sys, json, hashlib
from PIL import Image

root=Path(__file__).resolve().parents[1]
d=root/'evidence/p4controls'
repo=root.parents[1]
sys.path.insert(0,str(repo.parent/'ocs-assets/tools/proto'))
import finish_task as f, reference_scan as m

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def run():
    source=json.loads((d/'reference_diagnostic.json').read_bytes())
    assert sha((root/'f5f_2seat.glb').read_bytes())==source['candidate']
    results=[]
    # The old comparison stopped at the first hit per image. The full scan
    # found another region in a known screenshot after its first hit cleared.
    signals=list(source['signals'])
    panel=next(x for x in signals if x['files'][0].endswith('/owner12_bench_reach0.png'))
    door=next(x for x in signals if x['reference'].endswith('airlock_blast_door.jpg'))
    signals.append(dict(panel,**{k:door[k] for k in ('reference','reference_sha256','reference_dhash')},
                        region='grid_2x2[0,1]',region_dhash='f0f1f1f1f1f1f1f1',distance=3))
    for pair in signals:
        study=pair['reference']
        path=repo/'reference_docs/visual_refs'/study
        raw=path.read_bytes()
        assert sha(raw)==pair['reference_sha256']
        with Image.open(path) as image:
            thumb=m.sample(image)
        with Image.open(repo/pair['files'][0]) as im:
            probe=dict([('full',im),*f._iter_contact_sheet_subregions(im)])[pair['region']]
            assert f.compute_dhash_and_luma_std(probe)[0]==pair['region_dhash']
        refs=[(study,int(pair['reference_dhash'],16),thumb)]
        data=(repo/pair['files'][0]).read_bytes()
        assert all(sha((repo/p).read_bytes())==pair['sha256'] for p in pair['files'])
        # Positive controls use the source bytes in memory only. Test the visual
        # comparison independently as well as with the exact SHA-256 table.
        exact=f._scan_reference_blob(sha(raw),raw,({sha(raw):study},refs))
        copy=f._scan_reference_blob(sha(raw),raw,({},refs))
        unrelated=f._scan_reference_blob(sha(data),data,({sha(raw):study},refs))
        assert 'verbatim' in exact and 'perceptually' in copy and not unrelated, pair['sha256']
        results.append(dict(screenshot=pair['sha256'],region=pair['region'],reference=pair['reference_sha256'],
                            blocked_exact=True,blocked_visual_only=True,blocked_screenshot=False))
    report=dict(candidate=source['candidate'],source=sha((d/'reference_diagnostic.json').read_bytes()),
                original_finisher=source['tool'],finisher=sha(Path(f.__file__).read_bytes()),
                comparison=sha(Path(m.__file__).read_bytes()),pair_tests=results)
    requested=(json.dumps(report,indent=2)+'\n').encode()
    target=d/'reference_final.json'
    if '--record' in sys.argv:
        if target.exists():
            assert target.read_bytes()==requested, 'Keep historical records unchanged'
        else:
            target.write_bytes(requested)
    print('Verified',len(results),'unique pairs and',sum(len(x['files']) for x in source['signals']),'paths')

if __name__=='__main__':
    run()
