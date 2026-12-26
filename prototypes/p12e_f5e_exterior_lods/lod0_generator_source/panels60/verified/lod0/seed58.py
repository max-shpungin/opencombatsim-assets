# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""P-12e. Repeat the protected reduced export before making a separate ventral study."""
from data49 import *
import shutil
baseline=task/'_renders/l0r6d'
archive=baseline/'review-72fbe1625439-d02b0e50db'
original='72fbe1625439a86495224fc50aab411276c55f8c95111b888fb74c12c5255a23'
reg='785d2b53c4c719a597cb40776fff938c85f4b66a0f37c7bb4bd47d47f3ba5f6e'
assets={'blind.json':'93d433dde55729f35afb02976b55d00b4c2cd63eab9c89ee558c753d04796362',
'pad-space57.npz':'70a7abeaf08b63d7bcdf2886b92a86736d9fa563b99a47d026444b96f6ca11fb',
'optical-space.npz':'55a2ecd662a7142aaa0302fd7189f8357f62c76165899cba10d48718ada6627f',
'packed.json':'da9c00116233f7e73b1eae737e0d945aa0354f6e598e76b5f1b4b14e7bc603f5',
'stamp57.npz':'f53b58d789b5a73aa0545dd7b89214c1711c1b633e0476c2545168178c367abf'}
def require():
    assert sys.flags.optimize==0 and Path.cwd()==root
    assert task/'_renders/l0r7' in here.parents and not (here.parent/'snapshot.json').exists()
    check()
    assert digest(archive/'snapshot.json')==reg
    record=load(archive/'snapshot.json')
    assert digest(archive/'evidence/repeat.json')==record['files']['evidence/repeat.json']
    spec=load(archive/'evidence/repeat.json')
    assert len(spec['formed'])==368 and len(spec['source'])==138
    return spec
def build(source='refined'):
    import build49
    src=baseline/source/'lod0'
    data=require()
    assert not (scratch/'identities.json').exists(), 'Choose a fresh working folder'
    for n,h in data['source'].items():assert digest(here/n)==digest(src/n)==h,n
    def duplicate(p,h):
        assert digest(src/p)==h,p
        dest=here/p
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(src/p,dest)
        assert digest(dest)==h
    for cat in ['formed','decoded','export']:
        for p,h in data[cat].items():
            if cat!='export' or p.endswith(('.ktx2','.toml')):duplicate(p,h)
    duplicate('temp/Gauges.glb',data['extras']['temp/Gauges.glb'])
    for n,h in assets.items():duplicate('temp/'+n,h)
    build49.build()
    for p,h in data['export'].items():assert digest(here/p)==h,p
    assert load(scratch/'identities.json')==load(archive/'identities.json')
    print('Replayed protected export. All 24 products match',source)
if __name__=='__main__':build(*sys.argv[1:])
