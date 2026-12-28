# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Owner-requested dual-seat Pass 3 review build. Never install or replace
the frozen performance datum. Run in Blender or the same host Python.
"""
from pathlib import Path
import sys,subprocess,json
from hashlib import sha256

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
sys.dont_write_bytecode=True
BASE='3781ebc0ecb48386d6fc1b0b4c5c137a75fe1e5bf12aefa3fc58ad86755e1cbd'


def build():
    import finish,layout,rail_ends_p3,rebalance,mesh_rows
    import restore_compass,restore_bow,restore_forward,restore_stock
    import station_rims,rail_sweeps,installed_hardware
    from compact import compact
    src=ROOT/'_renders/preserve/GPU-Baseline-250k'
    out=finish.OUT
    old=(src/'forge.glb').read_bytes()
    assert sha256(old).hexdigest()==BASE
    a=rail_ends_p3.expand(old)
    before=rebalance.count(a)
    assert before==249924
    stages={}
    audit={}
    def record(tag):
        nonlocal before
        finish.refresh(a)
        total=rebalance.count(a)
        stages[tag]=total-before
        before=total
        print(tag,total,flush=True)
    for module in (restore_compass,restore_bow,restore_forward):
        module.apply(a,finish.sheet,finish.repack)
        record(module.__name__)
    restore_stock.restore_aft(a)
    record('aft attachments and stiffeners')
    audit['changes']=restore_stock.recover(a)
    record('recovered castings')
    station_rims.apply(a)
    record('instruments and light sockets')
    rail_sweeps.apply(a)
    record('rail trims')
    audit['heads']=installed_hardware.heads(a)
    record('heads')
    installed_hardware.pull(a)
    record('pull eyes')
    installed_hardware.uprights(a)
    record('canopy posts')
    import instrument_returns
    instrument_returns.apply(a)
    record('compass rim, lead and collars')
    instrument_returns.rolled_lips(a)
    record('attitude retainer radii')
    instrument_returns.post_paint(a,finish.sheet)
    mesh_rows.apply(a,finish.sheet,finish.repack)
    record('share identical rows')
    assert set(a.sheets)=={21,22,23}
    a.doc['asset']['generator']='OCS F-5F F-2 | Pass 3 dual-seat detail'
    raw=compact(finish.finish(a,False))
    layout.verify(finish.approved(),raw,finish.sheet)
    new=layout.decode(raw)
    assert new.doc['nodes']==layout.decode(old).doc['nodes']
    assert before==rebalance.count(new)
    digest=sha256(raw).hexdigest()
    audit.update(baseline=BASE,sha256=digest,stages=stages,triangles=before,
                 headroom=400000-before,bytes=len(raw),
                 scripts={p.name:sha256(p.read_bytes()).hexdigest() for p in ROOT.glob('*.py')})
    (out/'dual.glb').write_bytes(raw)
    (out/'dual_sources.json').write_bytes(json.dumps(audit,indent=2).encode())
    print('Candidate',digest,len(raw),flush=True)


if __name__=='__main__':
    if 'bpy' in sys.modules:subprocess.run(['python','-B',__file__],check=True,cwd=ROOT)
    else:build()
