# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Measure registered marking extents without modifying or exporting the study image."""
import json
import numpy as np
from PIL import Image
from reader import HERE,OUT,digest

PHOTO=next((HERE.parents[2]/'reference_docs/visual_refs/packs/f5e_f2_exterior_stores/views').glob('08_*'))


def measure(p):
    rgb=np.asarray(Image.open(p).convert('RGB')).astype(float)
    h,w,_=rgb.shape
    # Both views span 788 nominal pixels at 250 px per 5.156 m. Preserve
    # aspect and projected centre, accounting for different frame heights.
    step=788/w
    y,x=np.indices((h,w))
    u,v=(x+.5)*step,(y+.5-h/2)*step+255
    r,g,b=rgb.transpose(2,0,1)
    data={'sha256':digest(p),'image':p.name}
    for label,mask,box in [
        ('number',(r>60)&(r>1.36*g)&(r>1.35*b),(566,262,652,303)),
        ('wordmark',(g<86)&(r<86)&(b<103),(301,274,386,288)),
        ('fin',(g<86)&(r<86)&(b<103),(144,202,197,242))]:
        x0,y0,x1,y1=box
        keep=mask&(u>x0)&(u<x1)&(v>y0)&(v<y1)
        left,top=[q[keep].min() for q in (u,v)]
        right,bottom=[q[keep].max() for q in (u,v)]
        data[label]=dict(centre_px=[round((left+right)/2,2),round((top+bottom)/2,2)],
                     box_px=[round(float(x),2) for x in (left,top,right,bottom)],
                     near_window_edge=bool(min(left-x0,top-y0,x1-right,y1-bottom)<1.))
    return data


def compare_files(prior,current,destination):
    data={'study':measure(PHOTO),'prior':measure(prior),'candidate':measure(current)}
    destination.write_text(json.dumps(data,indent=2))
    print(data['candidate'])

if __name__=='__main__':
    import sys
    from records import OWNER,folder,load
    old,new=[folder(s) for s in sys.argv[1:]]
    key='profile_starboard_open'
    prior=load(old/'run.json')
    current=load(new/'run.json')
    assert prior['case']=='previous' and current['sha256']==digest(OUT/'F5E.glb')
    from records import matches
    assert matches(prior['frames'][key],current['frames'][key])
    OWNER.mkdir(exist_ok=True,parents=True)
    compare_files(old/(key+'.png'),new/(key+'.png'),OWNER/'Registration.json')
