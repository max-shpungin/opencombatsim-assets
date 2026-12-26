# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Fit the two independently sampled sheets along the lower fuselage intersection."""
from belly58 import *
from surface import Surface
line=Pchip([6460,6550,6670,6770,6870,6970,7090,7200],[394,372,347,326,305,290,274,261])

def seat(t,before,body,name):
    sign=1 if name.endswith('R') else -1
    shell=mm(body)
    a=shell[(shell[:,:,0].max(1)*sign>0.)&(shell[:,:,2].max(1)>6400)&(shell[:,:,2].min(1)<7250)&(shell[:,:,1].min(1)<1320)]
    hull=Surface(a)
    ids=slice(252,460)
    # Recover the lower ruled grid without assuming the winding of either side.
    patch=mm(t)[ids]
    old=mm(before)
    v,reverse=np.unique(old.reshape(-1,3),axis=0,return_inverse=True)
    ix=reverse.reshape(-1,3)
    grid=np.zeros((9,14),int)
    for i in range(8):
        for k in range(13):
            w=np.unique(ix[252+26*i+2*k:254+26*i+2*k])
            assert len(w)==4
            lo,hi=w[abs(v[w,0]).argsort()].reshape(2,2)
            for col,pair in [(k,lo),(k+1,hi)]:
                g=pair[np.argsort(v[pair,2])]
                if grid[i,col]:assert grid[i,col]==g[0]
                grid[i:i+2,col]=g
    assert len(np.unique(grid))==grid.size
    x,y,z=np.moveaxis(v[grid],2,0)
    x=abs(x)
    axis=grid.ravel()
    pos=mm(t).reshape(-1,3)
    lookup=np.zeros((len(v),3))
    lookup[reverse.ravel()]=pos
    shape=lookup[axis,1].copy()
    # Solve height on the actual projected triangles. The body and intake
    # have different chordwise spacings. No geometry is added at the join.
    J=np.zeros((len(v),len(axis)))
    J[axis]=np.eye(len(axis))
    soft=Surface(np.concatenate((patch,J[ix[ids]]),axis=2))
    G=[];b=[]
    def add(k,h,w=1.):
        G.append(k*w);b.append(np.atleast_1d(h)*w)
    I=J[grid]
    add(np.eye(len(axis)),shape,1.)
    captive=(x<327.)&(z<6600.)
    add(I[captive],shape[captive.ravel()],12.)
    # Mild curvature regularisation between cross-sections, inside the
    # return and near the last land. Leave the rolled mouth in its socket.
    for u in range(1,8):
        for k in range(1,11):
            span=z[u+1,k]-z[u-1,k]
            fraction=(z[u,k]-z[u-1,k])/span
            add((I[u,k]-I[u-1,k]*(1-fraction)-I[u+1,k]*fraction)[None],0.,3.7)
    for u in range(9):
        for k in range(2,11):
            f=(x[u,k]-x[u,k-1])/(x[u,k+1]-x[u,k-1])
            add((I[u,k]-I[u,k-1]*(1-f)-I[u,k+1]*f)[None],0.,6.5)
    # Fit the complete intersection and end the lower return just inside
    # the first uninterrupted transverse belly panel.
    d=np.arange(6466.,7198.,3.)
    points=np.c_[line(d)*sign,d]
    match=soft.sample(points)
    want=hull.sample(points)[:,1]
    use=np.isfinite(want)&np.isfinite(match[:,1])
    add(match[use,3:],want[use],3.5)
    end=grid[-1]
    target=hull.sample(v[end][:,[0,2]])[:,1]
    for i in range(2,12):
        if np.isfinite(target[i]):add(I[-1,i,None,:],target[i]+1.1,24.)
    # The two buried corners and the outside leg are datums.
    allow=(x>166.)&(x<485.)&(z>6384.)
    change=np.flatnonzero(allow.ravel())
    K=np.vstack(G);h=np.hstack(b)
    shift=np.linalg.lstsq(K[:,change],h-K@shape,rcond=None)[0]
    shape[change]+=shift
    print(name,'contact residual',np.round(np.percentile(abs(match[use,3:]@shape-want[use]),[50,90,100]),3),
          'shift',round(shift.min(),2),round(shift.max(),2))
    from fair58 import fair
    fair(body,shape,axis,grid,x,z,sign,soft,line)
    shell=mm(body)
    lift=np.zeros(len(v));lift[axis]=shape-lookup[axis,1]
    # Carry all vertices shared with the rolled edge. Hidden folds keep
    # the same wall thickness at each leading corner.
    for k in range(1,11):
        ix0=grid[0,k]
        land=(abs(abs(v[:,0])-x[0,k])<1.2)&(v[:,2]<z[0,k]+68.)&(v[:,1]<1190.)
        lift[land]=lift[ix0]
    t[:,:,1]+=lift[ix]*.001
    # Fit a continuous tangent field on the return, with the existing
    # outer rim, end cap, lining and sharp corners kept independent.
    q=mm(t)
    fn=flat(q)
    edge=np.roll(q,-1,1)-q
    angles=np.arccos(np.clip((normalize(edge)*normalize(-np.roll(edge,1,1))).sum(2),-1.,1.))
    normal=np.zeros_like(v)
    np.add.at(normal,ix[ids],fn[ids,None,:]*angles[ids,:,None])
    normal=normalize(normal)
    new=normal[ix]
    factors=np.zeros(len(v))
    factors[grid]=ease((493.-x)/28.)*ease((z-6350.)/60.)
    factors[grid[0]]*=.52
    # Use the facing panel tangent for the last row where it laps onto 
    # the hull. The crease between the shell and the barrel stays split.
    surf=Surface(np.concatenate((shell,body[:,:,3:6]),axis=-1))
    last=grid[-1,2:11]
    n=surf.sample(np.c_[v[last,0],np.full(len(last),7200.6)])[:,3:6]
    assert np.isfinite(n).all()
    for k in range(len(last)):
        new[ix==last[k]]=n[k]
    w=factors[ix[ids],None]
    # Keep the closing fan's inner corner facing inwards behind the barrel.
    for corner in [156,180,204,*range(228,235)]:
        if min(t[corner,:,3:6]@fn[corner])<.25:
            assert abs(q[corner,:,0]).max()<296.
            t[corner,:,3:6]=fn[corner]
    t[ids,:,3:6]=normalize(t[ids,:,3:6]*(1.-w)+new[ids]*w)
