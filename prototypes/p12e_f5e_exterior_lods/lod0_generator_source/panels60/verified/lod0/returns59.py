# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""One visible inlet rim. The splitter plate rolls into its inside face."""
from data49 import *
from surface import Surface
from stand51 import alter,mirror,plain,smooth,datum
from belly58 import flat,ease,mm
def readbase(n):
    with np.load(scratch/'formed'/(n+'.npz'))as f:return f['r'],f['m']

def fair_back(r,hand):
    sign=1 if hand=='R' else -1
    t=mirror(r,sign)
    p=mm(t)
    x,y,d=np.moveaxis(p,-1,0)
    # Roll the formerly proud front cap into the solid metal behind the
    # mouth. Keep the outer face, vent detail and all four rim radii.
    def adjust(x,y,d):
        start=535.-.0965*(d-6036.)-.0024*(y-1126.)
        lead=np.interp(d,[6040.,6102.,6169.,6244.,6292.,6340.,6381.],[2.9,2.,.4,-3.5,-8.,-12.,-15.])
        q=start+lead+.37*(x-start+9.)
        pad=np.maximum(0.,q-x)
        zone=ease((x-432.)/60.)*ease((6380.-d)/70.)*ease((y-1097.)/21.)
        return pad*zone
    pick=adjust(x,y,d)
    t[:,:,0]+=pick*.001
    # Refit the thin cap as a continuous ramp without moving its weld
    # edge. A roof bend is retained behind the unaltered duct skin.
    q=mm(t)
    fn=flat(q)
    nf=flat(p)
    changed=(pick>1e-9).any(1)
    assert (fn[changed]*nf[changed]).sum(1).min()>0.
    verts,ix=np.unique(p.reshape(-1,3),axis=0,return_inverse=True)
    ix=ix.reshape(-1,3)
    # Use the new incident surface fans at shared corners. Keep all hard
    # boundaries and the original tangent splits.
    normals=t[:,:,3:6]
    groups,groupid=np.unique(np.column_stack((ix.ravel(),np.round(normals.reshape(-1,3),6))),axis=0,return_inverse=True)
    groupid=groupid.reshape(ix.shape)
    def avg(pos,f):
        e=normalize(np.roll(pos,-1,axis=1)-pos)
        w=np.arccos(np.clip((e*-np.roll(e,1,axis=1)).sum(2),-1.,1.))
        at=np.zeros((len(groups),3))
        np.add.at(at,groupid,f[:,None]*w[:,:,None])
        return normalize(at)[groupid]
    a=avg(p,nf);b=avg(q,fn)
    axis=np.cross(a,b)
    part=np.cross(axis,normals)
    tweak=normalize(normals+part+np.cross(axis,part)/np.maximum(.1,1.+(a*b).sum(2,keepdims=True)))
    active=(pick>.001)
    normals[active]=tweak[active]
    # Match the angle of the installed inside sheet at the lap.
    merged=active&(q[:,:,2]<6230.)&(normals[:,:,0]<-.6)&(fn[:,None,0]<-.74)
    normals[merged]=normalize(np.array([-1.,-.0024,-.0965]))
    low=changed[:,None]&((normals*fn[:,None]).sum(2)<.16)
    normals[low]=np.broadcast_to(fn[:,None],normals.shape)[low]
    print(hand,'buried rim',int(changed.sum()),'triangles',round(pick.max(),2),'max displacement mm')
    return mirror(t,sign)

def brace(skin,plate,height):
    upper=height>1400
    # Elliptic leading radii, slim metal blades, more chord on the lower
    # bracket and a small sweep where it joins the inner wall.
    if upper:
        loop=np.array([[-.55,0.],[.55,0.],[1.,.073],[.61,1.],[-.61,1.],[-1.,.073]])
        body=loop*[5.15,34.]+[height+.65,6346.]
        web=loop*[5.6,36.]+[height-.65,6337.]
    else:
        loop=np.array([[-.56,0.],[.56,0.],[1.,.054],[.88,.66],[.45,1.],[-.45,1.],[-.88,.66],[-1.,.054]])
        body=loop*[5.75,28.]+[height+1.,6432.]
        web=loop*[6.25,40.]+[height-1.,6395.]
    near=skin.sample(body)[:,0];far=plate.sample(web)[:,0]
    assert np.isfinite(near+far).all()
    # Form two integral feet out of the blade. Leave square seating faces
    # inside their hosts, relieved webs between them, with a narrow edge roll.
    n=len(loop)
    rows=[]
    for frac,sy,sz in [(0.,1.,0.),(.27 if upper else .236,.61,.073),
                       (.73 if upper else .764,.61,.073),(1.,1.,0.)]:
        yz=(1.-frac)*body+frac*web
        xc=(near-1.73)*(1.-frac)+(far+(2.2 if upper else 1.74))*frac
        centre=np.ptp(yz,axis=0)*.5+yz.min(0)
        yz=centre+(yz-centre)*[sy,1.-sz]
        rows.append(np.c_[xc,yz])
    pts=np.vstack(rows);faces=[]
    for section in range(len(rows)-1):
        for i in range(n):
            k=section*n+(i+1)%n
            j=section*n+i
            faces.extend([[j,k,k+n],[k+n,j+n,j]])
    last=n*(len(rows)-1)
    for i in range(1,n-1):
        faces.extend([[0,i+1,i],[last,last+i,last+i+1]])
    r=plain((pts[np.asarray(faces)]-datum)*.001)
    f=flat(mm(r))
    # Two brake-formed shoulders, a chamfer either side of the
    # leading flat and a held trailing edge. Keep the heel seated.
    for i in range(n):
        ix=np.array([2*(i+k*n)+s for k in range(len(rows)-1) for s in range(2)])
        patch=r[ix].copy()
        smooth(patch)
        r[ix,:,3:6]=normalize(.72*patch[:,:,3:6]+.28*f[ix,None])
    assert abs(f[:6*n,0]).max()<.8,abs(f[:6*n,0]).max()
    return r

def lining(a,hand,front=False):
    # A common developed surface faces the gap from the rolled edge back
    # to the two feet. No markings or intake-side louvers on this face.
    s=1 if hand=='R' else -1
    t=mirror(a,s)
    p=mm(t);x,y,d=np.moveaxis(p,-1,0)
    w=np.ones_like(x) if front else ease((x-460.)/39.)*ease((6450.-d)/140.)
    uv=t[:,:,6:8]
    # Both pieces use the same paint, roughness and shading gradient
    # through the joint. Leave a short bright land on the exposed rim.
    u=3656.+.474*(d-6120.)
    v=3498.+.88*(y-1127.)+.047*(x-480.)
    uv[:]+=w[:,:,None]*(np.stack([u,v],axis=2)/4096.-uv)
    v=t[:,:,3:6]
    surface=normalize(np.stack([-np.ones_like(x),np.full_like(x,-.0024),-.105-.00045*(d-6150.)],axis=2))
    w*=ease((-flat(p)[:,0,None]-.49)/.4)
    v[:]=normalize(v+w[:,:,None]*(surface-v))
    return mirror(t,s)
def common_wall(t,hand):
    # The four flat inside faces begin behind the last bevel and terminate
    # inside the slot. Keep all exterior lip vertices exactly as exported.
    p=mm(mirror(t,1 if hand=='R' else -1))
    i=np.flatnonzero((flat(p)[:,0]<-.98)&(p[:,:,2].min(1)>6020.)&(p[:,:,2].max(1)<6400.))
    assert len(i)==4 and (np.ptp(p[i,:,1],axis=1)>510.).all()
    return i,lining(t[i],hand,True)

def installed(n,t,m):
    if n.startswith('Diverter'):
        from buried59 import inside
        base,tags=readbase('Airframe')
        t=fair_back(t,n[-1])
        t[m==9]=lining(t[m==9],n[-1])
        return inside(t,n[-1],base[np.isin(tags,[9,77])],m)
    if n=='Fittings':
        skin,k=readbase('Airframe')
        wall=Surface(mm(skin[np.isin(k,[9,77])]),(1,2),1)
        v,_=alter('Diverter_R',*readbase('Diverter_R'))
        cover=Surface(mm(fair_back(v,'R')),(1,2),-1)
        both=np.vstack([brace(wall,cover,y)for y in (1450.,1315.)])
        assert len(both)==104 and (m[-96:]==52).all()
        t=np.vstack([t[:-96],both,mirror(both,-1)])
        m=np.r_[m[:-96],np.full(len(both)*2,52,m.dtype)]
        from seams59 import finish
        return finish(t,m)
    return t,m
