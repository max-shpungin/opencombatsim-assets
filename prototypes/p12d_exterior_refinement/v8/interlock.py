# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check admitted and inhibited hook requests, then prove unchanged delivery clips."""
from math import degrees
from pathlib import Path
import sys

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import reader


def run():
    from shutil import copy2
    original=reader.OUT
    source=original/('aircraft-repeat' if '--repeat' in sys.argv else 'aircraft-source')
    work=original/('interlock-repeat' if '--repeat' in sys.argv else 'interlock-source')
    work.mkdir(exist_ok=True)
    if not (work/'F5E.glb').exists():copy2(source/'F5E.glb',work/'F5E.glb')
    assert reader.digest(source/'F5E.glb')==reader.digest(work/'F5E.glb')
    reader.OUT=work
    import motion,taxi
    from events import gear,ARRIVAL,HIKED,selector_down
    from hook_action import hook
    from fit import Assembly
    import json
    from dataclasses import replace
    a=Assembly()
    assert a.laws['Hook_arm']['requires']=='gear_lever_down'
    assert 'GroundSafety_Hook' in a.rest and not any(n.startswith('Gauge_') for n in a.rest)
    selector={}
    for t,down in ((14.99,True),(15.,False),(16.,False),(26.,False),(33.99,False),
                   (34.,True),(35.,True),(74.99,True),(75.,False),(77.,False),
                   (84.99,False),(85.,True),(98.,True),(108.35,True)):
        case=replace(ARRIVAL,press=t)
        g=gear(t)
        assert selector_down(t)==down and case.admitted()==down
        assert not case.admitted(safety_pin=True)
        selector[t]=dict(lever_down=down,legs_folded=g.folds,admitted=case.admitted())
    assert not any(selector[16.]['legs_folded'].values()) and not selector[16.]['admitted']
    assert all(selector[35.]['legs_folded'].values()) and selector[35.]['admitted']
    results=[]
    for cycle in (ARRIVAL,HIKED):
        assert cycle.admitted() and selector_down(cycle.press)
        times={i/120 for i in range(round((cycle.press-.1)*120),round((cycle.locked+.1)*120)+1)}
        times.update([cycle.press,cycle.withdrawn,cycle.drop,cycle.reset,cycle.seated,cycle.engage,cycle.locked])
        for lever,pin in [(True,False),(False,False),(True,True),(False,True)]:
            inputs=dict(lever_down=lever,safety_pin=pin)
            permitted=lever and not pin
            assert cycle.admitted(**inputs)==permitted
            rows=[]
            for t in sorted(times):
                g=gear(t,**inputs)
                assert not any(g.folds.values())
                p=motion.gear_pose(a,g)
                h=hook(a,t,p,**inputs)
                arm=degrees(h['Hook_arm'].to_quaternion().angle)
                bolt=(h['Hook_latch'].translation-a.rest['Hook_latch'].translation).length*1000
                if not permitted:
                    assert arm==0 and bolt==0
                    assert g.hike==(1. if cycle==HIKED else 0.)
                else:
                    assert g.hike==gear(t).hike
                    if arm>.01:assert bolt>101.999
                    if t<=cycle.drop or t>=cycle.seated:assert arm<.01
                rows.append((arm,bolt,g.hike))
            peak=[max(q) for q in zip(*rows)]
            if permitted:
                assert 34<peak[0]<37 and abs(peak[1]-102)<1.e-4 and rows[-1]==(0.,0.,0.)
                if cycle==HIKED:
                    assert gear(cycle.press).hike==1 and 0.<gear(109.).hike<1 and gear(110.45).hike==0.
            results.append(dict(command=cycle.press,**inputs,admitted=permitted,samples=len(rows),
                                maximum_angle_deg=peak[0],maximum_bolt_mm=peak[1],final_hike=rows[-1][2]))
    # Re-evaluate every key through the normal generator in this fresh
    # output directory. Never overwrite a delivery or inspection file.
    motion.build()
    taxi.build()
    hashes={}
    for key in (reader.PARK,reader.MOVE,taxi.TURN):
        hashes[key]=reader.digest(work/key)
        assert hashes[key]==reader.digest(source/key)==reader.digest(original/key),key
    report=dict(build=a.sha,delivery=hashes,selector=selector,cases=results,
        explanation='Selector sampled at button press. Ground pin is an independent mechanical restraint. '
            'The simulated inhibition isolates this circuit and leaves other commands alone. '
            'The two admitted events are on the exported timeline. Refused inputs are bench tests only.')
    (work/'interlock.json').write_text(json.dumps(report,indent=2))
    print('INTERLOCK',len(selector),sum(r['samples'] for r in results),hashes)


if __name__=='__main__':run()
