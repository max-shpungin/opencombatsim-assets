# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Cam locks, static plates and the port vane mount. Side coordinates
refer to the reduced installed panel, including its local curvature.
The moving spindle and blade retain their original geometry and datum.
"""
from scan49 import *
from surface import Surface
from fairings49 import join

def skin(t,m,s):
    idx=(m==(9 if s<0 else 77))&(t[:,:,2].max(1)>2.98-7.3405)&(t[:,:,2].min(1)<5.89-7.3405)
    return Surface(t[idx],(1,2),s)

def seats(folder,x,m):
    keep=np.ones(len(x),bool)
    for ix in pieces(x):
        u,v,d=x[ix,:,:3].mean((0,1))+[0,0,7.3405]
        if .35<abs(u) and ((3.765<d<4.35 and 1.245<v<1.815) or
                            (abs(d-5.73)<.02 and 1.68<v<1.82)):
            keep[ix]=False
    with np.load(folder/'Airframe.npz') as f:a,b=f['r'],f['m']
    parts=[(x[keep],m[keep])]
    for hand in (-1,1):
        base=skin(a,b,hand)
        def points(yz,relief):
            r=base.sample(yz*.001-[0,7.3405])
            assert np.isfinite(r).all()
            r[:,0]+=hand*.001*relief/np.maximum(.65,abs(r[:,3]))
            return r
        def pad(mat,y,d,stations,widths,count,lift,scale=1.):
            # Use evenly spaced intermediate stations across the major
            # curvature. Return all the way to the underside, leaving the
            # same rim depth on both sides of the panel break.
            from shape49 import plain
            q=np.stack(np.meshgrid(np.linspace(-1.,1.,count),stations),axis=-1)
            q[:,:,0]*=np.array(widths)[:,None]
            uv=q.reshape(-1,2)*[1,-1]
            t=points(q.reshape(-1,2)[:,::-1]*scale+[y,d],lift)
            t[:,6:8]=uv
            nr=len(stations)
            grid=np.arange(nr*count).reshape(nr,count)
            k=grid[:-1,:-1].ravel()
            f=np.vstack([np.c_[k,k+count,k+1],np.c_[k+1,k+count,k+count+1]])
            if hand<0:f=f[:,::-1]
            # Use the exact skin normal with a small rolled edge in the
            # normal page. No averaging with the buried skirt.
            tri=t[f];assert np.min(np.cross(tri[:,1,:3]-tri[:,0,:3],tri[:,2,:3]-tri[:,0,:3])[:,0]*hand)>0
            parts.append((tri,np.full(len(f),mat)))
            edge=np.r_[grid[:-1,0],grid[-1,:-1],grid[:0:-1,-1],grid[0,:0:-1]][::hand]
            edge=t[edge,:3];inside=edge.copy();inside[:,0]-=hand*.0062
            tri=[]
            for i in range(len(edge)):
                j=(i+1)%len(edge)
                tri.extend([[edge[j],edge[i],inside[i]],[inside[i],inside[j],edge[j]]])
            parts.append((plain(tri),np.full(len(tri),7)))
        from forebody import cam_u,cam_lift,cam_scale,lap,datum
        cams=[(float(lap(u))+cam_lift,float(datum(u)),cam_scale) for u in cam_u]
        for y,d,scale in cams+[(1756,5730,1.)]:
            pad(92,y,d,[-43.5,-41.7,-37,-20,0,20,37,41.7,43.5],[7.3,10.5,12,12,12,12,12,10.5,7.3],2,2.02,scale)
        pad(93,1310,3935,[-50,-48,-42,-31,-16,0,16,31,42,48,50],
            [53,62,68,72,72,72,72,72,68,62,53],3,2.13)
        if hand>0:continue
        # A continuous 32-sided flange following the skin. Reduce only
        # as the boss tapers, and terminate on the original pivot bore.
        rings=[]
        for count,radius,depth in [(32,45,-1.65),(32,45,1.92),(20,27,1.92),
                  (20,25,475.2),(18,18,479.2),(18,18,486.2),(14,8.05,486.2),(14,8.05,479.75)]:
            phase=np.arange(count)*2*np.pi/count
            uv=np.c_[np.cos(phase),-np.sin(phase)]*radius
            row=points(uv[:,::-1]*[-1,1]+[1539.7,3974.5],depth if depth<10 else 0)
            if depth>10:row[:,0]=-.001*depth
            row[:,6:8]=uv;rings.append(row)
        rows=np.vstack(rings)
        for k,mat in enumerate((7,94,6,6,4,12,4)):
            f=np.array([ix for g,ix in join(rings,True) if g==k])
            tri=rows[f];p=tri[:,:,:3]
            face=normalize(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
            if k!=1:
                acc=np.zeros((len(rows),3))
                np.add.at(acc,f,face[:,None])
                tri[:,:,3:6]=normalize(acc[f])
            else:assert face[:,0].max()<-.90
            parts.append((tri,np.full(len(f),mat)))
    print('Side fittings',len(x)-keep.sum(),'to',sum(len(r) for r,_ in parts[1:]))
    return np.vstack([r for r,_ in parts]),np.concatenate([s for _,s in parts]).astype('i')

