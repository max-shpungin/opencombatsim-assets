# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Fair the contact line without broadening the crease or adding triangles."""
from belly58 import *
from surface import Surface
from scipy.optimize import lsq_linear
def fair(body,shape,axis,grid,x,z,sign,soft,line):
    shell=mm(body)
    # Fuselage points on either side of the diagonal. The light seats,
    # pylon, forebody, intake edges and transverse rear panel stay fixed.
    v,base=np.unique(shell.reshape(-1,3),axis=0,return_inverse=True)
    ix=base.reshape(-1,3)
    a,b,c=v.T
    edit=((a*sign>268.)|((a*sign>249.)&(c>7040.)))&(a*sign<388.)&(b<1199.)&(c>6576.)&(c<7110.)
    # One vertex near the forward transverse seam supports the light.
    edit&=~((abs(a*sign-282.)<1.)&(abs(c-6884.)<1.))
    subset=np.flatnonzero(edit)
    active=(shell[:,:,0].mean(1)*sign>0)&(shell[:,:,1].min(1)<1258.)&(shell[:,:,2].min(1)<7200.)&(shell[:,:,2].max(1)>6440.)
    ixsel=ix[active]
    body_matrix=Surface(np.concatenate((shell[active],(ixsel[:,:,None]==subset[None,None,:]).astype(float)),axis=2))
    variable=np.flatnonzero(((x>250.)&(x<444.)&(z>6410.)&(z<7190.)).ravel())
    d=np.arange(6475.,7150.,1.)
    p=np.c_[line(d)*sign,d]
    A=body_matrix.sample(p)
    B=soft.sample(p)
    assert np.isfinite(A).all() and np.isfinite(B).all()
    residual=A[:,1]-B[:,3:]@shape
    M=np.column_stack((A[:,3:],-B[:,3:][:,variable]))
    k=len(subset)
    R=np.r_[np.full(k,.78),np.full(len(variable),.57)]
    regular=np.diag(R)
    diff=25.
    K=np.vstack([regular,M,np.diff(M,axis=0)*diff])
    h=np.r_[R*0.,-residual,-np.diff(residual)*diff]
    bounds=np.r_[np.full(k,5.5),np.full(len(variable),6.)]
    # On each pair of facets the intersection slope is -g_station/g_span.
    # Penalize a seam that turns back on itself even for a short segment.
    def evaluate(t):
        U=body_matrix.sample(t)
        V=soft.sample(t)
        return np.column_stack((U[:,3:],-V[:,3:][:,variable],U[:,1]-V[:,3:]@shape))
    eps=.001
    base0=np.c_[M,residual]
    gx=(evaluate(p+[sign*eps,0])-base0)/eps
    gd=(evaluate(p+[0,eps])-base0)/eps
    penalty=np.vstack([gd-.078*gx,.34*gx-gd])
    penalty=np.unique(penalty.round(7),axis=0)
    import scipy.optimize as opt
    loss=K.T@K;grad=K.T@h
    def fn(u):
        deficit=np.minimum(penalty[:,:-1]@u+penalty[:,-1],0.)
        return (.5*u@loss@u-u@grad+2.e5*(deficit@deficit),
                loss@u-grad+4.e5*deficit@penalty[:,:-1])
    u=lsq_linear(K,h,bounds=(-bounds,bounds),method='bvls').x
    u=opt.minimize(fn,u,method='L-BFGS-B',jac=True,bounds=list(zip(-bounds,bounds)),
                   options={'ftol':1e-12,'maxiter':750,'maxcor':25}).x
    # Only move original common vertices on the body. Keep internal
    # tangencies and texture coordinates fixed. The return is re-normalled below.
    delta=np.zeros(len(v));delta[subset]=u[:k]
    body[:,:,1]+=delta[ix]*.001
    shape[variable]+=u[k:]
    print('fit',k,len(variable),'error mm',
          np.round(np.percentile(abs(residual+M@u),[50,90,100]),3),
          'max shift mm',round(max(abs(u)),3))
