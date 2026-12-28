# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Verify matched plate captures and detect damage to either row of fasteners or the rear UV margins."""
from pathlib import Path
import json,hashlib
import numpy as np
from PIL import Image
root=Path(__file__).resolve().parents[1]
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
before=root/'evidence/p4fix/contact'
after=root/'evidence/p4satin/contact'
a,b=[read(p/'index.json') for p in (before,after)]
info=read(after.parent/'change.json')
assert info['candidate_sha256']==b['model']==sha(root/'_renders/pass2/clean.glb')
assert a['model']==info['input_sha256']==sha(root/'_renders/pass2/heelwidth.glb')
assert a['capture']['frames']==b['capture']['frames'] and len(a['images'])==20
out={'source':a['model'],'candidate':b['model'],'frames':{}}
bounds=[(200,420,924,966),(1020,1240,924,966),(300,1140,360,391),(155,1285,910,990),(200,1240,338,395)]
out['rim_bounds']=bounds
for k in a['images']:
    old,new=[p/(k+'.png') for p in (before,after)]
    assert sha(old)==a['images'][k] and sha(new)==b['images'][k]
    frames=[np.asarray(Image.open(p).convert('RGB'),dtype=int) for p in (old,new)]
    diff=abs(frames[0]-frames[1]).max(2)
    v=out['frames'][k]={'max_abs':int(diff.max()),'pixels_over_eight':int((diff>8).sum())}
    if k.endswith(('heel1','foot1')):
        x=824 if k.endswith('heel1') else 615
        y=np.arange(345,865)
        xx=np.rint(x+(y-600)*(.375 if x==615 else -.375)).astype(int)
        v['p95_local_dip_rgb']=[float(np.percentile((im[y,xx-3]+im[y,xx+3])*.5-im[y,xx],95)) for im in frames]
        assert max(v['p95_local_dip_rgb'])<4
    if 'both' in k:
        v['rim_max_abs']=[int(diff[y0:y1,x0:x1].max()) for x0,x1,y0,y1 in bounds]
        assert max(v['rim_max_abs'])<9 and v['pixels_over_eight']>0
        assert diff[:330,:].max()<9 and diff[:,520:920].max()<9
report=after.parent/'rim_audit.json'
report.write_bytes((json.dumps(out,indent=2)+'\n').encode())
print(len(out['frames']),'matched captures. Four rear seam tests and 30 rim comparisons passed.')
