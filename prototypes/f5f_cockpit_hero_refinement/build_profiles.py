# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Pass 3. Reproduce from the exact delivered rail build."""
import sys,subprocess,json
from pathlib import Path
from hashlib import sha256
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
sys.dont_write_bytecode=True


def build():
    import finish,layout,rebalance,mesh_rows,rail_ends_p3
    from compact import compact
    import formed_fittings as fit,return_fillet
    out=finish.OUT
    base=(out/'railworks.glb').read_bytes()
    previous=sha256(base).hexdigest()
    assert previous=='6432bae945ae93bcb88a33635b1e2d0a1ad5d09ff3fb75344cfa6e2c31a9d8b3'
    a=rail_ends_p3.expand(base)
    n=rebalance.count(a)
    assert n==368204
    cost={}
    for method in (fit.liner,fit.handhold,fit.flange,fit.strip_land,fit.bearings,return_fillet.boot_fillet):
        method(a)
        finish.refresh(a)
        result=rebalance.count(a)
        cost[method.__name__]=result-n
        n=result
    mesh_rows.apply(a,finish.sheet,finish.repack)
    finish.refresh(a)
    raw=compact(a.encode())
    layout.verify(finish.approved(),raw,finish.sheet)
    new=layout.decode(raw)
    assert new.doc['nodes']==layout.decode(base).doc['nodes']
    assert n==rebalance.count(new)<=400000 and len(raw)<=20971520
    audit=dict(prior=previous,sha256=sha256(raw).hexdigest(),stages=cost,triangles=n,
               headroom=400000-n,bytes=len(raw),scripts={p.name:sha256(p.read_bytes()).hexdigest()
               for p in root.glob('*.py')})
    (out/'profile.glb').write_bytes(raw)
    (out/'profile_sources.json').write_bytes(json.dumps(audit,indent=2).encode())
    print(audit['sha256'],cost,n,len(raw),flush=True)


if __name__=='__main__':
    if 'bpy' in sys.modules:subprocess.run(['python','-B',__file__],check=True,cwd=root)
    else:build()
