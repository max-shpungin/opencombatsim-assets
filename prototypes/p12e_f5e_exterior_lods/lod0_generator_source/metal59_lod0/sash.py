# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Unrolled moving canopy trim and countersinks in the lower-plane chart."""
from data49 import *
from coat49 import byte,ramp,noise
from PIL import Image
from scipy.ndimage import gaussian_filter

def paint(im,k):
    # Padded rectangle bounded by the inboard lower wing and the chute.
    x0,y0,w,h=14,864,1706,650
    a,b=np.load(scratch/'hood-lines.npy')-[x0,y0]
    y,x=np.mgrid[0:h,0:w].astype('f')+.5
    material=noise(138,106,48,(w,h))
    grain=noise(298,849,325,(w,h))
    apron=np.exp(-((x-454)/221)**2-((y-587)/9)**2)
    contact=np.exp(-((y-618.8)/3.62)**2)*ramp(x,62.,201.)*ramp(x,1201.,920.)
    contact*=np.clip(.41+.36*material+.42*grain,0.,1.24)
    use=(1.+.32*grain+.38*material)*apron+contact
    color=material*1.5+grain*.83+use*6
    gloss=material*4.4+grain*1.16-use*18
    ao=np.zeros_like(x);height=np.zeros_like(x)
    def screws(guide,n,offset,rad):
        v=np.diff(guide,axis=0)/[1.29,.849]
        t=np.r_[0,np.cumsum(np.linalg.norm(v,axis=1))]
        for i,run in enumerate(t[-1]*(np.arange(n)+.5)/n):
            p=int(np.searchsorted(t,run))-1
            d=v[p]/np.linalg.norm(v[p])
            u=(run-t[p])/(t[p+1]-t[p])
            cx,cy=(1-u)*guide[p]+u*guide[p+1]+-offset*np.array([-d[1]*1.29,d[0]*.849])
            if not (11<cx<w-11 and 11<cy<h-11):continue
            countersink(cx,cy,rad)
    def countersink(cx,cy,rad):
        q=np.s_[int(cy)-11:int(cy)+12,int(cx)-11:int(cx)+12]
        dx=(x[q]-cx)/1.29;dy=(y[q]-cy)/.849
        r=np.hypot(dx,dy);slot=.78*cx+cy*1.36
        seam=np.exp(-((r-rad)/.58)**2)
        cap=ramp(r,rad+.15,rad-.81)
        cut=np.exp(-((dx*np.sin(slot)+dy*np.cos(slot))/.53)**2)*ramp(r,rad-.36,rad-1.3)
        height[q]+=.155*cap-.36*seam-.71*cut
        ao[q]-=23*seam+38*cut
        color[q]-=8*cap+26*seam+40*cut
        gloss[q]-=26*cap-18*cut
    screws(a[:25],9,14,3.5)
    screws(a[32:46],10,15.6,4.35)
    from course51 import fit
    record=fit()
    if k=='C':dump(scratch/'sash-datum.json',record)
    for row in record['courses']:
        if row['part']!='lid':
            for cx,cy in np.array(row['uv'])-[x0,y0]:countersink(cx,cy,row['r'])
    path=np.array(record['hatch'])-[x0,y0]
    from PIL import ImageDraw
    mask=Image.new('L',(w,h))
    ImageDraw.Draw(mask).polygon(path.ravel().tolist(),1)
    hatch=gaussian_filter(np.array(mask,'f'),.7)
    color-=hatch*2.7;gloss+=hatch*6
    dmin=np.full(x.shape,1.e5,'f')
    for p,q in zip(path,path[1:]):
        dx=x-p[0];dy=y-p[1]
        u,v=q-p
        s=np.clip((u*dx+v*dy)/(u*u+v*v),0,1)
        dmin=np.minimum(dmin,np.hypot(dx-u*s,dy-v*s))
    lip=np.exp(-(dmin/1.02)**2)
    height-=.51*lip+.13*hatch;color-=25*lip;ao-=33*lip
    row=record['courses'][-1]
    for cx,cy in np.array(row['uv'])-[x0,y0]:countersink(cx,cy,row['r'])
    if k=='C':v=np.array([162,169,176])+color[:,:,None]
    elif k=='M':v=np.stack([250+ao,136+gloss,35-gloss*.61],axis=2)
    else:
        dy,dx=np.gradient(gaussian_filter(height,.48))
        v=127.5*(1+normalize(np.stack([-dx*1.53,dy*1.10,np.ones_like(x)],axis=2)))
    im.paste(Image.fromarray(byte(v)),(x0,y0))
    return im
