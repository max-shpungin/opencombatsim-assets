# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Sample exact surface coordinates and UVs at projected landmarks."""
from data49 import *

class Surface:
    def __init__(self,rows,axes=(0,2),direction=-1):
        self.k=3-sum(axes)
        self.direction=direction
        p=rows[:,:,:3]
        n=normalize(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
        r=rows[n[:,self.k]*direction>1e-7]
        uv=r[:,:,axes]
        mat=uv[:,1:]-uv[:,:1]
        valid=abs(np.linalg.det(mat))>1e-14
        self.r=r[valid]
        self.start=uv[valid,0]
        self.low=uv[valid].min(1)-1e-8;self.high=uv[valid].max(1)+1e-8
        self.inv=np.linalg.inv(mat[valid])

    def sample(self,points):
        pts=np.array(points)
        out=np.full((len(pts),self.r.shape[2]),np.nan)
        order=np.full(len(pts),-np.inf)
        for i,(lo,hi) in enumerate(zip(self.low,self.high)):
            pick=np.flatnonzero((pts[:,0]>=lo[0])&(pts[:,0]<=hi[0])&(pts[:,1]>=lo[1])&(pts[:,1]<=hi[1]))
            if not len(pick):continue
            u,v=((pts[pick]-self.start[i])@self.inv[i]).T
            w=np.c_[1.-u-v,u,v]
            val=w@self.r[i]
            score=val[:,self.k]*self.direction
            use=(w.min(1)>-1e-7)&(score>order[pick])
            out[pick[use]]=val[use];order[pick[use]]=score[use]
        return out

