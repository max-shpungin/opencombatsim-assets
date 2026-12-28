# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Pass 4. Look behind the pilot rail at the two return-bend feet."""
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
view.PREFIX='land_'


archive=p/'evidence/p4controls'
view.GLB=p/'f5f_2seat.glb'
view.EXPECTED=json.loads((archive/'change.json').read_bytes())['candidate_sha256']
assert sha256(view.GLB.read_bytes()).hexdigest()==view.EXPECTED
dest=archive/'coupling'
view.OUT=dest
if (dest/'index.json').exists():raise RuntimeError("Preserve the frozen detail.")
dest.mkdir(parents=True,exist_ok=True)
def poses(seat,test,tag):
    return dict(view.witness.angles(seat),
        seatLine=((-305,-297,-146),(-204,-219,-184),37),
        returnBend=((-337,-118,-118),(-203,-220,-182),35),
        sideLand=((-344,-210,-178),(-203,-221,-176),42))
view.witness.poses=poses
plan=dict(bench='manifold gasBlock seatLine returnBend sideLand')
view.witness.plan=lambda test:plan
base=view.witness.installed
def installed(rig,state):
    rig.out=dest
    base(rig,state)
view.witness.installed=installed
if os.getenv('OCS_HERO_PASS'):
    view.capture()
else:
    view.launch()
    run=json.loads((view.OUT/'land_run.json').read_bytes())
    assert set(run['frames'])=={f'land_{t}_{v}{j}' for t,poses in plan.items() for v in poses.split() for j in (0,1)}
    images={k:sha256((dest/(k+'.png')).read_bytes()).hexdigest() for k in run['frames']}
    (dest/'index.json').write_bytes(json.dumps(dict(model=view.EXPECTED,images=images,capture=run),indent=2).encode())
    (dest/'import.json').write_bytes((view.OUT/'land_import.json').read_bytes())
