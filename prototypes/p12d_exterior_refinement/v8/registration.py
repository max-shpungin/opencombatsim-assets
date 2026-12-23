# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Additional profile landmarks. No study pixels are copied to the asset or packet."""
from marking_check import PHOTO
from records import *
from PIL import Image
import numpy as np


def sample(path,key):
    with Image.open(path) as pic:
        rgb=np.asarray(pic.convert('RGB'),dtype=float)
    s=788./rgb.shape[1]
    v,u=np.indices(rgb.shape[:2])
    u=(u+.5)*s
    v=255+(v+.5-rgb.shape[0]/2)*s
    level=rgb.mean(2)
    r,g,b=rgb.transpose(2,0,1)
    def span(box,keep):
        left,top,right,bottom=box
        ids=(u>left)&(v>top)&(u<right)&(v<bottom)&keep
        assert ids.any()
        x=u[ids]
        y=v[ids]
        return dict(window=box,centre_extent_px=[round(float(q),3) for q in (x.min(),y.min(),x.max(),y.max())],
            width_px=round(float(np.ptp(x)+s),2),height_px=round(float(np.ptp(y)+s),2))
    # Restrict the dark row extent to the roundel core to exclude the bars
    # and the projected edge of the wing a few pixels below the star.
    window={'study':(273,270,285,290),'prior':(293,265,305,286),'candidate':(273,270,285,287.5)}[key]
    gold=(r>115)&(r-g>10)&(g-b>37)&(r-b>50)
    return dict(sha256=digest(path),width=rgb.shape[1],star_core=span(window,level<100),
                rescue_gold=span((518,269,568,282),gold))


def run():
    files={'study':PHOTO,'prior':OWNER/'Before/profile_starboard_open.png',
           'candidate':OWNER/'After/profile_starboard_open.png'}
    earlier=load(OWNER/'Registration.json')
    data={k:sample(path,k) for k,path in files.items()}
    for k,r in data.items():
        assert earlier[k]['sha256']==r['sha256']
        print(k,r['star_core']['height_px'],r['rescue_gold']['centre_extent_px'])
    with Image.open(OUT/'maps'/'Numbers.png') as im:
        stroke=np.array(im.convert('RGBA'))[24+355,24:24+2000].astype(int)
    borders=np.diff((stroke[:,3]>125)*(1+(stroke[:,1]>120).astype(int)),prepend=0)
    t=np.nonzero(borders)[0]
    assert t[5]-t[4]==38 and t[7]-t[6]==38
    dims=dict(stencil_width_mm=928,region_width_px=2000,gold_width_samples=38,
              width_mm=38*928/2000,at_study_scale_px=38*.928/2000*250/5.156)
    dump(OWNER/'Technical'/'profile.json',dict(
        method='Profile 08 frame in 788-pixel coordinates, centred vertically. Star height includes one sample width. Windows isolate the core from underwing shadows. Rescue colour measures the yellow region only.',
        sources=data,straight_outline=dims))


if __name__=='__main__':
    run()
