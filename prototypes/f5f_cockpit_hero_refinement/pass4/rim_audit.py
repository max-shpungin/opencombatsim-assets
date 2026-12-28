# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Report every changed rim sample flagged by check_contact.py. Preserve the original result."""
import sys,json,hashlib,subprocess
from pathlib import Path
import numpy as np
from PIL import Image

here=Path(__file__).resolve().parent
root=here.parent
old,trial,final=[root/'evidence'/folder/'contact' for folder in ('release','p4uv','p4fix')]
def load(f):
    return json.loads((f/'index.json').read_bytes())
def read(f,k):
    file=f/(k+'.png')
    assert hashlib.sha256(file.read_bytes()).hexdigest()==load(f)['images'][k]
    return np.asarray(Image.open(file).convert('L')).astype(int)
def report():
    run=subprocess.run([sys.executable,'-B',here/'check_contact.py'],capture_output=True,text=True,cwd=root)
    assert load(old)['capture']['frames']==load(trial)['capture']['frames']==load(final)['capture']['frames']
    log=dict(original_check=dict(exit=run.returncode,output=run.stdout,error=run.stderr.replace(str(root),'.')),
             sources=[load(f)['model'] for f in [old,trial,final]],frames={},regions={})
    for k,h in load(final)['images'].items():
        a,b,c=[read(f,k) for f in (old,trial,final)]
        entry=log['frames'][k]=dict(changed_pixels=int(np.count_nonzero(c-a)), max_abs_delta=int(abs(c-a).max()))
        if k.endswith('0'):
            assert load(old)['images'][k]==h
        if k.endswith(('heel1','foot1')):
            x=824 if k.endswith('heel1') else 615
            y=np.arange(345,865)
            xx=np.rint(x+(y-600)*(.375 if x==615 else -.375)).astype(int)
            entry['seam']=[dict(center=int(im[600,x]),p95_local_dip=float(np.percentile((im[y,xx-3]+im[y,xx+3])*.5-im[y,xx],95))) for im in (a,b,c)]
        if not k.endswith('both1'): continue
        # Original three regions in full, plus both entire rims and beyond.
        for x0,x1,y0,y1 in [(200,420,924,966),(1020,1240,924,966),(300,1140,360,391),
                            (155,1285,910,990),(200,1240,338,395)]:
            s=np.s_[y0:y1,x0:x1]
            for name,img in [('trial',b),('retest',c)]:
                delta=abs(img[s]-a[s])
                yy,xx=np.where(delta>=9)
                flags=[]
                for x,y in zip((xx+x0).tolist(),(yy+y0).tolist()):
                    flags.append(dict(x=x,y=y,before=a[y,x-1:x+2].tolist(),after=img[y,x-1:x+2].tolist()))
                log['regions'][f'{k}_{name}_{x0}_{y0}']=dict(bounds=[x0,x1,y0,y1],samples=int(delta.size),
                    maximum=int(delta.max()),flag_count=len(flags),all_flagged_pixels=flags)
    (final.parent/'rim_audit.json').write_bytes((json.dumps(log,separators=(',',':'))+'\n').encode())
    print('Original check exit',run.returncode)
    for k,r in log['regions'].items():
        if r['flag_count']:
            print(k,r['flag_count'],r['maximum'])
    for k,v in log['frames'].items():
        if 'seam' in v:print(k,v['seam'])
if __name__=='__main__':report()
