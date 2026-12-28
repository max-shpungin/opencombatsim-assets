# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Separate the seven dies formerly projected onto one square of shell paint.

Dimensions come from the exported lands in local glTF millimetres. Keep
the plane, metal thickness and every mounting centre. Determine each return
from its actual stamped profile, not a square bevel stretched to its bounds.
"""
import numpy as np
from tread import field, bell, smooth, indexed
from structure import unit,SHELL
from land_stock import groups


# Origin and size including the mip guard, followed by texel density.
# The lower shelves share a die only between physically identical pressings.
TILES={
    164:(1088,1072,572,288,3.27),
    158:(1088,1360,572,278,3.27),
    122:(1088,1638,572,220,3.27),
    77:(1088,1858,278,190,2.31),
    165:(1660,1072,388,402,2.15),
    109:(1660,1474,388,308,3.20),
    143:(1660,1782,388,266,2.55),
}


def die(p):
    lo=p.min(0)
    hi=p.max(0)
    spans=hi-lo
    if spans[0]<.001:
        dim=np.array([spans[2],spans[1]])
        key=165 if abs(spans[2]-165)<.01 else int(np.rint(spans[1]))
        xy=p[:,[2,1]]*[-1,-1]
    else:
        dim=spans[:2]
        key=int(np.rint(spans[0])) if spans[1]>170 else 77
        xy=p[:,:2]*[1,-1]
    return key,dim,xy-xy.min(0)


def split(a,key,repack,stock):
    v,n,t,f=a.unpack(key)
    sel=((t[:,0]>1088)&(t[:,1]>1073))
    mask=sel[f].all(1)
    assert mask.sum()==sel[f].any(1).sum()
    assert mask.sum()==(88 if key[0].startswith('Cockpit') else 22)
    frames=f[mask]
    tags=groups(v,frames)
    blocks=[]
    indices=[]
    start=len(v)
    for j in np.unique(tags):
        faces=frames[tags==j]
        ids=np.unique(faces)
        p=v[ids]
        code,dim,xy=die(p)
        order=np.argsort(np.arctan2(*(xy-.5*dim).T[::-1]))
        if code in stock:
            assert np.allclose(xy[order],stock[code],atol=.001)
        else:
            stock[code]=xy[order]
        x,y,w,h,s=TILES[code]
        folded=code in (122,158,164,109,143)
        footprint=dim*[1,.5 if folded else 1]
        origin=np.array([x+w/2,y+h/2])-s*footprint/2
        assert (origin>np.r_[x,y]+5).all()
        if not folded:
            t[ids]=origin+s*xy
            continue
        # The die is symmetric across the blank centre. Add only two
        # triangles in each plate. The chart has no individual damage or
        # irregular detail straddling this fold. Use a flat normal there.
        assert len(ids) in (12,16) and np.ptp(n[ids],axis=0).max()<.001
        normal=n[ids[0]]
        middle=p.mean(0)
        across=np.array([0.,0.,1.]) if len(ids)==12 else np.array([1.,0.,0.])
        side=np.vstack([middle+across*.5*dim[0],middle-across*.5*dim[0]])
        for sign in (-1,1):
            pick=sign*(p[:,1]-middle[1])>0
            q=np.vstack((p[pick],side))
            loc=q[:,[2,1]]*[-1,-sign] if len(ids)==12 else q[:,:2]*[1,-sign]
            loc-=loc.min(0)
            rank=np.argsort(np.arctan2(*(loc-.5*footprint).T[::-1]))
            q=q[rank]
            tex=origin+s*loc[rank]
            assert np.allclose(loc.max(0),footprint,atol=.001)
            fan=np.array([[0,i,i+1] for i in range(1,len(q)-1)])
            A,B,C=q[fan].transpose(1,0,2)
            signed=np.cross(B-A,C-A)@normal
            if (signed<0).all():
                fan=fan[:,::-1]
            else:
                assert (signed>0).all()
            blocks.append(np.c_[q,np.tile(normal,(len(q),1)),tex])
            indices.append(fan+start)
            start+=len(q)
        mask[np.flatnonzero(sel[f].all(1))[tags==j]]=False
    if not blocks:
        a.put(key,v,n,t,f)
    else:
        extra=np.vstack(blocks)
        drop=sel[f].all(1)&~mask
        assert drop.sum()==88
        repack(a,key,np.vstack((v,extra[:,:3])),np.vstack((n,extra[:,3:6])),
               np.vstack((t,extra[:,6:])),f,~drop,
               (a.parts[key]['extras']['source_runs'][0][0],np.vstack(indices)))


def distance(poly,x,y):
    # Closest point on the actual perimeter, including the kink in the
    # upper pedestal cheek. Use a winding test for the small concavity.
    result=np.full_like(x,1.e6,dtype=float)
    inside=np.zeros_like(x,dtype=bool)
    for (a,b),(c,d) in zip(poly,np.roll(poly,-1,0)):
        u,v=x-a,y-b
        w,h=c-a,d-b
        lam=np.clip((u*w+v*h)/(w*w+h*h),0.,1.)
        result=np.minimum(result,(u-lam*w)**2+(v-lam*h)**2)
        if abs(h)>.0001:
            inside^=((y>b)!=(y>d))&(x<a+w*(v/h))
    return np.where(inside,1.,-1.)*np.sqrt(result)


def skin(a,sheet,code,poly):
    u,v,w,h,s=TILES[code]
    W,H=poly.max(0)
    fold=code in (122,158,164,109,143)
    y,x=np.indices((h,w))
    x=(x+.5-w/2)/s+.5*W
    y=(y+.5-h/2)/s+(.25 if fold else .5)*H
    edge=distance(poly,x,y)
    # A 3.2 mm formed dimple, no raised screw in its centre. The
    # through fasteners are separate metal crowns, 14.5 mm from the edge.
    inset=3.25 if code==77 else 5.35
    points=[]
    for name,side,across in [('x',W,H),('y',H,W)]:
        margin=17. if code==77 else 14.
        count=int(np.rint((side-2*margin)/14.5))+1
        if fold and name=='y':
            count+=count%2
        for j in np.linspace(margin,side-margin,count):
            for k in (inset,across-inset):
                if code==165 and name=='y' and k==inset:
                    # The forward leg of each centre pedestal tapers
                    # by 13 mm between heights of 13 and 166 mm.
                    k+=np.interp(j,[13.,166.],[13.,0.])
                points.append((j,k) if name=='x' else (k,j))
    pts=np.array(points)
    good=distance(poly,*pts.T)>inset-.55
    pts=pts[good]
    depth=np.full_like(x,8.)
    for i,j in pts:
        if fold and j>H/2:
            continue
        at=(abs(x-i)<3.5)&(abs(y-j)<3.5)
        depth[at]=np.minimum(depth[at],np.hypot(x[at]-i,y[at]-j))
    dish=smooth((1.42-depth)/.58)
    lip=bell((depth-1.34)/.315)
    groove=bell((edge-(5.65 if code==77 else 9.))/.39)
    bevel=bell((edge-1.12)/.64)
    out=smooth((1.-edge)/1.6)
    base=bell((edge-4)/4.7)
    # Gentle folds in primer coverage. Keep neutral tooling repeatable.
    flow=np.sin(x*.062+.2*code)+np.sin(.109*x+.031*y)
    dry=np.cos(.14*y+.047*x)
    bruise=field(x,y,10.3,code+581)
    wear=(.74+.22*flow+.14*bruise)*bevel
    light=flow*.91+1.1*dry+1.46*bruise
    finish=light+21*wear+24*dish-50*lip-13*groove-32*out-5*base
    rgb=finish[:,:,None]+([83,91,99] if code!=77 else [72,79,86])
    ao=255-43*groove-91*lip-29*out
    rough=151+3.4*dry-1.6*flow+7*base-26*dish-19*wear
    orm=np.stack((ao,rough,25+36*dish+58*wear),axis=2)
    z=.13*dish-.16*lip-.13*groove-.26*out+.10*bevel
    ny,nx=np.gradient(z*s)
    norm=128+127*unit(np.stack((-nx,ny,np.ones_like(nx)),axis=2))
    for index,pixels in ((23,rgb),(22,orm),(21,norm)):
        indexed(sheet(a,index),np.rint(pixels).clip(0,255).astype('uint8'),u,v)
    print('Formed cover',code,'pressings',len(pts),'texels/mm',s)


def apply(a,sheet,repack):
    for key in a.parts:
        if not isinstance(key,tuple) or key[1]!=SHELL:
            continue
        _,_,t,f=a.unpack(key)
        tri=t[f]
        if ((tri.max(1)>[1088,1072]).all(1)).any():
            assert key[0] in ('CockpitTub_Front','CockpitTub_Rear','Pilot_Panels','Instructor_Panels')
    stock={}
    for name in ('CockpitTub_Front','CockpitTub_Rear','Pilot_Panels','Instructor_Panels'):
        split(a,(name,SHELL),repack,stock)
    assert set(stock)==set(TILES)
    for code,poly in stock.items():
        skin(a,sheet,code,poly)
