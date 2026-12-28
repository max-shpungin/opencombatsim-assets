# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Pass 4. Second origins for uncovered controls and adjacent seams."""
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
view.PREFIX='edge_'
controls=os.getenv('OCS_HEEL_GUARD')=='controls'
clean=os.getenv('OCS_HEEL_GUARD')=='clean'
repeat=controls or clean or os.getenv('OCS_HEEL_GUARD')=='u'
archive=p/('evidence/p4controls' if controls else 'evidence/p4satin' if clean else 'evidence/p4fix' if repeat else 'evidence/p4')
view.GLB=p/'f5f_2seat.glb' if controls else view.OUT/('clean.glb' if clean else 'heelwidth.glb' if repeat else 'fillet.glb')
view.EXPECTED=json.loads((archive/'change.json' if repeat else p/'pass3_approval.json').read_bytes())['candidate_sha256']
assert sha256(view.GLB.read_bytes()).hexdigest()==view.EXPECTED
dest=archive/'edge-inspection'
dest.mkdir(parents=True,exist_ok=True)
if controls:
    view.OUT=dest
    if (dest/'index.json').exists():raise RuntimeError("Captured series already exists")

def poses(seat,test,tag):
    # Same joint from opposite ends, RFU mm. The aft camera looks forward.
    def at(point):return point if repeat else tuple(q+r*seat for q,r in zip(point,(0,1430,-130)))
    return dict(post=(at((-251,-40,91)),at((-407,-177,-213)),58),
                under=(at((-216,-260,-62)),at((-405,-108,-229)),57),
                trim=(at((-210,67,-86)),at((-417,98,-227)),43),
                controls=((-71,52,57),(-275,-253,-198),56),
                buttons=((102,27,19),(308,-248,-223),58))
view.witness.poses=poses
plan=dict(day='eye monitor controls buttons trim',shadowOff='eye monitor',closed='post under',mid='post under',raised='post under',sidelight='trim')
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
    run=json.loads((view.OUT/'edge_run.json').read_bytes())
    assert set(run['frames'])=={f'edge_{t}_{v}{j}' for t,poses in plan.items() for v in poses.split() for j in (0,1)}
    images={k:sha256((dest/(k+'.png')).read_bytes()).hexdigest() for k in run['frames']}
    (dest/'index.json').write_bytes(json.dumps(dict(model=view.EXPECTED,images=images,capture=run),indent=2).encode())
    (dest/'import.json').write_bytes((view.OUT/'edge_import.json').read_bytes())
