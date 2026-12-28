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
view.PREFIX='supp_'
controls=os.getenv('OCS_HEEL_GUARD')=='controls'
clean=os.getenv('OCS_HEEL_GUARD')=='clean'
repeat=controls or clean or os.getenv('OCS_HEEL_GUARD')=='u'
archive=p/('evidence/p4controls' if controls else 'evidence/p4satin' if clean else 'evidence/p4fix' if repeat else 'evidence/p4')
view.GLB=p/'f5f_2seat.glb' if controls else view.OUT/('clean.glb' if clean else 'heelwidth.glb' if repeat else 'fillet.glb')
view.EXPECTED=json.loads((archive/'change.json' if repeat else p/'pass3_approval.json').read_bytes())['candidate_sha256']
assert sha256(view.GLB.read_bytes()).hexdigest()==view.EXPECTED
dest=archive/'supplement1'
dest.mkdir(parents=True,exist_ok=True)
if controls:
    view.OUT=dest
    if (dest/'index.json').exists():raise RuntimeError("Captured series already exists")

def poses(seat,test,tag):
    views={
      'indexer':((27,276,-56),(-103,618,-13),51),
      'clock':((52,320,-114),(155,685,-188),49),
      'override':((-68,352,-305),(-242,660,-443),54),
      'lower':((25,336,-354),(179,665,-470),55),
      'balance':((136,399,-310),(349,672,-441),54),
      'antiG':((-97,49,-220),(-351,-34,-504),65),
      'leftHip':((-65,83,-312),(-230,229,-647),61),
      'rightHip':((68,85,-312),(230,222,-646),61),
      'railAft':((-89,9,-49),(-268,-247,-193),57),
      'trim':((-215,244,-273),(-360,12,-494),58),
      'transfer':((173,168,-245),(381,323,-543),66),
      'aftPivot':((202,-203,-50),(390,-364,-270),62),
      'portPivot':((-202,-203,-50),(-390,-364,-270),62),
      'backplate':((225,25,-60),(355,-295,-326),59),
      'post':((-93,214,15),(-248,518,123),68),
      'sillTop':((100,144,-51),(327,502,-66),69),
      'grip':((-170,120,-150),(0,217,-491),48),
      'heel':((-85,306,-563),(-165,559,-820),60),
      'foot':((85,306,-563),(165,559,-820),60),
      'hand':((-201,201,-285),(-331,361,-447),48)}
    return views
view.witness.poses=poses
plan=dict(bench=' '.join(poses(0,True,'bench')),sidelight='leftHip rightHip post backplate hand heel foot',
          night='indexer clock balance override transfer')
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
    run=json.loads((view.OUT/'supp_run.json').read_bytes())
    assert set(run['frames'])=={f'supp_{t}_{v}{j}' for t,poses in plan.items() for v in poses.split() for j in (0,1)}
    images={k:sha256((dest/(k+'.png')).read_bytes()).hexdigest() for k in run['frames']}
    (dest/'index.json').write_bytes(json.dumps(dict(model=view.EXPECTED,images=images,capture=run),indent=2).encode())
    (dest/'import.json').write_bytes((view.OUT/'supp_import.json').read_bytes())
