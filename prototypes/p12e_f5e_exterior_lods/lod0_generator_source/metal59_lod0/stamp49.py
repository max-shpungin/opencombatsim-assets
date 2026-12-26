# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Lay out curves on the formed aircraft, then recover the actual UVs."""
from data49 import *
from collections import defaultdict
from surface import Surface

class Skin:
    def __init__(self,rh):
        self.hand=1 if rh else -1
        with np.load(scratch/'formed/Airframe.npz') as table:
            m=table['m']
            r=table['r'][m==(77 if rh else 9)]
        tex=r[:,:,6:8]*4096
        e=tex[:,1:]-tex[:,:1]
        valid=(abs(np.linalg.det(e))>.01)&(tex[:,:,1].min(1)<2690)&(tex[:,:,1].max(1)>8)
        self.rows=r[valid].copy()
        self.uv=tex[valid]
        self.xyz=r[valid,:,:3]*1000+[0,0,7340.5]
        self.rows[:,:,:3]=self.xyz
        self.rows[:,:,6:8]=self.uv
        self.inv=np.linalg.inv(e[valid])
        self.vec=self.inv@(self.xyz[:,1:]-self.xyz[:,:1])
        self.grid=defaultdict(list)
        start=np.floor((self.uv.min(1)-1.)/96).astype(int)
        end=np.floor((self.uv.max(1)+1.)/96).astype(int)
        for i,((x,y),(u,v)) in enumerate(zip(start,end)):
            for a in range(x,u+1):
                for b in range(y,v+1):
                    self.grid[a,b].append(i)
        self.grid={k:np.array(ids) for k,ids in self.grid.items()}
    def find(self,x,y):
        ids=self.grid.get((int(x//96),int(y//96)))
        if ids is None:ids=np.arange(len(self.rows))
        v=np.einsum('ij,ijk->ik',[x,y]-self.uv[ids,0],self.inv[ids])
        margin=np.minimum(v.min(1),1.-v.sum(1))
        j=margin.argmax();i=ids[j]
        return i,margin[j],self.xyz[i,0]+v[j]@(self.xyz[i,1:]-self.xyz[i,0])
    def side(self,coords,bounds):
        # Intersection with a vertical ray in side elevation. Only the
        # selected chart interval can win a sample, even at a folded seam.
        a,b=bounds
        both=(self.uv.min(1)<b).all(1)&(self.uv.max(1)>a).all(1)
        s=Surface(self.rows[both],(1,2),self.hand)
        p=s.sample(np.array(coords))
        assert np.isfinite(p).all(),(bounds,np.asarray(coords)[~np.isfinite(p[:,0])][:4])
        return p[:,6:8]
    def side_uv(self,points):
        ds=np.array(points)
        aft=bool(ds[:,1].min()>7200)
        return self.side(ds,([2300,1812],[3590,2330]) if aft else ([700,273],[2340,1125]))
    def scale(self,x,y):
        i,m,p=self.find(x,y)
        if m<-.001:return None
        a,b=self.vec[i]
        ratio=np.linalg.norm(a)/np.linalg.norm(b)
        skew=a@b/(b@b)
        if not .6<ratio<5.:return None
        return float(np.sqrt(ratio*ratio-skew*skew)),float(skew)
    def tangent(self,x,y,limit):
        i,m,p=self.find(x,y)
        assert m>-.0001
        a,b=self.vec[i]
        b=normalize(b)
        tangent=np.array([normalize(a-(a@b)*b),b])
        q=(self.xyz-p)@tangent.T
        mat=q[:,1:]-q[:,:1]
        valid=(abs(np.linalg.det(mat))>.0001)&np.all((self.xyz.min(1)<p+limit+25)&(self.xyz.max(1)>p-limit-25),axis=1)
        inv=np.linalg.inv(mat[valid]);uv=self.uv[valid];tri=q[valid]
        def xy(point):
            v=np.einsum('ij,ijk->ik',point-tri[:,0],inv)
            margin=np.minimum(v.min(1),1.-v.sum(1))
            j=margin.argmax()
            assert margin[j]>-.001,(x,y,point,margin[j])
            return (uv[j,0]+v[j]@(uv[j,1:]-uv[j,0])).tolist()
        return xy
    def disk(self,x,y,radius):
        xy=self.tangent(x,y,radius)
        def project(angle,f=1.):
            return xy(radius*f*np.array([np.cos(angle),np.sin(angle)]))
        return project
