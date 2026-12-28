# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Verify UE pixel neighborhoods at both reported seams and at each rim."""
from pathlib import Path
import hashlib,json
from PIL import Image
import numpy as np

root=Path(__file__).resolve().parents[1]
d=root/'evidence/p4fix'
old=root/'evidence/release/contact'
read=lambda p:json.loads(p.read_bytes())
def verify():
    meta=read(d/'change.json')
    assert meta['changed_bytes']==12
    a,b=[read(q/'index.json') for q in (old,d/'contact')]
    assert a['model']==meta['source_sha256'] and b['model']==meta['candidate_sha256']
    assert a['capture']['frames']==b['capture']['frames']
    assert all(a['images'][k]==h for k,h in b['images'].items() if k.endswith('0'))
    result={}
    def values(f,k,index):
        path=f/(k+'.png')
        assert hashlib.sha256(path.read_bytes()).hexdigest()==index['images'][k]
        return np.asarray(Image.open(path).convert('L')).astype(int)
    for state in ['bench','shadowOff','sidelight']:
        for pose,x in [('heel',824),('foot',615),('both',310)]:
            if state=='sidelight' and pose!='both': continue
            k=f'heeltest_{state}_{pose}1'
            before=values(old,k,a)
            after=values(d/'contact',k,b)
            if pose=='both':
                cuts=[np.s_[924:966,200:420],np.s_[924:966,1020:1240],np.s_[360:391,300:1140]]
                residual=[int(np.max(abs(before[s]-after[s]))) for s in cuts]
                result[k]=dict(max_abs_luma_delta=residual)
                assert max(residual)<9,(k,residual)
            else:
                y=np.arange(345,865)
                xx=np.rint(x+(y-600)*(.375 if pose=='foot' else -.375)).astype(int)
                def dip(img):
                    return (img[y,xx-3]+img[y,xx+3])*.5-img[y,xx]
                result[k]=dict(old=int(before[600,x]),new=int(after[600,x]),
                               p95_dip_before=float(np.percentile(dip(before),95)),
                               p95_dip_after=float(np.percentile(dip(after),95)))
                assert np.percentile(dip(before),95)>8 and np.percentile(dip(after),95)<4,(k,result[k])
    print(result)
    (d/'contact_check.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
if __name__=='__main__':verify()
