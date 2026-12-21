"""Launch the portable content-only Interchange proof.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from pathlib import Path
import json
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
OUT = HERE/'_renders'
sys.dont_write_bytecode = True
sys.path.insert(0,str(HERE.parents[1]/'tools/proto'))
from ue5_env import resolve_ue5_root
from views import VIEWS, HATCH_POSES

if sys.argv[1:] not in ([],['--hatch-diffuse']):
    raise SystemExit('Use run_ue.py with optional --hatch-diffuse')
hatch = '--hatch-diffuse' in sys.argv
if hatch:
    OUT = OUT/'p5bench'/'hatch_ue'
    OUT.mkdir(exist_ok=True)
script = HERE/('ue_hatch.py' if hatch else 'import_scene.py')
engine = resolve_ue5_root()
start = time.time_ns()
with (OUT/'ue.log').open('wb') as log:
    subprocess.run([engine['editor_cmd'], HERE.parent/'ue5_harness/OCSParity.uproject',
                    f"-ExecutePythonScript={script}", '-RenderOffscreen',
                    '-unattended','-nop4','-nosplash','-nosound','-NoLiveCoding','-NoCrashDialog',
                    '-stdout','-FullStdOutLogOutput','-NoTextureStreaming','-NoAnalytics'],
                   check=True,stdout=log,stderr=subprocess.STDOUT)
if hatch:
    driver=json.loads((OUT.parent/'hatch'/'driver.json').read_bytes())
    files=['physical.json','crank_head_sky.png',*(k+'.png' for k in driver['views'])]
else:
    raised=[f'ue_{k}_{label}.png' for label,_,_,names in HATCH_POSES for k in names.split()]
    driver=json.loads((OUT/'p5bench'/'surfaces'/'driver.json').read_bytes())
    paired=[f'p5bench/ue/{k}.png' for k in driver['views']]
    files=['p5bench/ue/optics.json','p5bench/ue/physical.json',*raised,*paired,*(f'ue_{k}.png' for k in VIEWS)]
    from hashlib import sha256
    stock='p5bench/ue/interchange/'
    native=json.loads((OUT/stock/'stock.json').read_bytes())
    assert native['sha256']==driver['model'] and len(native['views'])==30
    assert native['driver']==sha256((OUT/'p5bench'/'surfaces'/'driver.json').read_bytes()).hexdigest()
    paired_views=json.loads((OUT/'p5bench'/'ue'/'physical.json').read_bytes())['views']
    for name,state in native['views'].items():
        assert state['sha256']==sha256((OUT/stock/(name+'.png')).read_bytes()).hexdigest(),name
        base=name.removesuffix('_glint')
        if base in ('engines','aft_engines'):
            # The ordinary editor views use the same Blender mm input
            # for these stations. Recompute the observer in Unreal cm.
            import math
            _,eye,aim,fov=VIEWS[base]
            pose=state['pose']
            assert state['camera']==base and abs(pose['vertical_deg']-fov)<.00002
            x,y,z=eye
            assert math.dist(pose['eye_cm'],[y/10,x/10,z/10])<.0001
            axis=[(aim[i]-eye[i])/math.dist(eye,aim) for i in (1,0,2)]
            assert math.dist(pose['forward'],axis)<.00001 and abs(pose['near_cm']-.3)<.00001
        else:
            assert state['pose']==paired_views[base]['camera'],name
    files.extend([stock+'stock.json',*(stock+k+'.png' for k in native['views'])])
for file in ['editor.json',*files]:
    assert (OUT/file).stat().st_mtime_ns>=start,file
assert not json.loads((OUT/'editor.json').read_bytes())['errors']
compiled=(OUT/'ue.log').read_text('utf8',errors='replace')
for token in ('Failed to compile Material','LogPython: Error','[SM6] Error'):
    assert token not in compiled,token
