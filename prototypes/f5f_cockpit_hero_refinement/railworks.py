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
    station_rims.apply(a,lean=True)
    record('instruments and light sockets')
    import rail_finish,rail_fittings
    rail_finish.coat(a,finish.sheet)
    rail_sweeps.apply(a,formed=True)
    record('rail trims')
    audit['heads']=installed_hardware.heads(a,lean=True)
    record('heads')
    rail_fittings.eyes(a)
    record('pull eyes')
    installed_hardware.uprights(a)
    record('canopy posts')
    import instrument_returns
    for step in (instrument_returns.compass,instrument_returns.cable):
        step(a)
        finish.refresh(a)
    instrument_returns.sleeve(a,lean=True)
    record('compass rim, lead and collars')
    instrument_returns.rolled_lips(a,lean=True)
    record('attitude retainer radii')
    instrument_returns.post_paint(a,finish.sheet)
    prior=(out/'dual.glb').read_bytes()
    assert sha256(prior).hexdigest()=='44b1bd73690112f126bec97a868e8bacc12d1ee9032d4587a037bca4baca3b20'
    audit['prior']=sha256(prior).hexdigest()
    audit['recovered']=rebalance.count(layout.decode(prior))-before+stages['rail trims']-2706
    audit['savings']={'fasteners':36808-stages['heads'],'pull pins':3792-stages['pull eyes'],
                      'dial sections':29451-stages['instruments and light sockets'],
                      'collars':13526-stages['compass rim, lead and collars'],
                      'attitude sections':4608-stages['attitude retainer radii']}
    assert sum(audit['savings'].values())==audit['recovered']
    rail_fittings.flank(a)
    record('reinforcement panels')
    rail_fittings.frame(a)
    record('breaker mountings and bow feet')
    rail_fittings.sills(a)
    record('lower sill mouldings')
    rail_fittings.lugs(a)
    record('catch clevis returns')
    audit['reinvested']=before-375036+audit['recovered']
    print('Recovered',audit['recovered'],flush=True)
    mesh_rows.apply(a,finish.sheet,finish.repack)
    record('share identical rows')
    assert set(a.sheets)=={21,22,23}
    a.doc['asset']['generator']='OCS F-5F F-2 | Pass 3 cockpit rails and fittings'
    raw=compact(finish.finish(a,False))
    layout.verify(finish.approved(),raw,finish.sheet)
    new=layout.decode(raw)
    assert new.doc['nodes']==layout.decode(old).doc['nodes']
    assert before==rebalance.count(new)
    digest=sha256(raw).hexdigest()
    audit.update(baseline=BASE,sha256=digest,stages=stages,triangles=before,
                 headroom=400000-before,bytes=len(raw),
                 scripts={p.name:sha256(p.read_bytes()).hexdigest() for p in ROOT.glob('*.py')})
    (out/'railworks.glb').write_bytes(raw)
    (out/'railworks_sources.json').write_bytes(json.dumps(audit,indent=2).encode())
    print('Candidate',digest,len(raw),flush=True)


if __name__=='__main__':
    if 'bpy' in sys.modules:subprocess.run(['python','-B',__file__],check=True,cwd=ROOT)
    else:build()
