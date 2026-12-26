# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""E02. Minimum transverse separation over the complete reduced inlet.
Each face is affine in barycentric coordinates. The minimum of a linear
function over the product of two triangles at equal y,d occurs at a
vertex against a face or at a pair of edges. Include both sets, even
edge-on faces. Segment endpoints cover collinear pairs.
"""
from sections50 import *
from installation49 import boundary

def shadow(a,b):
    # Compare all overlapping triangles in the y/station plane. The returned
    # minimum is a lateral allowance, not a Euclidean nearest point.
    amin,amax=a[:,:,1:].min(1),a[:,:,1:].max(1)
    bmin,bmax=b[:,:,1:].min(1),b[:,:,1:].max(1)
    i,j=np.where(np.all((amin[:,None]<=bmax+1.e-8)&(amax[:,None]>=bmin-1.e-8),axis=-1))
    A,B=a[i],b[j]
    samples=[]
    def append(P,Q):
        if len(P):samples.append(np.c_[P[:,0]-Q[:,0],P,Q[:,0]])
    def vf(p,q,reverse):
        ax=q[:,1:,1:]-q[:,:1,1:]
        keep=abs(np.linalg.det(ax))>1.e-10
        p,q,ax=p[keep],q[keep],ax[keep]
        uv=(p[:,:,1:]-q[:,:1,1:])@np.linalg.inv(ax)
        ok=(uv.min(2)>-1.e-9)&(uv.sum(2)<1.+1.e-9)
        Y=(q[:,:1]+uv@(q[:,1:]-q[:,:1]))[ok]
        X=p[ok]
        if reverse:append(Y,X)
        else:append(X,Y)
    vf(A,B,False)
    vf(B,A,True)
    r,s=(np.roll(p,-1,1)-p for p in (A,B))
    x,y=A[:,:,None],B[:,None]
    R,S=r[:,:,None,1:],s[:,None,:,1:]
    v=(y-x)[...,1:]
    denominator=cross(R,S)
    with np.errstate(divide='ignore',invalid='ignore'):
        t,u=cross(v,S)/denominator,cross(v,R)/denominator
    l,h,k=np.where((t>=-1.e-9)&(t<=1.+1.e-9)&(u>=-1.e-9)&(u<=1.+1.e-9))
    append(A[l,h]+r[l,h]*t[l,h,k,None],B[l,k]+s[l,k]*u[l,h,k,None])
    q=np.vstack(samples)
    assert np.isfinite(q).all()
    e=q[q[:,0].argmin()]
    return dict(overlapping_box_pairs=len(i),vertices_tested=len(q),
                minimum_mm=round(float(e[0]),6),at_outer_xyz_mm=e[1:4].round(5).tolist(),
                at_inner_x_mm=round(float(e[4]),5))
def test(s,h,sign):
    def part(n,k=None):
        return surface(s,n,k)[0]*[sign*1000.,1000.,1000.]
    w=part('WingBox_'+h)
    inside=part('Duct_'+h,[9])
    # All surfaces could be inside a projected inlet, irrespective of
    # face direction. No winding, opacity or visibility exemption.
    gap=shadow(w[w[:,:,0].min(1)<1020.],inside)
    exterior=np.vstack([part('Duct_'+h,[77,42]),part('Airframe',[9,77])])
    outer=exterior[(exterior[:,:,0].max(1)>590.)&(exterior[:,:,2].min(1)<7950.)]
    root=boundary(w/1000.)*1000.
    root=root[(root[:,:,0].max(1)<910.)&(root[:,:,2].max(1)<8000.)]
    assert len(root)==25
    from surface import Surface
    skin=Surface(np.vstack([outer,outer[:,::-1]]),(1,2),1)
    lining=Surface(np.vstack([inside,inside[:,::-1]]),(1,2),1)
    pts=(root[:,0,None]+np.linspace(0,1,301)[None,:,None]*(root[:,1,None]-root[:,0,None])).reshape(-1,3)
    outer_x=skin.sample(pts[:,1:])[:,0]
    inner_x=lining.sample(pts[:,1:])[:,0]
    assert np.isfinite(outer_x).all()
    def minimum(a):
        v=pts[np.nanargmin(a)]
        return dict(minimum_mm=round(float(np.nanmin(a)),6),at_xyz_mm=v.round(5).tolist(),
               sampled=int(np.isfinite(a).sum()))
    return dict(throat=gap,returns=len(root),outer_lap=minimum(outer_x-pts[:,0]),inner_space=minimum(pts[:,0]-inner_x))
def main():
    d={}
    for label,path in [('control',control/'runtime'/runtime.name),('revision',runtime)]:
        s=triangles(Read(path))
        result=d[label]=dict(sha256=digest(path))
        for h,j in [('L',-1),('R',1)]:
            r=test(s,h,j);result[h]=r
            print(label,h,r['throat'],'lap',r['outer_lap']['minimum_mm'])
    dump(scratch/'lining.json',d)
    for h in 'LR':
        assert d['revision'][h]['outer_lap']['minimum_mm']>5.8
        assert d['revision'][h]['throat']['minimum_mm']>3.
if __name__=='__main__':main()
