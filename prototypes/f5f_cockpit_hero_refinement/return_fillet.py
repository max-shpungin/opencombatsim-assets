# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""F-2 Pass 3. Measured station datums, inferred tool radii, local RFU mm."""
import numpy as np
from quadrants import join
from sill_fit import Station,strip,surface,ears
from structure import unit,rfu,gltf,SHELL,BAYS
from rail_fittings import panel,radii,ring,edge,GRAY,PAINT,METAL,BLACK,RUBBER,chart



def boot_fillet(a):
    # Rebuild only the exposed padded return behind the instructor bow
    # shoe. Its eight outside edges are the cuts in the original surround.
    st=Station(a,'Intercockpit_Bulkhead')
    for hand in (-1,1):
        mask=st.match(hand,367.95,420.75,-810.75,-645.1,-88.8,-40.24)
        pts,idx=np.unique((st.v*[-hand,1,1])[st.b.f[mask]].reshape(-1,3),axis=0,return_inverse=True)
        assert len(pts)==28
        local=idx.reshape(-1,3)
        use=np.isin(local,[0,3,5,6,7,9,12,15,16,17,20,21,22,23]).all(1)
        assert use.sum()==18
        mask[mask]=use
        # Four meridians. Ease the fabric around the lower corner and
        # blend its shoulder into the inner gasket. The exposed edge
        # remains pinned at the original top and bottom cuts.
        steps=6
        rows=11
        def bez(q,t):
            return ((1-t)**3*q[0]+3*(1-t)**2*t*q[1]+3*(1-t)*t*t*q[2]+t**3*q[3])
        def cross_section(t):
            start=(1-t)*pts[0]+t*pts[3]
            left=bez([pts[5],pts[6]*.35+pts[7]*.65,pts[7]*.40+pts[9]*.60,pts[9]],t)
            finish=np.array([np.interp(t,[0.,.1,.2,1.],c) for c in pts[[23,22,21,17]].T])
            right=(1-t)*(.79*pts[23]+.21*pts[5])+t*(.82*pts[17]+.18*pts[9])+np.sin(np.pi*t)*np.array([0,-2.,.8])
            left[0]+=1.4*np.sin(np.pi*t)
            right[0]+=.32*np.sin(np.pi*t)
            path=np.array([start,left,right,finish])
            vec=np.diff(path,axis=0)
            L=np.linalg.norm(vec,axis=1)
            d=unit(vec)
            tangent=unit(d[:-1]+d[1:])
            width=np.minimum(L[:-1],L[1:])[:,None]*.33
            r=width*tangent
            incoming=np.vstack((start+vec[0]/3,path[1:3]+r))
            outgoing=np.vstack((path[1:3]-r,finish-vec[-1]/3))
            u=(np.arange(steps)/steps)[:,None]
            return np.vstack([bez([path[i],incoming[i],outgoing[i],path[i+1]],u) for i in range(3)]+[finish])
        p=np.array([cross_section(t) for t in np.linspace(0.,1.,rows)])
        n=unit(np.cross(np.gradient(p,axis=0),np.gradient(p,axis=1)))
        if n[rows//2,steps*3//2,1]>0:n=-n
        pos=p.reshape(-1,3)
        grid=np.arange(len(pos)).reshape(p.shape[:2])
        faces=[]
        def border(outer,inner):
            i,j=outer
            mid=len(inner)//2
            faces.append([i,inner[mid],j])
            for a,b,k in zip(inner[:-1],inner[1:],range(len(inner)-1)):
                faces.append([i if k<mid else j,a,b])
        for rim,adj in [(grid[0],grid[1]),(grid[-1],grid[-2])]:
            border([rim[0],rim[steps]],adj[1:steps+1])
            border([rim[steps],rim[-1]],adj[steps:-1])
        border([grid[0,0],grid[-1,0]],grid[1:-1,1])
        border([grid[0,-1],grid[1,-1]],grid[1:2,-2])
        border([grid[1,-1],grid[2,-1]],grid[1:3,-2])
        border([grid[2,-1],grid[-1,-1]],grid[2:-1,-2])
        for a0,a1 in zip(grid[1:-2],grid[2:-1]):
            for j in range(1,len(a0)-2):
                faces.extend([[a0[j],a1[j],a0[j+1]],[a1[j],a1[j+1],a0[j+1]]])
        # Developed cloth field with a clean, repeatable enamel-free chart.
        s,h=np.meshgrid(np.linspace(322,438,p.shape[1]),np.linspace(96,166,rows))
        uv=np.c_[s.ravel(),h.ravel()]
        ids,f=np.unique(np.array(faces),return_inverse=True)
        skin=surface(pos[ids],n.reshape(-1,3)[ids],uv[ids],f.reshape(-1,3))
        # Every interface to the unmodified skin must be identical in
        # position and orientation. Only the interior gains new edges.
        def cuts(points,faces):
            e=np.column_stack([faces.ravel(),np.roll(faces,-1,1).ravel()])
            _,inv,count=np.unique(np.sort(e,axis=1),axis=0,return_inverse=True,return_counts=True)
            assert count.max()==2
            sgn=np.sign(e[:,0]-e[:,1])
            signed=np.bincount(inv.ravel(),weights=sgn)
            assert not signed[count==2].any()
            assert (count==1).sum()==8
            return {tuple(q.ravel()) for q in points[e[count[inv.ravel()]==1]]}
        assert cuts(pts,local[use][:,::-hand])==cuts(skin[0],skin[-1])
        st.fit(mask,skin,-hand)
    st.b.end()
