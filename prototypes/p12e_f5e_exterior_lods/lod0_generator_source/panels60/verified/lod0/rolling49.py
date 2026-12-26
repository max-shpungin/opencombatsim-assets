# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Even polar sampling of the actual loaded and unladen v10 tires."""
from scan49 import *
def sidewall(t):
    v=t.reshape(-1,t.shape[-1])
    u=np.round((2048*v[:,6]-23)*96/1000).astype(int)
    a=np.unique(np.round(v[:,7],5),return_inverse=True)[1].reshape(-1)
    assert u.min()==0 and u.max()==96 and len(np.unique(a))==10
    g=np.zeros((10,97,12))
    g[a,u]=v
    assert np.all(np.linalg.norm(g[:,:,:3],axis=2)>.07)
    g=g[[9,7,5,3,0],::2].copy()
    # Tuck the last shoulder under the tire so the running joint remains
    # closed between the two polygons at arbitrary rotation angles.
    g[-1,:,1:3]*=1.0068
    g[-1,:,0]*=.993
    x,y,z,w=g[:-1,:-1],g[:-1,1:],g[1:,1:],g[1:,:-1]
    r=np.stack([x,y,z,x,z,w],axis=2).reshape(-1,3,12)
    a,b,c=r[0,:,:3]
    if np.cross(b-a,c-a)@r[0,0,3:6]<0:r=r[:,::-1]
    return r,np.full(len(r),16,np.int32)
def tread(t,m,radius):
    # The stationary carcass has a moving weight, keeping the footprint on
    # the runway. Carry both poses and both sets of vertex normals.
    v=t.reshape(-1,18)
    p=v[:,:3]+v[:,12:15]
    column=np.unique(np.round(p[:,0]/radius,3),return_inverse=True)[1].reshape(-1)
    azim=np.rint(np.arctan2(p[:,1],-p[:,2])*(48/np.pi)).astype(int)%96
    assert len(np.unique(column))==40
    keep=[0,2,4,5,8,10,11,13,14,16,17,19,20,22,23,25,26,28,29,31,34,35,37,39]
    bands=[];shades=[]
    for j,k in zip(keep,keep[1:]):
        mask=(column.reshape(-1,3).min(1)>=j)&(column.reshape(-1,3).max(1)<=k)
        code=72 if k<=5 or j>=34 else 74 if 74 in m[mask] else 73
        tri=mask.repeat(3)
        bank=np.zeros((40,96,18))
        bank[column[tri],azim[tri]]=v[tri]
        a=bank[j,::2];b=bank[k,::2]
        assert min(np.linalg.norm(q[:,:3],axis=1).min() for q in [a,b])>.1
        e,f=np.roll(a,-1,axis=0),np.roll(b,-1,axis=0)
        bands.append(np.stack([a,e,f,f,b,a],axis=1).reshape(-1,3,18))
        shades.extend([code]*96)
    r=np.concatenate(bands)
    a,b,c=r[0,:,:3]
    if np.cross(b-a,c-a)@r[0,0,3:6]<0:r=r[:,::-1]
    return r,np.asarray(shades,np.int32)
def web(t,m,radius,simplify):
    # Hold every generator of the eight ventilation openings, both edges
    # of the bead seat, the center caps and the machined annular lands.
    def keep(p):
        g=p/radius
        x=np.abs(g[:,0]).round(3);radial=np.linalg.norm(g[:,1:],axis=1).round(3)
        return np.isin(x,[.092,.125])|np.isin(radial,[.522,.468,.099,.123,.158,.175,.191,.224,.413,.1,.12])|(radial<.001)
    return simplify(t,m,1430 if radius>.25 else 1450,keep,0,.00033)

