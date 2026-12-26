# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""D03/D04. Seat the aft trim fixings on the actual developed hood.
All distances in millimetres. The crown has no coincident centre pair.
"""
from data49 import *
def distance(q,guide):
    v=np.diff(guide,axis=0)
    d=q[:,None,:]-guide[:-1]
    f=(d*v).sum(2)/(v*v).sum(1)
    return np.linalg.norm(d-np.clip(f,0.,1.)[:,:,None]*v,axis=2).min(1)

def fit():
    with np.load(scratch/'formed/Canopy.npz') as table:
        k=table['m'];a=table['r']
        face=a[(k==22)&(a[:,:,0].mean(1)>0)]
    # The six triangles per interval are two edge rolls and a painted web.
    assert len(face)==462
    xyz=face[:,:,:3]*1000+[0.,1960.,5950.]
    uv=face[:,:,6:8]*4096
    inv=np.linalg.inv(uv[:,1:]-uv[:,:1])
    def locate(px):
        v=np.einsum('nmi,mij->nmj',px[:,None,:]-uv[:,0],inv)
        w=np.concatenate([1.-v.sum(2,keepdims=True),v],axis=2)
        win=w.min(2).argmax(1)
        coeff=w[np.arange(len(px)),win]
        assert coeff.min()>-.0002,(coeff.min(),px[coeff.min(1).argmin()])
        return np.einsum('ni,nij->nj',coeff,xyz[win])
    a,b=np.load(scratch/'hood-lines.npy')
    rings=np.arange(77)*6
    # Turned edges 2 and 5. Retrieve their endpoints using the UV net
    # instead of the winding order of the generated faces.
    limits=[]
    for flat,side in [(a,0),(b,1)]:
        e=rings+4*side
        k=np.r_[e,e+1]
        q=np.unique(uv[k].reshape(-1,2),axis=0)
        assert len(q)==156
        dist=np.linalg.norm(q[:,None,:]-flat,axis=2).min(1)
        q=q[dist>.15]
        assert len(q)==78
        near=np.linalg.norm(flat[:,None,:]-q,axis=2).argmin(1)
        assert len(np.unique(near))==78
        limits.append(locate(q[near]))
    lands=[]
    for name,guide,n,sign,depth,r,reference in [
            ('outer',a[45:],16,1,15.6,3.46,limits[0][42:]),
            ('glass',b[49:],15,-1,13.4,3.04,limits[1][45:])]:
        # Set pitch on the metal. Adjust the offset until the nearest
        # point on the entire finished roll, not a UV segment, agrees.
        p=locate(guide)
        t=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
        run=t[-1]*(np.arange(n)+.5)/n
        i=np.searchsorted(t,run)-1
        f=(run-t[i])/(t[i+1]-t[i])
        base=guide[i]+f[:,None]*(guide[i+1]-guide[i])
        scale=[1.29,.849]
        v=(guide[i+1]-guide[i])/scale
        v=v/np.linalg.norm(v,axis=1,keepdims=True)
        norm=sign*np.c_[v[:,1],-v[:,0]]*scale
        lo=np.full(n,2.);hi=np.full(n,24.)
        for _ in range(22):
            mid=.5*(lo+hi)
            pts=base+norm*mid[:,None]
            found=distance(locate(pts),reference)
            lo=np.where(found<depth,mid,lo)
            hi=np.where(found>=depth,mid,hi)
        assert abs(found-depth).max()<.002
        landmarks=locate(pts)
        lands.append(dict(part=name,r=r,offset=depth,uv=pts.tolist(),xyz=landmarks.tolist()))
    # Inset the cover from both screw rows. Round each change of direction
    # with a tangent quadratic, leaving the aft edge parallel to the skirt.
    # E01. Seat the inspection cover higher on the narrower rear post.
    corners=np.array([(1329.,1361.),(1381.,1361.),(1501.,1260.),
                      (1501.,1250.),(1329.,1250.)])
    q=[]
    for j,b in enumerate(corners):
        left=corners[j-1]-b
        right=corners[(j+1)%len(corners)]-b
        d=[10.,6.,4.,4.,10.][j]
        a=b+left*d/np.linalg.norm(left)
        c=b+right*d/np.linalg.norm(right)
        for t in np.linspace(0,1,7):
            q.append((1-t)**2*a+2*t*(1-t)*b+t*t*c)
    q=np.vstack((q,q[0]))
    bolts=np.array([[u,1349.] for u in (1345.,1372.)]+
                   [[u,1262.] for u in (1345.,1378.,1411.,1444.,1477.)]+
                   [[1345.,v] for v in (1291.,1320.)]+
                   [[u,1349.-.84167*(u-1372.)] for u in (1393.,1414.,1435.,1456.)])
    plate=locate(q)
    gap=distance(locate(bolts),plate)
    for record in lands:
        edge=distance(np.array(record['xyz']),plate)
        assert min(edge)>8.,(record['part'],min(edge))
    assert min(gap)>7.,gap
    lands.append(dict(part='lid',r=3.08,uv=bolts.tolist(),xyz=locate(bolts).tolist()))
    return dict(courses=lands,hatch=q.tolist())
if __name__=='__main__':
    print([(r['part'],len(r['uv'])) for r in fit()['courses']])
