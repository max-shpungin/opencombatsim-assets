# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Pass 3. Reproduce from the exact approved canopy cranks build."""
import sys,subprocess,json
from pathlib import Path
from hashlib import sha256
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
sys.dont_write_bytecode=True


def build():
    import finish,layout,rebalance,mesh_rows,rail_ends_p3
    from compact import compact
    import wall_enamel as fit
    out=finish.OUT
    base=(out/'wells.glb').read_bytes()
    previous=sha256(base).hexdigest()
    assert previous=='2e87f64c6ea5728109b0fb64cce4d186c68e8b22c265035f8538104816e7308b'
    a=rail_ends_p3.expand(base)
    n=rebalance.count(a)
    assert n==399996
    a.sheets={}
    fit.flat(a,finish.sheet,finish.refresh)
    cost={'left_liner':rebalance.count(a)-n}
    n=rebalance.count(a)
    remap=fit.unfold(a,finish.refresh)
    fit.wall_maps(a,finish.sheet)
    fit.shell(a,finish.sheet)
    mesh_rows.apply(a,finish.sheet,finish.repack)
    finish.refresh(a)
    raw=compact(finish.finish(a,False))
    layout.verify(finish.approved(),raw,finish.sheet)
    new=layout.decode(raw)
    assert new.doc['nodes']==layout.decode(base).doc['nodes']
    assert n==rebalance.count(new)<=400000 and len(raw)<=20971520
    audit=dict(prior=previous,sha256=sha256(raw).hexdigest(),stages=cost,triangles=n,
               remapped_faces=remap,headroom=400000-n,bytes=len(raw),scripts={p.name:sha256(p.read_bytes()).hexdigest()
               for p in root.glob('*.py')})
    (out/'enamel.glb').write_bytes(raw)
    (out/'enamel_sources.json').write_bytes(json.dumps(audit,indent=2).encode())
    print(audit['sha256'],cost,n,len(raw),flush=True)


if __name__=='__main__':
    if 'bpy' in sys.modules:subprocess.run(['python','-B',__file__],check=True,cwd=root)
    else:build()
