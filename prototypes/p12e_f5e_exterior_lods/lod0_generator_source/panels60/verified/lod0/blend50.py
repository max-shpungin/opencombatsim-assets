# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Use the same edge for the outer roof and the fillet up to the spine."""
from data49 import *

def stock(t,k):
    x,y,d=t[:,:,:3].transpose(2,0,1)
    return (k*x),y,d+7.3405

def union(f,m,t,mt,div,sign,original):
    xt,yt,dt=stock(t,sign)
    top=(mt[:,None]==77)&(yt>1.657)&(xt<.52)&(dt>=6.39)&(dt<7.201)
    edge=np.unique(t[top,:3],axis=0)
    edge=edge[edge[:,2].argsort()]
    assert len(edge)==6
    e=np.insert(edge,4,edge[3]*.47+edge[4]*.53,axis=0)
    # The splitter plate used to emerge above the new blend. Recess
    # its web under the rolled roof. Keep the front return stationary.
    x,y,d=stock(div,sign)
    a=(y>1.65)&(d>6.48)
    roof=np.interp(d,edge[:,2]+7.3405,edge[:,1])
    for station in (6.49,6.626,6.767,6.909,7.053,7.198):
        mask=(abs(d-station)<.019)&a
        delta=original[:,:,1][mask]
        y[mask]=roof[mask]-.005+delta-delta.max()
    # Match knuckles *after* reduction. These addresses select only
    # the local courses of the fairing on the frozen master.
    keys=np.array([[6399.8,6425.7,6449.1,6470.2,6489.1],
            [6527.6,6549.,6568.4,6585.9,6601.5],
            [6660.8,6677.,6691.7,6704.9,6716.8],
            [6808.9,6819.3,6828.7,6837.1,6844.6],
            [6952.2,6957.3,6962.,6966.2,6969.9],
            [7084.5,7086.,7087.3,7088.4,7089.5]])
    x,y,d=stock(f,sign);uv=f[:,:,6:8]*4096
    land=(x>.317)&(d>6.37)&(d<7.19999)&(uv[:,:,1]>355)&(uv[:,:,1]<710)&(uv[:,:,0]>3250)
    def sel(code):
        use=land&(abs(d*1000-code)<.075)
        assert len(np.unique(f[use,:3],axis=0))==1,(code,np.unique(f[use,:3],axis=0))
        return use
    grid=[[sel(k) for k in r] for r in keys]
    start=np.array([[.438,2.0274],[.4262,2.0255],[.4126,2.0230],[.3967,2.0199],
                       [.3814,2.0171],[.3680,2.0151],[.358,2.0138]])
    # Common shape for the swept transition. Bend down the upper wall
    # slowly, then turn out to the top of the cowl with a shared tangent.
    u=np.arange(1,5)/4.
    bias=np.array([.535,.546,.562,.594,.641,.690,.758])
    s=bias[:,None]
    a0=start[:,0,None]
    delta=abs(e[:,0,None])-a0
    heights=e[:,1,None]
    drop=start[:,1,None]-heights
    x1=a0+delta*u*(s+(1-s)*u)
    rise=.064*delta*(2.-s)/drop
    z1=heights+drop*((1.-rise)*(1-u)**1.94+rise*(1-u))
    slope=(1.94*(1.-rise)*(1.-u)**.94+rise)*drop/(delta*(s+2*u*(1-s)))
    path=np.zeros((7,4,3))
    for j in range(6):
        for k in range(4):
            row=grid[j][k]
            station=f[row,2][0] if k!=3 else e[j,2]
            if k<=2:
                station=station*(1-u[k]**2)+e[j,2]*u[k]**2
            path[j,k]=[sign*x1[j,k],z1[j,k],station]
    path[:,-1]=e
    # Finish the web below the actual mouth edge, without a diagonal
    # crease in the exposed cheek ahead of the fillet.
    short=(x>.451)&(abs(d-6.3608)<.00008)&(y>1.73)&(y<1.74)
    assert short.any()
    f[short,:3]=[.4716*sign,e[0,1]+.0004,6.3608-7.3405]
    f[short,7]=621./4096
    f[short,3:6]=normalize(np.array([[sign,.163,-.018]]))[0]
    path[0,2]=[.4751*sign,1.7129,6.446-7.3405]
    path[0,1]=[.4614*sign,1.788,6.433-7.3405]
    slope[0,2]=3.9
    slope[1,2]=2.45
    rr=[]
    for k in range(4):
        row=(x>.337)&(abs(d-7.2)<.00001)&(abs(uv[:,:,1]-(361.2+44.8*k))<.01)
        pos=f[row,:3][0]
        assert len(np.unique(f[row,:3],axis=0))==1
        rr.append((f[:,:,:3]==pos).all(2))
        if k!=3:path[-1,k]=[x1[-1,k]*sign,z1[-1,k],pos[2]]
    grid.append(rr)
    along=np.gradient(path,axis=0)
    for j in range(7):
        for k in range(4):
            row=grid[j][k]
            v=path[j,k]
            n=np.array([sign*slope[j,k],1.,0.])
            n[2]=-n@along[j,k]/along[j,k,2]
            n/=np.linalg.norm(n)
            f[row,:3]=v
            if j!=6:f[row,6]=(3742+(v[2]+.1405)*560)/4096
            f[row&(f[:,:,4]>-.25),3:6]=n
            if k==3:
                touch=(np.linalg.norm(t[:,:,:3]-v,axis=2)<1.e-6)&(mt[:,None]==77)
                t[touch,3:6]=n
                if j==0:
                    # Four narrow triangles on the inboard 2 mm lip
                    # radius collapse to one knot at station 6393. Their
                    # rolled UV faces have distinct normals. Carrying the
                    # roof normal all the way down this fan makes it nearly
                    # perpendicular to the last face on both hands.
                    xyz=t[:,:,:3]
                    fan=touch.any(1)&((xyz[:,:,2]+7.3405<6.227).sum(1)==2)
                    assert fan.sum()==4,(sign,fan.sum())
                    q=xyz[fan]
                    face=normalize(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]))
                    # Blend toward each inward land while keeping the
                    # horizontal roof and the fillet exactly as fitted.
                    inward=normalize(.76*face+.24*n)
                    t[touch&fan[:,None],3:6]=inward
                    assert np.min(np.sum(face*inward,axis=1))>.95
        # Fold the return under the fairing into the buried wall.
        if j!=6:
            row=grid[j][4]
            f[row,1]=np.minimum(f[row,1],e[j,1]-.012)
    # Both top edges of the horizontal run are continuous. Keep the
    # bottom corners in the old well and the exposed splitter separate.
    row=(x>.432)&(x<.46)&(abs(d-7.2)<.00001)&(f[:,:,1]>1.768)&(f[:,:,1]<1.774)
    f[row,1]=e[-1,1]-.004
    # Mirror the shorter diagonals through the mouth's first turn.
    # The old lozenge was split opposite ways on port and starboard.
    def swap(v1,v2,opposite):
        touching=((np.linalg.norm(f[:,:,:3]-v1,axis=2)<1.e-6).any(1)&
                  (np.linalg.norm(f[:,:,:3]-v2,axis=2)<1.e-6).any(1))
        ids=np.flatnonzero(touching)
        assert len(ids)==2 and np.all(m[ids]==(9 if sign<0 else 77))
        coords=f[ids].reshape(-1,12)
        def near(v):return coords[np.argmin(np.linalg.norm(coords[:,:3]-v,axis=1))]
        a,b=near(v1),near(v2)
        c=near(opposite)
        d=max(coords,key=lambda r:min(np.linalg.norm(r[:3]-v[:3]) for v in (a,b,c)))
        old=f[ids,:,:3]
        n=np.cross(old[:,1]-old[:,0],old[:,2]-old[:,0]).sum(0)
        for j,tri in zip(ids,np.array([[a,c,d],[d,c,b]])):
            p=tri[:,:3]
            if n@np.cross(p[1]-p[0],p[2]-p[0])<0:tri=tri[::-1]
            f[j]=tri
    if sign<0:
        p=f[(abs(d-6.337)<.001)&(x>.45)&(y>1.80)&(y<1.82),:3][0]
        swap(p,e[0],path[0,2])
    else:
        p=f[(abs(d-6.382)<.001)&(x>.47)&(y>1.66)&(y<1.665),:3][0]
        swap(p,e[0],f[short,:3][0])
    q=f[:,:,:3]
    n=normalize(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]))
    local=(d.mean(1)>6.357)&(d.mean(1)<7.201)&(x.mean(1)>.35)&(y.mean(1)>1.61)&(y.mean(1)<1.78)
    sharp=local&((n[:,None]*f[:,:,3:6]).sum(2).min(1)<.04)
    f[sharp,:,3:6]=n[sharp,None]
