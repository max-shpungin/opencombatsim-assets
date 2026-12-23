# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Protect a checked build from accidental regeneration."""
from paths9 import *
def lock(tag,second):
    root=work(tag)
    check=load(root/'identity.json')
    assert check['repeat']==second
    assert load(root/'build.json')['files']==load(work(second)/'build.json')['files']
    assert load(root/'inner.json')=={} and load(root/'joints.json')
    fit=load(root/'fit.json')
    assert not any(fit[k]['hits'] for k in ('bow','vane','trunks')) and not fit['trunks']['rotor_hits']
    f=root/'freeze.json'
    data=dict(stage='source review',sha256={n:digest(root/n) for n in NEW},rebuild=second,
              inputs={n:digest(HERE/n) for n in ['forge.py','paths9.py','trunks.py','lacquer.py','trim.py','fixed.py']})
    assert data['sha256']=={n:x['sha256'] for n,x in check['files'].items()}
    if not f.exists():dump(f,data)
    assert load(f)==data
if __name__=='__main__':lock(*sys.argv[1:])
