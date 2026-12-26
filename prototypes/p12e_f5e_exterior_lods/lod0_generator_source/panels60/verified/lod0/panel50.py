# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""C08. The fixed upper skin and doubled fastener courses over the spars.

Use an untouched gutter around each independently moving control surface,
including the long flap line and all three sets of lands at the root.
"""
from course49 import *
from PIL import Image,ImageDraw,ImageFilter
def masks(rh):
    h='R' if rh else 'L'
    def cover(parts):
        im=Image.new('L',(4096,4096))
        ink=ImageDraw.Draw(im)
        for part in parts:
            x,d=np.moveaxis(outline(part,False,h),-1,0)
            a,b=onchart(x,d)
            for tri in np.stack([a,b],2):ink.polygon(tri.ravel().tolist(),255)
        return im
    fixed=cover(['WingBox'])
    moving=cover(['LeadingEdgeFlap','TrailingEdgeFlap','Aileron'])
    from scipy.ndimage import maximum_filter,minimum_filter
    stop=maximum_filter(np.asarray(moving),size=51)
    keep=minimum_filter(np.asarray(fixed),size=15)
    return (stop==0)&(maximum_filter(np.asarray(fixed),size=9)>0), (stop==0)&(keep>0)

def courses(p):
    # Opposite land. Stagger these by half of the original pitch on
    # the two long spars, retaining the quiet centres of the bays.
    for label,shift in [('forward spar',.014),('rear spar',-.014)]:
        limb=next(x for x in p.audit if x['part']==label)
        a,b=plan(limb['perimeter'])
        v=b-a;length=np.linalg.norm(v);v/=length
        pitch=limb['pitch_mm']*.001
        places=[]
        for j,mark in enumerate(np.arange(pitch,length-pitch*.44,pitch)):
            q=a+v*mark+np.array([-v[1],v[0]])*shift
            x,y=onchart(*q);k,l=int(x),int(y)
            if not p.room[l,k]:continue
            if p.cut[l-10:l+11,k-7:k+8].max()>.043:continue
            if abs(q[0]-1.44)<.018 or abs(q[0]-2.55)<.019:continue
            p.head(x,y,1.87)
            places.append([x,y])
        p.audit.append(dict(part=label+' inner land',heads=places))
        assert len(places)>44

