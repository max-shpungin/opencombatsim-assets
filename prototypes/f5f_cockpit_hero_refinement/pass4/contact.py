# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Pass 4. Compare heel inserts at matched positions with and without directional shadows."""
import os,sys
from pathlib import Path
from hashlib import sha256
here=Path(__file__).resolve()
p=here.parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(p))
if not os.environ.get('OCS_HERO_PASS'):
    sys.argv+=['--study','--sample']
import pass3 as view
view.__file__=str(here)
import json,math
view.PREFIX='heeltest_'
controls=os.getenv('OCS_HEEL_GUARD')=='controls'
clean=os.getenv('OCS_HEEL_GUARD')=='clean'
repeat=controls or clean or os.getenv('OCS_HEEL_GUARD')=='u'
series='evidence/p4controls' if controls else 'evidence/p4satin' if clean else 'evidence/p4fix'
view.GLB=p/'f5f_2seat.glb' if controls else view.OUT/('clean.glb' if clean else 'heelwidth.glb') if repeat else p/'f5f_2seat.glb'
view.EXPECTED=json.loads((p/'pass3_approval.json').read_bytes())['candidate_sha256']
if repeat:view.EXPECTED=json.loads((p/series/'change.json').read_bytes())['candidate_sha256']
assert sha256(view.GLB.read_bytes()).hexdigest()==view.EXPECTED
dest=p/(series if repeat else 'evidence/release')/'contact'
dest.mkdir(parents=True,exist_ok=True)
if controls:
    view.OUT=dest
    if (dest/'index.json').exists():raise RuntimeError("Captured series already exists")

def poses(seat,test,tag):
    return dict(heel=((-85,306,-563),(-165,559,-820),60),
                foot=((85,306,-563),(165,559,-820),60),
                cross=((-150,299,-481),(-176,582,-848),46),
                both=((0,86,-168),(0,578,-813),59))
view.witness.poses=poses
plan=dict(bench='heel foot cross both',shadowOff='heel foot cross both',sidelight='cross both')
view.witness.plan=lambda test:plan
base=view.witness.installed
def installed(rig,state):
    rig.out=dest
    base(rig,state)
    rig.lights[0][0].set_cast_shadows(state['name']!='shadowOff')
    state['key_shadows']=state['name']!='shadowOff'
view.witness.installed=installed
if os.getenv('OCS_HERO_PASS'):
    view.capture()
else:
    view.launch()
    run=json.loads((view.OUT/'heeltest_run.json').read_bytes())
    assert set(run['frames'])=={f'heeltest_{t}_{v}{j}' for t,poses in plan.items() for v in poses.split() for j in (0,1)}
    images={k:sha256((dest/(k+'.png')).read_bytes()).hexdigest() for k in run['frames']}
    (dest/'index.json').write_bytes(json.dumps(dict(model=view.EXPECTED,images=images,capture=run),indent=2).encode())
    (dest/'import.json').write_bytes((view.OUT/'heeltest_import.json').read_bytes())
