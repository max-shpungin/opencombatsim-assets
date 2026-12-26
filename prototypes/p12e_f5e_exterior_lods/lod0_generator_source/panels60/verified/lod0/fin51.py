# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""D01. Flush frame courses, inspection patches and the actual fin root land."""
from data49 import *
from surface import Surface
def fit(p):
    # The two sheets share one developed fin chart. The 178px gutter
    # is inserted later by atlas49 simultaneously with the UV transform.
    from coat49 import panel
    with np.load(scratch/'formed/VerticalFin.npz') as f:
        fin=f['r'][f['m']==9]
    fin=fin[fin[:,:,7].min(1)>.66]
    with np.load(scratch/'formed/Airframe.npz') as f:
        shell=f['r'][np.isin(f['m'],[9,77])]
    top=Surface(shell,(0,2),1)
    side=Surface(fin,(1,2),-1)
    d=np.linspace(11.143,13.094,42)-7.3405
    x=d*0-.05
    for _ in range(5):
        z=top.sample(np.c_[x,d])[:,1]
        pt=side.sample(np.c_[z+.032,d])
        x=pt[:,0]
    root=pt[:,6:8]*4096
    assert np.isfinite(root).all()
    p.area='fin';saved=p.a;p.a=.95
    # The larger root fasteners sit clear of the paint crease. No
    # hanging straight row below the curved top of the fuselage.
    p.line(list(map(tuple,root+[0.,10.])),0,w=.97)
    p.line([(1460.,3439.),(1460.,3984.)],0,w=.94)
    p.line([(1460.,3439.),(1460.,3060.)],0,w=.88)
    p.line([(477.,3672.),(477.,float(np.interp(477.,*root.T))+10.)],0,w=1.02)
    for x,y in root:p.head(x,y,2.69,True)
    p.audit.append(dict(part='fin foot',heads=root.tolist(),drop_mm=32.))
    # Service lids at the red light and immediately aft of it. Keep
    # the existing upper fitting and the five exposed static wicks.
    corners=[]
    for x,y,w,h in [(1154.,3242.,142.,74.),(1338.,3246.,108.,78.)]:
        q=panel(x,y,w,h,7)
        p.line(q+q[:1],0,w=.91)
        bolts=[(u,y+b*(h/2-7.)) for b in (-1,1)
               for u in np.linspace(x-w/2+9.,x+w/2-9.,6)]
        for y1 in [y-10.,y+10.]:
            for s in [-1,1]:bolts.append((x+s*(w/2-8.),y1))
        for u,v in bolts:p.head(u,v,1.73)
        corners.append(bolts)
    rows=[]
    def add(x0,y0,x1,y1,spacing,r):
        n=round(np.hypot(x1-x0,y1-y0)/spacing)+1
        marks=[]
        for x,y in zip(np.linspace(x0,x1,n),np.linspace(y0,y1,n)):
            if y>np.interp(x,*root.T)-14:continue
            if 1068<x<1239 and 3195<y<3293:continue
            if 1273<x<1405 and 3195<y<3294:continue
            i,j=int(x),int(y)
            if np.max(p.cut[j-4:j+5,i-4:i+5])>.06:continue
            p.head(x,y,r)
            marks.append([x,y])
        rows.append(marks)
    # Keep a slight and increasing aft fall in side view.
    for a,b,v,rise in ((968,1350,3171,16),(916,1446,3288,33),
                (817,1446,3390,45),(732,1443,3494,64),
                (718,1443,3510,64),(603,1442,3610,79),
                (486,1446,3718,93),(376,1445,3824,112)):
        add(a,v,b,v+rise,13.5,1.67)
    for a,b,c,d,step,r in [(1448,3073,1448,3976,14,1.85),(1436,3377,1436,3982,14,1.72),
            (1275,3078,1032,3970,15.6,1.65),(1263,3078,1020,3967,15.6,1.59),
            (1168,3428,929,3963,17.,1.86),(1250,3330,1250,3489,16.,1.71),
            (1138,3068,422,3915,15.4,1.67),(1152,3068,436,3915,15.4,1.66),
            (1132,3252,1132,3398,14.,1.71),(327,3873,328,3909,17.,1.6),
            (1297,3205,1297,3280,14.,1.64),(1352,3205,1352,3280,14.,1.64)]:
        add(a,b,c,d,step,r)
    p.audit.append(dict(part='fin frames',rows=rows,lamps=corners))
    p.a=saved;p.area='skin'
