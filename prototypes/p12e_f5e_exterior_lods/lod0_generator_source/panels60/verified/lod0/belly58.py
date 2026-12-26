# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Lower inlet shoulders and barrel. All dimensions in mm in the original station frame."""
from data49 import *
from scipy.interpolate import PchipInterpolator as Pchip

origin=np.array([0.,0.,7340.5])
def ease(x):
    v=np.clip(x,0.,1.)
    return v*v*(3.-2.*v)

def mm(t):return t[:,:,:3]*1000.+origin

def length(p):return np.linalg.norm(p,axis=-1)

def flat(p):
    return normalize(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))

def changed(t,u):
    return np.max(abs(t[:,:,:8]-u[:,:,:8]),axis=(1,2))>1.e-13

def report(name,a,b):
    p=mm(a);q=mm(b)
    mask=changed(a,b)
    ang=(flat(q)*flat(p)).sum(1)
    align=(flat(q)[:,None,:]*b[:,:,3:6]).sum(2)
    area=lambda p:length(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))*.5
    ids=np.where(mask)[0]
    low=np.where(mask&(align.min(1)<.04))[0]
    # Compare source point sets rather than vertex slot numbers on re-triangulated quads.
    from scipy.spatial import cKDTree
    def dist(a,b):return cKDTree(a.reshape(-1,3)).query(b.reshape(-1,3))[0].max()
    distance=max(dist(p,q),dist(q,p))
    print(name,len(ids),'vertex set mm',np.round(distance,3),'low dot',
          np.round(ang[mask].min(),4),'min alignment',np.round(align[mask].min(),4),'repair',low[:14],
          'min area',round(area(q)[mask].min(),4))
    return dict(count=int(mask.sum()),bbox=[q[mask].min((0,1)).tolist(),q[mask].max((0,1)).tolist()],
                vertex_distance_mm=float(distance),min_dot=float(ang[mask].min()),min_area=float(area(q)[mask].min()),repair=low.tolist())

def hull(t,m):
    p=mm(t)
    x,y,d=np.moveaxis(p,2,0)
    s=np.sign(x);x=np.abs(x)
    metal=np.isin(m,[9,77])[:,None]
    # Keep the existing cross sections under the formation lights and
    # along the pylon. Carry a round barrel back to the line of intersection.
    for station,width,high,dx,dd in [
       (6888,309,126,.733,-.168),(6884,238,74,.75,-.156),(6884,282,107,.78,-.18),
       (6990,191,40,.414,-.082),(6990,272,88,.644,-.182),
       (6990,336,120,.618,-.226),(6990,379,119,.54,-.37),
       (7095,132,26,.164,-.008),(7095,255,69,.48,-.13),
       (7095,358,107,.393,-.202),(7095,433,83,.165,-.21),
       (7200,148,28,.146,.009),(7200,284,64,.39,-.05),
       (7200,396,55,-.079,-.029)]:
        k=metal&(abs(d-station)<1.25)&(abs(x-width)<1.51)&(y<1150.)
        assert k.any(),(station,width)
        # The narrow barrel strip carries the centreline rack. Keep its
        # original points, including the two ends of each inclined joint.
        if width in (132,148,191):continue
        if station!=6884:t[k,1]=1.+high*.001
        if width==284:t[k,0]=s[k]*.261
        if width==379:continue
        t[k,3:6]=normalize(np.column_stack((dx*s[k],-np.ones(k.sum()),np.full(k.sum(),dd))))
    # Give the two inboard patches the same diagonal as the opposite side.
    for i,j in ((9870,9871),(9872,9873),(9938,9939)):
        a,b,c=t[i].copy()
        assert np.array_equal(t[j,0],a) and np.array_equal(t[j,1],c)
        h=t[j,2].copy()
        t[i]=[a,b,h];t[j]=[h,b,c]
    for i,j in ((9810,11952),(4690,6936)):
        # Pick the shorter interior diagonal through the hidden return.
        right=i>8000
        a,b,c=t[i,::(1 if right else -1)].copy()
        q=t[j,::(1 if right else -1)]
        h=q[np.argmin(abs(abs(q[:,0])-.309))]
        assert abs(abs(a[0])-.282)<.002 and abs(abs(b[0])-.379)<.002 and abs(abs(c[0])-.335)<.002
        t[i]=np.array([a,h,c])[::(1 if right else -1)]
        t[j]=np.array([h,b,c])[::(1 if right else -1)]
    # Put the actual diagonal of the outer sheet on the line running
    # from the end of the splitter return to the speed brake bulkhead.
    # Use all four original UV corners. No new faces or new islands.
    for hand in (-1,1):
        region=(x<285)&(x>138)&(d>7199)&(d<8401)&(y<1050)&(s==hand)
        ix=np.flatnonzero(region.all(1))
        assert len(ix)==2
        r=t[ix].reshape(-1,12)
        a=r[abs(abs(r[:,0])-.1478)<.001][0]
        b=r[(r[:,2]<0.)&(abs(r[:,0])>.2)][0]
        c=r[(r[:,2]>0.)&(abs(r[:,0])>.2)][0]
        e=r[abs(abs(r[:,0])-.14)<.001][0]
        result=np.array([[a,b,e],[b,c,e]])[:,::hand]
        assert np.all(flat(mm(result))[:,1]<-.85)
        t[ix]=result
    p=mm(t)
    x,y,d=np.moveaxis(p,2,0)
    # Continue the two distinct tangent planes through the common edge.
    ax=abs(x)
    aft=(d.min(1)>7199)&(d.max(1)<=8401)&(ax.max(1)<458)&(y.max(1)<1100)
    inner=aft&((ax-261.+.1008*(d-7200)).max(1)<2.)
    outer=aft&~inner
    # The disappearing panel covers all but the last few mm of the earlier
    # station. Carry both of the after-bend normals to its counterpart there.
    lap=(d.min(1)>7093)&(d.min(1)<7199)&(abs(d.max(1)-7200)<1.)&(ax.max(1)<458)&(y.max(1)<1115)
    for zone,width,station,gx,gd in [
        (lap&(ax.max(1)<269),261,7200,.33,.005),
        (lap&(ax.max(1)>385),261,7200,-.078,-.031),
        (lap,396,7200,-.049,-.019),
        (inner,261,7200,.33,.005),
        (outer,261,7200,-.078,-.031),
        (outer,396,7200,-.049,-.019),
        (inner,140,8400,.051,.008),
        (outer,140,8400,.033,.006)]:
        pick=zone[:,None]&(abs(d-station)<1.1)&(abs(ax-width)<1.1)
        assert pick.any(),(width,station)
        t[pick,3:6]=normalize(np.column_stack((gx*np.sign(x[pick]),-np.ones(pick.sum()),np.full(pick.sum(),gd))))

# Taper the lower return inboard from the fixed swept plate. The
# inboard extension passes into the fuselage behind the contact line.
anchors=[6200.,6325.,6435.,6490.,6570.,6690.,6780.,6880.,6990.,7095.,7150.,7198.]
rise=Pchip(anchors,[0.,56.,101.,94.,81.,61.,52.,30.,16.,4.,-.4,-3.])
cross=Pchip(anchors,[419.,409.,397.,385.,367.,343.,325.,304.,288.,274.,267.,261.])
def offset(x,d):
    a=d.clip(6200.,7198.)
    u=(488.-abs(x))/(488.-cross(a))
    # Extend a short distance behind the visible edge to bury the
    # roll while avoiding a spike on the hidden side of the web.
    ramp=np.where(u<=1.,np.maximum(0.,u)**1.72,1.+.119*(1.-np.exp(-14.45*(u-1.).clip(min=0.))))
    # Roll the buried leading return back into the forebody below
    # the unchanged splitter support. Keep its inner corner fixed.
    tucked=1.-(1.-ease((abs(x)-194.)/205.))*(1.-ease((d-6690.)/192.))
    return rise(a)*ramp*tucked

def saddle(t,m):
    p=mm(t)
    x,y,d=np.moveaxis(p,2,0)
    valid=(y<1190.)&(d>6200.)&(abs(x)<488.)&(abs(x)>140.)
    z=offset(x,d)
    active=valid&(abs(z)>.0000001)
    t[active,1]+=.001*z[active]
    # Transport normals by the inverse transpose, keeping smoothing
    # breaks on the leading radius and the hidden rear closure.
    dx=(offset(x+.125,d)-offset(x-.125,d))/.25
    dd=(offset(x,d+.125)-offset(x,d-.125))/.25
    v=t[active,3:6]
    v[:,0]-=v[:,1]*dx[active]
    v[:,2]-=v[:,1]*dd[active]
    t[active,3:6]=normalize(v)

def form(folder,source):
    log={}
    for name,func in [('Airframe',hull),('Diverter_L',saddle),('Diverter_R',saddle)]:
        with np.load(source/(name+'.npz')) as f:r,m=f['r'],f['m']
        prior=r.copy()
        func(r,m)
        if name=='Airframe':body=r
        else:
            from fold58 import seat
            seat(r,prior,body,name)
        if name=='Airframe':
            saved=prior,m
            continue
        log[name]=report(name,prior,r)
        np.savez(folder/(name+'.npz'),r=r,m=m)
    log['Airframe']=report('Airframe',saved[0],body)
    np.savez(folder/'Airframe.npz',r=body,m=saved[1])
    return log

if __name__=='__main__':
    from seed58 import baseline,require
    require()
    dump(scratch/'belly.json',form(scratch/'formed',baseline/'refined/lod0/temp/formed'))
