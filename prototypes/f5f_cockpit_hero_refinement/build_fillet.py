# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Pass 3. Reproduce from the wall and paint build."""
import sys,subprocess,json
from pathlib import Path
from hashlib import sha256
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
sys.dont_write_bytecode=True


def build():
    import finish,layout,rebalance,rail_ends_p3
    from compact import compact
    import rail_fillet as fit
    out=finish.OUT
    base=(out/'enamel.glb').read_bytes()
    previous=sha256(base).hexdigest()
    assert previous=='d9571b9bd5097a26f4d33a7517503c2d57e9973161f03a7b6e1421f56b4825bf'
    a=rail_ends_p3.expand(base)
    n=rebalance.count(a)
    assert n==399616
    a.sheets={}
    cost={}
    for op in (fit.moving,fit.acrylic,fit.gasket,fit.bedding,fit.backseams):
        op(a)
        finish.refresh(a)
        cost[op.__name__]=rebalance.count(a)-n
        n=rebalance.count(a)
        print(op.__name__,n,cost[op.__name__],flush=True)
    raw=compact(finish.finish(a,False))
    layout.verify(finish.approved(),raw,finish.sheet)
    new=layout.decode(raw)
    assert new.doc['nodes']==layout.decode(base).doc['nodes']
    assert n==rebalance.count(new)<=400000 and len(raw)<=20971520
    audit=dict(prior=previous,sha256=sha256(raw).hexdigest(),stages=cost,triangles=n,
               headroom=400000-n,bytes=len(raw),scripts={p.name:sha256(p.read_bytes()).hexdigest()
               for p in root.glob('*.py')})
    (out/'fillet.glb').write_bytes(raw)
    (out/'fillet_sources.json').write_bytes(json.dumps(audit,indent=2).encode())
    print(audit['sha256'],cost,n,len(raw),flush=True)


if __name__=='__main__':
    if 'bpy' in sys.modules:subprocess.run(['python','-B',__file__],check=True,cwd=root)
    else:build()
