# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""F-2 tandem fastener strips. Develop the head pattern in real distance.

All figures in local glTF millimetres. The cross bar, bent elbows and
instructor canopy returns share a paint area. Their true strip widths and
bend lengths differ. Preserve the entire fitted geometry and the seams.
"""
import numpy as np
from tread import indexed,bell,smooth,field
from land_stock import groups

COAT='E3_shell_Paint_PBR'


def lengths(p):
    return np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]


def path(x,q):
    p,inv=np.unique(x,return_inverse=True)
    inv=inv.ravel()
    b=np.zeros((len(p),3))
    np.add.at(b,inv,q)
    b/=np.bincount(inv)[:,None]
    return inv,b


def bolt_rows(v,f,t,bulkhead):
    original=t.copy()
    use=((t[:,0]>523)&(t[:,0]<565)&(t[:,1]>1079)&(t[:,1]<2040))
    take=f[use[f].all(1)]
    assert len(take)==use[f].any(1).sum()
    label=groups(v,take)
    for key in np.unique(label):
        tris=take[label==key]
        ids=np.unique(tris)
        q=v[ids]
        s=(original[ids,0]-544)/40
        lane=original[ids,1]
        assert np.max(abs(abs(s)-.5))<.0001
        if bulkhead and np.ptp(q[:,0])>500:
            # A 746 x 12 mm front face across the full canopy sill.
            across=12*s*1.25
            along=1560-1.25*q[:,0]
        elif bulkhead:
            # Unroll along the YZ bend. X is common along each fold.
            # Turn the developed strip to fit the true diagonal chord.
            index,centre=path(lane,q)
            yz=lengths(centre[:,1:])
            dw=abs(q[:,0])-abs(centre[0,0])
            slope=(abs(centre[-1,0])-abs(centre[0,0]))/yz[-1]
            c=1./np.hypot(1.,slope)
            u=c*(dw-yz[index]*slope)
            w=c*(dw*slope+yz[index])
            across=1.36*(u-.5*(u.min()+u.max()))
            along=1176+1.36*(w-.5*(w.min()+w.max()))
        elif q[:,1].min()<0:
            # The inclined bow has its welded seam at the top. Develop
            # the two halves from this seam out to the two lower feet.
            index,centre=path(lane,q)
            d=lengths(centre)
            n=len(d)//2
            assert np.ptp(q[:,0])>700 and abs(centre[n,0])<.01
            scale=913/d[-1]
            dist=d[index]-d[n]
            scale*=2
            delta=q-centre[index]
            across=scale*np.linalg.norm(delta,axis=1)*np.sign(s)
            along=1104+abs(dist)*scale
        else:
            # Paired left and right 14 mm flanges. Fit the fore/aft
            # displacement of each rim to its tangent at this station.
            middle=q.copy()
            middle[:,2]-=14*s
            u=middle[:,0].round(3)
            ix,first,index=np.unique(u,return_index=True,return_inverse=True)
            index=index.ravel()
            centre=middle[first]
            d=lengths(centre)
            span=d[-1]/2
            scale=870/span
            tangent=np.gradient(centre,axis=0)
            proj=tangent[:,2]/np.linalg.norm(tangent,axis=1)
            skew=proj[index]
            across=14*s*scale*np.sqrt(1-skew**2)
            x=d[index]-span
            left=(x<-.001)|((abs(x)<.001)&(lane>1560))
            along=1100+scale*(x+span*left+14*s*skew)
        t[ids]=np.c_[544+across,along]
        assert abs(across).max()<=19.5,(key,abs(across).max())
        assert along.min()>=1082 and along.max()<=2038,(key,along.min(),along.max())
        def ratio(z):
            diff=np.diff(z[tris],axis=1)
            uv2=np.linalg.solve(diff,np.diff(v[tris],axis=1))
            a,b=np.linalg.svd(uv2,compute_uv=False).T
            return round(float((b/a).min()),3)
        tex=t[tris].astype('float16').astype(float)
        det=np.linalg.det(np.diff(t[tris],axis=1))
        det16=np.linalg.det(np.diff(tex,axis=1))
        assert (det*det16>0).all()
        print('Fastener axes',len(tris),ratio(original),ratio(t),round(float(np.min(abs(det16))),1))


def rivets(a,sheet):
    y,x=np.indices((958,40))
    d=x+.5-20
    e=((y+.5-47+48)%96)-48
    r=np.hypot(d,e)
    # Ten countersunk heads in a continuous enamel strip. Do not split
    # a head at the apex seam. The rolled edges are concentric in mm.
    cut=bell((r-4.96)/.63)
    lip=bell((r-4.1)/.54)
    flat=1-smooth((r-3.63)/1.06)
    theta=(y//96)*2.399963
    u=d*np.cos(theta)-e*np.sin(theta)
    w=d*np.sin(theta)+e*np.cos(theta)
    driver=bell(np.minimum(abs(w),abs(u))/.66)*smooth((3.45-r)/1.19)
    fade=smooth((abs(d)-10.)/9.)
    noise=np.rint(field(x,y,6.3,418))
    shade=1.7*noise+39*flat+19*lip-48*cut-53*driver-6*fade
    rgb=np.rint(shade[:,:,None]+[91,99,105])
    orm=np.stack([255-103*cut-61*driver,146-26*lip-33*flat+16*driver,
                  36+92*flat+21*lip],axis=2)
    dy,dx=np.gradient(.14*flat+.10*lip-.34*cut-.28*driver)
    normal=np.stack((-dx,dy,np.ones_like(dx)),axis=2)
    normal=128+127*normal/np.linalg.norm(normal,axis=2,keepdims=True)
    for i,pixels in ((23,rgb),(22,orm),(21,normal)):
        indexed(sheet(a,i),np.rint(pixels).clip(0,255).astype('uint8'),524,1081)


def wall_screw(a):
    # The instructor plate is shorter. Only the pilot plate at F=512.5
    # obscured 2.5 mm of the adjacent eight millimetre diameter screw.
    key='CockpitTub_Front',COAT
    v,n,t,f=a.unpack(key)
    centre=[434.89,-285,-514.]
    match=np.linalg.norm(v-centre,axis=1)<4.01
    use=match[f].all(1)
    ids=np.unique(f[use])
    assert use.sum()==10 and len(ids)==11,(use.sum(),len(ids))
    assert not np.isin(ids,f[~use]).any()
    v[ids,2]-=7.
    assert abs(v[ids,2].max()+517)<.001 and abs(v[ids,0].max()-435)<.001
    a.put(key,v,n,t,f)


def apply(a,sheet,repack):
    for name in ('Intercockpit_Bulkhead','InstructorCanopy_Frame'):
        k=name,COAT
        v,n,t,f=a.unpack(k)
        bolt_rows(v,f,t,name=='Intercockpit_Bulkhead')
        a.put(k,v,n,t,f)
    rivets(a,sheet)
    wall_screw(a)
