# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Station-local Pass 4 editor views for the two stations and the rail and canopy bends."""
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
view.PREFIX='fillet_'
controls=os.getenv('OCS_HEEL_GUARD')=='controls'
clean=os.getenv('OCS_HEEL_GUARD')=='clean'
view.GLB=p/'f5f_2seat.glb' if controls else view.OUT/('clean.glb' if clean else 'heelwidth.glb')
archive=p/('evidence/p4controls' if controls else 'evidence/p4satin' if clean else 'evidence/p4fix')
view.witness.plan=lambda test:{"day":"monitor eye eyeL eyeR leanL leanR turnL turnR","bench":"jointL jointR sillL sillR rimL rimR sweepL sweepR aboveL aboveR turnL turnR","sideFill":"jointL jointR rimL rimR sillL sillR sweepL sweepR","mid":"wideL wideR","raised":"wideL wideR","closed":"jointL jointR","cold":"turnL turnR","night":"turnL turnR eye monitor"}
source=view.witness.poses
def angles(seat,test,tag):
    views=source(seat,test,tag)
    for side,name in [(-1,'L'),(1,'R')]:
        for key,at,look,fov in [
            ('joint',(202,46,-175),(413,0,-204),38),
            ('sill',(267,-76,-264),(419,0,-220),46),
            ('rim',(267,64,-128),(418,0,-195),38),
            ('sweep',(217,322,-86),(417,-10,-206),36),
            ('above',(292,-119,-79),(431,0,-205),51),
            ('wide',(174,245,1),(415,-20,-119),70),
            ('turn',(84,20,12),(418,0,-208),48)]:
            if seat:
                if key=='turn':
                    views[key+name]=((137*side,58,18),(414*side,0,-203),27)
                    continue
                at=(at[0],-at[1]-57,at[2]+6)
            def mirror(p):return (p[0]*side,p[1],p[2])
            views[key+name]=(mirror(at),mirror(look),fov)
    return views
view.witness.poses=angles
view.EXPECTED=sha256(view.GLB.read_bytes()).hexdigest()
import json
from handoff import covers
assert view.EXPECTED==json.loads((archive/'change.json').read_bytes())['candidate_sha256']
dest=archive/'rails'
dest.mkdir(parents=True,exist_ok=True)
if controls:
    view.OUT=dest
    if (dest/'index.json').exists():raise RuntimeError("Captured series already exists")
installed=view.witness.installed
homes={}
def locate(rig,state):
    installed(rig,state)
    if state['name']=='load':
        c=rig.cockpit['sight_camera_load_lock']
        home=c.relative_location.copy()
        target=home.copy()
        target.z+=.63
        c.set_relative_location(target,False,True)
        state['latch_mm']=round((c.relative_location.z-home.z)*10,4)
        assert abs(state['latch_mm']-6.3)<.001
    if state['name']=='pull':
        for key in ('BreakerPin_Front','BreakerPin_Rear'):
            c=rig.cockpit[key]
            home=c.relative_location.copy()
            target=home.copy()
            homes[key]=home
            target.y+=1.2
            origin=c.get_world_location()
            c.set_relative_location(target,False,True)
            state[key]=round(-(c.relative_location.y-home.y)*10,4)
            import math
            delta=rig.scene.position(c.get_world_location()-origin)
            assert math.dist(delta,[-1.2,0.,0.])<.0001,delta
            state[key+'_world_mm']=[round(v*10,4) for v in delta]
            assert abs(state[key]+12)<.001
    if state['name']=='closed':
        for key,home in homes.items():
            rig.cockpit[key].set_relative_location(home,False,True)
    rig.out=dest
view.witness.installed=locate
diagnostic=view.witness.diagnostic
def side(ue,rig,state,tag,strokes):
    diagnostic(ue,rig,state,tag,strokes)
    if tag=='sideFill':
        covers.aim(ue,rig,state,tag)
view.witness.diagnostic=side
if os.environ.get('OCS_HERO_PASS'):
    view.capture()
else:
    view.launch()
    run=json.loads((view.OUT/'fillet_run.json').read_bytes())
    assert set(run['frames'])=={f'fillet_{tag}_{pose}{j}' for tag,group in view.witness.plan(True).items() for pose in group.split() for j in (0,1)}
    images={k:sha256((dest/(k+'.png')).read_bytes()).hexdigest() for k in run['frames']}
    (dest/'index.json').write_bytes(json.dumps(dict(model=view.EXPECTED,images=images,capture=run),indent=2).encode())
    (dest/'import.json').write_bytes((view.OUT/'fillet_import.json').read_bytes())
