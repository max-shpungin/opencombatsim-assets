# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Direct mesh sections of the v8 restraint and contact at three attitudes."""
import json
import math
from pathlib import Path
import sys
from mathutils import Matrix,Vector
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'underside')]
from fit import Assembly,Contacts,OUT
from events import gear
from suspension import gear_pose
from hook_action import hook,law,contact_limit


def check(a,quick=False):
    fixed='Fittings_Hook'
    pin='GroundSafety_Hook'
    arm='Hook_arm'
    latch='Hook_latch'
    c=Contacts(a)
    for name in (fixed,arm,latch,'Airframe','Fittings_StarterDoor'):
        c.pair(pin,name,0,{},a.fixed)
    # Separate positive retention check. With the pin fitted the bolt
    # cannot withdraw, and with the bolt home the arm cannot leave.
    moving=a.rest[latch]@Matrix.Translation((.010,0,0))
    blocked_bolt=a.tree(pin).overlap(a.tree(latch,{latch:moving}))
    blocked_arm=a.tree(latch).overlap(a.tree(arm,{arm:a.rotate(arm,.175)}))
    sample=[39.45,39.59,39.70,39.76,39.81,39.96,40.15,40.23,40.35,40.59,
        40.84,41.33,41.69,42.,43.12,44.2,44.4,45.,46.4,46.6,46.9,108.35,
        108.6,109.1,109.24,109.65,110.25,110.45,113.85,115.9]
    poses={}
    dates=set(sample)
    if not quick:
        for start,stop in [(39.4,47),(108.3,116.5)]:
            dates.update(i/120 for i in range(round(start*120),round(stop*120)+1))
    minimum=10
    max_follow=0
    unique=set()
    stable={n:a.tree(n) for n in (fixed,'Airframe','Fittings_StarterDoor','Fittings')}
    h=Vector((0,0,1))
    for t in sorted(dates):
        g=gear(t)
        p=gear_pose(a,g)
        assert not any(g.folds.values())
        p.update(hook(a,t,p))
        angle=p[arm].to_quaternion().angle
        row=a.world(arm,p)[2]
        if not hasattr(a,'shoe'): contact_limit(a,p)
        gap=float((row[0]*a.shoe[0]+row[1]*a.shoe[1]+row[2]*a.shoe[2]).min()+row[3])
        travel=p[latch].translation.x-a.rest[latch].translation.x
        if gap is not None:
            minimum=min(minimum,gap)
            if (40.6<t<44.2 or 109.52<t<113.85):
                max_follow=max(max_follow,abs(gap))
        if t in sample:
            poses[t]=dict(arm_deg=math.degrees(angle),bolt_mm=travel*1000,
                          runway_gap_mm=gap*1000 if gap!=None else None,hike=g.hike)
        if (angle,travel) in unique:continue
        unique.add((angle,travel))
        p.pop('F5E_1986')
        trees=dict(stable)
        for n in (arm,latch):
            for k in stable:c.pair(n,k,t,p,trees)
        c.pair(arm,latch,t,p,trees)
    # Contact gauge for each stance even though dehike is automatic.
    stances={}
    for t in (0,12.5,40.59,40.84,41.69,42):
        p=gear_pose(a,gear(t))
        deg=math.degrees(contact_limit(a,p,0))
        p[arm]=a.rotate(arm,deg)
        matrix=a.world(arm,p)
        stances[t]=dict(angle=deg,height=min((matrix@v).z for v in a.geom[arm][0]))
    result=dict(sha256=a.sha,samples=len(dates),poses=poses,contacts=c.hits,
        comparisons=c.count,positive_retention=bool(blocked_arm),pin_inhibits=bool(blocked_bolt),
        min_gap_m=minimum,max_contact_m=max_follow,stance_limit=stances)
    print('CHECK',len(dates),c.count,minimum,max_follow,bool(blocked_arm),bool(blocked_bolt),stances)
    for n,r in sorted(c.hits.items()): print(n,r)
    (OUT/'restraint.json').write_text(json.dumps(result,indent=2))


if __name__=='__main__':
    check(Assembly(),'--quick' in sys.argv)
